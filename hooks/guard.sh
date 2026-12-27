#!/bin/sh
# my-tech-team guard (Claude Code PreToolUse hook for Bash).
# Asks the PM before risky commands. It never denies and fails open:
# if anything goes wrong it prints nothing, so normal permissions apply.
input=$(cat 2>/dev/null) || exit 0
# Read only the command: drop the description field, then make every line
# of the command its own command (JSON "\n" becomes ";", "\r" and "\t" spaces).
input=$(printf '%s' "$input" \
  | sed -E 's/"description":[[:space:]]*"([^"\\]|\\.)*"//' \
  | sed 's/\\n/;/g; s/\\[rt]/ /g') || exit 0

has() { printf '%s' "$input" | grep -Eq -- "$1"; }
hasi() { printf '%s' "$input" | grep -Eiq -- "$1"; }

W='(^|[^A-Za-z0-9_./-])'   # start of a command word
reason=""

# `pnpm exec`, `npm run`, `npm test` and similar run another tool, so a later -g
# is that tool's own flag (Playwright: filter tests by name), not a global
# install. Drop only that prefix: an install behind it is still seen.
PMOPT='(--dir|-C|--prefix|--filter|-F|--cwd|-w|--workspace)([[:space:]]+|=)[^[:space:]]+|workspace[[:space:]]+[^[:space:]]+|-s|--silent|-r|--recursive|-w|--workspace-root|--workspaces|--parallel'
PMRUN='exec|x|dlx|run|run-script|t|test(:[A-Za-z0-9:_-]+)?|playwright[[:space:]]+test'
norun=$(printf '%s' "$input" | sed -E "s#${W}(npm|pnpm|yarn|bun)([[:space:]]+(${PMOPT}))*[[:space:]]+(${PMRUN})[[:space:]]+#\\1#g") || norun=$input
hasnr() { printf '%s' "$norun" | grep -Eq -- "$1"; }
# npm@latest, "npm" or /usr/bin/npm: ask only with an install verb, because a
# quoted name with -g is usually a search (rg "npm" -g '*.md').
PMX="${W}(/[^[:space:]\"']*/)?(npm|pnpm|yarn|bun)(@[^[:space:]\"'\\\\]+)?(\\\\\"|')?[[:space:]]"
PMI='(i|install|add)[[:space:]]'
PMG='(-g|--global)([^A-Za-z-]|$)'

# Options before the git subcommand (`git -C <path> reset --hard`) must not
# hide it: drop them for the git rules. First set aside checkout, restore,
# reset and clean in a throwaway worktree in a temp folder. Stashes, branches
# and pushes are shared with the main repository, so they are not set aside.
gitcmd=$input
if ! has "(/tmp|/var/folders)/[^[:space:]\"]*\\.\\."; then
  gitcmd=$(printf '%s' "$input" | sed -E "s#${W}git[[:space:]]+-C[[:space:]]+(\\\\\"|')?(/private)?(/tmp|/var/folders)/[^][:space:]\"'\\\\;|&\$\`(){}*?[]+(\\\\\"|')?[[:space:]]+(checkout|restore|reset|clean)[[:space:]]#\\1git-temp #g") || gitcmd=$input
fi
GITVAL="([^][:space:]\"'\\\\;|&[]|[][]|\\\\\"[^\"\\\\]*\\\\\"|'[^']*'|\\\$\\([^)]*\\)|\\\\\\\\.)+"
GITOPT="(-C|-c|--git-dir|--work-tree|--namespace|--config-env)([[:space:]]+|=)${GITVAL}|--[a-z-]+(=${GITVAL})?|-[pP]"
gitcmd=$(printf '%s' "$gitcmd" | sed -E "s#${W}git([[:space:]]+(${GITOPT}))+[[:space:]]+#\\1git #g") || gitcmd=$input
hasgit() { printf '%s' "$gitcmd" | grep -Eq -- "$1"; }
# Judge each `git restore` on its own: a staged one never excuses a plain one.
plain_restore() {
  printf '%s' "$gitcmd" | tr ';|&' '\n\n\n' | grep -E -- "${W}git[[:space:]]+restore([[:space:]]|\$)" \
    | grep -Eqv -- '[[:space:]](--staged|-S)([^A-Za-z-]|$)'
}

# Recursive delete of an absolute, home or parent path. Temp paths are
# removed first, so they never excuse another target in the same command.
notmp=$input
if ! has "(/tmp|/var/folders)/[^[:space:]\"]*\\.\\."; then
  notmp=$(printf '%s' "$input" | sed -E 's#(\\")?(/private)?(/tmp|/var/folders)/[^[:space:]"\\]+##g') || notmp=$input
fi
if has "${W}rm[[:space:]]+(-[^[:space:]]+[[:space:]]+)*(-[A-Za-z]*[rR][A-Za-z]*|--recursive)" \
  && printf '%s' "$notmp" | grep -Eq -- "${W}rm[[:space:]][^|;&]*[[:space:]](\\\\\"|')?(/|~|\\\$\\{?HOME|\\.\\.(/|[[:space:]\\'\"]|\$))"; then
  reason="recursive delete outside the project"
elif hasgit "${W}git[[:space:]]+reset[[:space:]][^|;&]*--hard"; then
  reason="git reset --hard discards uncommitted work"
