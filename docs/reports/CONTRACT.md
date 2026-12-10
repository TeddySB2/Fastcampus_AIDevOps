# 계약: 주간 운영 리포트

> 근거: `docs/requirements/weekly-report.md`(플랫폼팀 · 결제 서비스 오너 회의), `specs/observability.md`(SLI · 보존 · 권한), `CLAUDE.md`(팀 규칙).
> 리포트의 **항목 · 출처 · 집계 기간 · 비교 기준 · 형식**을 고정한다. Claude 는 이 계약대로만 만든다. **계약에 없는 것은 쓰지 않는다.**
> 리포트를 만드는 Skill 과 정기 실행 작업은 이 문서를 그때 읽어서 쓴다(쿼리 · 기준을 베껴 두지 않는다). 계약을 바꿀 때는 PR 로 한다.
> 회의에서 정한 것과 이 문서를 쓰면서 정한 것을 가른다. 뒤쪽은 9장에 모았고 승인자가 PR 에서 확인한다.
> 명령 · 쿼리 가운데 실행해 보지 못한 것은 9장 끝에 "미검증" 으로 적었다. 리포트는 `/weekly-report`(`.claude/skills/weekly-report/SKILL.md`)로 만든다.

## 1. 독자 · 주기 · 이름

| 항목 | 값 |
| --- | --- |
| 독자 | 플랫폼팀 주간 회의(월요일 오전), 결제 서비스 오너 |
| 집계 기간 | **지난주 월요일 00:00 ~ 일요일 24:00 KST** (7일 · 168시간). 끝은 다음 월요일 00:00 KST 와 같은 시각이다 |
| 비교 기준 | 그 전 주 같은 기간 |
| 만드는 시각 | 월요일 오전 (정기 실행은 08:30) |
| 이름 | 집계한 주의 ISO 주차 `<YYYY-Www>`. 예: 2026-11-30(월) ~ 2026-12-06(일) → `2026-W49` |
| 파일 | `docs/reports/weekly/<YYYY-Www>.md` |
| 대상 | 클러스터 `ai-devops-lab-dev` 의 `otel-demo-dev` · `observability`, 이 저장소, dev 계정. 값은 `specs/observability.md` 2장을 그때 읽는다 |

## 2. 집계 기간을 출처마다 적는 법

아래에서 `S` = 집계 시작(지난주 월요일 00:00 KST), `E` = 집계 끝(다음 월요일 00:00 KST), `S'` = 전 주 시작(`S` − 7일)이다. 리포트 머리에 `S` · `E` · `S'` 를 절대 시각(KST)으로 적는다.

| 출처 | 기간을 넣는 법 | 주의 |
| --- | --- | --- |
| Prometheus (Grafana MCP) | instant 조회, 평가 시각 = `E`(오프셋 `+09:00` 을 붙인다), 창 `[7d]` | 보존이 2일이라 창의 일부만 데이터가 있다(4-1 "측정 시간") |
| GitHub (`gh`) | `<S>..<E − 1초>` 를 `+09:00` 으로 적는다. 예: `2026-11-30T00:00:00+09:00..2026-12-06T23:59:59+09:00` | 날짜만 쓰면 UTC 로 읽힌다 |
| Argo CD 이력 | `deployedAt` 이 `S` 이상 `E` 미만인 줄 | kubectl 로 보면 UTC 다. KST 로 바꿔 센다 |
| 장애 기록 | 머리표의 "시작" 이 `S` 이상 `E` 미만인 파일 | 시작은 전 주인데 종료가 이번 주면 "이월" 로 따로 적는다 |
| Jira `OPS` | 라벨 `incident-<날짜>` 의 날짜가 집계 기간의 7일 가운데 하나 | 라벨의 날짜는 장애 기록 파일 이름의 날짜다 |
| Cost Explorer | `Start=<S 의 날짜>,End=<E 의 날짜>` (끝 날짜는 포함하지 않는다) | **일 단위가 UTC 다.** KST 주와 9시간 어긋난다(4-5) |
| `kubectl top` · `kubectl describe` | 기간이 없다. **만든 시각의 값**이다 | 수치 옆에 실행 시각(KST)을 적고 주간 값으로 쓰지 않는다 |

## 3. 공통 규칙

1. **수치와 해석을 나눈다.** 수치 표에는 조회 결과만 쓴다. 해석은 항목마다 표 아래 `해석(Claude)` 줄에만 쓴다. 해석에는 새 숫자를 넣지 않는다(표에 있는 숫자만 가리킨다).
2. **모든 수치에 출처를 붙인다**: 쿼리 원문 또는 명령, 시간 범위(KST 절대 시각), 데이터소스. 표의 "출처" 칸에는 부록의 번호(`Q3` · `C2`)를 적고 원문은 리포트 끝 "실행한 쿼리 · 명령" 에 번호와 함께 둔다.
3. **빈 칸을 메우지 않는다.**
   - 조회는 됐는데 결과가 없다 → `데이터 없음`. Prometheus 는 메트릭 · 라벨 이름을 목록 조회로 먼저 확인한다(`CLAUDE.md` "관측 데이터 조회").
   - 조회가 실패했다(연결 · 권한 · 타임아웃 · 토큰 만료) → `확인 필요` 와 실패 사유.
   - `0` 은 조회가 되고 대상이 있는데 0 일 때만 쓴다. 실패 카운터처럼 한 번도 없으면 시계열이 없는 값은 분모가 있음을 확인했을 때만 `0` 이다.
   - 데이터가 없는 기간을 다른 기간의 값이나 평균으로 채우지 않는다.
