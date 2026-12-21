---
name: guardrail-check
description: PR 을 만들기 전에 돌리는 점검. 이 브랜치에서 바뀐 파일을 보고 필요한 테스트(tests/policy · tests/hooks · tests/gate 등)를 돌리고, 나갈 내용(PR 본문 초안 · diff)에 비밀 · 개인정보의 형태가 없는지 본다. 항목마다 실행한 명령 · 종료 코드 · 출력의 마지막 줄을 보고한다. "PR 올리기 전에 점검해줘", "가드레일 점검", PR 을 만들기 직전에 쓴다. 테스트를 고쳐서 통과시키지 않고, 클러스터 · AWS · GitHub 는 바꾸지 않는다.
---

# PR 전 가드레일 점검

PR 을 만들기 **전에** 돌린다. 하는 일은 셋이다: ① 바뀐 파일에 맞는 테스트를 돌린다 ② 나갈 내용에 비밀 형태가 없는지 본다 ③ 증거와 함께 보고한다.

`.claude/rules/guardrails.md` 를 지킨다. 근거: `docs/requirements/guardrails.md` 5-1 ④ (T23).

## 0. 범위를 정한다

- 기준 브랜치는 PR 이 향할 브랜치다. 사람이 말하지 않았으면 배포 브랜치(`.github/workflows/ci.yaml` 의 `push.branches`)로 보고, 보고서 첫 줄에 적는다.
- 바뀐 파일 = 기준과 갈라진 뒤의 커밋 + 아직 커밋하지 않은 변경.

  ```bash
  git diff --name-only "$(git merge-base <기준> HEAD)"; git status --short
  ```

- 지금 브랜치가 배포 브랜치면 멈춘다. 작업 브랜치를 먼저 만든다(Hook 이 push 를 막는다).

## 1. 바뀐 파일에 맞는 검사를 고른다

| 바뀐 경로 | 돌릴 것 |
| --- | --- |
| `.claude/` · `CLAUDE.md` · `.mcp.json` · `scripts/` · `tests/` · `.github/CODEOWNERS` | `./tests/hooks/run.sh` · `./tests/policy/run.sh` · `./tests/gate/run.sh` **셋 다** (CI `guardrails.yaml` 과 같다) |
| `gitops/manifests/observability/` 의 알람 룰 · `tests/alerts/` | `./tests/alerts/run.sh` |
| `gitops/` | YAML 파싱, `helm template`, `kubeconform` (명령은 `gitops/CLAUDE.md`) |
| `infra/` | `terraform fmt -check -recursive infra`, `terraform validate`, `checkov -d infra --config-file infra/.checkov.yaml` |
| `.github/workflows/` | `actionlint` |
| 그 밖 (`docs/` · `specs/` 뿐) | 검사 없음. 보고에 "해당 없음" 으로 적는다 |

- 표에 걸린 검사는 전부 돌린다. 오래 걸린다고 빼지 않는다. 도구가 없어서 못 돌리면 "실행 안 함" 이다.
- 클러스터에 닿는 검사(`tests/smoke.sh` · `tests/signals.sh`)는 이 Skill 이 돌리지 않는다. 필요하면 "실행 안 함 — 사람이 정한다" 로 적는다.

## 2. 검사를 돌린다

검사마다 출력을 임시 파일(세션의 임시 폴더)에 받고, 종료 코드와 마지막 줄을 그대로 남긴다.

```bash
<명령> > <임시 파일> 2>&1; echo "exit=$?"; tail -n 1 <임시 파일>
```

- 실패하면(`exit` 가 0 이 아니다) 실패한 줄(`FAIL`)을 같이 보인다. 고친 뒤에는 **그 검사를 처음부터 다시** 돌리고 새 결과를 적는다. 예전 결과를 옮겨 적지 않는다.
- 테스트의 기대값을 바꿔서 통과시키지 않는다. 기대값을 바꿔야 하면(판정을 일부러 바꾼 PR) 무엇을 왜 바꿨는지 보고에 적는다.

