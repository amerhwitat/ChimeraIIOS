#!/usr/bin/env bash
# Compile the requested upstream reference kernel (Linux 7.2.2) from an
# official kernel.org tarball, in a disposable Ubuntu container.
#
# This proves that the exact requested source tag builds in this environment.
# It does not copy Linux source into Koronos or Chimera II OS; the build tree
# stays under build/ and is never staged into the ISO.
#
# Usage: tools/linux/compile-linux-7.2.2.sh [--help]
#
# Environment:
#   CHIMERA_LINUX_WORK   work directory (default build/linux-ref)
#   CHIMERA_LINUX_IMAGE  container image (default ubuntu:24.04)
#   CHIMERA_LINUX_JOBS   make -j value (default: container CPU count)

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tools/linux/compile-linux-7.2.2.sh

Usage:
  tools/linux/compile-linux-7.2.2.sh

Downloads linux-7.2.2.tar.xz from cdn.kernel.org, verifies its SHA-256 against
the signed sha256sums.asc listing, extracts it under the work directory, and
builds a defconfig x86_64 bzImage in a disposable Ubuntu container.

Artifacts:
  build/linux-ref/compile-report.json
  build/linux-ref/linux-7.2.2/arch/x86/boot/bzImage
  build/linux-ref/build.log

Environment:
  CHIMERA_LINUX_WORK   work directory (default build/linux-ref)
  CHIMERA_LINUX_IMAGE  container image (default ubuntu:24.04)
  CHIMERA_LINUX_JOBS   make -j value (default: container CPU count)
CHIMERA_HELP
  exit 0
fi

set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="${CHIMERA_LINUX_WORK:-$ROOT/build/linux-ref}"
IMAGE="${CHIMERA_LINUX_IMAGE:-ubuntu:24.04}"
VERSION="7.2.2"
URL="https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-${VERSION}.tar.xz"
SUMS="https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc"
JOBS="${CHIMERA_LINUX_JOBS:-}"

command -v docker >/dev/null 2>&1 || {
  echo "ERROR: docker is required to build Linux ${VERSION} reproducibly" >&2
  exit 2
}
mkdir -p "$WORK"

echo "[linux] workdir: $WORK"
echo "[linux] image:   $IMAGE"
echo "[linux] source:  $URL"
echo "[linux] container: starting"

docker run --rm -v "$WORK:/w" -w /w -e VERSION="$VERSION" -e URL="$URL" \
  -e SUMS="$SUMS" -e JOBS="$JOBS" -e IMAGE="$IMAGE" "$IMAGE" bash -lc '
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
if ! apt-get update -qq >/tmp/apt.log 2>&1; then
  echo "APT_UPDATE_FAIL"
  tail -40 /tmp/apt.log
  exit 1
fi
apt-get install -y -qq --no-install-recommends \
  build-essential bc bison flex libssl-dev libelf-dev ca-certificates curl xz-utils \
  >>/tmp/apt.log 2>&1 || { echo "APT_FAIL"; tail -40 /tmp/apt.log; exit 1; }
echo "[linux] container: toolchain ready"

TARBALL="linux-${VERSION}.tar.xz"
if [ ! -s "$TARBALL" ]; then
  echo "[linux] downloading $TARBALL"
  curl -fL --retry 3 -o "$TARBALL" "$URL"
fi
curl -fsSL -o sha256sums.asc "$SUMS"

expected=$(grep -E " linux-${VERSION}\.tar\.xz$" sha256sums.asc | awk "{print \$1}")
actual=$(sha256sum "$TARBALL" | awk "{print \$1}")
echo "[linux] expected sha256: $expected"
echo "[linux] actual   sha256: $actual"
[ -n "$expected" ] && [ "$expected" = "$actual" ] || { echo "SHA256_VERIFY=FAIL"; exit 1; }
echo "[linux] SHA256_VERIFY=PASS"

if [ ! -d "linux-${VERSION}" ]; then
  echo "[linux] extracting $TARBALL"
  tar -xf "$TARBALL"
fi
cd "linux-${VERSION}"

# A killed/interrupted make can leave a zero-byte generated OID table.  The
# kernel makefile treats an existing target as up to date, so remove it before
# the build instead of compiling an empty table and failing later.
if [ -f lib/oid_registry_data.c ] && [ ! -s lib/oid_registry_data.c ]; then
  rm -f lib/oid_registry_data.c
fi

# A reproducible reference build should not depend on host signing keys.
./scripts/config --set-str SYSTEM_TRUSTED_KEYS "" \
                 --set-str SYSTEM_REVOCATION_KEYS "" \
                 --set-str MODULE_SIG_KEY "" >/dev/null
# pahole is intentionally not installed; BTF is not required to prove the build.
./scripts/config --disable DEBUG_INFO_BTF \
                 --disable DEBUG_INFO_BTF_MODULES >/dev/null 2>&1 || true

make defconfig >/tmp/defconfig.log 2>&1
make olddefconfig >>/tmp/defconfig.log 2>&1
if [ -z "${JOBS:-}" ]; then JOBS="$(nproc)"; fi
echo "[linux] building bzImage with -j$JOBS"
set +e
make -j"$JOBS" bzImage 2>&1 | tee /w/build.log
rc=${PIPESTATUS[0]}
set -e
if [ "$rc" -ne 0 ]; then
  echo "LINUX_BUILD=FAIL rc=$rc"
  exit "$rc"
fi

release="$(make -s kernelrelease)"
bz="$(sha256sum arch/x86/boot/bzImage | awk "{print \$1}")"
bzsize="$(stat -c%s arch/x86/boot/bzImage)"
cc="$(gcc --version | head -1)"
cat > /w/compile-report.json <<JSON
{
  "schema": "CHM-LINUX-REFERENCE-BUILD-1",
  "version": "${VERSION}",
  "source_url": "${URL}",
  "source_sha256": "${actual}",
  "sha256_verified": true,
  "build_image": "${IMAGE}",
  "kernelrelease": "${release}",
  "compiler": "${cc}",
  "config": "x86_64 defconfig, BTF disabled, no trusted keys",
  "bzImage_sha256": "${bz}",
  "bzImage_bytes": ${bzsize},
  "result": "PASS"
}
JSON
echo "[linux] kernelrelease=$release"
echo "[linux] bzImage_sha256=$bz"
echo "[linux] LINUX_BUILD=PASS"
'

echo "[linux] report:"
cat "$WORK/compile-report.json"
