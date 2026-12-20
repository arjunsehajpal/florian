package cli

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"

	"strings"
	"testing"

	"florian"
)

func fixture(t *testing.T) *app {
	t.Helper()
	t.Setenv("CLAUDE_CONFIG_DIR", "")
	home, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	p, err := florian.Payload()
	if err != nil {
		t.Fatal(err)
	}
	a := &app{home: home, state: filepath.Join(home, "state"), binary: filepath.Join(home, "bin", "florian"), version: "0.2.0", repository: "example/florian", payload: p, executable: func() ([]byte, error) { return []byte("old executable"), nil }, input: strings.NewReader("no\n"), out: io.Discard, failAfter: -1}
	if err = a.selectRoots("both"); err != nil {
		t.Fatal(err)
	}
	a.executablePath = func() (string, error) { return a.binary, nil }
	return a
}
func must(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}
func read(t *testing.T, p string) []byte {
	t.Helper()
	b, err := os.ReadFile(p)
	must(t, err)
	return b
}
func install(t *testing.T, a *app) { t.Helper(); must(t, a.run([]string{"install", "--yes"})) }
func TestInstallRepeatedAndUninstallPreservesData(t *testing.T) {
	a := fixture(t)
	unrelated := filepath.Join(a.roots[0], "other", "SKILL.md")
	must(t, os.MkdirAll(filepath.Dir(unrelated), 0700))
	must(t, os.WriteFile(unrelated, []byte("keep"), 0644))
	install(t, a)
	first := read(t, filepath.Join(a.state, "manifest.json"))
	install(t, a)
	if !bytes.Equal(first, read(t, filepath.Join(a.state, "manifest.json"))) {
		t.Fatal("repeat changed manifest")
	}
	modified := filepath.Join(a.roots[0], "spec", "SKILL.md")
	must(t, os.WriteFile(modified, []byte("my edits"), 0644))
	must(t, a.run([]string{"uninstall", "--yes"}))
	if string(read(t, modified)) != "my edits" || string(read(t, unrelated)) != "keep" {
		t.Fatal("lost user data")
	}
	if _, err := os.Stat(filepath.Join(a.roots[1], "spec", "SKILL.md")); !os.IsNotExist(err) {
		t.Fatal("managed file not removed")
	}
}
func TestInstallConflictAndConfirmation(t *testing.T) {
	a := fixture(t)
	p := filepath.Join(a.roots[1], "spec", "SKILL.md")
	must(t, os.MkdirAll(filepath.Dir(p), 0700))
	must(t, os.WriteFile(p, []byte("unrelated"), 0644))
	if err := a.run([]string{"install", "--yes"}); err == nil {
		t.Fatal("expected conflict")
	}
	if _, err := os.Stat(a.binary); !os.IsNotExist(err) {
		t.Fatal("partial installation")
	}
	must(t, os.Remove(p))
	must(t, os.Remove(filepath.Dir(p)))
	if err := a.run([]string{"install"}); err == nil {
		t.Fatal("expected declined confirmation")
	}
	if _, err := os.Stat(a.binary); !os.IsNotExist(err) {
		t.Fatal("wrote without consent")
	}
}
func TestLegacyMigration(t *testing.T) {
	a := fixture(t)
	for _, r := range a.roots {
		for rel, b := range a.payload {
			p := filepath.Join(r, filepath.FromSlash(rel))
			must(t, os.MkdirAll(filepath.Dir(p), 0700))
			must(t, os.WriteFile(p, b, 0644))
		}
	}
	install(t, a)
	entries, err := os.ReadDir(filepath.Join(a.state, "backups"))
	must(t, err)
	if len(entries) == 0 {
		t.Fatal("no migration backup")
	}
	var j journal
	must(t, json.Unmarshal(read(t, filepath.Join(a.state, "backups", entries[0].Name())), &j))
	count := 0
	for _, c := range j.Changes {
		if c.Exists {
			count++
		}
	}
	if count != 2*len(a.payload) {
		t.Fatalf("backed up %d legacy files", count)
	}
}
func TestModifiedLegacyPreserved(t *testing.T) {
	a := fixture(t)
	p := filepath.Join(a.roots[0], "spec", "SKILL.md")
	must(t, os.MkdirAll(filepath.Dir(p), 0700))
	must(t, os.WriteFile(p, []byte("changed"), 0644))
	if err := a.run([]string{"install", "--yes"}); err == nil {
		t.Fatal("adopted modified legacy")
	}
	if string(read(t, p)) != "changed" {
		t.Fatal("lost edits")
	}
}
func TestUpdateAddsRemovesAndRejectsEdits(t *testing.T) {
	a := fixture(t)
	install(t, a)
	next := map[string][]byte{}
	for p, b := range a.payload {
		if !strings.HasPrefix(p, "spec/") {
			next[p] = b
		}
	}
	next["new/SKILL.md"] = []byte("new skill")
	changes, err := a.plan(next, []byte("new executable"), "0.3.0", a.roots, true)
	must(t, err)
	must(t, a.apply(changes))
	m, err := a.load()
	must(t, err)
	if m.Version != "0.3.0" {
		t.Fatal("version mismatch")
	}
	if _, err = os.Stat(filepath.Join(a.roots[0], "spec", "SKILL.md")); !os.IsNotExist(err) {
		t.Fatal("removed skill survived")
	}
	p := filepath.Join(a.roots[0], "new", "SKILL.md")
	must(t, os.WriteFile(p, []byte("edits"), 0644))
	if _, err = a.plan(next, []byte("new executable"), "0.4.0", a.roots, true); err == nil {
		t.Fatal("overwrote modified skill")
	}
}
func TestNewUpstreamFileDoesNotOverwriteUnowned(t *testing.T) {
	a := fixture(t)
	install(t, a)
	p := filepath.Join(a.roots[0], "spec", "mine.txt")
	must(t, os.WriteFile(p, []byte("user"), 0644))
	a.payload["spec/mine.txt"] = []byte("upstream")
	if _, err := a.plan(a.payload, []byte("new"), "0.3.0", a.roots, true); err == nil {
		t.Fatal("unowned file overwritten")
	}
}
func TestInterruptionAtEveryWriteRecovers(t *testing.T) {
	a := fixture(t)
	install(t, a)
	next := map[string][]byte{}
	for p, b := range a.payload {
		if !strings.HasPrefix(p, "grill-me/") {
			next[p] = b
		}
	}
	next["spec/SKILL.md"] = []byte("upstream change")
	next["new/SKILL.md"] = []byte("new skill")
	changes, err := a.plan(next, []byte("next"), "0.3.0", a.roots, true)
	must(t, err)
	for i := 0; i < len(changes); i++ {
		a.failAfter = i
		if err = a.apply(changes); err == nil {
			t.Fatal("expected interruption")
		}
		must(t, a.recover())
		if string(read(t, a.binary)) != "old executable" {
			t.Fatal("binary not restored")
		}
		m, err := a.load()
		must(t, err)
		if m.Version != "0.2.0" {
			t.Fatal("manifest not restored")
		}
	}
	a.failAfter = -1
	must(t, a.apply(changes))
}
func TestInterruptedFreshInstallRecovers(t *testing.T) {
	a := fixture(t)
	changes, err := a.plan(a.payload, []byte("old executable"), a.version, a.roots, false)
	must(t, err)
	a.failAfter = 3
	if err = a.apply(changes); err == nil {
		t.Fatal("expected interruption")
	}
	must(t, a.recover())
	m, err := a.load()
	must(t, err)
	if len(m.Files) != 0 {
		t.Fatal("unexpected manifest")
	}
	a.failAfter = -1
	install(t, a)
}
func TestRecoveryPreservesPostInterruptionEdits(t *testing.T) {
	a := fixture(t)
	install(t, a)
	a.payload["spec/SKILL.md"] = []byte("next")
	changes, err := a.plan(a.payload, []byte("next"), "0.3.0", a.roots, true)
	must(t, err)
	a.failAfter = 1
	_ = a.apply(changes)
	p := filepath.Join(a.roots[0], "spec", "SKILL.md")
	must(t, os.WriteFile(p, []byte("user changed"), 0644))
	if err = a.recover(); err == nil {
		t.Fatal("recovery overwrote edit")
	}
	if string(read(t, p)) != "user changed" {
		t.Fatal("lost edit")
	}
}
func TestSymlinkAndOverlapRefused(t *testing.T) {
	a := fixture(t)
	root := a.roots[0]
	outside := t.TempDir()
	must(t, os.MkdirAll(filepath.Dir(a.roots[0]), 0700))
	must(t, os.Symlink(outside, a.roots[0]))
	if err := a.run([]string{"install", "--yes"}); err == nil {
		t.Fatal("followed symlink")
	}
	must(t, os.Remove(root))
	t.Setenv("CLAUDE_CONFIG_DIR", filepath.Join(a.home, ".agents"))
	if err := a.selectRoots("both"); err == nil {
		t.Fatal("overlap accepted")
	}
}
func TestLockAndDevNoMutation(t *testing.T) {
	a := fixture(t)
	unlock, err := a.lock()
	must(t, err)
	if _, err = a.lock(); err == nil {
		t.Fatal("concurrent lock succeeded")
	}
	unlock()
	for _, h := range []string{"codex", "claude"} {
		if err = a.run([]string{"dev", h}); err == nil {
			t.Fatal("unverified dev launched")
		}
	}
	if _, err = os.Stat(a.binary); !os.IsNotExist(err) {
		t.Fatal("dev changed stable installation")
	}
}
func TestChecksumAndSemver(t *testing.T) {
	for _, name := range []string{"wrong", "duplicate", "truncated"} {
		t.Run(name, func(t *testing.T) {
			b := []byte("binary")
			line := digest(b) + "  asset\n"
			checks := line
			if name == "wrong" {
				b = []byte("corrupt")
			}
			if name == "duplicate" {
				checks += line
			}
			if name == "truncated" {
				checks = "abc asset\n"
			}
			if verifyChecksum([]byte(checks), "asset", b) == nil {
				t.Fatal("accepted corrupt checksums")
			}
		})
	}
	must(t, verifyChecksum([]byte(digest([]byte("binary"))+"  asset\n"), "asset", []byte("binary")))
	for _, v := range []string{"0.3.0-beta", "1.2", "01.2.3"} {
		if _, err := compareVersions("0.2.0", v); err == nil {
			t.Fatal("accepted invalid version")
		}
	}
	if n, err := compareVersions("0.2.0", "v0.3.0"); err != nil || n != 1 {
		t.Fatal("bad version ordering")
	}
}
func TestUpdateCheckNetworkFailureAndCorruption(t *testing.T) {
	a := fixture(t)
	install(t, a)
	before := read(t, filepath.Join(a.state, "manifest.json"))
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/repos/example/florian/releases/latest":
			fmt.Fprintf(w, `{"tag_name":"v0.3.0","assets":[{"name":"florian_%s_%s","browser_download_url":%q},{"name":"checksums.txt","browser_download_url":%q}]}`, runtime.GOOS, runtime.GOARCH, a.api+"/binary", a.api+"/checksums")
		case "/binary":
			fmt.Fprint(w, "corrupted")
		case "/checksums":
			fmt.Fprintf(w, "%s  florian_%s_%s\n", digest([]byte("good")), runtime.GOOS, runtime.GOARCH)
		default:
			http.Error(w, "failed", 500)
		}
	}))
	defer server.Close()
	a.api = server.URL
	if err := a.run([]string{"update", "--check"}); err == nil {
		t.Fatal("corrupted release accepted")
	}
	if !bytes.Equal(before, read(t, filepath.Join(a.state, "manifest.json"))) {
		t.Fatal("check changed installation")
	}
	a.api = server.URL + "/bad"
	if err := a.run([]string{"update", "--check"}); err == nil {
		t.Fatal("network error ignored")
	}
}

