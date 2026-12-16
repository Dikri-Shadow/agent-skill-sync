#!/bin/sh
# Pantau update skill buat cron: diam kalo sudah terbaru, cetak laporan
# cuma kalo ada update (kode keluar 1) atau error (kode keluar 2).
# Pakai: examples/cek-update.sh [path/skills.json]
set -u
DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
CONFIG=${1:-"$DIR/skills.json"}
PYTHON_BIN=${PYTHON_BIN:-python3}

out=$("$PYTHON_BIN" "$DIR/agent_skill_sync.py" check --config "$CONFIG" 2>&1)
code=$?
case "$code" in
  0) exit 0 ;;
  1) printf '%s\n' "$out"; exit 1 ;;
  *) printf 'agent-skill-sync gagal cek update:\n%s\n' "$out" >&2; exit 2 ;;
esac