4. **판정은 셋 가운데 하나다.**

   | 판정 | 언제 |
   | --- | --- |
   | `이상` | 5장의 이상 기준에 해당한다 |
   | `기준 안` | 판정에 필요한 수치가 모두 있고 기준에 해당하지 않는다 |
   | `판정 불가` | 판정에 필요한 수치가 `데이터 없음` · `확인 필요` 다. `기준 안` 으로 쓰지 않는다 |

   판정은 기준표로만 한다. 5장에 없는 이유로 `이상` 을 붙이지 않는다. 눈에 띄지만 기준이 없는 것은 해석 줄에 적는다.
5. **`이상` 항목에는 근거 링크와 다음 조치를 붙인다.** 근거는 쿼리 번호 · PR URL · Jira 키 · 장애 기록 경로다. 다음 조치는 "무엇을 확인 · 결정할지" 까지만 적는다. 담당자는 사람이 정한 사람만 적고(장애 기록 · Jira 본문 · PR 에 적힌 것), 없으면 `미정` 이다. Claude 가 담당자를 정해 넣지 않는다.
6. **전 주 값의 출처.**
   - 다시 조회할 수 있는 것(GitHub · Cost Explorer · Jira · 장애 기록)은 전 주 기간으로 다시 조회한다.
   - 다시 조회할 수 없는 것(Prometheus — 보존 2일, `kubectl` — 그때의 값, Argo CD 이력 한도 밖)은 **전 주 리포트 파일**(`docs/reports/weekly/<전 주>.md`)의 수치를 옮기고 `전 주 리포트에서 옮김` 이라고 적는다. 그 파일이 없거나 그 칸이 `데이터 없음` · `확인 필요` 면 전 주 값은 `데이터 없음` 이다.
   - 전 주 대비(차이 · 증감률)는 두 값이 모두 있을 때만 계산한다. 측정 시간이 다르면(예: 39시간과 12시간) 증감률을 쓰지 않고 두 값과 두 측정 시간만 나란히 적는다.
7. **숫자 표기.** `increase()` 는 외삽이라 건수가 정수가 아니다. 반올림해 `약 N건` 으로 적는다. 비율은 소수 둘째 자리까지(%), p95 는 버킷 보간값이므로 값과 함께 "어느 버킷 경계 아래인지" 로 읽는다(`specs/observability.md` 9장의 버킷).
8. **민감 정보.** Secret 값 · 토큰 · 이메일 · 카드번호 · AWS 계정 ID 는 넣지 않는다. 명령 출력에 계정 ID 가 있으면 지우고 옮긴다. 로그 · 트레이스는 이 리포트의 출처가 아니다.
9. **원인을 단정하지 않는다.** 원인은 장애 기록 · Jira 에 "확정" 으로 적힌 것만 옮긴다. 그 밖에는 `확인 중` 이다.

## 4. 항목 (여섯 개 · 순서 고정)

### 4-1. SLO

출처: Prometheus (Grafana MCP, 데이터소스 uid `prometheus`). 측정점과 목표는 `specs/observability.md` 9장을 그때 읽는다(목표값을 여기 베껴 두지 않는다).

`ALL` = `traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}`,
`ERR` = 같은 셀렉터에 `status_code="STATUS_CODE_ERROR"` 를 더한 것,
`BKT` = 같은 셀렉터의 `traces_span_metrics_duration_milliseconds_bucket` (9장 SLI 쿼리의 셀렉터. 실행할 때는 풀어 쓴다). 모두 평가 시각 `E` 의 instant 조회다.

| 수치 | 쿼리 | 읽는 법 |
| --- | --- | --- |
| 측정 시간 (7일 중 몇 시간) | `count_over_time((sum(ALL))[7d:5m]) / 12` | 168 이 전체다. 5분 간격으로 주문 메트릭이 있던 시점의 수를 시간으로 바꾼 값 |
| 측정 구간의 시작 | `min_over_time((timestamp(sum(ALL)))[7d:5m])` | 유닉스 초 → KST. 끝은 `E` 다. 중간에 끊긴 구간이 있으면 (끝 − 시작) 이 측정 시간보다 길다. 그 차이를 "수집 공백 N시간" 으로 적는다 |
| 주문 수 | `sum(increase(ALL[7d]))` | 0 · 빈 결과면 SLO 항목 전체가 `데이터 없음` (주문 없음). 가용성을 100% 로 쓰지 않는다 |
| 실패한 주문 수 | `sum(increase(ERR[7d])) or vector(0)` | 주문 수가 있을 때만 0 이 뜻을 가진다 |
| 주문 가용성 (SLI-1) | `1 - (sum(increase(ERR[7d])) or vector(0)) / sum(increase(ALL[7d]))` | 목표(9장)와 나란히 적는다 |
| 주문 p95 (SLI-2) | `histogram_quantile(0.95, sum by (le) (rate(BKT[7d])))` | ms. 목표(9장)와 나란히 적는다 |

