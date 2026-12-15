# Claude 전용 AWS 역할 (Part 7 3장 3-1, docs/requirements/agent-iam.md).
#   claude-read : 상태 · 비용을 읽는다. 대화형 세션 · 서브에이전트가 쓴다
#   claude-plan : claude-read + terraform plan(infra/cluster) 의 refresh 읽기와 state 읽기. plan 을 돌릴 때만 쓴다
# 변경 역할은 만들지 않는다 (L3 업무 미정). 사람의 관리자 권한은 그대로다. apply 는 사람이 사람의 권한으로 한다.
# 권한 목록의 근거(명령 → 액션 → 저장소의 줄)와 쓰는 방법은 docs/security/agent-iam.md 에 있다.

data "aws_partition" "current" {}

locals {
  claude_session_name = "claude-code" # 3-2 에서 CloudTrail 을 이 이름으로 찾는다

  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition

  # module.eks 의 출력을 쓰지 않고 이름으로 만든다 (역할 → 접근 항목 → 클러스터 → 정책 의 순환을 피한다)
  eks_arn_prefix  = "arn:${local.partition}:eks:${var.region}:${local.account_id}"
  eks_cluster_arn = "${local.eks_arn_prefix}:cluster/${local.cluster_name}"

  tfstate_key = "ai-devops-lab/cluster/terraform.tfstate" # backend.tf 의 key 와 같다
}

# ---------------------------------------------------------------------------
# 신뢰 관계: 이 계정의 사람(관리자)만, 세션 이름 claude-code 로만 맡는다.
# MFA 요구는 미정이라 넣지 않았다 (요구사항 "미정").
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "claude_assume" {
  statement {
    sid     = "HumanAdminOnly"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "AWS"
      identifiers = var.claude_trusted_principal_arns
    }

    condition {
      test     = "StringEquals"
      variable = "sts:RoleSessionName"
      values   = [local.claude_session_name]
    }
  }
}

resource "aws_iam_role" "claude_read" {
  name               = "${local.cluster_name}-claude-read"
  description        = "Claude Code read-only (Part 7 3-1). No secrets, no writes."
  assume_role_policy = data.aws_iam_policy_document.claude_assume.json
}

resource "aws_iam_role" "claude_plan" {
  name               = "${local.cluster_name}-claude-plan"
  description        = "Claude Code terraform plan for infra/cluster (Part 7 3-1). Read-only, state read."
  assume_role_policy = data.aws_iam_policy_document.claude_assume.json
}

# ---------------------------------------------------------------------------
# 조회: Claude 가 저장소에서 실제로 부르는 aws 명령에 필요한 액션만.
# Resource "*" 는 리소스 수준 권한이 없는 읽기 액션에만 쓴다 (스펙 4장 예외).
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "claude_read" {
  # aws ce get-cost-and-usage (.claude/settings.json allow, /weekly-report, finops)
  # aws ce list-cost-allocation-tags (docs/finops/cost-structure.md A4)
  statement {
    sid       = "CostExplorerRead"
    actions   = ["ce:GetCostAndUsage", "ce:ListCostAllocationTags"]
    resources = ["*"]
  }

  # kubectl 이 쓰는 kubeconfig (aws eks update-kubeconfig → DescribeCluster. get-token 은 IAM 권한이 필요 없다)
  statement {
    sid       = "EksDescribeThisCluster"
    actions   = ["eks:DescribeCluster"]
    resources = [local.eks_cluster_arn]
  }

  # aws eks describe-addon-versions (eks.tf 의 애드온 버전 조회)
  statement {
    sid       = "EksAddonVersions"
    actions   = ["eks:DescribeAddonVersions"]
    resources = ["*"]
  }

  # aws ecr describe-images (specs/eks-demo.md 5장: 배포된 digest 대조)
  statement {
    sid       = "EcrDescribeImages"
    actions   = ["ecr:DescribeImages"]
    resources = [aws_ecr_repository.product_catalog.arn]
  }

  # aws ec2 describe-security-groups · describe-security-group-rules (게이트가 통과시키는 조회, tests/gate)
  # aws ec2 describe-volumes · describe-network-interfaces, aws elbv2 describe-load-balancers (specs/eks-demo.md 5장 종료: 잔여 리소스)
  statement {
    sid = "ResidueAndSecurityGroupRead"
    actions = [
      "ec2:DescribeNetworkInterfaces",
      "ec2:DescribeSecurityGroupRules",
      "ec2:DescribeSecurityGroups",
      "ec2:DescribeVolumes",
      "elasticloadbalancing:DescribeLoadBalancers",
    ]
    resources = ["*"]
  }
}

