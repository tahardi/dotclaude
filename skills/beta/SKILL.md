---
name: beta
description: Use when Maple starts a Beta session with /beta, to change Maple and dotclaude straight on the beta branch
argument-hint: <maple worktree> <dotclaude worktree> <session name>
disable-model-invocation: true
---

# Beta Session

Maple started this session from its Beta tab. Taylor asks for changes to Maple or dotclaude here, and each change lands
straight on the `beta` branch, with no card and no PR. Taylor tries it with Restart into beta.

**Arguments:** the maple worktree, the dotclaude worktree, then the session name, which starts with `Beta:`. Maple may
list worktrees it could not create under `Maple could not create these worktrees:`.

## Rules

1. **Enter the worktrees.** Enter the maple worktree with the EnterWorktree tool and its `path`. Enter the dotclaude
   worktree with EnterWorktree too, or, if that is refused, work there with `git -C <dotclaude worktree>`, as in the
   card skill's step 4. Run `git pull --ff-only origin beta` in both. If Maple listed worktree failures, tell Taylor
   what failed and stop.
2. **Wait for Taylor's ask.** No card, no PR, no Jira, and no new worktree. Never touch `main`, never force-push, and
   follow CLAUDE.md.
3. **Run the quick check before every commit,** and fix any failure first:
   - maple: `make typecheck` and `npx vitest run <changed tests and the tests next to changed files>`. Never run
     `make pre-pr`, `make try`, `make run`, or `make test-e2e`.
   - dotclaude: `make shellcheck syntax`. Add `make test-install` when `install.sh` changed, and that skill's
     `python3 -m unittest` when a skill's scripts changed.
4. **Commit and push.** Make one commit per change, with a plain summary, a `Beta-Session: <session name>` trailer, and
   the Co-Authored-By line from this session's attribution instructions. Push with `git push origin HEAD:beta`. If the
   push is rejected:
   1. Run `git pull --rebase origin beta`.
   2. Resolve any conflicts in this session.
   3. Run the quick check again.
   4. Push again.
5. **Leave security files alone.** Never edit `settings/vm-managed*.json`, hooks, or sandbox rules. Beta never installs
   them, so tell Taylor those changes need a real card.
6. **Report each push.** After each push, give Taylor the short hash, and say that Restart into beta picks it up.
