#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
version=${1:-0.2.0-dev}
repository=${2:-}
output=${3:-dist}
# Keep linker values constrained even when invoked outside CI.
case "$version" in *[!0-9A-Za-z.+-]*|'') echo 'Invalid version' >&2; exit 2 ;; esac
case "$repository" in *[!0-9A-Za-z_./-]*) echo 'Invalid repository' >&2; exit 2 ;; esac
mkdir -p "$output"
for platform in darwin/arm64 darwin/amd64 linux/amd64 linux/arm64; do
  target_os=${platform%/*}
  target_arch=${platform#*/}
  CGO_ENABLED=0 GOOS="$target_os" GOARCH="$target_arch" go build -trimpath -buildvcs=false \
    -ldflags "-s -w -X main.version=$version -X main.repository=$repository" \
    -o "$output/florian_${target_os}_${target_arch}" ./cmd/florian
done
# shasum ships on macOS and is available on GitHub's Ubuntu runner.
(cd "$output" && shasum -a 256 florian_darwin_arm64 florian_darwin_amd64 florian_linux_amd64 florian_linux_arm64 > checksums.txt)
