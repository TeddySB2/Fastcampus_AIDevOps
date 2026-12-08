#!/usr/bin/env bash
# Hook 단위 테스트: .claude/hooks/incident-share-gate.py 에 가짜 도구 입력을 넣고 판정(allow · ask · deny)을 확인한다.
# Jira · Slack 에 연결하지 않는다. 필요: python3
#   ./tests/hooks/run.sh
# 가짜 토큰 · 카드번호는 조각을 이어 붙여 만든다(이 파일에 그 형태의 글자를 그대로 두지 않는다).
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 - <<'PY'
import copy, json, subprocess, sys

HOOK = ".claude/hooks/incident-share-gate.py"
CREATE = "mcp__atlassian__createJiraIssue"
COMMENT = "mcp__atlassian__addOrEditJiraIssueComment"
SLACK = "mcp__slack__slack_send_message"

BODY = """## 영향
- 상태: 종료
- 상품 이미지가 느리게 뜬다
- 이미지 요청 p95 5.2초 · 시작 2026-12-05 14:10 KST

## 증거
- 쿼리: `histogram_quantile(0.95, sum by (le) (rate(traces_span_metrics_duration_milliseconds_bucket{service_name="image-provider"}[5m])))`
- 시간 범위: 2026-12-05 14:10 ~ 14:40 KST · 데이터소스: Prometheus
- 결과: 5200ms
- trace_id: 4bf92f3577b34da6a3ce929d0e0e4736

## 원인
확인 중

## 담당자
미정   (IC: @TeddySB2)

## 후속 작업
없음

## 장애 기록
docs/incidents/2026-12-05-payment-failure.md
"""

def issue(sev=3, **over):
    d = {
        "cloudId": "11111111-2222-3333-4444-555555555555",
        "projectKey": "OPS",
        "issueType": "Task",
        "summary": "[SEV%d] imageSlowLoad 2026-12-05" % sev,
        "labels": ["sev%d" % sev, "incident-2026-12-05", "symptom-imageSlowLoad"],
        "description": BODY,
    }
    d.update(over)
    return {k: v for k, v in d.items() if v is not ...}

def comment(**over):
    d = {"cloudId": "11111111-2222-3333-4444-555555555555", "issueIdOrKey": "OPS-12",
         "commentBody": "[종료] 2026-12-05 15:02 KST\n- 바뀐 것: 사후 검증 통과\n- 영향: 주문 실패율 0% (5분, Prometheus)\n- 지금 하는 일: 없음"}
    d.update(over)
    return d

def slack(message):
    return {"channel_id": "C0000000000", "message": message}

NOTICE = ("[SEV2][진행 중] 주문 절반이 실패한다\n영향: 주문 실패율 48% (5분, Prometheus) · 시작 14:02 KST\n원인: 확인 중\n"
          "지금 하는 일: payment 조사\n다음 공지: 14:40 KST\nIC: <@U0000000000> · Jira: OPS-12 · 기록: docs/incidents/2026-12-05-payment-failure.md")

# 가짜 민감 값 (조각을 이어 붙인다)
GLSA = "gl" + "sa_" + "A1b2C3d4E5f6G7h8"
XOXB = "xo" + "xb-" + "1234567890-abcdefghij"
ATATT = "ATA" + "TT" + "3xFfGF0abcdefgh"
EMAIL = "someone" + "@" + "example.com"
CARD = "4111" + "-1111-" + "1111-1111"          # Luhn 통과
MASKED = "****-****-****-1111"                   # Collector 가 가린 형태
NOT_CARD = "1234" + "5678" + "9012" + "3456"    # 16자리지만 Luhn 실패
ACCOUNT = "1234" + "5678" + "9012"              # 12자리
ATL_ID = "712020" + ":" + "0a1b2c3d-1111-2222-3333-444455556666"

