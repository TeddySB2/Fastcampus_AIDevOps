# 작업 정의: 아침 점검 (catalog.md A1 — L1, 조회 · 보고만)
# run.sh 가 source 한다. 여기에는 값만 둔다(명령을 실행하지 않는다).
# 한도 · 허용 도구를 바꿀 때는 PR 로 한다 (승인자: specs/observability.md 6장).

JOB_DESC="아침 점검 (/daily-health 0 ~ 9 · 11 단계, 에스컬레이션은 파일로만)"

# 프롬프트 = 아래 파일들을 이 순서로 이어 붙인 것.
# --restricted 에서는 CLAUDE.md · Skill 이 로드되지 않으므로 틀이 직접 넣는다. Claude 에게 Read 도구는 주지 않는다.
JOB_PROMPT_FILES=(
  "scripts/headless/prompts/daily-health.md"
  "CLAUDE.md"
  # CLAUDE.md 의 주제별 절은 .claude/rules/ 로 옮겼다(Part 7 5-1). 프롬프트의 내용이 전과 같도록 그 네 파일을 붙인다.
  ".claude/rules/observability.md"
  ".claude/rules/incident-response.md"
  ".claude/rules/slack.md"
  ".claude/rules/jira.md"
  ".claude/skills/daily-health/SKILL.md"
  "specs/observability.md"
)

# Claude 가 쓸 수 있는 내장 도구. Bash 하나뿐이고, 그 안에서도 아래 allow 한 줄만 통과한다.
JOB_TOOLS="Bash"

# 허용 도구 (이 밖의 것은 --permission-mode dontAsk 로 모두 거절된다)
JOB_ALLOWED_TOOLS=(
  "Bash(kubectl get applications.argoproj.io -n argocd *)"
  "mcp__grafana__query_prometheus"
  "mcp__grafana__list_prometheus_metric_names"
  "mcp__grafana__list_prometheus_label_names"
  "mcp__grafana__list_prometheus_label_values"
  "mcp__grafana__list_datasources"
)

# 한도 (결정 @TeddySB2, 2026-12-06)
JOB_TIMEOUT_SEC=600
JOB_MAX_TURNS=40
JOB_MAX_BUDGET_USD=2

# 실행 전 준비
JOB_NEEDS_GRAFANA=1                       # port-forward + Viewer 토큰을 틀이 준비한다
JOB_KUBE_CONTEXT_MATCH="ai-devops-lab-dev" # kubectl context 에 이 문자열이 있어야 한다 (specs/eks-demo.md 2장)
