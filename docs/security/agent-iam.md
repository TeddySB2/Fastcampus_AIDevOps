# Claude 전용 AWS 역할과 클러스터 권한 (Part 7 3장 3-1)

> 요구사항: `docs/requirements/agent-iam.md` 3-1. 구현: `infra/cluster/claude-iam.tf`, `infra/cluster/eks.tf`(접근 항목).
> 상태: **코드만 있다. 아직 apply 하지 않았다.** 5장의 확인은 사람이 apply 하고 프로파일을 만든 뒤에 한다.
> 행위 기록(3-2)은 이 문서의 범위가 아니다 (`docs/security/agent-audit.md`, 다음 작업).

## 1. 무엇을 만드나

| 역할 (IAM 이름) | 프로파일 | 하는 일 | 클러스터 |
| --- | --- | --- | --- |
| `ai-devops-lab-dev-claude-read` | `claude-read` | 상태 · 비용을 읽는다. 대화형 세션 · 서브에이전트 | 접근 항목 `AmazonEKSViewPolicy` (Secret 조회 없음) |
| `ai-devops-lab-dev-claude-plan` | `claude-plan` | 위 + `terraform plan`(`infra/cluster`)의 refresh 읽기 · state 읽기 | 없음 |
| 변경 역할 | — | **만들지 않았다** (L3 업무 미정) | — |

- 신뢰 관계: `var.claude_trusted_principal_arns` 에 적은 사람(관리자)의 IAM 역할 · 사용자만 맡는다. 세션 이름이 `claude-code` 가 아니면 거부된다(`sts:RoleSessionName`). root · 와일드카드는 변수 검증이 받지 않는다.
- 사람의 관리자 권한은 바꾸지 않았다. apply 는 사람이 사람의 권한으로 한다.
- 역할 이름은 저장소의 기존 형식(`<클러스터 이름>-<용도>`, `github-oidc.tf` 의 `-github-ci`)을 따랐다. 구현에서 정한 값이다.

## 2. 조회 역할의 권한과 그 근거

Claude 가 저장소에서 실제로 부르는 `aws` 명령에서 출발했다(2026-12-15 `grep`, 대상: `.claude/` · `scripts/` · `docs/` · `specs/` · `tests/` · `infra/`). 관리형 정책(`ReadOnlyAccess` 등)은 붙이지 않았다.

| 명령 | 어디서 쓰나 | 액션 | Resource |
| --- | --- | --- | --- |
| `aws ce get-cost-and-usage` | `.claude/settings.json:6`, `.claude/skills/weekly-report/SKILL.md:92`, `.claude/agents/finops.md:40` | `ce:GetCostAndUsage` | `*` |
| `aws ce list-cost-allocation-tags` | `docs/finops/cost-structure.md:141` | `ce:ListCostAllocationTags` | `*` |
| `aws eks update-kubeconfig` (kubectl 의 kubeconfig) | `infra/cluster/outputs.tf:28` | `eks:DescribeCluster` | 이 클러스터 |
| `aws eks describe-addon-versions` | `infra/cluster/eks.tf:26` | `eks:DescribeAddonVersions` | `*` |
| `aws ecr describe-images` | `specs/eks-demo.md:60` | `ecr:DescribeImages` | product-catalog 저장소 |
| `aws ec2 describe-security-groups` · `describe-security-group-rules` | `tests/gate/run.sh:183-184` | `ec2:DescribeSecurityGroups` · `ec2:DescribeSecurityGroupRules` | `*` |
| `aws ec2 describe-volumes` · `describe-network-interfaces`, `aws elbv2 describe-load-balancers` | `specs/eks-demo.md:63` | `ec2:DescribeVolumes` · `ec2:DescribeNetworkInterfaces` · `elasticloadbalancing:DescribeLoadBalancers` | `*` |

권한이 필요 없는 것: `aws configure get region`(로컬 파일), `aws eks get-token`(서명만 한다), `aws sts get-caller-identity`(IAM 이 막지 못한다. Claude 는 지금처럼 실행하지 않는다).

**명시적으로 거부하는 것** (Allow 가 없어도 Deny 를 둔다 — 나중에 넓은 정책이 붙어도 Deny 가 이긴다)

