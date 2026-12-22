#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
failures=0
tmp_root=$(mktemp -d)
trap 'rm -rf "$tmp_root"' EXIT

fail() {
	echo "FAIL $1: $2"
	failures=$((failures + 1))
}

setup() {
	claude_dir=$(mktemp -d -p "$tmp_root")

	mkdir -p "$claude_dir/skills/card" "$claude_dir/skills/other"
	echo old >"$claude_dir/CLAUDE.md"
	echo '{"old": true}' >"$claude_dir/settings.json"
	ln -s /nonexistent/obsidian-notes "$claude_dir/skills/obsidian-notes"
	ln -s /nonexistent/project "$claude_dir/skills/project"
}

test_desktop_links_files() {
	setup
	CLAUDE_DIR=$claude_dir \
		GO_CACHE_DIR=$claude_dir/claude-go \
		CARGO_CACHE_DIR=$claude_dir/claude-cargo \
		"$repo/install.sh" desktop >/dev/null

	local pair src dst
	for pair in \
		"CLAUDE.md:CLAUDE.md" \
		"settings/desktop.json:settings.json" \
		"statusline.sh:statusline.sh" \
		"skills/card:skills/card" \
		"skills/project:skills/project" \
		"skills/refine:skills/refine" \
		"skills/retro:skills/retro" \
		"skills/audit:skills/audit" \
		"skills/vibe:skills/vibe" \
		"skills/promote:skills/promote" \
		"skills/repo-security-review:skills/repo-security-review"; do
		src=$repo/${pair%%:*}
		dst=$claude_dir/${pair#*:}
		[[ "$(readlink "$dst")" == "$src" ]] || { fail "${FUNCNAME[0]}" "$dst does not link to $src"; return; }
	done
	[[ ! -e "$claude_dir/skills/learn" && ! -L "$claude_dir/skills/learn" ]] ||
		{ fail "${FUNCNAME[0]}" "learn skill is still linked"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_backs_up_and_keeps_other_skills() {
	setup
	CLAUDE_DIR=$claude_dir \
		GO_CACHE_DIR=$claude_dir/claude-go \
		CARGO_CACHE_DIR=$claude_dir/claude-cargo \
		"$repo/install.sh" desktop >/dev/null

	[[ "$(cat "$claude_dir"/dotclaude-backup/*/CLAUDE.md)" == old ]] ||
		{ fail "${FUNCNAME[0]}" "no CLAUDE.md backup"; return; }
	[[ "$(cat "$claude_dir"/dotclaude-backup/*/settings.json)" == '{"old": true}' ]] ||
		{ fail "${FUNCNAME[0]}" "no settings.json backup"; return; }
	compgen -G "$claude_dir/dotclaude-backup/*/card" >/dev/null || { fail "${FUNCNAME[0]}" "no card backup"; return; }
	! compgen -G "$claude_dir/dotclaude-backup/*/project" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "stale project link backed up"; return; }
	[[ "$(readlink "$claude_dir/skills/project")" == "$repo/skills/project" ]] ||
		{ fail "${FUNCNAME[0]}" "stale project link not replaced"; return; }
	[[ "$(readlink "$claude_dir/skills/obsidian-notes")" == /nonexistent/obsidian-notes ]] ||
		{ fail "${FUNCNAME[0]}" "obsidian-notes changed"; return; }
	[[ -d "$claude_dir/skills/other" ]] || { fail "${FUNCNAME[0]}" "other skill removed"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_is_idempotent() {
	setup
	CLAUDE_DIR=$claude_dir \
		GO_CACHE_DIR=$claude_dir/claude-go \
		CARGO_CACHE_DIR=$claude_dir/claude-cargo \
		"$repo/install.sh" desktop >/dev/null

	local out
	out=$(CLAUDE_DIR=$claude_dir \
		GO_CACHE_DIR=$claude_dir/claude-go \
		CARGO_CACHE_DIR=$claude_dir/claude-cargo \
		"$repo/install.sh" desktop)

	[[ -z "$out" ]] || { fail "${FUNCNAME[0]}" "second run moved files: $out"; return; }
	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_fresh_dir() {
	local fresh_dir=$tmp_root/fresh/.claude
	CLAUDE_DIR=$fresh_dir \
		GO_CACHE_DIR=$tmp_root/fresh/claude-go \
		CARGO_CACHE_DIR=$tmp_root/fresh/claude-cargo \
		"$repo/install.sh" desktop >/dev/null

	[[ "$(readlink "$fresh_dir/skills/card")" == "$repo/skills/card" ]] ||
		{ fail "${FUNCNAME[0]}" "card not linked in fresh dir"; return; }
	[[ "$(readlink "$fresh_dir/skills/retro")" == "$repo/skills/retro" ]] ||
		{ fail "${FUNCNAME[0]}" "retro not linked in fresh dir"; return; }
	[[ ! -e "$fresh_dir/dotclaude-backup" ]] || { fail "${FUNCNAME[0]}" "backup made with nothing to replace"; return; }
	[[ -d "$tmp_root/fresh/claude-go/tmp" ]] || { fail "${FUNCNAME[0]}" "Go temp folder not created"; return; }
	[[ -d "$tmp_root/fresh/claude-cargo" ]] || { fail "${FUNCNAME[0]}" "cargo home not created"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_records_commit() {
	setup
	CLAUDE_DIR=$claude_dir \
		GO_CACHE_DIR=$claude_dir/claude-go \
		CARGO_CACHE_DIR=$claude_dir/claude-cargo \
		"$repo/install.sh" desktop >/dev/null

	[[ -f "$claude_dir/dotclaude-commit" &&
		"$(cat "$claude_dir/dotclaude-commit")" == "$(git -C "$repo" rev-parse HEAD)" ]] ||
		{ fail "${FUNCNAME[0]}" "dotclaude-commit does not hold HEAD"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_vm_installs_managed_files() {
	local managed_dir=$tmp_root/vm/etc/claude-code
	mkdir -p "$managed_dir"
	mkdir -p "$tmp_root/vm/home/dev"
	echo old >"$managed_dir/managed-settings.json"
	chmod 600 "$managed_dir/managed-settings.json"
	MANAGED_DIR=$managed_dir VM_HOME=$tmp_root/vm/home/dev "$repo/install.sh" vm >/dev/null

	local pair src dst
	mkdir -p "$managed_dir/.claude/skills/card"
	echo stale >"$managed_dir/.claude/skills/card/stale.md"
	MANAGED_DIR=$managed_dir VM_HOME=$tmp_root/vm/home/dev "$repo/install.sh" vm >/dev/null

	for pair in \
		"settings/vm-managed.json:managed-settings.json" \
		"settings/vm-managed-mcp.json:managed-mcp.json" \
		"CLAUDE.md:CLAUDE.md" \
		"skills/card/SKILL.md:.claude/skills/card/SKILL.md" \
		"skills/card/scripts/jira.py:.claude/skills/card/scripts/jira.py" \
		"skills/card/scripts/review_drafts.py:.claude/skills/card/scripts/review_drafts.py" \
		"skills/card/security-checklist.md:.claude/skills/card/security-checklist.md" \
		"skills/audit/SKILL.md:.claude/skills/audit/SKILL.md" \
		"skills/vibe/SKILL.md:.claude/skills/vibe/SKILL.md" \
		"skills/promote/SKILL.md:.claude/skills/promote/SKILL.md" \
		"skills/repo-security-review/SKILL.md:.claude/skills/repo-security-review/SKILL.md" \
		"skills/retro/SKILL.md:.claude/skills/retro/SKILL.md"; do
		src=$repo/${pair%%:*}
		dst=$managed_dir/${pair#*:}
		[[ -f "$dst" && ! -L "$dst" ]] || { fail "${FUNCNAME[0]}" "$dst is not a regular file"; return; }
		cmp -s "$src" "$dst" || { fail "${FUNCNAME[0]}" "$dst differs from $src"; return; }
		[[ "$(stat -c %a "$dst")" == 644 ]] || { fail "${FUNCNAME[0]}" "$dst mode is not 644"; return; }
	done

	[[ "$(stat -c %a "$managed_dir/statusline.sh")" == 755 ]] ||
		{ fail "${FUNCNAME[0]}" "statusline.sh mode is not 755"; return; }
	cmp -s "$repo/statusline.sh" "$managed_dir/statusline.sh" ||
		{ fail "${FUNCNAME[0]}" "statusline.sh differs"; return; }
	[[ -f "$managed_dir/dotclaude-commit" &&
		"$(cat "$managed_dir/dotclaude-commit")" == "$(git -C "$repo" rev-parse HEAD)" ]] ||
		{ fail "${FUNCNAME[0]}" "vm dotclaude-commit does not hold HEAD"; return; }
	[[ "$(stat -c %a "$managed_dir/dotclaude-commit")" == 644 ]] ||
		{ fail "${FUNCNAME[0]}" "dotclaude-commit mode is not 644"; return; }
	[[ ! -e "$managed_dir/.claude/skills/card/stale.md" ]] || { fail "${FUNCNAME[0]}" "stale skill file kept"; return; }
	[[ "$(stat -c %a "$managed_dir/.claude/skills/card/scripts")" == 755 ]] ||
		{ fail "${FUNCNAME[0]}" "skill folder mode is not 755"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_vm_links_user_skills() {
	local managed_dir=$tmp_root/link/etc/claude-code vm_home=$tmp_root/link/home/dev
	mkdir -p "$vm_home"
	MANAGED_DIR=$managed_dir VM_HOME=$vm_home "$repo/install.sh" vm >/dev/null

	[[ "$(readlink "$vm_home/.claude/skills")" == "$managed_dir/.claude/skills" ]] ||
		{ fail "${FUNCNAME[0]}" "skills folder does not link to the managed copy"; return; }
	[[ -f "$vm_home/.claude/skills/card/scripts/jira.py" && -r "$vm_home/.claude/skills/card/scripts/jira.py" ]] ||
		{ fail "${FUNCNAME[0]}" "jira.py is not readable through the link"; return; }
	[[ "$(stat -c %a "$vm_home/.claude")" == 700 ]] || { fail "${FUNCNAME[0]}" ".claude mode is not 700"; return; }
	[[ "$(stat -c %U:%G "$vm_home/.claude")" == "$(stat -c %U:%G "$vm_home")" ]] ||
		{ fail "${FUNCNAME[0]}" ".claude owner differs from the home folder's"; return; }
	[[ ! -e "$managed_dir/.claude/skills/learn" ]] || { fail "${FUNCNAME[0]}" "learn skill is still installed"; return; }

	MANAGED_DIR=$managed_dir VM_HOME=$vm_home "$repo/install.sh" vm >/dev/null

	[[ "$(readlink "$vm_home/.claude/skills")" == "$managed_dir/.claude/skills" ]] ||
		{ fail "${FUNCNAME[0]}" "skills link changed on re-run"; return; }
	[[ ! -e "$managed_dir/.claude/skills/skills" ]] ||
		{ fail "${FUNCNAME[0]}" "re-run nested a link in the target"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_non_git_copy_records_nothing() {
	local copy=$tmp_root/copy managed_dir=$tmp_root/copy-vm/etc/claude-code vm_home=$tmp_root/copy-vm/home/dev
	local target record
	mkdir -p "$copy" "$vm_home"
	cp -r "$repo"/{CLAUDE.md,install.sh,settings,skills,statusline.sh} "$copy/"
	setup

	for target in desktop vm; do
		if GIT_CEILING_DIRECTORIES=$tmp_root \
			CLAUDE_DIR=$claude_dir \
			GO_CACHE_DIR=$claude_dir/claude-go \
			CARGO_CACHE_DIR=$claude_dir/claude-cargo \
			MANAGED_DIR=$managed_dir \
			VM_HOME=$vm_home \
			"$copy/install.sh" "$target" >/dev/null 2>&1; then
			fail "${FUNCNAME[0]}" "$target install from a non-git copy exited 0"
			return
		fi
	done

	for record in "$claude_dir/dotclaude-commit" "$managed_dir/dotclaude-commit" "$managed_dir/instructions-commit"; do
		[[ ! -e "$record" ]] || { fail "${FUNCNAME[0]}" "$record written without a commit"; return; }
	done

	[[ -L "$claude_dir/CLAUDE.md" && -f "$managed_dir/managed-settings.json" ]] ||
		{ fail "${FUNCNAME[0]}" "install stopped before recording the commit"; return; }
	[[ ! -e "$managed_dir/CLAUDE.md" && ! -e "$managed_dir/.claude/skills" ]] ||
		{ fail "${FUNCNAME[0]}" "vm replaced the instructions without a commit"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

vm_install() {
	MANAGED_DIR=$1 VM_HOME=$2 "$repo/install.sh" vm >/dev/null
}

source_copy() {
	local dst=$1
	git clone -q "$repo" "$dst"
	git -C "$dst" checkout -q "$(git -C "$repo" rev-parse HEAD)"
}

commit_all() {
	git -C "$1" add -A
	git -C "$1" -c user.name=test -c user.email=test@example.com -c commit.gpgsign=false commit -q -m change
}

test_vm_instructions_copies_only_instructions() {
	local managed_dir=$tmp_root/instr/etc/claude-code vm_home=$tmp_root/instr/home/dev src=$tmp_root/src
	local before=$tmp_root/instr/before file
	mkdir -p "$vm_home"
	vm_install "$managed_dir" "$vm_home"
	cp -a "$managed_dir" "$before"

	source_copy "$src"
	echo vibe >>"$src/CLAUDE.md"
	echo vibe >>"$src/skills/card/SKILL.md"
	commit_all "$src"

	MANAGED_DIR=$managed_dir "$repo/install.sh" vm-instructions "$src" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "vm-instructions exited non-zero"; return; }

	for file in CLAUDE.md skills/card/SKILL.md; do
		local dst=$managed_dir/$file
		[[ $file == skills/* ]] && dst=$managed_dir/.claude/$file
		[[ -f "$dst" && ! -L "$dst" ]] || { fail "${FUNCNAME[0]}" "$dst is not a regular file"; return; }
		cmp -s "$src/$file" "$dst" || { fail "${FUNCNAME[0]}" "$dst differs from the source copy"; return; }
		[[ "$(stat -c %a "$dst")" == 644 ]] || { fail "${FUNCNAME[0]}" "$dst mode is not 644"; return; }
	done
	for file in managed-settings.json managed-mcp.json statusline.sh dotclaude-commit; do
		cmp -s "$before/$file" "$managed_dir/$file" || { fail "${FUNCNAME[0]}" "$file changed"; return; }
	done
	[[ "$(cat "$managed_dir/instructions-commit")" == "$(git -C "$src" rev-parse HEAD)" ]] ||
		{ fail "${FUNCNAME[0]}" "instructions-commit does not hold the source HEAD"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_vm_instructions_drops_skills_the_source_lacks() {
	local managed_dir=$tmp_root/drop/etc/claude-code
	mkdir -p "$managed_dir/.claude/skills/stale"
	echo stale >"$managed_dir/.claude/skills/stale/SKILL.md"

	MANAGED_DIR=$managed_dir "$repo/install.sh" vm-instructions >/dev/null ||
		{ fail "${FUNCNAME[0]}" "vm-instructions exited non-zero"; return; }

	[[ ! -e "$managed_dir/.claude/skills/stale" ]] || { fail "${FUNCNAME[0]}" "stale skill kept"; return; }
	[[ -f "$managed_dir/.claude/skills/card/SKILL.md" ]] || { fail "${FUNCNAME[0]}" "card skill not installed"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_vm_instructions_refuses_symlinks() {
	local managed_dir=$tmp_root/links/etc/claude-code vm_home=$tmp_root/links/home/dev
	local before=$tmp_root/links/before case src link code err n=0
	mkdir -p "$vm_home"
	vm_install "$managed_dir" "$vm_home"
	cp -a "$managed_dir" "$before"

	for case in CLAUDE.md skills skills/card skills/card/SKILL.md; do
		n=$((n + 1))
		src=$tmp_root/links/src$n
		source_copy "$src"
		link=$src/$case
		rm -rf "$link"
		ln -s /etc/hostname "$link"

		code=0
		err=$(MANAGED_DIR=$managed_dir "$repo/install.sh" vm-instructions "$src" 2>&1 >/dev/null) || code=$?
		[[ $code -eq 1 ]] || { fail "${FUNCNAME[0]}" "linked $case exited $code, want 1"; return; }
		[[ "$err" == "installing instructions: $link is a symlink" ]] ||
			{ fail "${FUNCNAME[0]}" "linked $case printed '$err'"; return; }
		diff -r "$before" "$managed_dir" >/dev/null ||
			{ fail "${FUNCNAME[0]}" "linked $case changed the managed files"; return; }
	done

	echo "PASS ${FUNCNAME[0]}"
}

test_vm_instructions_from_non_git_copy_changes_nothing() {
	local managed_dir=$tmp_root/nogit/etc/claude-code vm_home=$tmp_root/nogit/home/dev
	local before=$tmp_root/nogit/before src=$tmp_root/nogit/src
	mkdir -p "$vm_home" "$src"
	vm_install "$managed_dir" "$vm_home"
	cp -a "$managed_dir" "$before"
	cp -r "$repo"/{CLAUDE.md,skills} "$src/"
	echo vibe >>"$src/CLAUDE.md"

	local code=0 err
	err=$(GIT_CEILING_DIRECTORIES=$tmp_root/nogit MANAGED_DIR=$managed_dir \
		"$repo/install.sh" vm-instructions "$src" 2>&1 >/dev/null) || code=$?
	[[ $code -eq 1 ]] || { fail "${FUNCNAME[0]}" "exited $code, want 1"; return; }
	[[ "$err" == "installing instructions: $src is not a git checkout" ]] ||
		{ fail "${FUNCNAME[0]}" "printed '$err'"; return; }
	diff -r "$before" "$managed_dir" >/dev/null || { fail "${FUNCNAME[0]}" "managed files changed"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_vm_records_both_commits() {
	local managed_dir=$tmp_root/both/etc/claude-code vm_home=$tmp_root/both/home/dev file
	mkdir -p "$vm_home"
	vm_install "$managed_dir" "$vm_home"

	for file in dotclaude-commit instructions-commit; do
		[[ "$(cat "$managed_dir/$file")" == "$(git -C "$repo" rev-parse HEAD)" ]] ||
			{ fail "${FUNCNAME[0]}" "$file does not hold HEAD"; return; }
	done

	echo "PASS ${FUNCNAME[0]}"
}

desktop_install() {
	CLAUDE_DIR=$claude_dir \
		GO_CACHE_DIR=$claude_dir/claude-go \
		CARGO_CACHE_DIR=$claude_dir/claude-cargo \
		"$repo/install.sh" desktop >/dev/null
}

desktop_instructions() {
	CLAUDE_DIR=$claude_dir INSTRUCTIONS_DIR=$1 "$repo/install.sh" desktop-instructions "$2" "$3"
}

links_snapshot() {
	local name
	for name in CLAUDE.md settings.json statusline.sh skills/card skills/retro; do
		printf '%s -> %s\n' "$name" "$(readlink "$claude_dir/$name")"
	done
	cat "$claude_dir/dotclaude-commit" "$claude_dir/instructions-commit"
}

test_desktop_instructions_links_the_commit() {
	setup
	local instructions_dir=$tmp_root/di/share/instructions src=$tmp_root/di/src sha file
	local settings statusline dotclaude_commit
	desktop_install
	settings=$(readlink "$claude_dir/settings.json")
	statusline=$(readlink "$claude_dir/statusline.sh")
	dotclaude_commit=$(cat "$claude_dir/dotclaude-commit")

	source_copy "$src"
	echo vibe >>"$src/CLAUDE.md"
	echo vibe >>"$src/skills/card/SKILL.md"
	commit_all "$src"
	sha=$(git -C "$src" rev-parse HEAD)
	echo uncommitted >>"$src/CLAUDE.md"
	echo uncommitted >>"$src/skills/card/SKILL.md"

	desktop_instructions "$instructions_dir" "$src" "$sha" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "desktop-instructions exited non-zero"; return; }

	[[ "$(readlink "$claude_dir/CLAUDE.md")" == "$instructions_dir/CLAUDE.md" ]] ||
		{ fail "${FUNCNAME[0]}" "CLAUDE.md does not link into the instructions copy"; return; }
	[[ "$(readlink "$claude_dir/skills/card")" == "$instructions_dir/skills/card" ]] ||
		{ fail "${FUNCNAME[0]}" "card skill does not link into the instructions copy"; return; }
	for file in CLAUDE.md skills/card/SKILL.md; do
		[[ "$(cat "$claude_dir/$file")" == "$(git -C "$src" show "$sha:$file")" ]] ||
			{ fail "${FUNCNAME[0]}" "$file does not show the committed content"; return; }
	done
	[[ "$(readlink "$claude_dir/settings.json")" == "$settings" ]] ||
		{ fail "${FUNCNAME[0]}" "settings.json changed"; return; }
	[[ "$(readlink "$claude_dir/statusline.sh")" == "$statusline" ]] ||
		{ fail "${FUNCNAME[0]}" "statusline.sh changed"; return; }
	[[ "$(cat "$claude_dir/dotclaude-commit")" == "$dotclaude_commit" ]] ||
		{ fail "${FUNCNAME[0]}" "dotclaude-commit changed"; return; }
	[[ "$(cat "$claude_dir/instructions-commit")" == "$sha" ]] ||
		{ fail "${FUNCNAME[0]}" "instructions-commit does not hold the commit"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_restores_main_without_backups() {
	claude_dir=$tmp_root/restore/.claude
	local instructions_dir=$tmp_root/restore/share/instructions src=$tmp_root/restore/src sha
	desktop_install
	source_copy "$src"
	echo vibe >>"$src/CLAUDE.md"
	commit_all "$src"
	sha=$(git -C "$src" rev-parse HEAD)
	desktop_instructions "$instructions_dir" "$src" "$sha" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "desktop-instructions exited non-zero"; return; }

	desktop_install

	[[ "$(readlink "$claude_dir/CLAUDE.md")" == "$repo/CLAUDE.md" ]] ||
		{ fail "${FUNCNAME[0]}" "CLAUDE.md does not link back to the repo"; return; }
	[[ "$(readlink "$claude_dir/skills/card")" == "$repo/skills/card" ]] ||
		{ fail "${FUNCNAME[0]}" "card skill does not link back to the repo"; return; }
	[[ "$(cat "$claude_dir/instructions-commit")" == "$(cat "$claude_dir/dotclaude-commit")" ]] ||
		{ fail "${FUNCNAME[0]}" "instructions-commit differs from dotclaude-commit"; return; }
	[[ ! -e "$claude_dir/dotclaude-backup" ]] || { fail "${FUNCNAME[0]}" "switching back made a backup"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_instructions_swaps_to_the_next_commit() {
	setup
	local share=$tmp_root/dnext/share src=$tmp_root/dnext/src first second
	desktop_install
	source_copy "$src"
	echo first >>"$src/CLAUDE.md"
	commit_all "$src"
	first=$(git -C "$src" rev-parse HEAD)
	echo second >>"$src/CLAUDE.md"
	commit_all "$src"
	second=$(git -C "$src" rev-parse HEAD)

	desktop_instructions "$share/instructions" "$src" "$first" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "first desktop-instructions exited non-zero"; return; }
	desktop_instructions "$share/instructions" "$src" "$second" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "second desktop-instructions exited non-zero"; return; }

	[[ "$(cat "$claude_dir/CLAUDE.md")" == "$(git -C "$src" show "$second:CLAUDE.md")" ]] ||
		{ fail "${FUNCNAME[0]}" "CLAUDE.md does not show the second commit"; return; }
	[[ "$(cat "$claude_dir/instructions-commit")" == "$second" ]] ||
		{ fail "${FUNCNAME[0]}" "instructions-commit does not hold the second commit"; return; }
	[[ "$(find "$share" -mindepth 1 -maxdepth 1 | wc -l)" -eq 2 ]] ||
		{ fail "${FUNCNAME[0]}" "share holds more than the copy and its link"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_instructions_drops_skills_the_commit_lacks() {
	setup
	local share=$tmp_root/ddrop/share src=$tmp_root/ddrop/src
	desktop_install
	source_copy "$src"
	git -C "$src" rm -q -r skills/retro
	commit_all "$src"

	desktop_instructions "$share/instructions" "$src" "$(git -C "$src" rev-parse HEAD)" >/dev/null ||
		{ fail "${FUNCNAME[0]}" "desktop-instructions exited non-zero"; return; }

	[[ ! -e "$claude_dir/skills/retro" && ! -L "$claude_dir/skills/retro" ]] ||
		{ fail "${FUNCNAME[0]}" "retro skill is still linked"; return; }
	[[ "$(readlink "$claude_dir/skills/card")" == "$share/instructions/skills/card" ]] ||
		{ fail "${FUNCNAME[0]}" "card skill does not link into the instructions copy"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_instructions_refuses_unreadable_commit() {
	setup
	local share=$tmp_root/dmiss/share nogit=$tmp_root/dmiss/nogit before code err src commit pair
	local missing=0000000000000000000000000000000000000000 head
	desktop_install
	before=$(links_snapshot)
	mkdir -p "$nogit"
	head=$(git -C "$repo" rev-parse HEAD)

	for pair in "$repo:$missing" "$nogit:$head"; do
		src=${pair%%:*}
		commit=${pair#*:}
		code=0
		err=$(GIT_CEILING_DIRECTORIES=$tmp_root/dmiss desktop_instructions "$share/instructions" "$src" "$commit" \
			2>&1 >/dev/null) || code=$?
		[[ $code -eq 1 ]] || { fail "${FUNCNAME[0]}" "$src $commit exited $code, want 1"; return; }
		[[ "$err" == "installing instructions: reading commit $commit from $src" ]] ||
			{ fail "${FUNCNAME[0]}" "$src $commit printed '$err'"; return; }
		[[ "$(links_snapshot)" == "$before" ]] || { fail "${FUNCNAME[0]}" "$src $commit changed links"; return; }
		[[ -z "$(ls -A "$share" 2>/dev/null)" ]] || { fail "${FUNCNAME[0]}" "$src $commit left files"; return; }
	done

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_instructions_refuses_symlinks() {
	setup
	local share=$tmp_root/dlinks/share src=$tmp_root/dlinks/src before code err
	desktop_install
	before=$(links_snapshot)
	source_copy "$src"
	ln -s /etc/hostname "$src/skills/card/link"
	commit_all "$src"

	code=0
	err=$(desktop_instructions "$share/instructions" "$src" "$(git -C "$src" rev-parse HEAD)" 2>&1 >/dev/null) ||
		code=$?
	[[ $code -eq 1 ]] || { fail "${FUNCNAME[0]}" "exited $code, want 1"; return; }
	[[ "$err" == "installing instructions: skills/card/link is a symlink" ]] ||
		{ fail "${FUNCNAME[0]}" "printed '$err'"; return; }
	[[ "$(links_snapshot)" == "$before" ]] || { fail "${FUNCNAME[0]}" "links changed"; return; }
	[[ -z "$(ls -A "$share" 2>/dev/null)" ]] || { fail "${FUNCNAME[0]}" "left files in $share"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_instructions_refuses_bad_commit() {
	setup
	local share=$tmp_root/dbad/share before commit code err
	desktop_install
	before=$(links_snapshot)

	for commit in abc "$(printf 'A%.0s' {1..40})" origin/vibe --output=x; do
		code=0
		err=$(desktop_instructions "$share/instructions" "$repo" "$commit" 2>&1 >/dev/null) || code=$?
		[[ $code -eq 2 ]] || { fail "${FUNCNAME[0]}" "commit '$commit' exited $code, want 2"; return; }
		[[ "$err" == "installing instructions: invalid commit $commit" ]] ||
			{ fail "${FUNCNAME[0]}" "commit '$commit' printed '$err'"; return; }
		[[ "$(links_snapshot)" == "$before" ]] || { fail "${FUNCNAME[0]}" "commit '$commit' changed links"; return; }
		[[ ! -e "$share" ]] || { fail "${FUNCNAME[0]}" "commit '$commit' created $share"; return; }
	done

	code=0
	err=$(desktop_instructions "$share/instructions" "" "$(git -C "$repo" rev-parse HEAD)" 2>&1 >/dev/null) || code=$?
	[[ $code -eq 2 ]] || { fail "${FUNCNAME[0]}" "empty source exited $code, want 2"; return; }
	[[ "$err" == "usage: install.sh desktop|vm|vm-instructions [SRC]|desktop-instructions SRC COMMIT" ]] ||
		{ fail "${FUNCNAME[0]}" "empty source printed '$err'"; return; }
	[[ "$(links_snapshot)" == "$before" && ! -e "$share" ]] ||
		{ fail "${FUNCNAME[0]}" "empty source changed files"; return; }

	echo "PASS ${FUNCNAME[0]}"
}

test_unknown_target() {
	setup

	local target code err
	for target in laptop ""; do
		code=0
		err=$(CLAUDE_DIR=$claude_dir "$repo/install.sh" $target 2>&1 >/dev/null) || code=$?
		[[ $code -eq 2 ]] || { fail "${FUNCNAME[0]}" "target '$target' exited $code, want 2"; return; }
		[[ "$err" == "usage: install.sh desktop|vm|vm-instructions [SRC]|desktop-instructions SRC COMMIT" ]] ||
			{ fail "${FUNCNAME[0]}" "target '$target' printed '$err'"; return; }
	done

	echo "PASS ${FUNCNAME[0]}"
}

test_desktop_links_files
test_desktop_backs_up_and_keeps_other_skills
test_desktop_is_idempotent
test_desktop_fresh_dir
test_desktop_records_commit
test_vm_installs_managed_files
test_vm_links_user_skills
test_non_git_copy_records_nothing
test_vm_instructions_copies_only_instructions
test_vm_instructions_drops_skills_the_source_lacks
test_vm_instructions_refuses_symlinks
test_vm_instructions_from_non_git_copy_changes_nothing
test_vm_records_both_commits
test_desktop_instructions_links_the_commit
test_desktop_restores_main_without_backups
test_desktop_instructions_swaps_to_the_next_commit
test_desktop_instructions_drops_skills_the_commit_lacks
test_desktop_instructions_refuses_unreadable_commit
test_desktop_instructions_refuses_symlinks
test_desktop_instructions_refuses_bad_commit
test_unknown_target
exit "$((failures > 0))"
