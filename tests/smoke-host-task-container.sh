#!/usr/bin/env bash
set -euo pipefail

exec /usr/local/bin/claude-host-task status "$1"
