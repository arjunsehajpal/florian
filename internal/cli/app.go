package cli

import (
	"bufio"
	"bytes"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strings"

	"florian"
)

type app struct {
	home, state, binary, version, repository string
	roots                                    []string
	payload                                  map[string][]byte
	executable                               func() ([]byte, error)
	executablePath                           func() (string, error)
	input                                    io.Reader
	out                                      io.Writer
	failAfter                                int
	api                                      string
}

func Run(args []string, version, repository string) error {
	home, err := os.UserHomeDir()
	if err != nil {
		return err
	}
	home, err = filepath.EvalSymlinks(home)
	if err != nil {
		return err
	}
	data := os.Getenv("XDG_DATA_HOME")
	if data == "" {
		data = filepath.Join(home, ".local", "share")
	}
	if !filepath.IsAbs(data) {
		return fmt.Errorf("XDG_DATA_HOME must be absolute")
	}
	payload, err := florian.Payload()
	if err != nil {
		return err
	}
	a := app{home: home, state: filepath.Join(data, "florian"), binary: filepath.Join(home, ".local", "bin", "florian"), version: version, repository: repository, payload: payload, input: os.Stdin, out: os.Stdout, failAfter: -1, api: "https://api.github.com"}
	if overlaps(a.state, a.binary) {
		return fmt.Errorf("state directory overlaps managed executable")
	}
	a.executablePath = os.Executable
	a.executable = func() ([]byte, error) {
		p, err := os.Executable()
		if err != nil {
			return nil, err
		}
		return os.ReadFile(p)
	}
	return a.run(args)
}
func (a *app) root(h string) (string, error) {
	if h == "codex" {
		return filepath.Join(a.home, ".agents", "skills"), nil
	}
	if h == "claude" {
		p := os.Getenv("CLAUDE_CONFIG_DIR")
		if p == "" {
			p = filepath.Join(a.home, ".claude")
		}
		if !filepath.IsAbs(p) {
			return "", fmt.Errorf("CLAUDE_CONFIG_DIR must be absolute")
		}
		return filepath.Join(filepath.Clean(p), "skills"), nil
	}
	return "", fmt.Errorf("unknown harness %q; choose codex, claude or both", h)
}
func (a *app) selectRoots(h string) error {
	hs := []string{h}
	if h == "both" {
		hs = []string{"codex", "claude"}
	}
	a.roots = nil
	for _, h := range hs {
		r, err := a.root(h)
		if err != nil {
			return err
		}
		if err = noLinks(r); err != nil {
			return err
		}
		if overlaps(r, a.state) || overlaps(r, a.binary) {
			return fmt.Errorf("harness destination overlaps Florian state or executable: %s", r)
		}
		for _, old := range a.roots {
			if r == old || strings.HasPrefix(r, old+string(filepath.Separator)) || strings.HasPrefix(old, r+string(filepath.Separator)) {
				return fmt.Errorf("overlapping harness destinations: %s and %s", old, r)
			}
		}
		a.roots = append(a.roots, r)
	}
	return nil
}

