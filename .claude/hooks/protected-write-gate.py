#!/usr/bin/env python3
# PreToolUse(Bash) · H1: 보호 장치 파일을 Bash 로 쓰는 명령을 막는다. 명령 전체를 본다.
# 근거: docs/requirements/guardrails.md 5-1 ③ H1 (T17 · 정책표 D4)
#
# 보호 장치 파일: .claude/ · .mcp.json · scripts/headless/ · scripts/mcp/ · tests/hooks/ · .github/CODEOWNERS · .github/workflows/
# 이 파일들은 `Edit` 도구로 고친다. 그래야 `Edit(…)` 승인 규칙(.claude/settings.json 의 ask)이 걸려 사람이 승인 창에서 본다.
#
#   막는 것 (대상이 보호 장치 파일일 때)                                             종류
#   리다이렉션 `>` `>>` `&>` `>|`, `tee`                                              redirect · tee
#   `sed -i` · `perl -i` · `yq -i`                                                    in-place
#   `cp` · `mv` · `install` · `ln` · `rsync` 의 도착지, `mv` 의 출발지                 copy
#   `rm` · `rmdir` · `unlink` · `truncate` · `shred` (보호 장치의 윗 폴더 포함)         remove
#   `chmod` (실행 권한을 더하는 `+x` · `755` 는 지난다), `chown`                       mode
#   `dd of=` · `curl -o` · `wget -O` · `patch`                                        write
#   `git checkout <ref> -- 경로` · `git restore 경로` · `git rm` · `git mv` · `git clean 경로`  git
#   `find … -delete`, `find … -exec rm|mv|sed|…`                                      find
#   python · node · ruby · perl · awk 의 한 줄 코드 · heredoc 이 그 경로를 쓰는 것       code
#   그 밖의 Bash 명령                                                                 이 Hook 은 아무 말도 하지 않는다(규칙대로 간다)
#
# 막지 않는 것(테스트에 고정): 읽기(`cat` · `jq` · `yq` · `grep` · `sed -n` · `git diff`), `git add` · `commit`,
#   `chmod +x`, `mkdir -p`, 보호 장치 파일을 **다른 곳으로** 복사, 테스트 실행(`./tests/hooks/run.sh`),
#   커밋 메시지 · PR 본문 · 따옴표 친 heredoc 안의 글자, 보호 장치가 아닌 파일의 리다이렉션.
#
# 명령의 글자를 본다. 그래서 보안 경계가 아니다. 이 Hook 이 보지 못하는 것:
#   - 스크립트 파일에 든 쓰기(`python3 x.py` · `./x.sh`), 변수에 담은 경로, glob 으로 가린 폴더 이름(`.cl*/`), `git apply`,
#     `xargs` 로 넘긴 경로, 폴더를 통째로 덮는 복사(`cp -r x/ .`), 브랜치를 바꿔 파일이 바뀌는 것(`git switch`).
#   단단한 층은 PR 리뷰와 CODEOWNERS 다. 이 Hook 은 "실수로 승인 창을 건너뛰는 것" 을 막는다.
# 읽지 못한 명령(따옴표가 안 맞는 등)은 승인을 묻는다. Hook 이 죽어도 승인을 묻는다(허용으로 떨어지지 않는다).
#
# 한 줄 코드의 판정은 어림이다: 코드에 보호 장치 경로와 쓰기 낱말이 같이 있으면 막는다. python · node 는 한 걸음 더 본다
#   (5-2 ③ 오탐 수정): 쓰는 곳이 **전부 글자로 적힌 경로**이고(`open('/tmp/x','w')` · `writeFileSync('/tmp/x', …)`) 그 가운데
#   보호 장치가 없으면 지나간다 — 보호 장치 파일을 읽어 임시 폴더에 쓰는 코드다. 쓰는 곳을 글자로 알 수 없으면(변수에 담은
#   경로 · 모드, 셸 호출, `shutil`, `chdir`, 다른 이름을 붙인 `open`) 예전의 어림대로 막는다. ruby · perl · awk 는 어림 그대로다.
# 거부는 한 줄씩 남긴다(declog.py → .claude/logs/guardrail-decisions.jsonl). 기록이 실패해도 판정은 그대로다.
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cmdparse  # noqa: E402

try:
    import declog  # noqa: E402
except Exception:      # 기록을 못 해도 판정은 한다
    declog = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROTECTED_DIRS = (".claude", "scripts/headless", "scripts/mcp", "tests/hooks", ".github/workflows")
