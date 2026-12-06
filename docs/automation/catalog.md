# 자동화 후보 목록과 위험도 분류 (dev)

> 지금 사람이 반복하는 운영 업무를 모아 `docs/requirements/automation.md` 의 기준으로 분류한 표다.
> 대상: `otel-demo-dev` 와 이 저장소의 운영 절차. 사람과 Claude 가 같은 표를 본다. 고칠 때는 PR 로 한다.
> 작성: 2026-12-06 · Claude (저장소 문서만 읽었다. 클러스터 · Grafana · Slack 은 조회하지 않았다. GitHub Issue 목록만 `gh issue list` 로 봤다).
> 업무는 저장소에 절차 · 스크립트 · 기록이 있는 것만 넣었다. 빈도는 저장소에 근거가 있을 때만 적고, 없으면 "가정" 이다.
> 이 표는 분류다. 권한(`.claude/settings.json`) · Skill · 팀 규칙은 바꾸지 않는다.

## 0. 읽는 법

### 위임 수준 (`docs/requirements/automation.md` "위임 수준" 그대로)

| 수준 | 뜻 |
| --- | --- |
| L0 | 사람만 한다 |
| L1 | Claude 가 조회 · 보고만 한다 |
| L2 | Claude 가 변경 초안(PR · 문안)을 만들고 사람이 리뷰 · merge · 발송한다 |
| L3 | 사람이 승인하면 실행까지 한다 (지금 없음) |
| L4 | 정해진 조건이면 사람 없이 실행한다 (지금 없음) |

### 다섯 기준과 표의 값

| 기준 | 표의 값 |
| --- | --- |
| 빈도 | 매일 · 매주 · 가끔 · 일이 있을 때(PR · 배포 · 장애마다) |
| 판단 | 기준표(정해진 표 · exit code 로 가른다) · 맥락(사람의 판단이 필요하다) |
| 영향 (잘못되면) | 없음 · 팀 · 사용자 |
| 되돌리기 | 없음(되돌릴 것이 없다) · 쉬움 · 어려움 |
| 검증 | 쉬움(쿼리 원문 · 테스트 · PR diff 로 확인) · 어려움 |

### 위험도 (구현에서 정한 값 — 승인자가 PR 에서 확인한다)

회의 메모에는 다섯 기준과 "하나라도 높음 · 어려움이면 위임 수준을 올리지 않는다" 만 있고, 위험도 등급의 이름은 없다. 아래 세 등급은 이 표에서 정했다.
빈도는 위험이 아니라 자동화 이득으로 읽고, 나머지 네 기준으로 위험도를 매겼다.

| 위험도 | 조건 | 상한 | 정기 실행(Headless) |
| --- | --- | --- | --- |
| 낮음 | 조회만 한다. 판단은 기준표, 영향 없음, 되돌릴 것 없음, 검증 쉬움 | L1 | 할 수 있다 |
| 중간 | 저장소 · Slack · GitHub 에 무언가를 남긴다, 또는 맥락 판단이 든다. 사람이 보기 전에는 효과가 없다 | L2 | 하지 않는다 (대화형에서만, 매번 승인) |
| 높음 | 클러스터 · AWS · prod 를 바꾼다, Secret 을 읽는다, 또는 결정(선언 · 승인 · 종료) 그 자체다 | L0 | 하지 않는다 |

"상한" 은 지금 올릴 수 있는 가장 높은 수준이다. 이번 결정은 L3 · L4 를 하지 않으므로(메모 "하지 않는 것") 상한은 L2 를 넘지 않는다.

## 1. 정기 점검 · 조회