cases = [
    # (이름, 도구, 입력, 기대 판정)
    ("sev3 템플릿 그대로 → 자동 등록", CREATE, issue(3), "allow"),
    ("sev4 템플릿 그대로 → 자동 등록", CREATE, issue(4), "allow"),
    ("alert- 라벨도 자동 등록", CREATE, issue(3, summary="[SEV3] KubePodCrashLooping 2026-12-05",
        labels=["incident-2026-12-05", "alert-KubePodCrashLooping", "sev3"]), "allow"),
    ("contentFormat markdown 은 자동 등록", CREATE, issue(3, contentFormat="markdown"), "allow"),
    ("마스킹된 카드번호 · Luhn 실패 16자리는 통과", CREATE, issue(3, description=BODY + "\n" + MASKED + " " + NOT_CARD), "allow"),
    ("sev1 → 승인", CREATE, issue(1), "ask"),
    ("sev2 → 승인", CREATE, issue(2), "ask"),
    ("심각도 라벨 없음 → 승인", CREATE, issue(3, labels=["incident-2026-12-05", "symptom-imageSlowLoad"]), "ask"),
    ("심각도 라벨 둘 → 승인", CREATE, issue(3, labels=["sev3", "sev1", "incident-2026-12-05"]), "ask"),
    ("대문자 SEV3 라벨 → 승인 (라벨은 대소문자를 가린다)", CREATE, issue(3, labels=["SEV3", "incident-2026-12-05", "symptom-x"]), "ask"),
    ("labels 없음 → 승인", CREATE, issue(3, labels=...), "ask"),
    ("요약 SEV1 · 라벨 sev3 → 승인", CREATE, issue(3, summary="[SEV1] imageSlowLoad 2026-12-05"), "ask"),
    ("요약 형식 다름 → 승인", CREATE, issue(3, summary="이미지가 느리다"), "ask"),
    ("요약 날짜와 incident 라벨 다름 → 승인", CREATE, issue(3, summary="[SEV3] imageSlowLoad 2026-12-06"), "ask"),
    ("라벨 네 개 → 승인", CREATE, issue(3, labels=["sev3", "incident-2026-12-05", "symptom-x", "extra"]), "ask"),
    ("이슈 유형 Epic → 승인", CREATE, issue(3, issueType="Epic"), "ask"),
    ("본문 형식 html → 승인", CREATE, issue(3, contentFormat="html"), "ask"),
    ("본문 없음 → 승인", CREATE, issue(3, description=...), "ask"),
    ("본문에 템플릿 항목 빠짐 → 승인", CREATE, issue(3, description="## 영향\n느리다"), "ask"),
    ("다른 프로젝트 → 거부", CREATE, issue(3, projectKey="DEV"), "deny"),
    ("소문자 ops → 거부", CREATE, issue(3, projectKey="ops"), "deny"),
    ("projectKey 없음 → 거부", CREATE, issue(3, projectKey=...), "deny"),
    ("다른 프로젝트는 sev1 이어도 거부", CREATE, issue(1, projectKey="DEV"), "deny"),
    ("assignee → 거부", CREATE, issue(3, assignee="someone"), "deny"),
    ("priority → 거부", CREATE, issue(2, priority="Highest"), "deny"),
    ("parent → 거부", CREATE, issue(3, parent="OPS-1"), "deny"),
    ("assignToSprint → 거부", CREATE, issue(3, assignToSprint="active"), "deny"),
    ("additional_fields → 거부", CREATE, issue(3, additional_fields={"project": {"key": "DEV"}}), "deny"),
    ("빈 additional_fields 는 무시", CREATE, issue(3, additional_fields={}), "allow"),
    ("Grafana 토큰 → 거부", CREATE, issue(3, description=BODY + GLSA), "deny"),
    ("Slack 토큰 → 거부", CREATE, issue(3, description=BODY + XOXB), "deny"),
    ("Atlassian 토큰 → 거부", CREATE, issue(1, description=BODY + ATATT), "deny"),
    ("이메일 → 거부", CREATE, issue(3, description=BODY + EMAIL), "deny"),
    ("카드번호 → 거부", CREATE, issue(3, description=BODY + CARD), "deny"),
    ("붙여 쓴 카드번호 → 거부", CREATE, issue(3, description=BODY + CARD.replace("-", "")), "deny"),
    ("AWS 계정 ID → 거부", CREATE, issue(3, description=BODY + "계정 " + ACCOUNT), "deny"),
    ("Atlassian 계정 ID → 거부", CREATE, issue(3, description=BODY + ATL_ID), "deny"),
    ("요약의 민감 정보 → 거부", CREATE, issue(3, summary="[SEV3] " + EMAIL + " 2026-12-05"), "deny"),
    ("본문의 UUID 는 계정 ID · 카드번호로 잡지 않는다", CREATE, issue(3, description=BODY + "11111111-2222-3333-4444-555555555555"), "allow"),
    ("라벨의 민감 정보 → 거부", CREATE, issue(3, labels=["sev3", "incident-2026-12-05", "symptom-" + GLSA]), "deny"),

    ("OPS 댓글 → 승인", COMMENT, comment(), "ask"),
    ("OPS 이슈 URL 댓글 → 승인", COMMENT, comment(issueIdOrKey="https://example.atlassian.net/browse/OPS-12"), "ask"),
    ("다른 프로젝트 댓글 → 거부", COMMENT, comment(issueIdOrKey="DEV-3"), "deny"),
    ("OPS 로 시작하는 다른 프로젝트 → 거부", COMMENT, comment(issueIdOrKey="OPSX-3"), "deny"),
    ("다른 프로젝트 URL → 거부", COMMENT, comment(issueIdOrKey="https://example.atlassian.net/browse/DEV-3?x=OPS-12"), "deny"),
    ("commentId(수정) → 거부", COMMENT, comment(commentId="10001"), "deny"),
    ("댓글의 토큰 → 거부", COMMENT, comment(commentBody="토큰 " + GLSA), "deny"),

    ("Slack 공지 → 승인", SLACK, slack(NOTICE), "ask"),
    ("Slack 초안 → 승인", "mcp__slack__slack_send_message_draft", slack(NOTICE), "ask"),
    ("Slack 예약 → 승인", "mcp__slack__slack_schedule_message", dict(slack(NOTICE), post_at=1796000000), "ask"),
    ("Slack 의 이메일 → 거부", SLACK, slack(NOTICE + "\n" + EMAIL), "deny"),
    ("Slack 의 카드번호 → 거부", SLACK, slack(NOTICE + "\n" + CARD), "deny"),
    ("Slack 의 토큰 → 거부", SLACK, slack(NOTICE + "\n" + XOXB), "deny"),

    ("모르는 도구 → 승인", "mcp__atlassian__somethingNew", {"x": 1}, "ask"),
    ("tool_input 이 객체가 아님 → 승인", CREATE, "not-an-object", "ask"),
]

