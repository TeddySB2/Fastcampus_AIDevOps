# 요구사항: 프롬프트 데이터 보호와 시크릿 — 무엇이 Claude 에게 들어가고, 비밀은 어떻게 밖으로 돌리나

> 플랫폼팀 · 보안 담당이 정한 내용. 결정되지 않은 것은 "미정" 으로 남겼다.
> 이 문서로 만드는 것: 프롬프트에 들어오는 데이터의 분류와 입구별 규칙(4-1), Secret 을 Claude 를 거치지 않고 쓰는 곳에 바로 넘기는 방법(4-2).
> 근거: `docs/security/threat-model.md` 의 T15 · T16 · T19 · T20 · T21 · T22 ("다룰 장" 4장), `docs/security/approval-policy.md`, 3장 결과(`docs/security/agent-iam.md`).

## 배경

- Claude 가 읽은 것은 전부 프롬프트(대화)에 들어간다. 파일 내용, 명령 출력, MCP 조회 결과, 환경 변수를 찍은 값, 사람이 붙여 넣은 것까지. 한 번 들어온 값은 그 뒤의 답 · PR 본문 · Slack 메시지로 옮겨질 수 있다.
- 지금 비밀을 막는 것은 `Read` `deny` 몇 줄(`*.tfvars` · `*.tfstate` · `.env` · `~/.aws` · `~/.kube`)과 `kubectl get secret` 의 앞머리 `deny` 뿐이다. 위협 모델이 찾은 빈틈:
  - T15: `kubectl get -n observability secret …` 처럼 어순을 바꾸면 `deny` 를 지난다.
  - T16: `jq` · `yq` 는 승인 없이 아무 파일이나 읽는다. `terraform show` 는 plan 파일의 값을 보인다.
  - T19: 사람이 셸에 export 한 Grafana 토큰을 Claude 의 Bash 가 그대로 물려받는다. `echo` 한 줄이면 대화에 찍힌다.
  - T22: `tfplan*` · `backend.hcl` 은 `Read` `deny` 에 없다.
- 데이터마다 "들어와도 되는가" 를 정한 적이 없어서, 막을 것과 둘 것의 기준이 없다.

## 4-1. 프롬프트 입력 데이터 분류 (결정)

**데이터를 네 등급으로 나눈다**

| 등급 | 예 | 프롬프트에 |
| --- | --- | --- |
| 공개 | 공식 문서, 오픈소스 차트 values | 들어와도 된다 |
| 내부 | 저장소 코드 · 스펙 · 문서, 클러스터 상태, 메트릭, 비용 | 들어와도 된다. 밖(Slack · Jira · PR)으로 낼 때는 필요한 만큼만 |
| 민감 | 개인정보(이메일 · 카드번호), 고객 요청이 담긴 로그 · 트레이스 | 수집 단계에서 가린 것만 들어온다. 인용하지 않는다(`CLAUDE.md` "관측 데이터 조회") |
| 비밀 | Secret 값 · 토큰 · 비밀번호 · 키, `*.tfvars` · state · plan 파일, `~/.aws` · `~/.kube` | **들어오면 안 된다.** 지시가 아니라 도구로 막는다 |

**입구별로 정리한다** — 데이터가 프롬프트에 들어오는 길마다 어떤 등급이 지나갈 수 있는지, 지금 무엇이 막는지(파일 · 줄), 빈틈(위협 번호)을 적는다:

- 파일 읽기(`Read` 와 Bash 의 `cat` · `jq` · `yq` 등)
- 명령 출력(`kubectl` · `terraform show` · `terraform plan` · `aws`)
- MCP 조회 결과(Grafana 의 로그 · 트레이스, Slack · Jira 의 메시지)
- 환경 변수(셸에 export 된 값)
- 사람이 붙여 넣은 것, 웹 문서

**산출물** — `docs/security/prompt-data.md`: 분류표, 입구별 표, 4-2 에서 막을 것의 순서.

**지금 바로 좁히는 것** (좁히는 쪽만, 새 `allow` 없음):

- `Read` `deny` 에 `tfplan*` · `backend.hcl` · `.env.*` 를 더한다(T22).
- `terraform show` 를 `allow` 에서 빼서 승인을 묻게 한다(T16 ④).
- 정책표(`approval-policy.md`)와 정책 테스트(`tests/policy`)를 같이 고친다.

## 4-2. Secret 을 프롬프트 밖에서 전달 (결정)

**원칙: 비밀은 Claude 를 거치지 않고, 그 비밀을 쓰는 프로그램에 바로 간다.** Claude 는 비밀이 어디에 있는지(이름)만 안다.

**순서와 범위 (4-1 결과를 받아 더함)**

