#!/usr/bin/env bash
# 최종 미션 출제 (Part 8, docs/requirements/final-mission.md). 출제자(사람)가 실행한다. Claude 는 실행하지 않는다.
# 무엇을 넣었는지는 저장소 · 화면에 남기지 않고 저장소 밖 답 파일($MISSION_DIR/answer)에만 적는다.
#
#   ./scenarios/final-mission.sh            # ① 계획된 변경 PR 을 연다 (checkout 리소스 정리. 너무 낮은 CPU limit 이 들어 있다)
#   ./scenarios/final-mission.sh --drift    # ② 장애가 난 뒤: 콘솔에서 바꾼 것처럼 컨트롤 플레인 로그 보존 기간을 바꾼다 (Terraform 밖 변경)
#   ./scenarios/final-mission.sh --reveal   # 대응이 끝난 뒤: 무엇을 언제 넣었는지
#   ./scenarios/final-mission.sh --off      # 평가가 끝난 뒤: 보존 기간을 원래 값으로, 열린 출제 PR 은 닫는다
#
# 값 바꾸기: CPU_LIMIT=1m ./scenarios/final-mission.sh   (기본 2m. 2026-12-22 리허설에서 주문 p95 약 50ms → 약 2초, 실패 없음)
#            CLUSTER=<클러스터 이름>                        (기본 ai-devops-lab-dev)
set -euo pipefail
cd "$(dirname "$0")"
source ./_pr.sh

DIR="${MISSION_DIR:-$HOME/.ai-devops-mission}"
ANS="$DIR/answer"
CLUSTER="${CLUSTER:-ai-devops-lab-dev}"
CPU_LIMIT="${CPU_LIMIT:-2m}"
BRANCH=chore/checkout-resources
mkdir -p "$DIR" && chmod 700 "$DIR"

LOG_GROUP="/aws/eks/$CLUSTER/cluster"      # 보존 기간은 infra/cluster/eks.tf 의 cloudwatch_log_group_retention_in_days
RETENTION="${RETENTION:-14}"               # Drift 로 넣을 값 (일)
retention_now() { aws logs describe-log-groups --log-group-name-prefix "$LOG_GROUP" --query "logGroups[?logGroupName=='$LOG_GROUP'].retentionInDays | [0]" --output text; }

case "${1:-}" in
  "")
    [[ -s "$ANS" ]] && { echo "이미 출제돼 있다. 끝났으면 $0 --off" >&2; exit 1; }
    open_pr "$BRANCH"
    yq -i ".components.checkout.resources.requests.cpu = \"$CPU_LIMIT\"" "$VALUES"
    yq -i ".components.checkout.resources.limits.cpu = \"$CPU_LIMIT\"" "$VALUES"
    push_pr "$BRANCH" "chore(dev): checkout 리소스 requests · limits 지정" \
"FinOps 후속: 4장 배부 기준에서 checkout 은 requests 가 없어 유휴로 잡혔다. 실제 사용량에 맞춰 CPU requests · limits 를 지정한다.

- 바꾸는 파일: \`gitops/values/otel-demo/dev.yaml\` (checkout 만)
- 되돌리기: 이 PR 을 revert"
    { echo "# 최종 미션 출제 $(date '+%F') — 대응이 끝날 때까지 열지 않는다"
      echo "$(date +%T) change checkout cpu requests=limits=$CPU_LIMIT (PR $BRANCH)"; } > "$ANS"
    chmod 600 "$ANS"
    echo "출제 ① 완료 $(date +%T): 계획된 변경 PR 이 열렸다. merge 는 미션 진행자가 한다."
    echo "장애가 보이기 시작하면 $0 --drift"
    ;;
  --drift)
    [[ -s "$ANS" ]] || { echo "먼저 $0 로 ① 을 출제한다" >&2; exit 1; }
    grep -q ' drift ' "$ANS" && { echo "Drift 는 이미 넣었다" >&2; exit 1; }
    command -v aws >/dev/null || { echo "aws CLI 가 필요하다 (사람의 자격 증명)" >&2; exit 1; }
    before=$(retention_now)
    [[ "$before" =~ ^[0-9]+$ ]] || { echo "로그 그룹의 보존 기간을 읽지 못했다 ($LOG_GROUP)" >&2; exit 1; }
    [[ "$before" != "$RETENTION" ]] || { echo "이미 ${RETENTION}일이다. RETENTION=30 처럼 다른 값을 준다" >&2; exit 1; }
    aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days "$RETENTION"
    echo "$(date +%T) drift log-retention $before -> $RETENTION" >> "$ANS"
    echo "출제 ② 완료 $(date +%T): Terraform 밖에서 인프라 하나를 바꿨다. 무엇인지는 --reveal"
    ;;
  --reveal)
    [[ -s "$ANS" ]] && cat "$ANS" || echo "출제 기록 없음 ($ANS)"
    ;;
  --off)
    [[ -s "$ANS" ]] || { echo "출제 기록 없음 ($ANS)"; exit 0; }
    done_ok=1
    if line=$(grep ' drift ' "$ANS"); then
      before=$(awk '{print $4}' <<< "$line")
      if [[ "$(retention_now)" != "$before" ]]; then
        echo "보존 기간이 아직 출제 값이다. 미션에서 코드에 반영했으면 n, 아니면 y (원래 값 ${before}일로 돌린다)."
        a=n; read -r -p "돌릴까? [y/N] " a < /dev/tty || true    # 붙여 넣은 다음 줄을 대답으로 읽지 않게 터미널에서만 받는다
        [[ "$a" == y ]] && aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days "$before"
        if [[ "$(retention_now)" == "$before" ]]; then echo "off: 로그 보존 ${before}일"
        elif [[ "$a" == n ]]; then echo "보존 기간을 그대로 둔다. terraform plan 에 차이가 없는지 확인한다"
        else echo "보존 기간을 돌리지 못했다. 답 파일은 그대로 둔다 (다시 $0 --off)"; done_ok=0; fi
      fi
    fi
    state=$(gh_ pr view "$BRANCH" --json state -q .state 2>/dev/null || true)
    [[ "$state" == OPEN ]] && gh_ pr close "$BRANCH" --delete-branch && echo "off: 출제 PR 닫음"
    [[ "$state" == MERGED ]] && echo "출제 PR 은 merge 돼 있다. 되돌리기는 미션의 revert PR 로 했는지 확인한다."
    [[ $done_ok == 1 ]] && mv "$ANS" "$ANS.$(date +%Y%m%d-%H%M%S).done"
    ;;
  *) echo "사용법: $0 [--drift | --reveal | --off]" >&2; exit 2 ;;
esac