elif hasgit "${W}git[[:space:]]+stash[[:space:]]+(drop|clear)" \
  || hasgit "${W}git[[:space:]]+checkout[^|;&]*[[:space:]](--([[:space:]]|\$)|\\.([[:space:]\";&|]|\$))" \
  || hasgit "${W}git[[:space:]]+restore[^|;&]*[[:space:]](--worktree|-W)" || plain_restore; then
  reason="discards uncommitted work"
elif printf '%s' "$notmp" | grep -Eq -- "${W}find[[:space:]]+(\\\\\"|')?(/|~|\\\$\\{?HOME|\\.\\.(/|[[:space:]\\'\"]|\$))([^|;&]*[[:space:]])?(-delete|-exec(dir)?[[:space:]]+rm[[:space:]])"; then
  reason="deletes files outside the project"
elif hasgit "${W}git[[:space:]]+clean[[:space:]]+-[A-Za-z]*f"; then
  reason="git clean deletes untracked files"
elif hasgit "${W}git[[:space:]]+push[^|;&]*[[:space:]](-f|--force|--force-with-lease)([^A-Za-z-]|$)" \
  || hasgit "${W}git[[:space:]]+push[^|;&]*[[:space:]]\\+[^[:space:]\"]"; then
  reason="force-push rewrites remote history"
elif hasgit "${W}git[[:space:]]+push[^|;&]*[[:space:]](--delete|:[A-Za-z0-9])"; then
  reason="deletes a remote branch or tag"
elif hasgit "${W}git[[:space:]]+(branch[[:space:]]+(-d|-D|--delete)|tag[[:space:]]+(-d|--delete))"; then
  reason="deletes a branch or tag"
elif hasgit "${W}git[[:space:]]+config[[:space:]]+--global"; then
  reason="changes global git config"
elif has "${W}(pkill|killall)[[:space:]]" || has "${W}kill[[:space:]]+(-s[[:space:]]+|-n[[:space:]]+|-)(SIG)?(9|KILL)([^A-Za-z0-9]|$)" || has "xargs[[:space:]]+kill"; then
  reason="kills processes that may not belong to this task"
elif has "simctl[[:space:]]+(erase|delete)" || has "(-wipe-data|emulator[^|;&]*-wipe)" \
  || has "${W}adb[[:space:]][^|;&]*(uninstall|pm[[:space:]]+clear)"; then
  reason="erases a simulator, emulator or app data"
elif hasi "(psql|mysql|mariadb|sqlite3|duckdb|sqlcmd|mongosh)[^|;&]*(drop|truncate)[[:space:]]+(database|schema|table)"; then
  reason="drops or truncates database data"
elif has "${W}(/[^[:space:]\"']*/)?(sudo|doas)[[:space:]]"; then
  reason="runs a command as administrator (sudo or doas)"
elif has "(curl|wget)[^|]*\\|[[:space:]]*(sudo[[:space:]]+)?(ba|z|da)?sh([^A-Za-z]|$)"; then
  reason="pipes a download into a shell"
elif has "${W}brew[[:space:]]+(install|uninstall|reinstall|upgrade|tap)" \
  || hasnr "${W}(npm|pnpm|yarn)[[:space:]][^|;&]*(-g|--global|global[[:space:]]+add)([^A-Za-z-]|$)" \
  || has "${PMX}([^|;&]*[[:space:]])?${PMI}([^|;&]*[[:space:]])?${PMG}" \
  || has "${PMX}([^|;&]*[[:space:]])?(-g|--global|global)[[:space:]]+${PMI}" \
  || has "playwright[[:space:]]+install" || has "get\\.maestro\\.mobile\\.dev" \
  || has "${W}flutter[[:space:]]+upgrade" || has "${W}sdkmanager[[:space:]]"; then
  reason="installs or upgrades software on this machine"
elif { has "${W}(pip3?|python3?[[:space:]]+-m[[:space:]]+pip)[[:space:]]+install" \
    && ! has "${W}uv[[:space:]]+pip[[:space:]]+install"; } \
  || hasnr "${W}bun[[:space:]][^|;&]*(-g|--global)([^A-Za-z-]|$)" \
  || has "${W}(cargo|go|gem|pipx)[[:space:]]+install([[:space:]]|$)" \
  || has "${W}uv[[:space:]]+tool[[:space:]]+install"; then
  reason="installs software system-wide"
elif has ">>?[[:space:]]*(\\\\\")?(~|\\\$\\{?HOME\\}?)/\\.(zshrc|bashrc|bash_profile|profile|zprofile|claude/)" \
  || has "${W}defaults[[:space:]]+write" || has "${W}(chsh|launchctl)[[:space:]]"; then
  reason="changes shell, system or Claude Code settings"
elif has "${W}(mkfs|shutdown|reboot)([[:space:]]|$)" || has "diskutil[[:space:]]+(erase|partition)" || has "${W}dd[[:space:]]+if="; then
  reason="can damage disks or stop this machine"
elif has "${W}(chmod|chown)[[:space:]]+-R[[:space:]][^|;&]*[[:space:]](\\\\\"|')?(/|~|\\\$\\{?HOME)"; then
  reason="changes permissions recursively outside the project"
fi

[ -z "$reason" ] && exit 0
printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"my-tech-team guard: %s. Approve only if you expected this command."}}\n' "$reason"
exit 0
