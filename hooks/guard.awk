# my-tech-team guard, step 1 (called by guard.sh; POSIX awk, run with LC_ALL=C).
#
# Reads the hook's JSON and prints three lines:
#   1. "team" if a my-tech-team agent runs the command, else "other"
#   2. the command as text for the rules in guard.sh, without the words that
#      are only data (heredoc bodies, quoted text for echo, rg, git commit ...)
#   3. the same without absolute paths inside the project, for the rules about
#      deleting outside it
# Prints nothing if the input is broken or no rule could match.
#
# Safety rule: text is hidden only when this parser is sure it is data. For
# anything it doesn't fully understand it calls bail(), and the rules then see
# the whole command.

# A space, not a new line: macOS awk splits on new lines as well as on "\"".
{ buf = buf $0 " " }

END {
  if (!read_json(buf) || cmd == "") exit
  project = project_folder(cwd, ENVIRON["HOME"])
  if (!may_match(both_forms(cmd))) exit
  parse(joined_lines())
  text = bailed ? both_forms(cmd) : visible()
  if (!may_match(text)) exit
  print (agent ~ /^my-tech-team:/ ? "team" : "other")
  print "\"" encode(text) "\""
  print "\"" encode(bailed ? text : project_paths(text)) "\""
}

# Joins many pieces. A plain "s = s piece" copies s each time, which takes
# minutes on a long command, and a hook that times out lets the command run.
function add(s) {
  acc0 = acc0 s
  if (++added % 64) return
  acc1 = acc1 acc0; acc0 = ""
  if (added % 4096) return
  acc2 = acc2 acc1; acc1 = ""
}
function joined_text(    s) {
  s = acc2 acc1 acc0
  acc0 = acc1 = acc2 = ""; added = 0
  return s
}

# ---------------------------------------------------------------- JSON

# Finds the top-level agent_type and cwd and tool_input.command by structure, so
# text inside a command can never pass for one of them. Returns 0 on broken JSON.
function read_json(s,    n, part, i, instr, str, depth, closed, ch, j, out, waiting) {
  n = split(s, part, "\"")
  depth = 0; closed = 0; instr = 0; waiting = 0
  for (i = 1; i <= n; i++) {
    if (instr) {
      add(part[i])
      if (part[i] ~ /\\$/ && odd_backslash(part[i])) { add("\""); continue }
      str = joined_text(); instr = 0; waiting = 1
      continue
    }
    out = part[i]
    if (waiting) {
      waiting = 0
      if (kind[depth] == "{" && out ~ /^[ \t\r\n]*:/) key[depth] = unescape(str)
      else if (depth == 1 && key[1] == "agent_type") agent = unescape(str)
      else if (depth == 1 && key[1] == "cwd") cwd = unescape(str)
      else if (depth == 2 && kind[2] == "{" && key[1] == "tool_input" && key[2] == "command") cmd = unescape(str)
    }
    gsub(/[^][{}]/, "", out)
    for (j = 1; j <= length(out); j++) {
      ch = substr(out, j, 1)
      if (ch == "{" || ch == "[") {
        if (closed) return 0
        kind[++depth] = ch; key[depth] = ""
      } else if (ch == "}" || ch == "]") {
        if (depth < 1 || kind[depth] != (ch == "}" ? "{" : "[")) return 0
        if (--depth == 0) closed = 1
      }
    }
    if (i < n) { if (depth == 0) return 0; instr = 1 }
  }
  return !instr && closed && kind[1] == "{"
}

# Is the quote after s escaped? Never use /\\+$/ or the like in this file: awk
# retries it from every character of a long run, and the hook times out.
function odd_backslash(s) { gsub(/\\\\/, "", s); return s ~ /\\$/ }

function unescape(s,    n, part, i, p, c, h) {
  n = split(s, part, /\\/)
  add(part[1])
  for (i = 2; i <= n; i++) {
    p = part[i]
    if (p == "") { add("\\" part[++i]); continue }   # an escaped backslash
    c = substr(p, 1, 1)
    if (c == "u") {
      h = hex(substr(p, 2, 4))
      add((h > 0 && h < 128 ? sprintf("%c", h) : "?") substr(p, 6))
      continue
    }
    if (c == "n") c = "\n"
    else if (c == "t") c = "\t"
    else if (c == "r") c = "\r"
    else if (c == "b" || c == "f") c = " "
    add(c substr(p, 2))
  }
  return joined_text()
}

function hex(s,    i, v) {
  v = 0; s = tolower(s)
  for (i = 1; i <= length(s); i++) v = v * 16 + index("0123456789abcdef", substr(s, i, 1)) - 1
  return v
}

