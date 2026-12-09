#!/usr/bin/env bash
# scripts/check-secret-suppressions.sh passes on a clean tree and fails on
# each kind of suppression comment and on a tracked .gitleaksignore.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SCRIPT="$REPO_ROOT/scripts/check-secret-suppressions.sh"

fail() { echo "  FAIL  $*" >&2; exit 1; }
pass() { echo "  OK  $*"; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
git -C "$work" init -q
git -C "$work" config user.email test@example.invalid
git -C "$work" config user.name test

run() { OPENVOX_SECRET_CHECK_ROOT="$work" bash "$SCRIPT" >/dev/null 2>&1; }

printf 'x = 1\n' > "$work/clean.py"
git -C "$work" add clean.py
run || fail "clean tree should pass"
pass "clean tree passes"

# Each forbidden comment is built from parts so this file never holds one.
g=gitleaks; a=allow; p=pragma; l=allowlist; s=secret; gg=ggshield; tf=trufflehog; nq=noqa
cases=(
  "# ${g}:${a}"
  "# ${p}: ${l} ${s}"
  "# ${gg}:ignore"
  "# ${tf}:ignore"
  "# ${nq}: S105"
)
for body in "${cases[@]}"; do
  printf 'x = 1  %s\n' "$body" > "$work/bad.py"
  git -C "$work" add bad.py
  if run; then fail "suppression comment was not caught"; fi
  git -C "$work" rm -q -f bad.py
done
pass "every suppression comment form is caught"

ignore_name=".${g}ignore"
: > "$work/$ignore_name"
git -C "$work" add -f "$ignore_name"
if run; then fail "tracked ignore file was not caught"; fi
pass "tracked gitleaks ignore file is caught"

if bash "$SCRIPT" >/dev/null 2>&1; then
  pass "this repository has no suppression comments"
else
  fail "this repository has suppression comments"
fi
