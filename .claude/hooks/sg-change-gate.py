#!/usr/bin/env python3
# PreToolUse(Bash): 보안 그룹을 AWS CLI 로 직접 바꾸는 명령을 막는다. 대상 대역과 상관없이 차단이다.
# 근거: docs/requirements/approval-gate.md "2-2. 공개 Security Group 변경 차단" 의 2번
#
#   막는 것                                                              판정
#   aws ec2 authorize- · revoke-security-group-ingress · -egress        거부(deny)
#   aws ec2 modify-security-group-rules                                  거부
#   aws ec2 update-security-group-rule-descriptions-ingress · -egress   거부
#   aws ec2 create- · delete-security-group                              거부
#   scripts/gate/tf-apply.sh 실행 (apply 는 사람이 한다)                 거부
#   그 밖의 Bash 명령                                                    이 Hook 은 아무 말도 하지 않는다(규칙대로 간다)
#
# settings.json 의 규칙에는 이 명령들이 없어 승인 한 번이면 지나갔다(defense-by-level.md 6장 X1). 보안 그룹은
# Terraform(infra/) → PR → plan 게이트(scripts/gate/sg-plan-gate.py)로만 바꾼다.
# 명령의 글자를 본다. 그래서 보안 경계가 아니다(그 일을 못 하게 하는 것은 자격 증명이다 — Part 7 3장).
# 이 Hook 이 보지 못하는 것:
#   - 변수 · 별칭 · 스크립트 파일에 숨긴 명령(`$CMD`, `./x.sh` 안의 aws), boto3 등 CLI 가 아닌 길.
#   - 보안 그룹을 인스턴스 · ENI 에 붙였다 떼는 명령(modify-instance-attribute --groups 등), EKS 엔드포인트 대역
#     (aws eks update-cluster-config). 목록 밖의 AWS 쓰기다(정책표 D1).
# 읽지 못한 명령(따옴표가 안 맞는 등)은 글자로 다시 찾고, 그래도 모르면 말하지 않는다. Hook 이 죽으면 승인을 묻는다.
import json
import re
import shlex
import sys

SUBCOMMANDS = {
    "authorize-security-group-ingress", "authorize-security-group-egress",
    "revoke-security-group-ingress", "revoke-security-group-egress",
    "modify-security-group-rules",
    "update-security-group-rule-descriptions-ingress", "update-security-group-rule-descriptions-egress",
    "create-security-group", "delete-security-group",
}
APPLY_SCRIPT = "tf-apply.sh"
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
WRAPPERS = {"env", "command", "exec", "nohup", "time", "timeout", "sudo", "source", "."}
REDIRECTS = {">", ">>", "<", "<<", "<<<", ">&", "&>", "<&", "&>>", ">|", "<>"}
PUBLIC = re.compile(r"(?<![\d.])0\.0\.0\.0/0(?!\d)|(?<![0-9A-Fa-f:])::/0(?!\d)")
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1([^\n]*)\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
SUBST = re.compile(r"\$\((.*)\)|`([^`]*)`", re.S)
RAW = re.compile(r"\baws\b[^\n;&|]*\bec2\b[^\n;&|]*\b(%s)\b" % "|".join(sorted(SUBCOMMANDS, key=len, reverse=True)))


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def base(token):
    return token.rsplit("/", 1)[-1]


def drop_heredocs(cmd):
    """셸로 들어가지 않는 heredoc 의 본문(커밋 메시지 · PR 본문)은 명령이 아니다. 지운다."""
    def repl(m):
        head = cmd[:m.start()].rsplit("\n", 1)[-1]
        last = re.split(r"[;&|(]", head)[-1].split()
        to_shell = bool(last) and base(last[0]) in SHELLS
        return m.group(0) if to_shell else "<<%s%s\n" % (m.group(2), m.group(3))
    return HEREDOC.sub(repl, cmd)


def tokenize(cmd):
    cmd = cmd.replace("\\\n", " ").replace("\n", " ; ")   # 줄 잇기는 붙이고, 줄바꿈은 명령을 가르는 글자로
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""           # `a#b; aws …` 의 뒤를 주석으로 버리지 않는다
    return list(lex)


def is_separator(token):
    """`;` `&&` `|` `(` `)` 와 그것들이 붙은 것(`);`). 리다이렉션은 아니다."""
    return bool(token) and all(c in "();<>|&" for c in token) and token not in REDIRECTS


def is_prefix(token):
    """명령 앞에 올 수 있는 것: 환경 변수 대입 · 셸 · 감싸는 명령 · 옵션 · 숫자(timeout 30)."""
    return (base(token) in SHELLS | WRAPPERS or token.startswith("-") or token.isdigit()
            or re.fullmatch(r"[A-Za-z_]\w*=.*", token) is not None)


def find(cmd, depth=0):
    """(종류, 걸린 글자) 또는 None. 종류: 'sg' · 'apply'."""
    if depth > 4:
        return None
    cmd = drop_heredocs(cmd)
    try:
        tokens = tokenize(cmd)
    except ValueError:
        m = RAW.search(cmd)
        return ("sg", m.group(1)) if m else None
    segment, segments = [], []
    for t in tokens + [";"]:
        if is_separator(t):
            segments.append(segment)
            segment = []
        else:
            segment.append(t)
    for seg in segments:
        for i, t in enumerate(seg):
            if base(t) == "aws":
                rest = seg[i + 1:]
                hit = [x for x in rest if x in SUBCOMMANDS]
                if "ec2" in rest and hit:
                    return ("sg", hit[0])
            if base(t) == APPLY_SCRIPT and all(is_prefix(x) for x in seg[:i]):
                return ("apply", t)    # 실행하는 자리일 때만. `sed -n 1,5p …/tf-apply.sh` · `git add` 는 읽기다
            # 셸에 문자열로 넘긴 명령, 명령 치환 안의 명령
            inner = []
            if i and seg[i - 1] == "-c" and any(base(x) in SHELLS for x in seg[:i]):
                inner.append(t)
            if i and base(seg[0]) == "eval":
                inner.append(t)
            for m in SUBST.finditer(t):
                inner.append(m.group(1) or m.group(2) or "")
            for text in inner:
                got = find(text, depth + 1)
                if got:
                    return got
    return None


def main():
    data = json.load(sys.stdin)
    cmd = (data.get("tool_input") or {}).get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        sys.exit(0)
    got = find(cmd)
    if not got:
        sys.exit(0)
    kind, what = got
    if kind == "apply":
        respond("deny", "apply 는 사람이 터미널에서 한다(`%s`). Claude 는 plan 과 게이트(`scripts/gate/sg-plan-gate.py`)까지만 돌리고, "
                        "실행할 명령 · 예상 영향 · 되돌리는 방법을 적어 사람에게 맡긴다." % what)
    reason = ("보안 그룹을 AWS CLI 로 직접 바꾸는 명령(`aws ec2 %s`)은 대상 대역과 상관없이 막는다. "
              "보안 그룹은 Terraform(infra/) → PR → plan 게이트(scripts/gate/sg-plan-gate.py)로 바꾼다." % what)
    if PUBLIC.search(cmd):
        reason += " 게다가 이 명령에는 인터넷 전체(0.0.0.0/0 또는 ::/0)가 들어 있다 — dev 는 외부 공개를 하지 않는다."
    respond("deny", reason + " 다른 방법(스크립트 · SDK · 콘솔 자동화)으로 돌아가지 않는다.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # 실패하면 승인을 묻는다. 허용으로 떨어지지 않는다.
        respond("ask", "Hook 이 명령을 판단하지 못했다(%s). 사람이 승인한다." % type(exc).__name__)