- 표의 맨 위에 **"7일(168시간) 중 N시간을 측정"** 과 측정 구간(KST)을 적는다. 가용성 · p95 는 그 구간의 값이며 7일 값이 아니다. 7일 값으로 늘려 쓰지 않는다.
- **보완(장애 기록)**: 측정 구간 밖에 시작한 장애가 4-2 에 있으면, 그 장애 기록 "영향" 표의 주문 실패 수치(실패 건수 · 전체 건수 · 창)를 `보완(장애 기록)` 줄로 따로 옮긴다. 장애 기록 경로와 그 기록의 쿼리 번호를 붙인다. 측정값과 **더하거나 합쳐서 7일 가용성을 계산하지 않는다**(추정 수치다).
- 전 주 값은 전 주 리포트에서 옮긴다(3장 6).
- 이상 기준: 측정 구간의 가용성이 목표 미만이거나 p95 가 목표 이상이면 `이상`. 측정 시간이 0 이면 `판정 불가`. 측정 구간은 `기준 안` 인데 보완 줄이 있으면 판정은 `기준 안` 으로 두고 "측정 구간 밖에 장애 N건(4-2)" 을 해석 줄이 아니라 표 아래에 사실로 적는다.

### 4-2. 장애

출처: 장애 기록 `docs/incidents/`, Jira 프로젝트 `OPS` (Atlassian MCP). Jira 규칙은 `CLAUDE.md` "Jira 사용" 그대로다(조회만. 이슈 · 댓글을 만들거나 고치지 않는다).

| 수치 | 어디서 | 읽는 법 |
| --- | --- | --- |
| 건수 (심각도별) | `docs/incidents/` 에서 머리표 "시작" 이 집계 기간 안인 파일 | 심각도는 머리표의 **IC 확정값**만. 확정 전이면 `미확정` 으로 세고 SEV 로 세지 않는다 |
| 장애마다: 심각도 · 상태 · 무엇이 안 됐나 | 머리표, "요약" | 제목의 `[모의]` 표시는 그대로 옮긴다 |
| 장애마다: 영향 | "영향" 표의 사용자 기준 수치 하나(예: 주문 약 173건 중 약 75건 실패)와 그 근거 쿼리 번호 | 장애 기록에 적힌 값만. 다시 계산하지 않는다 |
| 장애마다: 걸린 시간 | 머리표의 시작 · 탐지 · 완화 · 종료 시각과, 시작 → 완화 · 시작 → 종료의 길이 | 시각이 "경" · 분 단위면 그렇게 표시한다. 칸이 비었으면 `기입 필요(장애 기록)` |
| 장애마다: Jira 이슈 | `searchJiraIssuesUsingJql`: `project = OPS AND labels in ("incident-<날짜1>", …, "incident-<날짜7>")` | 키 · 요약 · 상태 · 라벨. 장애 기록에 있는데 Jira 에 없으면 `Jira 미등록`, 반대면 `장애 기록 없음` 으로 적는다. 고치지 않는다 |
| 후속 작업의 진행 | ① 집계 기간 장애의 "후속 조치" 표: 전체 건수, 담당 · 기한이 `미정` 인 건수 ② `project = OPS AND statusCategory != Done` 가운데 `incident-` 로 시작하는 라벨이 있는 이슈: 키 · 상태 · 만든 날 | ② 는 **만든 시각의 상태**다. 전 주 이전 장애의 열린 이슈도 여기 나온다 |
| 이월 | 시작이 전 주 이전이고 종료가 집계 기간 안이거나 아직 종료되지 않은 장애 | 건수에는 넣지 않고 따로 적는다 |

- 장애가 없으면 `0건` 이다(디렉터리를 읽었고 해당 파일이 없을 때). Jira 조회가 실패하면 Jira 칸만 `확인 필요` 다.
- 전 주 값은 전 주 기간으로 다시 센다.
- 이상 기준: 집계 기간에 SEV1 또는 SEV2 장애(IC 확정)가 1건 이상이면 `이상`. `[모의]` 도 센다(표시는 남긴다). `미확정` 만 있으면 `판정 불가` 로 두고 "IC 확정 필요" 를 다음 조치에 적는다.

### 4-3. 배포 · 변경

