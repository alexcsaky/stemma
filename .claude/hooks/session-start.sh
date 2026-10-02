#!/usr/bin/env bash
# SessionStart hook: put the `kb` CLI on PATH and brief the session.
#
# Works in two situations:
#   1. Sessions started in this repo (claudehq): uses kb/kb.py from the checkout.
#   2. Sessions in any other repo that copies this file into its own
#      .claude/hooks/: downloads the CLI from $KB_URL/cli, so every repo in the
#      fleet runs the same client version as the server.
#
# Anything printed on stdout is added to the session's context.
set -uo pipefail

BIN_DIR="${HOME}/.local/bin"
mkdir -p "$BIN_DIR"

repo_root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
local_cli="${repo_root}/kb/kb.py"

if [[ -z "${KB_URL:-}" || -z "${KB_TOKEN:-}" ]]; then
  echo "[claudehq] KB_URL / KB_TOKEN are not set in this environment, so the knowledge base is unavailable."
  echo "[claudehq] Tell the user to add them as environment variables in the cloud environment settings."
  exit 0
fi

if [[ -f "$local_cli" ]]; then
  install -m 0755 "$local_cli" "$BIN_DIR/kb"
else
  tmp="$(mktemp)"
  if curl -fsS --max-time 20 -H "Authorization: Bearer ${KB_TOKEN}" "${KB_URL%/}/cli" -o "$tmp"; then
    install -m 0755 "$tmp" "$BIN_DIR/kb"
  else
    echo "[claudehq] Could not download the kb CLI from ${KB_URL%/}/cli (network policy or server down)."
  fi
  rm -f "$tmp"
fi

# Make `kb` resolvable in every later Bash call of this session.
if [[ -n "${CLAUDE_ENV_FILE:-}" ]]; then
  echo "export PATH=\"${BIN_DIR}:\$PATH\"" >> "$CLAUDE_ENV_FILE"
fi
export PATH="${BIN_DIR}:$PATH"

if ! command -v kb >/dev/null 2>&1; then
  exit 0
fi

# Keep the fleet registry fresh: if this session is already registered
# (a resume or compaction), bump its heartbeat. Registration itself is done
# by the session, following CLAUDE.md, because only it knows its role.
kb agent touch >/dev/null 2>&1 || true
me="$(kb whoami)"
echo "[claudehq] kb CLI ready. This session's agent id: ${me}"
echo
kb brief 2>&1 | head -120 || echo "[claudehq] kb brief failed; check KB_URL and the network policy."
exit 0
