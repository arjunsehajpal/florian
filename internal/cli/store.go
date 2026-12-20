package cli

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"syscall"
	"time"
)

type record struct {
	Hash string      `json:"sha256"`
	Mode fs.FileMode `json:"mode"`
}
type manifest struct {
	Version string            `json:"version"`
	Roots   []string          `json:"roots"`
	Files   map[string]record `json:"files"`
}
type change struct {
	Path       string
	Before     []byte
	Exists     bool
	BeforeMode fs.FileMode
	After      []byte
	Remove     bool
	Mode       fs.FileMode
}
type journal struct {
	Changes     []change
	Completed   bool
	CreatedDirs []string
	Roots       []string
}

func digest(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }
func noLinks(p string) error {
	p = filepath.Clean(p)
	for {
		st, err := os.Lstat(p)
		if err == nil {
			if st.Mode()&os.ModeSymlink != 0 {
				return fmt.Errorf("symbolic link refused: %s", p)
			}
		} else if !errors.Is(err, os.ErrNotExist) {
			return err
		}
		next := filepath.Dir(p)
		if next == p {
			break
		}
		p = next
	}
	return nil
}
func readRegular(p string) ([]byte, fs.FileMode, bool, error) {
	if err := noLinks(p); err != nil {
		return nil, 0, false, err
	}
	st, err := os.Lstat(p)
	if errors.Is(err, os.ErrNotExist) {
		return nil, 0, false, nil
	}
	if err != nil {
		return nil, 0, false, err
	}
	if !st.Mode().IsRegular() {
		return nil, 0, false, fmt.Errorf("not a regular file: %s", p)
	}
	b, err := os.ReadFile(p)
	return b, st.Mode().Perm(), true, err
}
func atomicWrite(p string, b []byte, mode fs.FileMode) error {
	if err := noLinks(p); err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(p), 0700); err != nil {
		return err
	}
	f, err := os.CreateTemp(filepath.Dir(p), ".florian-stage-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	defer f.Close()
	if err = f.Chmod(mode); err != nil {
		return err
	}
	if _, err = f.Write(b); err != nil {
		return err
	}
	if err = f.Sync(); err != nil {
		return err
	}
	if err = f.Close(); err != nil {
		return err
	}
	if err = noLinks(p); err != nil {
		return err
	}
	if err = os.Rename(f.Name(), p); err != nil {
		return err
	}
	return syncDir(filepath.Dir(p))
}
func syncDir(p string) error {
	f, err := os.Open(p)
	if err != nil {
		return err
	}
	defer f.Close()
	return f.Sync()
}
func encode(v any) []byte { b, _ := json.MarshalIndent(v, "", "  "); return append(b, '\n') }
func (a *app) lock() (func(), error) {
	if err := noLinks(a.state); err != nil {
		return nil, err
	}
	if err := os.MkdirAll(a.state, 0700); err != nil {
		return nil, err
	}
	p := filepath.Join(a.state, "lock")
	if err := noLinks(p); err != nil {
		return nil, err
	}
	f, err := os.OpenFile(p, os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		return nil, err
	}
	if err = syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		f.Close()
		return nil, fmt.Errorf("another lifecycle command is running: %w", err)
	}
	return func() { _ = syscall.Flock(int(f.Fd()), syscall.LOCK_UN); _ = f.Close() }, nil
}
func (a *app) load() (manifest, error) {
	m := manifest{Files: map[string]record{}}
	b, _, ok, err := readRegular(filepath.Join(a.state, "manifest.json"))
	if err != nil || !ok {
		return m, err
	}
	if err = json.Unmarshal(b, &m); err != nil {
		return m, fmt.Errorf("invalid ownership manifest: %w", err)
	}
	for _, r := range m.Roots {
		if !filepath.IsAbs(r) || filepath.Clean(r) != r {
			return m, fmt.Errorf("invalid installed root")
		}
	}
	for p := range m.Files {
		if !a.allowed(p, m.Roots) {
			return m, fmt.Errorf("invalid managed path: %s", p)
		}
	}
	if m.Files == nil {
		m.Files = map[string]record{}
	}
	return m, nil
}
func (a *app) allowed(p string, roots []string) bool {
	if !filepath.IsAbs(p) || filepath.Clean(p) != p {
		return false
	}
	if p == a.binary || p == filepath.Join(a.state, "manifest.json") {
		return true
	}
	for _, r := range roots {
		rel, err := filepath.Rel(r, p)
		if err == nil && rel != "." && rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
			return true
		}
	}
	return false
}
func snapshot(p string, after []byte, mode fs.FileMode, remove bool) (change, error) {
	b, m, exists, err := readRegular(p)
	return change{Path: p, Before: b, Exists: exists, BeforeMode: m, After: after, Mode: mode, Remove: remove}, err
}
func matches(c change, b []byte, mode fs.FileMode, exists bool, before bool) bool {
	if before {
		return exists == c.Exists && (!exists || (digest(b) == digest(c.Before) && mode == c.BeforeMode))
	}
	return exists == !c.Remove && (!exists || (digest(b) == digest(c.After) && mode == c.Mode))
}
func (a *app) recover() error {
	p := filepath.Join(a.state, "journal.json")
	b, _, exists, err := readRegular(p)
	if err != nil || !exists {
		return err
	}
	var j journal
	if err = json.Unmarshal(b, &j); err != nil {
		return fmt.Errorf("unreadable recovery journal: %w", err)
	}
	m, err := a.load()
	if err != nil {
		return err
	}
	roots := append(append([]string{}, m.Roots...), a.roots...)
	for _, root := range j.Roots {
		if !filepath.IsAbs(root) || filepath.Clean(root) != root || overlaps(root, a.state) || overlaps(root, a.binary) {
			return fmt.Errorf("invalid recovery root: %s", root)
		}
		roots = append(roots, root)
	}
	for _, c := range j.Changes {
		if !a.allowed(c.Path, roots) {
			return fmt.Errorf("recovery path outside managed roots: %s", c.Path)
		}
	}
	for _, dir := range j.CreatedDirs {
		ancestor := false
		for _, c := range j.Changes {
			if strings.HasPrefix(filepath.Dir(c.Path)+string(filepath.Separator), dir+string(filepath.Separator)) {
				ancestor = true
			}
		}
		if !ancestor || dir == a.home || dir == a.state || dir == string(filepath.Separator) {
			return fmt.Errorf("invalid recovery directory: %s", dir)
		}
		if err := noLinks(dir); err != nil {
			return err
		}
	}
	if !j.Completed {
		// Preflight all paths before restoring any, preserving edits made after interruption.
		for _, c := range j.Changes {
			b, mode, ok, err := readRegular(c.Path)
			if err != nil {
				return err
			}
			if !matches(c, b, mode, ok, true) && !matches(c, b, mode, ok, false) {
				return fmt.Errorf("recovery blocked by changed file %s; preserve journal and resolve manually", c.Path)
			}
		}
		for i := len(j.Changes) - 1; i >= 0; i-- {
			c := j.Changes[i]
			current, mode, exists, readErr := readRegular(c.Path)
			if readErr != nil {
				return readErr
			}
			if matches(c, current, mode, exists, true) {
				continue
			}
			if c.Exists {
				err = atomicWrite(c.Path, c.Before, c.BeforeMode)
			} else {
				err = os.Remove(c.Path)
				if errors.Is(err, os.ErrNotExist) {
					err = nil
				}
			}
			if err != nil {
				return fmt.Errorf("restore %s: %w", c.Path, err)
			}
		}
		for _, dir := range j.CreatedDirs {
			if err := os.Remove(dir); err != nil && !errors.Is(err, os.ErrNotExist) {
				return fmt.Errorf("remove transaction directory %s: %w", dir, err)
			}
		}
	}
	if j.Completed {
		for _, c := range j.Changes {
			if c.Remove {
				for dir := filepath.Dir(c.Path); a.allowed(filepath.Join(dir, "placeholder"), roots) && dir != a.state && dir != filepath.Dir(a.binary); dir = filepath.Dir(dir) {
					boundary := false
					for _, root := range roots {
						if dir == root {
							boundary = true
						}
					}
					if boundary {
						break
					}
					if err := os.Remove(dir); err != nil {
						break
					}
				}
			}
		}
	}
	// Keep the preimages outside skill discovery for manual recovery of old versions.
	if err = noLinks(filepath.Join(a.state, "backups")); err != nil {
		return err
	}
	if err = os.MkdirAll(filepath.Join(a.state, "backups"), 0700); err != nil {
		return err
	}
	dest := filepath.Join(a.state, "backups", fmt.Sprintf("%d.json", time.Now().UnixNano()))
	// Archived backups need preimages only; avoid storing a second copy of a fresh CLI.
	backup := j
	backup.Changes = append([]change(nil), j.Changes...)
	for i := range backup.Changes {
		backup.Changes[i].After = nil
	}
	if err = atomicWrite(dest, encode(backup), 0600); err != nil {
		return err
	}
	if err = os.Remove(p); err != nil {
		return err
	}
	return syncDir(a.state)
}
func (a *app) apply(changes []change) error {
	if len(changes) == 0 {
		return nil
	}
	sort.SliceStable(changes, func(i, j int) bool { return changes[i].Path < changes[j].Path })
	// Ownership manifest is activated last, regardless of its lexical path.
	mp := filepath.Join(a.state, "manifest.json")
	for i, c := range changes {
		if c.Path == mp {
			changes = append(append(changes[:i:i], changes[i+1:]...), c)
			break
		}
	}
	for _, c := range changes {
		b, mode, ok, err := readRegular(c.Path)
		if err != nil {
			return err
		}
		if !matches(c, b, mode, ok, true) {
			return fmt.Errorf("file changed since planning: %s", c.Path)
		}
	}
	p := filepath.Join(a.state, "journal.json")
	m, err := a.load()
	if err != nil {
		return err
	}
	j := journal{Changes: changes, Roots: append(append([]string{}, m.Roots...), a.roots...)}
	missing := map[string]bool{}
	for _, c := range changes {
		if !c.Remove {
			for dir := filepath.Dir(c.Path); dir != filepath.Dir(dir); dir = filepath.Dir(dir) {
				if dir == a.state {
					break
				}
				_, err := os.Lstat(dir)
				if err == nil {
					break
				}
				if !errors.Is(err, os.ErrNotExist) {
					return err
				}
				missing[dir] = true
			}
		}
	}
	for dir := range missing {
		j.CreatedDirs = append(j.CreatedDirs, dir)
	}
	sort.Slice(j.CreatedDirs, func(x, y int) bool { return len(j.CreatedDirs[x]) > len(j.CreatedDirs[y]) })
	if err := atomicWrite(p, encode(j), 0600); err != nil {
		return err
	}
	for i, c := range changes {
		if a.failAfter >= 0 && i == a.failAfter {
			return fmt.Errorf("injected interruption")
		}
		current, mode, exists, err := readRegular(c.Path)
		if err != nil {
			return errors.Join(err, a.recover())
		}
		if !matches(c, current, mode, exists, true) {
			return fmt.Errorf("file changed during transaction: %s; recovery journal retained", c.Path)
		}
		if c.Remove {
			err = os.Remove(c.Path)
			if errors.Is(err, os.ErrNotExist) {
				err = nil
			}
		} else {
			err = atomicWrite(c.Path, c.After, c.Mode)
		}
		if err != nil {
			recovery := a.recover()
			return errors.Join(fmt.Errorf("apply %s: %w", c.Path, err), recovery)
		}
	}
	j.Completed = true
	if err := atomicWrite(p, encode(j), 0600); err != nil {
		return err
	}
	return a.recover()
}
