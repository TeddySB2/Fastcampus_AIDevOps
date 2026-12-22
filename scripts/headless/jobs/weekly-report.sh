# 작업 정의: 주간 운영 리포트 (docs/reports/CONTRACT.md — L1, 조회 · 파일까지)
# run.sh 가 source 한다. 여기에는 값만 둔다(명령을 실행하지 않는다).
# 한도 · 허용 도구를 바꿀 때는 PR 로 한다 (승인자: specs/observability.md 6장).

JOB_DESC="주간 운영 리포트 (/weekly-report 0 ~ 3 단계. 파일까지, PR 은 사람이)"
JOB_TITLE="주간 리포트"

# 주 단위 작업: 결과의 키는 지난주의 ISO 주차(예: 2026-W50)다. 틀이 S · E · S' 를 계산해 프롬프트에 넣는다.
JOB_PERIOD="week"

# 이 주의 리포트가 이미 저장소에 있으면 돌리지 않는다 (계약 7장: 덮어쓰지 않는다)
JOB_DONE_FILE="docs/reports/weekly/%KEY%.md"

# 프롬프트 = 아래 파일들을 이 순서로 이어 붙인 것 + 틀이 수집한 자료.
# --restricted 에서는 CLAUDE.md · Skill 이 로드되지 않으므로 틀이 직접 넣는다. Claude 에게 Read 도구는 주지 않는다.
JOB_PROMPT_FILES=(
  "scripts/headless/prompts/weekly-report.md"
  "CLAUDE.md"
  # CLAUDE.md 의 주제별 절은 .claude/rules/ 로 옮겼다(Part 7 5-1). 프롬프트의 내용이 전과 같도록 그 네 파일을 붙인다.
  ".claude/rules/observability.md"
  ".claude/rules/incident-response.md"
  ".claude/rules/slack.md"
  ".claude/rules/jira.md"
  ".claude/skills/weekly-report/SKILL.md"
  "docs/reports/CONTRACT.md"
  "specs/observability.md"
)

# Prometheus 가 아닌 조회(gh · kubectl · aws ce · 저장소 파일)는 틀이 이 스크립트로 먼저 돌려 프롬프트에 붙인다.
JOB_COLLECT_SCRIPT="scripts/headless/collect/weekly-report.sh"
JOB_PREFLIGHT_BINS=(gh aws jq)

# Claude 가 쓸 수 있는 내장 도구: 없다. Bash 도 주지 않는다(수집은 틀이 한다).
JOB_TOOLS=""

# 허용 도구 (이 밖의 것은 --permission-mode dontAsk 로 모두 거절된다): Grafana MCP 의 Prometheus 조회뿐
JOB_ALLOWED_TOOLS=(
  "mcp__grafana__query_prometheus"
  "mcp__grafana__list_prometheus_metric_names"
  "mcp__grafana__list_prometheus_label_names"
  "mcp__grafana__list_prometheus_label_values"
  "mcp__grafana__list_datasources"
)

# 판정 줄(HEADLESS_VERDICT)의 값. 계약 3장 4 의 판정을 리포트 전체로 모은 것이다.
JOB_VERDICTS_OK=("기준 안")
JOB_VERDICTS_ESCALATE=("이상" "판정 불가")

# 한도: 아침 점검과 같은 값을 임시로 쓴다 (그 값의 결정 @TeddySB2, 2026-12-06).
# 주간 리포트의 한도는 아직 정해지지 않았다 — 스펙 6장 "기입 필요". 첫 실제 실행의 턴 · 비용(감사 로그)을 보고 정한다.
JOB_TIMEOUT_SEC=600
JOB_MAX_TURNS=40
JOB_MAX_BUDGET_USD=2

# 실행 전 준비
JOB_NEEDS_GRAFANA=1                       # port-forward + Viewer 토큰을 틀이 준비한다
JOB_KUBE_CONTEXT_MATCH="ai-devops-lab-dev" # kubectl context 에 이 문자열이 있어야 한다 (specs/eks-demo.md 2장)
