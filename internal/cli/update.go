package cli

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"time"
)

type bundle struct {
	Version string            `json:"version"`
	OS      string            `json:"os"`
	Arch    string            `json:"arch"`
	Files   map[string][]byte `json:"files"`
}
type release struct {
	Tag        string `json:"tag_name"`
	Draft      bool   `json:"draft"`
	Prerelease bool   `json:"prerelease"`
	Assets     []struct {
		Name string `json:"name"`
		URL  string `json:"browser_download_url"`
	} `json:"assets"`
}

var stablePattern = regexp.MustCompile(`^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$`)

func compareVersions(current, next string) (int, error) {
	if !stablePattern.MatchString(current) || !stablePattern.MatchString(next) {
		return 0, fmt.Errorf("updates require stable semantic versions (current %q, available %q)", current, next)
	}
	c := strings.Split(strings.TrimPrefix(current, "v"), ".")
	n := strings.Split(strings.TrimPrefix(next, "v"), ".")
	for i := range c {
		x, err := strconv.ParseUint(c[i], 10, 64)
		if err != nil {
			return 0, err
		}
		y, err := strconv.ParseUint(n[i], 10, 64)
		if err != nil {
			return 0, err
		}
		if x < y {
			return 1, nil
		}
		if x > y {
			return -1, nil
		}
	}
	return 0, nil
}
func (a *app) fetch(raw string, limit int64) ([]byte, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, err
	}
	if u.Scheme != "https" && !(strings.HasPrefix(a.api, "http://127.0.0.1:") && u.Scheme == "http" && u.Host == strings.TrimPrefix(a.api, "http://")) {
		return nil, fmt.Errorf("HTTPS required: %s", raw)
	}
	client := http.Client{Timeout: 30 * time.Second, CheckRedirect: func(req *http.Request, via []*http.Request) error {
		if len(via) > 5 {
			return fmt.Errorf("too many redirects")
		}
		if req.URL.Scheme != "https" {
			return fmt.Errorf("insecure redirect refused")
		}
		return nil
	}}
	req, err := http.NewRequest(http.MethodGet, raw, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", "florian/"+a.version)
	req.Header.Set("Accept", "application/vnd.github+json")
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("download %s: HTTP %d", u.Host, resp.StatusCode)
	}
	b, err := io.ReadAll(io.LimitReader(resp.Body, limit+1))
	if err != nil {
		return nil, err
	}
	if int64(len(b)) > limit {
		return nil, fmt.Errorf("release response exceeds size limit")
	}
	return b, nil
}
func (a *app) latest() (release, error) {
	var r release
	if !regexp.MustCompile(`^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$`).MatchString(a.repository) {
		return r, fmt.Errorf("release repository is not configured; use a release build or build with -X main.repository=OWNER/REPOSITORY")
	}
	b, err := a.fetch(a.api+"/repos/"+a.repository+"/releases/latest", 2<<20)
	if err != nil {
		return r, err
	}
	if err = json.Unmarshal(b, &r); err != nil {
		return r, err
	}
	if r.Draft || r.Prerelease || !stablePattern.MatchString(r.Tag) || !strings.HasPrefix(r.Tag, "v") {
		return r, fmt.Errorf("release is not a stable vMAJOR.MINOR.PATCH tag")
	}
	return r, nil
}
func (a *app) update(check, yes bool) error {
	if _, _, pending, err := readRegular(filepath.Join(a.state, "journal.json")); err != nil {
		return err
	} else if pending {
		return fmt.Errorf("pending recovery; run install to recover before checking updates")
	}
	m, err := a.load()
	if err != nil {
		return err
	}
	if m.Version != "" && strings.TrimPrefix(m.Version, "v") != strings.TrimPrefix(a.version, "v") {
		return fmt.Errorf("running executable differs from installed version; restart %s after recovery", a.binary)
	}
	r, err := a.latest()
	if err != nil {
		return err
	}
	fmt.Fprintf(a.out, "Current CLI: %s\nInstalled payload: %s\nAvailable: %s\n", a.version, m.Version, r.Tag)
	cmp, err := compareVersions(a.version, r.Tag)
	if err != nil {
		return err
	}
	if cmp <= 0 {
		fmt.Fprintln(a.out, "No newer stable release.")
		return nil
	}
	if len(m.Files) == 0 {
		return fmt.Errorf("install this executable before updating")
	}
	p, err := a.executablePath()
	if err != nil {
		return err
	}
	p, err = filepath.EvalSymlinks(p)
	if err != nil {
		return err
	}
	if !check && p != a.binary {
		return fmt.Errorf("run the managed executable %s to apply updates", a.binary)
	}
	asset := fmt.Sprintf("florian_%s_%s", runtime.GOOS, runtime.GOARCH)
	urls := map[string]string{}
	for _, v := range r.Assets {
		if _, exists := urls[v.Name]; exists {
			return fmt.Errorf("duplicate release asset %s", v.Name)
		}
		urls[v.Name] = v.URL
	}
	if urls[asset] == "" || urls["checksums.txt"] == "" {
		return fmt.Errorf("release missing %s or checksums.txt", asset)
	}
	checks, err := a.fetch(urls["checksums.txt"], 1<<20)
	if err != nil {
		return err
	}
	binary, err := a.fetch(urls[asset], 64<<20)
	if err != nil {
		return err
	}
	if err = verifyChecksum(checks, asset, binary); err != nil {
		return err
	}
	fmt.Fprintln(a.out, "Checksum verified over HTTPS. Publisher signatures are not verified in this version.")
	dir, err := os.MkdirTemp("", "florian-update-*")
	if err != nil {
		return err
	}
	defer os.RemoveAll(dir)
	candidate := filepath.Join(dir, "florian")
	if err = os.WriteFile(candidate, binary, 0700); err != nil {
		return err
	}
	cmd := exec.Command(candidate, "_payload")
	var out limitedOutput
	cmd.Stdout = &out
	cmd.Stderr = io.Discard
	done := make(chan error, 1)
	if err = cmd.Start(); err != nil {
		return fmt.Errorf("candidate cannot run on this platform: %w", err)
	}
	go func() { done <- cmd.Wait() }()
	select {
	case err = <-done:
	case <-time.After(10 * time.Second):
		_ = cmd.Process.Kill()
		<-done
		return fmt.Errorf("candidate payload inspection timed out")
	}
	if err != nil {
		return fmt.Errorf("candidate payload inspection failed: %w", err)
	}
	var b bundle
	if err = json.Unmarshal(out.Bytes(), &b); err != nil {
		return fmt.Errorf("invalid candidate payload: %w", err)
	}
	if strings.TrimPrefix(b.Version, "v") != strings.TrimPrefix(r.Tag, "v") || b.OS != runtime.GOOS || b.Arch != runtime.GOARCH || len(b.Files) == 0 {
		return fmt.Errorf("candidate version/platform/payload mismatch")
	}
	for rel := range b.Files {
		if !validRelative(rel) {
			return fmt.Errorf("invalid candidate path %q", rel)
		}
	}
	changes, err := a.plan(b.Files, binary, b.Version, m.Roots, true)
	if err != nil {
		return err
	}
	if check {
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
		fmt.Fprintln(a.out, "Check only; no installation files changed.")
		return nil
	}
	return a.confirmApply(changes, yes)
}
func verifyChecksum(checks []byte, name string, b []byte) error {
	found := 0
	expected := ""
	for _, line := range strings.Split(string(checks), "\n") {
		f := strings.Fields(line)
		if len(f) == 2 && strings.TrimPrefix(f[1], "*") == name {
			found++
			expected = f[0]
		}
	}
	if found != 1 || expected != digest(b) {
		return fmt.Errorf("checksum verification failed for %s; installation unchanged", name)
	}
	return nil
}

type limitedOutput struct{ bytes.Buffer }

func (b *limitedOutput) Write(p []byte) (int, error) {
	if b.Len()+len(p) > 16<<20 {
		return 0, fmt.Errorf("candidate payload too large")
	}
	return b.Buffer.Write(p)
}
