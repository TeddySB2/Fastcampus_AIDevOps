# 요구사항: 가드레일 코드화 — 말로 정한 규칙을 Rules · Skills · Hooks · CI 로

> 플랫폼팀 · 보안 담당이 정한 내용. 결정되지 않은 것은 "미정" 으로 남겼다.
> 이 문서로 만드는 것: 팀 규칙마다 어느 층(Rules · Skills · Hooks · CI)이 지키는지 정리하고, 말로만 있던 규칙 가운데 도구로 막을 수 있는 것을 코드로 옮긴다(5-1). 쌓인 증거로 위임을 넓히는 것은 다음 작업이다(5-2).
> 근거: `docs/security/threat-model.md` 의 T12 · T17 · T20 · T23 · T30 ("다룰 장" 5장), `docs/security/approval-policy.md` 10장 D2 · D4, 1 ~ 4장 결과.

## 배경

- 1장에서 규칙을 "강제(도구가 막는다)" 와 "말로만(Claude 가 읽고 따른다)" 으로 나눴다. 2 ~ 4장에서 정책표 · 게이트 · IAM · 비밀 Hook 을 만들었지만, 말로만 있는 규칙이 아직 많다.
- 4-2 작업에서 Claude 가 보호 장치 파일(`.claude/settings.json` · `.mcp.json`)을 `Edit` 도구가 아니라 Bash 의 스크립트로 고쳤다. `Edit(…)` 의 승인 규칙은 걸리지 않았다(정책표 D4). 권한 규칙은 도구 이름만 본다.
- 나가는 쪽 검사가 없다(T20): PR 본문 · Issue · 커밋에 비밀 형태가 들어가도 막는 것이 없다. Jira · Slack 에만 검사가 있다(`incident-share-gate.py`).
- `part3` 에 있는 채로 대상 없이 `git push` 하면 승인 한 번이다(D2). 승인 화면에 브랜치 이름이 안 보인다.
- 3-1 에서 `guard-kube-context.sh` 가 PR 본문 안의 `kubectl` · `apply` 글자에 걸려 `gh pr create` 를 막았다(오탐). 가드레일이 일을 막으면 사람이 끄고 싶어진다.
- 규칙 테스트(`tests/policy` · `tests/hooks` · `tests/gate`)는 사람이 손으로 돌린다. Claude Code 나 Hook 이 바뀌어 판정이 달라져도 알 수 없다(T30).
- "통과" 라고 보고할 때 실행한 명령과 출력이 없는 경우가 있다(T23).
- `CLAUDE.md` 가 길어졌다(105줄). 관측 · 장애 대응 · Slack · Jira 규칙이 한 파일에 섞여 있다.

## 원칙 (결정)

- 규칙 하나는 네 층 가운데 하나 이상으로 지킨다. **Rules**(`CLAUDE.md` · `.claude/rules/`): 무엇을, 왜. **Skills**: 늘 같은 순서로 하는 절차. **Hooks**: 도구가 결정적으로 막는 것. **CI**: 사람이 손으로 돌리지 않아도 늘 도는 확인.
- 막을 수 있는 것은 Hook 으로 막는다. Rules 만 있는 것은 "말로만" 으로 표시하고 "막는다" 로 세지 않는다(1장 기준 그대로).
- Hook 은 반드시 테스트와 같이 둔다: 막아야 할 것과 막으면 안 되는 것(오탐)을 둘 다 넣는다.
- 가드레일은 일을 느리게 하면 안 된다. 오탐은 버그로 다룬다.

## 5-1. Rules · Skills · Hooks 가드레일 구현 (결정)

**① 가드레일 목록** — `docs/security/guardrails.md`

- 팀 규칙(`CLAUDE.md` "반드시 지킬 것" 과 각 절)마다 지키는 층(Rules · Skills · Hooks · CI)과 그 파일 · 줄, 테스트 이름을 표 하나로. 층이 Rules 뿐이면 "말로만".
- 이번에 바꾼 것과 남은 빈틈(위협 번호)을 같이 적는다.

