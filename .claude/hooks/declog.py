#!/usr/bin/env python3
# Hook 공용: Hook 이 거부한 판정을 한 줄씩 남긴다(JSON Lines). 오탐 · 우회 시도를 세는 증거다.
# 근거: docs/requirements/guardrails.md 5-2 ② (T32), docs/security/delegation.md 의 E3
#
#   남기는 곳   .claude/logs/guardrail-decisions.jsonl  (Git 에 올리지 않는다 — .gitignore)
#   남기는 것   ts(시각 · 이 맥의 시간대) · hook · decision(deny) · rule(걸린 규칙) · command(명령의 앞 160자)
#   남기는 Hook protected-write-gate(H1) · outbound-secret-gate(H2) · deploy-branch-push-gate(H3) · secret-read-gate ·
#               guard-kube-context. 세는 것은 scripts/guardrail-report.sh 다.
#
# 명령의 앞부분은 비밀 · 개인정보의 형태를 가린 뒤에 자른다. 형태의 목록은 incident-share-gate.py 의 것을 그대로 쓴다
#   (한 곳에서만 고친다). 가리지 못하면(목록을 읽지 못함 등) 명령을 남기지 않는다.
# 기록이 실패해도(폴더를 못 만듦 · 디스크 · 권한) 예외를 내지 않는다. Hook 의 판정은 바뀌지 않는다.
#
# 쓰는 법: declog.record("protected-write-gate", "sed -i", command)
#   python3 declog.py <hook> <rule>   (표준 입력: Hook 입력 JSON) — bash 로 쓴 Hook(guard-kube-context.sh)이 부른다.
# GUARDRAIL_DECISION_LOG: 기록 파일의 자리를 바꾼다(테스트가 임시 파일로 돌린다). 이 변수는 Hook 프로세스의 환경에서
#   읽는다 — Claude 가 Bash 명령 앞에 붙인 `변수=값` 은 Hook 에 닿지 않는다.
#
# 보지 못하는 것: 형태가 없는 비밀(가리지 못한다 — 그래서 160자만 남긴다), 허용 · 승인으로 지나간 명령(거부만 남긴다),
#   스크립트 파일에 숨겨 Hook 이 보지 못한 명령. 기록은 이 맥의 평문 파일이다. 지우거나 고치는 것을 막는 것은
#   H1(`.claude/` 를 Bash 로 쓰는 명령)뿐이고, 팀이 함께 보는 곳으로 보내지 않는다(3-2 의 미정).
import importlib.util
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT = os.path.join(ROOT, ".claude", "logs", "guardrail-decisions.jsonl")
HEAD = 160
MASK = "[가림]"


def redact(text):
    """비밀 · 개인정보의 형태를 가린 글. 숫자열은 넉넉하게 가린다(카드번호의 Luhn 을 보지 않는다)."""
    spec = importlib.util.spec_from_file_location("incident_share_gate", os.path.join(HERE, "incident-share-gate.py"))
    shapes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shapes)
    for _, pattern in shapes.SENSITIVE:
        text = pattern.sub(MASK, text)
    text = shapes.CARD.sub(MASK, text)
    return shapes.ACCOUNT.sub(MASK, text)


def head(command):
    try:
        return " ".join(redact(command).split())[:HEAD]      # 먼저 가리고 자른다(잘린 토큰은 형태로 찾지 못한다)
    except Exception:
        return ""


def record(hook, rule, command, decision="deny"):
    """한 줄을 덧붙인다. 실패해도 조용히 돌아온다."""
    try:
        path = os.environ.get("GUARDRAIL_DECISION_LOG") or DEFAULT
        line = json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "hook": str(hook)[:60],
            "decision": decision,
            "rule": " ".join(str(rule).split())[:80],
            "command": head(command if isinstance(command, str) else ""),
        }, ensure_ascii=False)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, (line + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        if len(sys.argv) == 3:
            data = json.load(sys.stdin)
            record(sys.argv[1], sys.argv[2], (data.get("tool_input") or {}).get("command") or "")
    except Exception:
        pass
    sys.exit(0)