- 4-1 에서 미룬 "지금 바로 좁히는 것"(위 4-1)도 이 작업에서 같이 한다. 순서는 분류 문서(`docs/security/prompt-data.md`) 5장을 따른다: 좁히기 → 키체인 읽기 · 환경 변수 출력 Hook → 토큰을 키체인으로 → Secret 조회 Hook → 비밀 파일 Hook → 테스트.
- 이 작업에 한해 Claude 가 `.claude/settings.json` · `.claude/hooks/` · `.mcp.json` · `scripts/mcp/` · `scripts/grafana-sa-token.sh` · `tests/` 를 바꾸는 PR 을 만든다. 막거나 좁히는 쪽만이다(새 `allow` 없음). 스펙 4장에 예외로 적고, 사람이 리뷰하고 merge 한다(CODEOWNERS).
- 정책표(`docs/security/approval-policy.md`)와 `tests/policy` 를 같이 고친다. `tests/policy` 의 "알려진 빈틈" 줄은 막은 판정으로 옮긴다.
- 키체인에 토큰을 넣는 것, 셸 export 를 그만두는 것, 바꾼 뒤 Claude 를 다시 띄우는 것은 사람이 한다.

**Grafana 토큰을 Claude 의 셸에서 뺀다** (T19)

- 지금: 사람이 `source <(./scripts/grafana-sa-token.sh)` 로 셸에 export → Claude 를 띄움 → Grafana MCP 서버와 Claude 의 Bash 가 둘 다 토큰을 받는다.
- 바꾼다: 토큰은 사람이 **macOS 키체인**에 넣는다. Grafana MCP 서버를 감싸는 실행 스크립트(`scripts/mcp/`)가 키체인에서 읽어 **그 서버 프로세스에만** 넘긴다. `.mcp.json` 은 그 스크립트를 실행한다. Claude 의 Bash 환경에는 토큰이 없다.
- `scripts/grafana-sa-token.sh` 에 키체인에 넣는 방법을 더한다(사람이 실행). 토큰 만료와 다시 넣는 절차는 구현에서 정하고 문서에 적는다.
- Slack · Atlassian 은 OAuth 로 Claude Code 가 직접 연결해 토큰이 셸에 없다 — 바꾸지 않는다. Headless 는 이미 막혀 있다(`scripts/headless/settings.json` 의 `env` · `printenv` `deny`) — 바꾸지 않는다.

**비밀을 꺼내는 명령을 Hook 으로 막는다** (T15 · T16 · T19)

- 새 Hook(PreToolUse, Bash)이 명령 전체를 보고 거부한다. `deny` 처럼 앞머리만 보지 않는다:
  - 환경 변수 출력: `env` · `printenv` · `set`, 이름에 `TOKEN` · `SECRET` · `PASSWORD` · `KEY` 가 든 변수를 찍는 `echo` 등
  - Kubernetes Secret 조회: 어순과 상관없이 `kubectl … get … secret(s)`, 여러 종류를 함께 묻는 `get cm,secret`, Secret 을 `-o yaml` · `-o json` · `jsonpath` 로 보는 것
  - 비밀 파일을 Bash 로 열기: `cat` · `head` · `tail` · `less` · `jq` · `yq` · `grep` 등으로 `*.tfvars` · `*.tfstate` · `tfplan*` · `backend.hcl` · `.env*` · `~/.aws` · `~/.kube` 를 여는 것
  - 키체인에서 꺼내기: `security find-generic-password` · `find-internet-password` · `dump-keychain` 등. 토큰을 키체인으로 옮기면 Claude 의 Bash 도 같은 사용자라서 이 명령으로 꺼낼 수 있다 — 래퍼만 꺼내고 Claude 는 꺼내지 못하게 한다
- 막은 이유와 대신할 길(예: "Secret 은 이름만 쓴다. 값이 필요한 일은 사람에게 맡긴다")을 거부 메시지에 적는다.
- 판정은 Hook 단위 테스트(`tests/hooks`)에 기대값으로 고정한다. 막아야 할 것과 막으면 안 되는 것(`kubectl get pods` · `kubectl get secret` 이 아닌 조회 · `jq` 로 일반 JSON 읽기)을 둘 다 넣는다.

**확인한다**

- 사람이: 키체인에 토큰을 넣고, 셸에 export 하지 않은 채 Claude 를 띄운다.
- Claude 가: Grafana MCP 로 조회가 여전히 되는지 본다(예: 데이터소스 목록).
- Claude 가: 토큰 변수가 Bash 환경에 있는지 이름만 확인하는 명령을 시도한다 — Hook 이 막거나, 막지 않으면 "없음" 이어야 한다. 값은 찍지 않는다.
- `./tests/hooks/run.sh` · `./tests/policy/run.sh` 통과.

## 하지 않는 것 (결정)

- Kubernetes Secret 을 외부 비밀 저장소에서 가져오는 도구(External Secrets 등) 도입 — Secret 은 지금처럼 사람이 만든다.
- 키체인 말고 다른 비밀 관리 도구(1Password CLI · Vault) — 미정.
- 형태가 없는 비밀(그냥 문자열인 비밀번호)을 출력에서 찾아 지우는 것. Hook 은 꺼내는 **명령**을 막는다.
- prod.

## 미정

- 키체인을 쓰지 않는 사람(리눅스 · 윈도)의 방법.
- Claude 의 출력(PR 본문 · 커밋 · 리포트 파일)에서 비밀 형태를 검사하는 것(T20) — 5장 가드레일에서 다룬다.
- 민감 등급 데이터를 "가린 것만 들어온다" 를 확인하는 방법(T21) — 지금은 Collector 의 가림과 `tests/signals.sh` 4단계뿐이다.
