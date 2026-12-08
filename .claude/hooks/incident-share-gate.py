#!/usr/bin/env python3
# PreToolUse(Jira 이슈 만들기 · 댓글, Slack 보내기): 장애 공유의 중요도 분기와 민감 정보 검사.
# 근거: docs/requirements/ticketing.md "중요도에 따른 등록" · "민감 정보", docs/templates/incident-share.md
#
#   도구                                    거부(deny)                               허용(allow)              그 밖
#   createJiraIssue                         OPS 가 아님 · 민감 정보 ·                sev3 · sev4 이고         승인(ask)
#                                           템플릿이 금지한 필드(assignee 등)        템플릿 형식 그대로
#   addOrEditJiraIssueComment               OPS 이슈가 아님 · commentId(수정) ·      —                        승인(ask)
#                                           민감 정보
#   slack_send_message · _draft · schedule  민감 정보                                —                        승인(ask)
#
# 권한 규칙은 도구 이름만 가린다. 프로젝트 · 심각도 · 본문은 이 Hook 이 본다.
# createJiraIssue 는 settings.json 의 ask 에 두지 않는다(ask 규칙은 Hook 의 allow 보다 우선해서 sev3 · sev4 도 묻게 된다).
# 이 Hook 이 실패하면(예외 · python3 없음 · 입력 오류) 승인을 묻는 쪽으로 떨어진다:
#   예외는 아래에서 ask 로 바꾸고, 실행 자체가 안 되면 규칙에 없는 MCP 도구라 기본 동작(승인)으로 간다.
# 이 Hook 이 볼 수 없는 것: 심각도를 IC 가 확정했는지, 같은 장애의 이슈가 이미 있는지, Slack 채널이 #ops-daily 인지.
#   앞의 둘은 /incident-share 가 지키고, 채널은 승인 화면에서 사람이 확인한다.
import json
import re
import sys

JIRA_CREATE = "mcp__atlassian__createJiraIssue"
JIRA_COMMENT = "mcp__atlassian__addOrEditJiraIssueComment"
SLACK_SEND = (
    "mcp__slack__slack_send_message",
    "mcp__slack__slack_send_message_draft",
    "mcp__slack__slack_schedule_message",
)

PROJECT = "OPS"
ISSUE_TYPE = "Task"
# 템플릿 2장: 사람이 Jira 에서 하는 것. 입력에 있으면 거부한다.
FORBIDDEN_FIELDS = ("assignee", "parent", "priority", "assignToSprint", "additional_fields")
# 템플릿 2장 본문의 제목. 자동 등록은 이 형식일 때만 한다.
SECTIONS = ("## 영향", "## 증거", "## 원인", "## 담당자", "## 후속 작업", "## 장애 기록")

