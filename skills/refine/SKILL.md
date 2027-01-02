---
name: refine
description: Use when the user runs /refine with a Jira project key (e.g. /refine MPL), optionally followed by card keys and a direction after --, to rewrite open cards so /card can implement them
argument-hint: <PROJECT KEY> [CARD KEY ...] [-- DIRECTION]
disable-model-invocation: true
---

# Refine Jira Cards

Rewrite open cards so the /card skill can implement them without asking anything: the cards named in the arguments, or else every open card in the project labeled `needs-refinement`. Change no code, create no worktrees, and commit nothing. Jira is the only thing you change.

**Arguments:** `$ARGUMENTS`. The first word is the project key (`[A-Z][A-Z0-9]+`). Any card keys after it, up to a
`--`, name the exact cards to refine. Text after `--` is Taylor's direction: where the project is heading now. When
there is a direction, each card must serve it; it outranks the card's original text and older plans.

**Jira helper:** `python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py` with `get KEY`, `list PROJECT [--label X] [--done]`, `versions PROJECT`, `update KEY [--description -] [--add-labels a,b] [--remove-labels c,d] [--points N] [--epic KEY] [--fix-version V]` (`--description -` reads the description from stdin), `link BLOCKER BLOCKED`, and `create PROJECT SUMMARY [--epic KEY] [--labels a,b] [--points N] [--fix-version V] [--blocked-by K1,K2] [--blocks K3]` (description on stdin). `--fix-version` takes a release name, such as `02 Agents code in the VM`, or a unique prefix of one, such as `02`. Never print or echo `~/.config/jira/env` or a project's `~/.config/jira/env-<project>`.

## Process

1. **Find the cards.** With card keys, refine exactly those, whatever their labels. Without them, run `jira.py list PROJECT --label needs-refinement`; if it prints nothing, say so and stop. Run `jira.py list PROJECT` to get every open card and the epics (type `Epic`). Never refine a card labeled `vibe` or `awaits-vibe` unless it is named in the arguments: a vibe card is built in a vibe session, and /promote fills in its placeholder.
2. **Read.** Run `jira.py get` on each card to refine and on each card it mentions. Read the repo's CLAUDE.md, the user CLAUDE.md already in your context, `${CLAUDE_SKILL_DIR}/../card/SKILL.md`, and the code each card touches.
3. **Ask once, up front.** List every product question the code cannot answer, including where a card's text conflicts with the direction: behavior, placement, wording, scope, and which of two designs to use. Ask them all with AskUserQuestion before writing any card. Use as few calls as you can (up to 4 questions each), and put your recommended option first, marked "(Recommended)". Also ask which release each card belongs to, unless it already has one. Releases are the milestones in the tech vault note `Projects/Maple/Roadmap.md`, plus `Dugnad`, the catch-all for bug fixes, maintenance and small tweaks: run `jira.py versions PROJECT` for the choices, say which one you would pick and why, and ask one question for the whole batch when they all belong to the same release. Ask before refining a named card labeled `vibe` or `awaits-vibe`, since /promote fills it in otherwise. For each card that is a direct user touch point whose feel is still unsettled, by your judgment, ask whether to split it into a vibe card, built by feel on the vibe branch, and a placeholder filled in after it. Skip this step if there are no questions.
4. **Research.** Start one `general-purpose` subagent per card, in parallel. Each reads only and changes nothing. Give it the card text, the direction, Taylor's answers, the open card list, the Template and Rules below, and tell it to return: a draft description, an epic, points, the Files list, blockers, and any question it could not settle. Check every path, function, and test name in the drafts against the code yourself.
5. **Settle leftovers.** If the drafts raise new product questions, ask them in one more AskUserQuestion round.
6. **Size.** One card is one outcome Taylor can review in one sitting. Group related fixes in the same part of the code, or serving the same milestone, into one card, aiming at about 3 to 8 points. A card that spans more than one repository may still open one pull request per repository. Give each card 1, 2, 3, 5, or 8 points. Keep 1 and 2 for small work that stands alone, but fold a 1 or 2 point card into a related open card when one exists. Split a card only when its parts cannot be reviewed together or carry very different risk, such as a security change next to a wording tweak. Split a card over 8 into slices of 8 or less, each a full description in the Template. The original card becomes the first slice. Create the rest with `jira.py create` (no `needs-refinement` label), each blocked by the slice before it. Then read the open cards in the same epic and release as each card, from the step 1 list, and name any that look worth combining with it. Only suggest: never combine two cards yourself, because Taylor may have written one deliberately. When Taylor said yes to the vibe split for a card, write no steps for it. Create its vibe card with `jira.py create PROJECT "Vibe: <summary>" --labels vibe --epic E --fix-version V --blocks KEY` and no points, using the epic and release settled for KEY in steps 3 to 5. Its description is a Goal, a Done when that names KEY, the line "Vibe card: build it on the vibe branch with no plan and no review. How to do it is open.", and KEY's old text under `## Earlier notes (reference only, not a spec)`. KEY becomes the placeholder.
7. **Label.** Remove `needs-refinement`. Add `parallelizable` only when the card's Files share no path with the Files of any other open card, including the others in this batch and cards In Progress or In Review. If another card has no Files list yet, judge from its text. Keep every other label.
8. **Post.** For each card, pipe its description to `jira.py update KEY --description - --points N --epic EPIC --fix-version V --remove-labels needs-refinement`, adding `--add-labels parallelizable` when step 7 allows it. Leave `--fix-version` off only when the card already has the right release. Then run `jira.py link BLOCKER KEY` for each blocker that `get` does not already list. For a placeholder from step 6, the description only says that the card is filled in after its vibe card, and you pipe it to `jira.py update KEY --description - --add-labels awaits-vibe --remove-labels needs-refinement` instead, with no `--points`, so KEY keeps its own points. Add `--epic EPIC --fix-version V` with the same epic and release as the vibe card, unless KEY already has them, since promote keeps the placeholder's epic and release.
9. **Report.** One line per card: key, summary, epic, release, points, labels, blocked by, blocks. Then list the cards created by splits, the cards step 6 suggests combining and why, and any question still open.