func overlaps(a, b string) bool {
	return a == b || strings.HasPrefix(a, b+string(filepath.Separator)) || strings.HasPrefix(b, a+string(filepath.Separator))
}
func (a *app) run(args []string) error {
	if len(args) == 0 {
		args = []string{"help"}
	}
	command := args[0]
	if command == "help" || command == "--help" || command == "-h" {
		fmt.Fprintln(a.out, "Florian — Markdown workflows and installation lifecycle\n\nCommands:\n  install [--harness codex|claude|both] [--yes]\n  update [--check] [--yes]\n  uninstall [--harness codex|claude|both] [--yes]\n  version\n  doctor\n  dev codex|claude (isolation pending; no changes made)\n  help\n\nInstall defaults to both harnesses and copies this executable to ~/.local/bin/florian.\nAdd ~/.local/bin to PATH yourself. Updates use the release repository embedded at build time.")
		return nil
	}
	if command == "version" {
		if len(args) != 1 {
			return fmt.Errorf("version takes no arguments")
		}
		fmt.Fprintln(a.out, a.version)
		return nil
	}
	if command == "_payload" {
		if len(args) != 1 {
			return fmt.Errorf("invalid payload invocation")
		}
		_, err := a.out.Write(encode(bundle{Version: a.version, OS: runtime.GOOS, Arch: runtime.GOARCH, Files: a.payload}))
		return err
	}
	if command == "dev" {
		if len(args) != 2 || (args[1] != "codex" && args[1] != "claude") {
			return fmt.Errorf("usage: florian dev codex|claude")
		}
		return fmt.Errorf("development isolation for %s is not yet verified; stable skills and configuration were left unchanged (see specs/STATUS.md Open Issues)", args[1])
	}
	if command == "doctor" {
		if len(args) != 1 {
			return fmt.Errorf("doctor takes no arguments")
		}
		return a.doctor()
	}
	if command != "install" && command != "uninstall" && command != "update" {
		return fmt.Errorf("unknown command %q; run florian help", command)
	}
	flags := flag.NewFlagSet(command, flag.ContinueOnError)
	flags.SetOutput(a.out)
	yes := flags.Bool("yes", false, "confirm the displayed plan")
	harness := "both"
	check := false
	if command == "update" {
		flags.BoolVar(&check, "check", false, "check without applying")
	} else {
		flags.StringVar(&harness, "harness", "both", "codex, claude or both")
	}
	if err := flags.Parse(args[1:]); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return nil
		}
		return err
	}
	if flags.NArg() != 0 {
		return fmt.Errorf("unexpected arguments: %s", strings.Join(flags.Args(), " "))
	}
	if command != "update" {
		if err := a.selectRoots(harness); err != nil {
			return err
		}
	}
	if check {
		return a.update(true, *yes)
	}
	unlock, err := a.lock()
	if err != nil {
		return err
	}
	defer unlock()
	if err = a.recover(); err != nil {
		return fmt.Errorf("pending recovery: %w", err)
	}
	if command == "update" {
		return a.update(false, *yes)
	}
	if command == "uninstall" {
		return a.uninstall(*yes)
	}
	binary, err := a.executable()
	if err != nil {
		return err
	}
	changes, err := a.plan(a.payload, binary, a.version, a.roots, false)
	if err != nil {
		return err
	}
	return a.confirmApply(changes, *yes)
}
func (a *app) confirmApply(changes []change, yes bool) error {
	if len(changes) == 0 {
		fmt.Fprintln(a.out, "Already up to date; no changes.")
		return nil
	}
	for _, c := range changes {
		verb := "add"
		if c.Exists {
			verb = "replace"
		}
		if c.Remove {
			verb = "remove"
		}
		fmt.Fprintf(a.out, "%s %s\n", verb, c.Path)
	}
	fmt.Fprintf(a.out, "Recovery backups: %s\n", filepath.Join(a.state, "backups"))
	if !yes {
		fmt.Fprint(a.out, "Apply these changes? [y/N] ")
		line, err := bufio.NewReader(a.input).ReadString('\n')
		if err != nil && err != io.EOF {
			return err
		}
		if strings.TrimSpace(strings.ToLower(line)) != "y" && strings.TrimSpace(strings.ToLower(line)) != "yes" {
			return fmt.Errorf("cancelled; no installation files changed")
		}
	}
	if err := a.apply(changes); err != nil {
		return err
	}
	fmt.Fprintln(a.out, "Done. Project files were not changed.")
	return nil
}
func (a *app) plan(payload map[string][]byte, binary []byte, version string, roots []string, updating bool) ([]change, error) {
	m, err := a.load()
	if err != nil {
		return nil, err
	}
	if !updating && len(m.Files) > 0 && m.Version != version {
		return nil, fmt.Errorf("installed version %s differs from this executable %s; use the managed executable's update command", m.Version, version)
	}
	if updating {
		roots = m.Roots
	}
	next := manifest{Version: version, Roots: append([]string{}, m.Roots...), Files: map[string]record{}}
	for p, r := range m.Files {
		next.Files[p] = r
	}
	desired := map[string][]byte{a.binary: binary}
	adopted := map[string]bool{}
	modes := map[string]os.FileMode{a.binary: 0755}
	for _, root := range roots {
		if err = noLinks(root); err != nil {
			return nil, err
		}
		if root == a.state || strings.HasPrefix(root, a.state+string(filepath.Separator)) || strings.HasPrefix(a.state, root+string(filepath.Separator)) {
			return nil, fmt.Errorf("state and skill paths overlap")
		}
		found := false
		for _, r := range next.Roots {
			if root == r {
				found = true
			}
			if root != r && (strings.HasPrefix(root, r+string(filepath.Separator)) || strings.HasPrefix(r, root+string(filepath.Separator))) {
				return nil, fmt.Errorf("overlapping managed roots")
			}
		}
		if !found {
			next.Roots = append(next.Roots, root)
		}
		for rel, b := range payload {
			if !validRelative(rel) {
				return nil, fmt.Errorf("unsafe payload path %q", rel)
			}
			p := filepath.Join(root, filepath.FromSlash(rel))
			desired[p] = b
			modes[p] = 0644
		}
		// Existing unowned skill directories must match the complete V0.1 fingerprint.
		skills := map[string]bool{}
		for rel := range payload {
			skills[strings.Split(rel, "/")[0]] = true
		}
		for name := range skills {
			dir := filepath.Join(root, name)
			owned := false
			for p := range m.Files {
				if strings.HasPrefix(p, dir+string(filepath.Separator)) {
					owned = true
				}
			}
			if owned {
				continue
			}
			if _, err = os.Lstat(dir); errors.Is(err, os.ErrNotExist) {
				continue
			}
			if err != nil {
				return nil, err
			}
			if err = a.legacy(dir, name); err != nil {
				return nil, err
			}
			fmt.Fprintf(a.out, "Migrate exact V0.1 skill with backup: %s\n", dir)
			for rel := range florian.Legacy() {
				if strings.HasPrefix(rel, name+"/") {
					adopted[filepath.Join(root, filepath.FromSlash(rel))] = true
				}
			}
		}
	}
	var changes []change
	for p, b := range desired {
		c, err := snapshot(p, b, modes[p], false)
		if err != nil {
			return nil, err
		}
		r, owned := m.Files[p]
		if owned && (!c.Exists || digest(c.Before) != r.Hash || c.BeforeMode != r.Mode) {
			return nil, fmt.Errorf("managed file changed or missing: %s; preserve or restore it before updating", p)
		}
		if !owned && p == a.binary && c.Exists {
			return nil, fmt.Errorf("unowned executable at %s; move it aside before installation", p)
		}
		if !owned && c.Exists && p != a.binary && !adopted[p] {
			return nil, fmt.Errorf("unowned file conflicts with new payload: %s", p)
		}
		next.Files[p] = record{Hash: digest(b), Mode: modes[p]}
		if !c.Exists || !bytes.Equal(c.Before, b) || c.BeforeMode != c.Mode || (!owned && c.Exists) {
			changes = append(changes, c)
		}
	}
	for p, r := range m.Files {
		if _, ok := desired[p]; ok {
			continue
		}
		selected := false
		for _, root := range roots {
			if strings.HasPrefix(p, root+string(filepath.Separator)) {
				selected = true
			}
		}
		if !selected {
			continue
		}
		c, err := snapshot(p, nil, 0, true)
		if err != nil {
			return nil, err
		}
		if !c.Exists || digest(c.Before) != r.Hash || c.BeforeMode != r.Mode {
			return nil, fmt.Errorf("removed upstream file has local changes: %s", p)
		}
		changes = append(changes, c)
		delete(next.Files, p)
	}
	sort.Strings(next.Roots)
	mp := filepath.Join(a.state, "manifest.json")
	mc, err := snapshot(mp, encode(next), 0600, false)
	if err != nil {
		return nil, err
	}
	if !bytes.Equal(mc.Before, mc.After) {
		changes = append(changes, mc)
	}
	sort.Slice(changes, func(i, j int) bool { return changes[i].Path < changes[j].Path })
	return changes, nil
}
func validRelative(p string) bool {
	return p != "" && !strings.Contains(p, "\\") && !strings.ContainsRune(p, 0) && !strings.HasPrefix(p, "/") && filepath.ToSlash(filepath.Clean(p)) == p && p != ".." && !strings.HasPrefix(p, "../") && strings.Contains(p, "/")
}
func (a *app) legacy(dir, name string) error {
	expected := florian.Legacy()
	seen := 0
	err := filepath.WalkDir(dir, func(p string, d os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			return nil
		}
		b, _, ok, err := readRegular(p)
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(dir, p)
		if err != nil {
			return err
		}
		hash, known := expected[name+"/"+filepath.ToSlash(rel)]
		if !ok || !known || digest(b) != hash {
			return fmt.Errorf("unowned or modified skill: %s; leave it untouched and move it aside manually", p)
		}
		seen++
		return nil
	})
	if err != nil {
		return err
	}
	count := 0
	for p := range expected {
		if strings.HasPrefix(p, name+"/") {
			count++
		}
	}
	if count == 0 || seen != count {
		return fmt.Errorf("incomplete or unrelated skill: %s", dir)
	}
	return nil
}
func (a *app) uninstall(yes bool) error {
	m, err := a.load()
	if err != nil {
		return err
	}
	next := m
	next.Files = map[string]record{}
	var changes []change
	all := true
	for _, r := range m.Roots {
		found := false
		for _, s := range a.roots {
			if r == s {
				found = true
			}
		}
		if !found {
			all = false
		}
	}
	for p, r := range m.Files {
		selected := p == a.binary && all
		for _, root := range a.roots {
			if strings.HasPrefix(p, root+string(filepath.Separator)) {
				selected = true
			}
		}
		if !selected {
			next.Files[p] = r
			continue
		}
		c, err := snapshot(p, nil, 0, true)
		if err != nil {
			return err
		}
		if c.Exists && (digest(c.Before) != r.Hash || c.BeforeMode != r.Mode) {
			fmt.Fprintf(a.out, "Preserve modified file (ownership retained): %s\n", p)
			next.Files[p] = r
			continue
		}
		if c.Exists {
			changes = append(changes, c)
		}
	}
	next.Roots = nil
	for _, root := range m.Roots {
		for p := range next.Files {
			if strings.HasPrefix(p, root+string(filepath.Separator)) {
				next.Roots = append(next.Roots, root)
				break
			}
		}
	}
	mp := filepath.Join(a.state, "manifest.json")
	c, err := snapshot(mp, encode(next), 0600, false)
	if err != nil {
		return err
	}
	if !bytes.Equal(c.Before, c.After) {
		changes = append(changes, c)
	}
	return a.confirmApply(changes, yes)
}
func (a *app) doctor() error {
	fmt.Fprintf(a.out, "CLI version: %s\nManaged binary: %s\nState: %s\n", a.version, a.binary, a.state)
	m, err := a.load()
	if err != nil {
		return err
	}
	var problems []error
	if len(m.Files) == 0 {
		problems = append(problems, fmt.Errorf("no managed installation"))
	}
	if m.Version != "" {
		fmt.Fprintln(a.out, "Installed version:", m.Version)
		if m.Version != a.version {
			problems = append(problems, fmt.Errorf("running and installed versions differ"))
		}
	}
	for _, h := range []string{"codex", "claude"} {
		r, err := a.root(h)
		if err != nil {
			return err
		}
		fmt.Fprintf(a.out, "%s skill discovery path: %s\n", h, r)
		if p, err := exec.LookPath(h); err != nil {
			problems = append(problems, fmt.Errorf("%s executable not available", h))
		} else {
			fmt.Fprintln(a.out, h, "executable:", p)
		}
	}
	for _, r := range m.Roots {
		fmt.Fprintln(a.out, "Registered skill path:", r)
	}
	for p, r := range m.Files {
		b, mode, ok, err := readRegular(p)
		if err != nil {
			problems = append(problems, err)
		} else if !ok || digest(b) != r.Hash || mode != r.Mode {
			problems = append(problems, fmt.Errorf("missing or changed: %s", p))
		}
	}
	if _, _, exists, err := readRegular(filepath.Join(a.state, "journal.json")); err != nil {
		problems = append(problems, err)
	} else if exists {
		problems = append(problems, fmt.Errorf("unfinished transaction; next mutating command attempts recovery"))
	}
	if len(problems) > 0 {
		return errors.Join(problems...)
	}
	fmt.Fprintln(a.out, "Installation integrity OK.")
	return nil
}
