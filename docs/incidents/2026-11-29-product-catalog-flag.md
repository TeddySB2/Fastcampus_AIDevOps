# RCA: 상품 `OLJCESPC7Z` 조회 실패와 주문 실패 (2026-11-29, dev)

> 상태: 초안 (Claude 작성, 읽기 전용 조회 기반). 심각도는 IC(@TeddySB2)가 SEV2 로 확정했다. 종료 선언은 IC 가 한다.
> 대상: `otel-demo-dev` (클러스터 `ai-devops-lab-dev`). 시각은 모두 KST.
> "기입 필요" 는 관측 데이터로 알 수 없어 사람이 채워야 하는 값이다.

## 1. 요약

- 2026-11-29 16:42:11 부터 17:33:52 까지 약 52분 동안 상품 `OLJCESPC7Z` 의 조회가 100% 실패했다.
- 원인은 장애 주입 플래그 `productCatalogFailure` 가 켜져 있던 것이다. IC 가 플래그가 켜져 있음을 확인하고 17:33 에 껐고, 17:33:52 이후 실패가 없다.
- 이 상품이 담긴 주문도 함께 실패해 `OrderFailureRateHigh` 가 firing 했다. 이 기간 주문 약 146건 중 약 28건(약 20%)이 실패했다.
- 플래그를 누가 · 언제 · 왜 켰는지는 기록이 없다 (기입 필요).

## 2. 영향

| 항목 | 값 | 근거 |
| --- | --- | --- |
| 지속 시간 | 16:42:11 ~ 17:33:52 (51분 41초) | Tempo: 첫 · 마지막 product-catalog ERROR span |
| 주문 실패 | 약 146건 중 약 28건 (19.6%). 5분 창 최고 45.5% (11건 중 5건, 17:08) | Prometheus Q1 · Q2, Tempo 실패 트레이스 28건 |
| 상품 상세 API 500 | 약 250건 (`GET /api/products/[productId]/index`) | Prometheus Q3 |
| 추천 API ERROR | 약 2,480건 (`GET /api/recommendations`, 같은 2시간 호출의 약 19%) | Prometheus Q3 |
| `GetProduct` ERROR | 약 1,400건, 전부 `OLJCESPC7Z` | Prometheus Q3, Tempo Q5 |
| 영향받지 않은 것 | 다른 9개 상품 조회, payment · shipping · email 자체 | Tempo Q5 · Q6 |

- 심각도: **SEV2** (IC @TeddySB2 확정). 기준: `OrderFailureRateHigh` firing, 5분 주문 실패율 5% 이상.
- dev 환경이고 트래픽은 load-generator 다. 실제 사용자 영향은 없다고 보되, 제보 경로와 제보 시각은 기입 필요.
- `increase()` 는 외삽이라 건수가 정수가 아니다. Prometheus 이력은 15:57 부터만 있다.

## 3. 시간축