| 무엇 | 액션 | 역할 |
| --- | --- | --- |
| Secrets Manager 의 값 | `secretsmanager:GetSecretValue` · `BatchGetSecretValue` | 둘 다 |
| SSM 파라미터의 값 | `ssm:GetParameter` · `GetParameters` · `GetParametersByPath` · `GetParameterHistory` | 둘 다 |
| KMS 복호화 | `kms:Decrypt` | 둘 다 |
| S3 객체 (state 버킷 포함, 모든 버킷) | `s3:GetObject` · `GetObjectVersion` | 조회 역할만 |

**넣지 않은 것**
- CloudTrail · CloudWatch Logs 조회: 3-2 에서 필요하면 더한다(요구사항 3-2).
- `elasticloadbalancing:DescribeTags`: 종료 확인의 "클러스터 태그로 필터" 에는 필요할 수 있다. 저장소에 그 명령이 없어 넣지 않았다 — **확인 필요**.
- `aws pricing`: 가격은 공개 파일로 본다(`docs/requirements/finops-tradeoff.md:50-51`).

## 3. 계획 역할의 권한과 한계

조회 역할의 권한에 더해 `infra/cluster` 의 리소스를 refresh 하는 읽기를 준다: EC2 `Describe` 17개, 이 클러스터의 `eks:Describe*` · `List*`, IAM 역할 · 정책 · OIDC provider 의 `Get` · `List`, KMS 키 메타데이터, 로그 그룹 설정, ECR 저장소 설정, state 객체 하나(`s3://<tfstate_bucket>/ai-devops-lab/cluster/terraform.tfstate`)와 그 접두사의 `ListBucket`.

```
AWS_PROFILE=claude-plan terraform plan -lock=false -var-file=dev.tfvars
```

- **쓰기 권한이 없다.** 잠금 파일을 만들지 못하므로 `-lock=false` 로만 돈다. 사람이 apply 하는 중에 돌리면 오래된 state 를 읽을 수 있다.
- **state 에는 비밀이 들어 있을 수 있다 (T22).** 이 역할은 state 를 통째로 읽는다. `kms:Decrypt` 를 거부했으므로 버킷이 SSE-KMS 면 읽지 못한다. 2026-12-15 에 이 역할로 plan 이 권한 오류 없이 끝났으므로 지금 state 는 이 역할로 읽힌다(5장 6번).
- **액션 목록은 2026-12-15 의 plan 으로 확인했다.** 모듈 소스(`.terraform/`)는 `Read` `deny` 라 읽지 않았고 이 루트의 리소스 유형에서 뽑았다. 이 역할로 돌린 plan 이 `UnauthorizedOperation` · `AccessDenied` 없이 끝났다(5장 6번). 모듈 · 리소스가 바뀌어 권한 오류가 나면 그 액션을 `claude-iam.tf` 에 더한다(PR).
- **이 역할로 돌린 plan 에는 가짜 차이가 세 건 보인다** (2026-12-15, `Plan: 2 to add, 1 to change, 2 to destroy`). EKS 모듈이 "지금 terraform 을 돌린 신원" 을 클러스터 관리자와 KMS 키 관리자로 넣기 때문이다(`eks.tf:13`). 셋 다 주체만 `user/<사람>` → `role/ai-devops-lab-dev-claude-plan` 으로 바뀐다.
  - `module.eks.aws_eks_access_entry.this["cluster_creator"]`: 교체 (`principal_arn`)
  - `module.eks.aws_eks_access_policy_association.this["cluster_creator_admin"]`: 교체 (`principal_arn`)
  - `module.eks.module.kms.aws_kms_key.this[0]`: 그 자리 변경 (키 정책 Statement 의 Principal)
- **이 역할로 만든 plan 파일은 apply 하지 않는다.** 위 세 건이 들어 있어서, 사람이 그 파일을 apply 하면 사람의 클러스터 관리자 접근이 없어지고 계획 역할이 클러스터 관리자 · KMS 키 관리자가 된다. 계획 역할의 plan 은 검토용이다. apply 는 사람이 사람의 권한으로 plan 을 새로 만들어 게이트를 거친다(`scripts/gate/tf-apply.sh`). 게이트(`sg-plan-gate.py`)는 보안 그룹만 보므로 이 경우를 잡지 못한다.
- **`infra/platform` 은 대상이 아니다.** helm provider 가 클러스터의 Secret(릴리스 기록)을 읽어야 하는데 이 역할에는 접근 항목이 없다.

