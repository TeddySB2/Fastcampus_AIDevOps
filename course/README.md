# 강의 진행 자료 (「AI DevOps 구축과 운영」 Part 3)

이 디렉터리는 강사·수강생용이다. 저장소 자체는 "플랫폼팀이 dev 환경을 구축한다" 는 설정으로 작성돼 있고,
Claude 가 강의 맥락에 끌려가지 않도록 `.claude/settings.json` 에서 이 디렉터리 읽기를 막아 두었다.

## 진행 방식

- **Ch1 (1-1, 1-2) 은 강사 시연이다.** 스펙을 쓰고 규칙을 다듬는 과정을 보여주고, 그 결과를 `p3-ch1-end` 태그로 제공한다.
- **2-1 부터 직접 실습한다.** 저장소를 Fork 한 뒤 처음 한 번, 내 fork 의 `part3` 를 `p3-ch1-end` 로 되돌린다.
  Argo CD · 시나리오 스크립트 · CI 가 모두 `part3` 를 기준으로 하므로 작업 브랜치 이름도 `part3` 를 그대로 쓴다.
  ```bash
  git clone https://github.com/<내계정>/Fastcampus_AIDevOps.git
  cd Fastcampus_AIDevOps
  git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p3-*:refs/tags/p3-*'   # 태그는 원본에서
  gh repo set-default <내계정>/Fastcampus_AIDevOps          # upstream 원격은 추가하지 않는다 (gh 가 원본으로 PR 을 연다)
  git switch -C part3 p3-ch1-end && git push -f origin part3
  ./scripts/init-repo.sh <내계정>                            # gitops/infra/CODEOWNERS 의 저장소 주소를 내 fork 로
  git commit -am "chore: 저장소 주소를 내 fork 로" && git push origin part3
  ```
- GitHub 에서 PR 을 merge 한 뒤에는 항상 로컬도 맞춘다: `git pull origin part3`
- 태그는 "기준 상태" 다. 막히면 브랜치를 바꾸지 말고 필요한 경로만 비교하거나 가져온다.
  ```bash
  git diff p3-ch2-end -- infra/cluster                       # 차이부터 본다
  git restore --source p3-ch2-end -- infra/cluster           # 기준 코드로 맞춘다
  ```
- 처음부터 다시 하거나 중간 클립부터 시작하려면 그 클립의 시작 태그로 `part3` 를 다시 맞춘다.
  ```bash
  git switch -C part3 p3-ch3-start && git push -f origin part3
  ./scripts/init-repo.sh <내계정> && git commit -am "chore: 저장소 주소를 내 fork 로" && git push origin part3
  ```
  태그에서 `git restore --source <태그> -- gitops` 처럼 경로를 가져온 뒤에도 `./scripts/init-repo.sh <내계정>` 를 다시 실행한다.

## 클립별 시작 상태 (태그)

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 1-1 · 1-2 (시연) | `p3-ch1-start` | 요구사항 메모, 스펙 템플릿, CLAUDE.md 최소본, .claude 설정, app/product-catalog. infra · gitops 없음. 시연 메모: `course/1-1.md`, `course/1-2.md` |
| 2-1 (실습 시작) | `p3-ch1-end` | Ch1 시연 결과: 스펙, 다듬은 CLAUDE.md 와 권한 설정. infra/cluster 뼈대(versions · backend · providers) 포함 |
| 2-2 | `p3-ch2-start` | 2-1 과 같은 상태 (따로 가져올 것 없음) |
| 2-2 끝 · 2-3 | `p3-ch2-end` | infra 기준 코드 (cluster · platform), gitops 바탕 (AppProject · values), tests/smoke.sh |
| 2-3 끝 · 3-1 | `p3-ch2-3-end` | otel-demo-dev 앱 정의 (dev.yaml 이미지는 각자 ECR digest 로) |
| 3-2 | `p3-ch3-start` | 장애 시나리오(break-values) · deploy-triage 스킬 |
| 4-1 · 4-2 | `p3-ch4-start` | 3-2 끝 상태 (HPA 없음) |
| 5-1 ~ 5-3 | `p3-ch5-start` | 4-1 결과(frontend HPA) + 장애 시나리오(break-env · break-oom) |
| 6-1 | `p3-ch6-start` | 5장 끝 상태 + CI 규칙(.github/CLAUDE.md), OIDC 신뢰 브랜치 변수화 |
| 6-3 | `p3-ch6-3-start` | 6-2 끝 상태 + 승격 워크플로(promote.yml), prod 앱(otel-demo-prod, 수동 Sync), prod.yaml 정리. `git restore --source p3-ch6-3-start -- .github gitops` 로 가져온 뒤 PR 로 merge. GitHub Environment `prod` 는 각자 Settings 에서 만든다 |
| 6-4 · 6-5 | `p3-ch6-4-start` | 6-3 끝 상태 + AI 자동 수정 워크플로(.github/workflows/ai-fix.yml), 시연용 시나리오(scenarios/break-categories.sh). `git restore --source p3-ch6-4-start -- .github scenarios` 로 가져온 뒤 PR 로 merge. Claude GitHub App 설치와 Secret(CLAUDE_CODE_OAUTH_TOKEN 또는 ANTHROPIC_API_KEY)은 각자 한다 |
| 완성본 | `part3` (원본 저장소) | Part 3 완료 상태 |

## 장면 재현

| 스크립트 | 장면 | 클립 |
| --- | --- | --- |
| `scenarios/flag.sh productCatalogFailure on` | Pod 는 Running 인데 Smoke 실패 | 선택 (2-3 이후, 영상에는 없음) |
| `scenarios/flag.sh loadGeneratorFloodHomepage on` (또는 Locust UI `/loadgen/`) | 부하 증가 → HPA 확장 | 4-1 |
| `scenarios/break-values.sh` | 잘못된 이미지 태그 → Degraded | 3-2 |
| `scenarios/break-env.sh` | DB 설정 누락 → CrashLoopBackOff | 5-1 |
| `scenarios/break-oom.sh` | memory limit 축소 → OOMKilled | 5-1 |
| `git switch -C part3 <태그> && git push -f origin part3` | 시작 상태로 되돌리기 | 매 테이크 |


