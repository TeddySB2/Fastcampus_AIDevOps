#!/usr/bin/env bash
# Headless 실행 틀: 사람 없이 정해진 시각에 Claude(`claude -p`)로 L1(조회 · 보고) 작업을 돌린다.
# 근거: docs/requirements/automation.md "Headless 실행의 가드레일", docs/automation/catalog.md 6장 1 · 2.
#
#   ./scripts/headless/run.sh daily-health            # dry-run (기본): 무엇을 할지만 보인다. Claude 를 부르지 않는다
#   ./scripts/headless/run.sh daily-health --run      # 실제 실행
#   ./scripts/headless/run.sh daily-health --run --force   # 오늘 결과가 있어도 다시 돌려 같은 파일을 덮어쓴다
#   ./scripts/headless/run.sh weekly-report --run     # 주 단위 작업: 결과의 키가 날짜가 아니라 지난주의 ISO 주차다
#
# 종료 코드
#    0  정상 (dry-run 포함)
#   10  확인 필요 이상 (판정이 `확인 필요` 또는 `즉시 대응`)
#   20  사전 확인 실패 (context · 클러스터 · port-forward · 토큰. Claude 를 부르지 않았다)
#   30  실행 실패 (시간 · 턴 · 비용 초과, 조회 실패, 판정 줄 없음, Claude 오류)
#   64  사용법 오류
#   75  이미 돌고 있음 (잠금)
#  같은 날(주 단위 작업은 같은 주) 다시 돌려 건너뛴 경우에는 이미 있는 결과 파일의 판정대로 0 또는 10 을 낸다.
#
# 이 틀이 하는 일 (Claude 가 아니라 셸이 한다)
#   - kubectl context · 클러스터 연결 확인
#   - Grafana port-forward (전용 포트) 열기 · 닫기
#   - 작업이 정한 수집 스크립트 실행 (JOB_COLLECT_SCRIPT. 토큰을 발급하기 전에 한 번만 돌리고 출력을 프롬프트에 붙인다)
#   - Grafana Viewer 토큰 발급 (scripts/grafana-sa-token.sh, 스펙 4장 예외). 토큰은 이 프로세스의 변수로만 두고
#     파일 · 로그 · 감사 로그에 남기지 않는다
#   - 잠금 · 멱등 · 시간 제한 · 재시도 · 결과 파일 · 감사 로그 · 맥 알림
#
# 환경 변수
#   HEADLESS_OUT            출력 디렉터리 (기본 <저장소>/.headless, Git 에 올리지 않는다)
#   HEADLESS_GRAFANA_PORT   port-forward 로컬 포트 (기본 13000. 사람이 쓰는 3000 과 겹치지 않게)
#   HEADLESS_NOTIFY=0       맥 알림 끄기
#   HEADLESS_CLAUDE_BIN / HEADLESS_TOKEN_SCRIPT   테스트용 (가짜로 바꿔 틀만 검증할 때)
set -uo pipefail

EX_OK=0; EX_ESCALATE=10; EX_PREFLIGHT=20; EX_FAILED=30; EX_USAGE=64; EX_LOCKED=75

REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO" || exit "$EX_USAGE"
HERE="scripts/headless"

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; }

JOB=""; MODE="dry-run"; FORCE=0
for arg in "$@"; do
  case "$arg" in
    --run) MODE="run" ;;
    --force) FORCE=1 ;;
    -h|--help) usage; exit "$EX_OK" ;;
    -*) echo "모르는 옵션: $arg" >&2; usage >&2; exit "$EX_USAGE" ;;
    *) [[ -z "$JOB" ]] || { echo "작업은 하나만 준다" >&2; exit "$EX_USAGE"; }; JOB="$arg" ;;
  esac
done
[[ "$JOB" =~ ^[a-z0-9-]+$ && -f "$HERE/jobs/$JOB.sh" ]] || {
  echo "작업 이름이 없거나 정의 파일이 없다: '${JOB}'" >&2
  echo "있는 작업: $(ls "$HERE/jobs" | sed 's/\.sh$//' | tr '\n' ' ')" >&2
  exit "$EX_USAGE"
}
# shellcheck source=/dev/null
source "$HERE/jobs/$JOB.sh"

