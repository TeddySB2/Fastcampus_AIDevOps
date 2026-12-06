#!/usr/bin/env bash
# 모의 장애 출제 (Part 5 6장, docs/requirements/mock-incident.md). 혼자 할 때 "출제자" 역할을 한다.
# 무엇을 켰는지는 화면 · 저장소 · Slack 에 남기지 않는다. 저장소 밖 파일($MOCK_DIR/answer)에만 적는다.
#   ./scenarios/mock-incident.sh            # 무작위로 고르고 켠다. 켠 시각만 출력한다
#   ./scenarios/mock-incident.sh --reveal   # 대응이 끝난 뒤: 무엇을 언제 켰는지 보여 준다
#   ./scenarios/mock-incident.sh --off      # 평가가 끝난 뒤: 켠 것을 모두 끄고 답 파일을 치운다
# 알람(OrderFailureRateHigh 14.4배)은 켠 뒤 약 10 ~ 20분에 울린다. 45분 안에 대응할 시간이 남도록 실패율 50% 이상만 고른다.
# 고르는 것: 주문 경로 장애 1개(반드시) + 주문과 상관없는 장애 1개(반반 확률, "같은 시각 다른 문제" 연습)
# 후보는 flagd 에 실제로 있는 플래그 · variant 만 쓴다(./flag.sh --list).
set -euo pipefail
cd "$(dirname "$0")"
DIR="${MOCK_DIR:-$HOME/.ai-devops-mock}"
ANS="$DIR/answer"
mkdir -p "$DIR" && chmod 700 "$DIR"

case "${1:-}" in
  --reveal) [[ -s "$ANS" ]] && cat "$ANS" || echo "출제 기록 없음 ($ANS)"; exit 0 ;;
  --off)
    [[ -s "$ANS" ]] || { echo "출제 기록 없음 ($ANS)"; exit 0; }
    grep -v '^#' "$ANS" | while read -r _ flag _; do ./flag.sh "$flag" off >/dev/null && echo "off: $flag"; done
    mv "$ANS" "$ANS.$(date +%Y%m%d-%H%M%S).done"; exit 0 ;;
  "") ;;
  *) echo "사용법: $0 [--reveal | --off]" >&2; exit 2 ;;
esac

[[ -s "$ANS" ]] && { echo "이미 출제돼 있다. 끝났으면 $0 --off" >&2; exit 1; }
on=$(./flag.sh --list | grep -v "default=off" || true)
[[ -z "$on" ]] || { echo "켜진 플래그가 있다. 먼저 끈다:"; echo "$on"; exit 1; } >&2

picks=$(./flag.sh --list | python3 -c '
import random, re, sys
fl = {}
for line in sys.stdin:
    m = re.match(r"(\S+)\s+default=\S+\s+variants=\[(.*)\]", line)
    if m: fl[m.group(1)] = [v.strip(" \x27\"") for v in m.group(2).split(",")]
def ok(name, prefer):
    vs = [v for v in fl.get(name, []) if v not in ("off", "")]
    vs = [v for v in vs if v in prefer] or ([] if prefer else vs)
    return [(name, v) for v in vs]
main = ok("paymentFailure", ["50%", "75%"]) + ok("paymentUnreachable", ["on"])
noise = ok("adFailure", ["on"]) + ok("recommendationCacheFailure", ["on"]) + ok("imageSlowLoad", ["5sec", "10sec"])
if not main: sys.exit("주문 경로 후보 플래그가 없다")
out = [random.choice(main)]
if noise and random.random() < 0.5: out.append(random.choice(noise))
random.shuffle(out)
print("\n".join(f"{n} {v}" for n, v in out))')

{ echo "# 모의 장애 출제 $(date '+%F') — 대응이 끝날 때까지 열지 않는다"; } > "$ANS"
echo "출제 중… (1 ~ 2분 걸린다. 무엇을 켜는지는 보이지 않는다)"
n=$(grep -c . <<< "$picks"); i=0
while read -r flag variant; do
  ./flag.sh "$flag" "$variant" >/dev/null
  echo "$(date +%T) $flag $variant" >> "$ANS"
  i=$((i + 1)); [[ $i -lt $n ]] && sleep $((RANDOM % 40 + 20))
done <<< "$picks"
chmod 600 "$ANS"
echo "출제 완료 $(date +%T). 켠 시각은 답 파일에 있다. 무엇을 켰는지는 대응이 끝난 뒤 --reveal"
