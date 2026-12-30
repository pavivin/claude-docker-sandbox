#!/usr/bin/env bash
set -euo pipefail

[[ -d "$PWD" ]]
[[ -d "$CLAUDE_CONFIG_DIR" ]]
[[ -f "$HOME/.claude.json" ]]
[[ ! -e "$HOME/.ssh" ]]
[[ ! -e /var/run/docker.sock ]]
[[ -z "${DISPLAY:-}" ]]
[[ "${CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN:-}" == 1 ]]
printf 'PASS: workspace and profile mounted; SSH, Docker socket and display absent\n'
