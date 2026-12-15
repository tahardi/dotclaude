#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
claude_dir=${CLAUDE_DIR:-$HOME/.claude}
managed_dir=${MANAGED_DIR:-/etc/claude-code}
go_cache_dir=${GO_CACHE_DIR:-$HOME/.cache/claude-go}
cargo_home=${CARGO_CACHE_DIR:-$HOME/.cache/claude-cargo}
vm_home=${VM_HOME:-/home/dev}
backup_dir=$claude_dir/dotclaude-backup/$(date +%Y%m%d%H%M%S)
skills=(audit card learn project refine repo-security-review retro)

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

record_commit() {
	local commit

	commit=$(git -C "$repo" rev-parse HEAD)
	printf '%s\n' "$commit" >"$1"
	chmod 0644 "$1"
}

desktop() {
	local skill

	mkdir -p "$claude_dir/skills" "$go_cache_dir/tmp" "$cargo_home"
	link "$repo/CLAUDE.md" "$claude_dir/CLAUDE.md"
	link "$repo/settings/desktop.json" "$claude_dir/settings.json"
	link "$repo/statusline.sh" "$claude_dir/statusline.sh"

	for skill in "${skills[@]}"; do
		link "$repo/skills/$skill" "$claude_dir/skills/$skill"
	done

	record_commit "$claude_dir/dotclaude-commit"
}

vm() {
	local skill file mem_settings mem_config as_owner=()

	install -D -m 0644 "$repo/settings/vm-managed.json" "$managed_dir/managed-settings.json"
	install -D -m 0644 "$repo/settings/vm-managed-mcp.json" "$managed_dir/managed-mcp.json"
	install -D -m 0644 "$repo/CLAUDE.md" "$managed_dir/CLAUDE.md"
	install -D -m 0755 "$repo/statusline.sh" "$managed_dir/statusline.sh"

	for skill in "${skills[@]}"; do
		rm -rf "$managed_dir/.claude/skills/$skill"

		while IFS= read -r -d '' file; do
			install -D -m 0644 "$repo/skills/$skill/$file" "$managed_dir/.claude/skills/$skill/$file"
		done < <(cd "$repo/skills/$skill" && find . -type f -not -path '*/__pycache__/*' -printf '%P\0')
	done

	install -d -o "$(stat -c %U "$vm_home")" -g "$(stat -c %G "$vm_home")" -m 0700 "$vm_home/.claude"
	ln -sfn "$managed_dir/.claude/skills" "$vm_home/.claude/skills"

	if ((EUID == 0)); then
		as_owner=(
			setpriv
			--reuid "$(stat -c %u "$vm_home")"
			--regid "$(stat -c %g "$vm_home")"
			--clear-groups
		)
	fi

	mem_settings=$vm_home/.claude-mem/settings.json
	"${as_owner[@]}" install -d -m 0700 "$vm_home/.claude-mem"

	if ! "${as_owner[@]}" jq -e '.CLAUDE_MEM_LOCAL_API_TOKEN // "" | test("\\S")' "$mem_settings" >/dev/null 2>&1; then
		mem_config=$("${as_owner[@]}" cat "$mem_settings" 2>/dev/null || true)
		mem_config=$(token=$(od -An -tx1 -N32 /dev/urandom | tr -d ' \n') \
			jq -s '(.[0] // {}) | .CLAUDE_MEM_LOCAL_API_TOKEN = env.token' <<<"$mem_config" 2>/dev/null) ||
			{ echo "reading $mem_settings: not a JSON object" >&2; return 1; }

		"${as_owner[@]}" install -m 0600 /dev/null "$mem_settings.new"
		"${as_owner[@]}" tee "$mem_settings.new" <<<"$mem_config" >/dev/null
		"${as_owner[@]}" mv -f "$mem_settings.new" "$mem_settings"
	fi

	record_commit "$managed_dir/dotclaude-commit"
}

case "${1:-}" in
	desktop) desktop ;;
	vm) vm ;;
	*)
		echo "usage: install.sh desktop|vm" >&2
		exit 2
		;;
esac
