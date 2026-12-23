#!/usr/bin/env python3
# Hook 공용: AI 운영 팀의 조사 결과에서 "근거" 와 "반증을 찾아본 결과" 의 **형태**를 찾는다.
# 근거: docs/requirements/final-mission.md "팀에 거는 가드레일 (1-1, 결정)"
# 쓰는 곳: task-evidence-gate.py (TaskCompleted) · teammate-rebuttal-gate.py (TeammateIdle)
#
#   근거로 세는 것 (셋 중 하나)
#     관측   쿼리(백틱 안에 `(` 나 `{` 가 든 글) + 시간 범위(HH:MM 과 KST) + 데이터소스(Prometheus · Loki · Tempo) 가 모두
#     파일   `경로.확장자:줄` (gitops/values/otel-demo/dev.yaml:42)
#     명령   백틱 안의 명령(git · kubectl · terraform · helm · gh · argocd · aws · checkov · kubeconform · yq · jq 로 시작)
#   반증으로 세는 것
#     "반증" 이 든 제목 줄(#, 굵은 글씨, 또는 `:` 로 끝나는 줄) 아래의 본문이 빈 말이 아니고 위의 근거가 붙어 있다.
#     "없음" · "해당 없음" · `<채울 곳>` 만 있으면 비어 있는 것이다.
#
# 형태만 본다. 그 쿼리를 정말 돌렸는지, 숫자가 맞는지, 반증을 성실히 찾아봤는지는 보지 못한다(형식만 맞춘 글은 지난다).
#   그것을 보는 것은 다른 팀원의 반박과 IC 다. 그래서 이 Hook 은 "근거 없는 결론을 완료로 두지 않는다" 까지다.
#
# 상태: TaskCompleted 가 본 결과의 요약(근거 · 지지 · 반증이 있었나 — 글은 남기지 않는다)과 TeammateIdle 이 되돌려 보낸
#   횟수를 .claude/logs/team-state/<팀>/<팀원>.json 에 둔다(Git 에 올리지 않는다). AI_OPS_TEAM_STATE 로 자리를 바꾼다(테스트).
#   상태를 읽거나 쓰지 못해도 예외를 내지 않는다.
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_STATE = os.path.join(ROOT, ".claude", "logs", "team-state")

INVESTIGATORS = ("deploy-investigator", "obs-investigator", "infra-investigator")
TASK_MARK = "[조사]"

CODE = re.compile(r"`([^`\n]{3,})`|```[^\n]*\n(.*?)```", re.S)
COMMANDS = ("git", "kubectl", "terraform", "helm", "gh", "argocd", "aws", "checkov", "kubeconform", "yq", "jq")
COMMAND = re.compile(r"^\s*(?:[A-Z_][A-Z0-9_]*=\S+\s+)*(%s)\s+\S" % "|".join(COMMANDS))
FILE_LINE = re.compile(r"(?<![\w/.-])[\w./-]*\w\.(?:ya?ml|tf|hcl|md|json|sh|py|go|tpl|txt|toml|proto):\d+(?!\d*:\d)")
CLOCK = re.compile(r"(?<!\d)([01]?\d|2[0-3]):[0-5]\d(?!\d)")
SOURCE = re.compile(r"prometheus|loki|tempo", re.I)
HEADING = re.compile(r"^\s{0,3}(#{1,6}\s+.*|\*\*[^*\n]+\*\*:?\s*|[^\n`|]{1,60}:\s*)$")
REBUT = "반증"
SUPPORT = re.compile(r"지지\s*근거|^\s*판정\s*:", re.M)
FILLER = re.compile(r"<[^<>\n]*>|없음|해당\s*없음|n/a|todo|tbd|모름|확인\s*필요", re.I)


def is_investigator(name):
    name = (name or "").lower()
    return any(n in name for n in INVESTIGATORS) or "investigator" in name or "조사" in name


def is_investigation(subject, teammate):
    return (subject or "").lstrip().startswith(TASK_MARK) or is_investigator(teammate)


def code_spans(text):
    return [(a or b or "").strip() for a, b in CODE.findall(text or "")]


def evidence(text):
    """근거의 종류들. 비어 있으면 근거가 없다."""
    text = text or ""
    spans = code_spans(text)
    kinds = []
    query = any(("(" in s or "{" in s) and len(s) >= 8 and not COMMAND.match(s) for s in spans)
    if query and CLOCK.search(text) and "KST" in text and SOURCE.search(text):
        kinds.append("관측")
    if FILE_LINE.search(text):
        kinds.append("파일")
    if any(COMMAND.match(line) for s in spans for line in s.splitlines()):
        kinds.append("명령")
    return kinds


def has_support(text):
    return bool(SUPPORT.search(text or ""))


def rebuttal(text):
    """ok(근거와 함께 있다) · missing(절이 없다) · empty(빈 말뿐이다) · bare(근거가 없다)"""
    lines = (text or "").splitlines()
    best = "missing"
    for i, line in enumerate(lines):
        if REBUT not in line or not HEADING.match(line):
            continue
        body = []
        for nxt in lines[i + 1:]:
            if HEADING.match(nxt) and (nxt.lstrip().startswith("#") or nxt.lstrip().startswith("**")):
                break
            body.append(nxt)
        section = "\n".join(body)
        said = re.sub(r"[\s\-*·|:.,()—]+", "", FILLER.sub("", CODE.sub("", section)))
        if len(said) < 12:
            status = "empty"
        elif not evidence(section):
            status = "bare"
        else:
            return "ok"
        if best == "missing" or status == "bare":
            best = status
    return best


# ── 상태 ────────────────────────────────────────────────────────────────
def _slot(team, teammate):
    clean = lambda s: re.sub(r"[^\w.-]", "_", str(s or "none"))[:80] or "none"
    base = os.environ.get("AI_OPS_TEAM_STATE") or DEFAULT_STATE
    return os.path.join(base, clean(team), clean(teammate) + ".json")


def load(team, teammate):
    try:
        with open(_slot(team, teammate), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save(team, teammate, data):
    try:
        path = _slot(team, teammate)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = "%s.%d.tmp" % (path, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def log(hook, rule, text):
    """판정 기록(declog.py)에 한 줄. 실패해도 조용히 돌아온다."""
    try:
        sys.path.insert(0, HERE)
        import declog
        declog.record(hook, rule, text, decision="block")
    except Exception:
        pass