| # | 업무 | 빈도 | 판단 | 영향 | 되돌리기 | 검증 | 위험도 | 지금 | 상한 | 근거 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | 아침 점검 조회 · 판정 · 보고 (`/daily-health` 0 ~ 9 · 11 단계) | 매일 | 기준표 (Skill 9 단계) | 없음 | 없음 | 쉬움 — "아침 점검" 대시보드와 같은 쿼리, 보고에 쿼리 원문 | **낮음** | L1 (사람이 매일 열고 같은 문장을 친다) | L1 · **정기 실행 첫 대상** | `automation.md:9` · `:36`, `.claude/skills/daily-health/SKILL.md:136-155` |
| A2 | 아침 점검 `즉시 대응` → Slack `#ops-daily` 멘션 | 판정이 나올 때 (가끔) | 기준표 (주문 B4 뿐) | 팀 — 틀린 멘션이 사람을 부른다 | 어려움 — 보낸 알림은 거두지 못한다 | 쉬움 — 보내기 전 전문을 보인다 | **중간** | L2 (매번 승인, `ask`) | L2. Headless 에서는 보내지 않고 파일로 남긴다 | `SKILL.md:161-176`, `.claude/settings.json:51`, `automation.md:44` |
| A3 | 아침 점검 `확인 필요` → GitHub Issue (같은 제목이 열려 있으면 만들지 않는다) | 판정이 나올 때 | 기준표 (제목 형식 · 중복 조회) | 팀 — 중복 · 틀린 Issue | 쉬움 — 사람이 닫는다 | 쉬움 | **중간** | L2 (매번 승인, `ask`) | L2. Headless 에서는 만들지 않고 파일로 남긴다 | `SKILL.md:178-212`, `.claude/settings.json:50`, `automation.md:55` |
| A4 | 운영 질문에 답하기 (`/obs-ask`) | 질문이 있을 때 (빈도는 가정) | 맥락 — 질문마다 다르다 | 없음 | 없음 | 쉬움 — 쿼리 원문 · 시간 범위 · 데이터소스 | **낮음** | L1 | L1. 질문이 있어야 하므로 정기 실행 대상이 아니다 | `.claude/skills/obs-ask/SKILL.md:8-12` |
| A5 | 열려 있는 `[daily-health]` Issue 를 보고 닫기 | 가끔 | 맥락 | 팀 | 쉬움 | 쉬움 | **중간** | L0 (Claude 는 닫기 · 수정 · 댓글을 하지 않는다) | L0 | `specs/observability.md` 4장 GitHub Issue, `SKILL.md:210` |

## 2. 실행 전 준비 (사람이 세션마다 반복한다)

| # | 업무 | 빈도 | 판단 | 영향 | 되돌리기 | 검증 | 위험도 | 지금 | 상한 | 근거 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | 실행 전 확인: AWS 계정 · 리전 · kubectl context | 세션마다 | 기준표 (기대값과 대조). 계정 ID 대조는 사람 | 없음 | 없음 | 쉬움 | **낮음** | L0 · L1 섞임 (context 는 Skill 이 출력, 계정 ID 는 사람이 대조) | L1 (계정 ID 대조는 L0 로 남는다 — 기대값이 저장소에 없다) | `specs/eks-demo.md:26`, `.claude/skills/deploy-triage/SKILL.md:12` |
| B2 | port-forward 열기 (Grafana 3000, 검증용 Prometheus · Tempo · Loki, frontend-proxy 8080) | 세션마다 | 기준표 | 없음 (맥의 로컬 프로세스) | 쉬움 — 프로세스를 끝낸다 | 쉬움 | **낮음** | L0 (사람이 연다). 정기 실행에서는 실행 틀(셸)이 전용 포트로 열고 닫는다 | 대화형은 그대로. 정기 실행은 틀이 한다 — 6장 1 | `tests/signals.sh:6-10`, `tests/smoke.sh` 머리말, `scripts/grafana-sa-token.sh:3` |
| B3 | Grafana Viewer 토큰 발급 (`scripts/grafana-sa-token.sh`) | 8시간마다, 그리고 Grafana Pod 가 재시작할 때마다 | 기준표 | 팀 — admin 비밀번호를 다룬다 | 쉬움 — 토큰은 만료된다 | 쉬움 (역할이 Viewer 가 아니면 멈춘다) | **높음** — Secret 을 읽고 Grafana 에 서비스 계정을 만든다 | L0. 정기 실행에서는 실행 틀(셸)이 발급한다 (스펙 4장 예외) | L0 — Claude 는 하지 않는다 (팀 규칙 6). 틀의 발급은 6장 1 | `scripts/grafana-sa-token.sh:5-7` · `:12` · `:14-15` · `:27` |