# One line, in the form the rules expect: \" for a quote, ";" for a new line.
function encode(s) {
  gsub(/\\/, "&&", s)
  gsub(/"/, "\\\\&", s)
  gsub(/\n/, ";", s)
  gsub(/\\n/, ";", s)
  gsub(/\\[rt]/, " ", s)
  gsub(/[\t\r]/, " ", s)
  return s
}

# A backslash at the end of a line joins two lines, except in some quotes. Show
# the text both ways, so that neither reading hides a command. Harmless
# forms of risky commands are taken out here too, per reading.
function both_forms(s,    joined) {
  if (s !~ /\\\n/) return hide_harmless(s)
  joined = s; gsub(/\\\n/, "", joined)
  gsub(/\\\n/, " ", s)
  return hide_harmless(s) "\n" hide_harmless(joined)
}
function hide_harmless(s) { return playwright_lists(read_only(venv_pip(own_kills(own_vars(s))))) }

# ---------------------------------------------------------------- quick filter

# Words that at least one rule in guard.sh needs. Most commands have none, and
# then the guard ends here. A new rule needs its word here too.
function may_match(s,    low) {
  if (s ~ /(^|[^A-Za-z0-9_.-])rm[ \t\r\n]/) return 1
  if (s ~ /find/ && s ~ /-delete|-exec/) return 1
  if (s ~ /git/ && s ~ /reset|stash|checkout|restore|clean|push|branch|tag|config/) return 1
  if (s ~ /kill|simctl|wipe|adb|sudo|doas|brew|maestro|flutter|sdkmanager/) return 1
  if (s ~ /defaults|chsh|launchctl|mkfs|shutdown|reboot|diskutil/) return 1
  if (s ~ /curl|wget/ && s ~ /sh|eval|source|<\(/) return 1
  if (s ~ /npm|yarn|bun/ && s ~ /-g|global/) return 1
  if (s ~ /install/ && s ~ /playwright|pip|cargo|go|gem|uv/) return 1
  if (s ~ />/ && s ~ /zshrc|bashrc|profile|\.claude/) return 1
  if (s ~ /dd[ \t\r\n]+if=/) return 1
  if (s ~ /chmod|chown/ && s ~ /-R/) return 1
  low = tolower(s)
  return low ~ /sql|duckdb|mariadb|mongosh/ && low ~ /drop|truncate/
}

# ---------------------------------------------------------------- shell parser

function bail() { bailed = 1 }

# Very long commands: stop parsing (so everything stays visible) long before
# the hook's timeout.
function too_much(n) { work += n; return work > 8000000 || nc > 500 }

function joined_lines() { return split(cmd, line, "\n") }

# Output pieces: seg = text; segc = the command it is data for (0: always
# shown); segw = its word number; segh = 1 for a heredoc body.
function raw(s) {
  seg[++nseg] = s; segc[nseg] = 0
}
function quoted(s,    x) {      # text inside quotes in the current word
  if (s == "") return
  x = cx[sp]
  word[x] = word[x] s
  if (redir[x] != "" || nw[cur[x]] == 0) { raw(s); return }
  seg[++nseg] = s; segc[nseg] = cur[x]; segw[nseg] = nw[cur[x]] + 1; segh[nseg] = 0
}
function plain(s,    x) { x = cx[sp]; raw(s); word[x] = word[x] s; inw[x] = 1 }

# Contexts: "T" top, "$" $(..), "<" <(..), "(" subshell, "`" backticks hold
# commands; "S" '..', "A" $'..' and "D" ".." hold quoted text.
function push(t,    x) {
  if (t == "S" || t == "A" || t == "D") {
    x = cx[sp]; inw[x] = 1
    ctx[++sp] = t; cx[sp] = x
    return
  }
  x = sp ? cx[sp] : 0
  if (t == "`") ticks++
  ctx[++sp] = t; cx[sp] = sp
  parent[sp] = x ? cur[x] : 0
  parentw[sp] = !x ? 0 : (redir[x] != "" ? 0 : nw[cur[x]] + 1)
  new_command(sp, 1)
}
function pop(    x) {
  if (ctx[sp] != "S" && ctx[sp] != "A" && ctx[sp] != "D") {
    end_pipeline(sp)
    if (npend && pendx[npend] >= sp) bail()
    if (ctx[sp] == "`") ticks--
    sp--
    x = cx[sp]
    if (ctx[sp + 1] != "(") { word[x] = word[x] "$()"; inw[x] = 1 }
    return
  }
  sp--
}

function new_command(x, first) {
  cur[x] = ++nc
  stage[nc] = first; nw[nc] = 0; used[nc] = 0; opened[nc] = 0; assigns[nc] = 0; extra[nc] = ""
  via[nc] = ctx[x]; up[nc] = parent[x]; upw[nc] = parentw[x]
  word[x] = ""; inw[x] = 0; redir[x] = ""
}

function end_word(x,    c, s) {
  if (!inw[x]) return
  c = cur[x]; s = word[x]
  word[x] = ""; inw[x] = 0; used[c] = 1
  if (redir[x] == ">") {
    if (s !~ /^([0-9]+-?|-|\/dev\/(null|stdout|stderr|tty))$/) { target[++ntarget] = s; writer[ntarget] = c }
    redir[x] = ""
  } else if (redir[x] == "<") {
    extra[c] = extra[c] " " s; redir[x] = ""
  } else if (nw[c] == 0 && s ~ /^[A-Za-z_][A-Za-z0-9_]*[+]?=/) {
    assigns[c] = 1
  } else if (nw[c] == 0 && s ~ /^(if|then|else|elif|while|until|do|time|!|\{)$/) {
    opened[c] = 1
    if (s == "{") braces++
  } else {
    if (nw[c] == 0 && s ~ /^(alias|function|case|select|coproc|hash|enable)$/) bail()
    if (s == "{" || (s == "}" && (nw[c] || --braces < 0))) bail()   # zsh short forms
    w[c, ++nw[c]] = s
  }
}

function end_pipeline(x) {
  end_word(x)
  if (redir[x] != "") bail()
  if (used[cur[x]]) new_command(x, 1)
  else if (stage[cur[x]] > 1) bail()
}

function next_stage(x,    c) {
  end_word(x)
  if (redir[x] != "") bail()
  c = cur[x]
  if (!used[c]) { bail(); return }
  new_command(x, stage[c] + 1)
  nxt[c] = cur[x]
}

function parse(n,    li, rest, i, x) {
  nseg = nc = sp = npend = ntarget = ticks = braces = bailed = 0
  push("T")
  for (li = 1; li <= n && !bailed; li++) {
    rest = line[li]; joins = 0
    while (rest != "" && !bailed) rest = step(rest)
    if (joins && line[li] ~ /[$<>&|;`(]\\$/) bail()   # may split "$(" or "<<"
    if (bailed || joins) continue
    if (ctx[sp] == "S" || ctx[sp] == "A" || ctx[sp] == "D") {
      if (npend) bail()
      if (li < n) quoted("\n")
      continue
    }
    x = sp
    end_word(x)
    if (redir[x] != "") bail()
    if (used[cur[x]]) new_command(x, 1)     # after "|" the pipeline goes on
    if (li < n) raw("\n")
    for (i = 1; i <= npend && !bailed; i++) li = heredoc(i, li, n)
    npend = 0
  }
  if (sp != 1 || npend || joins || braces || stage[cur[1]] > 1) bail()
  if (!bailed) check_blocks()
  if (!bailed) check_written_files()
}

# Reads one token from the start of s and returns the rest of the line.
function step(s,    t, i, a, b, x) {
  t = ctx[sp]; x = cx[sp]
  if (too_much(length(s) + length(word[x]))) { bail(); return "" }
  if (t == "S") {
    i = index(s, "'")
    a = i ? substr(s, 1, i - 1) : s
    if (ticks && a ~ /[\\`]/) { bail(); return "" }
    quoted(a)
    if (!i) return ""
    pop(); raw("'")
    return substr(s, i + 1)
  }
  if (t == "A") {
    if (!match(s, /[\\']/)) { quoted(s); return "" }
    if (ticks) { bail(); return "" }
    quoted(substr(s, 1, RSTART - 1)); s = substr(s, RSTART)
    if (substr(s, 1, 1) == "'") { pop(); raw("'"); return substr(s, 2) }
    quoted(substr(s, 1, 2))
    return substr(s, 3)
  }
  if (t == "D") {
    if (!match(s, /["$`\\]/)) { quoted(s); return "" }
    quoted(substr(s, 1, RSTART - 1)); s = substr(s, RSTART)
    a = substr(s, 1, 1)
    if (a == "\"") { pop(); raw(a); return substr(s, 2) }
    if (a == "\\") {
      if (ticks) { bail(); return "" }
      if (s == a) { joins = 1; return "" }
      quoted(substr(s, 1, 2))
      return substr(s, 3)
    }
    if (a == "`") return tick(s)
    return dollar(s, 1)
  }

  # A context that holds commands.
  if (!match(s, /[ \t\r'"\\$`#;&|()<>]/)) { plain(s); return "" }
  if (RSTART > 1) { plain(substr(s, 1, RSTART - 1)); s = substr(s, RSTART) }
  a = substr(s, 1, 1); b = substr(s, 2, 1)
  if (a == "\r") { bail(); return "" }
  if (a == " " || a == "\t") { end_word(x); raw(a); return substr(s, 2) }
  if (a == "'") { raw(a); push("S"); return substr(s, 2) }
  if (a == "\"") { raw(a); push("D"); return substr(s, 2) }
  if (a == "$") return dollar(s, 0)
  if (a == "`") return tick(s)
  if (a == "\\") {
    if (ticks) { bail(); return "" }
    if (b == "") { joins = 1; return "" }
    raw(a); plain(b)
    return substr(s, 3)
  }
  if (a == "#") {
    if (inw[x]) { plain(a); return substr(s, 2) }
    if (ticks && s ~ /`/) { bail(); return "" }
    raw(s)
    return ""
  }
  if (a == ";") { end_pipeline(x); raw(a); return substr(s, 2) }
  if (a == "&") {
    if (b == ">") { end_word(x); raw(a); return substr(s, 2) }
    end_pipeline(x); raw(a)
    if (b == "&") { raw(b); return substr(s, 3) }
    return substr(s, 2)
  }
  if (a == "|") {
    if (b == "|") { end_pipeline(x); raw("||"); return substr(s, 3) }
    next_stage(x); raw(a)
    if (b == "&") { raw(b); return substr(s, 3) }
    return substr(s, 2)
  }
  if (a == "(") {
    # Only a subshell is understood: not f(), x=(..), a glob or a test.
    if (inw[x] || nw[cur[x]] || redir[x] != "") { bail(); return "" }
    used[cur[x]] = 1; w[cur[x], 1] = "("; nw[cur[x]] = 1
    if (b == "(") {
      if (!arithmetic(s)) { bail(); return "" }
      raw(substr(s, 1, RLENGTH))
      return substr(s, RLENGTH + 1)
    }
    raw(a); push("(")
    return substr(s, 2)
  }
  if (a == ")") {
    if (t != "$" && t != "(" && t != "<") { bail(); return "" }
    pop(); raw(a)
    return substr(s, 2)
  }
  if (inw[x] && word[x] ~ /^[0-9]+$/) { word[x] = ""; inw[x] = 0 }   # 2> and 0<
  end_word(x)
  if (redir[x] != "") { bail(); return "" }
  if (a == ">") {
    match(s, /^>[>|&!]?/)
    raw(substr(s, 1, RLENGTH)); s = substr(s, RLENGTH + 1)
    if (s ~ /^[ \t]*[>(|&!]/) { bail(); return "" }    # into a program, or ">>!"
    redir[x] = ">"
    return s
  }
  if (substr(s, 1, 3) == "<<<") { raw("<<<"); return substr(s, 4) }
  if (b == "<") return heredoc_start(s, x)
  if (b == "(") { raw("<("); push("<"); return substr(s, 3) }
  if (b == ">" || b == "&") { raw(a b); redir[x] = (b == ">" ? ">" : "<"); return substr(s, 3) }
  raw(a); redir[x] = "<"
  return substr(s, 2)
}

# ((..)) has its own quoting rules: only the plain kind is understood.
function arithmetic(s) { return match(s, /^\(\(([^'"`\\$()]|\$[A-Za-z_])*\)\)/) }

function dollar(s, indq,    b) {
  b = substr(s, 2, 1)
  if (b == "[") { bail(); return "" }      # $[..], old arithmetic
  if (substr(s, 1, 3) == "$((") {
    if (!arithmetic(substr(s, 2))) { bail(); return "" }
    if (indq) quoted(substr(s, 1, RLENGTH + 1)); else plain(substr(s, 1, RLENGTH + 1))
    return substr(s, RLENGTH + 2)
  }
  if (b == "(") { raw("$("); inw[cx[sp]] = 1; push("$"); return substr(s, 3) }
  if (b == "{") {
    if (!match(s, /^\$\{[^}{'"`\\$(]*\}/)) { bail(); return "" }
    if (indq) quoted(substr(s, 1, RLENGTH)); else plain(substr(s, 1, RLENGTH))
    return substr(s, RLENGTH + 1)
  }
  if (indq) { quoted("$"); return substr(s, 2) }
  if (b == "'") { raw("$'"); push("A"); return substr(s, 3) }
  if (b ~ /[#$]/) { plain("$" b); return substr(s, 3) }
  plain("$")
  return substr(s, 2)
}

function tick(s) {
  if (ctx[sp] == "`") { pop(); raw("`"); return substr(s, 2) }
  if (ticks) { bail(); return "" }
  raw("`"); inw[cx[sp]] = 1; push("`")
  return substr(s, 2)
}

function heredoc_start(s, x,    tab, d, isq) {
  match(s, /^<<-?[ \t]*/)
  tab = substr(s, 3, 1) == "-"
  raw(substr(s, 1, RLENGTH)); s = substr(s, RLENGTH + 1)
  isq = 1
  if (match(s, /^'[^']+'/) || match(s, /^"[^"$`\\]+"/)) d = substr(s, 2, RLENGTH - 2)
  else if (match(s, /^\\[A-Za-z0-9_.-]+/)) d = substr(s, 2, RLENGTH - 1)
  else if (match(s, /^[A-Za-z0-9_.-]+/)) { d = substr(s, 1, RLENGTH); isq = 0 }
  else { bail(); return "" }
  raw(substr(s, 1, RLENGTH)); s = substr(s, RLENGTH + 1)
  if (s !~ /^([ \t;&|()<>]|$)/) { bail(); return "" }
  used[cur[x]] = 1
  pendc[++npend] = cur[x]; pendx[npend] = x; pendd[npend] = d; pendt[npend] = tab; pendq[npend] = isq
  return s
}

# Reads the body of pending heredoc i, which starts after line li. Returns the
# number of its last line.
function heredoc(i, li, n,    s, prev) {
  prev = ""
  while (++li <= n) {
    s = line[li]
    if (pendt[i]) sub(/^\t+/, "", s)
    if (s == pendd[i]) {
      if (!pendq[i] && prev ~ /\\$/) { bail(); return li }
      seg[++nseg] = joined_text(); segc[nseg] = pendc[i]; segh[nseg] = 1; segw[nseg] = pendq[i]
      if (sp > 1 && closes_early(seg[nseg], ctx[sp] == "$" && ctx[sp - 1] == "D")) bail()
      raw(line[li] (li < n ? "\n" : ""))
      return li
    }
    add(line[li] "\n")
    prev = line[li]
  }
  joined_text()
  bail()
  return li
}

# In $(cat <<'EOF' ...) the bash 3.2 of macOS ends the $( at the first
# unmatched ")" of the body, and may run what follows it. Inside "..", only
# another substitution or quote in the body can run (indq).
function closes_early(s, indq,    b) {
  if (s !~ /\)/ || (indq && s !~ /["`]|\$\(/)) return 0
  if (unmatched(s)) return 1
  b = s; gsub(/#[^\n]*/, "", b)
  if (unmatched(b)) return 1
  gsub(/\\./, "", s); gsub(/'[^']*'|"[^"]*"/, "", s)
  return unmatched(s)
}
function unmatched(s,    n) {
  for (n = 0; n < 20 && gsub(/\([^()]*\)/, "", s); n++) ;
  return s ~ /\)/
}

# ---------------------------------------------------------------- what is data

function git_word(c,    i) {      # the word number of the git subcommand
  i = 2
  while (i <= nw[c] && w[c, i] ~ /^-/) i += (w[c, i] ~ /^-[cC]$/ ? 2 : 1)
  return i
}

# Commands that only search or print their arguments: returns the word number
# after which quoted words are data, or 0.
function prints_args(c,    n, i, s) {
  if (c in printsc) return printsc[c]
  n = 0; s = w[c, 1]
  if (s ~ /^(grep|egrep|fgrep|rg|echo|printf)$/) n = 1
  else if (s == "gh" && w[c, 2] ~ /^(pr|issue|release)$/) n = 2
  else if (s == "git") {
    i = git_word(c)
    if (w[c, i] ~ /^(grep|log|commit)$/) n = i
  }
  # Options that run a program or put the text somewhere else.
  for (i = 2; n && i <= nw[c]; i++) {
    if (s == "rg" && w[c, i] ~ /^--(pre|hostname-bin)/) n = 0
    if (s == "printf" && w[c, i] ~ /^-v/) n = 0
    if (s == "git" && w[c, i] ~ /^(-[A-Za-z]*O|--open|--output)/) n = 0
  }
  return printsc[c] = n
}

# Commands that read their input as data and never run it, nor write it to a
# file that the redirect rules don't see.
function reads_data(c,    s, i, n) {
  s = w[c, 1]
  if (stage[c] > 1 && opened[c]) return 0        # "| { cat; sh; }"
  if (s == "sed") return plain_sed(c)
  if (s == "uniq") {
    n = 0
    for (i = 2; i <= nw[c]; i++) if (w[c, i] !~ /^-./) n++
    return n < 2
  }
  if (s == "sort") {
    for (i = 2; i <= nw[c]; i++) if (w[c, i] ~ /^(-[A-Za-z0-9]*o|--o|--comp)/) return 0
    return 1
  }
  if (s ~ /^(cat|tee|head|tail|wc|cut|tr|jq|nl|fold|column|diff|pbcopy)$/) return 1
  return s != "echo" && s != "printf" && prints_args(c) > 0
}

# sed can write files and run commands. Only printing, deleting and a plain
# s/a/b/ are understood.
function plain_sed(c,    i, s, script) {
  script = 1
  for (i = 2; i <= nw[c]; i++) {
    s = w[c, i]
    if (s == "-e") script = 1
    else if (s ~ /^-/) { if (s !~ /^-[nEru]+$/) return 0 }
    else if (script) {
      script = 0
      if (s ~ /^([0-9]+|\$)?(,([0-9]+|\$))?[pdq]$/) continue
      if (s ~ /^\/[^\/\\]*\/[pd]$/) continue
      if (s ~ /^s\/([^\/\\]|\\.)*\/([^\/\\]|\\.)*\/[gpI0-9]*$/) continue
      if (s ~ /^s\|([^|\\]|\\.)*\|([^|\\]|\\.)*\|[gpI0-9]*$/) continue
      if (s ~ /^s#([^#\\]|\\.)*#([^#\\]|\\.)*#[gpI0-9]*$/) continue
      return 0
    }
  }
  return 1
}

# Does the output of command c only reach the screen, a file or a reader?
function output_is_safe(c,    s) {
  if (c in safec) return safec[c]
  safec[c] = 0
  for (s = c; s in nxt; s = nxt[s]) if (!reads_data(nxt[s])) return 0
  if (via[c] == "T") return safec[c] = 1
  if (via[c] == "(") return safec[c] = output_is_safe(up[c])
  # In a substitution the output becomes a word of the outer command.
  s = prints_args(up[c])
  return safec[c] = (s > 0 && upw[c] > s && output_is_safe(up[c]))
}

# "{ ..; } | sh", "for ..; done | sh": the parts don't know about the pipe.
function check_blocks(    c, s) {
  for (c = 1; c <= nc; c++)
    if (nw[c] && w[c, 1] ~ /^(\}|done|fi|esac)$/)
      for (s = c; s in nxt; s = nxt[s]) if (!reads_data(nxt[s])) { bail(); return }
}

function base(s,    n, part) {
  n = split(s, part, /\//)
  while (n > 1 && part[n] == "") n--
  return part[n]
}

# Commands that never run a file of the project.
function runs_nothing(c,    s) {
  s = w[c, 1]
  if (assigns[c]) return 0                       # PAGER=./x.sh git log
  if (s == "git") {
    if (w[c, 2] ~ /^-c|^--(exec|config)/) return 0
    return w[c, git_word(c)] ~ /^(add|branch|checkout|commit|diff|fetch|grep|log|mv|pull|push|restore|rev-parse|rm|show|stash|status|switch)$/
  }
  if (s ~ /^(grep|egrep|fgrep|rg|gh)$/) return prints_args(c) > 0
  if (s ~ /^(sed|sort|uniq)$/) return reads_data(c)
  return s ~ /^(\(|\}|done|fi|esac|for|:|\[|\[\[|basename|cat|cd|chmod|cmp|column|cp|cut|date|diff|dirname|echo|exit|false|file|fold|head|jq|kill|ln|ls|mkdir|mv|nl|pbcopy|printf|pwd|rm|set|sleep|stat|tail|tee|test|touch|tr|true|wait|wc|which)$/
}

function is_document(t) { return t ~ /\.(md|mdx|txt|log|json|ya?ml|html|css|csv)$/ }

# A file written here and run here is a command, not data. A document counts
# as run if a runner names it; any other file as soon as something that may
# run files is called at all, because "pytest" or "make" don't name them.
function check_written_files(    c, i, j, s, shell, runs, copied, anyrun, code, all, t, first) {
  for (c = 1; c <= nc; c++) if (w[c, 1] == "tee")
    for (i = 2; i <= nw[c]; i++) if (w[c, i] !~ /^-/) { target[++ntarget] = w[c, i]; writer[ntarget] = c }
  if (!ntarget) return
  if (ntarget > 50) { bail(); return }
  for (j = 1; j <= ntarget; j++) {
    if (target[j] ~ /(^|\/)(\.git\/hooks|\.husky|\.githooks)\//) { bail(); return }
    # "npm test > out" writes npm's output, not text of this command.
    if (!is_document(target[j]) && (stage[writer[j]] > 1 || !nw[writer[j]] || runs_nothing(writer[j]))) code = 1
  }
  for (c = 1; c <= nc; c++) {
    if (!nw[c]) continue
    s = base(w[c, 1])
    if (w[c, 1] ~ /[$*?]/) { bail(); return }
    if (code && !runs_nothing(c)) { bail(); return }
    shell = s ~ /^((ba|z|da|k|fi|a)?sh|source|\.|eval|exec|env|sudo|doas|xargs|nohup|command|builtin|time|timeout|nice|setsid|stdbuf|caffeinate|arch|parallel|ssh|docker|psql|mysql|mariadb|sqlite3|duckdb|sqlcmd|mongosh|crontab|at|batch|osascript|make|find)$/
    all = extra[c]; first = ""
    for (i = 2; i <= nw[c]; i++) {
      all = all " " w[c, i]
      if (first == "" && w[c, i] !~ /^-/) first = w[c, i]
      if (!runs_nothing(c) && base(w[c, i]) ~ /^(ba|z|da|k|fi|a)?sh$/) shell = 1     # gtimeout 5 bash x
    }
    runs = shell || s ~ /^(python|node|ruby|perl|php|deno|bun|tsx|ts-node|uv|uvx|npx|bunx|npm|pnpm|yarn|go|swift|lua|Rscript|awk)[0-9.]*$/
    if (runs) anyrun = 1
    if (shell && all ~ /[$*?]/) { bail(); return }
    for (j = 1; j <= ntarget; j++) {
      t = base(target[j])
      if (t == "") continue
      if (s == t) { bail(); return }
      if (s ~ /^(cp|mv|ln|install|rsync)$/ && index(all, t)) copied = 1
      if (target[j] ~ /[$*?]/) { copied = 1; continue }
      if (!index(all, t)) continue
      for (i = c; i in nxt; i = nxt[i]) if (!reads_data(nxt[i])) { bail(); return }
      if (!runs) continue
      # "python3 lint.py notes.md" reads the notes, it doesn't run them.
      if (!shell && is_document(t) && base(first) != t && !index(extra[c], t)) continue
      bail(); return
    }
  }
  if (copied && anyrun) bail()
}

function visible(    i, sql, c, hide) {
  sql = ""
  for (i = 1; i <= nseg; i++) {
    c = segc[i]
    if (c == 0) { add(seg[i]); continue }
    if (segh[i]) {
      hide = reads_data(c) && output_is_safe(c)
      add(hide ? (segw[i] ? "" : substitutions(seg[i])) : seg[i])
    } else {
      hide = prints_args(c) && segw[i] > prints_args(c) && output_is_safe(c)
      add(hide ? "x" : seg[i])
    }
    if (!hide && feeds_database(c)) sql = sql "\npsql " flat(seg[i])
  }
  return both_forms(joined_text()) sql
}

# SQL spans lines and semicolons, but the rule for it stops at them. So SQL for
# a database client is also shown as one flat "psql ..." line.
function feeds_database(c) {
  if (!(c in dbc)) dbc[c] = find_database(c)
  return dbc[c]
}
function find_database(c,    i) {
  for (;;) {
    for (i = 1; i <= nw[c]; i++)
      if (base(w[c, i]) ~ /^(psql|mysql|mariadb|sqlite3|duckdb|sqlcmd|mongosh)$/) return 1
    if (!(c in nxt)) return 0
    c = nxt[c]
  }
}
function flat(s) { gsub(/[\n;|&]/, " ", s); return s }

# An unquoted heredoc still runs its $(..) and `..`: keep those. If one isn't
# simple, keep the whole body.
function substitutions(body,    s, out, n, x) {
  if (body ~ /\\\n/) return body                    # may split "$("
  s = body; out = ""; n = 0
  gsub(/\\\\/, "", s); gsub(/\\[$`]/, "", s)
  while (match(s, /\$\([^()'"`\\]*\)|`[^`\\]*`/)) {
    x = substr(s, RSTART, RLENGTH)
    if (++n > 100 || x ~ /case|#|<</) return body     # its ")" may not be the end
    out = out x "\n"
    s = substr(s, 1, RSTART - 1) " " substr(s, RSTART + RLENGTH)
  }
  return s ~ /\$\(|`/ ? body : out
}

# ---------------------------------------------------------------- harmless forms

# These take harmless forms of a risky command out of the text. Each looks at
# one place at a time, in a window of limited size, and leaves the text alone
# if there are more than 100 places.

# The n characters before position p. "\001" stands for text that was cut off.
function before(s, p, n) { return p > n + 1 ? "\001" substr(s, p - n, n) : substr(s, 1, p - 1) }

function count(s, re) { return gsub(re, "", s) }

# PID=$! ... kill -9 $PID: show $PID as $!. Only if PID is set once, right after
# "&" and outside any block, and every other use is a plain $PID after that.
function own_vars(s,    n, p, off, pre, post, name, x, y) {
  off = 0; n = 0
  while (match(substr(s, off + 1), /="?\$!"?/)) {
    if (++n > 100) return s
    p = off + RSTART; off = p + RLENGTH - 1
    pre = before(s, p, 100); post = substr(s, off + 1, 100)
    if (!match(pre, /&[ \t\n]*[A-Za-z_][A-Za-z0-9_]*$/)) continue
    name = substr(pre, RSTART + 1); gsub(/[ \t\n]/, "", name)
    if (substr(pre, 1, RSTART) ~ /&&$/ || post !~ /^[ \t]*([;\n]|&&|$)/) continue
    x = substr(s, 1, p - 1); y = substr(s, off + 1)
    if (count(x, "[(]") != count(x, "[)]") || count(x, "[{]") != count(x, "[}]")) continue
    if (count(x, "\"") % 2 || count(x, "'") % 2) continue
    if (x ~ /(^|[ \t\n;])(then|do|else|elif|case)[ \t\n]/ || x ~ /#[^\n]*$/) continue
    # x may hold the name only once (the assignment), y only as $PID or ${PID}.
    if (count(x, name) != 1) continue
    gsub("[$][{]" name "[}]", "$!", y)
    y = y "\n"
    gsub("[$]" name "[^A-Za-z0-9_]", "&\002", y)
    y = own_refs(y, "$" name)
    if (index(y, name)) continue
    s = substr(s, 1, off) substr(y, 1, length(y) - 1)
  }
  return s
}
# Turns every ref marked with "\002" into "$!".
function own_refs(s, ref,    n, part, i) {
  n = split(s, part, /\002/)      # "\002" would also split at new lines on macOS
  for (i = 1; i <= n; i++) {
    if (i < n) part[i] = substr(part[i], 1, length(part[i]) - length(ref) - 1) "$!" substr(part[i], length(part[i]))
    add(part[i])
  }
  return joined_text()
}

# Only output to nowhere, and then the end of the command.
function quiet_end() {
  return "([ \t]*([0-9]?>>?[ \t]*/dev/null|[0-9]?>&[0-9]|&>[ \t]*/dev/null))*[ \t]*[\"']?[ \t]*([;|)\n]|&[^>]|&&|$)"
}

# Hides "kill -9 $!", "kill -9 %1", "kill -9 $(cat x.pid)" and "pkill -P $$",
# but only if every process in the list is the command's own.
function own_kills(s,    full, n, own, re, quiet, m, rest, tmp) {
  full = s; n = 0
  tmp = s; gsub(/[$](TMPDIR|[{]TMPDIR[}])/, "", tmp)
  tmp = tmp ~ /TMPDIR/ ? "" : "([$]TMPDIR/|[$][{]TMPDIR[}]/)?"       # not if it is set here
  own = "\"?([$][!$]|%[0-9]+|[$][(]cat[ \t]+\"?" tmp "[^ \t\n;|&()$`\"'<>*?]+[.]pid\"?[)])\"?"
  re = "(^|[^A-Za-z0-9_./-])(kill[ \t]+(-[sn][ \t]+|-)(SIG)?(9|KILL)|pkill([ \t]+-(SIG)?(9|KILL|15|TERM))?[ \t]+-P)([ \t]+" own ")+"
  quiet = "^" quiet_end()
  while (match(s, re)) {
    if (++n > 100) { joined_text(); return full }
    m = substr(s, RSTART, RLENGTH)
    rest = substr(s, RSTART + RLENGTH)
    add(substr(s, 1, RSTART - 1))
    if ((substr(rest, 1, 200) (length(rest) > 200 ? "\001" : "")) ~ quiet \
        && own_pid_files(m))
      add((m ~ /^p?kill/ ? "" : substr(m, 1, 1)) "own-process")
    else add(m)
    s = rest
  }
  return joined_text() s
}

# Is each file in "$(cat x.pid)" a relative path, in the project or in a temp
# folder? Any other PID file belongs to another program.
function own_pid_files(m,    p) {
  while (match(m, /cat[ \t]+"?[^ \t")]+/)) {
    p = substr(m, RSTART, RLENGTH); m = substr(m, RSTART + RLENGTH)
    sub(/^cat[ \t]+"?/, "", p)
    if (p ~ /\.\.|\/\//) return 0
    if (p ~ "^[/~]" && p !~ /^(\/private)?\/(tmp|var\/folders)\// && !(project != "" && index(p, project "/") == 1 && is_project_root())) return 0
  }
  return 1
}

# Hides pip installs into a virtualenv (and "uv pip"): "pip" becomes "venv-pip".
function venv_pip(s,    full, n, pre, rest, all, pip) {
  full = s; n = 0; all = ""
  if (s ~ /(PIP|UV)_[A-Za-z_]*[+]?=/) return s     # may set another target
  while (match(s, /pip3?[ \t]+install/)) {
    if (++n > 100) return full
    pip = substr(s, RSTART, RLENGTH)
    pre = all substr(s, 1, RSTART - 1); rest = substr(s, RSTART + RLENGTH)
    all = pre (in_venv(before(pre, length(pre) + 1, 600)) && stays_in_venv(rest) ? "venv-" : "") pip
    s = rest
  }
  return all s
}
# Options that install somewhere else, also shortened or grouped (-qt).
function stays_in_venv(rest) {
  rest = substr(rest, 1, 2000)
  if (length(rest) == 2000) return 0
  match(rest, /^[^;|&\n]*/)
  rest = substr(rest, 1, RLENGTH)
  if (rest ~ /--(us|pref|ta|ro|br|py|sy)|[ \t"']-[A-Za-z]*[tp]|\\["']|\\$/) return 0
  gsub(/'[^']*'|"[^"]*"/, "", rest)
  return rest !~ /["']/                            # else it ends inside quotes
}
# Is pip called through a virtualenv's python, or right after its "activate"?
# Only "&&" and commands that can't change PATH may stand in between: with ";"
# a failed "activate" would still run pip.
function in_venv(pre,    venv, word, args, act) {
  if (pre ~ /(^|[ \t\n;&|(])uv[ \t]+$/) return 1
  word = "[A-Za-z0-9_./~-]*"
  venv = "(" word "/)?([A-Za-z0-9_.-]*venv[A-Za-z0-9_.-]*|[.]?env)/bin/"
  if (pre ~ ("(^|[ \t\n;&|(])\"?" venv "python[0-9.]*\"?[ \t]+-m[ \t]+$")) return 1
  args = "([^;|&()$`<>\n'\"\\\\#]|'[^'\n]*'|\"[^\"$`\\\\\n]*\")*"
  act = "(source|[.])[ \t]+\"?" venv "activate\"?"
  if (!match(pre, act "([ \t]*&&[ \t]*(cd|echo|(python3?[ \t]+-m[ \t]+)?venv-pip|python3?)[ \t]" args ")*[ \t]*&&[ \t]*(python3?[ \t]+-m[ \t]+)?$")) return 0
  pre = substr(pre, 1, RSTART - 1)
  gsub(/[ \t]/, "", pre)
  if (pre ~ /\|\n*$/) return 0
  return pre ~ /(^|[;(\n]|(^|[^|])&)$/
}

# Hides commands with a risky name that only read: npm ls -g, git clean -n ...
# The whole command must fit the pattern, up to its end.
function read_only(s,    full, n, deletes, re, arg, end, m, rest, part, ok) {
  full = s; n = 0
  # npm's global folder as the place to delete in is not read-only.
  deletes = s ~ /(^|[^A-Za-z0-9_.-])rm[ \t]|-delete|-exec/
  arg = "([ \t]+[A-Za-z0-9_@./][^ \t\n;|&()$`\"'<>\\\\]*)*"
  end = "[ \t]*([;|&)\n\"'`]|[0-9]?[<>])"
  re["npm"] = "^p?npm([ \t]+OPT)*[ \t]+(ls|list|root|prefix|bin|outdated)([ \t]+OPT|[ \t]+[a-z@][A-Za-z0-9_@./-]*)*"
  gsub(/OPT/, "(-g|--global|--depth[ =][0-9]+|--json|-l|--long|--parseable)", re["npm"])
  re["git"] = "^git[ \t]+(clean([ \t]+(-[dfqxX]*n[dfnqxX]*|-[dfqxX]+|--dry-run))+|config[ \t]+--global([ \t]+(--show-origin|--name-only))*[ \t]+(--get|--get-all|--get-regexp|--list|-l)([ \t]+(--show-origin|--name-only))*)" arg
  re["launchctl"] = "^launchctl[ \t]+(list|print)" arg
  while (match(s, /(^|[^A-Za-z0-9_.\/-])(p?npm|git[ \t]+(clean|config)|launchctl)[ \t]/)) {
    if (++n > 100) { joined_text(); return full }
    m = RSTART + (substr(s, RSTART, 1) ~ /[A-Za-z]/ && substr(s, RSTART, RLENGTH) ~ /^(p?npm|git|launchctl)/ ? 0 : 1)
    add(substr(s, 1, m - 1)); rest = substr(s, m)
    part = substr(rest "\n", 1, 400)
    ok = part ~ /^git/ ? "git" : (part ~ /^l/ ? "launchctl" : "npm")
    if (match(part, re[ok] end)) {
      m = substr(part, 1, RLENGTH)
      match(m, re[ok])
      if (ok == "npm" && deletes && m ~ /[ \t](root|prefix|bin)/) ok = ""
      else if (ok != "git" || m !~ /^git[ \t]+clean/ || m ~ /[ \t](-[dfqxX]*n|--dry-run)/) {
        add("read-only"); s = substr(rest, RLENGTH + 1); continue
      }
    }
    add(substr(rest, 1, 3)); s = substr(rest, 4)
  }
  return joined_text() s
}

# Hides "playwright install" with --dry-run or --list, which only print. With
# any other option it stays: --with-deps installs system packages even then.
# "npm exec" is not accepted, because npm takes --dry-run for itself.
function playwright_lists(s,    full, n, pre, rest, m) {
  full = s; n = 0
  while (match(s, /playwright[ \t]+install[ \t]/)) {
    if (++n > 100) { joined_text(); return full }
    pre = substr(s, 1, RSTART - 1); rest = substr(s, RSTART); m = substr(rest "\n", 1, 400)
    add(pre)
    if (before(pre, length(pre) + 1, 100) ~ /(^|[ \t\n;&|(])((npx|bunx|yarn|pnpm|pnpm[ \t]+exec)[ \t]+)$|(^|[\n;&|(])[ \t]*$/ \
        && match(m, "^playwright[ \t]+install([ \t]+[A-Za-z0-9][A-Za-z0-9_.-]*)*[ \t]+--(dry-run|list)([ \t]+[A-Za-z0-9][A-Za-z0-9_.-]*)*" quiet_end())) {
      match(m, /--(dry-run|list)/)
      add("read-only"); s = substr(rest, RSTART + RLENGTH)
      continue
    }
    add(substr(rest, 1, 10)); s = substr(rest, 11)
  }
  return joined_text() s
}

# ---------------------------------------------------------------- the project

# "/" in brackets: only in a string. In /[\/]/ BusyBox also takes the backslash.

# The hook's cwd, if it can only be a project folder, else "": not a system
# folder, a home folder or a parent of one, a whole disk, or an odd path.
function project_folder(dir, home,    low, parts) {
  sub(/\/$/, "", dir); sub(/\/$/, "", home)
  if (dir !~ "^/[^/]" || home !~ "^/[^/]") return ""
  if (dir ~ /["'`\\$*?\001-\037\177]|\/\// || dir ~ /\/(\.\.?(\/|$)|$)/) return ""
  low = tolower(dir); home = tolower(home)
  if (index(home "/", low "/") == 1 || (low "/") ~ /\/\.git\//) return ""
  if (index(low, home "/") == 1) return substr(low, length(home) + 2) ~ /^(\.|library(\/|$))/ ? "" : dir
  if (low ~ /^(\/private)?\/(tmp|var\/folders)\//) return dir
  if (low ~ /^\/(bin|sbin|usr|etc|var|opt|lib[0-9a-z]*|boot|dev|proc|sys|run|root|private|system|library|applications|cores|nix|snap)(\/|$)/) return ""
  parts = count(low, "/")
  if (low ~ /^\/(users|home|volumes|mnt|media)\//) parts--
  return parts >= 2 ? dir : ""
}

# A folder that holds several projects must not pass for one, so the cwd counts
# only with its own .git (a file in a worktree). Asked at most once.
function is_project_root() {
  if (!asked) { asked = 1; root = shell_test("-e", project) }
  return root
}
# Runs [ op dir/.git ] in a shell: awk can't do it, and stops with an error when
# it reads a folder. The callers let no single quote or new line into dir.
function shell_test(op, dir) {
  if (dir ~ /['\n]/) return 0
  return system("[ " op " '" dir "/.git' ]") == 0
}

# Turns every absolute path below the project into "project-file". Only a whole
# word counts, plain or in one pair of quotes. When unsure, s stays as it is.
function project_paths(s,    full, w, q, p, i, reread) {
  if (project == "" || !index(s, project "/") || length(s) > 10000 || !is_project_root()) return s
  if (s !~ /(^|[^A-Za-z0-9_.-])(rm|find|chmod|chown)[ \t]/ || s ~ /<<|\$["']/) return s
  # The path may mean another machine or another root folder here.
  if (s ~ /(^|[^A-Za-z0-9_.-])(ssh|mosh|docker|podman|kubectl|adb|chroot|nsenter)[ \t]/) return s
  # These read their words a second time, so a quoted space may split a path.
  reread = s ~ /(^|[^A-Za-z0-9_.-])(eval|su|xargs|[a-z]*sh)[ \t]/
  full = s
  while (s != "") {
    if (match(s, /^[ \t\n;|&()<>]+/)) { add(substr(s, 1, RLENGTH)); s = substr(s, RLENGTH + 1); continue }
    if (substr(s, 1, 1) == "#") {
      i = index(s, "\n"); if (!i) i = length(s) + 1
      add(substr(s, 1, i - 1)); s = substr(s, i)
      continue
    }
    w = ""
    while (s != "" && s !~ /^[ \t\n;|&()<>]/) {
      q = substr(s, 1, 1)
      if (q == "\\") i = 2
      else if (q == "\"" || q == "'") {
        i = index(substr(s, 2), q) + 1
        p = substr(s, 1, i)
        if (i == 1 || (q == "\"" && p ~ /[\\`]|\$\(/)) { joined_text(); return full }
      } else i = match(s, /["'\\ \t\n;|&()<>]/) ? RSTART - 1 : length(s)
      w = w substr(s, 1, i); s = substr(s, i + 1)
    }
    if (in_project(w, reread)) { add("project-file"); continue }
    # A path spelled \/etc or ""/etc: the rules can't see it, so excuse nothing.
    p = w; gsub(/["'\\]/, "", p)
    if (p ~ "^[/~]" && w !~ "^[\"']?[/~]") { joined_text(); return full }
    add(w)
  }
  return joined_text()
}

function in_project(w, reread,    q, inside) {
  q = substr(w, 1, 1)
  if (q == "\"" || q == "'") {
    w = substr(w, 2, length(w) - 2)
    if (w ~ /["'`\\$\n]/ || (reread && w ~ "[^A-Za-z0-9_./@%+=:,-]")) return 0
  } else if (w ~ "[^A-Za-z0-9_./@%+=:,*?-]") return 0
  if (index(w, project "/") != 1) return 0
  inside = tolower(substr(w, length(project) + 2))
  sub(/\/$/, "", inside)
  # Not the project itself, "/*", ".", "..", ".git" or a pattern that may mean one.
  if (inside ~ "^([*?/]|$)|//|(^|/)[.]([.]?|git|[^/]*[*?][^/]*)(/|$)") return 0
  # Not a repository of its own. After 50 paths, stop asking and excuse nothing.
  sub("/[*]?$", "", w)
  return ++nested <= 50 && shell_test("! -e", w)
}