func TestVerifiedUpdateCheckAndApply(t *testing.T) {
	a := fixture(t)
	install(t, a)
	next := map[string][]byte{}
	for p, b := range a.payload {
		next[p] = b
	}
	next["spec/SKILL.md"] = []byte("changed upstream")
	next["new/SKILL.md"] = []byte("new skill")
	payload := encode(bundle{Version: "0.3.0", OS: runtime.GOOS, Arch: runtime.GOARCH, Files: next})
	// A deterministic executable fixture exposes the same payload protocol as release binaries.
	candidate := []byte("#!/bin/sh\nprintf '%s' '" + strings.ReplaceAll(string(payload), "'", "'\\''") + "'\n")
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/repos/example/florian/releases/latest":
			fmt.Fprintf(w, `{"tag_name":"v0.3.0","assets":[{"name":"florian_%s_%s","browser_download_url":%q},{"name":"checksums.txt","browser_download_url":%q}]}`, runtime.GOOS, runtime.GOARCH, a.api+"/binary", a.api+"/checksums")
		case "/binary":
			_, _ = w.Write(candidate)
		case "/checksums":
			fmt.Fprintf(w, "%s  florian_%s_%s\n", digest(candidate), runtime.GOOS, runtime.GOARCH)
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()
	a.api = server.URL
	before := read(t, filepath.Join(a.state, "manifest.json"))
	must(t, a.run([]string{"update", "--check"}))
	if !bytes.Equal(before, read(t, filepath.Join(a.state, "manifest.json"))) {
		t.Fatal("check mutated manifest")
	}
	if err := a.run([]string{"update"}); err == nil {
		t.Fatal("updated without consent")
	}
	if string(read(t, a.binary)) != "old executable" {
		t.Fatal("declined update changed binary")
	}
	must(t, a.run([]string{"update", "--yes"}))
	if !bytes.Equal(candidate, read(t, a.binary)) {
		t.Fatal("binary not updated")
	}
	m, err := a.load()
	must(t, err)
	if m.Version != "0.3.0" {
		t.Fatal("manifest not activated")
	}
	for p, r := range m.Files {
		if digest(read(t, p)) != r.Hash {
			t.Fatalf("inconsistent payload: %s", p)
		}
	}
}
func TestHarnessSelectionAndCustomDirectory(t *testing.T) {
	a := fixture(t)
	custom := filepath.Join(a.home, "custom claude")
	t.Setenv("CLAUDE_CONFIG_DIR", custom)
	must(t, a.run([]string{"install", "--harness", "claude", "--yes"}))
	if _, err := os.Stat(filepath.Join(a.home, ".agents", "skills")); !os.IsNotExist(err) {
		t.Fatal("codex installed unexpectedly")
	}
	if len(read(t, filepath.Join(custom, "skills", "spec", "SKILL.md"))) == 0 {
		t.Fatal("custom root ignored")
	}
}
func TestDoctorOfflineDoesNotModifyInstallation(t *testing.T) {
	a := fixture(t)
	install(t, a)
	before := read(t, filepath.Join(a.state, "manifest.json"))
	must(t, os.Remove(filepath.Join(a.roots[0], "spec", "SKILL.md")))
	if err := a.doctor(); err == nil {
		t.Fatal("missing artifact not reported")
	}
	if !bytes.Equal(before, read(t, filepath.Join(a.state, "manifest.json"))) {
		t.Fatal("doctor mutated state")
	}
}

