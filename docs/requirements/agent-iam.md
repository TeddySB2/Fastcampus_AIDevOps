# 요구사항: 에이전트를 위한 IAM — Claude 전용 자격 증명과 행위 기록

> 플랫폼팀 · 보안 담당이 정한 내용. 결정되지 않은 것은 "미정" 으로 남겼다.
> 이 문서로 만드는 것: Claude 전용 AWS 역할 · Kubernetes 권한(3-1)과, Claude 가 한 일을 나중에 찾는 기록 체계(3-2).
> 근거: `docs/security/defense-by-level.md` 7장 5번(자격 증명 층) · 7번(기록), `docs/security/approval-policy.md` 10장 D1 · D4("3장에서 막는다").
> 위임 수준(L0 ~ L4)은 `docs/requirements/automation.md` 의 정의를 그대로 쓴다.

## 배경

- 지금 Claude 는 사람의 AWS 프로파일과 kubeconfig 를 그대로 쓴다. 사람은 클러스터 관리자다(`infra/cluster/eks.tf` 의 `enable_cluster_creator_admin_permissions`). 그래서 `deny` · Hook 이 놓친 명령은 **사람이 할 수 있는 모든 일**을 할 수 있다.
- 2장의 정책표와 게이트는 명령의 글자와 plan 의 내용을 본다. 둘 다 "무엇을 실행하려 하는가" 를 보는 층이다. 그 뒤에 "이 계정은 애초에 할 수 없다" 는 층이 없다.
- 그리고 무슨 일이 있었을 때 "이건 사람이 한 건가, Claude 가 한 건가, 어느 세션에서" 를 가를 수 없다. AWS · 클러스터의 기록에는 전부 같은 사람의 이름으로 남는다.

## 3-1. 조회 · 계획 · 변경 IAM 분리 (결정)

**역할을 일로 나눈다**

| 역할 | 하는 일 | 누가 쓰나 | 이번에 |
| --- | --- | --- | --- |
| 조회 (`claude-read`) | 상태 · 비용 · 로그를 읽는다 | Claude 의 대화형 세션 · 서브에이전트 | 만든다 |
| 계획 (`claude-plan`) | 조회 + `terraform plan` 에 필요한 읽기 | Claude 가 plan 을 돌릴 때만 | 만든다 |
| 변경 | 정해 둔 변경만 실행 | L3 를 여는 업무 하나에만 | **만들지 않는다** (L3 업무 미정) |

- 사람의 관리자 권한은 그대로 둔다. apply 는 사람이 사람의 권한으로 한다.
- **조회 역할에 넣는 권한은 지금 Claude 가 실제로 쓰는 AWS 호출에서 출발한다.** 저장소(`.claude/settings.json`, `.claude/skills/`, `.claude/agents/`, `scripts/`, `docs/`)에서 Claude 가 부르는 `aws` 명령을 찾아 목록으로 만들고, 그 목록에 필요한 권한만 준다. 넓은 관리형 정책(`ReadOnlyAccess` 등)을 그대로 붙이지 않는다. 쓰는 경우는 이유를 적는다.
- **조회 역할도 비밀은 읽지 못한다**: Secrets Manager 의 값, SSM 파라미터의 값, KMS 복호화, state 버킷의 객체는 명시적으로 거부한다.
- **계획 역할**은 `terraform plan` 이 refresh 에 쓰는 읽기와 state 버킷 읽기가 필요하다. state 에는 비밀이 들어 있을 수 있다 — 이 한계를 문서에 적는다(T22). 잠금(`-lock=false`)을 전제로 쓰기 권한은 주지 않는다.
- **누가 역할을 맡나**: 이 계정의 사람(관리자)만 맡을 수 있게 신뢰 관계를 둔다. 맡은 세션 이름은 `claude-code` 로 고정한다(3-2 에서 찾는 이름).
- **클러스터**: 조회 역할에 EKS 접근 항목으로 읽기 전용(`AmazonEKSViewPolicy`, Secret 조회 없음)을 준다. 기존 변수 `readonly_principal_arns` 를 쓰거나 같은 방식으로 Terraform 에 둔다.
- **관리 주체**: 역할 · 정책 · EKS 접근 항목은 Terraform(`infra/cluster`)으로 만든다. Claude 는 PR 까지, apply 는 사람이 한다.
- **쓰는 방법**(사람이 맥에서 한 번): `~/.aws/config` 에 두 역할의 프로파일을 만들고(역할 ARN · 원래 프로파일 · 세션 이름), Claude 용 kubeconfig 컨텍스트를 따로 만든다. Claude 는 그 프로파일 · 컨텍스트로 띄운다. 설정 방법을 문서에 적는다(Claude 는 `~/.aws` · `~/.kube` 를 읽지 않는다).