# 비밀은 읽지 못한다. Allow 가 없어도 명시적으로 거부한다 (나중에 누가 넓은 정책을 붙여도 Deny 가 이긴다).
data "aws_iam_policy_document" "claude_deny_secrets" {
  statement {
    sid    = "DenySecretValues"
    effect = "Deny"
    actions = [
      "kms:Decrypt",
      "secretsmanager:BatchGetSecretValue",
      "secretsmanager:GetSecretValue",
      "ssm:GetParameter",
      "ssm:GetParameterHistory",
      "ssm:GetParameters",
      "ssm:GetParametersByPath",
    ]
    resources = ["*"]
  }
}

# 조회 역할은 S3 객체를 하나도 읽지 않는다 (state 버킷 포함. 버킷 이름을 몰라도 막힌다).
data "aws_iam_policy_document" "claude_read_deny_s3_objects" {
  statement {
    sid       = "DenyAllS3Objects"
    effect    = "Deny"
    actions   = ["s3:GetObject", "s3:GetObjectVersion"]
    resources = ["arn:${local.partition}:s3:::*/*"]
  }
}

resource "aws_iam_role_policy" "claude_read" {
  name   = "read"
  role   = aws_iam_role.claude_read.id
  policy = data.aws_iam_policy_document.claude_read.json
}

resource "aws_iam_role_policy" "claude_read_deny" {
  name = "deny-secrets"
  role = aws_iam_role.claude_read.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat(
      jsondecode(data.aws_iam_policy_document.claude_deny_secrets.json).Statement,
      jsondecode(data.aws_iam_policy_document.claude_read_deny_s3_objects.json).Statement,
    )
  })
}

