# Headless 실행 틀 (`scripts/headless/`)

사람 없이 정해진 시각에 Claude(`claude -p`)로 **L1(조회 · 보고)** 작업을 돌리는 틀이다.
근거: `docs/requirements/automation.md` "Headless 실행의 가드레일", `docs/automation/catalog.md` 6장 1 · 2, `specs/observability.md` 3장 · 4장 (6-2).
지금 돌리는 작업은 아침 점검(`daily-health`, 분류표 A1) 하나다.

```
./scripts/headless/run.sh daily-health                 # dry-run (기본). 무엇을 할지만 보인다
./scripts/headless/run.sh daily-health --run           # 실제 실행
./scripts/headless/run.sh daily-health --run --force   # 오늘 결과가 있어도 다시 돌려 같은 파일을 덮어쓴다
```

## 종료 코드

| 코드 | 뜻 | 그때 볼 것 |
| --- | --- | --- |
| 0 | 정상 (dry-run 포함) | — |
| 10 | 확인 필요 이상 (`확인 필요` · `즉시 대응`) | 결과 파일의 "오늘 볼 것" · "사람이 보낼 것" |
| 20 | 사전 확인 실패 (Claude 를 부르지 않았다) | 감사 로그의 `reason` — context · AWS 자격 증명 · port-forward · 토큰 |
| 30 | 실행 실패 (시간 · 턴 · 비용 초과, 조회 실패, 판정 줄 없음, Claude 오류, 중단) | `<날짜>.failed.log` |
| 64 | 사용법 오류 | — |
| 75 | 이미 돌고 있음 (잠금) | — |

같은 날 다시 돌려 건너뛴 경우에는 이미 있는 결과의 판정대로 0 또는 10 을 낸다.

## 무엇을 누가 하는가

| 단계 | 누가 | 내용 |
| --- | --- | --- |
| 잠금 · 멱등 | 틀(셸) | `mkdir` 잠금. 오늘 결과 파일이 있으면 건너뛴다 |
| 사전 확인 | 틀 | `kubectl config current-context` 에 `ai-devops-lab-dev`, `kubectl get ns observability` |
| port-forward | 틀 | Grafana 를 전용 포트(기본 13000)로 열고 끝나면 닫는다. 사람이 쓰는 3000 은 건드리지 않는다 |
| 토큰 | 틀 | `scripts/grafana-sa-token.sh` (Viewer, 만료 = 시간 제한 + 5분). 변수로만 두고 파일 · 로그에 남기지 않는다 (스펙 4장 예외) |
| 조회 · 판정 · 보고 | Claude | Skill `/daily-health` 0 ~ 9 · 11 단계. Slack · Issue(10 단계)는 하지 않고 문안만 "사람이 보낼 것" 에 적는다 |
| 결과 파일 · 감사 로그 · 알림 | 틀 | Claude 에게는 파일 쓰기 도구가 없다 |
| Slack 보내기 · Issue 만들기 | **사람** | 결과 파일의 문안을 보고 대화형 `/daily-health` 또는 손으로 |

## Claude 에게 허용한 것

`--restricted` 로 사용자 · 프로젝트 설정(`.claude/settings.json` 의 넓은 allow)을 읽지 않고 아래만 준다.

- Bash: `kubectl get applications.argoproj.io -n argocd …` 한 형태. `hooks/only-argocd-apps.sh` 가 이 밖의 Bash 를 모두 막는다
  (allow 목록만으로는 `echo` · `cat` 같은 읽기 전용 명령이 자동으로 통과하기 때문이다).
- Grafana MCP(`mcp.json`, `--disable-write`, datasource · prometheus 만): `query_prometheus`, `list_prometheus_metric_names`, `list_prometheus_label_names`, `list_prometheus_label_values`, `list_datasources`
- 그 밖의 도구는 `--permission-mode dontAsk` 로 거절된다. 파일 읽기 · 쓰기, `git`, `gh`, Slack 은 없다.
- `--restricted` 에서는 `CLAUDE.md` 와 Skill 이 로드되지 않는다. 그래서 틀이 `CLAUDE.md` · `SKILL.md` · `specs/observability.md` 전문을 프롬프트에 붙인다(`jobs/daily-health.sh` 의 `JOB_PROMPT_FILES`). 판정 기준은 여전히 `SKILL.md` 한 곳에 있다.

