#!/bin/sh
# Says whether a newer my-tech-team release exists. It never updates anything.
# Prints one line and always exits 0. Only lists the tags of the public repository.

skip() {
  echo "version check: skipped ($1)"
  exit 0
}

root=$(CDPATH='' cd -- "$(dirname -- "$0")/../../.." 2>/dev/null && pwd) || skip "not installed as a plugin"
manifest="$root/.claude-plugin/plugin.json"

field() {
  sed -n "s/^[[:space:]]*\"$1\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p" "$manifest" | head -n 1
}

[ -f "$manifest" ] && [ "$(field name)" = "my-tech-team" ] || skip "not installed as a plugin"
current=$(field version)
[ -n "$current" ] || skip "no version in plugin.json"
url=$(field repository)
case $url in
  https://*) ;;
  *) skip "no https repository" ;;
esac
command -v git >/dev/null 2>&1 || skip "git not found"

tmp=$(mktemp -d 2>/dev/null) || skip "no temporary folder"
trap 'rm -rf "$tmp"' EXIT

# Outside any project, so no repository's git config applies. No prompts, no stored credentials.
# An inherited GIT_DIR (inside a git hook) would bring that repository back.
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
cd / || skip "no temporary folder"
GIT_TERMINAL_PROMPT=0 GIT_ASKPASS='' SSH_ASKPASS='' \
  git -c credential.helper= -c http.lowSpeedLimit=1 -c http.lowSpeedTime=4 \
  ls-remote --tags -- "$url" >"$tmp/tags" 2>/dev/null </dev/null &
pid=$!

# macOS has no `timeout`. The watcher stops the git we started, and its helper, after 4 seconds.
(
  waited=0
  while [ "$waited" -lt 4 ]; do
    sleep 1
    kill -0 "$pid" || exit 0
    waited=$((waited + 1))
  done
  : >"$tmp/timed-out"
  command -v pkill >/dev/null && pkill -P "$pid"
  kill "$pid"
) >/dev/null 2>&1 &
watcher=$!

wait "$pid" 2>/dev/null
status=$?
[ -f "$tmp/timed-out" ] && skip "timed out"
kill "$watcher" 2>/dev/null
wait "$watcher" 2>/dev/null # collect it here, or some shells report the kill on stderr
[ "$status" -eq 0 ] || skip "cannot reach the repository"

latest=$(sed -n 's|^.*refs/tags/v\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\)$|\1|p' "$tmp/tags" |
  sort -t . -k 1,1n -k 2,2n -k 3,3n | tail -n 1)
[ -n "$latest" ] || skip "no release tags"

# 0.4.0+build is 0.4.0; 0.4.0-rc1 comes before 0.4.0.
plain=${current%%+*}
base=${plain%%-*}
newest=$(printf '%s\n%s\n' "$base" "$latest" | sort -t . -k 1,1n -k 2,2n -k 3,3n | tail -n 1)
if [ "$plain" = "$latest" ]; then
  echo "version check: up to date ($current)"
elif [ "$newest" = "$latest" ]; then
  echo "version check: update available: $current installed, $latest released"
else
  echo "version check: up to date ($current installed, newest release $latest)"
fi
exit 0
