#!/usr/bin/env bash
# Verification gate of jouleon-python. Mirrors .github/workflows/ci.yml.
#
#   scripts/check.sh           fmt, clippy -D warnings, wheel build (maturin, release) into a
#                              temporary venv, pytest on tests/ and examples/
#   scripts/check.sh --deny    also cargo deny check (cargo install cargo-deny --locked)
#
# Needs Python >= 3.15 as `python3` (or set PYTHON). Checks across several Jouleon repos:
# scripts/check-all.sh in the umbrella repo jouleon/jouleon.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$(pwd)
step() { printf '\n==> %s\n' "$*"; }
py=${PYTHON:-python3}

step "cargo fmt --check"
cargo fmt --all --check
step "cargo clippy --all-targets -D warnings"
cargo clippy --all-targets -- -D warnings
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
step "wheel (maturin build --release) and pytest"
"$py" -m venv "$tmp/venv"
"$tmp/venv/bin/python" -m pip install -q "maturin>=1.5,<2" pytest
"$tmp/venv/bin/maturin" build --release --out "$tmp/wheels"
"$tmp/venv/bin/python" -m pip install -q "$tmp"/wheels/jouleon-*.whl
(cd "$tmp" && "$tmp/venv/bin/python" -m pytest -q -p no:cacheprovider "$root/tests" "$root/examples")
if [[ "${1:-}" == "--deny" ]]; then
  step "cargo deny check"
  cargo deny check
fi
echo; echo "check passed"