OUT="${HEADLESS_OUT:-$REPO/.headless}"
PORT="${HEADLESS_GRAFANA_PORT:-13000}"
CLAUDE_BIN="${HEADLESS_CLAUDE_BIN:-$(command -v claude || true)}"
TOKEN_SCRIPT="${HEADLESS_TOKEN_SCRIPT:-$REPO/scripts/grafana-sa-token.sh}"
GRAFANA_LOCAL="http://localhost:$PORT"
TOKEN_TTL=$((JOB_TIMEOUT_SEC + 300))

# 작업 정의가 주지 않은 값의 기본 (아침 점검의 값이다)
JOB_PERIOD="${JOB_PERIOD:-day}"                 # day: 키 = 오늘 날짜. week: 키 = 지난주의 ISO 주차
JOB_TITLE="${JOB_TITLE:-아침 점검}"             # 알림 제목
JOB_COLLECT_SCRIPT="${JOB_COLLECT_SCRIPT:-}"    # 틀이 Claude 보다 먼저 돌리는 수집 스크립트 (없으면 건너뛴다)
JOB_DONE_FILE="${JOB_DONE_FILE:-}"              # 이 파일(%KEY% 를 키로 바꾼다)이 저장소에 있으면 이미 끝난 일로 본다
declare -p JOB_VERDICTS_OK >/dev/null 2>&1       || JOB_VERDICTS_OK=("정상")
declare -p JOB_VERDICTS_ESCALATE >/dev/null 2>&1 || JOB_VERDICTS_ESCALATE=("확인 필요" "즉시 대응")
declare -p JOB_PREFLIGHT_BINS >/dev/null 2>&1    || JOB_PREFLIGHT_BINS=()

DATE=$(TZ=Asia/Seoul date +%F)                  # 오늘 (KST 날짜)
RUN_ID="$(TZ=Asia/Seoul date +%Y%m%dT%H%M%S)-$$"
KEY="$DATE"; WEEK_S=""; WEEK_E=""; WEEK_SP=""; WEEK_PREV=""
case "$JOB_PERIOD" in
  day) ;;
  week)
    # 지난주 월요일(S) · 이번 주 월요일(E) · 그 전 주 월요일(S') 과 두 주의 ISO 주차. 모두 KST 날짜.
    read -r KEY WEEK_S WEEK_E WEEK_SP WEEK_PREV < <(python3 - "$DATE" <<'PY'
import sys, datetime as dt
today = dt.date.fromisoformat(sys.argv[1])
e = today - dt.timedelta(days=today.weekday())
s, sp = e - dt.timedelta(days=7), e - dt.timedelta(days=14)
name = lambda d: "%d-W%02d" % d.isocalendar()[:2]
print(name(s), s, e, sp, name(sp))
PY
    )
    [[ "$KEY" =~ ^[0-9]{4}-W[0-9]{2}$ && -n "$WEEK_PREV" ]] || { echo "주차를 계산하지 못했다 (python3 확인)" >&2; exit "$EX_USAGE"; }
    ;;
  *) echo "JOB_PERIOD 는 day 또는 week 다: '$JOB_PERIOD'" >&2; exit "$EX_USAGE" ;;
esac
RESULT="$OUT/$JOB/$KEY.md"                      # 결과 파일의 키: 날짜 또는 주차
FAILED_LOG="$OUT/$JOB/$KEY.failed.log"
DONE_FILE="${JOB_DONE_FILE//%KEY%/$KEY}"
AUDIT="$OUT/audit.log"
LOCK="$OUT/locks/$JOB.lock"

CLAUDE_ARGS=(
  -p --restricted
  --tools "$JOB_TOOLS"
  --permission-mode dontAsk
  --settings "$HERE/settings.json"
  --strict-mcp-config --mcp-config "$HERE/mcp.json"
  --allowedTools "${JOB_ALLOWED_TOOLS[@]}"
  --max-turns "$JOB_MAX_TURNS"
  --max-budget-usd "$JOB_MAX_BUDGET_USD"
  --output-format json
)

