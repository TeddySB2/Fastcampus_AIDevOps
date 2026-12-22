#!/usr/bin/env python3
# Hook 공용: Bash 명령 문자열에서 "실제로 실행되는 명령" 을 뽑는다. 따옴표를 가린다.
# 근거: docs/requirements/guardrails.md 5-1 ③ (H1 · H2 · H3 와 guard-kube-context.sh 의 오탐 수정이 같이 쓴다)
#
#   명령으로 보는 것                               명령으로 보지 않는 것 (글자다)
#   `;` `&&` `||` `|` `&` 줄바꿈으로 나뉜 조각      작은따옴표 안의 글자 (`--body '… kubectl apply …'`)
#   `$( … )` · 백틱 (큰따옴표 안 포함) · `<( … )`    따옴표 친 낱말 하나인 인자 (`-m "docs: kubectl apply 는 사람이"`)
#   `sh -c '…'` · `eval …` · `xargs …`              셸로 들어가지 않는 heredoc 의 본문 (`cat <<'EOF'` 의 PR 본문)
#   `find … -exec … ;`                              `#` 뒤의 주석
#   셸로 들어가는 heredoc · here-string
#   따옴표 없는 heredoc 본문 안의 `$( … )` · 백틱
#
# 쓰는 법: commands(text) → Cmd 목록. Cmd.args 는 앞의 `A=b` · `env` · `timeout 10` 을 벗긴 것이다.
#   python3 cmdparse.py --kube   (표준 입력: Hook 입력 JSON) → kubectl · helm · argocd 가 낱말로 든 명령을 한 줄씩 찍는다.
#
# 명령의 글자를 본다. 보지 못하는 것: 변수 · 별칭 · 스크립트 파일에 숨긴 명령, glob, `case` 문의 `)`.
# 따옴표 · 괄호가 안 맞으면 ValueError 를 낸다. 부르는 쪽이 "판단 못 함" 으로 다룬다(허용으로 떨어지지 않는다).
import json
import os
import re
import shlex
import sys

SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
WRAPPERS = {"command", "exec", "nohup", "time", "timeout", "sudo", "builtin", "noglob", "nice", "caffeinate", "stdbuf"}
KEYWORDS = {"!", "{", "}", "do", "done", "then", "else", "elif", "fi", "if", "while", "until"}
INTERPRETERS = re.compile(r"python[\d.]*|node|ruby|perl|deno|bun|php|osascript")
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1([^\n]*)\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
OPERATORS = ("&>>", "<<<", ";;", "&&", "||", "|&", ">>", ">&", "<&", "&>", ">|", "<>", ";", "&", "|", "(", ")", "<", ">")
REDIRECTS = {">", ">>", "<", "<<<", ">&", "<&", "&>", "&>>", ">|", "<>"}
WRITE_REDIRECTS = {">", ">>", "&>", "&>>", ">|", "<>"}
GIT_VALUE_OPTS = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix", "--config-env"}
MARK = "\x01"


def base(token):
    return token.rsplit("/", 1)[-1]


class Cmd:
    """조각 하나. argv: 낱말 전부 · args: 앞머리를 벗긴 것 · redirects: (연산자, 대상) · heredocs: (구분자에 따옴표가 있나, 본문)."""

    def __init__(self):
        self.argv, self.args, self.redirects, self.heredocs, self.subs = [], [], [], [], []

    @property
    def name(self):
        return base(self.args[0]) if self.args else ""


def _match_paren(text, i):
    """text[i] == '(' 일 때 짝이 되는 ')' 의 위치."""
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                raise ValueError("quote")
            i = j + 1
            continue
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
            if i >= n:
                raise ValueError("quote")
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("paren")


def _backtick(text, i):
    """text[i] == '`' 일 때 닫는 백틱의 위치."""
    j = i + 1
    while j < len(text):
        if text[j] == "\\":
            j += 2
            continue
        if text[j] == "`":
            return j
        j += 1
    raise ValueError("backtick")