출처: GitHub(`gh`), Argo CD. 배포 브랜치는 Argo CD 가 읽는 브랜치다(`.github/workflows/ci.yaml` 의 `push.branches`). 아래 `<배포 브랜치>` 에 그 값을 넣는다.

| 수치 | 명령 | 읽는 법 |
| --- | --- | --- |
| merge 된 PR 수와 목록 | `gh pr list --state merged --base <배포 브랜치> --search "merged:<S>..<E − 1초>" --limit 200 --json number,title,mergedAt,headRefName,url` | 번호 · 제목 · merge 시각(KST) · URL. 200건이면 "200건 이상(조회 한도)" |
| 배포 횟수 (앱별) | `argocd app history <앱>` — 앱 목록은 `argocd app list`. 같은 ID 의 줄이 두 번 나오면 한 번으로 센다. 실패하면 `kubectl get applications.argoproj.io -n argocd -o json` 의 `.status.history[].deployedAt` | `deployedAt` 이 집계 기간 안인 줄의 수. 실행 전에 `kubectl config current-context` 가 스펙의 클러스터인지 확인한다 |
| 되돌린 변경 | 위 PR 목록에서 제목이 `Revert` 로 시작하거나 브랜치가 `revert` 로 시작하는 것 | 번호 · 제목 · URL. 무엇을 되돌렸는지는 제목에 적힌 PR 번호까지만 |

- Argo CD 는 앱마다 이력을 **최근 10건**만 남긴다(`revisionHistoryLimit` 기본값). 가장 오래된 줄이 집계 기간 안이면 그 앱은 `N건 이상(이력 한도)` 이다.
- `argocd app sync` 는 실행하지 않는다. 수동 Sync 앱(`otel-demo-prod`)의 이력이 비어 있으면 `0건(배포 이력 없음)` 이다.
- 전 주 값: PR 은 다시 조회한다. 배포 횟수는 이력에 남아 있으면 다시 세고, 한도 밖이면 전 주 리포트에서 옮긴다.
- 이상 기준 없음(5장). 판정 칸은 `기준 없음` 으로 쓰고, 되돌린 변경이 있으면 표에 사실로만 적는다.

### 4-4. 용량

출처: Prometheus (Grafana MCP), `kubectl top` · `kubectl describe` · `kubectl get`. Prometheus 쿼리는 평가 시각 `E` 의 instant 조회이고, "아침 점검"(`.claude/skills/daily-health/SKILL.md` 4 단계)과 같은 메트릭을 쓴다. 측정 구간은 4-1 과 같은 2일 한계를 받는다. 이 항목의 측정 시간은 `count_over_time((count(node_memory_MemTotal_bytes))[7d:5m]) / 12` 로 따로 재서 적는다.

| 수치 | 쿼리 · 명령 | 읽는 법 |
| --- | --- | --- |
| 노드 CPU 사용률 (평균 · 최고) | `avg_over_time((1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))[7d:5m])` · 같은 식의 `max_over_time` | 노드마다. 측정 구간의 값 |
| 노드 메모리 사용률 (평균 · 최고) | `avg_over_time((1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)[7d:5m])` · 같은 식의 `max_over_time` | 노드마다. 측정 구간의 값 |
| HPA 최대 도달 | `max by (namespace, horizontalpodautoscaler) (max_over_time(kube_horizontalpodautoscaler_status_current_replicas[7d])) / on (namespace, horizontalpodautoscaler) max by (namespace, horizontalpodautoscaler) (kube_horizontalpodautoscaler_spec_max_replicas)` | HPA 마다 최고 replicas ÷ 최대. 1 이면 "최대 도달". HPA 가 없으면 `대상 없음` |
| OOMKilled | `sum by (namespace, pod, container) (kube_pod_container_status_last_terminated_reason{reason="OOMKilled"}) * on (namespace, pod, container) group_left sum by (namespace, pod, container) (increase(kube_pod_container_status_restarts_total[7d]))` | 0 보다 큰 줄만. "마지막 종료 사유가 OOMKilled 이고 측정 구간에 재시작한 컨테이너" 다(종료 시점이 메트릭에 없어 재시작 수와 묶어 읽는다) |
| requests 여유 | `kubectl describe nodes` 의 "Allocated resources" (노드마다 CPU · 메모리 requests %) | **만든 시각의 값.** 실행 시각을 적는다 |
| 지금 사용량 | `kubectl top node` | **만든 시각의 값.** 주간 값이 아니다 |

- 전 주 값은 전 주 리포트에서 옮긴다.
- 이상 기준: 측정 구간에 HPA 가 최대에 도달했거나(비율 1), 어느 노드든 메모리 사용률 최고값이 80% 이상이면 `이상`. CPU · requests 여유 · OOMKilled 는 기준이 없어 수치만 적는다.

### 4-5. 비용

출처: AWS Cost Explorer. 읽기 전용이고, 쓰는 명령은 아래 **한 형태뿐**이다. 실행 전 확인(계정 · 리전)은 `specs/eks-demo.md` 2장을 따른다. 계정 ID 는 리포트에 적지 않는다.

