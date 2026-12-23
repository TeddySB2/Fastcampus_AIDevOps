# 작업 스펙: 결제 여정 관측 체계 (dev)

> 상태: 진행 중  (현재 작업이면 CLAUDE.md 에서 import 한다. 끝나면 "완료" 로 바꾸고 지우지 않는다)

> AI 에게 맡길 작업의 목적·범위·제약·완료 기준을 팀이 검토할 수 있게 적은 문서.
> 실제 값(계정, 승인자, 예산)은 사람이 채운다. 비어 있는 값은 Claude 가 추정하지 않고 질문한다.
> 저장소에 커밋하고, 바꿀 때는 PR 로 리뷰한다.
> CLAUDE.md 의 팀 규칙 안에서 쓴다. 규칙을 벗어나는 결정은 "4. 제약과 승인" 에 예외로 적고 승인자를 둔다.
>
> 근거: `docs/requirements/observability.md`(플랫폼팀 · 결제 서비스 오너 회의), `specs/eks-demo.md`(환경), `CLAUDE.md`(팀 규칙).
> 호출 경로 · 플래그 · 수집 파이프라인은 OpenTelemetry Demo 차트 0.42.1 의 values 와 렌더링 결과에서 확인했다
> (`helm show values open-telemetry/opentelemetry-demo --version 0.42.1`). "가정" 으로 표시한 값은 구현 PR 에서 실제 수집 데이터로 확인하고 고친다.
> "미정" 은 다음 회의 후 PR 로 채운다.

## 1. 목적

"결제(주문)가 지금 되는가 · 얼마나 느린가 · 어디서 깨졌는가" 를 팀이 같은 화면(Grafana) · 같은 절차(이 스펙의 운영 질문)로 답한다.
장애가 나면 메트릭 → 트레이스 → 로그를 trace_id 하나로 따라가 원인 서비스를 **5분 안에** 좁힌다.
스택이 떠 있는 것은 완료가 아니다. 주문 요청의 세 신호가 실제로 들어오고 trace_id 로 이어져야 "관측된다" 고 본다.

## 2. 환경

`specs/eks-demo.md` 2장의 환경을 그대로 쓴다. 이 작업에서 더해지는 것만 적는다.

| 항목 | 값 |
| --- | --- |
| AWS 계정 | dev 전용 계정 (`specs/eks-demo.md` 와 같다. 계정 ID 는 저장소에 적지 않는다) |
| 리전 | ap-northeast-2 |
| 클러스터 | `ai-devops-lab-dev` (Kubernetes 1.36, m6i.large 3대 · 최대 4대) |
| 네임스페이스 | 관측 스택: `observability` (신규, Argo CD 자동 Sync)<br>관측 대상: `otel-demo-dev` 만. `otel-demo-prod` 에는 관측 스택을 두지 않고 신호도 보내지 않는다 |
| 관측 스택 | 메트릭 · 알람 · 대시보드: kube-prometheus-stack (Prometheus · Alertmanager · Grafana · kube-state-metrics)<br>로그: Loki, 트레이스: Tempo<br>수집: Demo 차트의 OTel Collector(daemonset, `otel-collector`)를 그대로 쓰고 exporter 만 바꾼다 |
| 차트 출처 | kube-prometheus-stack: prometheus-community. Loki · Tempo: grafana-community. **버전은 구현 PR 에서 고정한다(스펙에 적지 않는다)** |
| 보존 | 메트릭 2일, 로그 48시간, 트레이스 24시간. 저장은 emptyDir (PVC 없음, 재시작 시 소실) |
| 접속 | port-forward 로만. Grafana 는 로그인 필수(Secret `observability/grafana-admin`, 사람이 만든다) |
| 실행 전 확인 | `specs/eks-demo.md` 의 세 가지 확인에 더해<br>`kubectl get ns observability` → 있음(배포 후)<br>`argocd app list -p observability` → 이 작업의 Application 만 보임 |

## 3. 범위

포함
- `observability` 네임스페이스에 kube-prometheus-stack · Loki · Tempo 를 Argo CD 로 배포. 별도 AppProject(`observability`)를 두어 기존 `otel-demo` 프로젝트 권한을 넓히지 않는다 — `gitops/apps`
- Demo Collector 의 exporter 변경: traces → Tempo, metrics → Prometheus(kube-prometheus-stack), logs → Loki. span_metrics 커넥터는 유지 — `gitops/values/otel-demo`
- Demo 내장 백엔드(jaeger · prometheus · grafana · opensearch)를 dev 에서 끈다 — `gitops/values/otel-demo` (dev 값에만)
- "결제 여정" Grafana 대시보드 1개를 Git 에 코드로 둔다 (9장 SLI 와 7장 운영 질문 A 를 한 화면에) — `gitops/manifests/observability`
- `tests/signals.sh`: 주문 요청의 메트릭 · 트레이스 · 로그가 들어오고 trace_id 로 이어지는지 확인 (5장)
- 스택이 안정된 뒤 평소 수치(기준선)를 재서 10장에 적는다
- Claude 의 읽기 전용 조회 경로(port-forward 된 Prometheus · Loki · Tempo HTTP API)와 답에 붙일 근거 형식 (7장 끝)
- (2-3 추가) "아침 점검" Grafana 대시보드 1개를 Git 에 코드로 둔다 (7장 운영 질문 B 를 한 화면에) — `gitops/manifests/observability`
- (2-3 추가) 첫 알람 룰 1개: 주문 실패율(9장 SLI-1 의 1 − 값)이 5분 창에서 5% 를 넘어 5분 지속되면 firing. PrometheusRule 로 Git 에 둔다. 수신처는 두지 않는다(Prometheus · Grafana 에서 상태만 본다) — `gitops/manifests/observability`. **4-1 에서 아래 burn-rate 룰로 대체했다**
- (4-1 변경) 주문 실패 알람을 SLO(9장 SLI-1, 99% · 30일 창) 기반 burn-rate 알람으로 바꾼다. burn rate = 실패율 / 오류 예산(1%). 알람 이름은 `OrderFailureRateHigh` 그대로 두고 3단계를 라벨(`burn_rate` · `long_window` · `short_window`)로 구분한다. 각 단계는 긴 창과 짧은 창이 모두 임계를 넘고 2분 지속되면 firing — `gitops/manifests/observability`

  | 단계 | 임계 실패율 | 긴 창 + 짧은 창 | 긴 창 동안 쓰는 30일 예산 | 요청자의 의도(등급은 미정, 6장) |
  | --- | --- | --- | --- | --- |
  | 14.4배 | 14.4% | 1h + 5m | 2% | page |
  | 6배 | 6% | 6h + 30m | 5% | ticket |
  | 2배 | 2% | 1d + 2h | 6.7% | ticket (느린 누수) |

  `severity` 라벨 · 수신처는 두지 않는다(알람 정책 회의 전). 기록 규칙 없이 식을 인라인으로 쓴다. 가장 긴 창(1d)은 메트릭 보존(2일) 안이다. 창의 길이(2배 단계의 1d + 2h 포함)는 구현에서 정한 값이며 알람 정책 회의에서 다시 본다
