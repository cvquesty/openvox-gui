#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────
# check-secret-suppressions.sh — fail on secret-scanner suppressions
#
# Repository rule: no secret of any kind is committed, and no scanner
# is told to look away from one. This script fails when a tracked file
# contains a suppression comment for a secret scanner, or when a
# gitleaks ignore file is tracked.
#
# Checked comment forms (in a code or config comment):
#   - the gitleaks inline allow comment
#   - the detect-secrets "allowlist secret" pragma
#   - GitGuardian / ggshield inline ignore comments
#   - trufflehog inline ignore comments
#   - noqa / nosec codes for hardcoded passwords (S105-S107, B105-B107)
#
# Not scanned: this script, its test, AGENTS.md, CHANGELOG.md and docs/
# (they have to name the forbidden comments in order to ban them).
#
# Usage:
#   ./scripts/check-secret-suppressions.sh          # scan tracked files
#   OPENVOX_SECRET_CHECK_ROOT=<dir> ./scripts/check-secret-suppressions.sh
# ──────────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="${OPENVOX_SECRET_CHECK_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
cd "$ROOT"

# Pieces are joined here so this file never contains a complete
# suppression comment itself.
g="gitleaks"; a="allow"
pragma="pragma"; al="allowlist"; sec="secret"
PATTERNS=(
  "${g}:${a}"
  "${pragma}:[[:space:]]*${al}[[:space:]]+(nextline-)?${sec}"
  "(gitguardian|ggshield):[[:space:]]*ignore"
  "ggignore"
  "trufflehog:[[:space:]]*ignore"
  "noqa:.*S10[567]"
  "nosec[[:space:]]+B10[567]"
)
regex="$(IFS='|'; echo "${PATTERNS[*]}")"

excludes=(
  ':(exclude)scripts/check-secret-suppressions.sh'
  ':(exclude)tests/shell/test_check_secret_suppressions.sh'
  ':(exclude)AGENTS.md'
  ':(exclude)CHANGELOG.md'
  ':(exclude)docs/*'
)

status=0
hits="$(git grep -n -I -i -E "$regex" -- . "${excludes[@]}" 2>/dev/null || true)"
if [[ -n "$hits" ]]; then
  echo "ERROR: secret-scanner suppression comments are not allowed:" >&2
  # Print file:line only; never echo the matching line.
  echo "$hits" | cut -d: -f1,2 | sed 's/^/  /' >&2
  echo "Fix the code or test instead of silencing the scanner (see AGENTS.md, Credentials in Source)." >&2
  status=1
fi

ignore_files="$(git ls-files -- '.gitleaksignore' '**/.gitleaksignore' || true)"
if [[ -n "$ignore_files" ]]; then
  echo "ERROR: a gitleaks ignore file is tracked:" >&2
  echo "$ignore_files" | sed 's/^/  /' >&2
  status=1
fi

if [[ $status -eq 0 ]]; then
  echo "secret-suppressions: clean"
fi
exit $status