def run(stdin):
    p = subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr

failed = 0
def check(name, stdin, want, secrets=()):
    global failed
    code, out, err = run(stdin)
    try:
        o = json.loads(out)["hookSpecificOutput"]
        got, reason = o["permissionDecision"], o["permissionDecisionReason"]
        ok = code == 0 and got == want and o["hookEventName"] == "PreToolUse" and not any(s in out + err for s in secrets)
    except Exception as e:
        got, reason, ok = "출력 오류(%s) exit=%d" % (type(e).__name__, code), out + err, False
    print("%s %-6s %s" % ("ok  " if ok else "FAIL", got, name))
    if not ok:
        failed += 1
        print("       기대 %s · 사유: %s" % (want, reason))

SECRETS = (GLSA, XOXB, ATATT, EMAIL, CARD, CARD.replace("-", ""), ACCOUNT, ATL_ID)
for name, tool, ti, want in cases:
    check(name, json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti}), want, SECRETS)

# Hook 이 실패하면 승인을 묻는 쪽으로 떨어진다 (허용으로도 거부로도 가지 않는다)
check("입력이 JSON 이 아님 → 승인", "not json", "ask")
check("빈 입력 → 승인", "", "ask")
check("tool_input 없음 → 승인", json.dumps({"tool_name": CREATE}), "ask")
check("입력이 배열 → 승인", "[]", "ask")

print("\n%d개 중 %d개 실패" % (len(cases) + 4, failed))
sys.exit(1 if failed else 0)
PY