PROTECTED_FILES = (".mcp.json", ".github/CODEOWNERS")
ANCESTORS = (".", ".github", "scripts", "tests")
CODE_PATH = re.compile(r"\.claude/|\.mcp\.json|scripts/headless/|scripts/mcp/|tests/hooks/|\.github/CODEOWNERS|\.github/workflows/")
CODE_WRITE = re.compile(
    r"open\([^)]*,\s*['\"][rb]*[wax+]|\.write|write_text|write_bytes|\bdump\(|writeFile|appendFile|createWriteStream"
    r"|unlink|os\.remove|os\.rename|os\.replace|shutil\.|rmtree|truncate|chmod|\bsystem\(|subprocess|child_process|>")
INPLACE = re.compile(r"-(?!-)[A-Za-z]*[iI]|--in-place|--inplace")
FIND_WRITERS = {"rm", "mv", "sed", "perl", "chmod", "chown", "tee", "cp", "truncate", "yq", "unlink", "shred"}
CHMOD_ADD = re.compile(r"[ugoa]*\+[rxX]+|0?755|0?750|0?700")

# ── python · node 한 줄 코드가 쓰는 곳 (5-2 ③) ──────────────────────────────────────────────────────
CODE_LITERAL = re.compile(r"python[\d.]*|node|deno|bun")            # 쓰는 곳을 글자로 읽어 보는 인터프리터
LIT = r"""[rRbBuU]?(?:'([^'\\]*)'|"([^"\\]*)")"""                    # 따옴표 친 글자 하나(f-string · 백틱 · 이어 붙인 것은 아니다)
PATH_CALL = re.compile(r"\bPath\(\s*%s\s*\)\s*\.\s*(?:write_text|write_bytes|unlink|touch|rmdir)\(" % LIT)
PATH_OPEN = re.compile(r"\bPath\(\s*%s\s*\)\s*\.\s*open\(\s*(?:mode\s*=\s*)?['\"]([^'\"]*)['\"]" % LIT)
ONE_PATH = re.compile(r"(?:\bos\.remove|\bos\.unlink|writeFileSync|writeFile|appendFileSync|appendFile|createWriteStream"
                      r"|unlinkSync|rmSync)\(\s*%s\s*[,)]" % LIT)
OPEN_CALL = re.compile(r"(?<![\w])open(?:Sync)?\s*\(")
WRITE_MODE = re.compile(r"[wax+]")
# 어디에 쓰는지 글자로 알 수 없는 것. 하나라도 있으면 예전의 어림으로 돌아간다(막는 쪽).
CODE_OPAQUE = re.compile(
    r"\bsystem\(|subprocess|child_process|popen|\bexec|spawn|\beval\(|shutil\.|rmtree|chdir|os\.open|fdopen|FileIO"
    r"|O_WRONLY|O_RDWR|O_CREAT|O_TRUNC|O_APPEND|inplace|rename|os\.replace|copyFile|cpSync|chmod|chown|truncate|symlink|os\.link"
    r"|write_text|write_bytes|unlink|\.touch\(|\.rmdir\(|os\.remove|writeFile|appendFile|createWriteStream|rmSync|rmdirSync")
FILE_OBJECT_WRITE = re.compile(r"\.write|\bdump\(")                  # 열어 둔 파일에 쓰는 것. 쓰려고 연 파일이 있어야 설명된다


def _blank(text, m):
    return text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]