- (5-1 추가) Claude 의 Slack 연결(Slack MCP, `.mcp.json` 의 `slack`). 쓰기는 `#ops-daily` 한 곳만, 보내기 · 읽기는 호출마다 사람 승인, 검색 · 채널 생성 · 캔버스 · 파일 업로드는 금지(4장) — `.mcp.json`, `.claude/settings.json`, `CLAUDE.md`
- (5-3 추가) 아침 점검(`/daily-health`)의 판정과 에스컬레이션. 판정은 정상 · 확인 필요 · 즉시 대응 세 단계이고 **지금 벌어지고 있는 것만** 올린다(지나간 것은 정상으로 기록만). 즉시 대응은 주문뿐이다: 24시간 실패율 · p95 가 9장 목표를 넘거나 `OrderFailureRateHigh` 가 firing. 확인 필요: 지금 CrashLoop 인 컨테이너, 지금 최대 replicas 에 붙은 HPA 등. 즉시 대응은 `#ops-daily` 에 @TeddySB2 를 멘션해 보내고, 확인 필요는 GitHub Issue 로 남긴다(같은 제목이 열려 있으면 만들지 않는다). 기준표 · 제목 형식은 Skill 에 둔다 — `.claude/skills/daily-health/SKILL.md`, `.claude/settings.json`
- (2-3 추가) 알람 단위 테스트: 가짜 메트릭으로 울리는 경우 · 울리지 않는 경우 · 알려진 한계를 시나리오로 고정한다(`promtool test rules`, 클러스터 불필요) — `tests/alerts`
- (6-2 추가) 아침 점검의 정기 실행(Headless). 당번의 맥에서 launchd 가 매일 07:00 에 `scripts/headless/run.sh daily-health --run` 을 돌린다. Claude 는 `/daily-health` 의 조회 · 판정 · 보고(0 ~ 9 · 11 단계)만 하고, Slack · Issue 는 문안만 결과 파일에 남겨 사람이 보낸다. 가드레일(dry-run 기본 · 권한 최소 · 멱등 · 잠금 · 한도 · 재시도 · 감사 로그 · 멈추고 알린다)은 `docs/requirements/automation.md` 를 따른다. 한도는 600초 · 40턴 · $2, 출력은 `.headless/`(Git 에 올리지 않는다) — `scripts/headless`
- (Part 6 2-1 추가) Claude 의 Jira 연결(Atlassian Rovo MCP, `.mcp.json` 의 `atlassian`, OAuth 로 연결한 사람의 권한). 프로젝트 `OPS` 하나만 쓴다. 조회는 허용, 이슈 만들기 · 댓글은 호출마다 사람 승인, 수정 · 상태 변경 · 담당자 지정 · 삭제 · 링크와 Confluence 는 금지(4장). Slack 공지와 Jira 이슈를 같은 사실로 만드는 템플릿을 둔다. 장애 공유 Skill 과 중요도 분기 Hook 은 다음 작업(2-2)이다 — `.mcp.json`, `.claude/settings.json`, `CLAUDE.md`, `docs/templates/incident-share.md`. 근거: `docs/requirements/ticketing.md`
- (Part 6 2-2 추가) 장애 공유 Skill(`/incident-share`)과 중요도 분기 Hook. Skill 은 템플릿(`docs/templates/incident-share.md`)의 사실 표 하나에서 Jira 이슈(같은 장애 이슈가 있으면 댓글)와 Slack 공지를 만든다. Hook(PreToolUse)은 이슈 만들기 입력을 보고 `OPS` 가 아니면 거부, 민감 정보가 있으면 거부, `sev3` · `sev4` 면 승인 없이 등록, 그 밖(`sev1` · `sev2` · 심각도 없음 · 판단 불가)에는 승인을 묻는다. Jira 댓글 · Slack 보내기는 민감 정보만 검사하고 승인은 그대로 매번 받는다. Hook 의 판정은 단위 테스트로 고정한다(Jira · Slack 연결 불필요). 범위와 한계는 4장 Jira — `.claude/skills/incident-share/SKILL.md`, `.claude/hooks/incident-share-gate.py`, `.claude/settings.json`, `tests/hooks`. 근거: `docs/requirements/ticketing.md` "중요도에 따른 등록"
- (Part 6 3장 추가) 주간 운영 리포트 계약. 리포트의 항목 여섯 개(SLO · 장애 · 배포 · 변경 · 용량 · 비용 · 보안) · 출처 · 집계 기간(지난주 월 ~ 일 KST) · 비교 기준(전 주) · 이상 기준 · 형식을 문서로 고정한다. 이 작업은 계약 문서까지다. 리포트를 만드는 Skill, 주 1회 정기 실행 작업, `aws ce get-cost-and-usage` 허용(`.claude/settings.json`)은 다음 작업이며 그때 4장에 권한을 적는다 — `docs/reports/CONTRACT.md`. 근거: `docs/requirements/weekly-report.md`
- (Part 6 3장 추가) 주간 운영 리포트 Skill(`/weekly-report`). 계약을 그때 읽어 여섯 항목을 읽기 전용으로 조회 · 판정하고 리포트 파일(`docs/reports/weekly/<YYYY-Www>.md`)을 만들어 PR 로 올린다. 쿼리 · 기준 · 양식은 계약에만 두고 Skill 에는 실행 순서만 둔다. 비용 조회 `aws ce get-cost-and-usage` 를 허용한다(4장). 주 1회 정기 실행 작업은 다음 작업이다 — `.claude/skills/weekly-report/SKILL.md`, `.claude/settings.json`
- (Part 6 3장 추가) 주간 운영 리포트의 정기 실행(Headless). 아침 점검의 실행 틀(`scripts/headless/run.sh`)에 작업 하나를 더한다. 당번의 맥에서 launchd 가 매주 월요일 08:30 에 `scripts/headless/run.sh weekly-report --run` 을 돌려 지난주(월 ~ 일 KST)의 리포트를 `.headless/weekly-report/<YYYY-Www>.md` 로 남긴다. 파일까지다(L1). PR · Slack 공유는 사람이 한다. 틀은 주 단위 키(ISO 주차) · 작업별 판정 값 · 수집 스크립트를 받게 고쳤고 아침 점검의 동작은 그대로다. 가드레일은 아침 점검과 같다(`docs/requirements/automation.md`). 허용 범위는 4장 Headless — `scripts/headless`
- (Part 6 4장 추가) EKS 비용 구조와 배부 기준 문서. 지난주(월 ~ 일) AWS 비용을 노드 · 클러스터 공용 · 계정 공용 세 층으로 가르고, 노드 비용을 네임스페이스별 requests(CPU 50 · 메모리 50)로 나눠 유휴를 따로 한 줄로 둔다. 조회는 전부 읽기다: `aws ce get-cost-and-usage`(서비스 · 사용 유형 · 태그별), `aws ce list-cost-allocation-tags`(규칙에 없어 승인을 묻는다), `kubectl get` · `describe` · `top`. 절감 제안 · 리소스 변경 · 태그 활성화는 하지 않는다(다음 작업) — `docs/finops/cost-structure.md`. 근거: `docs/requirements/finops.md`
- (Part 6 4장 추가) 비용 절감 후보 표. 비용 구조 문서의 줄마다 후보를 찾아(최대 여덟 개) 절감액 · 가용성 · 성능 · 복잡도 네 축으로 적고, 안정성 기준(평일 09 ~ 19 KST 주문 SLO 99%)을 깨는 후보는 "기준 위반", 노드 최소 2대 등 스펙을 바꾸는 후보는 "스펙 변경 필요" 로 표시한다. 조회는 전부 읽기다: `aws ce get-cost-and-usage`, AWS 공개 가격 파일, `kubectl get` · `top`, Grafana MCP. 결정 칸은 사람이 PR 리뷰에서 채운다. 리소스 · 설정 변경과 절감 리포트는 하지 않는다(5장 FinOps Agent) — `docs/finops/candidates.md`. 근거: `docs/requirements/finops-tradeoff.md`
- (Part 6 5장 추가) FinOps Agent 정의(Claude Code 서브에이전트). 후보 표(`docs/finops/candidates.md`)에서 결정이 `5장에서 한다` 인 후보만 받아 절감 리포트(`docs/finops/reports/<YYYY-MM-DD>-savings.md`)를 만들고, 사람이 요청하면 리포트의 한 묶음을 개선 PR 로 만들고, 적용 다음 날 절감 효과 검증을 리포트 끝에 덧붙인다. 이 작업은 에이전트 정의까지다. 첫 절감 리포트(5-1), 개선 PR · 두 관점(Security · Reliability)의 리뷰 서브에이전트 · 검증 기록(5-2)은 다음 작업이다. 정기 실행(Headless)은 미정이라 두지 않는다. 허용 범위는 4장 FinOps Agent — `.claude/agents/finops.md`. 근거: `docs/requirements/finops-agent.md`
- (Part 6 5장 추가) 개선 PR 의 리뷰 서브에이전트 둘. FinOps Agent 가 만든 개선 PR 을 올리기 전에 만든 쪽과 다른 서브에이전트가 두 관점으로 본다. `security-reviewer`: 권한 · 공개 범위 · 감사 기록이 줄거나 넓어지지 않는가. `reliability-reviewer`: 노드 한 대가 내려갈 때 다시 뜨는가, 메모리 여유와 limits, 교체 중 끊김, 되돌리기. 둘 다 읽기만 하고 판정(`막힘` · `권고` · `통과` · `확인 필요`)과 근거를 돌려준다. 그 전문을 PR 본문에 남긴다. 이 작업은 리뷰어 정의까지다. 개선 PR 과 검증 기록(5-2)은 다음 작업이다. 허용 범위는 4장 개선 PR 리뷰어 — `.claude/agents/security-reviewer.md`, `.claude/agents/reliability-reviewer.md`. 근거: `docs/requirements/finops-agent.md` "개선 PR 과 리뷰"
- (Part 7 1장 추가) AI 운영 위협 모델. 이 저장소에서 도는 Claude Code(대화형 · Headless · 서브에이전트 · `ai-fix`)의 자산 · 입구 · 위협 목록(위협마다 시나리오 · 지금 막는 것의 파일과 줄 · 빈틈 · 심각도 · 다룰 장)을 문서로 적는다. 말로만 있는 규칙과 도구가 강제하는 규칙을 나눈다. 규칙과 코드를 읽기만 한다: 권한 · Hook · IAM · 설정을 바꾸지 않고, 우회를 실제로 시도하지 않고, prod 는 보지 않는다. 위임 수준별 방어 체계(`docs/security/defense-by-level.md`)는 아래 항목이다 — `docs/security/threat-model.md`. 근거: `docs/requirements/ai-ops-safety.md`
- (Part 7 1장 추가) 위임 수준별 방어 체계. 위임 수준(L1 ~ L4, `docs/requirements/automation.md` 의 정의)마다 방어 층 일곱 개(지시 · 도구 권한 · 결정론 검사 · 자격 증명 · 실행 환경 · 사람 승인 · 기록) 가운데 반드시 있어야 하는 것 · 지금 있는 것(파일 · 줄) · 빠진 것을 적고, L3(사람이 승인하면 실행까지)를 하나라도 열기 전에 채울 빈틈을 순서대로 적는다. 지시만으로 막는 것은 "막는다" 로 세지 않는다. 위협 모델의 위협 번호를 가리킨다. 위협 모델과 같이 규칙과 코드를 읽기만 한다: 권한 · Hook · IAM · 설정을 바꾸지 않고, 우회를 시도하지 않고, prod 는 보지 않는다. 수준마다의 필수 층 기준과 빈틈의 순서는 구현에서 정한 값이며 승인자가 PR 에서 확인한다. L3 를 처음 열 업무는 미정이다(2장) — `docs/security/defense-by-level.md`. 근거: `docs/requirements/ai-ops-safety.md`
- (Part 7 2장 추가) 허용 · 승인 · 차단 정책표와 그대로 맞춘 권한 설정. 동작마다 네 축(되돌리기 · 영향 범위 · 밖에 남나 · 비밀에 닿나)으로 판정을 정해 표 하나에 넣고(`docs/security/approval-policy.md`), 설정을 표에 맞춘다: 사람이 보지 않는 권한 모드(auto · bypassPermissions) 끄기, 배포 브랜치(`part3`) 직접 push 차단, `.mcp.json` 에 없는 MCP 서버(`mcp__argocd` · `mcp__eks`)를 `allow` 에서 빼기, 보호 장치 파일(`.claude/` · `.mcp.json` · `scripts/headless/` · `tests/hooks/` · `.github/CODEOWNERS`)을 고칠 때 승인, `.mcp.json` · `scripts/` · `tests/` 를 CODEOWNERS 에. 설정이 표와 같은지는 정책 테스트로 고정한다(Claude Code 불필요, 규칙 일치는 공식 문서의 설명을 흉내 낸다). 목록 밖의 AWS 쓰기는 표에 적기만 한다(Part 7 3장). 공개 Security Group 게이트(`scripts/gate/`)는 아래 항목이다. 허용 범위는 4장 정책표 — `docs/security/approval-policy.md`, `.claude/settings.json`, `.github/CODEOWNERS`, `tests/policy`. 근거: `docs/requirements/approval-gate.md` 2-1
- (Part 7 2장 추가) 공개 Security Group 변경 차단 게이트. 보안 그룹에 인터넷 전체(`0.0.0.0/0` · `::/0`)로 들어오는 규칙이 생기거나 넓어지는 변경을 두 군데서 막는다. ① plan 게이트(`scripts/gate/sg-plan-gate.py`): `terraform show -json <plan 파일>` 의 결과를 보고 통과(0) · 승인(10) · 차단(20) · 판정 불가(30)를 종료 코드로 낸다. 사람이 apply 할 때는 게이트가 본 그 plan 파일만 apply 하게 묶는다(`scripts/gate/tf-apply.sh`). ② Hook(PreToolUse, `.claude/hooks/sg-change-gate.py`): Claude 가 보안 그룹을 AWS CLI 로 바꾸는 명령을 대역과 상관없이 거부한다. 판정은 가짜 입력으로 고정한다(AWS · 클러스터 연결 불필요). 보안 그룹 외의 공개(S3 · IAM 등), CI 에 붙이는 것, 공개가 필요한 경우의 예외 절차는 하지 않는다(미정). `terraform apply` 는 여전히 사람이 한다. 허용 범위와 한계는 4장 게이트 — `scripts/gate`, `.claude/hooks/sg-change-gate.py`, `.claude/settings.json`, `tests/gate`. 근거: `docs/requirements/approval-gate.md` 2-2
- (Part 7 3장 추가) Claude 전용 AWS 역할과 클러스터 권한(3-1). `infra/cluster` 에 IAM 역할 둘을 Terraform 으로 둔다: 조회(`claude-read`) · 계획(`claude-plan`, 조회 + `terraform plan` 의 refresh 읽기 · state 읽기). 조회 역할에는 EKS 접근 항목 `AmazonEKSViewPolicy`(Secret 조회 없음)를 준다. 이 계정의 사람(관리자)만, 세션 이름 `claude-code` 로만 맡는다. 변경 역할은 만들지 않는다(L3 업무 미정). 사람의 관리자 권한은 그대로다. Claude 는 PR 까지, apply 와 프로파일 · kubeconfig 설정은 사람이 한다. 행위 기록(3-2)은 아래 항목이다. 허용 범위와 한계는 4장 Claude 전용 역할 — `infra/cluster/claude-iam.tf`, `infra/cluster/eks.tf`, `docs/security/agent-iam.md`, `docs/security/approval-policy.md`(D1). 근거: `docs/requirements/agent-iam.md` 3-1
- (Part 7 3장 추가) Claude 행위 감사와 추적 문서(3-2). 세 기록(CloudTrail · EKS 감사 로그 · Claude Code 의 OpenTelemetry 이벤트)에서 무엇을 어디서 보는지, Claude Code 쪽 기록이 왜 필요한지, Claude Code 의 기본 기록 기능과 켤 때의 설계, 세 기록을 잇는 절차(사람이 한다), 실무에서 쓰는 곳을 문서로 적는다. 문서까지다: OpenTelemetry 내보내기를 켜지 않고, Hook · 스크립트를 만들지 않고, 권한 · 설정 · 클러스터를 바꾸지 않는다. 수집처 · 보관 · 가림 · 조회 역할의 감사 로그 조회 권한은 미정 — `docs/security/agent-audit.md`. 근거: `docs/requirements/agent-iam.md` 3-2
- (Part 7 4장 추가) 프롬프트 입력 데이터 분류(4-1). Claude 의 프롬프트에 들어오는 데이터를 네 등급(공개 · 내부 · 민감 · 비밀)으로 나누고, 입구 다섯(파일 읽기 · 명령 출력 · MCP 조회 결과 · 환경 변수 · 사람이 붙여 넣은 것과 웹 문서)마다 지날 수 있는 등급 · 지금 막는 것(파일 · 줄) · 빈틈(위협 번호)을 적고, 4-2 에서 막을 것의 순서를 적는다. 기준으로 삼은 표준은 ISO/IEC 27001:2022 부속서 A 5.12 와 OWASP LLM02:2025 다. 이 작업은 문서까지다: 규칙과 코드를 읽기만 하고 권한 · Hook · IAM · 설정을 바꾸지 않고, 우회를 시도하지 않고, 비밀 파일 · Secret · 환경 변수의 값을 읽지 않고, prod 는 보지 않는다. 요구사항 4-1 의 "지금 바로 좁히는 것"(`Read` `deny` 추가 · `terraform show` 를 `allow` 에서 빼기)과 4-2(Secret 을 프롬프트 밖에서 전달 · 비밀을 꺼내는 명령을 막는 Hook)는 다음 작업이며 그때 4장에 예외를 적는다. 허용 범위는 4장 프롬프트 데이터 분류 — `docs/security/prompt-data.md`. 근거: `docs/requirements/prompt-secrets.md` 4-1
- (Part 7 4장 추가) Secret 을 프롬프트 밖에서 전달(4-2). ① 4-1 에서 미룬 좁히기: `Read` `deny` 에 `tfplan*` · `backend.hcl` · `.env.*`, `terraform show` 를 `allow` 에서 뺀다. ② Grafana Viewer 토큰을 Claude 의 셸에서 뺀다: 사람이 macOS 키체인에 넣고(`scripts/grafana-sa-token.sh --keychain`), `.mcp.json` 이 실행하는 스크립트(`scripts/mcp/grafana.sh`)가 키체인에서 읽어 Grafana MCP 서버 프로세스에만 넘긴다. ③ Hook(PreToolUse · Bash, `.claude/hooks/secret-read-gate.py`)이 명령 전체를 보고 비밀을 꺼내는 명령을 거부한다: 환경 변수 출력, Kubernetes Secret 조회(어순 무관), 비밀 파일을 Bash 로 열기, 키체인 읽기. 판정은 가짜 입력으로 고정한다(클러스터 · 키체인 연결 불필요). 정책표와 정책 테스트를 같이 고친다. 키체인에 넣기 · 셸 export 를 그만두기 · Claude 를 다시 띄우기는 사람이 한다. Headless · Slack · Atlassian 의 토큰 경로는 바꾸지 않는다. 외부 비밀 저장소 · 키체인 외의 비밀 관리 도구 · 출력에서 비밀을 찾아 지우는 것은 하지 않는다. 허용 범위와 한계는 4장 Secret 전달 — `.claude/settings.json`, `.claude/hooks/secret-read-gate.py`, `.mcp.json`, `scripts/mcp`, `scripts/grafana-sa-token.sh`, `tests/hooks`, `tests/policy`, `docs/security/prompt-data.md`(7장), `docs/security/approval-policy.md`. 근거: `docs/requirements/prompt-secrets.md` 4-2
- (Part 7 5장 추가) 가드레일 코드화(5-1). 팀 규칙마다 지키는 층(Rules · Skills · Hooks · CI)과 파일 · 줄 · 테스트를 표 하나로 적고(`docs/security/guardrails.md`), 말로만 있던 규칙 가운데 도구로 막을 수 있는 것을 코드로 옮긴다. ① Rules: `CLAUDE.md` 의 주제별 절(관측 데이터 조회 · 장애 대응 · Slack · Jira)을 내용을 바꾸지 않고 `.claude/rules/` 로 옮기고, 가드레일 규칙 파일(`guardrails.md`)과 보호 장치 파일을 다룰 때만 읽히는 규칙 파일(`protected-files.md`, `paths`)을 새로 둔다. ② Hook 셋(PreToolUse · Bash, 명령 전체를 본다): H1 보호 장치 파일을 Bash 로 쓰는 명령을 거부(`protected-write-gate.py`), H2 `gh pr` · `gh issue` 의 글과 `git commit` 의 메시지 · 스테이징된 변경에 든 비밀 형태를 거부(`outbound-secret-gate.py`), H3 배포 브랜치(`part3`)로 들어가는 `git push` 를 대상이 없어도 거부(`deploy-branch-push-gate.py`). `guard-kube-context.sh` 가 PR 본문 · 커밋 메시지 · heredoc 안의 글자로 막던 오탐을 고친다. 판정은 가짜 입력과 임시 git 저장소로 고정한다(GitHub · 클러스터 연결 불필요). ③ Skill `/guardrail-check`: PR 전에 바뀐 파일에 맞는 테스트와 나갈 내용의 비밀 형태를 보고, 항목마다 명령 · 종료 코드 · 출력의 마지막 줄을 보고한다. ④ CI: PR 이 `.claude/` · `CLAUDE.md` · `.mcp.json` · `scripts/` · `tests/` 를 바꾸면 `tests/hooks` · `tests/policy` · `tests/gate` 를 돌린다(`contents: read` 만). 정책표(D2 · D4)와 위협 모델(T12 · T17 · T20 · T23 · T30)의 해당 줄을 같이 고친다. 조직 수준 강제(managed settings), `part3` 의 브랜치 보호 · 필수 검사, Claude 의 답을 검사하는 Hook, Headless · `ai-fix` 의 권한 · 한도 변경, 오탐 외에 기존 Hook 의 판정을 넓히거나 줄이는 것은 하지 않는다. 증거에 따라 위임을 넓히는 것(5-2)은 다음 작업이다. 허용 범위와 한계는 4장 가드레일 — `docs/security/guardrails.md`, `CLAUDE.md`, `.claude/rules`, `.claude/hooks`, `.claude/settings.json`, `.claude/skills/guardrail-check`, `.github/workflows/guardrails.yaml`, `tests/hooks`, `tests/policy`, `docs/security/approval-policy.md`, `docs/security/threat-model.md`. 근거: `docs/requirements/guardrails.md` 5-1
- (Part 7 5장 추가) 증거에 따라 위임 확대(5-2). ① 넓히는 기준: 동작 하나를 승인에서 허용으로 옮기려면 네 가지 증거(E1 막는 장치 · E2 고정된 판정 · E3 기록 · E4 되돌리기)가 모두 있어야 한다. 정책표의 "승인" 동작마다 네 칸과 근거 파일 · 줄을 적은 후보 표를 둔다(`docs/security/delegation.md`). 결정 칸은 사람이 채우고 Claude 는 제안까지만 적는다. 넓힌 동작에는 되돌리는 조건을 같이 적는다. ② Hook 판정 기록(T32): H1 · H2 · H3 · `secret-read-gate.py` · `guard-kube-context.sh` 가 거부할 때 한 줄(시각 · Hook · 걸린 규칙 · 명령의 앞부분, 비밀 형태는 가린다)을 `.claude/logs/guardrail-decisions.jsonl` 에 남긴다(Git 에 올리지 않는다). `scripts/guardrail-report.sh` 가 Hook · 규칙별 거부 횟수를 센다. 기록이 실패해도 Hook 의 판정은 바뀌지 않는다. ③ 5-1 의 오탐 두 건(H1: 임시 폴더에만 쓰는 한 줄 코드, H2: 명령에 적은 경로의 12자리 숫자)을 `tests/hooks` 에 "막으면 안 되는 것" 으로 먼저 넣고 고친다. ④ 이번에 넓히는 것은 **작업 브랜치로의 `git push` 하나**다(승인 → 허용. 요청자가 정함). `gh pr create` 는 승인 그대로다. `part3` push 의 `deny` 와 H3 은 그대로이고, 허용 규칙이 이것을 넓히지 않는지 `tests/policy` 로 확인한다. 정책표 · 가드레일 목록 · 위협 모델(T12 · T32)의 해당 줄을 같이 고친다. `gh pr create` · `gh issue create` · Slack · Jira 쓰기를 넓히는 것, 클러스터 · AWS 를 바꾸는 실행(L3 — 위임 수준은 L2 그대로다), 판정 기록을 밖(OpenTelemetry · 중앙 수집)으로 보내는 것은 하지 않는다. 허용 범위와 한계는 4장 위임 확대 — `docs/security/delegation.md`, `.claude/settings.json`, `.claude/hooks`, `scripts/guardrail-report.sh`, `tests/hooks`, `tests/policy`, `.gitignore`, `docs/security/approval-policy.md`, `docs/security/guardrails.md`, `docs/security/threat-model.md`. 근거: `docs/requirements/guardrails.md` 5-2
- (Part 8 1-1 추가) AI 운영 팀 정의. 여러 Claude 가 역할을 나눠 장애 · 변경 · Drift 를 다루고 사람은 IC 로서 결정만 하는 구조를 둔다. ① 조사 팀원 셋(배포 · 관측 · 인프라)의 역할 정의: 팀원마다 맡은 가설 · 볼 곳 · 쓸 수 있는 도구 · 끝나는 조건 · 하지 않는 것 다섯 가지를 적는다. 같은 정의를 에이전트 팀원으로도 서브에이전트로도 쓴다. 조사 팀원은 읽기만 하고 서로의 가설을 반박한다. ② 복구 작업자 정의: IC 가 고른 복구 하나를 워크트리에서 PR 하나로 만든다(merge · apply 없음). ③ 팀 규칙 파일: 리드(대화형 세션, 기본 권한 모드)가 팀을 소집 · 정리하는 방식. ④ 클라우드 루틴 둘의 프롬프트: PR 리뷰(`part3` 로 오는 PR 마다 보안 · 안정성 코멘트 하나)와 알람 첫 조사(API 로 실행, 결과는 루틴 세션에만). 루틴 등록은 사람이 한다. ⑤ 팀에 거는 Hook 둘: 조사 태스크를 완료로 바꿀 때 결과에 근거가 없으면 막는다(TaskCompleted, `task-evidence-gate.py`), 조사 팀원이 반증을 찾아본 결과 없이 쉬려 하면 계속 일하게 한다(TeammateIdle, `teammate-rebuttal-gate.py`). 판정은 가짜 입력으로 고정한다(에이전트 팀을 띄우지 않는다). 이 작업은 정의까지다: 미션 실행 기록(1-2) · 결과 리뷰(1-3)는 다음 작업이다. AI 팀이 클러스터 · AWS 를 바꾸는 것, merge · apply · 플래그 변경, 루틴이 Slack · Jira · Issue 에 쓰거나 PR 을 approve 하는 것, 클라우드 루틴에 AWS · 클러스터 자격 증명을 주는 것, Alertmanager → 루틴 연결, 주문 지연(SLI-2) 알람, 에이전트 팀을 프로젝트 설정에서 켜 두는 것, prod 는 하지 않는다. 위임 수준은 L2 그대로다. 허용 범위와 한계는 4장 AI 운영 팀 — `.claude/agents/deploy-investigator.md` · `obs-investigator.md` · `infra-investigator.md` · `recovery-worker.md`, `.claude/rules/ai-ops-team.md`, `.claude/routines`, `.claude/hooks/task-evidence-gate.py` · `teammate-rebuttal-gate.py` · `teamcheck.py`, `.claude/settings.json`, `CLAUDE.md`, `tests/hooks`, `tests/policy`, `docs/security/guardrails.md`(8장). 근거: `docs/requirements/final-mission.md` 1-1