| 시각 | 구분 | 무엇 | 출처 |
| --- | --- | --- | --- |
| 11-27 12:08:01 | 변경 | `otel-demo-dev` 마지막 배포 (PR #55, product-catalog 메모리 한도 상향) | Argo CD Application 상태 |
| 11-29 15:57:15 | 변경 | Prometheus Pod 새로 생성 (메트릭 이력 시작) | `kubectl get pod` |
| 16:28:24 · 16:28:54 | 변경 | loki-0 · tempo-0 새로 생성 (로그 · 트레이스 이력 시작) | observability 이벤트 |
| 16:41:55 | 트레이스 | `OLJCESPC7Z` 마지막 성공 `GetProduct` | Tempo |
| 16:41:55 ~ 16:42:11 | 변경 | 플래그가 켜진 구간 (추정. 변경 자체는 관측되지 않음) | — |
| 16:42:11 | 트레이스 · 로그 | 첫 ERROR span, 같은 trace_id 로 frontend-proxy 500 로그와 frontend error 로그 | Tempo, Loki |
| 16:43 | 메트릭 | `GetProduct` ERROR 가 0 을 벗어남 | Prometheus |
| 16:44:57 | 트레이스 | 첫 실패 주문 | Tempo |
| 16:54 | 알람 | burn_rate 2 firing (pending 16:52) | Prometheus Q4 |
| 기입 필요 | 사람 | 500 제보 접수, curl 로 재현 | — |
| 17:06 | 알람 | burn_rate 6 firing (pending 17:04) | Prometheus Q4 |
| 17:08 | 대응 | Claude 조사 시작 | 세션 기록 |
| 17:12 | 대응 | 첫 보고: 원인 서비스 product-catalog, 플래그 평가 기록 제시 | 세션 기록 |
| 17:20 ~ 17:22 | 알람 | burn_rate 14.4 firing (시작 38분 뒤, 약 3분간) | Prometheus Q4 |
| 17:30:02 | 트레이스 | 마지막 실패 주문 | Tempo |
| 17:33 | 복구 | IC 가 `productCatalogFailure` 를 off 로 변경 (IC 진술, 분 단위) | IC |
| 17:33:52 | 트레이스 | 마지막 product-catalog ERROR span. 이후 ERROR 0건 | Tempo, Prometheus Q7 |
| 17:48 | 알람 | burn_rate 6 해제 | Prometheus Q4 |
| 18:40 | 확인 | 직전 1시간 주문 약 145건 중 실패 0. `OLJCESPC7Z` 조회 385건 모두 성공 (18:25 ~ 18:40). burn_rate 2 는 아직 firing | Prometheus Q2, Tempo Q5 |

## 4. 원인

**직접 원인**: flagd 의 `productCatalogFailure` 플래그가 켜졌다. 이 플래그는 차트에서 `product_id == OLJCESPC7Z` 인 요청만 대상으로 한다 (`scenarios/flag.sh:33-34`).

**실패가 퍼진 경로**

1. product-catalog 의 `GetProduct` 가 플래그를 평가해 참이면 DB 조회 전에 gRPC INTERNAL 을 돌려준다 (`app/product-catalog/main.go:397-402`).
2. frontend 의 상품 상세 API 가 그 에러를 500 으로 돌려준다.
3. 추천 API 는 추천 목록에 이 상품이 들어 있으면 함께 실패한다.
4. checkout 의 `PlaceOrder` 는 장바구니 상품마다 `GetProduct` 를 부른다. 이 상품이 담긴 주문은 `failed to prepare order: failed to get product #"OLJCESPC7Z"` 로 끝나고 payment · shipping · email · kafka 적재까지 가지 않는다.

**근거**

- 트레이스 `112cf733e2f4015f838d34108af6d416`: product-catalog span 이벤트에 `feature_flag.key=productCatalogFailure`, `variant=on`, `reason=targeting_match`.
- frontend error 로그의 예외 메시지: "Product Catalog Fail Feature Flag Enabled".
- 실패 주문 트레이스 28건의 메시지가 모두 같은 상품을 가리킨다.
- IC 가 플래그가 켜져 있었음을 직접 확인했고, 17:33 에 끈 뒤 실패가 없다 (마지막 ERROR span 17:33:52, 17:40 창부터 0건).

**근본 원인 (왜 플래그가 켜져 있었나)**: 모름. 저장소의 Issue · PR 에 주입 기록이 없다(`gh issue list` 에 관련 항목 없음). 스펙 7장 D3 은 주입한 사람이 시각과 플래그를 PR 또는 Issue 에 남기도록 하지만 이번에는 남지 않았다. 누가 · 언제 · 왜 켰는지 기입 필요.

## 5. 배제한 후보

| 후보 | 배제 근거 |
| --- | --- |
| PR #55 배포 (메모리 설정) | 배포 뒤 2일 동안 정상. 같은 Pod 가 같은 15분에 다른 9개 상품 3,715건을 모두 성공시킴. working set 14 ~ 18Mi (limit 48Mi), 16:42 전후 변화 없음, OOM · 재시작 0. ERROR span 이 성공 span 보다 빠름 (p50 0.86ms 대 1.5ms) |
| 상품 데이터 · 코드 문제 | 에러 메시지가 플래그 분기에서만 나옴. 배포 없이 특정 시각에 100% 로 바뀜 |
| 관측 스택 Pod 재생성 | 실패 시작보다 14 ~ 45분 먼저이고 그 사이 조회는 성공. 주문 경로에 없음 |

## 6. 탐지와 대응에서 본 것

**잘된 것**

- 트레이스의 플래그 평가 이벤트 덕분에 조사 시작 4분 안에 원인 서비스와 사유를 좁혔다.
- 메트릭 · 트레이스 · 로그가 같은 trace_id 와 같은 시각(16:42:11)으로 이어졌다.

**막힌 것 · 늦은 것**

- 탐지는 알람이 아니라 사람의 제보였다. 알람은 수신처가 없어 16:54 에 firing 했어도 아무에게도 가지 않았다.
- 큰 장애용 14.4배 단계는 시작 38분 뒤에야 떴다. 상품 하나만 깨져 주문 실패율이 10 ~ 45% 사이에서 흔들렸기 때문이다.
- 주문이 5분에 10여 건뿐이라 장애 도중에도 5분 실패율이 0% 로 보인 창이 있었다 (17:12). 주문 실패율만 보면 복구로 오인할 수 있다.
- Runbook 에는 "특정 상품만 실패하는가" 를 확인하라고만 있고 상품별로 나누는 쿼리가 없다. span 메트릭에는 상품 ID 가 없어 Tempo 로만 가를 수 있다.
- `argocd app history` 가 `configmap "argocd-cm" not found` 로 실패했다. Application 상태로 대신 확인했다.
- Prometheus · Loki · Tempo Pod 가 당일 새로 만들어져 15:57 · 16:28 이전 이력이 없다. burn-rate 긴 창이 짧은 이력만 봐서 6배 · 2배 단계가 실제보다 민감했다.
- 조사 초기에 심각도를 SEV3 으로 가정했다가 메트릭 확인 뒤 SEV2 로 올렸다. 상품 오류 제보라도 주문 실패율을 먼저 봐야 한다.

## 7. 후속 조치 (제안. 기한은 기입 필요)

담당은 모두 @TeddySB2 다. "검증 방법" 을 통과해야 그 조치를 끝난 것으로 본다.

| # | 조치 | 종류 | 검증 방법 | 기한 |
| --- | --- | --- | --- | --- |
| 1 | 플래그를 켠 경위(주체 · 시각 · 이유)를 확인해 4장에 기록 | 확인 | 4장의 "모름" 이 주체 · 시각 · 이유로 바뀌고 근거(셸 기록 또는 당사자 확인)가 함께 적힌 PR 이 merge 된다. 켠 시각이 3장의 16:41:55 ~ 16:42:11 구간과 맞는다 | 기입 필요 |
| 2 | 장애 주입 기록을 빠뜨릴 수 없게 한다 (예: `scenarios/flag.sh` 가 켤 때 Issue 를 요구하거나 기록을 남김) | 예방 | 사람이 플래그를 한 번 켰다 끄는 연습을 한 뒤, 켠 시각 · 플래그 이름 · 실행자가 Issue 또는 PR 에 남아 있다. 기록 없이 켜려 하면 스크립트가 막거나 경고한다 | 기입 필요 |
| 3 | Runbook 보강 PR: 상품별 분해 TraceQL(9장 Q5), 플래그 평가 이벤트 조회, 복구 확인에 "원인 서비스 ERROR 0" 조건 추가, Argo CD 이력 대체 조회 | Runbook | 추가한 쿼리를 Grafana MCP 로 실행해 결과가 나오는 것을 PR 에 적는다. 다음 연습에서 Runbook 만 따라 실패 상품을 5분 안에 좁힌다 | 기입 필요 |
| 4 | 알람 수신처와 상품 · 추천 API 오류 알람을 알람 정책 회의 안건에 올린다 (현재 스펙 3장 제외 범위) | 탐지 | 회의 메모에 두 안건의 결정 또는 "미정" 이 남고, 결정된 것은 `specs/observability.md` 6장 승인자 표에 PR 로 반영된다 | 기입 필요 |
| 5 | 관측 스택 Pod 세 개(Prometheus 15:57, Loki · Tempo 16:28)가 새로 만들어진 이유 확인 | 확인 | 이유와 실행자가 8장에 적힌다. 이후 24시간 동안 `kubectl -n observability get pod` 의 세 Pod 생성 시각이 바뀌지 않는다 (`/daily-health` 로 확인) | 기입 필요 |
| 6 | 복구 확인 뒤 종료 선언 | 종료 조건 | `tests/smoke.sh` · `tests/signals.sh` 가 exit 0. `ALERTS{alertname="OrderFailureRateHigh"}` 가 빈 결과 (burn_rate 2 는 늦어도 19:34 해제 예상). 5분 주문 건수가 0 이 아니고 실패율 0% | 당일 |
| 7 | RCA · 포스트모템 문서의 형식 결정. 위치는 `docs/incidents/` 로 정했다 | 절차 | `docs/requirements/incident.md` 의 미정 항목 "RCA · 포스트모템 문서 형식과 위치" 가 PR 로 갱신된다 | 기입 필요 |

참고: 상품 하나의 조회 실패가 주문 전체 실패로 이어지는 것은 checkout 의 동작이다. 애플리케이션 코드 수정은 현재 스펙의 제외 범위라 조치로 올리지 않고 기록만 한다.

## 8. 확인하지 못한 것

- 플래그를 켠 주체 · 시각 · 이유.
- 제보 접수 시각과 경로.
- 15:57 이전의 메트릭, 16:28 이전의 로그 · 트레이스. 그 전에 같은 실패가 있었는지 알 수 없다.
- 복구 뒤 주문 p95 는 30분 창 91.9ms 로 기준선(48ms)보다 한 버킷 위다. 목표(1초)와는 거리가 멀지만 원인은 보지 않았다.
- 실행 중인 이미지 `product-catalog:c2d002d` 와 저장소의 현재 `main.go` 가 같다는 것은 가정이다.

## 9. 근거 쿼리

Prometheus (uid `prometheus`)

- Q1 (장애 구간 주문): `sum by (status_code) (increase(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[54m]))` · 16:42 ~ 17:36 · UNSET 117.2, ERROR 28.5
- Q2 (복구 뒤 주문): 같은 식 `[60m]` · 17:40 ~ 18:40 · UNSET 145.4, ERROR 0
- Q3 (API 별 건수): `sum by (service_name, span_name, status_code) (increase(traces_span_metrics_calls_total{service_name=~"product-catalog|checkout|frontend", span_kind="SPAN_KIND_SERVER", span_name=~".*GetProduct|.*PlaceOrder|GET /api/products/.productId./index|GET /api/recommendations"}[2h]))` · 16:40 ~ 18:40
- Q7 (복구 시각): `sum(increase(traces_span_metrics_calls_total{service_name="product-catalog", span_kind="SPAN_KIND_SERVER", status_code="STATUS_CODE_ERROR"}[5m]))` · 17:25 ~ 18:45, step 300초 · 17:35 창 83.75, 17:40 창부터 0
- Q4 (알람): `sum by (burn_rate, alertstate) (ALERTS{alertname="OrderFailureRateHigh"})` · 16:45 ~ 18:40, step 60초
- 5분 실패율: `docs/runbooks/OrderFailureRateHigh.md` 3장 2단계 쿼리 · 16:30 ~ 17:09
- 메모리: `container_memory_working_set_bytes{namespace="otel-demo-dev", pod="product-catalog-74686fb7c-5h6hn", container="product-catalog"}` · 16:00 ~ 17:25

Tempo (uid `tempo`)

- Q5 (상품별): `{ resource.service.name = "product-catalog" && name = "oteldemo.ProductCatalogService/GetProduct" } | count_over_time() by (span.demo.product.id, status)` · 16:29:30 ~ 16:41:50, 16:42:30 ~ 16:57:30, 18:25 ~ 18:40
- Q6 (끊긴 지점): `{ resource.service.name = "checkout" && name = "oteldemo.CheckoutService/PlaceOrder" && status = error } >> { resource.service.name =~ "payment|shipping|email|quote" || name = "publish orders" }` · 16:20 ~ 17:20 · 0건
- 실패 주문: `{ resource.service.name = "checkout" && name = "oteldemo.CheckoutService/PlaceOrder" && status = error }` · 16:08 ~ 18:40 · 28건
- 시작 · 끝: `{ resource.service.name = "product-catalog" && status = error }` · 16:38 ~ 16:42:30, 17:32 ~ 18:40

Loki (uid `loki`)

- `{service_name=~"frontend|frontend-proxy"} |~ "(?i)fail|error| 500 "` · 16:29 ~ 18:40 (17:35 창 이후 0건)
