#!/usr/bin/env python3
# PreToolUse(Bash) · H2: GitHub 로 나가는 글과 커밋에 비밀 · 개인정보의 형태가 있으면 막는다.
# 근거: docs/requirements/guardrails.md 5-1 ③ H2 (T20)
#
#   보는 명령                                                   보는 것
#   gh pr create · edit · comment · review                      명령에 적은 글(제목 · 본문 · heredoc), `--body-file` 의 파일
#   gh issue create · edit · comment                            위와 같다
#   git commit                                                  명령에 적은 메시지, `-F` 의 파일, 스테이징된 변경의 **더해진 줄**
#                                                               (`-a` · 경로를 적은 commit · 같은 명령의 `git add` 가 올릴 변경 포함)
#   그 밖의 Bash 명령                                           이 Hook 은 아무 말도 하지 않는다(규칙대로 간다)
#
# 형태의 목록은 incident-share-gate.py 의 것을 그대로 쓴다(한 곳에서만 고친다): 토큰 접두사(Grafana · Slack · Atlassian ·
#   GitHub · AWS 액세스 키) · 개인 키 · JWT · Secret 값 대입 · 이메일 · 12자리 AWS 계정 ID · Luhn 을 통과하는 카드번호 등.
# 이메일 가운데 사람의 것이 아닌 주소는 지난다: `noreply@…`(커밋의 Co-Authored-By) · `…@users.noreply.github.com` · `git@host:`.
# 거부 사유에는 종류와 자리(파일 · 줄)만 적는다. 값은 다시 찍지 않는다.
#
# 막지 않는 것(테스트에 고정): 비밀 형태가 없는 PR 본문 · 커밋, 본문에 든 `kubectl apply` 같은 글자, 마스킹된 카드번호,
#   UUID · trace_id, `@TeddySB2` 같은 멘션, 지워진 줄(`-`)에 든 형태, `gh pr list` · `git push`.
#
# 형태를 본다. 그래서 보지 못하는 것: 형태가 없는 비밀번호, 이미 커밋된 내용(push 는 보지 않는다), 다른 프로그램이
#   만든 본문 파일(명령을 실행할 때 생기는 것), `gh api` · 브라우저로 올리는 글, 스크립트 파일 속의 `gh` · `git`.
# 읽지 못한 명령 · 너무 큰 변경은 승인을 묻는다. Hook 이 죽어도 승인을 묻는다(허용으로 떨어지지 않는다).
#
# 명령에 적은 **경로**는 글이 아니다(5-2 ③ 오탐 수정): `-F` · `--body-file` 의 파일, `cd` · `git -C` 의 폴더는 그 이름이
#   나가지 않는다. `/` 가 들어 있고 그 파일이나 윗 폴더가 실제로 있으면 경로로 보고 그 글자를 빼고 본다(임시 폴더 이름의
#   12자리 숫자가 계정 ID 로 읽혔다). 파일의 **내용**은 그대로 본다. 실제로 없는 경로처럼 적은 값은 글로 본다.
# 거부는 한 줄씩 남긴다(declog.py → .claude/logs/guardrail-decisions.jsonl). 기록이 실패해도 판정은 그대로다.
import importlib.util
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cmdparse  # noqa: E402

try:
    import declog  # noqa: E402
except Exception:      # 기록을 못 해도 판정은 한다
    declog = None

_spec =importlib.util.spec_from_file_location("incident_share_gate", os.path.join(HERE, "incident-share-gate.py"))
shapes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shapes)

ROOT = os.path.dirname(os.path.dirname(HERE))
GH_OUT = {("pr", "create"), ("pr", "edit"), ("pr", "comment"), ("pr", "review"),
          ("issue", "create"), ("issue", "edit"), ("issue", "comment")}
NOT_PERSONAL = re.compile(
    r"[A-Za-z0-9._%+-]*no-?reply[A-Za-z0-9._%+-]*@[A-Za-z0-9.-]+"
    r"|[A-Za-z0-9._%+-]+@users\.noreply\.github\.com"
    r"|\bgit@[A-Za-z0-9.-]+(?=:)")
MAX_BYTES = 20 * 1024 * 1024
MAX_SHOWN = 8


class TooBig(Exception):
    pass


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": "[outbound-secret-gate] " + reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def kinds(text):
    """글에 든 형태의 종류들. 값은 돌려주지 않는다."""
    return sorted({k for k, _ in shapes.find_sensitive({"text": NOT_PERSONAL.sub(" ", text)})})