**확인한다**

- 사람이: 프로파일로 맡은 신원을 확인한다(`aws sts get-caller-identity --profile claude-read` → 역할 이름 · 세션 이름).
- Claude 가: 조회 역할로 바꾸는 명령을 **dry-run 으로** 시도한다. 실제로 바꾸지 않고 권한만 묻는 방식이다. 기대값: 사람 권한이면 "허락됐을 것" (`DryRunOperation`), 조회 역할이면 "권한 없음" (`UnauthorizedOperation`). 승인 창에서 사람이 Yes 를 눌러도 계정이 못 한다는 것을 보인다.
- Claude 가: `kubectl auth can-i --list` 와 `kubectl auth can-i delete pods -n otel-demo-dev` 로 클러스터 권한이 읽기뿐인지 본다.
- 정책표(`approval-policy.md`)의 D1 줄을 "자격 증명이 막는다" 로 고친다.

## 3-2. 에이전트 행위 감사와 추적 (결정)

**답해야 할 질문**: 어떤 변경 · 조회가 있었을 때, 그게 사람인지 Claude 인지, Claude 라면 어느 세션이 무엇을 실행했고 결과가 무엇이었는지.

**기록은 세 군데에 남는다.** CloudTrail · EKS 감사 로그는 이미 있고, Claude Code 쪽은 **새로 만들지 않고 Claude Code 의 기본 기능(OpenTelemetry 이벤트)을 쓴다**. (2026-12-15 변경: 처음에는 Hook 으로 기록을 새로 만들기로 했으나, 공식 문서가 OpenTelemetry 이벤트를 Claude Code 활동의 감사 데이터 원천으로 든다. 실무에서도 이것을 중앙으로 모은다.)

| 어디 | 무엇이 남나 | 누구 이름으로 |
| --- | --- | --- |
| AWS CloudTrail (이미 있다) | AWS API 호출 | 맡은 역할 · 세션 이름 `claude-code` |
| EKS 감사 로그 (이미 켜져 있다, 7일) | 클러스터 API 호출 | 조회 역할 · 세션 이름 |
| Claude Code OpenTelemetry 이벤트 (기본 기능) | 도구 호출 · 허용 / 거절(누가 정했나) · 결과 | Claude 계정 · `session.id` |

**이번에는 문서까지다** — `docs/security/agent-audit.md`:

- 세 기록에서 무엇을 어디서 보는지, 실제 기록(3-1 촬영 때의 CloudTrail · EKS 감사 로그)으로 보인다.
- 왜 Claude Code 쪽 기록이 필요한지: CloudTrail 은 역할 · 세션 이름까지만 보여 주고, AWS 밖의 일과 실행 전에 막힌 시도는 남지 않는다.
- Claude Code 에 이미 있는 기록 기능(로컬 세션 기록 · OpenTelemetry · Compliance API)과 고른 이유.
- 켤 때의 설계(관리 설정 → OTLP → 수집처 → 로그 저장소)와 정할 것.
- 세 기록을 시각 · 신원으로 잇는 절차(사람이 한다).
- 실무에서 쓰는 곳(사고 조사 · 이상 탐지 · 권한 규칙 다듬기 · 감사 대응 · 사용량).

**하지 않는다**: OpenTelemetry 내보내기를 켜는 것, Hook 기록 · 추적 스크립트를 만드는 것, 조회 역할에 CloudTrail · 로그 조회 권한을 더하는 것. 셋 다 아래 "미정" 이 정해진 뒤 별도 작업이다.

## 하지 않는 것 (결정)

- 변경 역할 · L3 업무를 여는 것(업무 미정).
- 사람의 관리자 권한을 줄이는 것.
- Headless 의 자격 증명을 바꾸는 것(Headless 는 Grafana 토큰만 쓴다 — 지금 그대로).
- 비밀을 프롬프트 밖으로 옮기는 것(4장), 기록을 중앙 저장소로 보내는 것.
- prod.

## 미정

- 역할을 맡을 때 MFA 를 요구할지.
- 기록의 보관 기간과 위치(`docs/requirements/automation.md` 미정과 같은 질문).
- CloudTrail 을 S3 로 오래 보관할지(지금은 기본 90일 조회만).
- Claude Code OpenTelemetry 이벤트의 수집처(지금의 Collector · Loki 에 섞을지), 보관 기간, 명령 내용(`OTEL_LOG_TOOL_DETAILS`)을 켤지와 가림.
- 조회 역할에 CloudTrail · 로그 조회 권한을 더해 Claude 에게 추적을 맡길지.