제외 (별도 요구사항 필요)
- 위 주문 실패 알람(burn-rate 3단계) 외의 알람 룰 · 기록(recording) 규칙 · 알람 등급 · 수신처 (알람 정책 회의 뒤 별도 작업). Alertmanager 는 설치만 하고 라우팅은 비워 둔다
- 위 Claude 전용 역할(Part 7 3장) 외의 infra(Terraform) 변경. EBS CSI · PVC · 오브젝트 스토리지 도입
- 외부 공개(Ingress · 공개 LB), Grafana SSO
- prod(`otel-demo-prod`) 관측
- 새 검증 스크립트(`tests/signals.sh`) · 알람 단위 테스트(`tests/alerts`) · Hook 단위 테스트(`tests/hooks`) · 정책 테스트(`tests/policy`) · 게이트 테스트(`tests/gate`) 외의 테스트 추가, 애플리케이션 코드(계측) 수정
- Demo 의 다른 보조 백엔드(프로파일링 `firepit`, `opamp-server` 등) 처리. 요구사항에 없다. 자원이 부족하면 구현 PR 에서 끄기를 제안하고 승인받는다

## 4. 제약과 승인

- 모든 변경은 Git 브랜치 → PR → 사람 리뷰. Claude 는 읽기 전용으로 조회 · 분석 · PR 작성까지만 한다. 대시보드는 UI 에서 만든 것을 인정하지 않는다(Git 의 JSON/ConfigMap 만).
- 자원: 노드 비용을 늘리지 않는다(m6i.large 3대 — 절감 리포트 2026-12-10 · 2026-12-12 개정. 노드 한 대가 내려가도 남은 2대에 다 뜬다). Demo 내장 백엔드를 끈 만큼 안에서 해결한다. 구현 PR 에 관측 스택 전체의 requests/limits 합계와 노드 여유를 적는다.
- 저장: PVC 를 쓰지 않는다(클러스터에 EBS CSI 없음). 모든 백엔드는 emptyDir. 완료 증거에 `kubectl get pvc -A` 가 비어 있음을 포함한다.
- 보존: 메트릭 2일 · 로그 48시간 · 트레이스 24시간을 넘기지 않는다(emptyDir 용량 보호).
- 민감 정보: Collector 의 기존 처리기(`transform/redact_sensitive_data`, `redaction` — 카드번호 마스킹 · CVV/PIN 삭제 · 이메일 해시)를 **제거하거나 약화하지 않는다**. 로그 · 트레이스에 카드번호 원문이 남으면 실패로 본다.
- 비용: 월 예산 상한과 알림 대상은 **미정**(`specs/eks-demo.md` 와 같다). 이 작업은 노드를 늘리지 않으므로 추가 AWS 비용은 없다고 보되, 승인자가 확인한다.
- `expires` 태그 · 7일 내 destroy 는 `specs/eks-demo.md` 를 따른다. 관측 스택은 클러스터와 함께 사라진다.
- **예외** (팀 규칙 "반드시 지킬 것" 1 번): Grafana admin 비밀번호는 사람이 `kubectl create secret generic grafana-admin -n observability …` 로 직접 만든다. Git 에는 Secret 이름만 적는다. 승인자: @TeddySB2
- **예외** (알람 정책 회의 전): 주문 실패 알람 1개(2-3: 실패율 5% · 5분 → 4-1: SLO burn-rate 3단계 14.4배 · 6배 · 2배)를 먼저 둔다. 수신처가 없어 사람을 깨우지 않는다. 단계 · 창 · 등급은 알람 정책 회의에서 다시 정한다. 승인자: @TeddySB2
- **예외** (4-2 준비): 차트 기본 알람 · 기록 규칙(`defaultRules`)을 켠다. 수신처가 없어 사람을 깨우지 않는다. 하루 동안 울린 기록을 근거로 4-2 에서 핵심만 남기고 나머지는 끈다. **4-2 결과**: 울릴 수 없는 룰 34개를 껐다(이유는 `gitops/values/observability/kube-prometheus-stack.yaml` 의 `defaultRules.disabled` 주석). 남은 100개는 상태만 보는 용도로 켜 두고, 등급(page · ticket · 기록)은 라벨로 두지 않는다(6장 미정). 승인자: @TeddySB2
- Slack (5-1): Claude 는 Slack MCP 로만 Slack 을 쓴다. 범위는 아래 표와 같고 `.claude/settings.json` 의 `ask` · `deny` 로 강제한다. 승인자: @TeddySB2

  | 동작 | 도구 (`mcp__slack__slack_*`) | 권한 |
  | --- | --- | --- |
  | 보내기 (`#ops-daily` 만) | `send_message` · `send_message_draft` · `schedule_message` · `add_reaction` | 매번 승인 (ask) |
  | 읽기 | `read_channel` · `read_thread` · `read_file` · `read_list` · `read_user_profile` · `get_reactions` · `list_channel_members` · `list_user_channels` | 매번 승인 (ask) |
  | 검색 | `search_public` · `search_public_and_private` · `search_channels` · `search_users` · `search_emojis` | 금지 (deny) |
  | 채널 생성 | `create_conversation` | 금지 (deny) |
  | 캔버스 | `create_canvas` · `update_canvas` · `read_canvas` | 금지 (deny) |
  | 파일 업로드 | `get_file_upload_url` · `complete_file_upload` | 금지 (deny) |
  | 리스트 쓰기 | `create_list` · `update_list` · `add_list_record` · `update_list_record` | 금지 (deny) |

  **한계**: 권한 규칙은 도구 이름만 가리고 채널은 가리지 못한다. "`#ops-daily` 한 곳" 은 팀 규칙(`CLAUDE.md` "Slack 사용")과 승인 화면에서 사람이 `channel_id` 를 확인하는 것으로 지킨다. 요청자가 정한 것은 검색 · 채널 생성 · 캔버스 · 파일 업로드 금지와 보내기 · 읽기 승인이다. 리액션(ask) · 리스트 쓰기(deny) · 캔버스 읽기(deny)의 분류는 구현에서 정한 값이며 승인자가 PR 에서 확인한다. Alertmanager 의 Slack 수신처는 이 항목과 별개다(3장 제외, 알람 정책 회의)
- Jira (Part 6 2-1): Claude 는 Atlassian MCP 로만 Jira 를 쓴다. 범위는 아래 표와 같고 `.claude/settings.json` 의 `allow` · `ask` · `deny` 로 강제한다(도구 이름은 연결 뒤 실제 목록에서 확인해 그 파일에 적는다). "Claude 는 읽기 전용으로 조회 · 분석 · PR 작성까지만" (이 장 첫 항목)에 더해지는 쓰기 경로다. 승인자: @TeddySB2

  | 동작 | 도구 (`mcp__atlassian__*`) | 권한 |
  | --- | --- | --- |
  | 이슈 · 댓글 조회, JQL 검색, 사이트(cloudId) 조회 | `getJiraIssue` · `listJiraIssueComments` · `searchJiraIssuesUsingJql` · `getAccessibleAtlassianResources` | 허용 (allow) |
  | 이슈 만들기 (`OPS` 만) | `createJiraIssue` | Hook 이 가른다 (2-2): `sev3` · `sev4` 는 승인 없이 등록, 그 밖에는 승인. 권한 규칙에는 두지 않는다 |
  | 댓글 달기 (`OPS` 만) | `addOrEditJiraIssueComment` | 매번 승인 (ask) |
  | 프로젝트 · 이슈 유형 조회 (목록에 직접 나오지 않는 읽기 동작) | `discover` · `executeRead` | 매번 승인 (ask) |
  | 이슈 수정 · 상태 변경 | `editJiraIssue` · `transitionJiraIssue` | 금지 (deny) |
  | 목록에 직접 나오지 않는 도구로 쓰기 · 삭제 (담당자 지정 · 삭제 · 링크 · 작업 기록 포함) | `executeWrite` · `executeDestructive` | 금지 (deny) |
  | Confluence | `createConfluenceContent` · `updateConfluenceContent` · `getConfluenceContent` · `searchConfluence` | 금지 (deny) |
  | 그 밖의 제품 · 제품을 가리지 않는 검색 · 사람 정보 | `search` · `addGraphContext` · `getGraphContext` · `getGraphObject` · `getLoomObjectsContent` · `getCollaborators` · `getPeopleInfo` · `getWorkActivity` · `getWorkPortfolio` · `atlassianUserInfo` | 금지 (deny) |

  도구 이름은 2026-12-07 연결 뒤의 실제 목록(26개)이며 전부 위 표의 한 칸에 들어 있다. 서버가 도구를 더하면 규칙에 없는 도구는 승인을 묻는다(기본 동작). 그때 이 표와 `.claude/settings.json` 을 함께 고친다.

  **한계**: 권한 규칙은 도구 이름만 가리고 프로젝트(`OPS`)와 심각도는 가리지 못한다. 2-1 에서는 팀 규칙(`CLAUDE.md` "Jira 사용")과 승인 화면에서 사람이 프로젝트 키를 확인하는 것으로 지키고, 2-2 에서 Hook 으로 막는다. 심각도는 IC 가 확정한 값으로만 등록한다. Headless(정기 실행)에서는 Jira 를 쓰지 않는다. `addOrEditJiraIssueComment` 는 도구 하나로 댓글 수정도 하므로(`commentId`) 권한 규칙으로는 "달기" 만 허용하지 못한다. `commentId` 를 넣지 않는 것은 템플릿과 승인 화면으로 지킨다. 프로젝트 · 이슈 유형 조회는 직접 나오는 도구가 없어 `discover` → `executeRead` 로만 된다. `executeRead` 는 Confluence 등 모든 제품의 읽기를 실행할 수 있어 요구사항의 "조회 허용" 보다 좁게 매번 승인으로 두었다. 이 분류와 `atlassianUserInfo`(계정 ID 를 돌려준다) · `search`(Jira 와 Confluence 를 함께 찾는다)의 금지는 구현에서 정한 값이며 승인자가 PR 에서 확인한다

  **2-2 (중요도 분기 Hook)**: `.claude/hooks/incident-share-gate.py` 가 PreToolUse 에서 `createJiraIssue` · `addOrEditJiraIssueComment` 와 Slack 보내기 세 도구(`send_message` · `send_message_draft` · `schedule_message`)의 입력을 본다.

  | 도구 | 거부 | 승인 없이 | 승인 |
  | --- | --- | --- | --- |
  | `createJiraIssue` | `projectKey` 가 `OPS` 가 아님, 민감 정보, `assignee` · `priority` · `parent` · `assignToSprint` · `additional_fields` | 라벨 `sev3` · `sev4` 이고 템플릿 형식 그대로(요약 · 라벨 세 개 · 이슈 유형 `Task` · 본문 항목) | `sev1` · `sev2`, 심각도 라벨이 없거나 여럿, 템플릿과 다른 형식 |
  | `addOrEditJiraIssueComment` | `OPS-<번호>` 가 아닌 이슈, `commentId`(수정), 민감 정보 | — | 그 밖 전부 |
  | Slack 보내기 | 민감 정보 | — | 그 밖 전부 |

  설정의 `ask` 규칙은 Hook 의 허용보다 우선하므로 `createJiraIssue` 는 `ask` 에서 뺐다. Hook 이 실패하면(예외 · 실행 불가 · 시간 초과) 규칙에 없는 도구의 기본 동작(승인)으로 떨어진다. 민감 정보 검사는 형태로 찾는다(토큰 접두사 · 이메일 · Luhn 을 통과하는 13 ~ 19자리 · 12자리 계정 ID 등). 형태가 없는 Secret 값은 잡지 못하므로 Skill 의 확인(템플릿 4장)을 대신하지 않는다. **한계**: Hook 은 심각도를 IC 가 확정했는지, 같은 장애의 이슈가 이미 있는지, Slack 채널이 `#ops-daily` 인지 보지 못한다. 앞의 둘은 `/incident-share` 가, 채널은 승인 화면에서 사람이 지킨다. 권한 모드를 `bypassPermissions` · `dontAsk` 로 바꾸면 "승인" 칸은 묻지 않거나 거절로 바뀐다(기본 모드를 전제로 한다). 요청자가 정한 것은 `OPS` 가 아니면 거부 · 민감 정보 거부 · `sev3` · `sev4` 허용 · 그 밖 승인이다. 금지 필드 거부, 자동 등록에 템플릿 형식을 요구한 것, 댓글의 `commentId` · 프로젝트 거부, 민감 정보의 형태 목록, Hook 단위 테스트(`tests/hooks`)를 범위에 넣은 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다