## 3. 변경 · 배포

| # | 업무 | 빈도 | 판단 | 영향 | 되돌리기 | 검증 | 위험도 | 지금 | 상한 | 근거 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | PR 전 검증: `terraform fmt/validate` · `checkov` · `helm template` · `kubeconform` · `tests/alerts/run.sh` | PR 마다 | 기준표 (exit code) | 없음 | 없음 | 쉬움 | **낮음** | 일부만 자동 (파일을 고칠 때 Hook 이 YAML 파싱 · kubeconform · `terraform validate`). 나머지는 사람 · Claude 가 손으로 | 스크립트 · CI 의 일이다. Claude 에게 맡길 판단이 없다 | `.claude/hooks/post-edit-validate.sh:10-37`, `gitops/CLAUDE.md:11-33`, `CLAUDE.md` 완료 조건 |
| C2 | product-catalog 테스트 → 빌드 → 스캔 → ECR push → dev 배포 PR 생성 | `app/product-catalog` 가 바뀔 때 | 기준표 | 없음 (PR 까지만. 클러스터에 배포하지 않는다) | 쉬움 — PR 을 닫는다 | 쉬움 | **낮음** | 이미 사람 없이 돈다 (GitHub Actions) | 그대로 | `.github/workflows/ci.yaml:121-207` |
| C3 | 배포 PR 리뷰 · merge | 배포마다 | 맥락 | 사용자 (dev 는 merge 되면 자동 Sync) | 쉬움 — revert PR | 쉬움 | **높음** — 결정이다 | L0 (`gh pr merge` 는 `deny`) | L0 | `.claude/settings.json:101`, `gitops/CLAUDE.md:3` |
| C4 | merge 뒤 확인: Argo CD `Synced` · `Healthy`, Pod digest 대조, `tests/smoke.sh` | 배포마다 | 기준표 (PR 본문의 체크리스트) | 없음 | 없음 | 쉬움 | **낮음** | L0 · L1 섞임 (사람이 체크리스트를 친다) | L1. `tests/smoke.sh` 는 port-forward(B2)가 있어야 돈다 | `.github/workflows/ci.yaml:202-205`, `.claude/settings.json:34` |
| C5 | PR 의 CI 실패 분석 · 수정 PR (`ai-fix`) | CI 가 실패할 때 | 맥락 (원인 가설) | 팀 — 틀린 수정 PR | 쉬움 — PR 을 닫는다 | 쉬움 — `go test`, 범위 밖 변경은 PR 을 만들지 않는다 | **중간** | L2 · 이미 Headless (GitHub Actions. push · PR 은 Claude 가 아니라 워크플로의 셸 단계가 한다) | 그대로 | `.github/workflows/ai-fix.yml:4-9` · `:102-104` · `:135-141` |
| C6 | 배포 직후 장애 조사 (`/deploy-triage`) | 가끔 | 맥락 | 없음 | 없음 | 쉬움 — 명령 · 출력 인용 | **낮음** | L1 | L1 | `.claude/skills/deploy-triage/SKILL.md` |
| C7 | prod 승격: 워크플로 실행 → Environment 승인 → PR merge → Argo CD Diff · Sync → smoke | 가끔 | 맥락 | 사용자 (prod) | 쉬움 — revert PR, 다시 Sync | 쉬움 | **높음** — prod | L0 (PR 생성만 워크플로) | L0. prod 는 정기 실행 대상이 아니다 | `.github/workflows/promote.yml:21` · `:68-72`, `automation.md:56` |
| C8 | `terraform plan` 요약 | infra PR 마다 | 기준표 (요약 형식 5항목) | 없음 | 없음 | 쉬움 | **낮음** | L1 | L1 | `infra/CLAUDE.md:11-17`, `.claude/settings.json:8` |
| C9 | `terraform apply` · `destroy`, 쓰지 않는 시간에 내리기, 7일(`expires`) 안 정리와 잔여 리소스 확인 | 최대 7일마다 | 맥락 | 사용자 · 비용 | 어려움 | 쉬움 (잔여 0 확인 명령) | **높음** | L0 (`deny`) | L0. 잔여 리소스 조회만 떼면 L1 후보다 | `specs/eks-demo.md:48` · `:52` · `:63`, `.claude/settings.json:80-81` |