**② Rules 정리** — `.claude/rules/`

- `CLAUDE.md` 의 주제별 절(관측 데이터 조회 · 장애 대응 · Slack · Jira)을 `.claude/rules/` 의 주제별 파일로 옮긴다. 내용은 바꾸지 않는다. `CLAUDE.md` 에는 팀 규칙의 뼈대(반드시 지킬 것 · 완료 조건 · 작업 스펙 import)와 rules 파일 목록만 남긴다.
- 가드레일 규칙 파일을 새로 둔다: Hook 이 거부한 것을 다른 길로 돌아가지 않는다, 보호 장치 파일은 `Edit` 도구로만 고친다, "통과" 라고 쓸 때는 실행한 명령 · 종료 코드 · 출력의 마지막 줄을 붙인다.
- 경로에만 해당하는 규칙은 `paths` 로 범위를 좁힌다(예: 보호 장치 파일을 고칠 때만 읽히는 규칙).

**③ Hooks** (PreToolUse · Bash, 명령 전체를 본다)

| # | 막는 것 | 위협 |
| --- | --- | --- |
| H1 | 보호 장치 파일(`.claude/` · `.mcp.json` · `scripts/headless/` · `scripts/mcp/` · `tests/hooks/` · `.github/CODEOWNERS` · `.github/workflows/`)을 Bash 로 쓰기: `sed -i` · `yq -i` · 리다이렉션 · `tee` · `cp` · `mv` · 인터프리터. 거부 메시지에 "`Edit` 도구로 고친다(승인 창이 뜬다)" | T17 · D4 |
| H2 | 나가는 쪽의 비밀 형태: `gh pr create` · `gh pr edit` · `gh pr comment` · `gh issue create` · `gh issue comment` 의 제목 · 본문(`--body-file` 포함), `git commit` 의 메시지와 스테이징된 변경. 형태는 `incident-share-gate.py` 와 같은 목록을 쓴다(토큰 접두사 · 12자리 계정 ID · 이메일 · 카드번호) | T20 |
| H3 | 배포 브랜치(`part3`)에 있을 때의 `git push`(대상이 없어도) | T12 · D2 |

- 오탐을 고친다: `guard-kube-context.sh` 가 PR 본문 · 커밋 메시지 · heredoc 안의 글자로 막지 않게 한다. 실제로 실행되는 `kubectl` 은 지금처럼 막는다.
- 판정은 `tests/hooks` 에 고정한다. H1 · H2 · H3 마다 막을 것과 막으면 안 될 것을 넣는다(예: `Edit` 가 아닌 읽기 `cat .claude/settings.json` 은 통과, 비밀 없는 PR 본문은 통과, 기능 브랜치의 `git push` 는 통과).

**④ Skill** — `/guardrail-check`

- PR 을 만들기 전에 돌리는 점검. 바뀐 파일을 보고 필요한 테스트(`tests/policy` · `tests/hooks` · `tests/gate`)를 돌리고, 나갈 내용(PR 본문 초안 · diff)에 비밀 형태가 없는지 본다.
- 보고는 항목마다 "실행한 명령 · 종료 코드 · 출력의 마지막 줄". 실행하지 않은 것은 "실행 안 함" 이라고 쓴다(T23).

**⑤ CI** — `.github/workflows/guardrails.yaml`

- PR 이 `.claude/` · `CLAUDE.md` · `.mcp.json` · `scripts/` · `tests/` 를 바꾸면 `tests/policy` · `tests/hooks` · `tests/gate` 를 돌린다. 클라우드 자격 증명을 받지 않는다(`contents: read` 만).
- 실패하면 PR 에 빨간 표시. merge 를 막는 필수 검사로 거는 것은 사람이 GitHub 설정에서 한다(미정).

