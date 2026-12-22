#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
claude_dir=${CLAUDE_DIR:-$HOME/.claude}
managed_dir=${MANAGED_DIR:-/etc/claude-code}
go_cache_dir=${GO_CACHE_DIR:-$HOME/.cache/claude-go}
cargo_home=${CARGO_CACHE_DIR:-$HOME/.cache/claude-cargo}
vm_home=${VM_HOME:-/home/dev}
instructions_dir=${INSTRUCTIONS_DIR:-$HOME/.local/share/dotclaude/instructions}
backup_dir=$claude_dir/dotclaude-backup/$(date +%Y%m%d%H%M%S)
skills=(audit card project promote refine repo-security-review retro vibe)

link() {
	local src=$1 dst=$2

	if [[ -L "$dst" && "$(readlink "$dst")" == "$src" ]]; then
		return
	fi

	if [[ -e "$dst" || -L "$dst" ]]; then
		mkdir -p "$backup_dir"
		mv "$dst" "$backup_dir/"
		echo "moved $dst to $backup_dir"
	fi

	ln -s "$src" "$dst"
}

write_commit() {
	printf '%s\n' "$2" >"$1"
	chmod 0644 "$1"
}

record_commit() {
	local commit

	commit=$(git -C "$2" rev-parse HEAD)
	write_commit "$1" "$commit"
}

usage() {
	echo "usage: install.sh desktop|vm|vm-instructions [SRC]|desktop-instructions SRC COMMIT" >&2
	exit 2
}

replace_link() {
	local src=$1 dst=$2

	if [[ -L "$dst" ]]; then
		ln -sfn "$src" "$dst"
	else
		link "$src" "$dst"
	fi
}

link_instructions() {
	local skill

	replace_link "$1/CLAUDE.md" "$claude_dir/CLAUDE.md"
	for skill in "${skills[@]}"; do
		if [[ -e "$1/skills/$skill" ]]; then
			replace_link "$1/skills/$skill" "$claude_dir/skills/$skill"
		elif [[ -L "$claude_dir/skills/$skill" ]]; then
			rm "$claude_dir/skills/$skill"
		fi
	done
}

desktop() {
	local commit

	mkdir -p "$claude_dir/skills" "$go_cache_dir/tmp" "$cargo_home"
	link_instructions "$repo"
	replace_link "$repo/settings/desktop.json" "$claude_dir/settings.json"
	replace_link "$repo/statusline.sh" "$claude_dir/statusline.sh"

	commit=$(git -C "$repo" rev-parse HEAD)
	write_commit "$claude_dir/dotclaude-commit" "$commit"
	write_commit "$claude_dir/instructions-commit" "$commit"
}

desktop_instructions() {
	local src=$1 commit=$2 parent link old

	[[ -n "$src" ]] || usage
	if [[ ! "$commit" =~ ^[0-9a-f]{40}$ ]]; then
		echo "installing instructions: invalid commit $commit" >&2
		exit 2
	fi

	parent=$(dirname "$instructions_dir")
	mkdir -p "$parent" "$claude_dir/skills"
	extract=$(mktemp -d "$parent/.instructions.XXXXXX")
	trap '[[ -z "$extract" ]] || rm -rf "$extract" "$extract.link"' EXIT
	if ! git -C "$src" archive "$commit" CLAUDE.md skills 2>/dev/null | tar -x -C "$extract" 2>/dev/null; then
		echo "installing instructions: reading commit $commit from $src" >&2
		exit 1
	fi

	link=$(cd "$extract" && find . -type l -printf '%P\n' -quit)
	if [[ -n "$link" ]]; then
		echo "installing instructions: $link is a symlink" >&2
		exit 1
	fi

	old=$(readlink "$instructions_dir" || true)
	ln -s "$(basename "$extract")" "$extract.link"
	mv -T "$extract.link" "$instructions_dir"
	[[ -z "$old" ]] || rm -rf "${parent:?}/$old"
	extract=
	link_instructions "$instructions_dir"
	write_commit "$claude_dir/instructions-commit" "$commit"
}

install_instructions() {
	local src=$1 skill file link commit

	link=$(find "$src/CLAUDE.md" "$src/skills" -type l -print -quit)
	if [[ -n "$link" ]]; then
		echo "installing instructions: $link is a symlink" >&2
		exit 1
	fi
	if ! commit=$(git -C "$src" rev-parse HEAD 2>/dev/null); then
		echo "installing instructions: $src is not a git checkout" >&2
		exit 1
	fi

	rm -rf "$managed_dir/.claude/skills"
	install -D -m 0644 "$src/CLAUDE.md" "$managed_dir/CLAUDE.md"

	for skill in "${skills[@]}"; do
		while IFS= read -r -d '' file; do
			install -D -m 0644 "$src/skills/$skill/$file" "$managed_dir/.claude/skills/$skill/$file"
		done < <(cd "$src/skills/$skill" && find . -type f -not -path '*/__pycache__/*' -printf '%P\0')
	done

	write_commit "$managed_dir/instructions-commit" "$commit"
}

vm() {
	install -D -m 0644 "$repo/settings/vm-managed.json" "$managed_dir/managed-settings.json"
	install -D -m 0644 "$repo/settings/vm-managed-mcp.json" "$managed_dir/managed-mcp.json"
	install -D -m 0755 "$repo/statusline.sh" "$managed_dir/statusline.sh"
	install_instructions "$repo"

	install -d -o "$(stat -c %U "$vm_home")" -g "$(stat -c %G "$vm_home")" -m 0700 "$vm_home/.claude"
	ln -sfn "$managed_dir/.claude/skills" "$vm_home/.claude/skills"
	record_commit "$managed_dir/dotclaude-commit" "$repo"
}

case "${1:-}" in
	desktop) desktop ;;
	vm) vm ;;
	vm-instructions) install_instructions "$(realpath "${2:-$repo}")" ;;
	desktop-instructions) desktop_instructions "${2:-}" "${3:-}" ;;
	*) usage ;;
esac
