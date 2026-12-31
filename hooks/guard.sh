#!/bin/sh
# my-tech-team guard (Claude Code PreToolUse hook for Bash).
# Risky command: the PM's session and other agents are asked first ("ask");
# a my-tech-team agent is refused at once ("deny") with a safe alternative,
# so it never waits for a click. An app that answers requests can set
# MY_TECH_TEAM_GUARD=ask in the hook's environment to get "ask" there too.
# It never answers "allow" and fails open: if anything goes wrong it prints
# nothing, so normal permissions apply.
LC_ALL=C
export LC_ALL
# guard.awk reads the JSON and leaves out words that are only data. It prints
# who runs the command ("team" or "other"), the command on one line, and that
# line again without the absolute paths inside the project.
parsed=$(awk -f "$(dirname "$0")/guard.awk" 2>/dev/null) || exit 0
[ -n "$parsed" ] || exit 0
# Not ${parsed%%..}: on a long command that takes minutes in some shells.
{ IFS= read -r who; IFS= read -r input; IFS= read -r noproject; } <<END
$parsed
END

has() { printf '%s' "$input" | grep -Eq -- "$1"; }
hasi() { printf '%s' "$input" | grep -Eiq -- "$1"; }

W='(^|[^A-Za-z0-9_./-])'   # start of a command word
reason=""
safe=""
# Safe alternatives for a refused role. They go into JSON: no quotes or backslashes.
ALT_TREE='To see or test old code, use a throwaway worktree in a temp folder (git worktree add --detach /tmp/old-code COMMIT). To clear uncommitted work, commit it first.'
ALT_KILL='Save the PID when you start a process (server & echo $! > server.pid) and stop only that one (kill -9 $(cat server.pid)).'
ALT_INSTALL='Use a project-local install (for Python: .venv/bin/python -m pip install), or ask once for this tool.'
ALT_DELETE='Delete only inside the project, by a path relative to the project folder, or in a temp folder.'

# The end of a word. Then a command position for shutdown and reboot, which are
# also common words in code: the start of a command, after assignments, wrappers
# or redirects, or the text given to a shell. A quote alone is not one, and "("
# is one only if no name stands before it (not server.close(shutdown)).
E="([[:space:];|&)\`\"'\\\\]|\$)"
Q="(\\\\\"|')?"
SHC="(^|[^A-Za-z0-9_.-])([a-z]*sh|su|script|flock|runuser)([[:space:]][^|;&]*)?[[:space:]]-[A-Za-z]*c[[:space:]]"
START="(^\"|[;&|{\`!]|(^|[^A-Za-z0-9_/])\\(|<<<|[[:space:]]-exec(dir)?[[:space:]]|${SHC}|(system|exec[A-Za-z]*|spawn[A-Za-z]*|[pP]open|run|call)\\(\\[?)"
VALUE="(\\\\\"[^\"]*\"|'[^']*'|\\\$\\([^)]*\\)|[^[:space:]\"'])*"
WRAP="[A-Za-z_][A-Za-z0-9_]*=${VALUE}[[:space:]]+|[0-9&]*[<>]+&?[[:space:]]*[^[:space:]]+[[:space:]]+|(if|then|else|elif|while|until|do|time|exec|eval|nohup|command|builtin|env|xargs|nice|g?timeout|setsid|stdbuf|caffeinate|sudo|doas)[[:space:]]+((-[^[:space:]]*|[0-9]+[smh]?)[[:space:]]+)*|ssh[[:space:]][^|;&]*[[:space:]]"
CMD="${START}[[:space:]]*${Q}[[:space:]]*(${WRAP})*${Q}[[:space:]]*(/[^[:space:]\"']*/)?"
# Tools that shut down something else, or run a command there.
REMOTE="${W}(adb|systemctl|redis-cli|(docker|podman|kubectl)[[:space:]]([^|;&]*[[:space:]])?exec)[[:space:]]([^|;&]*[[:space:]])?${Q}"
RM="(/(usr/)?bin/)?rm"
# A pattern such as awk '/(reboot|halt)/' is not a list of commands.
nopattern=$(printf '%s' "$input" | sed -E "s#(\\\\\"|')/[^/[:space:];&\"']*[(|][^/[:space:];&\"']*/#\\1/#g") || nopattern=$input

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
# removed first, so they never excuse another target in the same command. The
# same goes for paths in the project: they read "project-file" in $noproject.
notmp=$noproject
if ! has "(/tmp|/var/folders)/[^[:space:]\"]*\\.\\."; then
  notmp=$(printf '%s' "$noproject" | sed -E 's#(\\")?(/private)?(/tmp|/var/folders)/[^[:space:]"\\]+##g') || notmp=$noproject