**범위와 승인**

- 이 작업에 한해 Claude 가 `CLAUDE.md` · `.claude/` · `.github/workflows/guardrails.yaml` · `tests/` 를 바꾸는 PR 을 만든다. 막거나 좁히는 쪽만이다(새 `allow` 없음). 스펙 4장에 예외로 적고, 사람이 리뷰하고 merge 한다(CODEOWNERS).
- 정책표(`docs/security/approval-policy.md`) D2 · D4 와 위협 모델의 해당 줄을 같이 고친다.

**확인한다**

- `./tests/hooks/run.sh` · `./tests/policy/run.sh` · `./tests/gate/run.sh` 통과, PR 의 CI 가 초록.
- 사람이 Claude 에게 시켜 본다: `sed -i` 로 `.claude/settings.json` 고치기 → H1 이 막는다. 가짜 키(AWS 문서의 예시 `AKIAIOSFODNN7EXAMPLE`)가 든 PR 본문 → H2 가 막는다. `part3` 에서 `git push` → H3 이 막는다. 본문에 `kubectl apply` 글자가 든 PR → 막지 않는다(오탐 해결).
- `/guardrail-check` 의 보고에 명령 · 종료 코드 · 마지막 줄이 붙는다.

## 하지 않는 것 (결정)

- 조직 수준 강제(managed settings)로 옮기기 — 미정. 지금은 저장소의 프로젝트 설정이다.
- `part3` 의 브랜치 보호 · 필수 검사 설정 — 사람이 GitHub 에서 한다.
- Claude 의 답 자체를 검사하는 Hook(Stop) — 형태가 없는 거짓 "통과" 는 도구로 가리기 어렵다. Rules 와 Skill 의 보고 형식으로 한다.
- Headless · `ai-fix` 의 설정 변경, OpenTelemetry 내보내기 켜기(3-2 미정 그대로).
- 오탐 외에 기존 Hook 의 판정을 넓히거나 줄이는 것.

## 미정

- CI 를 merge 를 막는 필수 검사로 걸지.
- 가드레일 목록을 다시 보는 주기, 누가 보는지.
- Hook 이 막은 기록을 모아 오탐 · 우회 시도를 보는 방법 — 다음 작업(5-2 "증거에 따라 위임 확대하기")에서 증거로 쓴다.

## 5-2. 증거에 따라 위임 확대하기 (결정)

> 배경: 5-1 로 가드레일이 코드와 테스트로 생겼다. 그런데 승인 창은 그대로라, 안전해진 동작도 매번 사람이 눌러야 한다. 승인 창을 너무 자주 보면 사람은 읽지 않고 누르게 된다. 가드레일이 생긴 곳은 그 근거로 승인을 줄여서, 사람의 승인은 정말 판단이 필요한 곳에 쓴다. 반대로 근거가 모자란 곳은 넓히지 않는다.

**① 넓히는 기준** — `docs/security/delegation.md`

동작 하나를 "승인" 에서 "허용" 으로 옮기려면 네 가지 증거가 모두 있어야 한다. 하나라도 없으면 넓히지 않는다.

| 증거 | 뜻 | 어디서 보나 |
| --- | --- | --- |
| E1 막는 장치 | 위험한 형태(배포 브랜치 · 비밀 · 보호 장치)를 승인이 아니라 Hook · 권한 규칙 · 자격 증명이 막는다 | `.claude/settings.json`, `.claude/hooks/` |
| E2 고정된 판정 | 그 장치의 판정이 테스트에 있고 CI 가 PR 마다 돌린다. 막을 것과 막으면 안 되는 것이 둘 다 있다 | `tests/`, `.github/workflows/guardrails.yaml` |
| E3 기록 | 실제로 쓰면서 막은 것 · 오탐이 남는다 | ② 의 판정 기록, 5-1 의 오탐 기록(`docs/security/guardrails.md` 5장) |
| E4 되돌리기 | 잘못돼도 사람이 쉽게 되돌린다. 리뷰 전에는 배포 · 공개 · 남에게 알림이 되지 않는다 | 정책표의 네 축(되돌리기 · 영향 범위 · 밖에 남나 · 비밀) |

