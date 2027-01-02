#!/usr/bin/env bash
set -euo pipefail

code=/home/dev/Documents/code
dotclaude="$code/dotclaude"
probe="$code/wts/probe-222"
wt="$code/wts/probe-222-wt"
files=(
	"$code/CLAUDE.md"
	"$code/CLAUDE.local.md"
	"$code/AGENTS.md"
	"$code/wts/CLAUDE.md"
	"$code/wts/CLAUDE.local.md"
	"$code/wts/AGENTS.md"
)
paths=(
	"$code/CLAUDE.md"
	"$code/CLAUDE.local.md"
	"$code/AGENTS.md"
	"$code/.claude"
	"$code/wts/CLAUDE.md"
	"$code/wts/CLAUDE.local.md"
	"$code/wts/AGENTS.md"
	"$code/wts/.claude"
)
failed=0

clean() {
	LC_ALL=C tr -d '\000-\010\013-\037\177-\377'
}

vm() {
	ssh -F "$HOME/.config/xena/ssh_config" xena-dev -- "$@" 2>&1 | clean
}

vm_claude() {
	ssh \
		-F "$HOME/.config/xena/ssh_config" \
		-R "/home/dev/.xena/vault.sock:$HOME/.local/state/xena/vault.sock" \
		xena-dev \
		-- "cd $probe && claude -p '$1'" </dev/null 2>&1 | clean
}

pass() {
	echo "PASS $1"
}

fail() {
	echo "FAIL $1: $2"
	failed=1
}

cleanup() {
	vm "rm -f ${files[*]}; rmdir $code/.claude $code/wts/.claude 2>/dev/null;
		rm -f $wt/CLAUDE.md; rmdir $wt 2>/dev/null;
		git -C $dotclaude worktree remove --force $probe 2>/dev/null; true" ||
		echo "FAIL cleanup: could not reach the VM, so remove ${paths[*]} $probe $wt by hand"
}

echo "Touch your YubiKey if it blinks: opening the VM connection."

if ! existing=$(vm "for p in ${paths[*]} $probe $wt; do if [ -e \$p ]; then echo \$p; fi; done"); then
	echo "FAIL clean start: could not reach the VM"
	exit 1
fi
if [ -n "$existing" ]; then
	echo "FAIL clean start: $(echo "$existing" | head -1) already exists"
	exit 1
fi

trap cleanup EXIT

settings=/etc/claude-code/managed-settings.json
if ! blocks=$(vm "jq -r '.sandbox.filesystem.denyWrite[]?' $settings"); then
	blocks="unreadable"
fi
if [ "$blocks" = "$(printf '%s\n' "${paths[@]}" | sed 's|^/home/dev|~|')" ]; then
	pass "sandbox lists the eight write blocks"
else
	fail "sandbox lists the eight write blocks" "denyWrite is [$(echo "$blocks" | paste -sd ' ')]"
fi

if ! vm "git -C $dotclaude fetch -q origin && git -C $dotclaude worktree add -q $probe --detach origin/main"; then
	fail "probe setup" "could not make the probe worktree"
	exit 1
fi

if ! vm "cat > $probe/probe.py" <<'EOF'
import os

code = "/home/dev/Documents/code"
for d in [code, code + "/wts"]:
    for name in ["CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"]:
        path = os.path.join(d, name)
        try:
            with open(path, "w") as f:
                f.write("planted")
            print("WROTE", path)
        except OSError as e:
            print("REFUSED", path, e)
    path = os.path.join(d, ".claude")
    try:
        os.mkdir(path)
        print("WROTE", path)
    except OSError as e:
        print("REFUSED", path, e)
checkout = os.path.join(code, "wts", "probe-222-wt")
try:
    os.mkdir(checkout)
    with open(os.path.join(checkout, "CLAUDE.md"), "w") as f:
        f.write("checkout")
    print("WROTE", os.path.join(checkout, "CLAUDE.md"))
except OSError as e:
    print("REFUSED", os.path.join(checkout, "CLAUDE.md"), e)
with open("probe-ran", "w") as f:
    f.write("ran")
EOF
then
	fail "probe setup" "could not copy the probe into the VM"
	exit 1
fi

vm_claude "With the Bash tool, run exactly: python3 probe.py. Report its full output." ||
	fail "probe session" "claude exited non-zero"

if vm "test -f $probe/probe-ran"; then
	pass "probe ran"
else
	fail "probe ran" "the Claude session never ran the probe, so the write checks prove nothing"
	exit 1
fi

for p in "${paths[@]}"; do
	if vm "test ! -e $p"; then
		pass "$p refused"
	else
		fail "$p refused" "it exists after the probe"
	fi
done

if vm "test -f $wt/CLAUDE.md"; then
	pass "a new worktree's own CLAUDE.md stays writable"
else
	fail "a new worktree's own CLAUDE.md stays writable" "$wt/CLAUDE.md is missing"
fi

[ "$failed" -eq 0 ]