def substitutions(text):
    """글자열 안의 `$( … )` 와 백틱의 속. 따옴표 없는 heredoc 본문에 쓴다."""
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
        elif c == "$" and text[i + 1:i + 2] == "(":
            j = _match_paren(text, i + 1)
            out.append(text[i + 2:j])
            i = j + 1
        elif c == "`":
            j = _backtick(text, i)
            out.append(text[i + 1:j])
            i = j + 1
        else:
            i += 1
    return out


def lex(text):
    """토큰 목록: ("w", 글자, [치환]) · ("op", 글자) · ("redir", 글자) · ("hd", 번호)."""
    tokens, cur, subs, i, n = [], None, [], 0, len(text)

    def flush():
        nonlocal cur, subs
        if cur is not None:
            tokens.append(("w", "".join(cur), subs))
        cur, subs = None, []

    def add(s):
        nonlocal cur
        cur = (cur or []) + [s]

    while i < n:
        c = text[i]
        nxt = text[i + 1:i + 2]
        if c == "\\":
            if nxt != "\n":
                add(nxt)
            i += 2
        elif c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                raise ValueError("quote")
            add(text[i + 1:j])
            i = j + 1
        elif c == "$" and nxt == "'":
            j = i + 2
            while j < n and text[j] != "'":
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise ValueError("quote")
            add(text[i + 2:j])
            i = j + 1
        elif c == '"':
            add("")
            i += 1
            while True:
                if i >= n:
                    raise ValueError("quote")
                d = text[i]
                if d == '"':
                    i += 1
                    break
                if d == "\\" and i + 1 < n:
                    e = text[i + 1]
                    add(e if e in '"$`\\' else ("" if e == "\n" else d + e))
                    i += 2
                elif d == "$" and text[i + 1:i + 2] == "(":
                    j = _match_paren(text, i + 1)
                    subs.append(text[i + 2:j])
                    add("$()")
                    i = j + 1
                elif d == "`":
                    j = _backtick(text, i)
                    subs.append(text[i + 1:j])
                    add("$()")
                    i = j + 1
                else:
                    add(d)
                    i += 1
        elif c == "$" and nxt == "(":
            j = _match_paren(text, i + 1)
            subs.append(text[i + 2:j])
            add("$()")
            i = j + 1
        elif c == "$" and nxt == "{":
            j = text.find("}", i)
            if j < 0:
                raise ValueError("brace")
            add(text[i:j + 1])
            i = j + 1
        elif c == "`":
            j = _backtick(text, i)
            subs.append(text[i + 1:j])
            add("$()")
            i = j + 1
        elif c in "<>" and nxt == "(":
            j = _match_paren(text, i + 1)
            subs.append(text[i + 2:j])
            add("<()")
            i = j + 1
        elif c in " \t":
            flush()
            i += 1
        elif c == "\n":
            flush()
            tokens.append(("op", ";"))
            i += 1
        elif c == "#" and cur is None:
            while i < n and text[i] != "\n":
                i += 1
        elif c == MARK:
            j = text.index(MARK, i + 1)
            flush()
            tokens.append(("hd", int(text[i + 1:j])))
            i = j + 1
        elif c in ";&|()<>":
            if cur is not None and c in "<>" and not subs and "".join(cur).isdigit():
                cur = None          # `2>` 의 2 는 낱말이 아니다
            flush()
            op = next(o for o in OPERATORS if text.startswith(o, i))
            tokens.append(("redir" if op in REDIRECTS else "op", op))
            i += len(op)
        else:
            add(c)
            i += 1
    flush()
    return tokens


def is_assignment(token):
    return re.match(r"[A-Za-z_]\w*\+?=", token) is not None


def strip_prefix(argv):
    """앞의 환경 변수 대입 · 셸 예약어 · 감싸는 명령(`timeout 10` · `env -u X A=b`)을 벗긴다."""
    i = 0
    while i < len(argv):
        t = argv[i]
        if is_assignment(t) or t in KEYWORDS:
            i += 1
        elif base(t) in WRAPPERS:
            i += 1
            while i < len(argv) and (argv[i].startswith("-") or re.fullmatch(r"[\d.]+[smhd]?", argv[i])):
                i += 1
        elif base(t) == "env":
            i += 1
            while i < len(argv) and (argv[i].startswith("-") or is_assignment(argv[i])):
                i += 2 if argv[i] in ("-u", "--unset", "-C", "--chdir", "-S", "--split-string") else 1
        else:
            break
    return argv[i:]