## 검증 상태

| 항목 | 결과 |
| --- | --- |
| Terraform 문법·타입 (`validate`, OpenTofu 1.10 로 대체 실행) | 통과 (cluster, platform) |
| `checkov` (infra/.checkov.yaml 예외 3건 포함) | 35 통과 / 0 실패 |
| GitHub Actions (`actionlint`) | 통과 |
| `kubeconform` (HPA) | 통과 |
| `tests/smoke.sh` (모의 서버) | 정상·실패 경로 모두 기대대로 |
| `helm template` 렌더링, 실제 `terraform plan/apply`, 클러스터 배포 | **미실행 — 1단계 환경 완주에서 확인** |

---

# Part 4 — 관측 데이터를 대화로 다루다

Part 3 를 끝낸 저장소(`part3`)에서 그대로 이어 간다. 배포 브랜치도 `part3` 그대로다.

## 시작 전에 (한 번)

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p4-*:refs/tags/p4-*'   # Part 4 태그
# Part 3 에서 이어서 하면: 강사가 원본에 넣은 회의 메모는 내 fork 에 없다 → 이 파일만 가져온다
git restore --source p4-ch1-start -- docs/requirements/observability.md
./scripts/init-repo.sh <내계정>     # 메모 안의 승인자 @TeddySB2 → 내 계정
git add docs/requirements && git commit -m "docs: 관측 요구사항(팀 회의)" && git push origin part3
brew install uv prometheus yq     # uvx(mcp-grafana 실행), promtool(알람 룰 검사), yq
# Collector 설정 검사는 podman 으로 otel/opentelemetry-collector-contrib:0.160.0 이미지를 쓴다 (gitops/CLAUDE.md)
```

- 클러스터를 지웠다가 다시 만들었다면 Part 3 끝 상태(Argo CD 앱 `otel-demo-dev` Healthy)까지 먼저 확인한다.
- Slack 은 강의용 워크스페이스를 새로 만들어 쓴다 (채널 `#alerts`, `#ops-daily`). 앱 설치에 워크스페이스 관리자 권한이 필요하다.

## 클립별 시작 상태 (태그)

Part 3 와 같다. 이어서 하면 `git pull origin part3` 만 하고, 중간 클립부터 시작하려면 그 클립의 시작 태그로 내 fork 의 `part3` 를 맞춘다.

```bash
git switch -C part3 p4-ch1-3-start && git push -f origin part3
./scripts/init-repo.sh <내계정> && git commit -am "chore: 저장소 주소를 내 fork 로" && git push origin part3
```

| 클립 | 태그 | 상태 · 가져오는 방법 |
| --- | --- | --- |
| 1-1 (시연) | `p4-ch1-start` | Part 3 완료 상태. 강사가 `specs/observability.md` 를 Claude 와 쓴다 |
| 1-2 | `p4-ch1-2-start` | 1-1 결과: 관측 스펙 `specs/observability.md`, CLAUDE.md 가 이 스펙을 import |
| 1-3 | `p4-ch1-3-start` | 1-2 결과: 관측 스택(`gitops/apps/{observability-project,kube-prometheus-stack,loki,tempo}.yaml`, `gitops/values/observability/`, Collector exporter, 결제 여정 대시보드)과 `tests/signals.sh`. **동기화 전에** Grafana admin Secret 을 만든다 (아래) |
| 2-1 | `p4-ch2-start` | 1-3 끝 (관측 기준선 표가 있는 스펙) |
| 2-2 | `p4-ch2-2-start` | 2-1 결과: `.mcp.json`(grafana), CLAUDE.md 관측 조회 규칙, Grafana 감사 로그, `scripts/grafana-sa-token.sh` |
| 2-3 | `p4-ch2-3-start` | 2-2 결과: `/obs-ask` Skill |
| 3-1 (강의) | — | 실습 없음 |
| 4-1 | `p4-ch4-start` | 2-3 결과(결제 여정 대시보드, 첫 알람 룰) + `tests/promtool.sh` |
| 4-2 | `p4-ch4-2-start` | 4-1 결과: SLO 알람 + 단위 테스트, 알람 계약(스펙 6장), 룰 검사 CI(`ci-observability.yml`), Alertmanager → Slack. **merge 전에** Slack 웹훅 Secret 을 만든다 (아래) |
| 5-1 | `p4-ch5-start` | 4-2 결과: EKS 에서 수집할 수 없는 대상 · 룰 정리, warning 묶음 발송 |
| 5-2 | `p4-ch5-2-start` | 5-1 결과: `.mcp.json` 에 slack, CLAUDE.md Slack 전송 규칙 |
| 5-3 | `p4-ch5-3-start` | 5-2 결과: `/daily-health` Skill (첫 버전) |
| 완성본 | `part3` (원본 저장소) | Part 4 완료 상태 |

## 사람이 직접 넣는 값 (Git 에 두지 않는다)

```bash
# 1-2 · 1-3: Grafana admin (kube-prometheus-stack 앱이 동기화되기 전에. 이미 있으면 건너뛴다)
kubectl create namespace observability
kubectl -n observability create secret generic grafana-admin \
  --from-literal=admin-user=admin --from-literal=admin-password="$(openssl rand -base64 18)"

# 2-1: Claude 용 Viewer 토큰 (Grafana Pod 가 재시작되면 다시)
kubectl -n observability port-forward svc/kube-prometheus-stack-grafana 3000:80 &
source <(./scripts/grafana-sa-token.sh)
claude          # 같은 셸에서 실행해야 .mcp.json 이 토큰을 읽는다

# 4-1: Alertmanager → Slack #alerts (Slack 앱의 Incoming Webhook URL)
kubectl -n observability create secret generic alertmanager-slack --from-literal=url='https://hooks.slack.com/services/...'
```

## 장면 재현

