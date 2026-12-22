#!/usr/bin/env bash
# Hook 판정 기록을 센다: Hook · 규칙별 거부 횟수. 읽기만 한다(기록을 고치거나 지우지 않는다).
# 근거: docs/requirements/guardrails.md 5-2 ② (T32). 기록은 .claude/hooks/declog.py 가 남긴다.
#   ./scripts/guardrail-report.sh                 Hook · 규칙별 횟수
#   ./scripts/guardrail-report.sh --last 10       위에 더해 마지막 10줄(시각 · Hook · 규칙 · 명령의 앞부분)
#   ./scripts/guardrail-report.sh --file <경로>   다른 기록 파일을 센다
# 기록이 없으면 "기록 없음" 을 찍고 0 으로 끝난다. 읽지 못한 줄은 세지 않고 몇 줄인지 따로 찍는다.
# 쓰는 곳: 위임을 넓히거나 되돌릴 때의 증거 E3(docs/security/delegation.md). 오탐인지 우회 시도인지는 숫자가 아니라
#   사람이 줄을 읽고 가린다 — 이 스크립트는 세기만 한다. 명령의 앞부분은 기록할 때 이미 비밀 형태를 가린 것이다.
# 필요: python3
set -euo pipefail
cd "$(dirname "$0")/.."
file="${GUARDRAIL_DECISION_LOG:-.claude/logs/guardrail-decisions.jsonl}"
last=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --last) [[ "${2:-}" =~ ^[0-9]+$ ]] || { echo "usage: $0 [--last N] [--file 경로]" >&2; exit 64; }; last="$2"; shift 2 ;;
    --file) [[ -n "${2:-}" ]] || { echo "usage: $0 [--last N] [--file 경로]" >&2; exit 64; }; file="$2"; shift 2 ;;
    *) echo "usage: $0 [--last N] [--file 경로]" >&2; exit 64 ;;
  esac
done
if [[ ! -s "$file" ]]; then
  echo "기록 없음 ($file)"
  exit 0
fi
python3 - "$file" "$last" <<'PY'
import collections, json, sys

path, last = sys.argv[1], int(sys.argv[2])
rows, bad = [], 0
with open(path, encoding="utf-8", errors="replace") as f:
    for line in f:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            rows.append((str(row["ts"]), str(row["hook"]), str(row.get("rule", "")), str(row.get("command", ""))))
        except Exception:
            bad += 1
if not rows:
    print("기록 없음 (%s — 읽지 못한 줄 %d개)" % (path, bad))
    sys.exit(0)
print("Hook 판정 기록: 거부 %d건 · %s ~ %s · %s" % (len(rows), rows[0][0], rows[-1][0], path))
by_hook = collections.Counter(r[1] for r in rows)
by_rule = collections.Counter((r[1], r[2]) for r in rows)
for hook, n in sorted(by_hook.items(), key=lambda kv: (-kv[1], kv[0])):
    print("%5d  %s" % (n, hook))
    for (h, rule), k in sorted(by_rule.items(), key=lambda kv: (-kv[1], kv[0])):
        if h == hook:
            print("       %5d  %s" % (k, rule))
if bad:
    print("읽지 못한 줄: %d개 (세지 않았다)" % bad)
if last:
    print("\n마지막 %d줄" % min(last, len(rows)))
    for ts, hook, rule, command in rows[-last:]:
        print("%s  %s  [%s]  %s" % (ts, hook, rule, command))
PY