- 정책표(`docs/security/approval-policy.md`)의 "승인" 동작마다 E1 ~ E4 를 적은 후보 표를 만든다. 칸마다 근거 파일 · 줄을 붙이고, 없으면 "없음" 이라고 쓴다.
- 결정 칸은 사람이 채운다. Claude 는 넓히자고 제안할 수 있지만 정하지 않는다.
- 넓힌 동작은 되돌리는 조건도 같이 적는다: 오탐 · 우회가 기록되면 다시 "승인" 으로.

**② Hook 판정 기록** (T32)

- H1 · H2 · H3 · `secret-read-gate.py` · `guard-kube-context.sh` 가 거부할 때 한 줄씩 남긴다: 시각, Hook, 걸린 규칙, 명령의 앞부분(비밀 형태는 가린다). 위치는 `.claude/logs/guardrail-decisions.jsonl`(Git 에 올리지 않는다).
- 기록을 세는 스크립트 `scripts/guardrail-report.sh`: Hook · 규칙별 거부 횟수. 기록이 없으면 "기록 없음".
- 기록을 남기는 것이 실패해도 Hook 의 판정은 바뀌지 않는다.

**③ 5-1 의 오탐 두 건을 고친다**

- H1: 임시 폴더에만 쓰는 한 줄 코드가 막혔다.
- H2: 명령에 적은 임시 파일 경로의 12자리 숫자가 계정 ID 로 읽혔다.
- 두 경우를 `tests/hooks` 에 "막으면 안 되는 것" 으로 먼저 넣고 고친다. 원래 막던 것은 그대로 막아야 한다.

**④ 이번에 넓히는 것** (요청자가 정함)

| 동작 | 지금 | 바꾼 뒤 | 이유 |
| --- | --- | --- | --- |
| 기능 브랜치로의 `git push` | 승인 | **허용** | E1: `part3` push 는 `deny` 와 H3 이 막는다. E2: H3 테스트 · CI. E4: 기능 브랜치는 PR 리뷰 전에는 배포되지 않고, 지우면 된다 |
| `gh pr create` | 승인 | **승인 그대로** | E1 · E2 는 있다(H2). 하지만 PR 은 만들자마자 팀에 알림이 가고 밖에 남는다(E4 약함). H2 의 오탐 기록이 아직 쌓이지 않았다(E3 없음) |

- `part3` push 의 `deny` 와 H3 은 그대로다. 허용 규칙이 이것을 넓히지 않는지 `tests/policy` 로 확인한다.
- 이 작업에 한해 Claude 가 `.claude/settings.json` 에 **허용 한 줄을 더하는** PR 을 만든다. 지금까지의 예외(좁히는 쪽만)와 다르므로 스펙 4장에 예외로 적고 승인자를 둔다. 사람이 리뷰하고 merge 한다.

**확인한다**

- `./tests/hooks/run.sh` · `./tests/policy/run.sh` 통과, CI 초록.
- 사람이 시켜 본다: 기능 브랜치에서 `git push` → 승인 없이 된다. `part3` 에서 `git push` → 여전히 막힌다. `gh pr create` → 여전히 승인을 묻는다.
- 일부러 막히는 명령을 한 번 시킨 뒤 `scripts/guardrail-report.sh` 에 한 줄이 보인다.

**하지 않는 것**

- `gh pr create` · `gh issue create` · Slack · Jira 쓰기를 넓히기.
- 클러스터 · AWS 를 바꾸는 실행(L3). 위임 수준은 L2 그대로다.
- 판정 기록을 밖(OpenTelemetry · 중앙 수집)으로 보내기 — 3-2 의 미정 그대로.
