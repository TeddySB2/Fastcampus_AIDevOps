#!/usr/bin/env bash
# 사람이 실행한다. plan 게이트를 통과한 **그 plan 파일**만 apply 한다 (승인한 것 = 실행하는 것).
# 근거: docs/requirements/approval-gate.md "2-2" — 게이트와 apply 사이에 plan 을 다시 만들지 않는다.
#
#   terraform -chdir=infra/cluster plan -var-file=dev.tfvars -out=tfplan     # plan 은 따로 만든다
#   scripts/gate/tf-apply.sh infra/cluster tfplan                             # 게이트 → 확인 → 그 파일을 apply
#
#   게이트의 판정   이 스크립트가 하는 것
#   통과 (0)        `yes` 를 입력하면 apply
#   승인 (10)       보안 그룹 변경 요약을 보이고 `approve` 를 입력하면 apply
#   차단 (20)       apply 하지 않는다. 종료 코드 20
#   판정 불가 (30)  apply 하지 않는다. 종료 코드 30
#
# plan 파일의 SHA-256 을 게이트 전에 재고 apply 직전에 다시 잰다. 다르면 멈춘다(종료 코드 40).
# plan 뒤에 state 가 바뀌었으면 Terraform 이 그 plan 을 거절한다(stale plan) — 그때는 plan 부터 다시 한다.
# Claude 는 이 스크립트를 실행하지 않는다: 터미널(TTY)이 아니거나 Claude Code 의 셸이면 멈춘다(종료 코드 2).
set -euo pipefail

usage() { echo "사용법: $0 <terraform 디렉터리> <plan 파일(디렉터리 기준 또는 절대 경로)>" >&2; exit 2; }
[[ $# -eq 2 ]] || usage
dir=$1 plan=$2
here=$(cd "$(dirname "$0")" && pwd)

if [[ -n "${CLAUDECODE:-}" || ! -t 0 || ! -t 1 ]]; then
  echo "멈춤: apply 는 사람이 터미널에서 직접 한다 (TTY 가 아니거나 Claude Code 의 셸이다)." >&2
  exit 2
fi
[[ -d "$dir" ]] || { echo "멈춤: 디렉터리가 없다: $dir" >&2; exit 2; }
planpath=$plan; [[ "$plan" = /* ]] || planpath="$dir/$plan"
[[ -f "$planpath" ]] || { echo "멈춤: plan 파일이 없다: $planpath" >&2; exit 2; }

sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
before=$(sha "$planpath")
echo "plan 파일: $planpath"
echo "SHA-256 : $before"
echo

# plan JSON 은 파일로 남기지 않는다(Secret 값이 들어 있을 수 있다). 게이트로 바로 넘긴다.
set +e
terraform -chdir="$dir" show -json "$plan" | "$here/sg-plan-gate.py"
rc=("${PIPESTATUS[@]}")
set -e
if [[ ${rc[0]} -ne 0 ]]; then
  echo "멈춤: terraform show 가 실패했다 (종료 코드 ${rc[0]}). apply 하지 않는다." >&2
  exit 30
fi
echo
case ${rc[1]} in
  0)  want=yes;     echo "게이트: 통과. 이 plan 을 apply 하려면 yes 를 입력한다." ;;
  10) want=approve; echo "게이트: 승인 필요. 위 보안 그룹 변경을 승인하고 이 plan 을 apply 하려면 approve 를 입력한다." ;;
  20) echo "게이트: 차단. apply 하지 않는다. 변경을 고치고 plan 부터 다시 한다." >&2; exit 20 ;;
  *)  echo "게이트: 판정 불가 (종료 코드 ${rc[1]}). apply 하지 않는다." >&2; exit 30 ;;
esac
read -r -p "> " answer
if [[ "$answer" != "$want" ]]; then
  echo "취소: apply 하지 않았다."
  exit 1
fi

after=$(sha "$planpath")
if [[ "$after" != "$before" ]]; then
  echo "멈춤: 게이트가 본 plan 파일과 지금 파일이 다르다 ($before → $after). apply 하지 않는다." >&2
  exit 40
fi
echo "apply: $planpath ($before)"
exec terraform -chdir="$dir" apply "$plan"
