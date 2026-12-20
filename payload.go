package florian

import (
	"embed"
	"encoding/json"

	"fmt"
	"io/fs"
	"path"
	"strings"
)

//go:embed skills templates
var content embed.FS

// Payload discovers skill names and makes their supporting files self-contained.
func Payload() (map[string][]byte, error) {
	files := map[string][]byte{}
	names := map[string]bool{}
	err := fs.WalkDir(content, "skills", func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() || path.Base(p) != "SKILL.md" {
			return nil
		}
		name := path.Base(path.Dir(p))
		b, err := content.ReadFile(p)
		if err != nil {
			return err
		}
		lines := strings.Split(string(b), "\n")
		if len(lines) < 4 || lines[0] != "---" {
			return fmt.Errorf("invalid metadata: %s", p)
		}
		found, description, closed := 0, 0, false
		for _, line := range lines[1:] {
			if line == "---" {
				closed = true
				break
			}
			if strings.HasPrefix(line, "name:") {
				found++
				if line != "name: "+name {
					return fmt.Errorf("name mismatch: %s", p)
				}
			}
			if strings.HasPrefix(line, "description: ") && strings.TrimSpace(strings.TrimPrefix(line, "description:")) != "" {
				description++
			}
		}
		if !closed || found != 1 || description != 1 || names[name] {
			return fmt.Errorf("invalid or duplicate metadata: %s", p)
		}
		names[name] = true
		return nil
	})
	if err != nil {
		return nil, err
	}
	if len(names) == 0 {
		return nil, fmt.Errorf("no embedded skills")
	}
	err = fs.WalkDir(content, "skills", func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			return nil
		}
		rel := strings.TrimPrefix(p, "skills/")
		root := strings.Split(rel, "/")[0]
		if !names[root] {
			return fmt.Errorf("support file without skill: %s", p)
		}
		b, err := content.ReadFile(p)
		files[rel] = b
		return err
	})
	if err != nil {
		return nil, err
	}
	// These are template consumers, not a fixed list of skills to discover.
	for _, consumer := range []string{"florian-init", "spec"} {
		if !names[consumer] {
			continue
		}
		entries, err := fs.ReadDir(content, "templates")
		if err != nil {
			return nil, err
		}
		for _, e := range entries {
			if e.IsDir() {
				return nil, fmt.Errorf("unexpected template directory")
			}
			if consumer == "spec" && e.Name() != "SPEC.md" {
				continue
			}
			b, err := content.ReadFile("templates/" + e.Name())
			if err != nil {
				return nil, err
			}
			files[consumer+"/templates/"+e.Name()] = b
		}
	}
	return files, nil
}

//go:embed legacy-v01.json
var legacyJSON []byte

// Legacy contains immutable fingerprints of the original V0.1 installation.
func Legacy() map[string]string {
	var hashes map[string]string
	if err := json.Unmarshal(legacyJSON, &hashes); err != nil {
		panic(err)
	}
	return hashes
}