SENSITIVE = (
    ("Grafana 토큰", re.compile(r"glsa_[A-Za-z0-9_]{8,}")),
    ("Slack 토큰", re.compile(r"\bx(?:ox[a-z]|app)-[A-Za-z0-9-]{8,}")),
    ("Atlassian 토큰", re.compile(r"ATATT[A-Za-z0-9_\-=]{8,}")),
    ("GitHub 토큰", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("AWS 액세스 키", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("개인 키", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.")),
    ("Secret 값 대입", re.compile(
        r"(?i)\b(?:password|passwd|pwd|secret[_-]?key|api[_-]?key|access[_-]?token|client[_-]?secret)\b\s*[:=]\s*\S{6,}")),
    ("이메일", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("Atlassian 계정 ID", re.compile(
        r"\b\d{6}:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|(?<![0-9A-Za-z])[0-9a-f]{24}(?![0-9A-Za-z])")),
)
# 숫자만 보는 두 가지는 UUID 를 지운 글에서 찾는다(UUID 의 숫자 조각을 계정 ID · 카드번호로 잘못 잡지 않게).
UUID = re.compile(r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
ACCOUNT = re.compile(r"(?<![0-9A-Za-z.])\d{12}(?![0-9A-Za-z.])")
CARD = re.compile(r"(?<![0-9A-Za-z])\d(?:[ -]?\d){12,18}(?![0-9A-Za-z])")
# 내용이 아니라 대상을 가리키는 필드. 검사하지 않는다.
ID_FIELDS = ("cloudId", "channel_id", "thread_ts", "draft_id")


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": "[incident-share-gate] " + reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def strings(value, path=""):
    """입력의 모든 문자열을 (경로, 값) 으로 낸다."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from strings(v, "%s.%s" % (path, k) if path else str(k))
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            yield from strings(v, "%s[%d]" % (path, i))


def luhn(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def find_sensitive(tool_input):
    """걸린 것의 (종류, 필드) 목록. 값은 돌려주지 않는다(거부 사유에 값을 다시 찍지 않는다)."""
    hits = []
    for path, text in strings(tool_input):
        if path in ID_FIELDS:
            continue
        for kind, pattern in SENSITIVE:
            if pattern.search(text):
                hits.append((kind, path))
        text = UUID.sub(" ", text)
        if ACCOUNT.search(text):
            hits.append(("AWS 계정 ID", path))
        for m in CARD.finditer(text):
            if luhn(re.sub(r"[ -]", "", m.group())):
                hits.append(("카드번호", path))
                break
    return hits


def present(value):
    return value not in (None, "", [], {})


def check_sensitive(tool_input, target):
    hits = find_sensitive(tool_input)
    if hits:
        found = ", ".join(sorted(set("%s(%s)" % h for h in hits)))
        respond("deny", "민감 정보로 보이는 값이 있어 %s 보내지 않는다: %s. "
                        "그 값을 `[민감 정보 제거]` 로 바꾼 뒤 사실 표부터 다시 만든다. 다른 경로로 보내지 않는다." % (target, found))


def gate_create(ti):
    project = ti.get("projectKey")
    if project != PROJECT:
        respond("deny", "프로젝트 `%s` 에는 이슈를 만들지 않는다. `%s` 만 쓴다(CLAUDE.md \"Jira 사용\")." % (project, PROJECT))
    forbidden = [f for f in FORBIDDEN_FIELDS if present(ti.get(f))]
    if forbidden:
        respond("deny", "템플릿이 금지한 필드가 있다: %s. 담당자 · 우선순위 · 상위 이슈 · 스프린트는 사람이 Jira 에서 정한다. "
                        "이 필드를 빼고 다시 호출한다(담당자는 본문에만 적는다)." % ", ".join(forbidden))
    check_sensitive(ti, "Jira 로")

    labels = ti.get("labels")
    summary = ti.get("summary")
    description = ti.get("description")
    if not isinstance(labels, list) or not all(isinstance(x, str) for x in labels) or not isinstance(summary, str):
        respond("ask", "라벨 · 요약의 형식을 읽지 못해 심각도를 판단할 수 없다. 사람이 승인한다.")
    sev = [x for x in labels if re.fullmatch(r"sev[1-4]", x)]
    if len(sev) != 1:
        respond("ask", "심각도 라벨(`sev1` ~ `sev4`)이 하나가 아니다(%d개). 심각도 없음 · 판단 불가는 사람이 승인한다." % len(sev))
    level = sev[0][3]
    if level in "12":
        respond("ask", "SEV%s 장애 이슈다. 팀 전체가 보는 이슈라 사람이 승인한다. 프로젝트 키(`%s`)와 영향 · 원인 표현을 확인한다." % (level, PROJECT))

    # 여기부터 sev3 · sev4. 템플릿 형식 그대로일 때만 승인 없이 등록한다. 하나라도 어긋나면 묻는다.
    why = []
    m = re.fullmatch(r"\[SEV([1-4])\] \S.* (\d{4}-\d{2}-\d{2})", summary)
    if not m:
        why.append("요약이 `[SEV?] <알람 이름 또는 증상> <YYYY-MM-DD>` 형식이 아니다")
    elif m.group(1) != level:
        why.append("요약의 SEV%s 와 라벨 `%s` 가 다르다" % (m.group(1), sev[0]))
    incident = [x for x in labels if re.fullmatch(r"incident-\d{4}-\d{2}-\d{2}", x)]
    kind = [x for x in labels if re.fullmatch(r"(?:alert|symptom)-[A-Za-z0-9_.-]+", x)]
    if len(labels) != 3 or len(incident) != 1 or len(kind) != 1:
        why.append("라벨이 `sev?` · `incident-<날짜>` · `alert-<이름>`(또는 `symptom-`) 세 개가 아니다")
    elif m and incident[0] != "incident-" + m.group(2):
        why.append("요약의 날짜와 라벨 `%s` 가 다르다" % incident[0])
    if ti.get("issueType") != ISSUE_TYPE:
        why.append("이슈 유형이 `%s` 가 아니다" % ISSUE_TYPE)
    if ti.get("contentFormat") not in (None, "markdown"):
        why.append("본문 형식이 markdown 이 아니다")
    if not isinstance(description, str):
        why.append("본문이 없다")
    else:
        missing = [s for s in SECTIONS if not re.search(r"(?m)^%s\s*$" % re.escape(s), description)]
        if missing:
            why.append("본문에 템플릿 항목이 없다: " + ", ".join(missing))
    if why:
        respond("ask", "SEV%s 이지만 템플릿(docs/templates/incident-share.md 2장)과 달라 자동 등록하지 않는다: %s." % (level, "; ".join(why)))
    respond("allow", "SEV%s 기록 이슈 · 프로젝트 `%s` · 템플릿 형식 · 민감 정보 없음 → 승인 없이 등록한다"
                     "(docs/requirements/ticketing.md \"중요도에 따른 등록\")." % (level, PROJECT))


def gate_comment(ti):
    key = ti.get("issueIdOrKey")
    key = key if isinstance(key, str) else ""
    if not (re.fullmatch(r"%s-\d+" % PROJECT, key) or re.search(r"/browse/%s-\d+(?:[/?#]|$)" % PROJECT, key)):
        respond("deny", "`%s` 프로젝트의 이슈가 아니다(%s). 다른 프로젝트에는 댓글을 달지 않는다." % (PROJECT, key or "이슈 키 없음"))
    if present(ti.get("commentId")):
        respond("deny", "`commentId` 가 있으면 기존 댓글을 고친다. 댓글은 새로 다는 것만 한다. `commentId` 를 빼고 다시 호출한다.")
    check_sensitive(ti, "Jira 로")
    respond("ask", "Jira 댓글은 매번 사람이 승인한다. 이슈 키(%s)와 전문을 확인한다." % key)


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name")
    ti = data.get("tool_input")
    if not isinstance(ti, dict):
        respond("ask", "도구 입력을 읽지 못했다. 사람이 승인한다.")
    if tool == JIRA_CREATE:
        gate_create(ti)
    elif tool == JIRA_COMMENT:
        gate_comment(ti)
    elif tool in SLACK_SEND:
        check_sensitive(ti, "Slack 으로")
        respond("ask", "Slack 보내기는 심각도와 상관없이 매번 사람이 승인한다. `channel_id` 가 `#ops-daily` 인지 확인한다.")
    else:
        respond("ask", "이 Hook 이 모르는 도구(%s)다. 사람이 승인한다." % tool)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # 실패하면 승인을 묻는다. 허용으로도 거부로도 떨어지지 않는다.
        respond("ask", "Hook 이 입력을 판단하지 못했다(%s). 사람이 승인한다." % type(exc).__name__)
