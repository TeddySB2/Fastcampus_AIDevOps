#!/usr/bin/env bash
# PreToolUse(Bash) — Headless 전용. Bash 는 Argo CD Application 조회 한 형태만 통과시킨다.
#   kubectl get applications.argoproj.io -n argocd [옵션...]
# 이유: allow 목록에 없어도 Claude Code 는 echo · cat 같은 읽기 전용 명령을 자동으로 통과시킨다.
#       Headless 에서는 Grafana 토큰이 프로세스 환경 변수에 있으므로 그런 명령도 막아야 한다.
#       셸 확장 · 연결 문자($ ; | & < > ` ( ) { } \ 줄바꿈)가 있으면 막는다.
# exit 2 = 차단 (stderr 가 Claude 에게 전달된다). 입력을 읽지 못해도 막는다.
set -uo pipefail
input=$(cat)
cmd=$(printf '%s' "$input" | python3 -c 'import json,sys; print(json.load(sys.stdin)["tool_input"]["command"])' 2>/dev/null) || {
  echo "BLOCKED: Headless 에서 Bash 입력을 읽지 못했다." >&2; exit 2; }

allowed_re="^kubectl get applications\.argoproj\.io -n argocd( [-A-Za-z0-9_=.,:'\"/]+)*$"
if [[ "$cmd" != *$'\n'* && "$cmd" =~ $allowed_re ]]; then
  exit 0
fi
echo "BLOCKED: Headless 에서 Bash 는 'kubectl get applications.argoproj.io -n argocd …' 조회만 허용된다. 다른 방법으로 돌아가지 말고 그 항목을 '조회 실패' 로 적는다." >&2
exit 2
