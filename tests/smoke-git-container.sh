#!/usr/bin/env bash
set -euo pipefail

branch=$(/usr/bin/git branch --show-current)
if [[ "${1:-}" == push ]]; then
  /usr/local/bin/git push origin "$branch"
else
  /usr/local/bin/git push --dry-run origin "$branch"
fi
