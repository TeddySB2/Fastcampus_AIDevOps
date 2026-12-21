#!/usr/bin/env bash
# Grafana MCP 서버를 띄운다. Viewer 토큰을 macOS 키체인에서 읽어 **이 서버 프로세스에만** 넘긴다.
# .mcp.json 의 grafana 서버가 이 스크립트를 실행한다. 사람도 Claude 도 직접 돌리지 않는다
# (Claude 의 Bash 는 Hook `.claude/hooks/secret-read-gate.py` 가 막는다).
#   근거: docs/requirements/prompt-secrets.md "4-2. Grafana 토큰을 Claude 의 셸에서 뺀다" (T19)
#   토큰 넣기 · 다시 넣기(사람): ./scripts/grafana-sa-token.sh --keychain   (docs/security/prompt-data.md 7장)
#
# - 셸에 export 된 GRAFANA_SERVICE_ACCOUNT_TOKEN 은 쓰지 않는다(지운다). 토큰의 출처는 키체인 하나다.
# - 토큰은 인자로 넘기지 않는다(`ps` 에 보인다). 서버의 환경 변수로만 간다. 화면 · 파일 · 로그에 찍지 않는다.
# - 키체인에 없으면 서버를 띄우지 않고 끝낸다(1). Claude 는 Grafana 조회를 "확인 필요" 로 보고한다.
# - 인자는 .mcp.json 이 준다. 첫 인자가 mcp-grafana 가 아니면 멈춘다(64) — 토큰을 다른 프로그램에 넘기지 않는다.
set +x   # `bash -x` 로 불려도 토큰이 trace 에 찍히지 않게 한다
set -euo pipefail
SERVICE=${GRAFANA_KEYCHAIN_SERVICE:-ai-devops-lab-grafana-mcp}
ACCOUNT=${GRAFANA_KEYCHAIN_ACCOUNT:-claude-readonly}

unset GRAFANA_SERVICE_ACCOUNT_TOKEN GRAFANA_API_KEY
if [[ "${1:-}" != mcp-grafana@* ]]; then
  echo "grafana.sh: 첫 인자는 mcp-grafana@<버전> 이어야 한다 (.mcp.json 이 준다)" >&2
  exit 64
fi
if ! command -v security >/dev/null 2>&1; then
  echo "grafana.sh: macOS 키체인(security)이 없다. 다른 OS 의 방법은 미정이다 (docs/requirements/prompt-secrets.md)" >&2
  exit 1
fi
if ! token=$(security find-generic-password -s "$SERVICE" -a "$ACCOUNT" -w 2>/dev/null) || [[ -z "$token" ]]; then
  echo "grafana.sh: 키체인에 Grafana 토큰이 없다 (service=$SERVICE account=$ACCOUNT)." >&2
  echo "            사람이 ./scripts/grafana-sa-token.sh --keychain 을 실행한 뒤 Claude 를 다시 띄운다." >&2
  exit 1
fi
export GRAFANA_SERVICE_ACCOUNT_TOKEN="$token"
unset token
exec uvx "$@"
