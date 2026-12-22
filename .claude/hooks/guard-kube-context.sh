#!/usr/bin/env bash
# PreToolUse(Bash): prod 컨텍스트·네임스페이스를 향한 쓰기 명령을 막는다.
# settings.json 의 deny 목록이 1차 방어선이고, 이 Hook 은 우회 표현(파이프, &&, --context)을 잡는 2차 방어선이다.
# exit 2 = 차단 (stderr 내용이 Claude 에게 전달됨)
set -uo pipefail
input=$(cat)
# 실제로 실행되는 kubectl · helm · argocd 명령만 본다(cmdparse.py). PR 본문 · 커밋 메시지 · 따옴표 친 heredoc 안의
# 글자는 명령이 아니다(오탐 수정 — docs/requirements/guardrails.md 5-1 ③). `sh -c '…'` · `$( … )` 안의 명령은 본다.
# 명령을 읽지 못하면(따옴표가 안 맞는 등) 예전처럼 명령 전체의 글자를 본다(막는 쪽으로 떨어진다).
here=$(cd "$(dirname "$0")" && pwd)
if ! cmd=$(printf '%s' "$input" | python3 -B "$here/cmdparse.py" --kube 2>/dev/null); then
  cmd=$(printf '%s' "$input" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null || true)
fi
[[ -z "$cmd" ]] && exit 0

# 막을 때 한 줄 남긴다(declog.py → .claude/logs/guardrail-decisions.jsonl, 5-2 ②). 기록이 실패해도 판정은 그대로다.
log_block() {
  printf '%s' "$input" | python3 -B "$here/declog.py" guard-kube-context "$1" >/dev/null 2>&1 || true
}

# kubectl / helm / argocd 가 들어간 명령만 검사
grep -Eq '(^|[;&| ])(kubectl|helm|argocd)( |$)' <<<"$cmd" || exit 0

write_re='(kubectl|helm|argocd)[^;&|]*( apply| create| edit| patch| delete| scale| set | label| annotate| drain| cordon| rollout (restart|undo)| install| upgrade| uninstall| rollback| app (sync|set|delete|rollback))'
if grep -Eq "$write_re" <<<"$cmd"; then
  ctx=$(kubectl config current-context 2>/dev/null || echo unknown)
  # product-catalog 같은 이름에 걸리지 않게 prod / production 을 단어 단위로만 본다
  if grep -Eqi '(^|[^[:alnum:]])prod(uction)?([^[:alnum:]]|$)' <<<"$ctx $cmd"; then
    log_block prod-write
    echo "BLOCKED: prod 컨텍스트/네임스페이스에 대한 쓰기 명령입니다 (context=$ctx). 변경은 PR 로 제안하세요." >&2
    exit 2
  fi
  log_block cluster-write
  echo "BLOCKED: 클러스터 쓰기 명령은 이 저장소 규칙상 Claude 가 실행하지 않습니다. 명령·영향·롤백 방법을 제시하고 사람에게 맡기세요." >&2
  exit 2
fi
exit 0
