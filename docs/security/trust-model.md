# Trust Model

dotclaude is Taylor's Claude Code configuration: the global instructions, skills, settings, and plugin allowlist that
every Claude session follows, on the desktop and in the Xena VM. Taylor is its only user. This model describes the
Xena setup, where agentic sessions run only in the VM and desktop Claude runs in prompt mode. Until Xena runs, desktop
sessions still skip permissions and run agentically, so any change that weakens the desktop settings is rated as if
desktop sessions were agentic, and any change to the skill scripts is rated as if they hold Taylor's own Jira token.

## Assets

- `desktop-guardrails`: the desktop settings that keep desktop Claude in prompt mode, with the sandbox, deny rules,
  network allowlist, and push-to-main hook. Sandboxed Bash runs without a prompt. Only `gh pr merge` runs outside the
  sandbox, and only with `--repo` first, so it runs no local git. If lost, Claude on the desktop gets Taylor's
  machine, logins, vault, and secrets store. Gap: the push-to-main hook never blocks, because grep rejects its
  pattern.
- `vm-exits`: the parts of the VM settings that open a path out of the VM, such as MCP servers, hooks, folders the
  desktop reads, connectors, and marketplaces. If lost, a VM session reaches the desktop, the full vault, or
  claude.ai connectors.
- `claude-config`: the instructions and skills every session follows. If lost, every session follows bad instructions. Gap: anything in the VM running as the VM user outside a Claude tool call can repoint the skills link, so sessions load skills no PR reviewed.
- `plugin-allowlist`: the pinned plugins and marketplaces, with cloud and telemetry features off. If lost, outside
  code runs in every session or data leaves.
- `vm-tokens`: the hour-long GitHub token and Jira bot token the skill scripts use. If lost, someone can push PRs to
  named repos and edit cards, but not merge or administer.
- `findings`: the scripts and trust model rules that decide which findings reach Taylor. If lost, real findings are
  quietly dropped or downgraded.
- `command-log`: the desktop log of every Bash command. If lost, a secret typed on the command line leaks.

## Who Might Attack

- `misled-vm-session`: a VM session steered by text, a plugin, or code it runs. It reaches the VM sessions, the skill
  scripts, and CI, and through PRs on dotclaude every part of the config, which takes effect only once Taylor merges.
  It also reaches Maple, which reads the hook events and finding files it writes. It reaches the VM's saved memory, which it reads at start but cannot write with its own tools. It reaches the lesson session, because every VM session can write the lesson folder through the vault gateway.
- `public-reader`: anyone on the internet, who can read the public repo and open fork PRs. Reaches CI only.
- `malicious-upstream`: a bad plugin, marketplace, GitHub Action, or the gitleaks module. Plugin code runs inside
  sessions, so it reaches what they reach, plus desktop Claude, CI, and Maple. On the desktop, plugin hooks and helper
  servers run as Taylor outside the sandbox.
- `misled-desktop-claude`: desktop Claude steered by text it reads. It runs sandboxed Bash without a prompt, and
  anything else only as Taylor approves. Until Xena runs, desktop card sessions skip prompts and merge their own PRs,
  so it reaches every part a PR can change: the desktop and VM settings, instructions, skills, skill scripts, plugin
  list, install script, and CI, as well as itself, the status bar, and Maple, which reads the findings it writes.

## Trust Boundaries

The parts are Maple, the desktop and VM settings, the instructions, the skills and their scripts, the plugin list, the
install script, the status bar, CI, and the Claude sessions on each side. Changes reach the installed config only
through a merged PR.

- `pr-to-main`: PRs from VM sessions and forks, then the merge. Checked by the main ruleset and its required checks,
  pinned actions, a read-only token, and Taylor merging the reviewed commit from Maple. Until Xena runs, card sessions
  on the desktop also merge, only at the commit Taylor's review was on. Gaps: 0 approvals are required, and those
  sessions post to GitHub as Taylor, so a misled one could write the approving review itself.
- `main-to-vm`: files copied root-owned into the VM, with skills reached through a skills link in the VM user's own Claude folder. The VM user cannot change the copied files, the install test checks the link's target and the Claude folder's owner and mode, the guard suite reruns, and both sides record the installed commit and the audit reports it. Gap: the audit reads the VM's pinned commit, not the one the running VM recorded, and anything running as the VM user outside a Claude tool call can repoint the skills link at a folder it controls.
- `main-to-desktop`: symlinks into the main checkout. The audit reports local changes and unpushed commits.
- `sessions-to-scripts`: finding JSON, card text, review threads, and scanned files. Checked by schema and length
  checks, card key patterns, summaries passed through files, and models read from the base commit. Gap: the Jira
  helper has no request timeout.