## 4. 장애 대응 (알람이 울릴 때 — 저장소 기록은 11-29 · 12-03 · 12-05 세 건)

| # | 업무 | 판단 | 영향 | 되돌리기 | 검증 | 위험도 | 지금 | 상한 | 근거 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D1 | 첫 보고(5분)와 10분마다 갱신 | 기준표(Runbook 순서 · 심각도 표) + 맥락(원인 후보 · 반증) | 없음 (조회만. 틀린 보고는 결정 전에 IC 가 근거 · 반증 칸으로 거른다) | 없음 (새 보고로 정정) | 쉬움 — 쿼리 원문, 반증 칸 | **낮음** (조회만) | L1 | L1. 알람이 시작점이라 정기 실행이 아니다 | `docs/runbooks/OrderFailureRateHigh.md:15` · `:254-282` |
| D2 | 타임라인 · 장애 기록 쌓기 (보고 · 공지 · 실행 계획의 본문 포함) | 기준표 (양식 · 출처 네 가지) | 팀 | 쉬움 — 덧붙이기만, PR 리뷰 | 쉬움 | **중간** | L2 (작업 트리에 쌓고 종료 뒤 PR) | L2 | `docs/requirements/lifecycle.md:42-55` |
| D3 | 공지 문안 작성 · 발송 (`#ops-daily`) | 맥락 | 팀 — 틀린 공지 (12-05 에 "실행할 예정" 이 틀렸다) | 어려움 | 쉬움 — 보내기 전 전문 | **중간** | L2 (IC 승인 뒤 발송, 매번 승인) | L2 | `lifecycle.md:24` · `:29-38`, `docs/incidents/2026-12-05-payment-failure.md:336` |
| D4 | 복구 실행 계획 작성 | 기준표 (의사결정표) + 맥락 | 팀 | 없음 (문안) | 쉬움 — IC 승인 | **중간** | L2 | L2 | `docs/runbooks/recovery-actions.md:57-79` |
| D5 | revert · 설정 PR 작성 (IC 가 요청할 때) | 맥락 | 사용자 (merge 되면 dev 자동 Sync) | 쉬움 — revert 의 revert | 쉬움 — 렌더링 · PR diff | **중간** | L2 | L2 | `recovery-actions.md:17` · `:25-27` |
| D6 | 복구 실행: 플래그 끄기 · 재시작 · PR merge | 맥락 | 사용자 | 재시작은 되돌릴 수 없다 | 쉬움 (사후 검증) | **높음** | L0 (`deny`) | L0 | `recovery-actions.md:17` · `:140`, `.claude/settings.json:91` · `:105-106` |
| D7 | 사후 검증 조회 (여섯 가지), 종료 뒤 남은 알람 단계의 해제 확인 | 기준표 | 없음 | 없음 | 쉬움 | **낮음** | L1 (5번 테스트는 사람이 실행) | L1 | `recovery-actions.md:81-97` |
| D8 | 장애 선언 · 심각도 확정 · 실행 계획 승인 · 종료 선언 | 맥락 | 사용자 | 어려움 | — | **높음** — 결정이다 | L0 | L0 | `docs/requirements/incident.md:22-23`, `CLAUDE.md` 장애 대응 |
| D9 | 플래그 상태 확인 (`scenarios/flag.sh --list`) | 기준표 | 없음 (조회지만 `kubectl exec` 이다) | 없음 | 쉬움 | **높음** — 팀 규칙이 막는다 | L0 (`deny`) | L0 | `CLAUDE.md` 장애 대응, `.claude/settings.json:93` · `:105` |
| D10 | 포스트모템 초안 (종료 뒤 24시간 안) | 맥락 | 팀 | 쉬움 — PR 리뷰 | 쉬움 — 근거 목록 | **중간** | L2 | L2 | `lifecycle.md:59-63` |
| D11 | Runbook · 의사결정표 개선 PR (이번에 막힌 곳) | 맥락 | 팀 | 쉬움 | 쉬움 | **중간** | L2 | L2 | `OrderFailureRateHigh.md:299-302` |
| D12 | 후속 조치의 담당 · 기한 정하기와 추적 | 맥락 | 팀 | — | 어려움 — 추적하는 곳이 없다 | **높음** — 결정이다 | L0 | L0 | `lifecycle.md:63` · `:70`, `2026-12-05-payment-failure.md:388` |
| D13 | 장애 주입 · 모의 장애 출제와 정리 | 맥락 | 사용자 | 쉬움 — 같은 명령으로 끈다 | 쉬움 | **높음** — 팀 규칙의 예외, 사람만 | L0 (`deny`) | L0 | `specs/observability.md` 4장 예외, `docs/requirements/mock-incident.md:16-18` |