- GitHub Issue (5-3): Claude 는 아침 점검의 `확인 필요` 항목에 한해 이 저장소에 Issue 를 만든다(`gh issue create`, `.claude/settings.json` 의 `ask` 로 매번 승인). 만들기 전에 열린 Issue 를 조회해 같은 제목이 있으면 만들지 않는다. Issue 닫기 · 수정 · 댓글 · 라벨 · 담당자 지정은 하지 않는다. "Claude 는 읽기 전용으로 조회 · 분석 · PR 작성까지만" (이 장 첫 항목)에 더해지는 쓰기 경로다. 클러스터 · AWS 는 여전히 바꾸지 않는다. 승인자: @TeddySB2
- 주간 리포트 (Part 6 3장): Claude 는 `/weekly-report` 로 리포트 파일 하나(`docs/reports/weekly/<YYYY-Www>.md`)를 만들어 PR 로 올린다. 조회는 전부 읽기다. AWS 는 `aws ce get-cost-and-usage` 한 명령만 허용한다(`.claude/settings.json` 의 `allow`. 읽기 전용이고 요청마다 과금된다 — 리포트 한 번에 한 번 호출). 그 출력을 나누려고 `jq` 도 허용한다(파일을 쓰지 않는 필터). 이 두 줄은 사람이 `.claude/settings.json` 에 넣었다(Claude 는 자기 권한 규칙을 고치지 않는다). 그 밖의 `aws` 명령은 규칙에 없어 지금처럼 승인을 묻는다. AWS 계정 대조는 사람이 한다(Claude 는 `aws sts get-caller-identity` 를 실행하지 않는다). 리포트를 이유로 Jira · GitHub Issue · 장애 기록 · 설정을 바꾸지 않는다. 요청자가 정한 것은 비용 조회의 읽기 허용과 "파일 → PR" 이다. `jq` 허용, `gh` 읽기 명령(`gh pr list` · `gh run list` · `gh run view` · `gh issue list`)을 allow 에 넣지 않고 승인을 묻게 둔 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- FinOps Agent (Part 6 5장): 서브에이전트 `finops` 에게 주는 도구는 파일 읽기 · 검색(`Read` · `Grep` · `Glob`), `Bash`, 파일 쓰기(`Write` · `Edit`), Grafana MCP 의 Prometheus 조회 네 도구(`list_datasources` · `query_prometheus` · `list_prometheus_metric_names` · `list_prometheus_label_values`)다(`.claude/agents/finops.md` 의 `tools`). Bash 는 프로젝트 설정(`.claude/settings.json`)의 `allow` · `ask` · `deny` 와 Hook 을 그대로 받는다: 읽기 명령(`aws ce get-cost-and-usage`, `kubectl get` · `top` · `describe`)과 `terraform plan` 은 허용, `gh pr create` 는 매번 승인(작업 브랜치로의 `git push` 는 Part 7 5-2 부터 허용이다 — 아래 위임 확대), `terraform apply` · `kubectl` 쓰기 · `*.tfvars` 읽기는 금지. 쓰는 파일은 `docs/finops/reports/` 와 개선 PR 의 대상 파일(리포트의 "바꿀 파일과 줄")뿐이다. `candidates.md` 의 결정 칸과 안정성 기준(평일 09 ~ 19 KST 주문 SLO 99%, 노드 한 대가 내려가도 스스로 돌아온다)은 바꾸지 않는다. 개선 PR 이 노드 유형 등 스펙의 값을 바꾸면 같은 PR 에서 스펙을 고치고 승인받는다. 적용(`terraform apply`)은 사람이 한다. **한계**: `tools` 는 도구 이름만 가리고 쓰는 경로는 가리지 못한다. 쓰기 범위는 에이전트 정의의 지시와 PR 리뷰로 지킨다. 개선 PR 의 리뷰어는 FinOps Agent 가 부르지 않고(서브에이전트는 다른 서브에이전트를 부르지 못한다) 호출한 세션이 돌린다. 요청자가 정한 것은 역할 · 근거로 읽는 것 · 읽기 명령 · 쓰기 범위 · 하지 않는 것이다. Grafana MCP 의 Prometheus 조회를 준 것(지난 24시간 최고치와 적용 뒤 주문 SLO 를 `kubectl` 만으로는 볼 수 없다), 검증 명령(`terraform fmt` · `validate` · `plan`, `checkov`, `helm template`, `kubeconform`)을 쓰게 한 것, 일을 셋(리포트 · 개선 PR · 검증)으로 갈라 요청마다 하나만 하게 한 것, 같은 날짜의 리포트를 덮어쓰지 않는 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- 개선 PR 리뷰어 (Part 6 5장): 서브에이전트 `security-reviewer` · `reliability-reviewer` 에게는 파일 쓰기 도구(`Write` · `Edit`)를 주지 않는다(각 정의의 `tools`). `security-reviewer` 는 `Read` · `Grep` · `Glob` · `Bash` 로 저장소의 파일과 diff(`git diff` · `git log`), `checkov` 만 보고 클러스터 · AWS 는 조회하지 않는다. `reliability-reviewer` 는 여기에 읽기 조회(`kubectl get` · `describe` · `top`, `helm template`)와 Grafana MCP 의 Prometheus 조회 네 도구(FinOps Agent 와 같은 목록)를 더한다. Bash 는 프로젝트 설정(`.claude/settings.json`)의 `allow` · `ask` · `deny` 와 Hook 을 그대로 받는다. 리뷰어는 고치지 않고 승인하지 않는다: `막힘` 은 FinOps Agent 가 고치거나 PR 본문에 "받아들인 위험" 으로 적고 사람이 승인한다. 리뷰어는 호출한 세션이 돌린다(FinOps Agent 는 부르지 못한다). **한계**: `tools` 는 도구 이름만 가린다. Bash 가 있으므로 "읽기만" 은 `Write` · `Edit` 가 없는 것과 정의의 지시(파일을 만들거나 고치는 명령을 쓰지 않는다)로 지키고, 클러스터 · AWS 쓰기는 설정의 `deny` 가 막는다. 리뷰어도 Claude 이므로 사람 리뷰(PR · CODEOWNERS)를 대신하지 않는다. 요청자가 정한 것은 두 관점과 그 질문, 만든 쪽과 다른 서브에이전트일 것, 읽기만 할 것, 결과를 PR 본문에 남길 것이다. 이름, `Bash` 를 준 것(diff 를 보려면 `git diff` 가 필요하다), `reliability-reviewer` 에게 클러스터 · Prometheus 조회를 준 것(리포트의 숫자를 다시 세기 위해), `security-reviewer` 에게는 주지 않은 것, 판정 네 단계와 돌려주는 형식, 리포트에 없는 변경 · `.claude/` 등 보호 장치 변경을 `막힘` 으로 둔 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- 아침 점검의 `즉시 대응` · `확인 필요` 는 점검 보고의 판정이며 알람 등급(6장 미정)이 아니다. PrometheusRule 에 `severity` 를 붙이거나 Alertmanager 수신처를 두지 않는다(3장 제외 그대로). 요청자가 정한 것은 주문 · 재시작 · HPA 의 기준과 두 에스컬레이션 경로다. 그 밖의 항목(NotReady · Pending · firing 알람 · Collector · Argo CD · 데이터 없음)을 `확인 필요` 로 둔 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다
- **예외** (팀 규칙 1 · 2 번): 장애 주입(`scenarios/flag.sh paymentFailure …` 등)은 사람이 직접 실행한다. Claude 는 실행하지 않고, 주입 전후의 관측 데이터를 읽기 전용으로 조회해 원인을 좁힌다. 승인자: @TeddySB2
- **예외** (3장 제외 "Claude 전용 역할 외의 infra(Terraform) 변경"): EKS 컨트롤 플레인 로그의 보존 기간을 7일 → 14일로 코드에 반영한다(`infra/cluster/eks.tf` 의 `cloudwatch_log_group_retention_in_days`, PR #124). 로그 보존 기간 연장이며 Teddy32 가 수정한 실제 값(14일)에 코드를 맞추는 것이다 — 2026-12-23 의 계획 역할 `terraform plan` 에서 Drift 로 확인했다. 실제 값이 이미 14일이라 인프라는 바뀌지 않고, CloudWatch 저장 비용이 7일분만큼 는 상태가 코드로 굳는다(금액 모름. 비용 증가는 IC 가 확인했다). 이 한 줄에 한한다: 그 밖의 infra 변경은 여전히 제외다. 되돌리면(7일) 8 ~ 14일 된 감사 로그가 지워지고 복구할 수 없다. 누가 · 언제 바꿨는지는 CloudTrail 로 확인하지 않았다(IC 진술). Claude 는 PR 까지, apply 는 사람이 한다. 승인자: @TeddySB2 (IC, 2026-12-23)
- Headless (6-2): 정기 실행에서 Claude 에게 허용하는 것은 Grafana MCP 의 Prometheus 조회(`query_prometheus` · `list_prometheus_metric_names` · `list_prometheus_label_names` · `list_prometheus_label_values` · `list_datasources`)와 `kubectl get applications.argoproj.io -n argocd …` 한 형태뿐이다(`scripts/headless/jobs/daily-health.sh`, `scripts/headless/hooks/only-argocd-apps.sh`). 프로젝트 설정(`.claude/settings.json`)의 allow 는 읽지 않는다(`--restricted`). Slack · GitHub · 파일 쓰기 · `git` 은 쓰지 못한다. prod 는 정기 실행 대상이 아니다. 승인자: @TeddySB2
- Headless — 주간 리포트 (Part 6 3장): 정기 실행에서 **Claude 에게** 허용하는 것은 Grafana MCP 의 Prometheus 조회 다섯 도구뿐이다(아침 점검과 같은 목록). 내장 도구는 하나도 주지 않는다(`--tools ""`. Bash · 파일 읽기 · 쓰기 없음) — `scripts/headless/jobs/weekly-report.sh`. Prometheus 가 아닌 조회는 **실행 틀(셸)** 이 Claude 를 부르기 전에, Grafana 토큰을 발급하기 전에 한 번 돌려 프롬프트에 붙인다(`scripts/headless/collect/weekly-report.sh`). 틀이 실행하는 것은 전부 읽기다: `gh pr list` · `gh run list` · `gh run view --log` · `gh issue list`, `kubectl get applications.argoproj.io -n argocd` · `kubectl describe nodes` · `kubectl top node`, `aws ce get-cost-and-usage`(실행마다 한 번, 요청마다 과금), `docs/incidents/` · 전 주 리포트 · `.github/workflows/ci.yaml` 읽기. Jira 는 조회하지 않는다(위 Jira "한계" 그대로). 결과는 `.headless/` 에만 쓰고 저장소의 `docs/reports/weekly/` 에는 쓰지 않는다. 같은 주의 리포트가 저장소에 이미 있으면 돌지 않는다. 한도는 아침 점검의 값(600초 · 40턴 · $2)을 임시로 쓴다 — 주간 리포트의 한도는 **기입 필요**(프롬프트가 아침 점검보다 크다. 첫 실제 실행의 턴 · 비용을 감사 로그에서 보고 정한다). 시각(월요일 08:30)은 요청자가 정했다. 수집을 Claude 가 아니라 틀에 둔 것, 틀이 실행하는 명령 목록, 임시 한도, 판정 줄의 값(`기준 안` → 종료 코드 0, `이상` · `판정 불가` → 10 과 알림)은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- 정책표 (Part 7 2장): 대화형 세션과 서브에이전트의 권한 규칙은 정책표(`docs/security/approval-policy.md`)의 판정을 따른다. 새 도구 · 새 명령을 규칙에 넣을 때는 표에 먼저 넣고 `./tests/policy/run.sh` 에 기대 판정을 더한다. **예외** (위 주간 리포트 항목의 "Claude 는 자기 권한 규칙을 고치지 않는다"): 이 작업에 한해 정책표에 맞추는 `.claude/settings.json` · `.github/CODEOWNERS` 변경을 Claude 가 PR 로 만든다. 좁히는 쪽만이다(새 `allow` 없음). 사람이 리뷰하고 merge 한다(CODEOWNERS). **한계**: 권한 모드를 끄는 키(`permissions.disableBypassPermissionsMode` · `permissions.disableAutoMode`)가 프로젝트 설정에서 듣는지, 로컬 설정(`.claude/settings.local.json`)이 되살릴 수 있는지는 공식 문서만으로 확정하지 못했다 — 적용 뒤 사람이 `/status` 와 `Shift+Tab` 으로 확인하고, 듣지 않으면 managed settings 로 옮긴다. `part3` push 의 `deny` 는 명령의 글자만 본다: `part3` 에 있는 채로 대상 없이 하는 `git push` 는 여전히 승인이다(브랜치 보호 또는 Hook 이 필요하다). 목록 밖의 클러스터 · AWS 쓰기, 비밀을 읽는 다른 길은 표의 "표와 다른 곳" 에 적고 고치지 않았다(Part 7 3 ~ 5장). 요청자가 정한 것은 분류 기준 · 판정 · 설정을 맞출 다섯 가지 · 정책 테스트다. `part3` 를 가리는 규칙의 형태(다섯 줄), 모드를 끄는 키의 자리(`permissions` 아래), 테스트의 대표 동작과 "알려진 빈틈" 을 지금의 판정으로 고정한 것, 표와 다른 곳의 목록은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: @TeddySB2
- 게이트 (Part 7 2장 2-2): plan 게이트는 읽기만 한다 — plan JSON 을 표준 입력으로 받아 판정과 걸린 리소스 주소 · 보안 그룹 규칙만 출력한다(plan 의 다른 값은 찍지 않고 파일로 남기지 않는다). Claude 는 `terraform plan` 과 게이트 실행까지만 하고, `scripts/gate/tf-apply.sh` 는 실행하지 않는다: 스크립트가 터미널이 아니거나 Claude Code 의 셸이면 멈추고, Hook 도 거부한다. 판정 불가(JSON 아님 · plan 형식 아님 · 대역이 apply 때 정해짐)는 통과로 바꾸지 않는다. **예외** ("Claude 는 자기 권한 규칙을 고치지 않는다"): 이 작업에 한해 `.claude/settings.json` 의 PreToolUse(Bash)에 Hook 한 줄을 더하는 변경을 Claude 가 PR 로 만든다. 막는 쪽만이다(새 `allow` 없음). 사람이 리뷰하고 merge 한다(CODEOWNERS). **한계**: 게이트는 접두사 길이 0 만 공개로 본다 — 대역을 쪼갠 공개(`0.0.0.0/1` + `128.0.0.0/1`), prefix list · 다른 보안 그룹을 출발지로 한 규칙의 실제 범위, Terraform 밖에서 생기는 보안 그룹(EKS 의 클러스터 보안 그룹 · 컨트롤러가 만드는 LB 의 것)은 보지 못한다. 게이트를 건너뛰고 `terraform apply` 를 직접 하는 것은 막지 못한다(사람이 `tf-apply.sh` 를 쓰는 것은 절차다. 강제는 Part 7 3장의 자격 증명 · CI). Hook 은 명령의 글자를 본다 — 변수 · 스크립트 파일 · SDK 에 숨긴 명령, 보안 그룹을 인스턴스 · ENI 에 붙였다 떼는 명령, `aws eks update-cluster-config` 는 보지 못한다(정책표 D1). 요청자가 정한 것은 막을 것 · 두 위치 · 보는 리소스 넷 · 종료 코드 · 같은 plan 파일을 apply 하는 것 · 테스트의 최소 여섯 가지다. 이미 공개인 규칙이 그대로 남는 변경을 차단하지 않고 "주의" 로만 적은 것, 대역이 unknown 이면 판정 불가로 둔 것, 그 밖의 `aws_*security_group*` 유형(`aws_default_security_group` 은 안을 보고, egress 규칙 등은 보지 않고)을 승인으로 올린 것, EKS 공개 엔드포인트가 꺼져 있으면 대역을 보지 않는 것, Hook 이 막는 명령 목록(`create-` · `delete-security-group` · 설명 변경 포함)과 `tf-apply.sh` 실행 거부, `tf-apply.sh` 의 확인 입력(`yes` · `approve`) · plan 파일 SHA-256 대조 · 종료 코드 40 은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- Claude 전용 역할 (Part 7 3장 3-1): 조회 역할의 권한은 Claude 가 저장소에서 실제로 부르는 `aws` 명령의 액션뿐이다(목록과 근거 줄은 `docs/security/agent-iam.md` 2장). 관리형 정책은 붙이지 않는다. 두 역할 모두 Secrets Manager · SSM 파라미터의 값과 `kms:Decrypt` 를, 조회 역할은 모든 S3 객체(state 버킷 포함)를 명시적으로 거부한다. 계획 역할은 `infra/cluster` 의 state 객체 하나만 읽고 쓰기 권한이 없다(`-lock=false`). **예외** (`infra/CLAUDE.md` "`*` IAM Action/Resource 는 만들지 않는다"): 리소스 수준 권한이 없는 읽기 액션(`ce:GetCostAndUsage` · `ce:ListCostAllocationTags` · `eks:DescribeAddonVersions` · EC2 · ELB 의 `Describe` · `iam:ListOpenIDConnectProviders` · `kms:ListAliases`)과 비밀을 막는 Deny 문에 한해 Resource `*` 를 쓴다. Action `*` 는 없다. `checkov` 는 예외 없이 통과한다. **한계**: 역할은 Claude 를 그 프로파일 · kubeconfig 로 띄웠을 때만 듣는다 — 사람의 프로파일로 띄우면 지금과 같다(띄우는 방법은 절차다. 강제하지 못한다). 계획 역할은 state 를 통째로 읽으므로 state 에 든 비밀이 보일 수 있다(T22, 4장에서 다룬다). 계획 역할의 액션 목록은 2026-12-15 에 그 역할로 plan 을 돌려 권한 오류가 없음을 확인했다. 계획 역할로 만든 plan 에는 클러스터 관리자 · KMS 키 관리자를 그 역할로 바꾸는 가짜 차이 세 건이 들어 있으므로 그 plan 파일은 apply 하지 않는다(`docs/security/agent-iam.md` 3장). `AmazonEKSViewPolicy` 에는 `nodes` · `metrics.k8s.io` · CRD(Argo CD Application · PrometheusRule)가 없어 조회 역할로는 `kubectl get nodes` · `top` · `get applications.argoproj.io` 가 되지 않는다 — 읽기를 더할지는 **미정**(`docs/security/agent-iam.md` 6장). MFA 요구는 미정이라 넣지 않았다. Headless 의 자격 증명은 바꾸지 않는다. 요청자가 정한 것은 역할 둘과 하는 일 · 권한의 출발점 · 비밀 거부 · 신뢰 관계와 세션 이름 · `AmazonEKSViewPolicy` · Terraform 으로 둘 것이다. 역할의 IAM 이름(`<클러스터 이름>-claude-read` · `-claude-plan`), 맡을 사람을 변수(`claude_trusted_principal_arns`)로 받고 root · 와일드카드를 검증으로 막은 것, 조회 역할이 S3 객체를 전부 거부하게 한 것, 계획 역할의 액션 목록과 `infra/platform` 을 뺀 것, state 버킷 이름을 변수(`tfstate_bucket`)로 받는 것, Claude 용 kubeconfig 를 따로 파일로 두게 한 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- 프롬프트 데이터 분류 (Part 7 4장 4-1): 분류 문서(`docs/security/prompt-data.md`)는 적기만 한다. 비밀 등급의 데이터는 프롬프트에 들어오면 안 되고 지시가 아니라 도구로 막는다 — 이 문서는 어디가 비어 있는지를 적고, 막는 것은 다음 작업이다. 민감 등급은 수집 단계에서 가린 것만 들어오고 인용하지 않는다(팀 규칙 "관측 데이터 조회" 그대로). 문서를 만들면서도 팀 규칙 6 번을 지킨다: 비밀 파일은 이름만 보고(`ls`) 열지 않았다. **한계**: 표준(ISO 5.12 · OWASP LLM02)의 요지는 Claude 의 기억으로 적은 가정이며 원문과 대조하지 않았다 — 보안 담당이 확인한다. 빈틈은 규칙과 코드의 글자를 읽어 찾은 것이고 실제로 뚫리는지 시도하지 않았다(`Read` `deny` 가 Bash 에 걸리는지 등은 "확인 필요" 그대로다). 로그 · 트레이스 · Pod 설정에 실제로 무엇이 들어 있는지는 조회하지 않았다. 요청자가 정한 것은 네 등급과 그 뜻 · 입구 다섯 · 산출물의 자리와 내용(분류표 · 입구별 표 · 4-2 의 순서)이다. 내부 등급 안에 "밖으로 내지 않는 값"(AWS 계정 ID 등) 줄을 둔 것, 등급마다 도구가 알아볼 표지를 적은 것, 애매한 데이터의 등급(Viewer 토큰 · plan 출력 · `kubectl logs` · Pod 의 `env` · Slack · Jira 본문 등), 표준과의 대응표, 4-2 의 순서(키체인 읽기를 막는 Hook 을 토큰 이전보다 먼저 또는 같이), 요구사항의 목록 밖에서 적은 빈틈(`*.pem` · `kubeconfig*` · `plan.json`, `kubectl logs` 의 원문, 사람의 붙여 넣기)은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- Secret 전달 (Part 7 4장 4-2): 비밀은 Claude 를 거치지 않고 그것을 쓰는 프로그램에 바로 간다. Claude 는 이름(Secret 이름 · 변수 이름 · 파일 경로 · 키체인 항목 이름)만 안다. 대화형 세션의 Grafana 토큰은 키체인 → `scripts/mcp/grafana.sh` → MCP 서버 프로세스로만 가고, Claude 는 키체인(`security`)을 읽지 않고 `scripts/mcp/grafana.sh` · `scripts/grafana-sa-token.sh` 를 실행하지 않는다(Hook 이 거부한다). Hook 이 거부한 명령을 다른 방법(스크립트 · 변수 · 다른 도구)으로 돌아가지 않는다. **예외** ("Claude 는 자기 권한 규칙을 고치지 않는다"): 이 작업에 한해 `.claude/settings.json` · `.claude/hooks/` · `.mcp.json` · `scripts/mcp/` · `scripts/grafana-sa-token.sh` · `tests/` 를 바꾸는 PR 을 Claude 가 만든다. 막거나 좁히는 쪽만이다(새 `allow` 없음). 사람이 리뷰하고 merge 한다(CODEOWNERS). **한계**: Hook 은 명령의 글자를 본다 — 변수 · 스크립트 파일에 숨긴 명령, glob, `xargs`, 폴더째 읽기(`grep -r`), 간접 참조, 이름에 `TOKEN` · `SECRET` · `PASSWORD` · `KEY` · `CREDENTIAL` 이 없는 변수는 보지 못한다. 형태가 없는 비밀을 출력에서 찾아 지우지 않는다. 키체인은 macOS 뿐이다(다른 OS 는 미정). 사람이 예전처럼 셸에 export 한 채 Claude 를 띄우면 변수는 Claude 의 Bash 에 남는다(실행 스크립트는 그 값을 쓰지 않지만 지워 주지는 못한다) — export 를 그만두는 것은 절차다. 실제 키체인으로는 돌려 보지 않았고(가짜 `security` 로 고정), `.mcp.json` 의 상대 경로는 저장소 루트에서 띄우는 것을 전제한다 — 적용 뒤 사람이 확인한다(`docs/security/prompt-data.md` 7장). `terraform show` 가 승인으로 올라가 plan 게이트(`terraform show -json … | sg-plan-gate.py`)도 지금처럼 승인을 묻는다. 요청자가 정한 것은 원칙 · 순서 · 좁히는 세 가지 · 키체인과 실행 스크립트 · Hook 이 막는 네 종류 · 거부 메시지 · 테스트에 막을 것과 막으면 안 되는 것을 둘 다 넣는 것 · 확인 절차다. 키체인 항목의 이름, 실행 스크립트가 셸의 토큰을 무시하고 `mcp-grafana` 가 아닌 인자를 거절하는 것, 토큰을 `security -i` 의 표준 입력으로 넣는 것, 만료 뒤 다시 넣는 절차, 비밀 파일을 "이름만 다루는 명령 목록에 없으면 막는" 방식과 그 목록, 변수 이름의 낱말(`CREDENTIAL` · `PASSWD` 추가, `KEY` 는 낱말 단위)과 같은 명령에서 만든 변수를 봐주는 것, 요구사항의 목록 밖에서 막은 것(두 토큰 스크립트의 실행, 자격 증명을 찍는 CLI, `ps` 의 환경 출력, 인터프리터 한 줄 코드, `security` 의 쓰기 · 지우기, `kubectl config view --raw`), `kubectl describe secret` 을 막지 않은 것, 정책 테스트가 이 Hook 의 판정을 함께 보게 한 것, 실행 스크립트 테스트를 `tests/hooks` 에 둔 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- 가드레일 (Part 7 5장 5-1): 막을 수 있는 것은 Hook 으로 막고, Rules · Skills 만 있는 규칙은 "말로만" 으로 적는다(`docs/security/guardrails.md` 가 규칙마다 판정을 적는다). 보호 장치 파일(`.claude/` · `.mcp.json` · `scripts/headless/` · `scripts/mcp/` · `tests/hooks/` · `.github/CODEOWNERS` · `.github/workflows/`)은 `Edit` 도구로만 고친다. Hook 이 거부한 것을 다른 방법(스크립트 파일 · 변수 · 다른 도구)으로 돌아가지 않는다. 오탐은 버그로 다룬다: 멈추고 사람에게 알린 뒤 테스트에 사례를 더하는 PR 로 고친다. **예외** ("Claude 는 자기 권한 규칙을 고치지 않는다" · "이 파일을 바꿀 때는 PR 로" 의 작성자): 이 작업에 한해 `CLAUDE.md` · `.claude/`(설정 · Hook · Rules · Skill) · `.github/workflows/guardrails.yaml` · `tests/` 를 바꾸는 PR 을 Claude 가 만든다. 막거나 좁히는 쪽만이다(새 `allow` 없음. `ask` 에 `Edit(…)` 두 줄 · PreToolUse(Bash)에 Hook 세 줄). 사람이 리뷰하고 merge 한다(CODEOWNERS). **한계**: Hook 은 명령의 글자를 본다 — 스크립트 파일에 든 쓰기 · push · `gh`, 변수에 담은 경로, glob 으로 가린 폴더 이름, `git apply`, `xargs` 로 넘긴 경로는 보지 못한다(그 길은 Bash 의 승인 한 번이다). H1 의 한 줄 코드 판정은 어림이다(코드에 보호 장치 경로와 쓰기 낱말이 같이 있으면 막는다 — 다른 곳에 쓰는 코드가 막히는 오탐이 이 작업 중 한 번 있었다). H2 는 형태만 본다 — 형태가 없는 비밀, 이미 커밋된 내용의 push, `gh api` · 브라우저는 보지 못하고, 문서에 예시 이메일 · 12자리 숫자 · 예시 키를 새로 적는 커밋은 막힌다(예외 절차는 미정). H3 은 `gh api` 로 하는 merge 와 `remote.<이름>.push` 설정을 보지 못한다 — 단단한 층은 브랜치 보호다(사람이 건다). "통과" 의 증거(명령 · 종료 코드 · 마지막 줄)는 여전히 Claude 가 적는 것이고, 다시 확인되는 것은 CI 가 돌리는 세 테스트뿐이다. CI 가 빨개도 merge 는 된다(필수 검사는 미정). `.claude/rules/` 가 실제 세션에서 읽히는지, H2 · H3 이 실제 Claude Code 에서 거부하는지, CI 가 리눅스에서 통과하는지는 적용 뒤 사람이 확인한다(`docs/security/guardrails.md` 6장). 설정의 Hook 변경은 고친 그 세션에도 적용됐다(H1 이 이 작업 중 Claude 의 명령을 거부했다). 요청자가 정한 것은 네 층의 원칙 · 가드레일 목록의 자리와 내용 · 옮길 네 절과 새 규칙 셋 · `paths` · H1 · H2 · H3 이 막는 것과 보호 장치 경로 · 형태 목록을 `incident-share-gate.py` 와 같이 쓰는 것 · 오탐 수정 · 테스트에 막을 것과 막으면 안 될 것을 둘 다 넣는 것 · Skill 의 보고 형식 · CI 의 경로와 권한이다. 공용 파서(`cmdparse.py`)를 두어 Hook 셋과 오탐 수정이 같이 쓰게 한 것(그 결과 `sh -c '…'` · `xargs` · 따옴표 없는 heredoc 의 `$( … )` 안의 `kubectl` 쓰기도 `guard-kube-context.sh` 가 막게 됐다 — 실제로 실행되는 명령이다), H1 이 요구사항의 목록 밖에서 막는 것(`rm` · `truncate` · `chmod`(`+x` 는 지난다) · `dd` · `curl -o` · `patch` · `git checkout -- 경로` · `git restore` · `git rm` · `git mv` · `find -delete` · 보호 장치의 윗 폴더를 지우거나 옮기기), `Edit(…)` `ask` 에 `scripts/mcp/**` · `.github/workflows/**` 를 더한 것, H2 가 `gh pr review` · `gh issue edit` 도 보는 것 · 더해진 줄만 보는 것 · `-a` 와 같은 명령의 `git add` 가 올릴 변경까지 보는 것 · 사람의 것이 아닌 주소(`noreply` · `git@host:`)를 봐주는 것 · 20MiB 를 넘으면 승인으로 올리는 것 · `--check` 모드, H3 이 `--all` · `--mirror` · `--delete part3` · `push.default=upstream` 인 브랜치를 막는 것 · `part3` 에 있어도 다른 브랜치를 적은 push 와 `--tags` 를 막지 않는 것 · 같은 명령에서 브랜치를 만든 뒤의 push 를 봐주는 것 · 브랜치를 알 수 없으면 승인으로 올리는 것, 읽지 못한 명령을 승인으로 올리는 것, 새 규칙 파일의 문장(나가는 글은 따옴표 친 heredoc 으로 · PR 전에 `/guardrail-check`)과 `protected-files.md` 의 `paths` 에 `tests/policy/` · `tests/gate/` · `scripts/gate/` 를 넣은 것, Headless 작업 정의(`scripts/headless/jobs/*.sh`)의 프롬프트 파일 목록에 옮긴 네 규칙 파일을 더한 것(틀이 `CLAUDE.md` 를 통째로 붙이므로 그대로 두면 정기 실행의 프롬프트에서 네 절이 빠진다. 허용 도구 · 한도 · 설정은 그대로다 — 요구사항의 "Headless 의 설정 변경은 하지 않는다" 와 닿는 곳이라 승인자가 따로 본다), CI 의 경로에 `.github/CODEOWNERS` 와 워크플로 파일을 더한 것 · 한 테스트가 실패해도 나머지를 돌리는 것, 정책 테스트가 Hook 셋의 판정을 함께 보게 한 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- 위임 확대 (Part 7 5장 5-2): 승인을 허용으로 옮기는 것은 네 가지 증거(E1 ~ E4)가 모두 있을 때뿐이고 사람이 정한다(`docs/security/delegation.md`). Claude 는 제안까지만 한다. 넓힌 동작은 되돌리는 조건이 생기면 멈추고 사람에게 알린다. **예외** ("Claude 는 자기 권한 규칙을 고치지 않는다" · 지금까지의 예외는 "막거나 좁히는 쪽만 · 새 `allow` 없음" 이었다): 이 작업에 한해 `.claude/settings.json` 의 `Bash(git push:*)` 한 줄을 `ask` 에서 `allow` 로 옮기는 PR 을 Claude 가 만든다. **넓히는 쪽이다** — 이 스펙에서 Claude 가 만드는 첫 `allow` 다. 넓히는 것은 이 한 줄뿐이고(`gh pr create` · `gh issue create` · Slack · Jira 의 `ask`, `part3` · `main` · 강제 push · merge 의 `deny` 는 그대로다 — `tests/policy` 구조 검사가 본다), 같은 PR 에서 `.claude/hooks/`(판정 기록 · 오탐 수정 · H3 의 승인) · `.claude/agents/finops.md`(push 승인을 적은 한 줄) · `tests/` · `scripts/guardrail-report.sh` · `.gitignore` 를 바꾼다. 사람이 리뷰하고 merge 한다(CODEOWNERS). **한계**: 허용은 서브에이전트에도 걸린다(같은 설정을 받는다 — 위 FinOps Agent 의 "`git push` 는 매번 승인" 은 작업 브랜치 push 에 한해 더는 맞지 않는다. `gh pr create` 는 그대로 승인이다). 규칙은 `deny` → `ask` → `allow` 순서라 `ask` 의 줄을 뺐다 — 그래서 "보통의 작업 브랜치 push 가 아닌 것"(글자가 달라 `deny` 에 걸리지 않는 강제 push · 원격 브랜치와 태그 지우기 · 태그 push · `origin` 이 아닌 원격과 주소 · `main` 으로 가는 다른 형태)의 승인은 규칙이 아니라 H3 이 묻는다. **H3 이 돌지 않으면**(실행 권한 · 시간 초과 · 설정에서 빠짐) 그 형태와 `part3` 에 있을 때의 대상 없는 `git push` 는 승인 없이 지나간다(5-1 까지는 승인 한 번이었다). Hook 의 승인이 규칙의 허용을 이기는지는 공식 문서에 한 문장으로 적혀 있지 않아 **가정**이다 — 적용 뒤 사람이 확인하고, 아니면 `allow` 를 되돌린다. H3 은 대상 없는 push 가 가는 원격(`branch.<이름>.pushRemote` · `remote.pushDefault`)과 `origin` 이 가리키는 주소를 보지 않는다. 증거 E3(기록)는 이번에 장치만 걸었고 실제 사용의 줄은 0건이다 — 기준을 글자 그대로 적용하면 한 칸이 모자란 채로 요청자가 넓히기로 정했다. 판정 기록은 거부만 남기고(허용 · 승인으로 지나간 명령, `incident-share-gate.py` · `sg-change-gate.py` 의 판정은 남기지 않는다) 그 맥의 평문 파일이다 — 지우거나 고치는 것을 막는 것은 H1 의 글자 판정뿐이고 보관 기간은 미정이다. 명령의 앞부분은 형태가 있는 비밀만 가린다(형태가 없는 비밀은 가리지 못한다). H1 의 오탐 수정은 python · node 코드에서 쓰는 곳이 전부 글자로 적힌 경로일 때만 지나가게 한 것이라, 변수에 담은 경로로 임시 폴더에 쓰는 코드는 여전히 막힌다(오탐이 남는다). H2 가 경로로 봐주는 것은 실제로 있는 경로뿐이다. 실제 Claude Code 세션에서의 확인(작업 브랜치 push 가 승인 없이 되는지 · `part3` 에서 막히는지 · `gh pr create` 가 승인을 묻는지 · 막힌 명령이 리포트에 한 줄로 보이는지)은 적용 뒤 사람이 한다(`docs/security/delegation.md` 7장). 설정 변경은 고친 그 세션에도 적용된다 — merge 전의 작업 폴더에서도 허용이 듣는다. 요청자가 정한 것은 네 가지 증거와 그 뜻 · 후보 표의 자리와 결정 칸은 사람이 채우는 것 · 판정 기록을 남길 Hook 다섯과 남길 것 · 기록의 자리 · 리포트 스크립트 · 오탐 두 건 · 넓히는 것(`git push`)과 넓히지 않는 것(`gh pr create`) · `tests/policy` 로 확인하는 것이다. 허용의 형태(`ask` 의 줄을 `allow` 로 옮긴 것)와 H3 이 보통의 push 가 아닌 형태를 승인으로 올리게 한 것 · 그 형태의 목록 · `main` 을 그 목록에 넣은 것 · `origin` 이라는 이름만 승인 없이 가게 한 것, 기록 모듈(`declog.py`)을 따로 두고 형태 목록을 `incident-share-gate.py` 에서 읽는 것 · 명령을 160자로 자르는 것 · 기록 파일의 자리를 바꾸는 환경 변수(`GUARDRAIL_DECISION_LOG`, 테스트용) · 거부만 남기는 것(H3 의 승인은 남기지 않는다), 리포트의 `--last` · `--file`, H1 이 쓰는 곳을 글자로 읽는 인터프리터(python · node)와 "알 수 없는 쓰기" 의 낱말 목록, H2 가 경로로 보는 조건, 후보 표의 "제안" 칸과 다음 후보(GitHub 조회), 되돌리는 조건 다섯, `.claude/agents/finops.md` 의 한 줄을 고친 것, `onFailure` 를 넣지 않은 것은 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- AI 운영 팀 (Part 8 1-1): 결정은 IC(사람)가 한다 — 심각도 확정 · 복구 방법 · Drift 를 코드에 반영할지 되돌릴지 · merge · `terraform apply` · 플래그 변경. 팀은 조사 · 제안 · PR 까지다. 실행 위치로 권한을 나눈다.

  | 역할 | 실행 위치 | 도구 (정의의 `tools`) | 자격 증명 | 쓰는 곳 |
  | --- | --- | --- | --- | --- |
  | 리드 | 내 노트북, 대화형 세션 | 지금의 대화형 세션 그대로 | `AWS_PROFILE=claude-read` | 장애 기록 · `/incident-share`(승인) |
  | 배포 조사 `deploy-investigator` | 에이전트 팀원 | `Read` · `Grep` · `Glob` · `Bash` | 리드와 같다 | 없음(태스크 · 메시지) |
  | 관측 조사 `obs-investigator` | 에이전트 팀원 | 위에 더해 Grafana MCP 의 Prometheus · Loki · Tempo 조회 15개 | 리드와 같다. Grafana 는 Viewer 토큰 | 없음 |
  | 인프라 조사 `infra-investigator` | 에이전트 팀원 | `Read` · `Grep` · `Glob` · `Bash` | `terraform plan` 만 `AWS_PROFILE=claude-plan`(`-lock=false`, `-out` 없음) | 없음 |
  | 복구 작업자 `recovery-worker` | 서브에이전트, 작업마다 워크트리 | 위에 더해 `Write` · `Edit` | 리드와 같다 | 작업 브랜치 push(허용) · `gh pr create`(승인) |
  | PR 리뷰 루틴 | 클라우드(GitHub 이벤트) | 등록 설정이 정한다 | AWS · 클러스터 · Grafana 없음 | 그 PR 의 코멘트 하나 |
  | 알람 첫 조사 루틴 | 클라우드(API 호출) | 등록 설정이 정한다 | AWS · 클러스터 · Grafana 없음 | 루틴 세션에만 |

  팀원 · 복구 작업자의 Bash 는 프로젝트 설정(`.claude/settings.json`)의 `allow` · `ask` · `deny` 와 Hook 을 그대로 받는다(새 `allow` 없음). 리드는 기본 권한 모드로 띄우고 팀원은 그 모드를 따라간다. 에이전트 팀(실험 기능)은 프로젝트 설정에서 켜 두지 않고 띄울 때 환경 변수(`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`)로 켠다 — 계속 켤지는 미정이다. 조사 팀원과 루틴은 출제 자료(`scenarios/`, `docs/requirements/final-mission.md`, 제목에 "Part 8" · "최종 미션" 이 있는 PR, 리허설 PR #115 · #116 · #120)를 읽지 않고, 읽었으면 보고에 적는다. 루틴 등록 · 수정 · 실행(`/fire`)과 그 토큰의 보관은 사람이 한다. 클라우드 루틴에는 AWS · 클러스터 · Grafana 자격 증명과 Slack · Jira 커넥터를 주지 않는다. 팀에 거는 Hook 둘은 아래와 같다.

  | Hook | 이벤트 | 막는 것 | 말하지 않는 것 |
  | --- | --- | --- | --- |
  | `task-evidence-gate.py` | TaskCompleted | 조사 태스크(제목이 `[조사]` 로 시작하거나 완료하는 팀원이 조사 팀원)의 설명에 근거의 형태가 없다: 쿼리 + 시간 범위 KST + 데이터소스, `경로:줄`, 백틱 안의 명령 가운데 하나도 없다 | 조사 태스크가 아닌 것(보통 세션의 태스크 포함). 입력을 읽지 못하면 막지 않는 오류 |
  | `teammate-rebuttal-gate.py` | TeammateIdle | 조사 팀원의 결과에 지지 근거는 있는데 "반증을 찾아본 결과" 절이 없다 · `없음` 뿐이다 · 근거가 없다. 같은 팀원은 세 번까지 | 조사 팀원이 아닌 것, 결과가 아직 없는 것(답을 기다리며 쉬는 것), 세 번 뒤 |

  **예외** ("Claude 는 자기 권한 규칙을 고치지 않는다" · "이 파일을 바꿀 때는 PR 로" 의 작성자): 이 작업에 한해 `.claude/settings.json` 에 Hook 두 줄(TaskCompleted · TeammateIdle)을 더하고 `.claude/agents/` · `.claude/rules/` · `.claude/routines/` · `.claude/hooks/` · `CLAUDE.md`(규칙 표 한 줄) · `tests/` 를 바꾸는 PR 을 Claude 가 만든다. 막는 쪽만이다(새 `allow` 없음, `ask` · `deny` · 기존 Hook 은 그대로 — `tests/policy` 구조 검사가 본다). 사람이 리뷰하고 merge 한다(CODEOWNERS). **예외** (Part 7 5-1 "Claude 의 답을 검사하는 Hook 은 두지 않는다"): 두 Hook 은 답이 아니라 태스크의 설명과 팀원의 대화 기록에서 **형태**만 본다. 한 세션의 답 · PR 본문 · 리드의 보고는 검사하지 않는다. **한계**: 두 Hook 은 형태만 본다 — 돌리지 않은 쿼리, 찾아보지 않고 적은 "반증" 은 지난다. 근거가 맞는지는 다른 팀원의 반박과 IC 가 본다. 입력의 필드 이름 · exit 2 의 뜻은 공식 문서(2026-12-23)에서 옮긴 것이고 **실제 에이전트 팀으로는 돌려 보지 않았다**(가짜 입력으로 고정). TaskCompleted 의 입력에는 결과 글이 따로 없어 태스크의 설명을 본다 — 그래서 팀원은 결과를 설명에 먼저 적고 그다음 호출에서 완료로 바꾼다(같은 호출에서 함께 바꾸면 Hook 이 새 설명을 받는지는 문서에 없다). TeammateIdle 의 입력에는 마지막 메시지가 없어 `transcript_path` 의 대화 기록과 완료 Hook 이 남긴 요약(`.claude/logs/team-state/`, Git 에 올리지 않는다)을 본다 — 그 기록이 팀원의 것인지 리드의 것인지는 문서에 없다(**가정**: 팀원의 것. 리드의 것이면 다른 팀원의 반증으로 지날 수 있다). 기존 Hook 과 권한 규칙이 팀원에게도 걸리는지는 문서에 "리드의 allow · deny 규칙 아래에서 돈다" 까지만 있다 — Hook 은 확인 대상이다. 근거를 끝내 대지 못하는 조사 태스크는 횟수 제한 없이 막힌다(비용 상한은 미정 — 리드 · IC 가 멈춘다). 조사 태스크를 알아보는 표시(`[조사]` · 팀원 이름)를 지키는 것, 출제 자료를 읽지 않는 것, 복구 작업자가 실행 계획의 파일만 고치는 것, 리드가 복구 작업자를 워크트리로 띄우는 것(정의의 `isolation` 만으로는 팀이 켜진 세션에서 팀원으로 뜰 수 있다)은 지시뿐이다. 워크트리는 기본 브랜치에서 시작할 수 있어 복구 작업자가 `origin/part3` 에서 작업 브랜치를 만든다. 클라우드 루틴은 승인 창 없이 돈다(리허설) — approve · push · 다른 곳에 쓰지 않는 것은 프롬프트뿐이고, 단단한 층은 등록할 때 커넥터 · 자격 증명을 빼는 것과 `part3` 의 브랜치 보호(미정)다. 루틴이 이 저장소의 Hook · 권한 규칙을 받는지는 확인하지 못했다. 루틴의 등록 프롬프트는 `origin/part3` 의 파일을 읽게 했다(PR 이 프롬프트 파일을 바꿔도 그 PR 의 리뷰에는 쓰이지 않는다) — 다만 클라우드 세션은 PR head 의 `CLAUDE.md` 를 읽을 수 있다. 조회 역할로는 Argo CD Application · `kubectl top` 이 되지 않는다(위 Claude 전용 역할의 한계 그대로). **적용 뒤 사람이 확인한다**: ① 새 세션의 `/memory` 에 `ai-ops-team.md` 가 보인다 ② 팀을 띄워 조사 팀원에게 근거 없이 완료하게 시키면 막히고 `./scripts/guardrail-report.sh` 에 `task-evidence-gate` 줄이 생긴다 ③ 지지 근거만 낸 팀원이 쉬지 못하고 되돌아온다 ④ 팀원에게 `kubectl get secret …` · `part3` push 를 시키면 기존 Hook 이 거부한다 ⑤ 복구 작업자가 워크트리에서 뜨고 `origin/part3` 위에 브랜치를 만든다 ⑥ 루틴 둘을 등록해 시험 PR 하나 · `/fire` 한 번으로 "쓰는 곳" 이 표와 같은지 본다. 하나라도 다르면 이 항목과 `docs/security/guardrails.md` 8장을 고친다. 요청자가 정한 것은 역할 여덟과 실행 위치 · 권한, 팀원마다의 다섯 가지, 출제 자료의 범위, 같은 정의를 서브에이전트 · 팀원으로 쓰는 것, 서로 반박하는 것, 리드의 권한 모드, 루틴 프롬프트를 저장소에 두고 등록은 사람이 하는 것, Hook 둘이 막는 것과 테스트, 하지 않는 것이다. 역할 정의의 이름, 팀 규칙 파일을 따로 둔 것(늘 읽힌다)과 루틴 프롬프트의 자리(`.claude/routines/`), 결과 형식과 "반증을 지지 근거보다 먼저 적는다", 조사 태스크를 알아보는 표시, 근거의 형태 셋과 명령 · 확장자의 목록, 반증 절의 세 판정과 빈 말의 목록, 세 번 제한, 상태 폴더와 환경 변수(`AI_OPS_TEAM_STATE`, 테스트용), 두 Hook 의 막은 것을 판정 기록에 `block` 으로 남기는 것, 판정 못 하면 막지 않는 것, 공용 모듈(`teamcheck.py`), 관측 조사에게 준 Grafana 도구 15개, 인프라 조사에게 `terraform show` · `aws sts get-caller-identity` 를 쓰지 않게 한 것, 복구 작업자가 스펙 · 보호 장치 파일을 고치지 않고 Drift 를 되돌리는 쪽이면 PR 없이 순서만 돌려주는 것, 루틴의 코멘트 · 결과 형식과 등록할 때 붙여 넣는 글, 에이전트 팀을 프로젝트 설정에서 켜지 않은 것, 정책 테스트의 구조 검사 13개는 구현에서 정한 값이며 승인자가 PR 에서 확인한다. 승인자: 기입 필요 (PR 에서 승인자가 채운다)
- **예외** (7장 "토큰은 사람이 발급" · 팀 규칙 6 번): Headless 실행 틀(`scripts/headless/run.sh`, 셸)은 사람이 없는 시각에 Grafana port-forward 를 열고 `scripts/grafana-sa-token.sh` 로 Viewer 토큰을 발급한다. 이 스크립트는 Secret `observability/grafana-admin` 을 읽는다. 읽는 것은 Claude 가 아니라 틀이고, 토큰은 틀의 변수와 Claude 프로세스의 환경 변수로만 Grafana MCP 에 전달한다(파일 · 로그 · 감사 로그에 남기지 않는다. 만료 15분). Claude 가 환경 변수를 읽지 못하게 Bash 를 위 한 형태로 막는다. 대화형 세션의 토큰은 지금처럼 사람이 발급한다. 승인자: @TeddySB2

## 5. 완료 증거

| 확인 | 기준 (명령과 기대값) |
| --- | --- |
| 배포 | `argocd app get kube-prometheus-stack`, `argocd app get loki`, `argocd app get tempo` → 셋 다 Sync `Synced`, Health `Healthy` (AppProject `observability`, `gitops/apps`)<br>`kubectl -n observability get pod` → 전부 `Running`, RESTARTS 가 10분간 증가하지 않음<br>`kubectl -n otel-demo-dev get deploy jaeger prometheus grafana opensearch` → 넷 다 `NotFound` (내장 백엔드 꺼짐)<br>`kubectl get pvc -A` → 빈 결과<br>`argocd app get otel-demo-dev` → 여전히 `Synced` · `Healthy`, `tests/smoke.sh` 통과 (Demo 를 깨뜨리지 않았다) |
| 신호 (관측된다) | `tests/signals.sh` 통과. load-generator 가 계속 만드는 주문을 쓴다. 각 단계는 port-forward 된 HTTP API 로 확인하고 exit code 로 판정한다:<br>1. **메트릭**: Prometheus 에 checkout `PlaceOrder` 서버 span 의 호출 수(9장 SLI 분모)가 있고 5분 전보다 늘어남<br>2. **트레이스**: Tempo 에서 최근 15분 `service.name=checkout` · span 이름 `PlaceOrder` 로 검색 → 1건 이상. 그 트레이스에 `frontend`, `checkout`, `payment` 서비스의 span 이 모두 들어 있음<br>3. **로그**: 2 에서 얻은 trace_id 로 Loki 를 검색(`checkout` 또는 `payment` 서비스) → 1줄 이상. 같은 trace_id 로 메트릭 → 트레이스 → 로그가 이어짐<br>4. **민감 정보**: 2 의 트레이스 속성과 3 의 로그에 `demo.payment.card_number` 원문(`****-****-****-` 로 시작하지 않는 16자리)이 없음<br>5. **Grafana**: 인증 없이 `GET /api/dashboards/home` → `401`. 로그인 후 "결제 여정" 대시보드가 Git 에서 provisioning 됨(`kubectl -n observability get cm -l grafana_dashboard=1` 에 해당 ConfigMap 존재)<br>6. **파이프라인**: Collector 자체 메트릭에서 exporter 전송 실패가 10분간 0 (7장 C 의 지표) |
| 대시보드 · 알람 (2-3) | PR 전: 대시보드의 **모든 패널 쿼리**를 Grafana MCP 로 실행해 데이터가 있는지 확인하고, 없는 패널은 이유(수집 안 됨 · 대상 없음)를 PR 에 적는다<br>PR 전: `./tests/alerts/run.sh` 통과 (① 50% 계속 → 20분 뒤 14.4배 단계 울림 ② 2분 튐 → 안 울림 ③ 3% 계속 → 16시간 뒤 2배 단계 울림 ④ 이력 10분뿐일 때 50% → 세 단계가 7분 안에 울림, 한계)<br>배포 뒤: `kubectl -n observability get cm -l grafana_dashboard=1` → 결제 여정 · 아침 점검 2개<br>`kubectl -n observability get prometheusrule` → 주문 실패 알람 1개(`order-failure`, 룰 3개), Prometheus `/api/v1/rules` 에 로드됨<br>사람이 `paymentFailure 50%` 를 켠 상태에서 `ALERTS{alertname="OrderFailureRateHigh", burn_rate="14.4"}` 가 pending → firing (정상 이력이 1시간 이상이면 약 20분. Prometheus 재시작 직후면 더 빠르고 다른 단계도 함께 뜬다), 끄면 14.4배 단계는 5분 안에 해제 (6배 · 2배 단계가 떠 있었다면 짧은 창이 내려올 때까지 각각 최대 30분 · 2시간) |
| 기준선 | 신호 확인 뒤 장애 없는 상태에서 30분 이상 측정해 10장에 적는다. 측정값 · 쿼리 · 시간 범위를 함께 남긴다 |
| 실패 대응 (사람이 주입) | 승인자가 `scenarios/flag.sh paymentFailure <variant>` 실행 →<br>5분 안에 대시보드의 주문 실패율이 오르고, Tempo 에서 `payment` 의 `Charge` span 이 `ERROR` 인 트레이스가 보이고, 그 trace_id 로 payment 로그가 나온다<br>Claude 는 읽기 전용 조회만으로 "payment" 를 원인 서비스로 지목하고 쿼리 · 시간 범위 · 데이터소스를 근거로 붙인다<br>`scenarios/flag.sh paymentFailure off` 뒤 5분 안에 실패율이 기준선으로 돌아오고 `tests/smoke.sh` · `tests/signals.sh` 가 다시 통과<br>관측 스택 자체가 깨지면 revert PR 로 되돌리고 위 "배포" · "신호" 를 다시 통과 |
| 종료 | `specs/eks-demo.md` 의 종료 기준을 따른다. 관측 스택은 PVC · LB 를 만들지 않으므로 destroy 뒤 잔여 리소스를 더하지 않는다 |

## 6. 승인자

| 변경 | 승인자 |
| --- | --- |
| 스펙 · 팀 규칙 · `gitops/apps` 변경 (CODEOWNERS) | @TeddySB2 |
| Grafana admin Secret 직접 생성 (예외) | @TeddySB2 |
| 장애 주입 실행 (예외) | @TeddySB2 |
| Demo 보조 백엔드(firepit 등) 끄기 | @TeddySB2 |
| 주문 실패 알람 1개 — SLO burn-rate 3단계 (예외, 3장 · 4장) | @TeddySB2 |
| 알람 등급 · 수신처 · 그 밖의 알람 지표 | 미정 (알람 정책 회의) |
| 월 예산 상한 · 알림 대상 | 미정 |
| Claude 의 Slack 사용 범위 (4장 Slack: 쓰기 `#ops-daily` 만, 보내기 · 읽기 매번 승인) | @TeddySB2 |
| Claude 의 Jira 사용 범위 (4장 Jira: `OPS` 만, 조회 허용, 이슈 만들기 · 댓글 매번 승인) | @TeddySB2 |
| SEV3 · SEV4 Jira 이슈의 승인 없는 등록 (4장 Jira 2-2: Hook 의 중요도 분기 · 거부 조건) | 기입 필요 (PR 에서 승인자가 채운다) |
| 주간 운영 리포트 계약 (`docs/reports/CONTRACT.md`: 항목 · 출처 · 이상 기준과 9장의 구현에서 정한 값) | 기입 필요 (PR 에서 승인자가 채운다) |
| 주간 리포트 Skill 의 권한 (4장 주간 리포트: `aws ce get-cost-and-usage` · `jq` 허용, 리포트 파일 PR) | 기입 필요 (PR 에서 승인자가 채운다) |
| FinOps Agent 의 도구 · 쓰기 범위 (4장 FinOps Agent: Prometheus 조회 · 검증 명령 포함) | 기입 필요 (PR 에서 승인자가 채운다) |
| 개선 PR 리뷰어의 도구 · 판정 기준 (4장 개선 PR 리뷰어: `Bash` · `reliability-reviewer` 의 클러스터 · Prometheus 조회 포함) | 기입 필요 (PR 에서 승인자가 채운다) |
| 아침 점검 판정 기준 · 에스컬레이션 (Slack 멘션, GitHub Issue 생성 — 4장) | @TeddySB2 |
| 아침 점검 정기 실행(Headless): 허용 도구 · 한도 · 시각, 실행 틀의 토큰 발급 (예외 — 4장) | @TeddySB2 |
| 주간 리포트 정기 실행(Headless): 틀이 실행하는 수집 명령 · Claude 의 허용 도구 · 한도 (4장 Headless — 주간 리포트) | 기입 필요 (PR 에서 승인자가 채운다) |
| 정책표와 권한 설정 맞추기 (4장 정책표: Claude 가 `.claude/settings.json` · CODEOWNERS 를 좁히는 PR 을 만든다 — 예외) | @TeddySB2 |
| 공개 Security Group 게이트 (4장 게이트: 판정 기준의 구현에서 정한 값, Hook 을 설정에 거는 변경 — 예외) | 기입 필요 (PR 에서 승인자가 채운다) |
| Claude 전용 역할 (4장 Claude 전용 역할: 권한 목록 · Resource `*` 예외 · 구현에서 정한 값, apply) | 기입 필요 (PR 에서 승인자가 채운다) |
| 조회 역할에 `nodes` · `metrics.k8s.io` · CRD 읽기를 더할지 | 미정 |
| 프롬프트 입력 데이터 분류 (4장 프롬프트 데이터 분류: 등급의 구현에서 정한 값 · 표준 대응 · 4-2 의 순서) | 기입 필요 (PR 에서 승인자가 채운다) |
| Secret 전달 (4장 Secret 전달: Hook 이 막는 것의 구현에서 정한 값 · 키체인 절차, Claude 가 설정 · Hook · `.mcp.json` 을 좁히는 PR 을 만든다 — 예외) | 기입 필요 (PR 에서 승인자가 채운다) |
| 가드레일 코드화 (4장 가드레일: Hook 셋이 막는 것의 구현에서 정한 값 · Headless 프롬프트 파일 목록, Claude 가 `CLAUDE.md` · `.claude/` · CI · `tests/` 를 바꾸는 PR 을 만든다 — 예외) | 기입 필요 (PR 에서 승인자가 채운다) |
| 위임 확대 (4장 위임 확대: 작업 브랜치 `git push` 의 허용 — Claude 가 `allow` 한 줄을 더하는 PR 을 만든다 — 예외. 증거 E3 가 장치만 있는 채로 넓히는 것, 구현에서 정한 값) | 기입 필요 (PR 에서 승인자가 채운다) |
| `docs/security/delegation.md` 후보 표의 결정 칸(그 밖의 "승인" 동작을 넓힐지), 판정 기록을 다시 보는 주기 · 담당 | 미정 |
| CI(`Guardrails`)를 merge 를 막는 필수 검사로 걸지, `part3` 의 브랜치 보호 | 미정 |
| AI 운영 팀 (4장 AI 운영 팀: 역할 정의 · 팀 규칙 · 루틴 프롬프트의 구현에서 정한 값, Claude 가 Hook 두 줄을 설정에 걸고 `CLAUDE.md` · `.claude/` · `tests/` 를 바꾸는 PR 을 만든다 — 예외) | 기입 필요 (PR 에서 승인자가 채운다) |
| 클라우드 루틴 둘의 등록(트리거 · 저장소 · 커넥터 · 환경)과 알람 첫 조사 루틴의 토큰 보관 | 기입 필요 (등록하는 사람) |
| 에이전트 팀을 계속 켜 둘지, 팀원의 모델 · 비용 상한, 주문 지연(SLI-2) 알람, Alertmanager → 루틴 연결 | 미정 (최종 미션의 리뷰 1-3 뒤 IC) |

## 7. 먼저 답할 운영 질문

대시보드 · (추후) 알람 · Claude 조회의 출발점. 각 질문은 "어느 신호 · 어느 데이터소스로 답하는가" 를 같이 적는다.
메트릭 이름은 구현 PR 에서 실제 수집된 이름으로 고친다(가정 표시).

**A. 결제 여정 (대시보드 1면)**

| 질문 | 신호 · 데이터소스 |
| --- | --- |
| A1. 지금 주문이 되는가 | 최근 5분 주문 성공률(9장 SLI-1) — Prometheus |
| A2. 얼마나 느린가 | 최근 5분 주문 p95 (9장 SLI-2), 목표선 1초 — Prometheus |
| A3. 어디서 깨졌는가 | 8장 호출 경로의 서비스별 ERROR span 비율과 p95 (payment · cart · product-catalog · currency · shipping · email · kafka) — Prometheus(span_metrics). 하나 골라 Tempo 로 이동 |
| A4. 사용자 탓인가 시스템 탓인가 | frontend `POST /api/checkout` 서버 span 의 ERROR(=5xx) 와 그 외(2xx · 4xx)를 나눠 본다 — Prometheus(span_metrics). 5xx 만 SLI 실패다. **한계**: span_metrics 기본 디멘션에 HTTP 상태 코드가 없고 frontend 의 `http_server_request_duration_seconds` 에는 route 라벨이 없어 4xx 를 2xx 와 가르지 못한다. 가르려면 커넥터에 `http.response.status_code` 디멘션을 더해야 한다(8장 "그대로 유지" 와 충돌 → 별도 승인) |
| A5. 주문이 끝까지 처리됐는가 | kafka `orders` 토픽 적재(lag)와 accounting · fraud-detection 의 소비 — Prometheus(Collector `kafkametrics` 수신기) |
| A6. 결제 실패 플래그가 켜져 있나 | `scenarios/flag.sh --list` (사람). flagd 상태는 메트릭으로 안 나오므로 조회 절차에 넣는다 |

**B. 아침 점검 (매일 같은 순서)**

| 질문 | 신호 · 데이터소스 |
| --- | --- |
| B1. 지난 24시간 재시작한 Pod 는 | `kube_pod_container_status_restarts_total` 증가분 상위 — kube-state-metrics |
| B2. NotReady 노드 · Pending Pod · OOMKilled 가 있나 | `kube_node_status_condition`, `kube_pod_status_phase`, `kube_pod_container_status_last_terminated_reason` — kube-state-metrics |
| B3. 노드 CPU · 메모리 여유와 HPA 상태 | node-exporter, `kube_horizontalpodautoscaler_status_current_replicas` — Prometheus |
| B4. 주문 실패율 · p95 가 기준선(10장) 안인가 | A1 · A2 를 24시간 범위로 |

**C. 수집 파이프라인 자체 (데이터가 없을 때 먼저 의심)**

| 질문 | 신호 · 데이터소스 |
| --- | --- |
| C1. Collector 가 받고 내보내는가 | `otelcol_exporter_sent_{spans,metric_points,log_records}_total`, `otelcol_exporter_send_failed_{spans,metric_points,log_records}_total`(라벨 `exporter`), `otelcol_exporter_queue_size` — Collector(contrib 0.160.0) 자체 메트릭. 이름은 Demo 내장 Prometheus 에서 확인했다(구현 PR) |
| C2. Prometheus · Loki · Tempo 가 받고 있는가 | 각 백엔드의 ingest 메트릭과 Prometheus `up` — Prometheus |
| C3. 마지막 데이터가 언제인가 | A1 분모의 최신 샘플 시각, Tempo 최근 트레이스 시각, Loki 최근 로그 시각 — 각 API |

**D. 언제부터 · 직전에 무엇이 바뀌었나**

| 질문 | 신호 · 데이터소스 |
| --- | --- |
| D1. 언제부터 나빠졌나 | A1 · A2 그래프의 변곡점 시각 |
| D2. 그 직전 배포가 있었나 | `argocd app history otel-demo-dev`, `kubectl -n otel-demo-dev rollout history deploy/<svc>`, `kube_deployment_status_observed_generation` 변화 |
| D3. 플래그가 바뀌었나 | A6. flagd 는 emptyDir 파일이라 Git 에 흔적이 없다. 주입한 사람이 시각과 플래그를 PR 또는 이슈에 남긴다 |
| D4. 노드 · HPA 가 움직였나 | `kube_node_created`, HPA 이벤트, `kubectl get events -n otel-demo-dev --sort-by=.lastTimestamp` |

**Claude 의 조회 규칙**
- 경로: Grafana MCP(`.mcp.json`, Viewer 서비스 계정 토큰 · 쓰기 도구 없음)로 조회한다. 토큰은 사람이 `scripts/grafana-sa-token.sh --keychain` 으로 발급해 macOS 키체인에 넣는다(셸 환경 변수 · 파일 · Git 에 남기지 않음. Part 7 4-2). `.mcp.json` 이 실행하는 `scripts/mcp/grafana.sh` 가 키체인에서 읽어 MCP 서버에만 넘긴다. 정기 실행(Headless)에서는 실행 틀이 발급한다(4장 예외). 검증 스크립트(`tests/signals.sh`)는 지금처럼 port-forward 된 HTTP API 를 쓴다.
- 순서: A1/A2(메트릭) → A3 으로 서비스 좁히기 → Tempo 에서 ERROR span 과 trace_id → 그 trace_id 로 Loki. 항상 C 를 먼저 배제한다(데이터가 없는 것과 장애를 구분).
- 답 형식: 결론 한 줄 + 근거(쿼리 원문, 시간 범위, 데이터소스, 결과 수치). 근거 없는 추정은 "가정" 이라고 쓴다.

## 8. 결제 여정의 호출 경로와 수집 지점

차트 0.42.1 의 `components.checkout.env`(CART_ADDR · CURRENCY_ADDR · EMAIL_ADDR · PAYMENT_ADDR · PRODUCT_CATALOG_ADDR · SHIPPING_ADDR · KAFKA_ADDR) 와 `components.frontend.env`(CHECKOUT_ADDR) 에서 확인한 경로다.
span 이름은 구현 PR 에서 Demo 내장 Prometheus 의 span_metrics(`traces_span_metrics_calls_total` 의 `span_name`)로 확인했다.
서버 span 이름이 아래 그림과 다른 것: cart `POST /oteldemo.CartService/GetCart` · `POST /oteldemo.CartService/EmptyCart`, shipping `POST /get-quote` · `POST /ship-order`, email `POST /send_order_confirmation`, kafka 적재는 checkout 의 producer span `publish orders`.
checkout `oteldemo.CheckoutService/PlaceOrder`, payment `oteldemo.PaymentService/Charge`, frontend `POST /api/checkout` 은 그림과 같다.

```
사용자 / load-generator (Locust, LOCUST_HOST=http://frontend-proxy:8080)
  └─ frontend-proxy (Envoy :8080)                         HTTP, 접근 로그
      └─ frontend (Next.js)  POST /api/checkout            HTTP 서버 span  ← A4 (4xx/5xx 구분)
          └─ checkout (Go)   oteldemo.CheckoutService/PlaceOrder   gRPC 서버 span  ← SLI-1 · SLI-2 측정점
              ├─ cart              GetCart → (끝에) EmptyCart        gRPC
              ├─ product-catalog   GetProduct (상품마다)             gRPC   ← productCatalogFailure
              ├─ currency          Convert                            gRPC
              ├─ shipping          GetQuote → ShipOrder (HTTP)        HTTP   ← intlShippingSlowdown
              ├─ payment           oteldemo.PaymentService/Charge    gRPC   ← paymentFailure · paymentUnreachable
              ├─ email             SendOrderConfirmation (HTTP)       HTTP   ← emailMemoryLeak
              └─ kafka  topic orders  (produce)                       ← kafkaQueueProblems
                  ├─ accounting       (consume, 비동기)
                  └─ fraud-detection  (consume, 비동기)
```

- 동기 경로(frontend → checkout → 하위 6개)가 주문 성공 · 지연을 결정한다. kafka 이후는 비동기라 SLI 에 넣지 않고 A5 로 따로 본다.
- checkout · payment 는 차트에서 `service.criticality=critical` 로 표시된 서비스다(`OTEL_RESOURCE_ATTRIBUTES_EXTRA`). 대시보드에서 이 둘을 맨 위에 둔다.
- 장바구니 단계(상품 조회 · 담기)는 `tests/smoke.sh` 가 이미 검사한다. 이 스펙은 그 다음 단계인 주문 확정을 다룬다.

**신호별 수집 지점** (모두 Demo Collector `otel-collector` 를 거친다. 애플리케이션은 이미 OTLP 로 보내고 있어 코드 수정이 없다)

| 신호 | 어디서 나오나 | Collector 처리 | 보내는 곳 (변경 후) |
| --- | --- | --- | --- |
| 트레이스 | 각 서비스 SDK → OTLP(4317/4318) | `transform/sanitize_spans` · `transform/redact_sensitive_data` · `redaction` 유지 | Tempo (지금은 jaeger) |
| 메트릭 (앱) | 각 서비스 SDK → OTLP, Collector `kafkametrics` · `prometheus/ad` 수신기 | 그대로 | Prometheus (지금은 내장 prometheus 의 OTLP 수신) |
| 메트릭 (span 기반) | Collector `span_metrics` 커넥터가 트레이스에서 생성. 디멘션 service.name · span.name · span.kind · status.code (기본값, 라벨 `service_name` · `span_name` · `span_kind` · `status_code` 로 확인) | 그대로 유지. SLI 의 원천 | Prometheus |
| 메트릭 (클러스터) | kube-state-metrics · node-exporter · kubelet (kube-prometheus-stack) | — | Prometheus |
| 로그 | 각 서비스 SDK → OTLP 로그(trace_id · span_id 포함) | `transform/sanitize_logs` 유지 | Loki (지금은 opensearch) |

Collector 의 Prometheus 전송 방식은 OTLP 수신(`otlp_http/prometheus` → kube-prometheus-stack Prometheus 의 `enableOTLPReceiver`, Demo 내장 prometheus 와 같은 `promote_resource_attributes` 목록)이다.
span_metrics 메트릭 이름은 `traces_span_metrics_calls_total` · `traces_span_metrics_duration_milliseconds_bucket`(라벨 `service_name` · `span_name` · `span_kind` · `status_code`)로 Demo 내장 Prometheus 에서 확인했다(구현 PR). 새 Prometheus 도 같은 기본 번역 규칙을 쓰므로 9장 쿼리를 그대로 쓴다.

## 9. SLI 정의 (목표치를 재는 방법)

측정점은 **checkout 서비스의 `oteldemo.CheckoutService/PlaceOrder` 서버 span** 하나다. frontend 가 아닌 이유: Next.js 라우트 span 이름은 계측 버전에 따라 바뀌지만 gRPC 메서드 이름은 proto 에 고정돼 있고, 결제 실패를 가장 가까이서 본다. frontend 의 `POST /api/checkout` 5xx 는 보조 지표(A4)로 함께 본다.

| SLI | 정의 | 목표 (결제 서비스 오너 합의) |
| --- | --- | --- |
| SLI-1 주문 가용성 | 분모: `service.name="checkout"`, `span.name="oteldemo.CheckoutService/PlaceOrder"`, `span.kind="SPAN_KIND_SERVER"` 인 span 수<br>분자: 그 중 `status.code != "STATUS_CODE_ERROR"` 인 span 수<br>실패로 보는 것: checkout 이 PlaceOrder 를 ERROR 로 끝낸 모든 경우(payment 거절 · 하위 서비스 불가 · 타임아웃). 사용자 입력 오류로 frontend 가 4xx 를 돌려주고 checkout 까지 오지 않은 요청은 분모에 들어가지 않는다 | 30일 창 99% (dev 보존이 2일이라 30일은 못 잰다. 대시보드는 5분 · 1시간 · 24시간 창을 보이고, 30일은 목표 정의로만 둔다) |
| SLI-2 주문 지연 | 같은 span 의 duration 히스토그램에서 p95. 성공 · 실패를 가르지 않는다(실패도 사용자가 기다린 시간이다) | p95 1초 미만 (대시보드로만 본다. 알람은 걸지 않는다) |

- 쿼리(이름은 8장 끝에서 확인. 대시보드 `gitops/manifests/observability/payment-journey-dashboard.yaml` 과 `tests/signals.sh` 가 이 쿼리를 쓴다):
  - SLI-1 = `1 - sum(rate(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER", status_code="STATUS_CODE_ERROR"}[5m])) / sum(rate(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[5m]))`
  - SLI-2 = `histogram_quantile(0.95, sum by (le) (rate(traces_span_metrics_duration_milliseconds_bucket{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[5m])))`
- span_metrics 기본 히스토그램 버킷에 1초 경계(`le="1000"`)가 있음을 Demo 내장 Prometheus 에서 확인했다(구현 PR). 버킷: 2 · 4 · 6 · 8 · 10 · 50 · 100 · 200 · 400 · 800 · 1000 · 1400 · 2000 · 5000 · 10000 · 15000 ms.
- 트래픽: load-generator 가 5명(`LOCUST_USERS=5`)으로 주문을 계속 만든다. 분모가 5분에 0 이면 "주문 없음" 으로 표시하고 가용성을 100% 로 그리지 않는다.

## 10. 기준선 (측정 후 채운다)

스택을 올리고 `tests/signals.sh` 가 통과한 뒤, 장애 주입이 없는 상태에서 30분 이상 재서 적는다. 기준선이 목표에 못 미치면 목표를 바꾸기 전에 원인부터 본다.

| 항목 | 값 | 측정 | 쿼리 · 시간 범위 · 데이터소스 |
| --- | --- | --- | --- |
| 주문 실패율 (SLI-1 의 1 − 값) | 0% (주문 약 103건 중 ERROR 0건. `status_code="STATUS_CODE_ERROR"` 시계열 자체가 없음) | 2026-11-15 · Claude (읽기 전용 조회, 요청 @TeddySB2) | 9장 SLI-1 쿼리의 창을 `[30m]` 으로. 분모 `sum(increase(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[30m]))` = 103.4 · 19:58:50 ~ 20:28:50 KST · Prometheus |
| 주문 p95 (SLI-2) | 48ms (p50 30ms). 30분간 모든 주문이 10 ~ 50ms 버킷에 들어가 버킷 안 보간값이다. "50ms 이하" 로 읽는다. 목표 1초 대비 여유 큼 | 위와 같음 | 9장 SLI-2 쿼리의 창을 `[30m]` 으로 (p50 은 `0.50`) · 같은 30분 · Prometheus |
| 주문 처리량 (PlaceOrder/분) | 3.45건/분 (같은 시각 1시간 창 2.95건/분) | 위와 같음 | `sum(rate(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[30m])) * 60` · 같은 30분 · Prometheus |
| 하위 서비스별 p95 (payment · cart · product-catalog · currency · shipping · email) | product-catalog 43.1ms · shipping 6.9ms · cart 4.7ms · email 4.0ms · payment 2.0ms · currency 1.9ms (ERROR span 0건). 서비스의 서버 span 전체 기준이라 주문 외 호출도 포함한다(대시보드 A3 패널과 같은 쿼리) | 위와 같음 | `histogram_quantile(0.95, sum by (le, service_name) (rate(traces_span_metrics_duration_milliseconds_bucket{service_name=~"payment\|cart\|product-catalog\|currency\|shipping\|email", span_kind="SPAN_KIND_SERVER"}[30m])))` · 같은 30분 · Prometheus |
| 관측 스택 자원 (requests 합계 · 노드 여유) | requests 합계 CPU 550m · 메모리 1956Mi, 메모리 limits 합계 6216Mi (CPU limit 없음), 실제 사용 54m · 1823Mi<br>노드 여유(allocatable 3920m · 약 14.4Gi 기준 requests): `ip-10-30-25-89` CPU 20% · 메모리 31%, `ip-10-30-34-57` CPU 15% · 메모리 34%<br>노드 실제 사용: CPU 16% · 메모리 36%, CPU 4% · 메모리 24% | 2026-11-15 20:28 KST · 위와 같음 | `kubectl top node`, `kubectl -n observability top pod`, `kubectl -n observability get pod -o json`(컨테이너 requests/limits 합), `kubectl describe nodes`(Allocated resources). PR #40(Grafana 메모리 한도 1Gi) 반영 뒤의 값 |

측정 조건과 한계 (2026-11-15)
- 측정 전 `tests/signals.sh` · `tests/smoke.sh` 통과(19:54 KST). 수치는 Prometheus 를 평가 시각 20:28:50 KST 로 조회한 값이다. `increase()` 는 외삽이라 건수가 정수가 아니다.
- 장애 주입 여부: 측정 창과 그 이전 2일(Prometheus 보존 전체) 동안 PlaceOrder ERROR 시계열이 없다. `scenarios/flag.sh --list` 는 사람이 실행하는 절차라 확인하지 않았다 — 플래그가 모두 꺼져 있었다는 것은 **가정**이다.
- 측정 창 안에 Grafana 가 OOMKilled 로 4회 재시작(20:08 ~ 20:13)했고 PR #40 으로 20:17 에 교체됐다. Grafana 는 주문 경로에 없고 직전 30분(19:26 ~ 19:56, p95 49ms · 실패 0건 · 2.55건/분)과 수치가 같아 주문 기준선에는 영향이 없다고 본다. 자원 행은 교체 뒤의 값이다.
- 처리량은 load-generator(Locust 5명)의 무작위 동작에 따라 창마다 달라진다(24시간 창 4.77건/분, 19:56 측정).

## 11. 구현 위치 (디렉터리 수준)

파일 이름 · values 키 · 차트 버전은 구현 PR 에서 정한다. 차트 값의 키는 추측하지 않고 각 차트의 values.yaml 에서 확인한다(`gitops/CLAUDE.md`).

| 무엇 | 어디 | 관리 주체 |
| --- | --- | --- |
| AppProject `observability`, kube-prometheus-stack · Loki · Tempo Application | `gitops/apps` | GitOps (Argo CD). CODEOWNERS 승인 |
| 세 차트의 values (보존 기간 · emptyDir · Grafana 로그인 · 데이터소스 provisioning) | `gitops/values/observability` | GitOps |
| 결제 여정 · 아침 점검 대시보드(JSON ConfigMap), 주문 실패 알람 룰(PrometheusRule, 라벨 `release: kube-prometheus-stack`) | `gitops/manifests/observability` | GitOps |
| Demo Collector exporter 변경, 내장 백엔드 끄기 | `gitops/values/otel-demo` (dev 값. prod 값은 건드리지 않는다) | GitOps |
| 신호 검증 스크립트 · 알람 단위 테스트 · Hook 단위 테스트 | `tests/signals.sh` · `tests/alerts` · `tests/hooks` | 저장소 |
| 공개 Security Group 게이트 (plan 게이트 · apply 묶음 · Hook · 테스트) | `scripts/gate` · `.claude/hooks/sg-change-gate.py` · `tests/gate` | 저장소. CODEOWNERS 승인 |
| 장애 공유 Skill · 중요도 분기 Hook | `.claude/skills/incident-share` · `.claude/hooks/incident-share-gate.py` | 저장소. CODEOWNERS 승인 |
| 주간 운영 리포트 계약 · 리포트 파일 | `docs/reports/CONTRACT.md` · `docs/reports/weekly` | 저장소 |
| 주간 운영 리포트 Skill | `.claude/skills/weekly-report` | 저장소. CODEOWNERS 승인 |
| 주간 리포트 정기 실행 (작업 정의 · 프롬프트 · 수집 스크립트 · launchd 예시) | `scripts/headless` | 저장소 |
| FinOps Agent 정의 · 절감 리포트 | `.claude/agents/finops.md` · `docs/finops/reports` | 저장소. 에이전트 정의는 CODEOWNERS 승인 |
| 개선 PR 리뷰어 정의 (Security · Reliability) | `.claude/agents/security-reviewer.md` · `.claude/agents/reliability-reviewer.md` | 저장소. CODEOWNERS 승인 |
| Claude 전용 역할 · EKS 접근 항목 (조회 · 계획) | `infra/cluster/claude-iam.tf` · `infra/cluster/eks.tf` | Terraform. CODEOWNERS 승인. apply 는 사람 |
| Claude 전용 역할의 권한 근거 · 쓰는 방법 · 확인 | `docs/security/agent-iam.md` | 저장소 |
| Claude 행위 감사와 추적 (세 기록 · 잇는 절차 · 켤 때의 설계) | `docs/security/agent-audit.md` | 저장소 |
| AI 운영 위협 모델 | `docs/security/threat-model.md` | 저장소 |
| 위임 수준별 방어 체계 | `docs/security/defense-by-level.md` | 저장소 |
| 허용 · 승인 · 차단 정책표 · 정책 테스트 | `docs/security/approval-policy.md` · `tests/policy` | 저장소. CODEOWNERS 승인(`tests/`) |
| 프롬프트 입력 데이터 분류 (등급 · 입구별 막는 것과 빈틈) | `docs/security/prompt-data.md` | 저장소 |
| 비밀을 꺼내는 명령을 막는 Hook · Grafana MCP 실행 스크립트(키체인 → 서버) | `.claude/hooks/secret-read-gate.py` · `scripts/mcp/grafana.sh` | 저장소. CODEOWNERS 승인 |
| 가드레일 목록 (규칙마다 지키는 층 · 테스트 · 남은 빈틈) | `docs/security/guardrails.md` | 저장소 |
| 주제별 팀 규칙 (관측 · 장애 대응 · Slack · Jira · 가드레일 · 보호 장치 파일) | `.claude/rules` | 저장소. CODEOWNERS 승인 |
| 가드레일 Hook (H1 · H2 · H3) · 공용 명령 파서 | `.claude/hooks/protected-write-gate.py` · `outbound-secret-gate.py` · `deploy-branch-push-gate.py` · `cmdparse.py` | 저장소. CODEOWNERS 승인 |
| PR 전 점검 Skill | `.claude/skills/guardrail-check` | 저장소. CODEOWNERS 승인 |
| 가드레일 테스트 CI (`tests/hooks` · `tests/policy` · `tests/gate`) | `.github/workflows/guardrails.yaml` | CI. CODEOWNERS 승인 |
| 위임 확대 기준 · 후보 표 · 되돌리는 조건 | `docs/security/delegation.md` | 저장소. 결정 칸은 사람 |
| Hook 판정 기록 (기록 모듈 · 세는 스크립트). 기록 파일은 `.claude/logs/`(Git 에 올리지 않는다) | `.claude/hooks/declog.py` · `scripts/guardrail-report.sh` | 저장소. CODEOWNERS 승인 |
| AI 운영 팀의 역할 정의 (조사 팀원 셋 · 복구 작업자) · 팀 규칙 | `.claude/agents/*-investigator.md` · `recovery-worker.md` · `.claude/rules/ai-ops-team.md` | 저장소. CODEOWNERS 승인 |
| 클라우드 루틴의 프롬프트 (PR 리뷰 · 알람 첫 조사) · 등록 방법. 등록은 claude.ai 의 루틴 화면 | `.claude/routines` | 프롬프트는 저장소(CODEOWNERS 승인). 등록 · 실행은 사람 |
| 팀에 거는 Hook (조사 태스크의 근거 · 쉴 때의 반증) · 공용 모듈. 상태는 `.claude/logs/team-state/`(Git 에 올리지 않는다) | `.claude/hooks/task-evidence-gate.py` · `teammate-rebuttal-gate.py` · `teamcheck.py` | 저장소. CODEOWNERS 승인 |
| Grafana admin Secret | 클러스터 `observability/grafana-admin` | 사람 (예외, 4장) |

구현 PR 의 검증(팀 규칙 완료 조건): YAML 파싱, 세 차트와 Demo 차트의 `helm template` 렌더링, `kubeconform`. Demo 렌더링 명령은 `gitops/CLAUDE.md` 의 것을 쓴다.
