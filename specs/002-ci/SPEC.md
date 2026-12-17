---
id: "002"
title: Repository CI
status: in-progress
revision: 1
approved_revision: 1
depends_on: []
---

# Repository CI

## Scope and approval

Approved on 17 December 2026 by the user's request to write the discussed small GitHub Actions pipeline. Run on pull requests, pushes to main and manual dispatch. No publishing, deployment, Git automation or Python dependencies.

## Design and acceptance

- Check POSIX shell syntax and run isolated installer tests on Linux and macOS.
- Run ShellCheck on Linux and validate each skill's frontmatter name and description. Names must match their unique directory names.
- Check local Markdown file links and fragments with the Rust-based lychee checker; do not request external URLs.
- Use read-only repository permissions, disable persisted checkout credentials, cancel superseded runs and limit job duration.
- Existing installer behavior remains unchanged. Model behavior continues to require the manual handover exercise.

## Verification

Local checks and hosted execution are reported separately. GitHub-hosted execution and required-check configuration remain pending until the workflow is pushed and run.
