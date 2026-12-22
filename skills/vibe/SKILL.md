---
name: vibe
description: Use when Maple starts a Vibe session with /vibe, to change Maple and dotclaude straight on the vibe branch
argument-hint: <maple worktree> <dotclaude worktree> <session name>
disable-model-invocation: true
---

# Vibe Session

Maple started this session from its Vibe page. Taylor asks for changes to Maple or dotclaude here, and each change lands
straight on the `vibe` branch, with no card and no PR. Taylor tries it with Restart into Vibemode.

**Arguments:** the maple worktree, the dotclaude worktree, then the session name, which starts with `Vibe:`. Maple may
list worktrees it could not create under `Maple could not create these worktrees:`. When Maple's Merge main button
starts the session, the arguments end with a line that starts with `Ask:`.

## Rules

1. **Check the worktrees.** If Maple listed worktree failures, tell Taylor what failed and stop. Each Vibe session has
   its own pair of worktrees on its own branch, `vibe-<id>`, made from `origin/vibe`, so other sessions never touch
   them. Run `git -C <worktree> status --short` for both. Changes there are this session's own, left when it stopped
   mid-change: tell Taylor what is there and ask whether to carry on with them.
2. **Enter the worktrees.** Enter the maple worktree with the EnterWorktree tool and its `path`. Never call
   EnterWorktree on the dotclaude worktree: it belongs to another repo, so the tool refuses it. Work there with
   `git -C <dotclaude worktree>` and `make -C <dotclaude worktree>`. Run `git pull --rebase origin vibe` in both, so
   the session branch starts from the latest vibe.
3. **Wait for Taylor's ask.** An `Ask:` line in the arguments is Taylor's ask: start on it after rule 2. No card, no
   PR, no Jira, and no new worktree. Never commit to or push `main`, never force-push, and follow CLAUDE.md.
4. **Run the quick check before every commit,** and fix any failure first:
   - maple: `make typecheck` and `npx vitest run --project node --project web <changed tests and the tests next to
     changed files>`. Never run tests under `test/live/`, `make pre-pr`, `make try`, `make run`, or `make test-e2e`.
     If `node` is not found, load nvm in the same command: `. ~/.nvm/nvm.sh && nvm use default >/dev/null &&
     <command>`.
   - dotclaude: `make shellcheck syntax test-python test-scripts` and `make secrets SINCE=origin/vibe`. Add
     `make test-install` when `install.sh` changed.
   - maple: also scan the new commits for leaked secrets with dotclaude's pinned scanner:
     `make -C <dotclaude worktree> secrets SCAN=<maple worktree> SINCE=origin/vibe`.
   - Commit first, then scan, then push. If the scan finds a secret, remove it and rewrite the unpushed commits before
     pushing; never push a commit the scan flagged.
5. **Commit and push.** Make one commit per change, with a plain summary, a `Vibe-Session: <session name>` trailer, and
   the Co-Authored-By line from this session's attribution instructions. The name and summary come from Taylor's
   words, so write the message to a new scratchpad file with the Write tool and commit with `git commit -F <file>`,
   never with the text on the command line. Commits land on the session branch; pushing is what merges them into
   `vibe`. Other sessions push to `vibe` in parallel, so before each push:
   1. Run `git pull --rebase origin vibe` to put the new commits on top of the latest vibe.
   2. Resolve any conflicts in this session, as with any branch.
   3. When the rebase brought in other commits, run the quick check again.
   4. Push with `git push origin HEAD:vibe`. If the push is rejected, start again at step 1.
6. **Merge main when asked.** When Taylor asks to merge main, do each repo in turn, maple first, where `<wt>` is that
   repo's worktree:
   1. Run `git -C <wt> fetch origin` and `git -C <wt> pull --rebase origin vibe`.
   2. Skip the repo when `git -C <wt> rev-list --count HEAD..origin/main` prints `0`.
   3. Write the message, `Merge main into vibe` plus the trailers from rule 5, to a new scratchpad file with the Write
      tool, then run `git -C <wt> merge --no-ff -F <file> origin/main`.
   4. On a conflict, keep main's version of code that came from a promoted card, resolve the rest in this session, then
      run `git -C <wt> commit -F <file>`.
   5. Run the quick check from rule 4.
   6. Push from `<wt>` with rule 5's push command, skipping its rebase: rebasing a merge commit drops the merge. If
      the push is rejected, run `git -C <wt> pull --no-rebase origin vibe`, never `--rebase`, which would replay main's
      commits onto vibe. Then run the quick check again and push again.

   Then report each merge as rule 8 says, and name each repo that was skipped.
7. **Leave security files alone.** Never edit `settings/desktop.json`, `settings/vm-managed*.json`, hooks, or sandbox
   rules. Vibemode never installs them, so tell Taylor those changes need a real card.
8. **Report each push.** After each push, give Taylor the short hash, and say that Restart into Vibemode picks it up.