## Template

Write Markdown (`**bold**`, backticks, `-` and `1.` lists, fenced code), which `jira.py` turns into Jira formatting, with sections in this order and separated by blank lines. The card opens
with a summary for Taylor, who reads it in Jira and Maple; everything after it is for the session that implements
the card.

- **Problem:** <one or two sentences: what is wrong or missing, as Taylor would notice it>
- **Goal:** <one or two sentences: what Taylor sees or can do once it is done>
- **Done when:** <one to three short checks Taylor can make by hand, joined with semicolons>

**Source:** <who asked and when>: "<the card's original text, trimmed>". <The direction, when given>. <Taylor's answers that shaped it>. Builds on <Done cards it extends>.

**Workflow:**

1. `git -C ~/Documents/code/<repo> fetch origin && git -C ~/Documents/code/<repo> worktree add ~/Documents/code/wts/<repo>-<key>-<slug> -b <key>-<slug> --no-track origin/main` (<key> is the card key in lower case; <slug> is two or three words)
2. Work only inside that worktree. Never commit to `main`. <setup command the repo's README asks for before its pre-PR command, if any; omit it when that command installs dependencies itself>
3. Follow the steps in order: write the test, see it fail, then implement.
4. `<the repo's pre-PR command>` from the worktree root must exit 0.
5. Open the PR titled `[<KEY>] <Summary in Title Case>`; the card skill writes its body.

**Details:** One dense paragraph: what changes for the user, what exists today (with the real function and file names), the design decisions and why, and what is out of scope.

**Files:**

- Create: <exact paths>
- Modify: <exact paths>
- Delete: <exact paths>
- [ ] **Step 1: <Name> test.** <describe/test names, inputs, and expected results>. Run it and see it fail.
- [ ] **Step 2:** <implementation: function signatures, props, error messages>

**Acceptance criteria:**

- The Step 1, 3, ... tests pass.
- End-to-end in CI: <spec file and test name>.
- Needs Taylor (pre-merge, script): `<script path>` prints `PASS` for <checks>.
- Needs Taylor (pre-merge, manual because <what no script can drive>): <what Taylor should see in the repo's
  try command, on `test-card` cards>.
- `<the repo's pre-PR command>` exits 0.

## Rules

- The summary is plain English for a human: no file, function, or variable names, no jargon, and under 60 words in
  all. Someone who has not read the code should understand what the card is for.
- Every path, function, and test you cite exists on `origin/main`, or the card creates it.
- Steps come in pairs: a test step naming the exact `describe` and `test` names, then the implementation it drives.
- Name function signatures and error messages; error messages start with an "-ing" verb.
- Follow both CLAUDE.md files: tests next to the code, `// given` `// when` `// then`, `test.each` for cases with one shape, one unit per file, no comments.
- Hand tests run before merge. Write `Needs Taylor (post-merge, because <reason>):` only when a check cannot run
  before merge, and say why.
- Pick the first rung that works: end-to-end in CI, then a script on Taylor's machine, then manual only for what no
  script can drive, such as look and feel or a YubiKey touch. Script as much as possible. A script rung gets its own step pair naming the script path and its checks. Keep only the
  acceptance lines that apply.
- Drop bug-report logs, and quote only the lines that explain the bug.
- Never change a card that is not labeled `needs-refinement` or named in the arguments, except to link it as a
  blocker.