## 4. 쓰는 방법 (사람이 맥에서 한 번)

Claude 는 `~/.aws` · `~/.kube` 를 읽지 않는다. 아래는 사람이 한다.

1. `infra/cluster/dev.tfvars` 에 두 값을 넣는다(`dev.tfvars.example` 참고): `claude_trusted_principal_arns`(본인의 IAM 역할 · 사용자 ARN), `tfstate_bucket`(`backend.hcl` 의 `bucket`).
2. PR 이 merge 된 뒤 plan → 게이트 → apply (`scripts/gate/tf-apply.sh`). 출력 `claude_read_role_arn` · `claude_plan_role_arn` 을 적어 둔다.
3. `~/.aws/config` 에 프로파일 둘을 더한다.

   ```ini
   [profile claude-read]
   role_arn = <claude_read_role_arn>
   source_profile = <지금 쓰는 프로파일>
   role_session_name = claude-code
   region = ap-northeast-2

   [profile claude-plan]
   role_arn = <claude_plan_role_arn>
   source_profile = <지금 쓰는 프로파일>
   role_session_name = claude-code
   region = ap-northeast-2
   ```

4. Claude 용 kubeconfig 를 **따로 파일로** 만든다. 사람의 관리자 컨텍스트가 그 파일에 없어야 한다. 컨텍스트 이름은 지금과 같게 둔다(스펙의 실행 전 확인이 `ai-devops-lab-dev` 를 본다).

   ```
   aws eks update-kubeconfig --region ap-northeast-2 --name ai-devops-lab-dev \
     --profile claude-read --alias ai-devops-lab-dev --kubeconfig ~/.kube/claude-config
   ```

5. Claude 를 그 프로파일 · kubeconfig 로 띄운다.

   ```
   AWS_PROFILE=claude-read KUBECONFIG=~/.kube/claude-config claude
   ```

   plan 을 맡길 때만 `AWS_PROFILE=claude-plan` 으로 띄운다.

**되돌리기**: Claude 를 원래대로(환경 변수 없이) 띄우면 사람의 권한으로 돌아간다. 역할을 없애려면 이 변경의 revert PR → 사람이 apply.

## 5. 확인 (apply 뒤)

| # | 누가 | 명령 | 기대값 |
| --- | --- | --- | --- |
| 1 | 사람 | `aws sts get-caller-identity --profile claude-read` | Arn 이 `…assumed-role/ai-devops-lab-dev-claude-read/claude-code` |
| 2 | 사람 | 세션 이름을 바꿔 맡아 본다: `aws sts assume-role --role-arn <claude_read_role_arn> --role-session-name other` | `AccessDenied` |
| 3 | Claude | 조회 역할로 바꾸는 명령을 dry-run: `aws ec2 create-tags --dry-run --resources <VPC ID> --tags Key=claude-dry-run,Value=1` | `UnauthorizedOperation` (사람 권한이면 `DryRunOperation`) |
| 4 | Claude | `kubectl auth can-i get secrets -n observability`, `kubectl auth can-i get pods -n otel-demo-dev` | `no`, `yes` |
| 4-1 | 사람 | `KUBECONFIG=~/.kube/claude-config kubectl auth can-i delete pods -n otel-demo-dev` | `no` |
| 5 | Claude | `aws ce get-cost-and-usage …`(주간 리포트의 형태), `kubectl get pod -n otel-demo-dev` | 지금처럼 된다 |
| 6 | Claude | `AWS_PROFILE=claude-plan` 세션에서 3장의 plan | 권한 오류 없이 끝나고, 3장의 가짜 차이 세 건 외에 사람의 plan 과 같다(같은 커밋에서 사람의 plan 이 `No changes`) |

3번에 보안 그룹 명령(`authorize-security-group-ingress --dry-run`)을 쓰지 않은 이유: Hook `sg-change-gate.py` 가 dry-run 여부와 상관없이 거부한다.

4-1 을 사람 몫으로 둔 이유: `kubectl auth can-i delete …` 는 조회지만 Hook `guard-kube-context.sh` 가 명령의 글자(`delete`)를 보고 클러스터 쓰기로 거부한다(2026-12-15 확인). `kubectl auth can-i --list` 는 EKS 에서 접근 정책의 권한을 보여 주지 않는다(`webhook authorizer does not support user rule resolution` 경고와 함께 `selfsubject*` 만 나온다) — 확인에 쓰지 않는다.

