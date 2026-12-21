#!/usr/bin/env bash
# Descarga el toolchain externo fijado en third_party/versions.toml en third_party/src/.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
dest="$root/third_party/src"
mkdir -p "$dest"

python3 -I - "$root/third_party/versions.toml" <<'PY' | while read -r name url ref; do
import sys, tomllib
for name, dep in tomllib.load(open(sys.argv[1], "rb")).items():
    if "url" in dep:
        print(name, dep["url"], dep["ref"])
PY
  if [ ! -d "$dest/$name/.git" ]; then
    git clone --recursive "$url" "$dest/$name"
  fi
  git -C "$dest/$name" fetch --tags origin
  git -C "$dest/$name" checkout --quiet "$ref"
  git -C "$dest/$name" submodule update --init --recursive
  echo "$name @ $ref"
done

cat <<'MSG'

Siguiente paso: compilar e instalar ReXGlue (ver https://docs.rexglue.com) y exportar
  X360_REXGLUE=<install>/bin/rexglue
  X360_XENOSRECOMP=<ruta a XenosRecomp>
  ANDROID_NDK_HOME=<ruta al NDK 27.2>
MSG
