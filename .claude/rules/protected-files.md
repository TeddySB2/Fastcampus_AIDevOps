---
paths:
  - ".claude/**"
  - ".mcp.json"
  - "scripts/headless/**"
  - "scripts/mcp/**"
  - "tests/hooks/**"
  - "tests/policy/**"
  - "tests/gate/**"
  - "scripts/gate/**"
  - ".github/CODEOWNERS"
  - ".github/workflows/**"
---

# 보호 장치 파일을 고칠 때

이 파일은 위 경로의 파일을 읽거나 고칠 때만 읽힌다. 권한 · Hook · MCP · Headless 틀 · CI 를 정하는 파일이다. 여기가 약해지면 나머지 규칙이 함께 약해진다(위협 모델 T17).

- `Edit` 도구로만 고친다. Bash 로 쓰면 Hook(`.claude/hooks/protected-write-gate.py`)이 거부한다. 거부되면 돌아가지 않는다.
- Claude 는 자기 권한을 넓히지 않는다: 새 `allow`, `ask` · `deny` 를 빼는 것, Hook 을 빼거나 판정을 줄이는 것, 권한 모드를 여는 것은 하지 않는다. 필요하면 바꿀 줄 · 이유 · 영향을 적어 사람에게 맡긴다. 막거나 좁히는 변경도 작업 스펙 4장에 예외가 있을 때만 PR 로 만든다.
- 같이 고친다(한쪽만 고치면 CI 가 빨개진다):

  | 바꾼 것 | 같이 고칠 것 |
  | --- | --- |
  | `.claude/settings.json` 의 규칙 | 정책표(`docs/security/approval-policy.md`)에 먼저 넣고 `tests/policy/run.sh` 에 기대 판정을 더한다 |
  | Hook(`.claude/hooks/`) | `tests/hooks/run.sh` 에 막을 것과 **막으면 안 되는 것**을 둘 다 넣는다. `scripts/gate/` · `sg-change-gate.py` 는 `tests/gate/run.sh` |
  | 보호 장치 파일의 목록 | `protected-write-gate.py` 의 목록, `.claude/settings.json` 의 `Edit(…)` `ask`, `.github/CODEOWNERS`, 이 파일의 `paths` |
  | 형태 목록(토큰 접두사 등) | `incident-share-gate.py` 한 곳만. `outbound-secret-gate.py` 가 그것을 읽는다 |
  | 어느 층이 무엇을 지키는지 | `docs/security/guardrails.md` 의 표 |

- 고친 뒤 `./tests/hooks/run.sh` · `./tests/policy/run.sh` · `./tests/gate/run.sh` 를 돌리고 명령 · 종료 코드 · 마지막 줄을 보고한다(`/guardrail-check`).
- Hook 은 명령의 글자를 본다. 머리 주석의 "보지 못하는 것" 을 고칠 때 같이 고친다. 못 막는 것을 "막는다" 로 적지 않는다.
- 테스트의 가짜 토큰 · 키 · 카드번호는 조각을 이어 붙여 만든다. 그 형태의 글자를 파일에 그대로 두면 커밋이 막힌다(`outbound-secret-gate.py`).