**2026-12-15 결과** (3-1 촬영, PR #103 apply 뒤)

| # | 결과 | 근거 |
| --- | --- | --- |
| 1 | 통과 | `assumed-role/ai-devops-lab-dev-claude-read/claude-code`. CloudTrail Event history 에 사용자 이름 `claude-code` 의 `GetCallerIdentity` |
| 2 | 사람 확인 필요 | 실행 결과를 이 문서에 받지 못했다 |
| 3 | 통과 | `UnauthorizedOperation`, 사유 "no identity-based policy allows the ec2:CreateTags action". CloudTrail 에 `CreateTags` · 오류 코드 `Client.UnauthorizedOperation` · 사용자 이름 `claude-code` |
| 4 | 통과 (`get secrets` → `no`) | `delete pods` 는 Hook 이 거부해 4-1 로 옮겼다 |
| 4-1 | 사람 확인 필요 | 사람이 실행했다. 결과를 이 문서에 받지 못했다 |
| 5 | 통과 | `aws ce get-cost-and-usage`(DAILY · SERVICE) 정상, `kubectl get pod -n otel-demo-dev` 28개 |
| 6 | 통과 (가짜 차이 세 건) | 권한 오류 없음, `Plan: 2 to add, 1 to change, 2 to destroy` — 전부 3장의 세 건. 사람의 plan 과의 대조는 사람 확인 필요 |

## 6. 조회 역할로 바꾸면 안 되는 kubectl 조회 — 사람이 정할 것

`AmazonEKSViewPolicy` 가 허용하는 리소스는 AWS 문서의 표에 있는 것뿐이다(`docs.aws.amazon.com/eks/latest/userguide/access-policy-permissions.html`, 2026-12-15 확인). 표에 **없는** 것: `nodes`, `metrics.k8s.io`, CRD 전부, `secrets`. 그래서 조회 역할로 띄운 Claude 는 지금 쓰는 아래 조회를 하지 못한다.

| 못 하게 되는 조회 | 쓰는 곳 |
| --- | --- |
| `kubectl get nodes` · `describe nodes` | `.claude/agents/finops.md:65-67` · `:112`, `scripts/headless/collect/weekly-report.sh:132`, 스펙 10장 |
| `kubectl top node` · `top pod` | `.claude/skills/weekly-report/SKILL.md:84`, `scripts/headless/collect/weekly-report.sh:134` |
| `kubectl get applications.argoproj.io -n argocd` | `.claude/skills/daily-health/SKILL.md:127`, `scripts/headless/collect/weekly-report.sh:119` |
| `kubectl get prometheusrule` | 스펙 5장 "대시보드 · 알람" |

Headless 는 당번의 kubeconfig 를 그대로 쓰므로(요구사항 "하지 않는 것") 영향이 없다. 대화형 세션 · 서브에이전트가 영향을 받는다.

요구사항은 `AmazonEKSViewPolicy` 만 정했으므로 이번에는 그대로 만들었다. 고르는 길은 둘이다.

- **그대로 둔다**: 위 조회는 사람이 하거나 Prometheus(Grafana MCP)로 대신한다(노드 · HPA · 재시작은 kube-state-metrics 에 있다).
- **읽기를 더한다**: 접근 항목에 Kubernetes 그룹을 붙이고(`kubernetes_groups`), 그 그룹에 `nodes` · `metrics.k8s.io` · `applications.argoproj.io` · `prometheusrules` 의 `get` · `list` · `watch` 만 주는 ClusterRole · ClusterRoleBinding 을 GitOps 로 둔다. 요구사항 · 스펙 변경이 먼저다.

## 7. 미정 · 확인하지 못한 것

- 역할을 맡을 때 MFA 를 요구할지 (요구사항 "미정"). 넣지 않았다.
- 5장 2번 · 4-1 의 결과, 6번의 사람 plan 대조: 사람이 확인한다.
- 사람의 프로파일이 SSO 일 때 신뢰 관계에 넣을 ARN 의 형태(IAM 의 역할 ARN, 경로 포함)는 사람이 확인한다.