now_iso() { TZ=Asia/Seoul date +%Y-%m-%dT%H:%M:%S%z; }

# ---------------------------------------------------------------- dry-run
if [[ "$MODE" == "dry-run" ]]; then
  cat <<EOF
[dry-run] 아무것도 실행하지 않았다. 실제 실행은 --run 을 붙인다.

작업        $JOB — $JOB_DESC
날짜 (KST)  $DATE$( [[ "$JOB_PERIOD" == week ]] && printf '\n대상 주     %s  (%s 00:00 ~ %s 00:00 KST, 비교 %s 부터)' "$KEY" "$WEEK_S" "$WEEK_E" "$WEEK_SP" )

1. 잠금         $LOCK  (이미 돌고 있으면 종료 코드 $EX_LOCKED)
2. 멱등         $RESULT 가 있으면 건너뛴다 (--force 로 덮어쓰기)$( [[ -f "$RESULT" ]] && echo "  ← 결과가 이미 있다" )$( [[ -n "$DONE_FILE" ]] && printf '\n                %s 가 있으면 건너뛴다 (--force 로도 돌리지 않는다)%s' "$DONE_FILE" "$( [[ -f "$DONE_FILE" ]] && echo "  ← 이미 있다" )" )
3. 사전 확인    kubectl config current-context 에 '$JOB_KUBE_CONTEXT_MATCH' 포함
                kubectl get ns observability$( [[ ${#JOB_PREFLIGHT_BINS[@]} -gt 0 ]] && printf '\n                PATH 에 %s' "${JOB_PREFLIGHT_BINS[*]}" )$( [[ -n "$JOB_COLLECT_SCRIPT" ]] && printf '\n   수집         %s  (틀이 실행한다. 토큰 발급 전, 한 번. 출력을 프롬프트에 붙인다)' "$JOB_COLLECT_SCRIPT" )
4. 준비         kubectl -n observability port-forward svc/kube-prometheus-stack-grafana $PORT:80
                $TOKEN_SCRIPT  (Viewer 토큰, 만료 ${TOKEN_TTL}초, 이 프로세스의 변수로만)
5. Claude 실행  (프롬프트는 stdin: ${JOB_PROMPT_FILES[*]})
EOF
  printf '                %q' "${CLAUDE_BIN:-claude}"; printf ' %q' "${CLAUDE_ARGS[@]}"; printf '\n'
  cat <<EOF
   허용 도구
$(printf '                - %s\n' "${JOB_ALLOWED_TOOLS[@]}")
   한도         시간 ${JOB_TIMEOUT_SEC}초 · 턴 $JOB_MAX_TURNS · 비용 \$$JOB_MAX_BUDGET_USD
   재시도       연결 오류 · 조회 실패 · port-forward 실패만 한 번
6. 출력         결과      $RESULT
                실패 기록 $FAILED_LOG
                감사 로그 $AUDIT
7. 알림         판정이 ${JOB_VERDICTS_OK[*]}이 아니거나 실패하면 맥 알림

종료 코드    $EX_OK 정상 · $EX_ESCALATE 확인 필요 이상 · $EX_PREFLIGHT 사전 확인 실패 · $EX_FAILED 실행 실패 · $EX_LOCKED 이미 돌고 있음
EOF
  exit "$EX_OK"
fi

# ---------------------------------------------------------------- run
mkdir -p "$OUT/$JOB" "$OUT/locks" || { echo "출력 디렉터리를 만들 수 없다: $OUT" >&2; exit "$EX_PREFLIGHT"; }
TMP=$(mktemp -d "${TMPDIR:-/tmp}/headless.XXXXXX") || exit "$EX_PREFLIGHT"

LOCK_HELD=0; STARTED=0; ENDED=0; PF_PID=""; CL_PID=""; WD_PID=""; TOKEN=""; ATTEMPT=1
START_EPOCH=$(date +%s)
TURNS="-"; COST="-"; SESSION="-"; DENIALS="-"

audit() { printf '%s run=%s job=%s %s\n' "$(now_iso)" "$RUN_ID" "$JOB" "$*" >>"$AUDIT"; }

notify() { # 제목, 내용
  [[ "${HEADLESS_NOTIFY:-1}" == "0" ]] && return 0
  command -v osascript >/dev/null 2>&1 || { audit "event=notify result=unavailable"; return 0; }
  osascript -e 'on run argv' -e 'display notification (item 2 of argv) with title (item 1 of argv)' -e 'end run' \
    "$1" "$2" >/dev/null 2>&1 || audit "event=notify result=failed"
}

stop_port_forward() {
  [[ -n "$PF_PID" ]] && { kill "$PF_PID" 2>/dev/null; wait "$PF_PID" 2>/dev/null; }
  PF_PID=""
}

stop_watchdog() {
  [[ -n "$WD_PID" ]] || return 0
  local kids; kids=$(pgrep -P "$WD_PID" 2>/dev/null || true)
  kill "$WD_PID" 2>/dev/null; wait "$WD_PID" 2>/dev/null
  [[ -n "$kids" ]] && kill $kids 2>/dev/null
  WD_PID=""
}

cleanup() {
  stop_watchdog
  # 틀이 중간에 죽어도 Claude 를 남겨 두지 않는다
  [[ -n "$CL_PID" ]] && { kill -TERM "$CL_PID" 2>/dev/null; wait "$CL_PID" 2>/dev/null; }
  stop_port_forward
  TOKEN=""
  if [[ "$STARTED" == 1 && "$ENDED" == 0 ]]; then
    audit "event=end result=failed reason=aborted exit=$EX_FAILED duration_s=$(( $(date +%s) - START_EPOCH ))"
  fi
  [[ "$LOCK_HELD" == 1 ]] && rm -rf "$LOCK"
  rm -rf "$TMP"
}
trap cleanup EXIT
trap 'exit $EX_FAILED' INT TERM HUP

# finish <result> <exit> <reason> [알림 제목] — 끝 줄을 남기고 종료한다
finish() {
  local result="$1" code="$2" reason="$3" title="${4:-}" file="-"
  [[ -f "$RESULT" && "$result" != "failed" && "$result" != "preflight_failed" ]] && file="$RESULT"
  [[ "$result" == "failed" && -f "$FAILED_LOG" ]] && file="$FAILED_LOG"
  audit "event=end result=$result reason=\"$reason\" exit=$code attempts=$ATTEMPT turns=$TURNS cost_usd=$COST denials=$DENIALS session=$SESSION duration_s=$(( $(date +%s) - START_EPOCH )) file=$file"
  ENDED=1
  [[ -n "$title" ]] && notify "$title" "$reason — $file"
  echo "[$JOB] $result ($reason) exit=$code file=$file" >&2
  exit "$code"
}

verdict_of() { # 결과 파일의 마지막 판정 줄
  grep -E '^HEADLESS_VERDICT: ' "$1" 2>/dev/null | tail -1 | sed 's/^HEADLESS_VERDICT: //; s/[[:space:]]*$//'
}

# 1. 잠금 — 이미 돌고 있으면 바로 끝낸다
acquire_lock() {
  local old
  if mkdir "$LOCK" 2>/dev/null; then echo $$ >"$LOCK/pid"; return 0; fi
  old=$(cat "$LOCK/pid" 2>/dev/null || true)
  [[ -z "$old" ]] && { sleep 1; old=$(cat "$LOCK/pid" 2>/dev/null || true); }
  if [[ -n "$old" ]] && kill -0 "$old" 2>/dev/null; then return 1; fi
  rm -rf "$LOCK"                       # 죽은 실행이 남긴 잠금
  mkdir "$LOCK" 2>/dev/null || return 1
  echo $$ >"$LOCK/pid"
}
if ! acquire_lock; then
  audit "event=end result=skipped reason=\"locked by pid $(cat "$LOCK/pid" 2>/dev/null)\" exit=$EX_LOCKED"
  ENDED=1
  echo "[$JOB] 이미 돌고 있다. 끝낸다" >&2
  exit "$EX_LOCKED"
fi
LOCK_HELD=1

in_list() { local x="$1"; shift; local y; for y in "$@"; do [[ "$x" == "$y" ]] && return 0; done; return 1; }

# 2. 멱등 — 이 키(오늘 · 지난주)의 결과가 있으면 다시 돌리지 않는다
if [[ -n "$DONE_FILE" && -f "$DONE_FILE" ]]; then
  audit "event=end result=skipped reason=\"done file exists\" exit=$EX_OK file=$DONE_FILE"
  ENDED=1
  echo "[$JOB] $KEY 는 이미 저장소에 있다: $DONE_FILE. 돌리지 않는다 (지난 결과를 덮어쓰지 않는다)" >&2
  exit "$EX_OK"
fi
if [[ -f "$RESULT" && "$FORCE" == 0 ]]; then
  v=$(verdict_of "$RESULT"); code=$EX_OK
  in_list "$v" "${JOB_VERDICTS_OK[@]}" || code=$EX_ESCALATE
  audit "event=end result=skipped reason=\"exists, verdict=$v\" exit=$code file=$RESULT"
  ENDED=1
  echo "[$JOB] $KEY 결과가 이미 있다: $RESULT (판정: $v). 다시 돌리려면 --force" >&2
  exit "$code"
fi

STARTED=1
audit "event=start mode=run key=$KEY force=$FORCE limits=\"${JOB_TIMEOUT_SEC}s/${JOB_MAX_TURNS}turns/\$${JOB_MAX_BUDGET_USD}\" tools=\"$(IFS=,; echo "${JOB_ALLOWED_TOOLS[*]}")\" prompt=\"${JOB_PROMPT_FILES[*]}\""

# 3. 사전 확인 — 실패하면 Claude 를 부르지 않는다. 재시도하지 않는다
preflight_fail() { finish preflight_failed "$EX_PREFLIGHT" "$1" "Headless $JOB: 사전 확인 실패"; }

for bin in kubectl python3 curl uvx ${JOB_PREFLIGHT_BINS[@]+"${JOB_PREFLIGHT_BINS[@]}"}; do
  command -v "$bin" >/dev/null 2>&1 || preflight_fail "$bin 이 PATH 에 없다"
done
[[ -n "$CLAUDE_BIN" && -x "$CLAUDE_BIN" ]] || preflight_fail "claude 실행 파일을 찾지 못했다"
for f in "${JOB_PROMPT_FILES[@]}" "$HERE/settings.json" "$HERE/mcp.json" ${JOB_COLLECT_SCRIPT:+"$JOB_COLLECT_SCRIPT"}; do
  [[ -f "$f" ]] || preflight_fail "파일이 없다: $f"
done

CTX=$(kubectl config current-context 2>/dev/null || true)
[[ -n "$CTX" && "$CTX" == *"$JOB_KUBE_CONTEXT_MATCH"* ]] \
  || preflight_fail "kubectl context 가 '$JOB_KUBE_CONTEXT_MATCH' 가 아니다 (지금: '${CTX:-없음}')"
kubectl get ns observability -o name --request-timeout=15s >/dev/null 2>"$TMP/kube.err" \
  || preflight_fail "클러스터에 닿지 못했다 (AWS 자격 증명 · kubeconfig 확인): $(tail -1 "$TMP/kube.err" | cut -c1-200)"

# 3-1. 수집 — 작업이 정한 스크립트를 틀이 돌린다 (Claude 가 아니다). 토큰을 발급하기 전에, 한 번만.
#      스크립트는 조회에 실패한 칸을 "확인 필요" 로 적고 0 으로 끝난다. 0 이 아니면 스크립트 자체가 깨진 것이다.
COLLECTED=""
if [[ -n "$JOB_COLLECT_SCRIPT" ]]; then
  HEADLESS_KEY="$KEY" HEADLESS_S="$WEEK_S" HEADLESS_E="$WEEK_E" HEADLESS_SP="$WEEK_SP" HEADLESS_PREV_KEY="$WEEK_PREV" \
    /bin/bash "$JOB_COLLECT_SCRIPT" >"$TMP/collected.md" 2>"$TMP/collect.err" \
    || preflight_fail "수집 스크립트가 실패했다 ($JOB_COLLECT_SCRIPT): $(tail -1 "$TMP/collect.err" | cut -c1-200)"
  [[ -s "$TMP/collected.md" ]] || preflight_fail "수집 스크립트의 출력이 비었다 ($JOB_COLLECT_SCRIPT)"
  COLLECTED="$TMP/collected.md"
  audit "event=collect script=$JOB_COLLECT_SCRIPT bytes=$(wc -c <"$COLLECTED" | tr -d ' ') need_check=$(grep -c '확인 필요' "$COLLECTED" || true)"
fi

# 4. 준비 — port-forward 와 토큰. 반환: 0 성공, 1 일시적(재시도 가능), 2 재시도하지 않음
PREP_REASON=""
prepare_grafana() {
  [[ "${JOB_NEEDS_GRAFANA:-0}" == 1 ]] || return 0
  if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    PREP_REASON="로컬 포트 $PORT 를 다른 프로세스가 쓰고 있다 (HEADLESS_GRAFANA_PORT 로 바꾼다)"; return 2
  fi
  kubectl -n observability port-forward svc/kube-prometheus-stack-grafana "$PORT:80" >"$TMP/pf.log" 2>&1 &
  PF_PID=$!
  local i up=0
  for i in $(seq 1 20); do
    kill -0 "$PF_PID" 2>/dev/null || break
    if curl -sf -m 3 "$GRAFANA_LOCAL/api/health" >/dev/null 2>&1; then up=1; break; fi
    sleep 1
  done
  if [[ "$up" != 1 ]]; then
    PREP_REASON="Grafana port-forward 가 뜨지 않았다: $(tail -1 "$TMP/pf.log" 2>/dev/null | cut -c1-200)"; return 1
  fi
  # 토큰은 변수로만 받는다. 스크립트의 stdout(토큰이 들어 있다)은 파일에 쓰지 않는다
  TOKEN=$(GRAFANA_URL="$GRAFANA_LOCAL" TTL_SECONDS="$TOKEN_TTL" "$TOKEN_SCRIPT" 2>"$TMP/token.err" \
            | sed -n 's/^export GRAFANA_SERVICE_ACCOUNT_TOKEN=//p')
  if [[ -z "$TOKEN" ]]; then
    PREP_REASON="Grafana 토큰 발급 실패: $(tail -1 "$TMP/token.err" 2>/dev/null | cut -c1-200)"; return 2
  fi
  return 0
}

# 5. Claude 실행 — 시간 제한은 여기서 건다(맥에는 timeout 이 없다)
TIMED_OUT=0; CL_RC=0
run_claude() {
  {
    local f
    for f in "${JOB_PROMPT_FILES[@]}"; do
      printf '\n\n<<<<< 파일: %s >>>>>\n\n' "$f"; cat "$f"
    done
    printf '\n\n<<<<< 실행 틀이 준 값 >>>>>\n\n'
    printf -- '- 오늘 날짜: %s (KST)\n- 실행 시각: %s\n- kubectl context: %s (실행 틀이 확인함)\n- 실행 ID: %s\n' \
      "$DATE" "$(now_iso)" "$CTX" "$RUN_ID"
    if [[ "$JOB_PERIOD" == week ]]; then
      printf -- '- 대상 주: %s\n- S (집계 시작): %s 00:00 KST\n- E (집계 끝): %s 00:00 KST\n- S\x27 (전 주 시작): %s 00:00 KST\n- 전 주 이름: %s\n' \
        "$KEY" "$WEEK_S" "$WEEK_E" "$WEEK_SP" "$WEEK_PREV"
    fi
    if [[ -n "$COLLECTED" ]]; then
      printf '\n\n<<<<< 실행 틀이 수집한 자료 (%s) >>>>>\n\n' "$JOB_COLLECT_SCRIPT"; cat "$COLLECTED"
    fi
  } >"$TMP/prompt.md"

  rm -f "$TMP/timeout" "$TMP/out.json" "$TMP/err.log" "$TMP/result.md"
  GRAFANA_URL="$GRAFANA_LOCAL" GRAFANA_SERVICE_ACCOUNT_TOKEN="$TOKEN" \
    "$CLAUDE_BIN" "${CLAUDE_ARGS[@]}" <"$TMP/prompt.md" >"$TMP/out.json" 2>"$TMP/err.log" &
  CL_PID=$!
  local cpid=$CL_PID
  # && 로 잇는다: 감시자를 끌 때 sleep 이 먼저 죽어도 다음 명령(timeout 표시 · kill)으로 넘어가지 않게
  ( sleep "$JOB_TIMEOUT_SEC" && : >"$TMP/timeout" && kill -TERM "$cpid" 2>/dev/null && sleep 10 && kill -KILL "$cpid" 2>/dev/null ) &
  WD_PID=$!
  wait "$cpid"; CL_RC=$?
  CL_PID=""
  stop_watchdog
  TIMED_OUT=0; [[ -f "$TMP/timeout" ]] && TIMED_OUT=1
  return 0
}

# 결과를 가른다 → CLASS(ok · escalate · transient · failed), REASON, VERDICT
CLASS=""; REASON=""; VERDICT=""
TRANSIENT_RE='ECONNRESET|ECONNREFUSED|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|socket hang up|fetch failed|[Cc]onnection error|[Cc]onnection refused|network|[Oo]verloaded|rate.?limit'
classify() {
  local parse="fail" subtype="" is_error="" api_status="" k v
  TURNS="-"; COST="-"; SESSION="-"; DENIALS="-"; VERDICT=""
  if [[ "$TIMED_OUT" == 1 ]]; then CLASS=failed; REASON="시간 제한 ${JOB_TIMEOUT_SEC}초 초과"; return; fi

  while IFS='=' read -r k v; do
    case "$k" in
      parse) parse="$v" ;; subtype) subtype="$v" ;; is_error) is_error="$v" ;;
      num_turns) TURNS="$v" ;; total_cost_usd) COST="$v" ;; session_id) SESSION="$v" ;;
      api_error_status) api_status="$v" ;; denials) DENIALS="$v" ;;
    esac
  done < <(python3 - "$TMP/out.json" "$TMP/result.md" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    if isinstance(d, list):
        d = [x for x in d if isinstance(x, dict) and x.get("type") == "result"][-1]
    if not isinstance(d, dict):
        raise ValueError("not an object")
except Exception:
    print("parse=fail")
    sys.exit(0)
res = d.get("result")
open(sys.argv[2], "w", encoding="utf-8").write(res if isinstance(res, str) else "")
print("parse=ok")
for k in ("subtype", "is_error", "num_turns", "total_cost_usd", "session_id", "api_error_status"):
    print("%s=%s" % (k, str(d.get(k)).replace("\n", " ")))
print("denials=%d" % len(d.get("permission_denials") or []))
PY
)

  if [[ "$parse" != ok ]]; then
    if grep -Eq "$TRANSIENT_RE" "$TMP/err.log" "$TMP/out.json" 2>/dev/null; then
      CLASS=transient; REASON="Claude 연결 오류 (exit $CL_RC)"
    else
      CLASS=failed; REASON="Claude 가 결과 JSON 없이 끝났다 (exit $CL_RC)"
    fi
    return
  fi
  case "$subtype" in
    error_max_turns)      CLASS=failed; REASON="턴 제한 $JOB_MAX_TURNS 초과"; return ;;
    error_max_budget_usd) CLASS=failed; REASON="비용 제한 \$$JOB_MAX_BUDGET_USD 초과"; return ;;
  esac
  if [[ "$subtype" != success || "$is_error" == True ]]; then
    if [[ "$api_status" =~ ^(408|429|5[0-9][0-9])$ ]] || grep -Eq "$TRANSIENT_RE" "$TMP/result.md" "$TMP/err.log" 2>/dev/null; then
      CLASS=transient; REASON="Claude API 오류 (subtype=$subtype status=$api_status)"
    else
      CLASS=failed; REASON="Claude 실행 오류 (subtype=$subtype status=$api_status exit=$CL_RC)"
    fi
    return
  fi

  # 마지막 빈 줄 아닌 줄이 판정 줄이어야 한다
  VERDICT=$(grep -v '^[[:space:]]*$' "$TMP/result.md" | tail -1 | sed -n 's/^HEADLESS_VERDICT: //p' | sed 's/[[:space:]]*$//')
  if [[ -z "$VERDICT" ]]; then
    CLASS=failed; REASON="판정 줄(HEADLESS_VERDICT)이 없다. 결과를 믿을 수 없다"
  elif in_list "$VERDICT" "${JOB_VERDICTS_OK[@]}"; then
    CLASS=ok; REASON="판정: $VERDICT"
  elif in_list "$VERDICT" "${JOB_VERDICTS_ESCALATE[@]}"; then
    CLASS=escalate; REASON="판정: $VERDICT"
  elif [[ "$VERDICT" == "조회 실패" ]]; then
    CLASS=transient; REASON="판정: 조회 실패 (Grafana 조회가 전부 실패)"
  else
    CLASS=failed; REASON="판정 줄(HEADLESS_VERDICT)의 값이 이 작업의 것이 아니다. 결과를 믿을 수 없다"; VERDICT=""
  fi
}

