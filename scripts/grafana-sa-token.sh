#!/usr/bin/env bash
# Grafana 에 Claude 용 Viewer 서비스 계정을 만들고 토큰을 발급한다 (사람이 실행, 2-1 · Part 7 4-2).
#   kubectl -n observability port-forward svc/kube-prometheus-stack-grafana 3000:80 &
#   ./scripts/grafana-sa-token.sh --keychain     # 대화형: 토큰을 macOS 키체인에 넣는다. 화면에는 찍지 않는다
#   ./scripts/grafana-sa-token.sh                # Headless 틀(scripts/headless/run.sh)만: export 두 줄을 표준 출력에 낸다
# - 대화형 세션에서는 `source <(…)` 로 셸에 export 하지 않는다. Claude 의 Bash 가 그 환경을 물려받는다(T19).
#   키체인의 토큰은 scripts/mcp/grafana.sh 가 읽어 Grafana MCP 서버 프로세스에만 넘긴다. --keychain 뒤에 Claude 를 다시 띄운다.
# - admin 비밀번호는 Secret 에서 읽어 이 스크립트 안에서만 쓴다. 화면에 출력하지 않는다.
# - Grafana 에 PV 가 없어서 Pod 가 재시작되면 서비스 계정이 사라진다. 그때 다시 실행한다.
# - 토큰은 파일 · Git 에 저장하지 않는다. 만료 기본 8시간. 만료되면(Grafana MCP 가 401) --keychain 으로 다시 실행한다
#   — 키체인의 같은 항목을 덮어쓴다(-U). 지우기: security delete-generic-password -s <service> -a <account>
# - Claude 는 이 스크립트를 실행하지 않는다(Hook `.claude/hooks/secret-read-gate.py` 가 막는다).
set -euo pipefail
MODE=export
case "${1:-}" in
  --keychain) MODE=keychain ;;
  "") ;;
  *) echo "사용법: $0 [--keychain]" >&2; exit 64 ;;
esac
KC_SERVICE=${GRAFANA_KEYCHAIN_SERVICE:-ai-devops-lab-grafana-mcp}
KC_ACCOUNT=${GRAFANA_KEYCHAIN_ACCOUNT:-claude-readonly}
if [[ "$MODE" == keychain ]]; then
  command -v security >/dev/null 2>&1 || { echo "# macOS 키체인(security)이 없다. 다른 OS 의 방법은 미정이다" >&2; exit 1; }
fi
NS=${NS:-observability}
URL=${GRAFANA_URL:-http://localhost:3000}
SA_NAME=${SA_NAME:-claude-readonly}
TTL=${TTL_SECONDS:-28800}

user=$(kubectl -n "$NS" get secret grafana-admin -o jsonpath='{.data.admin-user}' | base64 -d)
pass=$(kubectl -n "$NS" get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d)
api() { curl -sSf -u "$user:$pass" -H 'Content-Type: application/json' "$@"; }

id=$(api "$URL/api/serviceaccounts/search?query=$SA_NAME" | python3 -c '
import json,sys
for a in json.load(sys.stdin).get("serviceAccounts",[]):
    if a["name"]==sys.argv[1]: print(a["id"]); break' "$SA_NAME")
if [[ -z "$id" ]]; then
  id=$(api -X POST "$URL/api/serviceaccounts" -d "{\"name\":\"$SA_NAME\",\"role\":\"Viewer\",\"isDisabled\":false}" | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
  echo "# 서비스 계정 생성: $SA_NAME (Viewer, id=$id)" >&2
fi
role=$(api "$URL/api/serviceaccounts/$id" | python3 -c 'import json,sys;print(json.load(sys.stdin)["role"])')
[[ "$role" == "Viewer" ]] || { echo "# $SA_NAME 의 역할이 $role 이다. Viewer 가 아니면 멈춘다" >&2; exit 1; }

token=$(api -X POST "$URL/api/serviceaccounts/$id/tokens" -d "{\"name\":\"claude-$(date +%Y%m%d%H%M%S)\",\"secondsToLive\":$TTL}" | python3 -c 'import json,sys;print(json.load(sys.stdin)["key"])')
if [[ "$MODE" == keychain ]]; then
  [[ "$token" =~ ^[A-Za-z0-9_]+$ ]] || { echo "# 토큰의 형태가 예상과 다르다. 키체인에 넣지 않고 멈춘다" >&2; exit 1; }
  # 토큰을 인자로 넘기지 않는다(`ps` 에 보인다). security 의 표준 입력으로 준다.
  printf 'add-generic-password -U -s "%s" -a "%s" -j "Grafana Viewer token for Claude (mcp-grafana)" -w "%s"\n' \
    "$KC_SERVICE" "$KC_ACCOUNT" "$token" | security -i >/dev/null
  unset token
  echo "# 토큰을 키체인에 넣었다 (service=$KC_SERVICE account=$KC_ACCOUNT, 만료 ${TTL}초 = $(date -v "+${TTL}S" '+%Y-%m-%d %H:%M %Z' 2>/dev/null || echo "${TTL}초 뒤"))." >&2
  echo "# 셸에 export 하지 않았다. Claude 를 다시 띄우면 Grafana MCP 가 새 토큰으로 뜬다." >&2
  exit 0
fi
echo "# 토큰 발급 (만료 ${TTL}초). Headless 틀이 아래 두 줄을 읽는다. 대화형 셸에 source 하지 않는다 (--keychain 을 쓴다)" >&2
echo "export GRAFANA_URL=$URL"
echo "export GRAFANA_SERVICE_ACCOUNT_TOKEN=$token"