func TestWriteFailureAutomaticallyRestoresPreviousVersion(t *testing.T) {
	a := fixture(t)
	install(t, a)
	// POSIX directory permissions cause a real write failure after earlier writes.
	blocked := filepath.Join(a.roots[1], "blocked")
	must(t, os.Mkdir(blocked, 0700))
	must(t, os.Chmod(blocked, 0500))
	defer os.Chmod(blocked, 0700)
	next := map[string][]byte{}
	for p, b := range a.payload {
		next[p] = b
	}
	next["blocked/SKILL.md"] = []byte("new skill")
	// Plan directly to exercise a write failure rather than unowned-directory policy.
	changes, err := a.plan(a.payload, []byte("next"), "0.3.0", a.roots, true)
	must(t, err)
	c, err := snapshot(filepath.Join(blocked, "SKILL.md"), []byte("new skill"), 0644, false)
	must(t, err)
	changes = append(changes, c)
	err = a.apply(changes)
	if err == nil {
		t.Fatal("expected permission failure")
	}
	if string(read(t, a.binary)) != "old executable" {
		t.Fatal("failed update did not restore binary")
	}
	if _, err = os.Stat(filepath.Join(a.state, "journal.json")); !os.IsNotExist(err) {
		t.Fatal("rollback left pending journal")
	}
	m, err := a.load()
	must(t, err)
	if m.Version != "0.2.0" {
		t.Fatal("failed update changed version")
	}
}
func TestRecoveryUsesRecordedDestinations(t *testing.T) {
	a := fixture(t)
	changes, err := a.plan(a.payload, []byte("first"), a.version, a.roots, false)
	must(t, err)
	a.failAfter = 3
	if err = a.apply(changes); err == nil {
		t.Fatal("expected interruption")
	}
	a.roots = nil
	must(t, a.recover())
}