fi
if has "${W}${RM}[[:space:]]+(-[^[:space:]]+[[:space:]]+)*(-[A-Za-z]*[rR][A-Za-z]*|--recursive)" \
  && printf '%s' "$notmp" | grep -Eq -- "${W}${RM}[[:space:]][^|;&]*[[:space:]](\\\\\"|')?(/|~|\\\$\\{?HOME|\\.\\.(/|${E}))"; then
  reason="recursive delete outside the project"
  safe="$ALT_DELETE"
elif hasgit "${W}git[[:space:]]+reset[[:space:]][^|;&]*--hard"; then
  reason="git reset --hard discards uncommitted work"
  safe="$ALT_TREE"
elif hasgit "${W}git[[:space:]]+stash[[:space:]]+(drop|clear)" \
  || hasgit "${W}git[[:space:]]+checkout[^|;&]*[[:space:]](--([[:space:]]|\$)|\\.([[:space:]\";&|]|\$))" \
  || hasgit "${W}git[[:space:]]+restore[^|;&]*[[:space:]](--worktree|-W)" || plain_restore; then
  reason="discards uncommitted work"
  safe="$ALT_TREE"
elif printf '%s' "$notmp" | grep -Eq -- "${W}find[[:space:]]+(project-file([[:space:]]+[^-|;&[:space:]][^|;&[:space:]]*)*[[:space:]]+)?(\\\\\"|')?(/|~|\\\$\\{?HOME|\\.\\.(/|${E}))([^|;&]*[[:space:]])?(-delete|-exec(dir)?[[:space:]]+${RM}[[:space:]])" \
  || printf '%s' "$notmp" | grep -Eq -- "${W}find[[:space:]]+project-file[[:space:]][^|;&]*-exec(dir)?[[:space:]]+${RM}[[:space:]]([^|;&]*[[:space:]])?(\\\\\"|')?(/|~|\\\$\\{?HOME|\\.\\.(/|${E}))"; then
  reason="deletes files outside the project"
  safe="$ALT_DELETE"
elif hasgit "${W}git[[:space:]]+clean[[:space:]]([^|;&]*[[:space:]])?(-[A-Za-z]*f|--force)"; then
  reason="git clean deletes untracked files"
  safe="$ALT_TREE"
elif hasgit "${W}git[[:space:]]+push[^|;&]*[[:space:]](-[uvqnd46]*f|--force|--force-with-lease)([^A-Za-z-]|$)" \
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
  safe="$ALT_KILL"
elif has "simctl[[:space:]]+(erase|delete)" || has "(-wipe-data|emulator[^|;&]*-wipe)" \
  || has "${W}adb[[:space:]][^|;&]*(uninstall|pm[[:space:]]+clear)"; then
  reason="erases a simulator, emulator or app data"
elif hasi "(psql|mysql|mariadb|sqlite3|duckdb|sqlcmd|mongosh)[^|;&]*(drop|truncate)[[:space:]]+(database|schema|table)"; then
  reason="drops or truncates database data"
elif has "${W}(/[^[:space:]\"']*/)?(sudo|doas)[[:space:]]"; then
  reason="runs a command as administrator (sudo or doas)"