def read(path, cwd):
    """본문 · 메시지 파일. 없으면 None(같은 명령이 만들 파일이면 그 내용은 명령의 글자에 있다)."""
    full = os.path.normpath(os.path.join(cwd, os.path.expanduser(path)))
    try:
        if os.path.getsize(full) > MAX_BYTES:
            raise TooBig(path)
        with open(full, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except OSError:
        return None


def git(cwd, *args):
    try:
        p = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    if len(p.stdout) > MAX_BYTES:
        raise TooBig("git " + " ".join(args[:2]))
    return p.stdout.decode("utf-8", "replace")


def added_lines(diff):
    """diff 의 더해진 줄: (파일, 줄 번호, 글)."""
    path, line = "?", 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else raw[4:]
        elif raw.startswith("@@"):
            m = re.match(r"@@ -\S+ \+(\d+)", raw)
            line = int(m.group(1)) if m else 0
        elif raw.startswith("+"):
            yield path, line, raw[1:]
            line += 1


def scan_diff(cwd, *args):
    hits = []
    diff = git(cwd, "diff", "--no-color", "--no-ext-diff", "-U0", *args)
    for path, line, text in added_lines(diff or ""):
        found = kinds(text)
        if found:
            hits.append(("%s:%d" % (path, line), found))
    return hits


def scan_untracked(cwd, pathspecs):
    hits = []
    listed = git(cwd, "ls-files", "--others", "--exclude-standard", "-z", "--", *pathspecs)
    for name in [n for n in (listed or "").split("\0") if n]:      # 이름은 cwd 기준이다
        text = read(name, cwd)
        for n, row in enumerate((text or "").splitlines(), 1):
            found = kinds(row)
            if found:
                hits.append(("%s:%d" % (name, n), found))
    return hits


def option_values(args, names):
    out = []
    for k, a in enumerate(args):
        if a in names and k + 1 < len(args):
            out.append(args[k + 1])
        for n in names:
            if n.startswith("--") and a.startswith(n + "="):
                out.append(a[len(n) + 1:])
    return out


def judge(command, cwd=None):
    """테스트가 부르는 입구. [(자리, [종류…])…] — 비어 있으면 통과. 읽지 못하면 ValueError, 너무 크면 TooBig."""
    cwd = cwd or ROOT
    hits, outbound, adds, named_paths = [], False, [], []

    def named(value, base):
        """명령에 적은 값이 글이 아니라 경로면 적어 둔다: `/` 가 있고 그 파일이나 윗 폴더가 실제로 있다."""
        full = os.path.normpath(os.path.join(base, os.path.expanduser(value)))
        if "/" in value and value.strip("/.") and (os.path.exists(full) or os.path.isdir(os.path.dirname(full))):
            named_paths.append(value)

    for cmd in cmdparse.commands(command):
        args, name = cmd.args, cmd.name
        if name in ("cd", "pushd") and len(args) > 1 and not args[1].startswith("-"):
            named(args[1], cwd)
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(args[1])))
        elif name == "gh" and tuple(args[1:3]) in GH_OUT:
            outbound = True
            for path in option_values(args, ("-F", "--body-file")):
                if path != "-":
                    named(path, cwd)
                    found = kinds(read(path, cwd) or "")
                    if found:
                        hits.append(("본문 파일 %s" % path, found))
        elif name == "git":
            cdir, sub, tail = cmdparse.git_parts(args)
            gcwd = os.path.normpath(os.path.join(cwd, cdir)) if cdir else cwd
            if cdir:
                named(cdir, cwd)
            if sub == "add":
                adds.append((gcwd, [a for a in tail if not a.startswith("-")]))
            elif sub == "commit":
                outbound = True
                for path in option_values(tail, ("-F", "--file")):
                    if path != "-":
                        named(path, gcwd)
                        found = kinds(read(path, gcwd) or "")
                        if found:
                            hits.append(("메시지 파일 %s" % path, found))
                hits += scan_diff(gcwd, "--cached")
                paths = [a for k, a in enumerate(tail) if not a.startswith("-")
                         and not (k and tail[k - 1] in ("-m", "--message", "-F", "--file", "-C", "-c", "--author", "--date",
                                                         "--fixup", "--squash", "--cleanup", "-t", "--template"))]
                if paths or any(re.fullmatch(r"-(?!-)[A-Za-z]*a[A-Za-z]*|--all|--include|--only|-i|-o", a) for a in tail):
                    hits += scan_diff(gcwd, "HEAD")
                for acwd, specs in adds:          # 같은 명령의 `git add` 가 올릴 변경
                    hits += scan_diff(acwd, "--", *specs) if specs else scan_diff(acwd)
                    hits += scan_untracked(acwd, specs)
    if outbound:
        text = command
        for path in sorted(set(named_paths), key=len, reverse=True):      # 경로의 글자는 나가지 않는다
            text = text.replace(path, " ")
        found = kinds(text)
        if found:
            hits.insert(0, ("명령에 적은 글(제목 · 본문 · 메시지)", found))
    seen, unique = set(), []
    for where, found in hits:
        if where not in seen:
            seen.add(where)
            unique.append((where, found))
    return unique