```
aws ce get-cost-and-usage --time-period Start=<S' 의 날짜>,End=<E 의 날짜> --granularity DAILY --metrics UnblendedCost --group-by Type=DIMENSION,Key=SERVICE
```

| 수치 | 어떻게 | 읽는 법 |
| --- | --- | --- |
| 지난주 합계 | `S` ~ `E` 의 7일치를 모든 서비스에 걸쳐 더한다 | 통화는 응답의 `Unit` 그대로 |
| 전 주 합계 · 전 주 대비 | `S'` ~ `S` 의 7일치 합. 대비 = (지난주 − 전 주) ÷ 전 주 | 전 주 합계가 0 이거나 없으면 대비는 `판정 불가` |
| 서비스별 상위 5 | 지난주 7일치를 서비스별로 더해 큰 순서로 다섯 | 서비스 이름 · 금액 · 전 주 같은 서비스의 금액 |
| 확정 여부 | 응답의 `Estimated` | 7일 가운데 `true` 인 날이 있으면 "N일은 미확정(Estimated)" |

- 한 번의 호출로 14일을 받아 두 주를 나눈다(Cost Explorer API 는 요청마다 과금된다).
- **한계를 수치 옆에 적는다**: ① 리포트를 만든 시각에 보이는 값이며 확정치가 아니다(하루쯤 늦게 반영). ② 일 단위가 UTC 라 집계 기간이 KST 주보다 9시간 늦다(월요일 09:00 KST ~ 다음 월요일 09:00 KST). ③ dev 계정 전체의 비용이다(이 저장소가 만든 리소스만 가르지 않는다).
- 전 주 리포트에 적힌 전 주 값과 지금 다시 조회한 값이 다르면 지금 값을 쓰고 "전 주 리포트의 값 X 에서 확정 반영으로 바뀜" 을 적는다. 전 주 리포트는 고치지 않는다.
- 이상 기준: 전 주 대비 20% 이상 증가면 `이상`. 조회 실패 · 자격 증명 없음은 `확인 필요` 이고 판정은 `판정 불가` 다.

### 4-6. 보안

출처: GitHub Actions(`gh run`), GitHub Issue.

| 수치 | 명령 | 읽는 법 |
| --- | --- | --- |
| CI 실행 수 | `gh run list --workflow ci.yaml --created "<S>..<E − 1초>" --limit 100 --json databaseId,event,conclusion,headBranch,headSha,createdAt,url` | 0건이면 스캔 칸은 **`이번 주 실행 없음`** 이다(CI 는 `app/product-catalog` 가 바뀔 때만 돈다). `0` 으로 쓰지 않는다 |
| 이미지 스캔 HIGH · CRITICAL 수 | 실행마다 `gh run view <id> --log` 에서 Trivy 단계의 "Report Summary" 표(대상별 Vulnerabilities)와 대상별 `Total: N (HIGH: x, CRITICAL: y)` 줄 | 실행마다 HIGH · CRITICAL 을 대상에 걸쳐 더한다. 스캔 단계가 돌지 않은 실행(test 실패 등)은 `스캔 안 됨` |
| 열린 보안 관련 Issue | `gh issue list --state open --limit 100 --json number,title,labels,createdAt,url` 에서 라벨이 `security` 이거나 제목에 `보안` · `security` · `CVE` · `GHSA` · `Trivy` 가 있는 것 | **만든 시각에 열려 있는 것.** 번호 · 제목 · 만든 날 · URL |

- 스캔이 세는 것은 **수정본이 있는**(`ignore-unfixed`) HIGH · CRITICAL 이고 `.trivyignore` 에 적힌 것은 빠진다(`.github/workflows/ci.yaml`). 대상은 `product-catalog` 이미지 하나다. 이 범위를 수치 옆에 적는다.
- 판정에 쓰는 실행은 집계 기간의 **마지막 실행**이다. 그 앞의 실행은 표에 기록으로만 둔다.
- 전 주 값은 전 주 기간으로 다시 조회한다(로그가 만료됐으면 전 주 리포트에서 옮긴다).
- 이상 기준: 마지막 실행의 CRITICAL 이 1건 이상이면 `이상`. `이번 주 실행 없음` 이면 스캔은 `판정 불가` 가 아니라 **`이번 주 실행 없음`** 을 판정 칸에 그대로 쓴다(스캔할 변경이 없었다). 로그 조회 실패는 `확인 필요` · `판정 불가` 다.

## 5. 이상 기준 (회의 결정 — 다섯 항목뿐이다. 배포 · 변경에는 기준이 없다)

