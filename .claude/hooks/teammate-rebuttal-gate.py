#!/usr/bin/env python3
# TeammateIdle: 조사 팀원이 쉬려고 할 때, 맡은 가설에 "지지 근거" 만 있고 "반증을 찾아본 결과" 가 없으면 계속 일하게 한다.
# 근거: docs/requirements/final-mission.md "팀에 거는 가드레일 (1-1, 결정)" 의 둘째 줄. 장애 대응 규칙의 "반증을 먼저" 를
#   지시가 아니라 Hook 으로 건다. 형태의 정의는 teamcheck.py 에 있다.
#
#   입력(표준 입력 JSON)                                             판정
#   조사 팀원이 아니다(teammate_name)                                말하지 않는다(exit 0)
#   볼 글이 없다 · 결과가 아직 없다(지지 근거 · 판정이 없다)         말하지 않는다 — 답을 기다리며 쉬는 것은 막지 않는다
#   반증을 찾아본 결과가 근거와 함께 있다                            말하지 않는다
#   지지 근거는 있는데 반증 절이 없다 · 비었다 · 근거가 없다         계속 일하게 한다(exit 2, 사유는 stderr → 그 팀원에게)
#   같은 팀원을 이미 세 번 되돌려 보냈다                             보내 준다(exit 0). 판정 기록에 `gave-up` 한 줄
#   입력을 읽지 못했다 · 되돌려 보낸 횟수를 적지 못했다              막지 않는다(exit 1, 막지 않는 오류로 보인다)
#
# 보는 글(둘 중 하나라도 반증이 있으면 지난다):
#   ① task-evidence-gate.py 가 그 팀원의 조사 태스크에서 본 요약(.claude/logs/team-state/ — 글이 아니라 있다 · 없다만)
#   ② transcript_path 의 대화 기록 끝부분에서 어시스턴트가 쓴 글과 TaskUpdate · SendMessage 에 넣은 글
#   이 이벤트의 입력에는 팀원의 마지막 메시지가 없다(팀 · 팀원 이름과 transcript_path 뿐이다).
#
# 보지 못하는 것:
#   - 반증을 **정말** 찾아봤는지. 절이 있고 근거의 형태가 붙어 있으면 지난다. 다른 팀원의 반박과 IC 가 본다.
#   - transcript_path 가 그 팀원의 기록인지 리드의 기록인지(문서에 없다). 리드의 기록이면 다른 팀원의 반증으로 지날 수 있다.
#     기록의 형식(JSON Lines 의 message.content)도 문서로 고정된 것이 아니다 — 읽지 못하면 ① 만으로 본다.
#   - 정의의 이름과 다르게 띄운 팀원(이름에 investigator · 조사 가 없다).
#   - 서브에이전트로 불렸을 때(이 이벤트가 오지 않는다. 그때는 TaskCompleted 도 태스크를 쓸 때만 온다).
# 세 번 뒤에는 보내 준다: 끝내 못 찾는 팀원이 토큰만 쓰며 도는 것을 막는다(비용 상한은 미정). 그때 리드는 그 가설을
#   "반박 전" 으로 IC 에게 올린다(.claude/rules/ai-ops-team.md). 횟수는 팀 · 팀원마다 센다.
# Hook 이 죽으면 막지 않는 오류로 떨어진다 — 팀원은 쉰다.
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teamcheck  # noqa: E402

NAME = "teammate-rebuttal-gate"
LIMIT = 3
TAIL = 2 * 1024 * 1024       # 대화 기록은 끝의 2MiB 만 읽는다
LAST = 40                    # 그 안의 마지막 어시스턴트 차례 수
TOOLS = ("TaskUpdate", "TaskCreate", "SendMessage")
WHY = {
    "missing": "\"반증을 찾아본 결과\" 절이 없다",
    "empty": "\"반증을 찾아본 결과\" 가 비어 있다(없음 · 해당 없음뿐이다)",
    "bare": "\"반증을 찾아본 결과\" 에 근거가 없다",
}
MSG = """아직 쉴 수 없다 (%d/%d): 맡은 가설에 지지 근거만 있고 반증을 찾아본 결과가 없다 — %s.
네 가설이 **틀렸다면 보였을 것**을 찾아본다: 시각이 맞지 않는가, 같은 시각의 다른 변경 · 다른 문제가 있는가, 원래부터 그 값이었는가.
찾아본 것마다 무엇을 봤고 무엇이 나왔는지를 근거(쿼리 + 시간 범위 KST + 데이터소스, 또는 `경로:줄` · 명령과 출력)와 함께
"#### 반증을 찾아본 결과" 아래에 적고, 태스크의 설명과 리드에게 보내는 메시지를 고친다.
반증이 나오지 않았으면 "찾아봤지만 없었다" 를 그 조회와 함께 적는다. 찾아보지 않고 "없음" 이라고 적지 않는다.
조사할 수 없었으면(권한 오류 · 데이터 없음) 그 명령과 오류를 그대로 적는다."""


def transcript_text(path):
    """대화 기록 끝부분에서 어시스턴트가 쓴 글. 읽지 못하면 빈 글."""
    try:
        if not path or not os.path.isfile(path):
            return ""
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - TAIL))
            raw = f.read().decode("utf-8", "replace")
        turns = []
        for line in raw.splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            if not isinstance(row, dict) or row.get("type") != "assistant":
                continue
            content = (row.get("message") or {}).get("content")
            if isinstance(content, str):
                turns.append(content)
                continue
            parts = []
            for item in content if isinstance(content, list) else []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif item.get("type") == "tool_use" and item.get("name") in TOOLS and isinstance(item.get("input"), dict):
                    parts.extend(v for v in item["input"].values() if isinstance(v, str))
            if parts:
                turns.append("\n".join(parts))
        return "\n\n".join(turns[-LAST:])
    except Exception:
        return ""


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("객체가 아니다")
    except Exception as e:
        print("%s: 입력을 읽지 못했다(%s). 막지 않는다." % (NAME, type(e).__name__), file=sys.stderr)
        return 1
    text = lambda key: data.get(key) if isinstance(data.get(key), str) else ""
    teammate, team = text("teammate_name"), text("team_name")
    if not teamcheck.is_investigator(teammate):
        return 0

    state = teamcheck.load(team, teammate)
    said = transcript_text(text("transcript_path"))
    seen = [state.get("rebuttal")] if state.get("support") else []
    if teamcheck.has_support(said):
        seen.append(teamcheck.rebuttal(said))
    if not seen or "ok" in seen:
        return 0
    status = next(s for s in ("bare", "empty", "missing") if s in seen or s == "missing")

    nudges = state.get("nudges", 0) if isinstance(state.get("nudges", 0), int) else 0
    if nudges >= LIMIT:
        if not state.get("gave_up"):
            teamcheck.log(NAME, "gave-up", teammate)
            teamcheck.save(team, teammate, dict(state, gave_up=True))
        return 0
    if not teamcheck.save(team, teammate, dict(state, nudges=nudges + 1)):
        # 횟수를 셀 수 없으면 끝없이 되돌려 보내게 된다. 막지 않고 알린다.
        teamcheck.log(NAME, "state-unwritable", teammate)
        print("%s: 되돌려 보낸 횟수를 적지 못했다(.claude/logs/team-state). 막지 않는다 — 반증 결과는 확인되지 않았다." % NAME,
              file=sys.stderr)
        return 1
    teamcheck.log(NAME, "rebuttal-" + status, teammate)
    print(MSG % (nudges + 1, LIMIT, WHY[status]), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