write_failed_log() {
  {
    echo "# $JOB $KEY 실패 기록 — run=$RUN_ID attempt=$ATTEMPT $(now_iso)"
    echo "# 사유: $REASON"
    echo
    echo "## Claude 의 답 (있으면)"
    [[ -s "$TMP/result.md" ]] && cat "$TMP/result.md" || echo "(없음)"
    echo
    echo "## stderr (마지막 40줄)"
    tail -40 "$TMP/err.log" 2>/dev/null || true
  } >"$FAILED_LOG.tmp" && mv -f "$FAILED_LOG.tmp" "$FAILED_LOG"
}

while :; do
  prepare_grafana; prc=$?
  if [[ "$prc" != 0 ]]; then
    stop_port_forward; TOKEN=""
    if [[ "$prc" == 1 && "$ATTEMPT" == 1 ]]; then
      audit "event=retry attempt=1 reason=\"$PREP_REASON\""; ATTEMPT=2; sleep 5; continue
    fi
    preflight_fail "$PREP_REASON"
  fi

  run_claude
  stop_port_forward; TOKEN=""
  classify

  if [[ "$CLASS" == transient && "$ATTEMPT" == 1 ]]; then
    audit "event=retry attempt=1 reason=\"$REASON\" turns=$TURNS cost_usd=$COST"; ATTEMPT=2; sleep 5; continue
  fi
  break
done

# 6. 결과 — 성공한 실행만 결과 파일을 남긴다 (원자적으로 한 파일)
case "$CLASS" in
  ok|escalate)
    {
      echo "<!-- headless: job=$JOB run=$RUN_ID generated=$(now_iso) session=$SESSION turns=$TURNS cost_usd=$COST attempts=$ATTEMPT denials=$DENIALS -->"
      cat "$TMP/result.md"
      echo
    } >"$RESULT.tmp" && mv -f "$RESULT.tmp" "$RESULT" \
      || { REASON="결과 파일을 쓰지 못했다: $RESULT"; finish failed "$EX_FAILED" "$REASON" "Headless $JOB: 실행 실패"; }
    rm -f "$FAILED_LOG"
    if [[ "$CLASS" == ok ]]; then
      finish ok "$EX_OK" "$REASON"
    else
      finish escalate "$EX_ESCALATE" "$REASON" "$JOB_TITLE $KEY: $VERDICT"
    fi
    ;;
  *)
    [[ "$CLASS" == transient ]] && REASON="$REASON — 재시도 뒤에도 실패"
    write_failed_log
    finish failed "$EX_FAILED" "$REASON" "Headless $JOB: 실행 실패"
    ;;
esac