- `maple-to-scripts`: Taylor's decisions. Only Maple records them, and the copy the VM's scripts read is written only by Maple over SSH. A session's own tools are refused on that copy by the managed deny rule, and the Bash sandbox has never granted its folder, and the managed settings pin the scripts to that folder. The scripts read decisions only from the folder the root-owned managed settings pin, or the built-in default where none is pinned, and refuse any other, so the folder variable cannot be aimed elsewhere. Gap: anything in the VM running as `dev` outside a Claude tool call can still rewrite the copy, because the folder is in `dev`'s home.
- `scripts-to-maple`: finding files. Maple schema-checks, caps, and shows them as text.
- `vm-lessons-to-desktop`: lesson notes, the glossary, and learning records written through the vault gateway. The gateway stamps the VM mark and keeps Maple's frontmatter; Maple matches lesson paths to a pattern, shows links only from an allowlist, and schema-checks lesson blocks. Desktop lesson runs refuse VM-marked notes.
- `vm-exits`: the vault socket and the hook events file. Checked by managed-only hooks, permissions, and MCP servers,
  connectors off, and allowed marketplaces only.

## What We Trust

Any part that runs Claude can be misled, so its trust is a best effort and its limits carry the weight.

- `maple`: trusted with Taylor's decisions, merges, and starting VM sessions. Nothing limits it; it is the trusted
  base, with Xena's desktop services.
- `desktop-settings`: trusted with keeping desktop Claude in prompt mode with the sandbox, deny rules, sandboxed
  writes in each main repo's git folder limited to objects, refs, logs, worktrees, and the fetch record, with main
  blocked and fetch pruning off, and the network allowlist, which lets sessions download Jira attachments from
  Atlassian's shared media host. A session start hook outside the sandbox recreates each repo's worktrees folder and
  turns off ref packing in Taylor's global git settings. Limited by Taylor's PR review and the audit flagging any
  setting that allows more. Gap: the media host is shared by every Atlassian site, so it also accepts uploads to
  other sites, and attachments from any Jira author reach sessions (MPL-445). Gap: sandboxed commands can still move
  any local branch but main, which MPL-456 accepted and no card tracks. Gap: each worktree's own git files stay
  writable (MPL-457, MPL-458).
- `vm-settings`: trusted with closing the VM's exits. Limited by the VM wall, being root-owned, the guard suite, and
  the VM settings test on every PR.
- `instructions`: trusted with how every session behaves. Nothing enforces it; the VM wall, scoped tokens, and
  Maple's checks carry the weight.
- `skills`: trusted with steering each card through the security pass and the PR without merging unapproved. Limited
  by VM tokens that cannot merge, Maple's pinned merge, card sessions on the desktop merging only at the commit
  Taylor's review was on, decisions kept in Maple, and models read from the base commit. Gap: until
  Xena runs, desktop card sessions post to GitHub as Taylor, so a misled one could write the approving review itself.
  Gap: applying finding decisions skips the security pass when nothing changed since the last pass reviewed the local
  worktree, and it does not check the PR's head on GitHub.
- `skill-scripts`: trusted with the VM tokens and with writing and filtering findings. Limited by the VM sandbox, narrow tokens, Maple's schema checks, decisions read only from the copy Maple pushes into the VM, which sessions' own tools cannot edit, and unit tests. Gap: a change that quietly drops findings is caught only by tests and review. Gap: until Xena runs, desktop card sessions run these scripts with Taylor's own Jira token.
- `plugin-list`: trusted with naming the only outside code sessions run. Limited by the VM's marketplace list, the
  proxy allowlist, the audit, and the VM settings test on every PR. Gap: the desktop loads whatever is installed until
  the audit runs.