# ---------------------------------------------------------------------------
# 계획: terraform plan (infra/cluster) 의 refresh 가 읽는 것 + state 읽기.
# 쓰기 권한이 없으므로 잠금 파일을 만들지 못한다 → plan 은 -lock=false 로 돌린다.
# state 에는 비밀이 들어 있을 수 있다 (T22). 이 역할은 그 한계를 안고 쓴다.
# infra/platform 은 대상이 아니다 (helm provider 가 클러스터의 Secret 을 읽는다).
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "claude_plan" {
  # VPC · 서브넷 · 라우팅 · NAT · EIP · 보안 그룹 · launch template · 태그의 refresh.
  # EC2 의 Describe 는 리소스 수준 권한이 없어 Resource 가 "*" 다 (읽기만. 스펙 4장 예외).
  # 목록은 이 루트의 리소스 유형에서 뽑은 것이다. plan 이 UnauthorizedOperation 을 내면 그 액션을 여기에 더한다
  statement {
    sid = "Ec2Describe"
    actions = [
      "ec2:DescribeAddresses",
      "ec2:DescribeAddressesAttribute",
      "ec2:DescribeAvailabilityZones",
      "ec2:DescribeInstanceTypes",
      "ec2:DescribeInternetGateways",
      "ec2:DescribeLaunchTemplateVersions",
      "ec2:DescribeLaunchTemplates",
      "ec2:DescribeNatGateways",
      "ec2:DescribeNetworkAcls",
      "ec2:DescribeNetworkInterfaces",
      "ec2:DescribeRouteTables",
      "ec2:DescribeSecurityGroupRules",
      "ec2:DescribeSecurityGroups",
      "ec2:DescribeSubnets",
      "ec2:DescribeTags",
      "ec2:DescribeVpcs",
    ]
    resources = ["*"]
  }

  # DescribeVpcAttribute 는 VPC 로 좁힐 수 있다 (checkov CKV_AWS_356)
  statement {
    sid       = "Ec2DescribeVpcAttribute"
    actions   = ["ec2:DescribeVpcAttribute"]
    resources = ["arn:${local.partition}:ec2:${var.region}:${local.account_id}:vpc/*"]
  }

  statement {
    sid     = "EksReadThisCluster"
    actions = ["eks:Describe*", "eks:List*"]
    resources = [
      local.eks_cluster_arn,
      "${local.eks_arn_prefix}:nodegroup/${local.cluster_name}/*",
      "${local.eks_arn_prefix}:addon/${local.cluster_name}/*",
      "${local.eks_arn_prefix}:access-entry/${local.cluster_name}/*",
    ]
  }

  # 역할 · 정책 · OIDC provider 의 refresh (이 계정 안)
  statement {
    sid = "IamRead"
    actions = [
      "iam:GetOpenIDConnectProvider",
      "iam:GetPolicy",
      "iam:GetPolicyVersion",
      "iam:GetRole",
      "iam:GetRolePolicy",
      "iam:ListAttachedRolePolicies",
      "iam:ListRolePolicies",
    ]
    resources = [
      "arn:${local.partition}:iam::${local.account_id}:role/*",
      "arn:${local.partition}:iam::${local.account_id}:policy/*",
      "arn:${local.partition}:iam::${local.account_id}:oidc-provider/*",
    ]
  }

  # create_github_oidc_provider = false 일 때 data 소스가 목록을 읽는다
  statement {
    sid       = "IamListOidcProviders"
    actions   = ["iam:ListOpenIDConnectProviders"]
    resources = ["*"]
  }

  # 클러스터 Secret 암호화 키의 메타데이터 (복호화는 아래에서 거부한다)
  statement {
    sid = "KmsKeyMetadata"
    actions = [
      "kms:DescribeKey",
      "kms:GetKeyPolicy",
      "kms:GetKeyRotationStatus",
      "kms:ListResourceTags",
    ]
    resources = ["arn:${local.partition}:kms:${var.region}:${local.account_id}:key/*"]
  }

  statement {
    sid       = "KmsListAliases"
    actions   = ["kms:ListAliases"]
    resources = ["*"]
  }

  # 컨트롤 플레인 로그 그룹의 설정 (로그 내용은 읽지 않는다)
  statement {
    sid       = "LogGroupMetadata"
    actions   = ["logs:DescribeLogGroups", "logs:ListTagsForResource"]
    resources = ["arn:${local.partition}:logs:${var.region}:${local.account_id}:log-group:*"]
  }

  statement {
    sid = "EcrRepositoryMetadata"
    actions = [
      "ecr:DescribeRepositories",
      "ecr:GetLifecyclePolicy",
      "ecr:ListTagsForResource",
    ]
    resources = [aws_ecr_repository.product_catalog.arn]
  }

  # state 읽기: infra/cluster 의 key 하나. tfstate_bucket 을 주지 않으면 이 역할로는 init 이 실패한다
  dynamic "statement" {
    for_each = var.tfstate_bucket == null ? [] : [var.tfstate_bucket]

    content {
      sid       = "StateList"
      actions   = ["s3:ListBucket"]
      resources = ["arn:${local.partition}:s3:::${statement.value}"]

      condition {
        test     = "StringLike"
        variable = "s3:prefix"
        values   = ["ai-devops-lab/cluster/*"]
      }
    }
  }

  dynamic "statement" {
    for_each = var.tfstate_bucket == null ? [] : [var.tfstate_bucket]

    content {
      sid       = "StateRead"
      actions   = ["s3:GetObject"]
      resources = ["arn:${local.partition}:s3:::${statement.value}/${local.tfstate_key}"]
    }
  }
}

resource "aws_iam_role_policy" "claude_plan_read" {
  name   = "read"
  role   = aws_iam_role.claude_plan.id
  policy = data.aws_iam_policy_document.claude_read.json
}

resource "aws_iam_role_policy" "claude_plan" {
  name   = "plan-refresh"
  role   = aws_iam_role.claude_plan.id
  policy = data.aws_iam_policy_document.claude_plan.json
}

resource "aws_iam_role_policy" "claude_plan_deny" {
  name   = "deny-secrets"
  role   = aws_iam_role.claude_plan.id
  policy = data.aws_iam_policy_document.claude_deny_secrets.json
}