## 3. 나갈 내용의 비밀 형태를 본다

PR 본문 초안을 임시 파일에 쓴 뒤 본다. 이 명령은 이 브랜치에서 **더해진 줄**과 아직 `git add` 하지 않은 새 파일, 본문 초안을 본다.

```bash
.claude/hooks/outbound-secret-gate.py --check --base <기준> --body-file <본문 초안 파일>; echo "exit=$?"
```

| 종료 코드 | 뜻 | 할 일 |
| --- | --- | --- |
| 0 | 형태 없음 | 다음으로 |
| 1 | 형태 있음 (종류와 `파일:줄` 이 찍힌다. 값은 찍히지 않는다) | 그 줄을 열어 값을 지우거나 `[민감 정보 제거]` 로 바꾼다. 테스트의 가짜 값이면 조각을 이어 붙인다. 다시 돌린다 |
| 2 | 확인 못 함 (기준 브랜치 · 본문 파일을 못 찾음 · 너무 큼) | "확인 못 함" 으로 보고한다. 통과로 적지 않는다 |

- 형태가 없는 비밀(그냥 비밀번호 문자열)은 이 검사가 잡지 못한다. diff 에 Secret 값 · 토큰 · state 의 내용이 없는지는 직접 읽어 확인하고 "읽어서 확인함" 으로 따로 적는다.
- 걸린 값을 보고서나 대화에 옮겨 적지 않는다. 종류와 자리만 적는다.

## 4. 보고한다

아래 형식 그대로. **모든 줄에 명령 · 종료 코드 · 마지막 줄이 있어야 한다.** 없는 줄은 "실행 안 함" 이다.

```markdown
## 가드레일 점검 (<YYYY-MM-DD HH:MM KST> · 기준 `<브랜치>` · 커밋 `<짧은 SHA>`)

| 항목 | 실행한 명령 | 종료 코드 | 출력의 마지막 줄 | 판정 |
| --- | --- | --- | --- | --- |
| Hook 테스트 | `./tests/hooks/run.sh` | 0 | `337개 중 0개 실패` | 통과 |
| 정책 테스트 | `./tests/policy/run.sh` | … | … | … |
| 게이트 테스트 | `./tests/gate/run.sh` | … | … | … |
| 비밀 형태 | `.claude/hooks/outbound-secret-gate.py --check --base … --body-file …` | … | … | … |
| actionlint | — | — | — | 실행 안 함 (도구 없음) |

- 바뀐 파일: N개 (`.claude/` k개 · …)
- 해당 없음: …
- 실행 안 함 · 확인 못 함: … (이유)
- 읽어서 확인함: …
```

- 판정은 `통과`(종료 코드 0) · `실패` · `실행 안 함` · `확인 못 함` 넷뿐이다. 종료 코드가 0 이 아닌데 통과로 적지 않는다.
- 커밋 SHA 는 검사를 돌린 시점의 것이다. 그 뒤에 파일을 고쳤으면 다시 돌린다.
- `실패` 가 하나라도 있으면 PR 을 만들지 않는다. `실행 안 함` · `확인 못 함` 이 있으면 PR 본문의 "확인하지 못한 것" 에 그대로 옮긴다.
- 이 보고를 PR 본문의 "검증" 에 붙인다. CI(`guardrails.yaml`)가 같은 세 테스트를 다시 돌린다 — PR 을 만든 뒤 그 결과(체크 이름 · 결과)도 보고한다.

## 하지 않는 것

- 테스트 · Hook · 설정을 고쳐서 점검을 통과시키는 것. 고칠 것이 있으면 무엇인지 보고하고 사람이 정한다.
- Hook 이 거부한 명령을 다른 방법으로 실행하는 것.
- `git push` · `gh pr create` · merge. 점검까지만 한다. PR 은 이 보고를 본 뒤 따로 만든다.