## 가드레일 (메모의 여덟 가지)

| 가드레일 | 어떻게 |
| --- | --- |
| Dry-run 기본 | `--run` 이 없으면 명령 · 도구 · 출력 위치만 보이고 아무것도 만들지 않는다 |
| 권한 최소 | 위 "Claude 에게 허용한 것" |
| 멱등 | 결과는 `<날짜>.md` 하나. 있으면 건너뛰고, `--force` 는 같은 파일을 원자적으로 바꾼다 |
| 동시 실행 방지 | 잠금 디렉터리. 죽은 실행의 잠금은 PID 로 확인해 회수한다 |
| 시간 · 비용 제한 | 600초(틀의 감시자) · 40턴(`--max-turns`) · $2(`--max-budget-usd`). 시도마다 적용한다 |
| 재시도 | 한 번만: port-forward 가 안 뜸, Claude 연결 오류, 판정 `조회 실패`. 한도 초과 · 판정 줄 없음 · 토큰 발급 실패 · 사전 확인 실패는 재시도하지 않는다 |
| 감사 로그 | `audit.log` 에 실행마다 `event=start` · `event=end` 한 줄씩 (시각, 허용 도구, 한도, 결과, 종료 코드, 턴 · 비용, 결과 파일) |
| 멈추고 알린다 | 판정이 정상이 아니거나 실패하면 맥 알림. 실패한 실행은 결과 파일을 만들지 않는다 |

## 출력 (`.headless/`, Git 에 올리지 않는다)

```
.headless/
  audit.log                        감사 로그
  daily-health/2026-12-06.md       결과 (마지막 줄 HEADLESS_VERDICT)
  daily-health/2026-12-06.failed.log   실패 기록 (성공하면 지워진다)
  locks/                           잠금
  launchd.log                      launchd 가 받은 틀의 stderr
```

위치는 `HEADLESS_OUT` 으로 바꾼다. 보관 기간은 미정이라 틀은 아무것도 지우지 않는다(`automation.md` 미정).

## launchd 등록 (사람이 한다)

```
sed -e "s|__REPO__|$PWD|g" -e "s|__HOME__|$HOME|g" -e "s|__AWS_PROFILE__|<프로파일>|g" \
  scripts/headless/launchd/com.ai-devops-lab.headless.daily-health.plist.example \
  > ~/Library/LaunchAgents/com.ai-devops-lab.headless.daily-health.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.ai-devops-lab.headless.daily-health.plist
launchctl kickstart gui/$(id -u)/com.ai-devops-lab.headless.daily-health     # 지금 한 번 돌려 본다
launchctl bootout   gui/$(id -u)/com.ai-devops-lab.headless.daily-health     # 해제
```

- 매일 07:00 (맥의 현지 시각). 잠들어 있었으면 깨어난 뒤에 돈다.
- launchd 는 셸 프로파일을 읽지 않는다. `claude` 가 plist 의 `PATH` 에 있는지, AWS 자격 증명이 그 시각에 유효한지 확인한다. 만료됐으면 종료 코드 20 과 알림으로 끝난다.

## 알려진 한계

- 토큰은 Claude 프로세스의 환경 변수에 있다(Grafana MCP 서버에 넘기려면 필요하다). Claude 가 읽지 못하게 하는 것은 위 Hook 이다. 토큰은 Viewer 이고 15분 뒤 만료된다.
- 실행마다 Grafana 에 토큰이 하나 생긴다. 만료된 토큰은 Grafana Pod 가 재시작할 때까지 목록에 남는다.
- 8 단계의 kubectl 조회는 `otel-demo-prod` Application 의 상태도 읽는다(Skill 과 같다. 읽기 전용).
- 시간 제한은 시도마다 건다. 재시도가 있으면 전체는 최대 두 배다.
- 틀의 검증은 가짜 `claude` · `kubectl` 로 했다(잠금 · 멱등 · 시간 초과 · 재시도 · 종료 코드). 실제 `--run` 은 Secret 을 읽으므로 사람이 처음 한 번 돌려 확인한다.