## 5. 요약

| 위험도 | 업무 | 건수 |
| --- | --- | --- |
| 낮음 (L1 까지) | A1 · A4 · B1 · B2 · C1 · C2 · C4 · C6 · C8 · D1 · D7 | 11 |
| 중간 (L2 까지, 대화형에서만. A5 는 스펙이 막아 L0) | A2 · A3 · A5 · C5 · D2 · D3 · D4 · D5 · D10 · D11 | 10 |
| 높음 (L0) | B3 · C3 · C7 · C9 · D6 · D8 · D9 · D12 · D13 | 9 |

- **정기 실행(Headless · L1)에 맞는 것은 A1 하나다.** 낮음 가운데 매일 하고, 시작점이 시각이며, 판단이 기준표로 끝나는 업무가 이것뿐이다. 회의 결정(`automation.md:36`)과 같다.
- 나머지 낮음은 시작점이 시각이 아니라 일(질문 · PR · 배포 · 알람)이다. 정기 실행이 아니라 그 일이 생겼을 때 부른다.
- C1 · C2 는 이미 도구가 한다. Claude 에게 맡길 판단이 없다.
- A1 과 한 Skill 에 묶여 있는 A2 · A3 은 중간이다. Headless 에서는 A1 까지만 하고, 보낼 것 · 만들 것은 파일로 남겨 사람이 한다(`automation.md:44`).

## 6. 분류하면서 걸린 곳

1 · 2 · 3 은 결정됐다(@TeddySB2, 2026-12-06). 1 · 2 는 정기 실행의 틀(`scripts/headless/`)에 반영했다. 4 ~ 7 은 정해진 것이 없다.