| 항목 | `이상` 인 경우 | 판정에 쓰는 수치 |
| --- | --- | --- |
| SLO | 목표 미달 | 측정 구간의 가용성 · p95 (4-1) |
| 장애 | SEV1 또는 SEV2 장애 발생 | IC 확정 심각도 (4-2) |
| 배포 · 변경 | (기준 없음) | — |
| 용량 | HPA 최대 도달, 또는 노드 메모리 사용률 80% 이상 | 측정 구간의 최고값 (4-4) |
| 비용 | 전 주보다 20% 이상 증가 | 7일 합계의 대비 (4-5) |
| 보안 | CRITICAL 1건 이상 | 집계 기간 마지막 실행 (4-6) |

기준을 더하거나 바꾸려면 회의 결정과 이 문서의 PR 이 먼저다.

## 6. 리포트 형식

머리 · 여섯 항목 · 이상 항목 · 한계 · 확인하지 못한 것 · 부록의 순서와 제목을 그대로 쓴다. 항목을 빼거나 순서를 바꾸지 않는다. 쓸 것이 없는 항목도 제목과 표를 남기고 `데이터 없음` · `0건` · `이번 주 실행 없음` 으로 채운다.

```markdown
# 주간 운영 리포트 <YYYY-Www>

| 항목 | 값 |
| --- | --- |
| 집계 기간 | <S> ~ <E> KST (7일) |
| 비교 기간 | <S'> ~ <S> KST |
| 만든 시각 | <YYYY-MM-DD HH:MM KST> |
| 만든 방법 | Claude (<대화형 · 요청자 | 정기 실행>). 계약 `docs/reports/CONTRACT.md` |
| 한 줄 | 이상 N건 (<항목 이름들>) · 판정 불가 M건 (<항목 이름들>) |

## 이상 항목

| 항목 | 무엇 | 근거 | 다음 조치 | 담당자 |
| --- | --- | --- | --- | --- |
| <SLO …> | <수치와 기준> | <쿼리 번호 · PR URL · Jira 키 · 장애 기록 경로> | <확인 · 결정할 것> | <사람이 정한 사람 | 미정> |

(없으면 "이상 항목 없음". 판정 불가 항목은 아래 "확인하지 못한 것" 에 적는다)

## 1. SLO — <이상 | 기준 안 | 판정 불가>

7일(168시간) 중 <N>시간을 측정: <측정 시작> ~ <E> KST (수집 공백 <N>시간)

| 수치 | 지난주 | 전 주 | 목표 | 출처 |
| --- | --- | --- | --- | --- |

보완(장애 기록): <없음 | 장애 기록 경로 · 영향 수치 · 그 기록의 쿼리 번호>

해석(Claude): <표의 숫자만 가리킨다. 없으면 "없음">

## 2. 장애 — <이상 | 기준 안 | 판정 불가>

| 수치 | 지난주 | 전 주 | 출처 |
| --- | --- | --- | --- |

| 장애 | 심각도 | 상태 | 영향 | 시작 → 완화 · 종료 | Jira | 기록 |
| --- | --- | --- | --- | --- | --- | --- |

후속 작업: <전체 N건 · 담당 또는 기한 미정 M건 · 열린 Jira 이슈 목록>

해석(Claude):

## 3. 배포 · 변경 — 기준 없음

| 수치 | 지난주 | 전 주 | 출처 |
| --- | --- | --- | --- |

(merge 된 PR 목록, 앱별 배포 횟수, 되돌린 변경)

해석(Claude):

## 4. 용량 — <이상 | 기준 안 | 판정 불가>

7일(168시간) 중 <N>시간을 측정: <측정 시작> ~ <E> KST

| 수치 | 지난주 | 전 주 | 기준 | 출처 |
| --- | --- | --- | --- | --- |

해석(Claude):

## 5. 비용 — <이상 | 기준 안 | 판정 불가>

만든 시각에 보이는 값이며 확정치가 아니다. 일 단위는 UTC 다.

| 수치 | 지난주 | 전 주 | 전 주 대비 | 출처 |
| --- | --- | --- | --- | --- |

해석(Claude):

## 6. 보안 — <이상 | 기준 안 | 판정 불가 | 이번 주 실행 없음>

| 수치 | 지난주 | 전 주 | 출처 |
| --- | --- | --- | --- |

해석(Claude):

## 알려진 한계

- 메트릭 보존 2일: SLO · 용량은 7일 중 <N>시간만 쟀다.
- Cost Explorer: 하루쯤 늦게 반영된다. <N>일은 미확정이다. 일 단위는 UTC 다.
- CI: `app/product-catalog` 가 바뀔 때만 돈다. <이번 주 실행 N건 | 이번 주 실행 없음>.
- <이번 리포트에서 더 생긴 한계: Argo CD 이력 한도, 로그 만료 등. 없으면 줄을 두지 않는다>

## 확인하지 못한 것

- <데이터 없음 · 확인 필요 · 판정 불가인 칸마다: 무엇을, 왜(조회 실패 사유), 누가 무엇으로 확인할 수 있는지>
- 플래그 상태(`scenarios/flag.sh --list`)는 Claude 가 볼 수 없다.

## 실행한 쿼리 · 명령

| 번호 | 데이터소스 | 원문 | 시간 범위 (KST) |
| --- | --- | --- | --- |
| Q1 | Prometheus | `<PromQL 원문>` | 평가 <E>, 창 7d |
| C1 | GitHub | `<명령 원문>` | <S> ~ <E> |
```

