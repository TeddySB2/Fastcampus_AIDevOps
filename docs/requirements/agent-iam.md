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

**기록은 세 군데에 남긴다** — 새로 만드는 것은 첫째뿐이다.

| 어디 | 무엇이 남나 | 누구 이름으로 |
| --- | --- | --- |
| Claude Code 쪽 기록 (Hook) — **새로** | 세션 ID · 시각 · 도구 · 명령(또는 MCP 도구와 입력) · 결과(성공 · 실패) | Claude Code 세션 |
| AWS CloudTrail (이미 있다) | AWS API 호출 | 맡은 역할 · 세션 이름 `claude-code` |
| EKS 감사 로그 (이미 켜져 있다, 7일) | 클러스터 API 호출 | 조회 역할 |

- Hook 기록은 도구가 실행된 뒤(PostToolUse)에 한 줄씩 남긴다. 거부된 호출도 남길 수 있으면 남긴다(어떤 Hook 이벤트로 되는지는 공식 문서에서 확인한다).
- 기록에 비밀이 남지 않게 한다: 토큰 · 이메일 · 카드번호 형태는 가린다(`incident-share-gate.py` 의 검사와 같은 형태 목록을 쓴다).
- 기록 위치는 저장소 안의 Git 에 올리지 않는 폴더로 한다. Headless 감사 로그(`.headless/`)와 같은 형식이면 좋다.
- **세 기록을 한 시간축으로 잇는 방법**을 문서(`docs/security/agent-audit.md`)에 적는다: 시각 범위를 주면 Hook 기록 · CloudTrail(`claude-code` 세션) · EKS 감사 로그에서 Claude 의 호출을 찾아 시각순으로 보이는 절차. 스크립트로 만들어도 된다(읽기만).
- 조회 역할에 CloudTrail 조회 · 로그 조회 권한이 필요하면 3-1 의 역할에 더한다(읽기만).

**확인한다**: 이 세션에서 Claude 가 몇 가지 조회(AWS 하나 · kubectl 하나)를 하고, 그 호출을 세 기록에서 각각 찾아 같은 시각 · 같은 신원으로 이어지는지 본다. CloudTrail 은 몇 분 늦게 들어온다 — 기다려서 본다.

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