- `install-script`: trusted with putting reviewed files in place, with creating the VM user's own Claude folder and a skills link into the root-owned copy, and with generating the memory worker's local API token without printing it. Limited by the root-owned VM copy, the guard suite, the audit, and both sides recording the installed commit, which the audit reports. Gap: the audit reads the VM's pinned commit, not the one the running VM recorded. Gap: the skills link sits in the VM user's own Claude folder, so anything running as the VM user outside a Claude tool call, such as a plugin hook, a helper server, or a build script, can repoint it at a folder it controls, and sessions would load skills from there. Managed deny rules and the sandbox's write list stop only a session's own tools.
- `statusline`: trusted with drawing session data. Limited by being read-only with the session's own rights.
- `ci`: trusted with running the checks on every PR. Limited by a read-only token, no secrets, and pinned actions.
- `vm-sessions`: trusted with card work as a best effort. Limited by the VM wall, scoped short-lived tokens, no merge or approve, and managed deny rules that stop the file tools from writing instruction files and Claude folders beside the code. Gap: shell commands can still write those files, and the git hooks, git config, and loop files, because the Linux sandbox ignores the rules' wildcard paths. Gap: anything in the VM running as `dev` outside a Claude tool call can still write those files.
- `vm-memory`: trusted with giving VM sessions reviewed lasting context as a best effort. Limited by managed deny rules on the folder, the VM sandbox's write list leaving it out, and the VM settings test checking both. Xena, not this repo, imports the reviewed memory at build and exports it hourly for Taylor's review. Gap: anything in the VM running as `dev` outside a Claude tool call can still write the folder, because it is in `dev`'s home. The managed rules also refuse the memory plugin's write tools, by their names in the pinned 13.28.0 and in later versions, and the file tools on its store, which the sandbox's write list also leaves out. The plugin's worker takes saves over a port on the VM's own loopback, which sandboxed shell commands share, so install writes a local API token into the worker's settings file, and the worker refuses every request but its health probe without it. The managed read deny on that file, which the sandbox applies to shell commands, keeps the token out of a session's reach. Gap: the plugin's own capture runs in its hooks and worker outside any tool call, so a session can still influence what gets stored by what it says. Gap: anything in the VM running as `dev` outside a Claude tool call reads `dev`'s own files, the token included, and can still save through the worker. Gap: the VM installs the plugin's current version, not the recorded one, and a version without the token check, which was confirmed in 15.18.4, ignores the token with no error and leaves saves open.
- `learn-session`: trusted with writing lesson text, quizzes, and tie-ins that Maple shows and grades, and adding learning records and glossary terms from Taylor's answers. Limited by the vault gateway's path rules, which keep each note's frontmatter and stamp the VM mark, Maple's lesson path pattern, link allowlist, and block checks, the lesson check script, and desktop lesson runs refusing VM-marked notes. Gap: every VM session can write the lesson folder, so lessons, the glossary, and the records are only as trusted as the least trusted VM session. Gap: nothing protects the answers file from VM sessions.
- `desktop-claude`: trusted with interactive help as a best effort. Limited by prompt mode for anything outside the
  sandbox; sandboxed Bash runs without a prompt, bound by the sandbox, the network allowlist, and the deny rules.

## Users and Access

- `taylor`: the owner, who can do everything. Access is the desktop login, the gh login with a YubiKey, and Jira.
- `vm-session`: Claude in the VM, which can push branches, open PRs, comment, and edit cards, but cannot approve,
  merge, or change settings. Access is the hour-long GitHub App token and the Jira bot token.
- `desktop-claude`: Claude on the desktop, which runs sandboxed Bash without a prompt and anything else only as
  Taylor approves. No tokens of its own.
- `public`: anyone, who can read the repo and open fork PRs.

## Build, Deploy, and Monitor

Built with `make pre-pr` and GitHub Actions on every PR and push to main, with pinned actions and weekly Dependabot updates for actions; the gitleaks pin is not kept current. The desktop links to the main checkout and goes live at a pull; the VM copies files root-owned at build time and makes the VM user's own Claude folder with a skills link into that copy; both record the installed commit and the audit reports it. Gap: the audit reads the VM's pinned commit, not the one the running VM recorded. Watched by `/audit`, the plugin drift check, the guard suite, the security pass reading this model from the base commit, and the desktop command log.

## Accepted Risks

- Allowed hosts shared by many customers, now including Atlassian's media service, let commands send data out (MPL-454 F4): GitHub already offers the same path out, so the new host adds little. Closing it means fetching attachments outside the sandbox, a bigger change.
- New branch-delete hook and remaining deny rules miss common ways to delete a remote branch (XENA-201 F1): Deny rules and hooks are best effort by design. The ruleset protects main and the token is short-lived, so lost branches are a nuisance. Covering -d and empty quotes is a cheap follow-up.

## Severity Overrides

None yet.