- 번호는 Prometheus 쿼리가 `Q`, 명령(`gh` · `kubectl` · `argocd` · `aws`)이 `C`, Jira JQL 이 `J` 다.
- 세 한계(보존 · Cost Explorer · CI)는 해당 사항이 없어 보여도 매번 적는다.
- "한 줄" 은 판정을 센 것이다. 평가하는 말("양호" · "안정적")을 쓰지 않는다.

## 7. 권한과 실행

- 리포트를 만드는 데 쓰는 것은 전부 **읽기**다: Grafana MCP 의 Prometheus 조회, `gh pr list` · `gh run list` · `gh run view` · `gh issue list`, `argocd app list` · `argocd app history`, `kubectl get` · `kubectl describe` · `kubectl top`, Jira `OPS` 조회, `aws ce get-cost-and-usage`(4-5 의 형태).
- `aws` 명령은 `aws ce get-cost-and-usage` 하나만 더해진다. 그 밖의 `aws` 명령은 지금 규칙 그대로다.
- 결과는 파일 `docs/reports/weekly/<YYYY-Www>.md` 로 남기고 PR 로 올린다. 리뷰 · merge 는 사람이 한다.
- 같은 주의 파일이 이미 있으면 덮어쓰지 않고 멈춰서 알린다. merge 된 리포트의 정정은 새 PR 로 하고, 파일 끝에 `정정 <날짜>` 절을 덧붙여 무엇이 왜 바뀌었는지 적는다(지난 수치를 말없이 고치지 않는다).
- 정기 실행(월요일 08:30, `scripts/headless/run.sh weekly-report --run`)은 **파일을 만드는 데까지**(L1)다. 가드레일은 `docs/requirements/automation.md` 를 따른다. PR · Slack 공유는 사람이 한다.
  - 파일은 `.headless/weekly-report/<YYYY-Www>.md`(Git 에 올리지 않는 곳)에 남는다. 사람이 읽고 `docs/reports/weekly/` 로 옮겨 PR 을 올린다(`scripts/headless/README.md`).
  - 정기 실행에서 다른 것: Jira 는 조회하지 않아 Jira 칸이 `확인 필요` 다. 배포 횟수는 `argocd` CLI 대신 4-3 의 kubectl 조회로 센다. AWS 계정 대조는 "사람 확인 안 됨" 이다. 그 밖의 항목 · 쿼리 · 기준 · 양식은 같다.
  - 같은 주의 `docs/reports/weekly/<YYYY-Www>.md` 가 저장소에 있으면 돌지 않는다.

## 8. 하지 않는 것

- 원인 단정, 계약에 없는 항목 · 수치 추가, 추정 수치(외삽 · 다른 기간으로 메우기 · 측정값과 장애 기록 값의 합산)
- 리포트를 이유로 한 변경: 설정 · 클러스터 · 대시보드 · 알람, Jira 이슈 만들기 · 수정 · 댓글, GitHub Issue 만들기 · 닫기, 장애 기록 수정
- 정기 실행에서의 Slack · Jira · GitHub 쓰기
- 담당자 · 기한 · 심각도를 Claude 가 정해 넣는 것

## 9. 이 문서를 쓰면서 정한 값 (승인자가 PR 에서 확인한다)

회의 메모(`docs/requirements/weekly-report.md`)가 정한 것은 독자 · 집계 기간 · 비교 기준 · 여섯 항목과 출처 · 수치와 해석의 분리 · 이상 기준 다섯 가지 · 세 한계 · 권한 · 하지 않는 것이다. 아래는 그것을 실행할 수 있게 하려고 이 문서에서 정했다.