elif has "(curl|wget)[^|]*\\|[[:space:]]*(sudo[[:space:]]+)?(ba|z|da)?sh([^A-Za-z]|$)" \
  || has "(((${SHC}|(^|[^A-Za-z0-9_.-])eval[[:space:]])[[:space:]]*${Q}(.*[;&|({])?[[:space:]]*(${WRAP})*${Q})|(^|[^A-Za-z0-9_.-])eval[[:space:]][^|;&]*)(\\\$\\(|\`)[[:space:]]*(curl|wget)" \
  || has "${SHC}.*(\\\$\\(|\`)[[:space:]]*(curl|wget).*[^A-Za-z0-9_-]eval[[:space:]]" \
  || has "(^|[^A-Za-z0-9_-])((ba|z|da|k)?sh|source|\\.)[[:space:]]([^|;&]*[[:space:]])?<\\([[:space:]]*(curl|wget)"; then
  reason="pipes a download into a shell"
elif has "${W}brew[[:space:]]+(install|uninstall|reinstall|upgrade|tap)" \
  || hasnr "${W}(npm|pnpm|yarn)[[:space:]][^|;&]*(-g|--global|global[[:space:]]+add)([^A-Za-z-]|$)" \
  || has "${PMX}([^|;&]*[[:space:]])?${PMI}([^|;&]*[[:space:]])?${PMG}" \
  || has "${PMX}([^|;&]*[[:space:]])?(-g|--global|global)[[:space:]]+${PMI}" \
  || has "playwright[[:space:]]+install" || has "get\\.maestro\\.mobile\\.dev" \
  || has "${W}flutter[[:space:]]+upgrade" || has "${W}sdkmanager[[:space:]]"; then
  reason="installs or upgrades software on this machine"
  safe="$ALT_INSTALL"
elif has "${W}(pip3?|python3?[[:space:]]+-m[[:space:]]+pip)[[:space:]]+install" \
  || hasnr "${W}bun[[:space:]][^|;&]*(-g|--global)([^A-Za-z-]|$)" \
  || has "${W}(cargo|go|gem|pipx)[[:space:]]+install${E}" \
  || has "${W}uv[[:space:]]+tool[[:space:]]+install"; then
  reason="installs software system-wide"
  safe="$ALT_INSTALL"
elif has ">>?[[:space:]]*(\\\\\")?(~|\\\$\\{?HOME\\}?)/\\.(zshrc|bashrc|bash_profile|profile|zprofile|claude/)" \
  || has "${W}defaults[[:space:]]+write" || has "${W}(chsh|launchctl)[[:space:]]"; then
  reason="changes shell, system or Claude Code settings"
elif has "${W}mkfs([[:space:]]|$)" || printf '%s' "$nopattern" | grep -Eq -- "(${CMD}|${REMOTE})(shutdown|reboot)${E}" \
  || has "${W}(shutdown|reboot)${E}.*\\|[[:space:]]*(sudo[[:space:]]+)?(ba|z|da|k)?sh${E}" || has "diskutil[[:space:]]+(erase|partition)" || has "${W}dd[[:space:]]+if="; then
  reason="can damage disks or stop this machine"
elif printf '%s' "$noproject" | grep -Eq -- "${W}(chmod|chown)[[:space:]]+-R[[:space:]][^|;&]*[[:space:]](\\\\\"|')?(/|~|\\\$\\{?HOME)"; then
  reason="changes permissions recursively outside the project"
fi

[ -z "$reason" ] && exit 0
if [ "$who" = team ] && [ "${MY_TECH_TEAM_GUARD:-}" != ask ]; then
  answer=deny
  advice="${safe:+$safe }If you still need it, send the ask to the lead and carry on."
else
  answer=ask
  advice="Approve only if you expected this command."
fi
printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"%s","permissionDecisionReason":"my-tech-team guard: %s. %s"}}\n' "$answer" "$reason" "$advice"
exit 0