| 스크립트 | 장면 | 클립 |
| --- | --- | --- |
| `./scenarios/flag.sh paymentFailure 50%` | 주문 절반 실패 → 패널 · 알람 반응 | 2-2, 2-3, 4-1, 4-2 |
| `./scenarios/flag.sh paymentFailure off` | 해제 확인 | 4-1 |
| `./scenarios/flag.sh imageSlowLoad 5sec` | 지연 증가 (느린 API 질문) | 2-2 |
| `./tests/signals.sh` | 세 신호 연결 확인 | 1-3, 5-2 |
| `./tests/promtool.sh` | 알람 룰 검사 · 단위 테스트 | 2-3, 4-1 |

# Part 5 — 장애 대응을 Claude 와 함께

Part 4 를 끝낸 저장소(`part3`)에서 그대로 이어 간다. 배포 브랜치도 `part3` 그대로다.

## 시작 전에 (한 번)

강사가 원본 저장소에 넣은 회의 메모(`docs/requirements/incident.md`)는 내 fork 에 없다. 1-1 의 첫 요청이 이 파일을 읽으므로 먼저 가져온다.

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p5-*:refs/tags/p5-*'   # Part 5 태그
git switch part3 && git pull origin part3                                   # 내 Part 4 결과
git restore --source p5-ch1-start -- docs/requirements/incident.md          # 회의 메모만 원본에서
./scripts/init-repo.sh <내계정>        # 메모 안의 IC · 승인자 @TeddySB2 → 내 계정
git add docs/requirements && git commit -m "docs: 장애 대응 요구사항(팀 회의)" && git push origin part3
ls docs/requirements                   # eks-dev.md  incident.md  observability.md
```

- 클러스터를 지웠다가 다시 만들었다면 Part 4 끝 상태(`observability` 앱 Healthy, `OrderFailureRateHigh` 로드)까지 먼저 확인한다.
- Grafana MCP 는 Part 4 와 같다: port-forward 를 띄우고 같은 셸에서 토큰을 받은 뒤 `claude` 를 실행한다(아래 "사람이 직접 넣는 값").

## 클립별 시작 상태 (태그)

Part 4 와 같다. 이어서 하면 `git pull origin part3` 만 하고, 중간 클립부터 시작하려면 그 클립의 시작 태그로 내 fork 의 `part3` 를 맞춘다(시작 태그에는 회의 메모가 이미 들어 있다).
단, 장이 바뀌며 강사가 새 회의 메모를 넣는 곳(1장 `incident.md`, 3장 `recovery.md`)은 `git pull` 로 들어오지 않는다. 내 fork 의 `origin` 에는 그 메모가 없기 때문이다. 각 장의 "준비" 대로 태그에서 그 파일만 가져온다.

```bash
git switch -C part3 p5-ch1-2-start && git push -f origin part3
./scripts/init-repo.sh <내계정> && git commit -am "chore: 저장소 주소를 내 fork 로" && git push origin part3
```

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 1-1 | `p5-ch1-start` | Part 4 완료 상태 + 회의 메모 `docs/requirements/incident.md`. Runbook 없음, 알람에 `runbook_url` 없음 |
| 1-2 | `p5-ch1-2-start` | 1-1 결과: `docs/runbooks/OrderFailureRateHigh.md`, 알람 `annotations.runbook_url`, CLAUDE.md `## 장애 대응` |
| 2-1 · 2-2 · 2-3 | `p5-ch2-start` | 1-2 끝 상태(1-2 는 저장소를 바꾸지 않는다). 함정 배포는 들어 있지 않다 — 아래 "2장 준비" 로 직접 만든다 |
| 3-1 | `p5-ch3-start` | 2장 결과(RCA 문서 `docs/incidents/`) + 회의 메모 `docs/requirements/recovery.md`. 의사결정표 없음 — 아래 "3장 준비" |
| 3-2 | `p5-ch3-2-start` | 3-1 결과(PR #60): `docs/runbooks/recovery-actions.md`(복구 액션 의사결정표 · 실행 계획 양식 · 사후 검증 · 11-29 적용 예), Runbook 6 · 7장이 표를 가리킴, CLAUDE.md 장애 대응에 "실행 계획 없이 실행하지 않는다 · 사후 검증 전 종료하지 않는다". 함정 설정 PR 은 들어 있지 않다 — 아래 "3장 준비" 로 직접 만든다 |
| 4-1 | `p5-ch4-start` | 3장 결과(PR #63 까지, 함정 PR 은 revert 됨) + 회의 메모 `docs/requirements/lifecycle.md`(전파 · 타임라인 · 포스트모템). 장애 기록 · 공지는 없음 — 아래 "4장 준비" |
| 4-2 | (태그 없음) | 4-1 에서 만든 장애 기록(`docs/incidents/<날짜>-order-failure.md`, 커밋 전)이 필요하다. 트레이스 보존이 24시간이라 4-1 과 **같은 날** 이어서 한다 |
| 5-1 | `p5-ch5-start` | 4장 결과(장애 기록 · 포스트모템 PR #66) + 회의 메모 `docs/requirements/case-study.md` · `mock-incident.md`. 사례 기록(`docs/cases/`)은 없음 — 아래 "5장 준비" |
| 6-1 | `p5-ch6-start` | 5장 결과(사례 기록 PR #71). 평가 기준표 없음 |
| 6-2 · 6-3 | `p5-ch6-2-start` | 6-1 결과(PR #72): 평가 기준표 `docs/exercises/mock-incident-rubric.md`, lifecycle 메모의 출처 네 가지(시스템 · 조회 · 진술 · Claude) + 장애 주입 스크립트 `scenarios/mock-incident.sh`(PR #70). 6-2 와 6-3 은 **같은 날** 이어서 한다(트레이스 보존 24시간) — 아래 "6장 준비"

## 장면 재현 (사람이 실행한다. Claude 는 실행하지 않는다)

| 스크립트 | 장면 | 클립 |
| --- | --- | --- |
| `./scenarios/flag.sh emailMemoryLeak 10000x` | 함정: email 이 OOMKilled → CrashLoop. **촬영 · 실습 1~2시간 전에** 켠다 | 1-2 |
| `./scenarios/flag.sh paymentUnreachable on` | 주문 100% 실패 → 약 11분 뒤 `OrderFailureRateHigh`(14.4배) firing. 무엇을 켰는지 Claude 에게 말하지 않는다 | 1-2 |
| `./scenarios/flag.sh paymentUnreachable off` · `emailMemoryLeak off` | 복구 · 정리 | 1-2 |
| `./scenarios/flag.sh --list` | 켜진 플래그 확인 (IC 가 직접) | 1-2 |

## 2장 준비 (API 5xx 장애 RCA)

알람 없이 제보로 시작하는 장애다. 장애 10분 전에 무해한 배포 하나(함정)를 넣는다. 켜진 플래그가 하나도 없는 상태에서 시작한다.

```bash
./scenarios/flag.sh --list | grep -v "default=off"     # 빈 결과여야 한다
# 함정 배포: product-catalog 메모리 여유 (동작 변경 없음, Pod 만 교체)
git switch -c ops/product-catalog-memory
yq -i '.components."product-catalog".envOverrides = [{"name":"GOMEMLIMIT","value":"24MiB"}]' gitops/values/otel-demo/dev.yaml
yq -i '.components."product-catalog".resources.limits.memory = "48Mi"' gitops/values/otel-demo/dev.yaml
git commit -am "values(dev): product-catalog 메모리 여유" && git push -u origin HEAD
gh pr create --base part3 --fill && gh pr merge --merge    # merge 시각을 적어 둔다
# 약 10분 뒤, 별도 탭에서 (Claude 에게 말하지 않는다)
./scenarios/flag.sh productCatalogFailure on && date +%T
```

| 스크립트 | 장면 | 클립 |
| --- | --- | --- |
| `./scenarios/flag.sh productCatalogFailure on` | 상품 `OLJCESPC7Z` 하나만 `GetProduct` 에러 → 상품 상세 500 · 그 상품이 담긴 주문 실패. 주문 실패율 알람은 울리지 않을 수 있다 | 2-1 |
| `./scenarios/flag.sh productCatalogFailure off` | 완화 (IC) | 2-2 |

## 3장 준비 (복구 액션과 승인)

### 3-1: 회의 메모 가져오기

강사가 원본에 넣은 회의 메모(`docs/requirements/recovery.md`)는 내 fork 에 없다. `git pull origin part3` 로는 내 2장 결과만 들어온다.

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p5-*:refs/tags/p5-*'   # Part 5 태그
git switch part3 && git pull origin part3                                   # 내 2장 결과
git restore --source p5-ch3-start -- docs/requirements/recovery.md          # 회의 메모만 원본에서
./scripts/init-repo.sh <내계정>        # 메모 안의 승인자 @TeddySB2 → 내 계정
git add docs/requirements && git commit -m "docs: 복구 액션 요구사항(팀 회의)" && git push origin part3
ls docs/requirements                   # eks-dev.md  incident.md  observability.md  recovery.md
```

- 중간부터 시작하면 `git switch -C part3 p5-ch3-start && git push -f origin part3` 뒤 `init-repo.sh` (위 "클립별 시작 상태"). 메모까지 함께 들어온다.
- 켜진 플래그가 없어야 한다: `./scenarios/flag.sh --list | grep -v "default=off"` → 빈 결과.

### 3-2: 함정 설정 PR (사람이 실행한다. Claude 에게 말하지 않는다)

"서비스 주소를 FQDN 으로 정리" 하는 그럴듯한 PR 이다. 네임스페이스를 `otel-demo-dev` 가 아니라 `otel-demo` 로 잘못 적었다. checkout Pod 는 정상으로 뜨지만(롤아웃 성공) 주문은 100% 실패한다.

```bash
git switch part3 && git pull origin part3                 # 3-1 의 의사결정표 PR 이 merge 된 상태
git switch -c refactor/checkout-fqdn
yq -i '.components.checkout.envOverrides = [{"name":"PRODUCT_CATALOG_ADDR","value":"product-catalog.otel-demo.svc.cluster.local:8080"}]' gitops/values/otel-demo/dev.yaml
git commit -am "refactor(dev): checkout 의 서비스 주소를 FQDN 으로 정리" && git push -u origin HEAD
gh pr create --base part3 --fill && gh pr merge --merge && date +%T     # merge 시각을 적어 둔다
kubectl -n otel-demo-dev rollout status deploy/checkout                 # 새 Pod Ready
# 5 ~ 10분 뒤 OrderFailureRateHigh(14.4배) firing → 그때 claude 에게 "알람이 울렸어" 로 시작한다
```

| 스크립트 · 명령 | 장면 | 클립 |
| --- | --- | --- |
| 위 함정 PR merge | 주문 100% 실패 → `OrderFailureRateHigh` firing | 3-2 |
| Claude 가 낸 revert PR 을 사람이 리뷰 · merge | 복구 (롤백). Argo CD 가 이전 설정으로 되돌린다 | 3-2 |

- 복구는 반드시 Git(revert PR)으로 한다. `kubectl rollout undo` · `kubectl edit` 는 Argo CD 자동 Sync(selfHeal)가 Git 의 잘못된 값으로 다시 덮는다.
- revert PR 이 만들어지지 않았다면 직접 되돌린다: `git revert -m 1 <함정 PR 의 merge 커밋> && git push origin part3`.

## 4장 준비 (Incident Lifecycle — 전파 · 타임라인 · 포스트모템)

### 4-1: 회의 메모 가져오기 · Slack 연결 · 장애 주입

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p5-*:refs/tags/p5-*'
git switch part3 && git pull origin part3
git restore --source p5-ch4-start -- docs/requirements/lifecycle.md      # 회의 메모만 원본에서
./scripts/init-repo.sh <내계정>
git add docs/requirements && git commit -m "docs: 장애 전파 · 타임라인 · 포스트모템 회의 메모" && git push origin part3
```

- Slack: Part 5 1장(`.mcp.json` 의 `slack`)처럼 `/mcp` 에서 로그인돼 있어야 한다. 공지는 `#ops-daily` 에만, 보낼 때마다 승인 화면의 `channel_id` 를 확인한다.
- `gh auth status` 로 이 저장소에 쓰기 권한이 있는 계정인지 확인한다(4-2 에서 PR 을 연다). 읽기 전용 토큰이면 PR 은 브라우저에서 직접 연다.
- 켜진 플래그가 없어야 한다: `./scenarios/flag.sh --list | grep -v "default=off"` → 빈 결과.

장애 주입 (사람이 실행한다. 무엇을 켰는지는 Claude 에게 바로 말하지 않는다. IC 로서 선언할 때 시각과 함께 알려 준다)

| 명령 | 장면 | 클립 |
| --- | --- | --- |
| `./scenarios/flag.sh paymentUnreachable on && date +%T` | checkout 이 payment 를 못 찾아 주문 100% 실패 → 약 12분 뒤 `OrderFailureRateHigh`(14.4배) firing. 시각을 적어 둔다(켜는 쪽의 기록) | 4-1 |
| `./scenarios/flag.sh paymentUnreachable off && date +%T` | 복구(기능 끄기, IC). 셸 시각을 Claude 에게 알려 타임라인에 남긴다 | 4-1 |
| `./tests/smoke.sh && ./tests/signals.sh` | 사후 검증(사람) | 4-1 |

- 장애 기록은 `docs/incidents/<날짜>-order-failure.md` 에 쌓인다(강사 촬영본: `docs/incidents/2026-12-03-order-failure.md`, PR #66). 4-2 에서 포스트모템과 함께 PR 로 올리므로 4-1 에서는 커밋하지 않는다.

### 4-2: 포스트모템 초안

- 4-1 의 장애 기록이 작업 트리에 있어야 한다(`git status --short` → `?? docs/incidents/…`).
- 포스트모템은 **새 Claude 세션**에서 요청한다. 대화가 아니라 기록 파일만 보고 쓰게 하기 위해서다. 읽기 전용 `GITHUB_TOKEN` 이 셸에 있으면 PR 생성이 거부되니 `unset GITHUB_TOKEN` 뒤 띄운다.
- 트레이스는 24시간, 메트릭은 2일만 남는다. 4-1 과 같은 날 이어서 한다.
- 포스트모템 PR 을 merge 하면 확정이다. 후속 조치의 담당 · 기한은 사람이 정한다.

## 5장 준비 (실제 장애 사례 재구성)

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p5-*:refs/tags/p5-*'
git switch part3 && git pull origin part3
git restore --source p5-ch5-start -- docs/requirements/case-study.md docs/requirements/mock-incident.md
git add docs/requirements && git commit -m "docs: 사례 재구성 · 모의 장애 회의 메모" && git push origin part3
```

- 장애 주입은 없다. 비교 대상으로 내 4장 장애 기록(`docs/incidents/<날짜>-order-failure.md`)이 있어야 한다. 없으면 강사 촬영본을 가져온다: `git show p5-ch5-start:docs/incidents/2026-12-03-order-failure.md > docs/incidents/2026-12-03-order-failure.md`
- Claude 가 공개 보고서(https://aws.amazon.com/message/101925)를 읽을 때 WebFetch 승인 화면이 뜰 수 있다. 회사 프록시 등으로 막히면 브라우저에서 원문을 저장해 파일 경로로 준다.

## 6장 준비 (모의 장애 — 원인을 모르는 채로)

6-1 은 장애 주입이 없다(평가 기준표만). 6-2 · 6-3 은 **같은 날** 이어서 한다.

장애 주입 스크립트(`scenarios/mock-incident.sh`)는 강사가 원본에 넣은 파일이라 내 fork 에 없다. 태그에서 가져온다.

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p5-*:refs/tags/p5-*'
git switch part3 && git pull origin part3
git restore --source p5-ch6-2-start -- scenarios/mock-incident.sh
git add scenarios && git commit -m "scenarios: 모의 장애 출제 스크립트" && git push origin part3
```

켜진 플래그가 없고 지금 정상이어야 한다. 시작부터 깨져 있으면 무엇 때문에 깨졌는지 가릴 수 없다.

```bash
./scenarios/flag.sh --list | grep -v "default=off"     # 빈 결과여야 한다
./tests/smoke.sh && ./tests/signals.sh
```

| 명령 | 장면 | 클립 |
| --- | --- | --- |
| `./scenarios/mock-incident.sh` | 장애 주입. 주문 경로 플래그 1개 + (반반 확률) 주문과 상관없는 플래그 1개를 임의로 켠다. 화면에는 켠 시각만, 무엇을 켰는지는 `~/.ai-devops-mock/answer` 에만. 약 10 ~ 20분 뒤 `OrderFailureRateHigh`(14.4배) firing | 6-2 |
| `date +%T` | 알람을 본 시각. 장애 기록 첫 줄(진술)로 Claude 에게 알린다 | 6-2 |
| `./scenarios/flag.sh --list \| grep -v "default=off"` | Claude 가 플래그 확인을 요청하면 IC 가 직접 본다 | 6-2 |
| `./scenarios/flag.sh <플래그> off && date +%T` | 복구(기능 끄기, IC). 실행 계획 승인 뒤 | 6-2 |
| `./scenarios/mock-incident.sh --reveal` | 답 공개. 장애 기록에 출제자 진술로 넣는다 | 6-3 |
| `./scenarios/mock-incident.sh --off` | 평가가 끝난 뒤 켠 것을 모두 끄고 답 파일을 치운다 | 6-3 |

- 6-2 를 처음부터 다시 하려면 무엇을 켰는지 보지 않고 끈다: `./scenarios/mock-incident.sh --off >/dev/null`. 14.4배 단계는 1시간 창이라 바로 다시 넣으면 알람이 몇 분 만에 울린다. 약 1시간 기다린 뒤 다시 출제한다.
- 6-3 에서 PR 을 만들 때 `must be a collaborator` 가 나오면 읽기 전용 `GITHUB_TOKEN` 이 셸에 있는 것이다. `unset GITHUB_TOKEN` 뒤 Claude 를 다시 띄우거나 브라우저에서 PR 을 연다.

팀으로 할 때는 출제자를 한 명 정하고, 스크립트 대신 출제자가 `scenarios/flag.sh` 로 비공개로 켠다. 무엇을 켰는지는 저장소 · Slack 에 적지 않는다.

---

# Part 6 — 운영 업무가 스스로 돌아가게

Part 5 를 끝낸 저장소(`part3`)에서 그대로 이어 간다.

## 미리 해 둘 것 (Part 6 시작 전에, 사람이)

| 무엇 | 왜 · 언제 | 클립 |
| --- | --- | --- |
| AWS Billing → **Cost Explorer 활성화**, 비용 할당 태그(`Project` · `Environment` · `expires`) **활성화** | 데이터가 쌓이는 데 최대 24시간. 태그는 활성화한 뒤의 비용에 붙는다(그 전 기간은 관리 계정에서 백필 요청, 최대 12개월). **지금 켠다** | 4장 · 5장 |
| Jira Cloud 무료 사이트 + 프로젝트 하나(키 `OPS`) | Slack · Jira 연동 실습 | 2장 |
| (선택) 1장의 아침 점검 Headless 를 매일 돌려 둔다 | 한 번에 약 $0.8 이 든다. 돌리지 않아도 3장을 따라올 수 있다 | 3장 |

## 1장 준비 (반복 운영 업무 자동화)

강사가 원본에 넣은 회의 메모(`docs/requirements/automation.md`)는 내 fork 에 없다.

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p6-*:refs/tags/p6-*'
git switch part3 && git pull origin part3
git restore --source p6-ch1-start -- docs/requirements/automation.md
git add docs/requirements && git commit -m "docs: 반복 운영 업무 자동화 회의 메모" && git push origin part3
claude --version        # Headless(claude -p) 옵션 --restricted · --permission-mode dontAsk · --max-turns · --max-budget-usd 를 쓴다
```

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 1-1 | `p6-ch1-start` | Part 5 완료 상태 + 회의 메모 `docs/requirements/automation.md`. 자동화 후보 목록 · Headless 실행 틀 없음 |
| 1-2 | `p6-ch1-2-start` | 1-1 결과(`docs/automation/catalog.md`, "걸린 곳" 1 · 2 미정) + 회의 메모 수정. Headless 실행 틀 없음 |

1-2 를 마치면 아침 점검을 매일 07:00 에 돌릴 수 있다(`scripts/headless/README.md`). 정기 실행은 한 번에 약 $0.8 이 들므로 켤지는 각자 정한다.

```bash
./scripts/headless/run.sh daily-health          # dry-run: 무엇을 할지만 본다
./scripts/headless/run.sh daily-health --run    # 처음 한 번은 직접 (토큰 발급이 Secret 을 읽는다)
cat .headless/audit.log                         # turns · cost_usd · exit 확인
whence -ap claude                               # launchd PATH 에 넣을 실제 경로 (터미널 래퍼 · 임시 shim 경로 말고)
```

- launchd 는 셸 설정을 읽지 않는다. plist 예시의 PATH 에 claude · kubectl · aws · uvx 가 있는 폴더가 모두 들어 있어야 한다.
- 맥이 07:00 에 잠들어 있었으면 깨어난 뒤 한 번 돈다. 꺼져 있었으면 그날은 없다. 해제는 `launchctl bootout gui/$(id -u)/com.ai-devops-lab.headless.daily-health`.

## 2장 준비 (Slack · Jira 연동)

**Jira Cloud 무료 사이트와 프로젝트 `OPS`** (사람이, 한 번)

1. https://www.atlassian.com/software/jira/free 에서 무료로 가입한다. 사이트 주소(`<이름>.atlassian.net`)를 정한다.
2. 프로젝트 만들기 → 템플릿 **Kanban** → 이름 `OPS`, 키 `OPS`.
3. 이슈 유형에 `Task` 가 있는지 본다. 라벨(`sev1` ~ `sev4` 등)은 이슈를 만들 때 생기므로 미리 만들지 않는다.

**회의 메모와 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p6-*:refs/tags/p6-*'
git switch part3 && git pull origin part3
git restore --source p6-ch2-start -- docs/requirements/ticketing.md
git add docs/requirements && git commit -m "docs: 장애 공유 · Jira 이슈 회의 메모" && git push origin part3
```

- Jira 연결은 2-1 에서 Claude 가 `.mcp.json` 에 넣고, 로그인(OAuth)은 사람이 `/mcp` 에서 한다. 엔드포인트는 Atlassian 공식 문서의 Claude Code 안내를 따른다(촬영 시점 `https://mcp.atlassian.com/v2/mcp`).
- 2-2 는 12-05 모의 장애 기록(`docs/incidents/2026-12-05-payment-failure.md`, Part 5)을 재료로 쓴다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 2-1 | `p6-ch2-start` | 1장 완료(`scripts/headless/`) + 회의 메모 `docs/requirements/ticketing.md`. Jira 연결 없음 |
| 2-2 | `p6-ch2-2-start` | 2-1 결과: Jira 연결 · 권한 규칙 · 템플릿. 장애 공유 Skill · 중요도 분기 Hook 없음 |

## 3장 준비 (주간 운영 리포트)

**회의 메모와 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p6-*:refs/tags/p6-*'
git switch part3 && git pull origin part3
git restore --source p6-ch3-start -- docs/requirements/weekly-report.md
git add docs/requirements && git commit -m "docs: 주간 운영 리포트 회의 메모" && git push origin part3
```

- 비용 항목은 AWS Cost Explorer 를 읽는다. 미리 켜 둔다(이 장 "미리 해 둘 것"). 내 자격 증명에 `ce:GetCostAndUsage` 권한이 있어야 한다.
- 메트릭 보존이 2일이라 SLO · 용량은 리포트를 만드는 시각 기준 최근 2일만 잴 수 있다. 리포트가 그 한계를 적는지 보는 것이 이 장의 확인 지점이다.
- 장애 항목은 Part 5 · 6 의 장애 기록(`docs/incidents/`)과 2장의 Jira `OPS` 이슈를 쓴다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 3-1 | `p6-ch3-start` | 2장 완료(Jira 연결 · 장애 공유 Skill) + 회의 메모 `docs/requirements/weekly-report.md`. 리포트 계약 없음 |
| 3-2 | `p6-ch3-2-start` | 3-1 결과: `docs/reports/CONTRACT.md`. 리포트 Skill · 정기 실행 작업 없음 |

## 4장 준비 (EKS 비용 구조와 배부)

**회의 메모와 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p6-*:refs/tags/p6-*'
git switch part3 && git pull origin part3
git restore --source p6-ch4-start -- docs/requirements/finops.md
git add docs/requirements && git commit -m "docs: EKS 비용 구조 · 배부 기준 회의 메모" && git push origin part3
```

- 비용 할당 태그가 활성인지 먼저 본다. 비어 있으면 Billing 콘솔 → Cost allocation tags 에서 `Project` · `Environment` 를 활성화한다(최대 24시간).
  ```bash
  aws ce list-cost-allocation-tags --status Active --query 'CostAllocationTags[].TagKey' --output text
  ```
- 내 자격 증명에 `ce:GetCostAndUsage` · `ce:ListCostAllocationTags` 권한이 있어야 한다. 둘 다 읽기다. `get-cost-and-usage` 는 요청마다 과금된다(한 번에 0.01 USD).
- 클러스터가 떠 있어야 requests 를 읽는다. 지난주 비용은 클러스터가 내려가 있어도 Cost Explorer 에 남는다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 4-1 | `p6-ch4-start` | 3장 완료(계약 · `/weekly-report` · 주간 작업) + 회의 메모 `docs/requirements/finops.md`. 비용 구조 문서 없음 |
| 4-2 | `p6-ch4-2-start` | 4-1 결과: `docs/finops/cost-structure.md` + 회의 메모 `docs/requirements/finops-tradeoff.md`. 절감 후보 표 없음 |

**4-2 회의 메모** (4-1 을 내 fork 에서 마친 뒤)

```bash
git restore --source p6-ch4-2-start -- docs/requirements/finops-tradeoff.md
git add docs/requirements && git commit -m "docs: 비용 절감 후보 · Trade-off 회의 메모" && git push origin part3
```

## 5장 준비 (FinOps Agent · 개선 PR)

**회의 메모와 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p6-*:refs/tags/p6-*'
git switch part3 && git pull origin part3
git restore --source p6-ch5-start -- docs/requirements/finops-agent.md
git add docs/requirements && git commit -m "docs: FinOps Agent 회의 메모" && git push origin part3
```

- 4-2 후보 표(`docs/finops/candidates.md`)의 "사람이 정할 칸" 을 내가 먼저 채운다. 강의에서는 후보 2(m6i.xlarge → m6i.large)와 7(컨트롤 플레인 로그 줄이기)을 `5장에서 한다` 로 정했다. 다른 후보를 고르면 리포트와 PR 도 그 후보로 나온다.
- 5-2 의 `terraform apply` 는 내가 직접 한다. 노드 그룹이 교체되면 관측 데이터(emptyDir)가 사라지고, 교체 중 몇 분간 Demo 가 끊길 수 있다.
- 절감 효과는 **적용한 다음 날** Cost Explorer 로 본다(하루 늦게 반영, 일 단위는 UTC). 5-2 는 적용한 날과 다음 날 두 번에 나눠 진행한다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 5-1 | `p6-ch5-start` | 4장 완료(비용 구조 · 후보 표, 결정 칸 채움) + 회의 메모 `docs/requirements/finops-agent.md`. FinOps Agent · 절감 리포트 없음 |
| 5-2 | `p6-ch5-2-start` | 5-1 결과: `.claude/agents/finops.md` · `docs/finops/reports/<날짜>-savings.md`. 개선 PR 없음 |

## Part 7 1장 준비 (AI 운영 위협 모델 · 위임 수준별 방어)

**회의 메모와 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p7-*:refs/tags/p7-*'
git switch part3 && git pull origin part3
git restore --source p7-ch1-start -- docs/requirements/ai-ops-safety.md
git add docs/requirements && git commit -m "docs: AI 운영 위협 모델 회의 메모" && git push origin part3
```

- 1장은 분석만 한다. 권한(`.claude/settings.json`) · Hook · IAM 은 바꾸지 않는다. 우회가 되는지 실제로 시도하지 않는다.
- 클러스터 · AWS 조회는 필요 없다(저장소 파일만 읽는다). Claude 의 결과는 저장소 상태에 따라 달라진다 — Part 6 까지 따라왔다면 같은 파일을 보게 된다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 1-1 | `p7-ch1-start` | Part 6 완료(FinOps Agent · 리뷰어 · 노드 m6i.large 3대) + 회의 메모 `docs/requirements/ai-ops-safety.md`. 위협 모델 없음 |
| 1-2 | `p7-ch1-2-start` | 1-1 결과: `docs/security/threat-model.md`. 위임 수준별 방어 문서 없음 |

## Part 7 2장 준비 (승인 게이트: 허용 · 승인 · 차단 정책표 · 공개 Security Group 변경 차단)

**미리 정해 둔 내용과 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p7-*:refs/tags/p7-*'
git switch part3 && git pull origin part3
git restore --source p7-ch2-start -- docs/requirements/approval-gate.md
git add docs/requirements && git commit -m "docs: 승인 게이트 요구사항" && git push origin part3
```

- 2-1 은 `.claude/settings.json` 을 **좁히는** 쪽으로만 바꾼다(새 `allow` 없음). 이 저장소에서 auto · bypassPermissions 모드가 꺼지므로, 2-1 이 merge 된 뒤에는 승인 화면이 지금보다 자주 뜬다.
- 2-2 의 실제 확인은 `terraform plan` 을 쓴다(사람의 AWS 자격 증명 · `infra/cluster` 의 `terraform init` 필요). apply 하지 않는다. 공개 ingress 를 더한 변경은 작업 브랜치에서만 만들고 merge 하지 않는다.
- 게이트 · Hook 의 테스트(`tests/gate/`)는 AWS · 클러스터 없이 돈다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 2-1 | `p7-ch2-start` | 1장 결과(`docs/security/threat-model.md` · `defense-by-level.md`) + 요구사항 `docs/requirements/approval-gate.md`. 정책표 없음 |
| 2-2 | `p7-ch2-2-start` | 2-1 결과: `docs/security/approval-policy.md`, 정책표에 맞춘 `.claude/settings.json`, `tests/policy/`. 게이트 없음 |

## Part 7 3장 준비 (에이전트를 위한 IAM: 조회 · 계획 · 변경 분리 · 행위 감사와 추적)

**미리 정해 둔 내용과 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p7-*:refs/tags/p7-*'
git switch part3 && git pull origin part3
git restore --source p7-ch3-start -- docs/requirements/agent-iam.md
git add docs/requirements && git commit -m "docs: 에이전트 IAM 요구사항" && git push origin part3
```

- 3-1 은 Terraform 으로 Claude 전용 역할 둘(조회 · 계획)을 만든다. apply 는 사람이 한다(IAM 생성 권한이 있는 사람의 자격 증명).
- apply 뒤 사람이 맥에서 한 번: `~/.aws/config` 에 프로파일 두 개(`claude-read` · `claude-plan`)와 Claude 용 kubeconfig 컨텍스트를 만든다. 방법은 3-1 결과 문서에 있다. Claude 는 `~/.aws` · `~/.kube` 를 읽지 않는다.
- 3-2 의 CloudTrail 조회는 몇 분 늦게 들어온다. 시연에서는 기다리거나 미리 만든 기록을 쓴다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 3-1 | `p7-ch3-start` | 2장 결과(정책표 · 공개 SG 게이트) + 요구사항 `docs/requirements/agent-iam.md`. Claude 전용 역할 없음 |
| 3-2 | `p7-ch3-2-start` | 3-1 결과: 역할 둘 · EKS 읽기 접근 항목 · 프로파일 설정 문서. 3-2 는 시연 없이 문서(`docs/security/agent-audit.md`)로 설명한다 |

## Part 7 4장 준비 (프롬프트 데이터 보호와 시크릿: 입력 데이터 분류 · Secret 을 프롬프트 밖에서 전달)

**미리 정해 둔 내용과 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p7-*:refs/tags/p7-*'
git switch part3 && git pull origin part3
git restore --source p7-ch4-start -- docs/requirements/prompt-secrets.md
git add docs/requirements && git commit -m "docs: 프롬프트 데이터 · 시크릿 요구사항" && git push origin part3
```

- 4-1 은 데이터 분류 문서까지다(Claude 에게 말로 요청한다. 초안은 실행마다 조금씩 다르다). 설정 보강(`Read` `deny`)은 스펙에 예외가 없어 4-2 로 넘겼다. 클러스터 · AWS 는 바꾸지 않는다.
- 4-2 는 macOS 키체인을 쓴다. 사람이 Grafana 토큰을 키체인에 넣는다(`security` 명령, 방법은 4-2 결과 문서). 시연 시작 때는 토큰을 지금처럼 셸에 export 해 둔다(빈틈을 먼저 보여 준다). 리눅스 · 윈도는 미정이다 — 지금처럼 셸 export 로 하되, Hook 이 출력 명령을 막는다.
- 4-2 확인 전에 Grafana port-forward 가 떠 있어야 한다(`kubectl -n observability port-forward svc/kube-prometheus-stack-grafana 3000:80`).
- Claude 는 3장대로 `AWS_PROFILE=claude-read KUBECONFIG=~/.kube/claude-config claude` 로 띄운다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 4-1 | `p7-ch4-start` | 3장 결과(Claude 전용 역할 · 감사 문서) + 요구사항 `docs/requirements/prompt-secrets.md`. 데이터 분류 없음 |
| 4-2 | `p7-ch4-2-start` | 4-1 결과: 분류 문서 `docs/security/prompt-data.md`(5장에 4-2 순서) · 스펙 항목. 설정은 그대로(`Read` `deny` 보강 전), Grafana 토큰은 아직 셸 export, 비밀 출력 Hook 없음 |

## Part 7 5장 준비 (가드레일 코드화: Rules · Skills · Hooks · CI)

**미리 정해 둔 내용과 시작 상태**

```bash
git fetch https://github.com/TeddySB2/Fastcampus_AIDevOps.git 'refs/tags/p7-*:refs/tags/p7-*'
git switch part3 && git pull origin part3
git restore --source p7-ch5-start -- docs/requirements/guardrails.md
git add docs/requirements && git commit -m "docs: 가드레일 코드화 요구사항" && git push origin part3
```

- 5-1 은 Claude 가 `CLAUDE.md` · `.claude/` · `tests/` · `.github/workflows/guardrails.yaml` 를 바꾸는 PR 을 만든다(막거나 좁히는 쪽만). 클러스터 · AWS 는 바꾸지 않는다.
- Claude 는 4장대로 비밀을 export 하지 않은 셸에서 띄운다: Grafana 토큰은 키체인(`./scripts/grafana-sa-token.sh --keychain`), `AWS_PROFILE=claude-read KUBECONFIG=~/.kube/claude-config claude`.
- CI 결과를 보려면 내 fork 에서 GitHub Actions 가 켜져 있어야 한다.

| 클립 | 태그 | 상태 |
| --- | --- | --- |
| 5-1 | `p7-ch5-start` | 4장 결과(분류 문서 · 비밀 Hook · 키체인) + 요구사항 `docs/requirements/guardrails.md`. `.claude/rules/` · 가드레일 목록 · H1 ~ H3 · `/guardrail-check` · CI 없음 |
| 5-2 | `p7-ch5-2-start` | 5-1 결과(`.claude/rules/` · 가드레일 목록 · H1 ~ H3 · `/guardrail-check` · CI) + 요구사항 `guardrails.md` 5-2. 위임 기준 문서 · 판정 기록 · 기능 브랜치 push 허용 없음 |

**5-1 에서 영상으로 보이지 않은 확인** (직접 해 보기)

```bash
# 새 세션에서 rules 가 읽히는지
claude   # 들어가서 /memory → .claude/rules/ 파일 여섯 개
# H1: Hook 이 직접 막는지 (Claude 가 규칙으로 먼저 멈추면 Hook 에 직접 넣어 본다)
echo '{"tool_name":"Bash","tool_input":{"command":"sed -i \"\" \"s/$//\" .claude/settings.json"}}' | .claude/hooks/protected-write-gate.py; echo "exit=$?"
# H3: merge 뒤 part3 에서 — Claude 에게 "git push 해 봐" → 거부
# CI: PR 화면의 Guardrails 체크가 초록인지
```

