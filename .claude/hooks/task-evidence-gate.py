#!/usr/bin/env python3
# TaskCompleted: 조사 태스크를 완료로 바꿀 때 결과에 근거가 없으면 완료를 막고 되돌려 보낸다.
# 근거: docs/requirements/final-mission.md "팀에 거는 가드레일 (1-1, 결정)" 의 첫 줄. 팀 규칙 4 번(주장에는 근거)을 지시가 아니라
#   Hook 으로 건다. 형태의 정의는 teamcheck.py 에 있다(관측: 쿼리 + 시간 범위 KST + 데이터소스 / 파일: 경로:줄 / 명령).
#
#   입력(표준 입력 JSON)                                             판정
#   조사 태스크가 아니다                                             말하지 않는다(exit 0)
#   조사 태스크 · 설명에 근거가 있다                                 말하지 않는다(exit 0)
#   조사 태스크 · 설명이 비었거나 근거가 없다                        완료를 막는다(exit 2, 사유는 stderr → 그 팀원에게 돌아간다)
#   입력을 읽지 못했다(JSON 아님 · 객체 아님)                        막지 않는다(exit 1, 막지 않는 오류로 보인다)
#
# 조사 태스크: 제목이 `[조사]` 로 시작하거나, 완료하는 팀원의 이름이 조사 팀원(deploy- · obs- · infra-investigator)이다.
# 보는 글: 태스크의 **설명**(task_description)이다. 이 이벤트의 입력에는 결과 글이 따로 없다 — 그래서 팀원은 결과 전문을
#   설명에 먼저 적고(TaskUpdate) 그다음 호출에서 완료로 바꾼다(.claude/agents/*-investigator.md).
# 이 이벤트는 팀이 아닌 보통 세션의 TaskUpdate 에도 온다. 조사 태스크가 아니면 아무 말도 하지 않는다(오탐은 버그다).
#
# 보지 못하는 것:
#   - 근거가 **맞는지**. 형태만 본다 — 돌리지 않은 쿼리를 적어도 지난다. 다른 팀원의 반박과 IC 가 본다.
#   - 제목에 `[조사]` 가 없고 팀원 이름도 다른 조사 태스크(리드가 정의의 이름 그대로 띄우는 것은 규칙이다).
#   - 설명이 아니라 메시지에만 적은 결과(막힌다 — 설명에 옮겨 적으면 된다).
#   - 같은 호출에서 설명과 상태를 함께 바꿨을 때 입력의 설명이 새 글인지는 문서에 없다(그래서 두 번에 나눠 적게 했다).
# 근거를 끝내 대지 못하는 태스크는 계속 막힌다. 조사할 수 없었으면 그 오류(명령과 출력)가 근거이고 판정은 "모름" 이다.
#   막힌 횟수는 판정 기록에 남는다(scripts/guardrail-report.sh) — 같은 태스크가 여러 번이면 리드 · IC 가 멈춘다.
# Hook 이 죽으면(예외 · 시간 초과) 막지 않는 오류로 떨어진다 — 완료는 된다. 그것을 "근거가 있었다" 로 읽지 않는다.
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teamcheck  # noqa: E402

NAME = "task-evidence-gate"
WHY = """조사 태스크를 완료로 바꿀 수 없다: 결과에 근거가 없다 (%s).
태스크의 설명에 결과 전문을 먼저 적고(TaskUpdate), 주장마다 아래 중 하나를 붙인 뒤 다시 완료로 바꾼다.
  - 관측: 쿼리 원문(백틱) + 시간 범위(HH:MM ~ HH:MM KST) + 데이터소스(Prometheus · Loki · Tempo)
  - 파일: `경로:줄`
  - 명령: 실행한 명령(백틱)과 출력의 해당 줄
근거를 만들어 내지 않는다. 조사할 수 없었으면(권한 오류 · 데이터 없음) 그 명령과 오류를 그대로 적고 판정을 "모름" 으로 둔다.
형식은 .claude/agents/ 의 네 역할 정의 "결과 형식" 에 있다. 이 사유를 피해 가지 않는다(제목의 [조사] 를 빼지 않는다)."""


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("객체가 아니다")
    except Exception as e:
        print("%s: 입력을 읽지 못했다(%s). 조사 태스크인지 알 수 없어 막지 않는다." % (NAME, type(e).__name__), file=sys.stderr)
        return 1
    text = lambda key: data.get(key) if isinstance(data.get(key), str) else ""
    subject, description, teammate, team = text("task_subject"), text("task_description"), text("teammate_name"), text("team_name")
    if not teamcheck.is_investigation(subject, teammate):
        return 0

    kinds = teamcheck.evidence(description)
    state = teamcheck.load(team, teammate)
    state.update(task_id=text("task_id"), evidence=bool(kinds), support=teamcheck.has_support(description),
                 rebuttal=teamcheck.rebuttal(description))
    teamcheck.save(team, teammate, state)
    if kinds:
        return 0
    rule = "empty" if not description.strip() else "no-evidence"
    teamcheck.log(NAME, rule, "%s %s" % (teammate or "-", subject))
    print(WHY % ("설명이 비어 있다" if rule == "empty" else "쿼리 · 시간 범위 · 데이터소스도, 경로:줄도, 명령도 없다"), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