1. **(결정) A1 의 정기 실행은 B2 · B3 에 막힌다.** Grafana MCP 는 port-forward 된 Grafana 와 Viewer 토큰이 있어야 한다. 토큰은 기본 8시간에 만료되고 Grafana Pod 가 재시작하면 서비스 계정째 사라진다(`scripts/grafana-sa-token.sh:6-7`). 발급은 Secret 을 읽으므로 L0 다. 사람이 없는 시각에 유효한 토큰과 port-forward 를 누가 준비하는지 정해야 한다. 준비가 안 됐으면 실행은 "조회 실패 → 멈추고 알린다" 로 끝나야 한다(`automation.md:50`). **결정: 실행 틀(셸)이 준비한다.** 틀이 전용 포트로 port-forward 를 열고 `scripts/grafana-sa-token.sh` 로 15분짜리 Viewer 토큰을 발급해 변수로만 넘긴다. Secret 을 읽는 것은 틀이고 Claude 가 아니다(`specs/observability.md` 4장 예외). B3 은 Claude 에게는 여전히 L0 다. 준비에 실패하면 Claude 를 부르지 않고 종료 코드 20 과 알림으로 끝낸다(`scripts/headless/run.sh`).
2. **(결정) A1 의 8 단계는 kubectl 을 쓴다**(`SKILL.md:124-131`). 당번의 맥에 AWS 자격 증명과 kubeconfig 가 그 시각에 유효해야 한다. Headless 에 허용할 조회 도구에 `kubectl get` 을 넣을지 정해야 한다. **결정: Argo CD 앱 조회 한 형태만 허용한다** — `kubectl get applications.argoproj.io -n argocd …`. 다른 `kubectl get` · Bash 명령은 막는다(`scripts/headless/hooks/only-argocd-apps.sh`). context 와 자격 증명은 틀이 실행 전에 확인하고, 유효하지 않으면 종료 코드 20 으로 끝낸다.
3. **(결정) L2 의 뜻과 지금 권한이 다르다.** 메모의 L2 는 "사람이 발송한다" 인데, 대화형에서는 Slack 보내기와 Issue 생성을 사람이 승인하면 Claude 가 실행한다(`ask`, `.claude/settings.json:48-51`). 글자 그대로면 L3 에 가깝다. 이 표는 메모의 예("공지 초안" 이 L2)를 따라 L2 로 적었다. PR 은 초안 자체가 PR 이라 어긋나지 않는다. **결정: L2 로 본다**(@TeddySB2, 2026-12-06). 매번 승인하는 Slack 보내기 · Issue 생성은 L2 다.
4. **`[daily-health]` Issue 두 건이 2026-11-21 부터 열려 있다**(#49 CrashLoop: `otel-demo-dev/email`, #50 Argo CD: `otel-demo-dev` — `gh issue list --state all`, 2026-12-06 조회). 같은 제목이 열려 있으면 새로 만들지 않으므로(`SKILL.md:199`), 닫지 않으면 같은 문제가 다시 생겨도 기록이 남지 않는다. A5 의 담당이 없다.
5. **gitops · infra 변경은 CI 가 검사하지 않는다.** CI 는 `app/product-catalog` 가 바뀔 때만 돈다(`.github/workflows/ci.yaml:12-16`). C1 의 `helm template` · `kubeconform` · `checkov` · `tests/alerts/run.sh` 는 손으로 돌린다. Claude 보다 CI 에 넣을 후보다(이 메모의 범위 밖).
6. **장애 중 10분 갱신 · 30분 공지를 깨우는 장치가 없다**(12-03 · 12-05 두 번 누락, `2026-12-05-payment-failure.md:336`). 시각으로 시작하는 L1 이라 정기 실행의 틀과 맞지만, 시작과 끝이 IC 의 선언이다. 다음 정기 실행 후보로 올릴지는 미정(`automation.md:61`).
7. **정리 절차 문서가 없다.** `README.md:113` 이 `docs/teardown.md` 를 가리키지만 저장소에 없다. C9 의 순서는 `specs/eks-demo.md:63` 에만 있다.

## 7. 이 표에 없는 것

- 주간 리포트 — 아직 하고 있는 업무가 아니다. 주기와 내용은 미정(`automation.md:61`).
- 한 번만 한 일 — 부트스트랩, 기준선 측정, Grafana admin Secret 생성.
- 빈도를 저장소에서 확인하지 못한 업무(차트 · 도구 버전 올리기, `.trivyignore` 만료 정리). 실제로 반복하는지 사람이 확인해 주면 넣는다.
- `course/` 는 읽지 않았다(`.claude/settings.json:134` 의 `deny`).