| 무엇 | 정한 값 | 왜 |
| --- | --- | --- |
| 판정의 이름 | `이상` · `기준 안` · `판정 불가` (보안은 `이번 주 실행 없음`, 배포 · 변경은 `기준 없음`) | 메모는 "이상 항목" 과 "0 · 이상 없음으로 바꾸지 않는다" 만 정했다 |
| 전 주 값의 출처 | 다시 조회할 수 없는 것은 전 주 리포트에서 옮긴다 | 보존이 2일이라 전 주 메트릭을 다시 볼 수 없다 |
| 측정 시간을 재는 식 | 5분 간격으로 메트릭이 있던 시점의 수 ÷ 12 | 메모의 "7일 중 몇 시간" |
| SLO 판정의 대상 | 측정 구간의 값. 장애 기록 보완은 따로 적고 합치지 않는다 | 합치면 추정 수치다 |
| 메모리 80% | 측정 구간의 **최고값**(5분 간격)이 80% 이상 | 메모는 평균인지 최고인지 정하지 않았다 |
| 장애가 속하는 주 | 장애 기록 머리표의 "시작" 시각. `[모의]` 도 센다. 미확정은 SEV 로 세지 않는다 | |
| 걸린 시간 | 시작 → 완화, 시작 → 종료 | 메모는 "걸린 시간" 만 적었다 |
| 후속 작업의 진행 | 장애 기록 후속 조치의 미정 건수와 열린 Jira 장애 이슈 | 후속 조치를 추적하는 곳이 따로 없다(`docs/automation/catalog.md` D12) |
| merge 된 PR 의 범위 | base 가 배포 브랜치인 PR | |
| 되돌린 변경 | 제목이 `Revert` 로 시작하거나 브랜치가 `revert` 로 시작 | |
| 배포 횟수 | 앱마다 `deployedAt` 이 기간 안인 이력 줄의 수 | |
| 비용 지표 · 범위 | `UnblendedCost`, 계정 전체, 상위 5 서비스, 14일 한 번 호출 | |
| 보안 판정의 실행 | 집계 기간의 마지막 실행 | 앞 실행의 취약점은 고쳐졌을 수 있다 |
| "보안 관련" Issue | 라벨 `security` 또는 제목의 낱말 다섯 | 저장소에 `security` 라벨이 없다(`gh label list`, 2026-12-08) |
| 덮어쓰지 않기 · 정정 절 | 7장 | 지난 리포트와 비교하려면 지난 수치가 그대로여야 한다 |

확인한 것 (2026-12-08, 읽기 전용)
- `gh pr list … --search "merged:2026-11-30T00:00:00+09:00..2026-12-06T23:59:59+09:00"` 이 `+09:00` 범위로 동작한다(22건, #63 의 제목 `Revert "…"` · 브랜치 `revert/…`).
- `gh run list --workflow ci.yaml --created "<같은 범위>"` → 0건. 과거 실행의 로그에 Trivy "Report Summary" 표가 있다.
- `argocd app history otel-demo-dev` 가 동작한다. `kubectl get applications.argoproj.io -n argocd` 의 `.status.history` 로도 같은 값이 나온다. `revisionHistoryLimit` 은 여섯 앱 모두 지정하지 않았다(기본값).
- `gh issue list --state open` → 0건.

확인한 것 (2026-12-09, 읽기 전용 — Skill 을 만들면서)
- 4-1 · 4-4 의 Prometheus 쿼리를 `endTime: now` 로 실행해 식이 동작함을 확인했다(19:36 KST): 측정 시간 식 → 48.58시간, 측정 구간 시작 식 → 유닉스 초, 가용성 식, 노드 CPU · 메모리의 `avg_over_time` · `max_over_time`, HPA 비율(`otel-demo-dev/frontend` 0.25), 용량의 측정 시간 식.
- 같은 식을 평가 시각 `E`(2026-12-07 00:00 KST)로 실행하면 빈 결과다. 만든 시각이 `E` 보다 약 2일 이상 뒤면 집계 기간의 데이터가 보존 밖이라 SLO · 용량은 `데이터 없음` 이 된다. 월요일 08:30 에 만들면 7일 중 약 40시간이 남는다.
- 4-5 의 `aws ce get-cost-and-usage` 를 한 번 실행했다(2026-11-23 ~ 2026-12-07). 응답에 `ResultsByTime[].Estimated` · `Groups[].Keys` · `Metrics.UnblendedCost.Amount` · `Unit` 이 있다. 14일이 한 응답에 들어왔고(`NextPageToken` 없음) 지난주 7일 가운데 6일이 `Estimated` 였다. 서비스 목록에 `Tax` 가 한 줄로 나온다(그대로 옮긴다).
- 4-2 의 JQL 두 개가 동작한다. `OPS` 에는 장애가 아닌 이슈도 열려 있어 `incident-` 라벨로 걸러야 한다.
- `argocd app history otel-demo-dev` 가 같은 ID 의 줄을 두 번 낸다. ID 로 중복을 없앤 뒤 센다.

미검증
- 4-6 의 `Total: N (HIGH: x, CRITICAL: y)` 줄: Trivy 의 기본 출력으로 알고 있으나, 이 저장소의 로그는 취약점 0건인 실행만 확인해 그 줄을 보지 못했다 — **가정**. 취약점이 있는 실행이 처음 나오면 그 로그로 확인하고 이 문서를 고친다.
- 평가 시각 `E` 로 조회해 **값이 나오는** 경우: 2026-12-09 에는 W49 가 이미 보존 밖이라 보지 못했다. 다음 월요일 리포트에서 처음 확인된다.

## 10. 미정 (회의 메모 그대로)

- 메트릭 보존 기간을 늘릴지 (PVC · 원격 저장소 — 지금 스펙 범위 밖)
- 리포트를 Slack 으로 알릴지, 알린다면 누가 보낼지
- 월 단위 요약을 둘지
