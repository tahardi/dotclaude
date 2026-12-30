# dotclaude

Taylor's Claude Code configuration: global instructions, skills, and settings. Changes land only through reviewed PRs; the desktop and the Xena VM install from this repo.

| Path | What it is |
|---|---|
| `CLAUDE.md` | Global instructions |
| `skills/card`, `skills/project`, `skills/refine`, `skills/retro` | Skills |
| `skills/audit` | `/audit` reads the latest `xena audit` report, explains each drift, and checks Claude config drift the binary cannot |
| `skills/vibe` | `/vibe` runs a Vibe session that Maple's Vibe page starts: it changes Maple and dotclaude in the session's own worktrees, runs a quick check, rebases onto `vibe`, and pushes each change to `vibe` |
| `skills/promote` | `/promote` runs in a Vibe session: it groups vibe-only Maple and dotclaude commits by feature and files the picked groups as refined cards in the active sprint, filling a waiting placeholder card and closing its vibe card when Taylor confirms the match; `/promote rebase` moves vibe onto main without the promoted commits |
| `skills/repo-security-review` | `/repo-security-review` reviews a whole repo and files each weakness as one Jira card, listing every place it appears |
| `settings/desktop.json` | Desktop `~/.claude/settings.json`: permission prompts, sandbox on, no unsandboxed retries, write access to each repo's `.git` |
| `settings/vm-managed.json`, `settings/vm-managed-mcp.json` | Xena VM managed settings and MCP servers, installed root-owned as `/etc/claude-code/managed-settings.json` and `managed-mcp.json` |
| `plugins.yaml` | Allowed plugins and MCP servers, pinned to versions and commits, with the hosts each reaches and the features that must stay off; a plugin with `scope: desktop` stays out of the VM |
| `scripts/check_plugins.py` | Prints installed plugins, marketplaces, and MCP servers that differ from `plugins.yaml` as JSON; exits 1 on drift and warns about listed MCP servers that are missing |
| `statusline.sh` | Two-line status bar for Claude Code: model, folder, branch, context use out of the auto-compact window, and plan limits. Needs jq and git |
| `install.sh` | `install.sh desktop` links the files above into `~/.claude`, replaces old links in place, and moves anything else it replaces to `~/.claude/dotclaude-backup/`; `install.sh vm` copies the VM settings, `CLAUDE.md`, the status line, and the skills into `/etc/claude-code`, where the VM user cannot change them, and points the VM user's own `~/.claude/skills` at that root-owned copy; `desktop` and `vm` write the installed commit to `dotclaude-commit` in the folder they install to, and both also write it to `instructions-commit`; `install.sh vm-instructions SRC` swaps only `CLAUDE.md` and the skills in `/etc/claude-code` for the ones in the dotclaude checkout `SRC`, never the security files, refuses a checkout with a symlink in it, and writes that checkout's commit to `instructions-commit`; always run it from main's installed copy, since the skill list comes from the running script; `install.sh desktop-instructions SRC COMMIT` copies only `CLAUDE.md` and the skills from commit `COMMIT` of the dotclaude checkout `SRC` into `~/.local/share/dotclaude/instructions`, points `~/.claude/CLAUDE.md` and the skills at that copy, refuses a commit with a symlink in it, writes `COMMIT` to `instructions-commit`, and never touches the settings or the status line; `install.sh desktop` points them back at the checkout |

After CI passes, `/card` has a fresh reviewer read the PR, including the security checklist in `skills/card/security-checklist.md`, and the session fixes what it finds and asks Taylor the rest.

`/card` stops, changing nothing, when the card is assigned to someone else or someone else opened its PR.

`/card KEY review` reviews a collaborator's PR and changes nothing on GitHub or in Jira. It saves up to 50 plain-English draft comments to `<KEY>.json` in `$MAPLE_REVIEWS_DIR` (default `~/.local/state/maple/reviews`), for Maple to show, and edits them as Taylor chats.

When `/card` finds a PR Taylor merged, it treats the PR as approved and skips review: card to Done, worktree and branch removed, the PR's card impacts applied (which can create new Jira cards), and its test cards moved to Done.

Never commit secrets, tokens, memory files, or transcripts. `make pre-pr` runs shellcheck, the skill and script tests, the install script test, JSON and YAML syntax checks, and gitleaks. It needs shellcheck, Python 3 with PyYAML (`python3-yaml`), jq, and Go (for gitleaks).