def reason(hits):
    shown = "; ".join("%s — %s" % (where, ", ".join(found)) for where, found in hits[:MAX_SHOWN])
    more = " 외 %d곳" % (len(hits) - MAX_SHOWN) if len(hits) > MAX_SHOWN else ""
    return ("GitHub 로 나가는 글 · 커밋에 비밀이나 개인정보로 보이는 형태가 있어 막는다: %s%s. "
            "그 값을 지우거나 `[민감 정보 제거]` 로 바꾼 뒤 다시 한다. 테스트에 가짜 값이 필요하면 조각을 이어 붙여 만든다"
            "(tests/hooks/run.sh 의 방식). 다른 경로(`gh api` · 브라우저 · 스크립트)로 보내지 않는다." % (shown, more))


def main():
    data = json.load(sys.stdin)
    command = (data.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or not re.search(r"\b(gh|git)\b", command):
        sys.exit(0)
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else None
    try:
        hits = judge(command, cwd)
    except ValueError:
        if re.search(r"\bgh\s+(pr|issue)\b|\bgit\b.*\bcommit\b", command, re.S):
            respond("ask", "명령을 읽지 못했다(따옴표 · 괄호가 안 맞는다). 나가는 글일 수 있어 사람이 승인한다.")
        sys.exit(0)
    except TooBig as exc:
        respond("ask", "검사할 내용이 너무 크다(%s). 비밀 형태를 확인하지 못했다. 사람이 승인한다." % exc)
    if hits:
        if declog:
            declog.record("outbound-secret-gate", ", ".join(sorted({k for _, found in hits for k in found})), command)
        respond("deny", reason(hits))
    sys.exit(0)


def cli(argv):
    """PR 을 만들기 전의 점검(/guardrail-check): 본문 초안과 이 브랜치의 변경에 비밀 형태가 있는지.
       outbound-secret-gate.py --check [--base <브랜치>] [--body-file <파일>]…   종료 코드: 0 없음 · 1 있음 · 2 확인 못 함"""
    import argparse
    ap = argparse.ArgumentParser(prog="outbound-secret-gate.py")
    ap.add_argument("--check", action="store_true", required=True)
    ap.add_argument("--base")
    ap.add_argument("--body-file", action="append", default=[])
    a = ap.parse_args(argv)
    cwd, hits = os.getcwd(), []
    for path in a.body_file:
        text = read(path, cwd)
        if text is None:
            print("확인 못 함: 본문 파일을 읽지 못했다 (%s)" % path)
            return 2
        hits += [("%s:%d" % (path, n), kinds(row)) for n, row in enumerate(text.splitlines(), 1) if kinds(row)]
    if a.base:
        fork = git(cwd, "merge-base", a.base, "HEAD")
        if not fork:
            print("확인 못 함: `%s` 와 갈라진 커밋을 찾지 못했다" % a.base)
            return 2
        hits += scan_diff(cwd, fork.strip())          # 갈라진 뒤의 커밋 + 아직 커밋하지 않은 변경
        hits += scan_untracked(cwd, [])
    for where, found in hits:
        print("%s — %s" % (where, ", ".join(found)))
    print("비밀 형태 %d곳 (본문 파일 %d개%s. 더해진 줄만 본다. 값은 찍지 않는다)" % (
        len(hits), len(a.body_file), " · 기준 %s" % a.base if a.base else ""))
    return 1 if hits else 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        try:
            sys.exit(cli(sys.argv[1:]))
        except TooBig as exc:
            print("확인 못 함: 검사할 내용이 너무 크다 (%s)" % exc)
            sys.exit(2)
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # 실패하면 승인을 묻는다. 허용으로 떨어지지 않는다.
        respond("ask", "Hook 이 명령을 판단하지 못했다(%s). 사람이 승인한다." % type(exc).__name__)