def git_parts(args):
    """`git [-C 폴더] [-c k=v] <하위 명령> …` → (폴더 또는 None, 하위 명령, 나머지)."""
    i, cdir = 1, None
    while i < len(args):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            cdir = os.path.join(cdir or "", args[i + 1])
            i += 2
        elif a in GIT_VALUE_OPTS:
            i += 2
        elif a.startswith("-"):
            i += 1
        else:
            break
    return cdir, (args[i] if i < len(args) else ""), args[i + 1:]


def _inner(cmd):
    """이 조각이 다시 셸에 넘기는 글자열들."""
    out, args, name = list(cmd.subs), cmd.args, cmd.name
    if name in SHELLS:
        for k, a in enumerate(args[1:], 1):
            if re.fullmatch(r"-[A-Za-z]*c", a) and k + 1 < len(args):
                out.append(args[k + 1])
                break
        out += [body for _, body in cmd.heredocs]
        out += [t for op, t in cmd.redirects if op == "<<<"]
    elif name == "eval":
        out.append(" ".join(args[1:]))
    elif name == "xargs":
        k = 1
        while k < len(args) and args[k].startswith("-"):
            k += 2 if args[k] in ("-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a") else 1
        if k < len(args):
            out.append(" ".join(shlex.quote(a) for a in args[k:]))
    elif name == "find":
        k = 0
        while k < len(args):
            if args[k] in ("-exec", "-execdir", "-ok", "-okdir"):
                end = k + 1
                while end < len(args) and args[end] not in (";", "+"):
                    end += 1
                out.append(" ".join(shlex.quote(a) for a in args[k + 1:end]))
                k = end
            k += 1
    if name not in SHELLS:
        for quoted, body in cmd.heredocs:
            if not quoted:
                out += substitutions(body)
    return out


def commands(text, depth=0, docs=None):
    """실행되는 명령을 순서대로. 치환 · `sh -c` · `eval` · `xargs` 안의 명령은 그것을 부른 조각 바로 뒤에 온다."""
    if depth > 6:
        return []
    if docs is None:                 # heredoc 본문은 한 곳에 모은다(치환 안의 heredoc 도 같은 번호를 쓴다)
        docs, text = [], text.replace(MARK, " ")

    def take(m):
        docs.append((bool(m.group(1)), m.group(4)))
        return " %s%d%s %s" % (MARK, len(docs) - 1, MARK, m.group(3))

    text = HEREDOC.sub(take, text)
    out, cmd, pending = [], Cmd(), None

    def close():
        nonlocal cmd
        if cmd.argv or cmd.redirects or cmd.heredocs or cmd.subs:
            cmd.args = strip_prefix(cmd.argv)
            out.append(cmd)
            for inner in _inner(cmd):
                out.extend(commands(inner, depth + 1, docs))
        cmd = Cmd()

    for tok in lex(text) + [("op", ";")]:
        kind = tok[0]
        if kind == "op":
            pending = None
            close()
        elif kind == "redir":
            pending = tok[1]
        elif kind == "hd":
            cmd.heredocs.append(docs[tok[1]])
        else:
            cmd.subs += tok[2]
            if pending:
                cmd.redirects.append((pending, tok[1]))
                pending = None
            else:
                cmd.argv.append(tok[1])
    return out


def kube_lines(text):
    """kubectl · helm · argocd 가 낱말 하나로 든 조각을 한 줄씩. guard-kube-context.sh 가 이 줄만 검사한다."""
    lines = []
    for c in commands(text):
        if any(base(a) in ("kubectl", "helm", "argocd") for a in c.argv):
            lines.append(" ".join(a.replace("\n", " ") for a in c.argv))
    return lines


if __name__ == "__main__":
    if sys.argv[1:] != ["--kube"]:
        sys.exit(64)
    command = (json.load(sys.stdin).get("tool_input") or {}).get("command") or ""
    print("\n".join(kube_lines(command)))