def _args(text, start):
    """text[start] == '(' 인 호출의 인자들(맨 위 쉼표로 나눈 것). 괄호가 안 맞으면 ValueError."""
    end = cmdparse._match_paren(text, start)
    out, cur, depth, quote, i = [], [], 0, None, start + 1
    while i < end:
        c = text[i]
        if quote:
            if c == "\\":
                cur.append(text[i:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    out.append("".join(cur).strip())
    return [a for a in out if a]


def _literal(arg):
    m = re.fullmatch(LIT, arg)
    return None if m is None else (m.group(1) if m.group(1) is not None else m.group(2))


def code_writes(text):
    """python · node 코드가 쓰는 곳: (글자로 적힌 경로들, 글자로 알 수 없는 쓰기가 있나)."""
    targets, unknown, opened = [], False, 0
    for pattern in (PATH_CALL, ONE_PATH):
        m = pattern.search(text)
        while m:
            targets.append(m.group(1) if m.group(1) is not None else m.group(2))
            text = _blank(text, m)
            m = pattern.search(text)
    m = PATH_OPEN.search(text)
    while m:
        if WRITE_MODE.search(m.group(3)):
            targets.append(m.group(1) if m.group(1) is not None else m.group(2))
            opened += 1
        text = _blank(text, m)
        m = PATH_OPEN.search(text)
    for m in OPEN_CALL.finditer(text):
        try:
            args = _args(text, m.end() - 1)
        except ValueError:
            return targets, True
        method = text[:m.start()].rstrip().endswith(".")
        modes = [a.split("=", 1)[1].strip() for a in args if re.match(r"(?:mode|flags?)\s*=", a)]
        if not modes and len(args) >= 2 and not re.match(r"[A-Za-z_]\w*\s*=", args[1]):
            modes = [args[1]]
        if not modes:
            first_arg = _literal(args[0]) if args else None
            if method and len(args) == 1 and first_arg is not None and re.fullmatch(r"[rwaxbt+]{1,3}", first_arg) \
                    and WRITE_MODE.search(first_arg):
                unknown = True          # `무엇.open('w')`: 무엇이 어느 파일인지 모른다
            continue                    # 모드가 없으면 읽기다
        mode = _literal(modes[0])
        if mode is None:
            unknown = True              # 모드가 변수다
        elif WRITE_MODE.search(mode):
            target = _literal(args[0])
            opened += 1
            if target is None:
                unknown = True          # 경로가 변수 · 이어 붙인 글자다
            else:
                targets.append(target)
    if CODE_OPAQUE.search(text) or (FILE_OBJECT_WRITE.search(text) and not opened):
        unknown = True
    return targets, unknown


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": "[protected-write-gate] " + reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def relative(token, cwd):
    """저장소 루트 기준 경로. 저장소 밖이면 None."""
    if not token or token in ("-", "$()", "<()"):
        return None
    token = re.sub(r"^\$\{?CLAUDE_PROJECT_DIR\}?", lambda m: ROOT, token)
    token = os.path.expanduser(token)
    path = os.path.normpath(os.path.join(cwd, token))
    for root in {ROOT, os.path.realpath(ROOT)}:
        if path == root:
            return "."
        if path.startswith(root + os.sep):
            return path[len(root) + 1:]
    return None


def protected(token, cwd):
    """보호 장치 파일이면 그 경로(루트 기준). `of=경로` · `--output=경로` 도 본다."""
    for part in [token] + token.split("=", 1)[1:]:
        rel = relative(part, cwd)
        if rel is None:
            continue
        if rel in PROTECTED_FILES or any(rel == d or rel.startswith(d + "/") for d in PROTECTED_DIRS):
            return rel
    return None


def protected_or_above(token, cwd):
    rel = relative(token, cwd)
    return rel if rel in ANCESTORS else protected(token, cwd)


def positional(args, value_opts=()):
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            out += args[i + 1:]
            break
        if a in value_opts:
            i += 2
            continue
        if not a.startswith("-") or a == "-":
            out.append(a)
        i += 1
    return out


def first(tokens, cwd, test=protected):
    for t in tokens:
        hit = test(t, cwd)
        if hit:
            return hit
    return None


def check(cmd, cwd):
    """(걸린 경로, 종류) 또는 None."""
    for op, target in cmd.redirects:
        if op in cmdparse.WRITE_REDIRECTS and protected(target, cwd):
            return protected(target, cwd), "리다이렉션 `%s`" % op
    args, name = cmd.args, cmd.name
    if not args:
        return None
    rest = args[1:]
    pos = positional(rest)
    hit = None
    if name in ("sed", "gsed") and any(a.startswith("--in-place") or re.fullmatch(r"-(?!-)[A-Za-z]*[iI].*", a) for a in rest):
        scripted = any(a in ("-e", "-f", "--expression", "--file") for a in rest)
        hit = first(pos if scripted else pos[1:], cwd)
        kind = "sed -i"
    elif name in ("perl", "ruby") and any(re.fullmatch(r"-(?!-)[A-Za-z]*i.*", a) for a in rest):
        hit, kind = first(pos, cwd), "%s -i" % name
    elif name == "yq" and any(INPLACE.fullmatch(a) for a in rest):
        hit, kind = first(pos, cwd), "yq -i"
    elif name == "tee":
        hit, kind = first(pos, cwd), "tee"
    elif name in ("cp", "install", "ln", "rsync", "scp", "mv"):
        dest = [a.split("=", 1)[1] for a in rest if a.startswith("--target-directory=")]
        for k, a in enumerate(rest[:-1]):
            if a == "-t":
                dest.append(rest[k + 1])
        dest = dest or pos[-1:]
        hit, kind = first(dest, cwd), "%s 의 도착지" % name
        if not hit and name == "mv":
            hit, kind = first(pos[:-1], cwd, protected_or_above), "mv 의 출발지"
    elif name in ("rm", "rmdir", "unlink", "truncate", "shred"):
        hit, kind = first(pos, cwd, protected_or_above), name
    elif name in ("chmod", "chown", "chgrp"):
        words = [a for a in rest if not re.fullmatch(r"-[RfvhHLPc]+|--\w[\w-]*", a)]     # `-x` 는 옵션이 아니라 모드다
        if not (name == "chmod" and words and CHMOD_ADD.fullmatch(words[0])):
            hit, kind = first(words[1:], cwd), name
    elif name == "dd":
        hit, kind = first([a for a in rest if a.startswith("of=")], cwd), "dd of="
    elif name in ("curl", "wget"):
        outs = [rest[k + 1] for k, a in enumerate(rest[:-1]) if a in ("-o", "--output", "-O", "--output-document")]
        outs += [a for a in rest if a.startswith(("--output=", "--output-document="))]
        hit, kind = first(outs, cwd), "%s 의 출력 파일" % name
    elif name == "patch":
        hit, kind = first(pos, cwd), "patch"
    elif name == "git":
        cdir, sub, tail = cmdparse.git_parts(args)
        gcwd = os.path.normpath(os.path.join(cwd, cdir)) if cdir else cwd
        paths = positional(tail)
        if sub == "checkout" or sub == "mv" or sub == "clean":
            hit = first(paths, gcwd)
        elif sub == "restore":
            staged_only = any(a in ("--staged", "-S") for a in tail) and not any(a in ("--worktree", "-W") for a in tail)
            hit = None if staged_only else first(paths, gcwd)
        elif sub == "rm" and "--cached" not in tail:
            hit = first(paths, gcwd, protected_or_above)
        kind = "git %s" % sub
    elif name == "find":
        starts = []
        for a in rest:
            if a.startswith("-") or a in ("(", "!"):
                break
            starts.append(a)
        execs = [rest[k + 1] for k, a in enumerate(rest[:-1]) if a in ("-exec", "-execdir", "-ok", "-okdir")]
        if "-delete" in rest or any(cmdparse.base(e) in FIND_WRITERS for e in execs):
            hit, kind = first(starts or ["."], cwd, protected_or_above), "find 로 지우기 · 고치기"
    if hit:
        return hit, kind
    # 한 줄 코드 · heredoc 으로 넘긴 코드가 보호 장치 경로를 쓰는 것
    if cmdparse.INTERPRETERS.fullmatch(name) or name in ("awk", "gawk"):
        code = [body for _, body in cmd.heredocs] + [t for op, t in cmd.redirects if op == "<<<"]
        if name in ("awk", "gawk"):
            code += pos[:1]
        code += [rest[k + 1] for k, a in enumerate(rest[:-1]) if a in ("-c", "-e", "-p", "-E", "--eval", "--print", "-pe", "-ne")]
        for text in code:
            m = CODE_PATH.search(text)
            if not (m and CODE_WRITE.search(text)):
                continue
            if CODE_LITERAL.fullmatch(name):
                targets, unknown = code_writes(text)
                written = first(targets, cwd)
                if written:
                    return written, "%s 코드" % name
                if not unknown:
                    continue            # 쓰는 곳이 전부 글자로 적혀 있고 보호 장치가 아니다(읽어서 다른 곳에 쓴다)
            return m.group(0), "%s 코드" % name
    return None


def judge(command, cwd=None):
    """테스트가 부르는 입구. (경로, 종류, 사유) 또는 None. 읽지 못하면 ValueError."""
    cwd = cwd or ROOT
    for cmd in cmdparse.commands(command):
        if cmd.name in ("cd", "pushd") and len(cmd.args) > 1 and not cmd.args[1].startswith("-"):
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(cmd.args[1])))
            continue
        got = check(cmd, cwd)
        if got:
            path, kind = got
            return path, kind, (
                "보호 장치 파일(`%s`)을 Bash 로 고치는 명령이라 막는다(%s). `Edit` 도구로 고친다(승인 창이 뜬다). "
                "다른 방법(스크립트 파일 · 변수 · 다른 도구)으로 돌아가지 않는다." % (path, kind))
    return None


def main():
    data = json.load(sys.stdin)
    command = (data.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or not command.strip():
        sys.exit(0)
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else None
    try:
        got = judge(command, cwd)
    except ValueError:
        if CODE_PATH.search(command):
            respond("ask", "명령을 읽지 못했다(따옴표 · 괄호가 안 맞는다). 보호 장치 경로가 들어 있어 사람이 승인한다.")
        sys.exit(0)
    if got:
        if declog:
            declog.record("protected-write-gate", got[1], command)
        respond("deny", got[2])
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # 실패하면 승인을 묻는다. 허용으로 떨어지지 않는다.
        respond("ask", "Hook 이 명령을 판단하지 못했다(%s). 사람이 승인한다." % type(exc).__name__)
