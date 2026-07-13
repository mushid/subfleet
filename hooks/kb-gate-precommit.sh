#!/bin/sh
# git pre-commit hook sample for subfleet kb gate (see docs/agent-assets.md).
# Install (run yourself): ln -s ../../.claude/subfleet/kb-gate-precommit.sh .git/hooks/pre-commit
# Optional Claude Code hookup: a PreToolUse hook matching git-commit Bash calls
# can run the same command.
exec python3 -m subfleet kb gate --staged --gate
