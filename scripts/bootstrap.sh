#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COROS_DIR="$ROOT/vendor/coros-mcp"
UPSTREAM_URL="https://github.com/cygnusb/coros-mcp.git"
UPSTREAM_REF="9f224cfeb72282f9c18ea5c20f7cc9ebb74c37e1"

choose_python() {
  if [[ -n "${PYTHON_BIN:-}" ]]; then
    echo "$PYTHON_BIN"
    return
  fi

  for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      if "$candidate" - <<'PY'
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY
      then
        command -v "$candidate"
        return
      fi
    fi
  done

  echo "Python 3.11+ is required. Set PYTHON_BIN=/path/to/python3.11 or install Python 3.11+." >&2
  exit 1
}

PY="$(choose_python)"
echo "Using Python: $PY"

mkdir -p "$ROOT/vendor"
if [[ -e "$COROS_DIR" && ! -d "$COROS_DIR/.git" ]]; then
  echo "$COROS_DIR exists but is not a git checkout." >&2
  echo "Move it aside or replace it with a clone of $UPSTREAM_URL, then rerun bootstrap." >&2
  exit 1
fi

if [[ ! -e "$COROS_DIR" ]]; then
  git clone "$UPSTREAM_URL" "$COROS_DIR"
fi

git -C "$COROS_DIR" fetch --tags origin
git -C "$COROS_DIR" checkout "$UPSTREAM_REF"

if ! grep -q "COROS_MOBILE_AUTH_MODE" "$COROS_DIR/coros_mcp/coros_api.py"; then
  git -C "$COROS_DIR" apply "$ROOT/patches/coros-mcp-mobile-auth-mode.patch"
fi

"$PY" -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/python" -m pip install -e "$COROS_DIR[dev]"

echo
echo "Installed coros-mcp into $ROOT/.venv"
echo "Next: copy .env.example to .env, then run scripts/coros-auth-web"
