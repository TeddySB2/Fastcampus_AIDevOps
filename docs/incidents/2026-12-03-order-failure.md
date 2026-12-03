# 장애 기록: 주문 100% 실패 — checkout 이 payment 에 닿지 못함 (2026-12-03, dev)

> 양식 근거: `docs/requirements/lifecycle.md` "타임라인 · 장애 기록". 장애 중에는 작업 트리에 쌓고 종료 뒤 PR 로 올린다.
> 대상: `otel-demo-dev` (클러스터 `ai-devops-lab-dev`). 시각은 모두 KST.
> 기록 담당: Claude (읽기 전용 조회). 지난 줄은 고치지 않는다. 틀린 것은 새 줄로 정정한다.

| 항목 | 값 |
| --- | --- |
| 상태 | **종료** (17:01 IC 종료 결정). 포스트모템 **초안** 작성됨(12-03 19:00) — IC · 결제 서비스 오너 리뷰 전 |
| 심각도 | **SEV1** (IC 확정, 16:27. 16:23 Claude 제안과 같다) |
| IC | @TeddySB2 |
| 시작 | 2026-12-03 16:04:37 (첫 실패 주문 트레이스. 마지막 성공 주문은 16:03:44) |
| 탐지 | 16:14:04 알람 pending → 16:16:04 firing(계산값) |
| 선언 | 2026-12-03 16:27 (IC 진술, 분 단위) |
| 완화 | 2026-12-03 16:45:24 (플래그 `paymentUnreachable` off. 마지막 실패 주문 16:45:06) |
| 종료 | 2026-12-03 17:01 (IC 진술, 분 단위). 종료 시점에 알람 6배 · 2배 단계는 firing 이었고, 6배는 17:14 ~ 17:15, 2배는 18:44 ~ 18:45 에 해제됐다(Q12) |

## 타임라인

출처 구분: `시스템`(알람 activeAt · merge 시각 · Argo CD 이력 · Pod 시작 시각), `조회`(쿼리 원문과 결과값, 아래 "증거" 의 번호), `진술`(사람이 말해 준 것).

| 시각 (KST) | 무슨 일 | 누가 | 출처 |
| --- | --- | --- | --- |
| 11-30 22:50:00 | `otel-demo-dev` 마지막 Argo CD 배포(history id 5). 지금 checkout Pod(`checkout-675694c5ff-2hqds`)의 시작 시각과 같다. 이후 배포 없음 | — | 시스템: `kubectl -n argocd get application otel-demo-dev` 의 `status.history` · `operationState.finishedAt`(2026-11-30T13:50:00Z), Loki 로그의 `k8s_pod_start_time` |
| 12-03 16:03:44 | 마지막 성공 주문. 이 트레이스의 PlaceOrder span 에 플래그 평가 기록 `paymentUnreachable` = `off`, payment span 2개 있음 | — | 조회: T2 (trace_id `d633360d200e5da8ed8e614688312d78`) |
| 16:03:44 | payment 의 마지막 "Charge request received." 로그. 이후 payment 로그 없음 | — | 조회: `kubectl -n otel-demo-dev logs deploy/payment --since=20m` (16:19:54 실행) |
| 16:03:44 ~ 16:04:37 | 플래그 평가 값이 `off` → `on` 으로 바뀐 구간. **변경 자체(누가 · 무엇으로 · 왜)는 관측되지 않았다 — 기입 필요(켜는 쪽의 기록)** | 모름 | 조회: T1 · T2 의 사이 구간. 진술 없음 |
| 16:04:37 | 첫 실패 주문. checkout 의 client span `oteldemo.PaymentService/Charge` 가 0.04ms 만에 `UNAVAILABLE`, PlaceOrder 는 `INTERNAL`. 같은 span 의 플래그 평가 기록 `paymentUnreachable` = `on`(reason `static`). 트레이스에 payment span 없음 | — | 조회: T1 · T3 (trace_id `c837759fcc3248479ef2787b07ae8ee3`) |
| 16:06:03 | 5분 주문 실패율이 0 을 벗어남 (51.8%). 16:05:03 까지는 0 | — | 조회: Q2 range |
| 16:08:03 | 5분 주문 실패율 100% 도달, 이후 계속 100% | — | 조회: Q2 range |
| 16:14:04 | `OrderFailureRateHigh` `burn_rate="14.4"` pending 시작 (activeAt) | — | 시스템: Q1b `ALERTS_FOR_STATE` 값 1796282044 |
| 16:16:04 | 같은 단계 firing 전환 (activeAt + `for: 2m` 로 계산한 값. 전환 시각을 직접 조회하지는 않았다) | — | 시스템(계산) |
| 16:18 | "주문 실패 알람이 울렸다" 고 Claude 에게 알리고 장애 기록 시작을 요청 | IC | 진술 (세션 기록, 분 단위) |
| 16:18:47 | Claude 조사 시작. Runbook `docs/runbooks/OrderFailureRateHigh.md` 를 열고 1 단계부터 조회 | Claude | 세션 기록 |
| 16:18:54 | 알람 상태 확인: `burn_rate="14.4"` firing. 6배 · 2배 단계는 없음 | Claude | 조회: Q1 |
| 16:19:04 | 5분 주문 실패율 100% (ERROR 11.25건, 성공 0건), p95 48ms, frontend 에서 본 실패 2.25건/분 | Claude | 조회: Q2 · Q3 · Q4 · Q5 |
| 16:19:10 | payment · email 의 서버 span 이 5분간 없음(`NaN`). cart · currency · product-catalog · shipping ERROR 0% | Claude | 조회: Q7 |
| 16:20:21 | 20분 창 주문: ERROR 37.96건, 성공 5.26건 | Claude | 조회: Q3b |
| 16:23 | 첫 보고 (아래 "보고 1") | Claude | 세션 기록 |
| 16:27 | **장애 선언, 심각도 SEV1 확정** | IC | 진술 (세션 기록, 분 단위) |
| 16:27 | 켜는 쪽의 기록: "`paymentUnreachable` 은 내가 테스트로 해당 시간에 켰다". 16:03:44 ~ 16:04:37 구간의 "누가 · 왜" 를 채운다 — IC 가 테스트 목적으로 켰다. 정확한 시각(초)과 실행한 명령은 진술에 없다(기입 필요). `scenarios/flag.sh --list` 출력은 받지 않았다 | IC | 진술 |
| 16:27 | 공지 발송 지시 (`#ops-daily`) | IC | 진술 |
| 16:28:08 | 5분 주문 실패율 여전히 100% (ERROR 13.75건, 성공 0건). 알람: `burn_rate` 14.4 firing, 6 pending(새로 뜸), 2 없음 | Claude | 조회: Q3 · Q1 을 16:28:08 instant 로 다시 실행 |
| 16:28:36 | 선언 공지 발송: `#ops-daily` (`C0CKJRQ8326`), `[SEV1][진행 중]`, IC 멘션. 다음 공지 16:58 또는 상태가 바뀔 때 | Claude (IC 승인) | 시스템: Slack message_ts 1796282916.687249, https://aidevoops.slack.com/archives/C0CKJRQ8326/p1796282916687249 |
| 16:29 | 복구 실행 계획 제출: `scenarios/flag.sh paymentUnreachable off` (IC 승인 대기) | Claude | 세션 기록 |
| 16:04:14 | (뒤늦게 받은 기록, 16:46 기입) **플래그 `paymentUnreachable` 을 `on` 으로 변경**. 테스트 목적. 16:27 줄의 "정확한 시각 · 명령 기입 필요" 를 채운다. 조회로 좁힌 구간(16:03:44 ~ 16:04:37) 안이다 | IC | 진술 + 터미널 출력 붙여넣기: `[otel-demo-dev] paymentUnreachable -> on` 다음 줄 `16:04:14`. 켠 명령 줄 자체는 붙여넣기에 없다(끌 때와 같은 `./scenarios/flag.sh paymentUnreachable on && date +%T` 로 보이나 가정). 시각은 명령이 끝난 뒤 찍힌 값이다 |
| 16:29:26 | `burn_rate="6"` firing (pending 16:27:26 부터) | — | 조회: Q10 |
| 16:35:26 | `burn_rate="2"` firing (pending 16:33:26 부터). 세 단계 모두 firing | — | 조회: Q10 |
| 16:33 | 정정: 16:33 에 예고한 보고 갱신(갱신 1)을 내지 않았다. IC 의 다음 입력(16:46)까지 Claude 가 조회하지 않았다 | Claude | 세션 기록 |
| 16:45:06 | 마지막 실패 주문 트레이스 (16:46:26 조회 시점까지) | — | 조회: T4 (trace_id `169f21c8901c82c18ac3253edb5c2f91`) |
| 16:45:11 | 복구 실행 시작: `./scenarios/flag.sh paymentUnreachable off && date +%T` | IC | 터미널 출력 붙여넣기 (프롬프트 시각 `04:45:11 오후`) |
| 16:45:24 | **복구 실행 완료: 플래그 `paymentUnreachable` → `off`** | IC | 터미널 출력 붙여넣기: `[otel-demo-dev] paymentUnreachable -> off` 다음 줄 `16:45:24` |
| 16:46 | 실행 계획(16:29 제출) 승인을 Claude 에게 알림. 승인 시각 자체는 모른다 — 실행(16:45:11)보다 앞이라는 것만 안다 | IC | 진술 (세션 기록, 분 단위) |
| 16:46:26 | 사후 검증 1차 조회(끈 지 62초). 5분 실패율 아직 100% (ERROR 20건, 성공 0건 — 창 16:41:26 ~ 16:46:26 이 대부분 끄기 전이고 span 메트릭이 1 ~ 2분 늦다). 16:45:24 뒤의 실패 트레이스는 없다. payment · checkout · flagd 10분 재시작 0. 알람 세 단계 firing | Claude | 조회: Q2 · Q3 · Q10 · Q11 · T4 |
| 16:46:37 | 끈 뒤 payment 의 첫 "Charge request received." 로그 | — | 조회: `kubectl -n otel-demo-dev logs deploy/payment --since=4m` (16:47:03 실행) |
| 16:47:04 | 2분 창 주문: 성공 2건, ERROR 0건 | Claude | 조회: Q3 의 창을 `[2m]` 으로, 16:47:04 instant |
| 16:49 | 완화 공지 발송 지시 | IC | 진술 (세션 기록, 분 단위) |
| 16:49:56 | 5분 주문 실패율 25% (창 16:44:56 ~ 16:49:56, 끄기 전 실패 포함). 16:45:07 ~ 16:49:58 실패 트레이스 0건. 알람 세 단계 firing | Claude | 조회: Q2 instant, T1 식을 16:45:07 ~ 16:49:58 범위로, Q1 |
| 16:50:58 | 완화 공지 발송: `#ops-daily` (`C0CKJRQ8326`), `[SEV1][완화됨]`. 다음 공지 17:20 또는 상태가 바뀔 때 | Claude (IC 승인) | 시스템: Slack message_ts 1796284258.918659, https://aidevoops.slack.com/archives/C0CKJRQ8326/p1796284258918659 |
| 16:50:18 | 5분 주문 실패율 0% 도달 (16:47:18 92.3% → 16:48:18 66.7% → 16:49:18 25% → 16:50:18 0%) | — | 조회: Q2 range 16:43:18 ~ 16:51:18, step 60초 |
| 16:50:18 ~ 16:51:18 | `burn_rate="14.4"` 해제 (16:49:57 에는 firing, 16:51:18 에는 없음). 6 · 2 는 firing | — | 조회: Q1 instant 두 번 |
| 16:51:18 | 사후 검증 2차 조회 (아래 "사후 검증" 표) | Claude | 조회 |
| 16:56:14 | 사후 검증 3차 조회 (끈 지 10분 50초). 1 · 2 · 4번 통과, 3번(p95) 86ms 로 미통과, 5번 모름, 6번 진행 중 | Claude | 조회: 아래 "사후 검증" 3차 표 |
| 17:01 | 사후 검증 5번: `tests/smoke.sh` · `tests/signals.sh` 통과. 실행 시각과 출력은 받지 않았다 | IC | 진술 (세션 기록, 분 단위) |
| 17:01 | **결정**: 사후 검증 3번(p95 86ms, 50 ~ 100ms 버킷)을 통과로 본다 | IC | 진술 |
| 17:01 | **종료 결정**, 종료 공지 발송 지시. 알람 6배 · 2배 단계가 아직 firing 인 상태에서의 종료다(6번은 "해제되고 있다" 로 봄 — 14.4배 해제, 긴 단계는 짧은 창이 내려오는 중) | IC | 진술 |
| 17:01:18 | 종료 시점 확인: 5분 주문 성공 12.5건 · ERROR 0건. 알람 6배 · 2배 firing(30분 창 실패율 46.5% 로 내려오는 중). 1시간 창(16:01:18 ~ 17:01:18) 주문: ERROR 112.7건, 성공 50.8건 | Claude | 조회: Q1 · Q3 17:01:18 instant, Q2 의 창을 `[30m]` 으로, Q3 의 창을 `[1h]` 로 · Prometheus |
| 17:01:46 | 종료 공지 발송: `#ops-daily` (`C0CKJRQ8326`), `[SEV1][종료]` | Claude (IC 승인) | 시스템: Slack message_ts 1796284906.256189, https://aidevoops.slack.com/archives/C0CKJRQ8326/p1796284906256189 |
| 17:14:00 ~ 17:15:00 | `burn_rate="6"` 해제 (17:14:00 까지 firing, 17:15:00 부터 없음). 끈 시각 + 약 30분으로 예상과 같다 | — | 조회: Q12 |
| 18:44:00 ~ 18:45:00 | `burn_rate="2"` 해제 (18:44:00 까지 firing, 18:45:00 부터 없음). **세 단계 모두 해제**. 종료 시점 판정 6번의 "남은 확인" 을 채운다 | — | 조회: Q12 |
| 18:57 | 포스트모템 초안 작성 요청 | IC | 진술 (세션 기록, 분 단위) |
| 18:58:00 | 종료 뒤 확인: 알람 없음. 5분 주문 성공 22.5건 · ERROR 0건. 30분 창 p95 48.5ms(50ms 이하 버킷으로 돌아옴). 3시간 창(15:58 ~ 18:58) 주문: ERROR 112.7건 · 성공 377.2건. 24시간 창: ERROR 112.0건 · 성공 3673.6건 | Claude | 조회: Q12 ~ Q16 |
| 19:00 | 포스트모템 초안 작성 (이 파일의 "포스트모템"). 리뷰 전 | Claude | 세션 기록 |
| 19:10 | (뒤늦게 받은 기록) ① 알람은 수신처가 없어 **Prometheus 화면에서 보고 알았다**(본 시각은 진술에 없다) ② 실행 계획(16:29) ~ 실행(16:45:11) 사이는 **테스트(강의 촬영)를 진행하느라 늦었다** ③ 플래그를 켠 테스트의 목적은 **강의 실습**이다 | IC | 진술 (세션 기록, 분 단위) |
| 19:11 | 포스트모템 초안에 위 진술을 반영하고 오류 예산 계산식을 Q17 로 증거에 추가 | Claude | 조회: Q17, 세션 기록 |
| 19:22 | **결정**: 후속 조치 1번(주입 기록 방법) · 5번(p95 경계)의 담당은 IC, 기한은 다음 주까지. 나머지 7건은 미정으로 둔다 | IC | 진술 (세션 기록, 분 단위) |

## 보고

### 보고 1 — 첫 보고, 2026-12-03 16:23

- 영향 범위: 5분 주문 실패율 **100%** (약 11건 중 11건, 16:19:04 기준). 16:04:37 부터. p95 48ms(실패가 빨리 끝나 지연은 없다). frontend 에서 본 주문 실패 2.25건/분.
- 심각도 제안: **SEV1 (임시)** — 5분 주문 실패율 50% 이상, 성공 주문 0건.
- 알람: `burn_rate` 14.4 = firing, 6 · 2 = 없음.
- 수집: 정상 (마지막 주문 메트릭 59초 전, `up == 0` 없음, Collector 전송 실패 0, Prometheus 가동 약 4일).

원인 후보

| 후보 | 근거 | 반증 · 아직 확인 못 한 것 | 확신 |
| --- | --- | --- | --- |
| A. 장애 주입 플래그 `paymentUnreachable` 가 켜져 checkout 이 payment 주소를 얻지 못한다 | 실패 트레이스의 PlaceOrder span 에 플래그 평가 기록 `paymentUnreachable`=`on`(T3), 16:03:44 까지의 성공 주문 20건은 모두 `off`(T2). 에러 문구 `name resolver error: produced zero addresses`, `Charge` client span 이 0.04ms 에 끝나고 `server.address` 가 없다(T3). 실패 트레이스 20건 모두 payment span 이 없다(T1) | 반증을 찾지 못했다. **플래그의 지금 상태는 Claude 가 볼 수 없다** — 사람이 `scenarios/flag.sh --list` 로 확인해야 한다. 실패 트레이스를 끝까지 연 것은 1건이다(나머지 19건은 검색 결과의 서비스별 span 수로만 같은 모양임을 봤다) | 중간 (사람이 `--list` 로 확인하면 높음) |
| B. payment 서비스 자체 · DNS · 네트워크 문제로 닿지 못한다 | payment 서버 span 이 16:03:44 뒤로 없다(Q7 `NaN`) | 반증: payment Pod Ready · 재시작 0 · 시작 11-13, EndpointSlice 에 주소 있음(10.30.30.6), NetworkPolicy 없음, 이벤트 없음. checkout 이 같은 트레이스에서 cart · currency · product-catalog · shipping 은 정상으로 불렀다. 연결 시도가 아니라 주소 해석 단계에서 0.04ms 에 실패한다 | 낮음 |
| C. 직전 배포 (checkout · payment 설정) | 11-30 연습에서 checkout 설정 PR 이 주문 100% 실패를 냈다 | 반증: 마지막 배포는 11-30 22:50, 그 뒤 약 2일 17시간 정상. checkout · payment Pod 재시작 0. `origin/main` 에 오늘 merge 없음 | 낮음 |

같은 시각의 다른 문제

| 문제 | 관련 여부 | 근거 |
| --- | --- | --- |
| email 서버 span 없음(`NaN`) | 결과이지 원인이 아님 | 경로: email 은 결제 뒤 단계다. 실패 트레이스는 `Charge` 에서 끝나 email 을 부르지 않는다. email Pod 재시작 0 |
| 최근 1시간 재시작 | 없음 | Q8 빈 결과 + `kubectl get pod` 의 마지막 재시작이 모두 19시간 이상 전 |
| 다른 firing 알람 | 없음 | Q9 빈 결과 (같은 `ALERTS` 메트릭으로 Q1 은 결과가 나온다) |

모르는 것

- 플래그를 누가 · 언제 · 왜 켰는지 (16:03:44 ~ 16:04:37 사이). 진술이 필요하다.
- 플래그의 지금 상태 (`scenarios/flag.sh --list`, 사람).
- `argocd app history` 는 실패했다(`configmap "argocd-cm" not found`). 배포 이력은 `kubectl -n argocd get application` 의 `status.history` 로 대신 봤다.
- Tempo 검색(16:19)은 16:13:14 이후 실패 트레이스를 돌려주지 않았다(작업 8개 중 3개만 끝난 부분 결과). 그 뒤의 실패는 Prometheus(Q2 · Q3)로만 확인했다.

## 사후 검증 (`docs/runbooks/recovery-actions.md` 4장. 모두 통과해야 IC 가 종료를 선언한다)

### 2차 조회 — 2026-12-03 16:51:18 (끈 지 5분 54초)

| # | 확인 | 판정 | 근거 |
| --- | --- | --- | --- |
| 1 | 원인 서비스 Pod Ready, 10분간 재시작 없음 | **아직 모름** — 지금까지는 0 이지만 끈 뒤 10분(16:55:24)이 지나지 않았다 | `kubectl -n otel-demo-dev get pod`(16:51:17): payment · checkout · flagd Ready, RESTARTS 0. Q11 을 16:51:18 instant 로: 넷 다 0 · Prometheus |
| 2 | 5분 실패율 0%, 주문 건수 0 아님 | **통과 중** — 연속한 창 2개(16:50:18 · 16:51:18)만 봤다. 더 본다 | Q2 range: 16:50:18 0, 16:51:18 0. Q3 16:51:18 instant(창 16:46:18 ~ 16:51:18): 성공 23.75건, ERROR 0건 · Prometheus |
| 3 | p95 가 기준선 근처(50ms 이하 버킷) | **IC 판단 필요** — 52.5ms 로 한 버킷 위(50 ~ 100ms). 이 경계가 통과인지는 의사결정표 6장 미정이다. 장애 전 16:19 는 48ms | Q4 를 16:51:18 instant 로, 5분 창 · Prometheus |
| 4 | 원인 서비스 ERROR span 0 | **통과** — 호출이 있고(분모 25건) ERROR 0 | `sum by (status_code) (increase(traces_span_metrics_calls_total{service_name="payment", span_name="oteldemo.PaymentService/Charge", span_kind="SPAN_KIND_SERVER"}[5m]))` 16:51:18 instant: UNSET 25, ERROR 0 · Prometheus. Tempo: 16:45:07 ~ 16:49:58 실패 주문 트레이스 0건, 마지막 실패 16:45:06 |
| 5 | `tests/smoke.sh` · `tests/signals.sh` | **모름** — 사람이 실행해야 한다. 실행 기록 없음 | — |
| 6 | 알람이 해제되고 있음 | **진행 중** — 14.4배 해제(16:51:18 까지). 6배 · 2배 firing. 해제 예상: 6배 늦어도 17:15 경, 2배 늦어도 18:45 경(끈 시각 + 30분 · 2시간) | Q1 을 16:51:18 instant 로 · Prometheus |

### 3차 조회 — 2026-12-03 16:56:14 (끈 지 10분 50초)

| # | 확인 | 판정 | 근거 |
| --- | --- | --- | --- |
| 1 | 원인 서비스 Pod Ready, 10분간 재시작 없음 | **통과** | `kubectl -n otel-demo-dev get pod`(16:56:14): payment · checkout · flagd Ready, RESTARTS 0. Q11 을 16:56:14 instant 로(창 16:46:14 ~ 16:56:14): 넷 다 0 · Prometheus |
| 2 | 5분 실패율 0%, 주문 건수 0 아님 | **통과** — 연속한 창 7개(16:50:14 ~ 16:56:14, 60초 간격)가 모두 0% | Q2 range 16:49:14 ~ 16:56:14, step 60초: 16:49:14 0.25 뒤 모두 0. Q3 16:56:14 instant(창 16:51:14 ~ 16:56:14): 성공 13.75건, ERROR 0건 · Prometheus |
| 3 | p95 가 기준선 근처(50ms 이하 버킷) | **미통과** — 86.2ms (50 ~ 100ms 버킷). 2차의 52.5ms 보다 올랐다. 장애 전 16:19 는 48ms. 원인은 보지 않았다. 11-29 복구 뒤에도 30분 창 91.9ms 였다(그 RCA 의 사후 검증 3번) | Q4 를 16:56:14 instant 로, 5분 창 · Prometheus |
| 4 | 원인 서비스 ERROR span 0 | **통과** | 2차의 payment `Charge` 서버 span 식 16:56:14 instant: UNSET 13.75, ERROR 0 · Prometheus. T1 식을 16:45:07 ~ 16:56:14 로: 실패 주문 트레이스 0건 · Tempo |
| 5 | `tests/smoke.sh` · `tests/signals.sh` | **모름** — 사람이 실행해야 한다. 실행 기록 없음 | — |
| 6 | 알람이 해제되고 있음 | **진행 중** — 14.4배 해제. 6배 · 2배 firing | Q1 을 16:56:14 instant 로 · Prometheus |

3번 보충 (16:56:28 instant, 5분 창, Prometheus)

- 버킷 분포 `sum by (le) (increase(traces_span_metrics_duration_milliseconds_bucket{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[5m]))`: `le="50"` 11.25, `le="100"` 13.75, 그 위는 모두 13.75. 주문 13.75건 중 2.5건(약 18%)이 50 ~ 100ms 버킷이고 100ms 를 넘은 주문은 없다. 건수가 적어 p95 는 이 2.5건의 버킷 보간값이다.
- 하위 서비스 p95 (Runbook 3장 3 단계 식): product-catalog 7.2ms · shipping 6.5ms · cart 4.9ms · payment 4.9ms · email 3.9ms · currency 1.9ms. 스펙 10장 기준선보다 느린 서비스는 없다(payment 는 기준선 2.0ms 보다 높지만 10ms 버킷 안).
- 목표(SLI-2 p95 1초)와는 거리가 멀다. "기준선 근처" 인지의 판정은 IC 가 한다(의사결정표 6장 미정).

### 종료 시점 판정 — 2026-12-03 17:01

| # | 확인 | 판정 | 누가 · 근거 |
| --- | --- | --- | --- |
| 1 | Pod, 10분간 재시작 없음 | 통과 | Claude 조회 (3차) |
| 2 | 5분 실패율 0%, 주문 건수 0 아님 | 통과 | Claude 조회 (3차 + 17:01:18: 성공 12.5건, ERROR 0건) |
| 3 | p95 | 통과 (IC 결정) | 측정값은 86ms 로 기준 "50ms 이하 버킷" 밖이다. IC 가 통과로 보기로 했다 |
| 4 | payment ERROR span 0 | 통과 | Claude 조회 (3차) |
| 5 | `tests/smoke.sh` · `tests/signals.sh` | 통과 (IC 진술) | 출력은 기록에 없다 |
| 6 | 알람이 해제되고 있음 | 통과로 보고 종료 (IC 결정) | 14.4배 해제. 6배 · 2배 firing. **남은 확인**: 6배 17:15 경, 2배 18:45 경 해제 여부 |

## 증거 (보존 기간이 지나면 다시 조회할 수 없다: 메트릭 2일 · 로그 48시간 · 트레이스 24시간)

Prometheus (데이터소스 uid `prometheus`, Grafana MCP)

| # | 쿼리 | 시각 · 범위 | 결과 |
| --- | --- | --- | --- |
| Q1 | `sum by (burn_rate, alertstate) (ALERTS{alertname="OrderFailureRateHigh"})` | 16:18:54 instant | `{burn_rate="14.4", alertstate="firing"}` = 1 |
| Q1b | `ALERTS_FOR_STATE{alertname="OrderFailureRateHigh"}` | 16:18:55 instant | `burn_rate="14.4"` 값 1796282044 (= 16:14:04) |
| Q1c | `time() - max(timestamp(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}))` | 16:18:57 instant | 58.8초 |
| Q1d | `count by (job) (up == 0)` | 16:18:58 instant | 빈 결과 |
| Q1e | `sum by (exporter) (increase({__name__=~"otelcol_exporter_(send\|enqueue)_failed_(spans\|metric_points\|log_records)_total"}[10m]))` | 16:18:59 instant, 10분 창 | `otlp_grpc/tempo` 0, `otlp_http/loki` 0 (`otlp_http/prometheus` 시계열은 없음) |
| Q1f | `time() - max(process_start_time_seconds{job="kube-prometheus-stack-prometheus"})` | 16:19:00 instant | 346,905초 (약 4.0일) |
| Q2 | Runbook 3장 2 단계의 5분 주문 실패율 식 (`… status_code="STATUS_CODE_ERROR"}[5m])) or vector(0)) / sum(rate(…[5m]))`) | range 15:19:03 ~ 16:19:03, step 60초 | 16:05:03 까지 0 → 16:06:03 0.518 → 16:07:03 0.659 → 16:08:03 부터 1 (16:19:03 까지 계속 1) |
| Q3 | `sum by (status_code) (increase(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[5m]))` | 16:19:04, 16:20:20 instant | 두 번 모두 ERROR 11.25, UNSET 0 |
| Q3b | 같은 식의 창을 `[20m]` 으로 | 16:20:21 instant (16:00:21 ~ 16:20:21) | ERROR 37.96, UNSET 5.26 |
| Q4 | Runbook 3장 2 단계의 주문 p95 식 | 16:19:05 instant, 5분 창 | 48ms |
| Q5 | `sum(rate(traces_span_metrics_calls_total{service_name="frontend", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_CLIENT", status_code="STATUS_CODE_ERROR"}[5m])) * 60 or vector(0)` | 16:19:07 instant | 2.25건/분 |
| Q6 | `sum by (span_name, span_kind) (rate(traces_span_metrics_calls_total{service_name="checkout", status_code="STATUS_CODE_ERROR"}[5m])) * 60` | 16:19:08 instant | client `oteldemo.PaymentService/Charge` 2.25, server `PlaceOrder` 2.25, client `GetProduct` 0, client `POST` 0 |
| Q7 | Runbook 3장 3 단계의 하위 서비스 ERROR 비율 식 | 16:19:11 instant, 5분 창 | payment `NaN`, email `NaN`, product-catalog 0, cart 0, currency 0, shipping 0 |
| Q7b | `sum by (span_name, status_code) (increase(traces_span_metrics_calls_total{service_name="payment", span_kind="SPAN_KIND_SERVER"}[1m]))` | range 15:54:34 ~ 16:19:34, step 60초 | 빈 결과. **해석 보류** — 장애 전 구간까지 빈 것은 맞지 않는다. payment 서버 span 의 `span_kind` · 이름을 목록 조회로 확인하지 못했다(확인 필요). payment 가 16:03:44 까지 호출을 받았다는 것은 T2 와 payment 로그로 확인했다 |
| Q8 | `sum by (namespace, pod, container) (increase(kube_pod_container_status_restarts_total{namespace="otel-demo-dev"}[1h])) > 0` | 16:19:14 instant | 빈 결과 |
| Q9 | `sum by (alertname, namespace) (ALERTS{alertstate="firing", alertname!~"Watchdog\|OrderFailureRateHigh"})` | 16:19:15 instant | 빈 결과 |
| Q10 | `sum by (burn_rate, alertstate) (ALERTS{alertname="OrderFailureRateHigh"})` | range 16:11:26 ~ 16:46:26, step 60초 | 14.4: pending 16:14:26 · 16:15:26 → firing 16:16:26 ~. 6: pending 16:27:26 · 16:28:26 → firing 16:29:26 ~. 2: pending 16:33:26 · 16:34:26 → firing 16:35:26 ~. (60초 간격으로 본 값이라 전환 시각은 ±1분) |
| Q11 | `sum by (pod, container) (increase(kube_pod_container_status_restarts_total{namespace="otel-demo-dev", pod=~"payment.*\|checkout.*\|flagd.*"}[10m]))` | 16:46:26 instant | payment 0, checkout 0, flagd 0, flagd-ui 0 |
| Q12 | `sum by (burn_rate, alertstate) (ALERTS{alertname="OrderFailureRateHigh"})` | range 17:00:00 ~ 18:58:00, step 60초 | 6: firing 17:00:00 ~ 17:14:00, 17:15:00 부터 없음. 2: firing 17:00:00 ~ 18:44:00, 18:45:00 부터 없음. 14.4: 범위 내내 없음. (60초 간격이라 해제 시각은 그 1분 사이) |
| Q13 | Q3 의 창을 `[3h]` 로 | 18:58:00 instant (15:58 ~ 18:58) | ERROR 112.67, UNSET 377.19 |
| Q14 | Q3 의 창을 `[24h]` 로 | 18:58:00 instant (12-02 18:58 ~ 12-03 18:58) | ERROR 112.02, UNSET 3673.55 |
| Q15 | Q3 (5분 창) | 18:58:00 instant | UNSET 22.5, ERROR 0 |
| Q16 | Runbook 3장 2 단계의 주문 p95 식, 창을 `[30m]` 으로 | 18:58:00 instant (18:28 ~ 18:58) | 48.5ms |
| Q17 | `sum(increase(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER", status_code="STATUS_CODE_ERROR"}[24h])) / (sum(increase(traces_span_metrics_calls_total{service_name="checkout", span_name="oteldemo.CheckoutService/PlaceOrder", span_kind="SPAN_KIND_SERVER"}[24h])) * 30 * 0.01)` | 18:58:00 instant (12-02 18:58 ~ 12-03 18:58) | 0.0986 (30일 예산 사용 추정 9.9%. 24시간 처리량이 30일 내내 같다는 가정) |

Tempo (데이터소스 uid `tempo`)

| # | 쿼리 | 범위 | 결과 |
| --- | --- | --- | --- |
| T1 | `{ resource.service.name = "checkout" && name = "oteldemo.CheckoutService/PlaceOrder" && status = error }` | 15:19 ~ 16:19 | 20건, 16:04:37 ~ 16:13:14. 모두 payment · email span 이 없다. 첫 3건: `c837759fcc3248479ef2787b07ae8ee3`(16:04:37), `b4ec20acffbd6b53246e8864ac98cffc`(16:04:42), `7bcd9cc4efe10a5bede4470790d99ce1`(16:05:46). 마지막: `de478651e0d1b01f27f3cb550aa9cd9d`(16:13:14) |
| T2 | `{ resource.service.name = "checkout" && name = "oteldemo.CheckoutService/PlaceOrder" && event.feature_flag.key = "paymentUnreachable" && event.feature_flag.result.variant = "off" } \| select(status)` | 15:50:00 ~ 16:22:00 | 20건, 15:56:18 ~ 16:03:44, 모두 status `unset`(성공) · payment span 2개. 마지막: `d633360d200e5da8ed8e614688312d78`(16:03:44). 16:03:44 뒤로는 `off` 인 주문이 없다 |
| T3 | trace `c837759fcc3248479ef2787b07ae8ee3` 전체 | — | 서비스별 span: frontend 13 · checkout 8 · cart 8 · frontend-proxy 6 · product-catalog 4 · quote 3 · currency 2 · shipping 2 (payment 0). checkout: GetCart · GetProduct · Convert · shipping `POST` 는 OK, `oteldemo.PaymentService/Charge` client span 0.04ms `UNAVAILABLE`(`server.address` 없음). PlaceOrder span 이벤트: `feature_flag.evaluation` `paymentUnreachable` variant `on` · reason `static`, `exception` `could not charge the card: rpc error: code = Unavailable desc = name resolver error: produced zero addresses` |
| T4 | `{ resource.service.name = "checkout" && name = "oteldemo.CheckoutService/PlaceOrder" && status = error } \| count() > 0` | 16:40:00 ~ 16:46:26 | 17건, 16:40:01 ~ 16:45:06. 마지막: `169f21c8901c82c18ac3253edb5c2f91`(16:45:06). 모두 payment span 없음 |

Loki (데이터소스 uid `loki`)

| # | 쿼리 | 범위 | 결과 |
| --- | --- | --- | --- |
| L1 | `{service_name="checkout"} \| trace_id="c837759fcc3248479ef2787b07ae8ee3"` | 15:49 ~ 16:19 | 1줄 (`[PlaceOrder]`, INFO, 16:04:37). 에러 사유는 로그가 아니라 트레이스의 exception 이벤트에 있다 |

kubectl (읽기 전용, context `…:cluster/ai-devops-lab-dev`, 16:19:19 ~ 16:19:54)

- `kubectl -n otel-demo-dev get pod`: 27개 모두 Running. checkout(2d17h) · payment(19d) · email · cart · currency · shipping · flagd 재시작 0.
- payment Pod `payment-f4c8db959-xxrgf`: Ready, IP 10.30.30.6, 컨테이너 시작 2026-11-13T07:45:00Z. EndpointSlice `payment-9j6sw` 에 10.30.30.6:8080.
- `kubectl -n otel-demo-dev get networkpolicy` · `get events`: 둘 다 없음.
- `kubectl -n argocd get application otel-demo-dev`: `Synced` · `Healthy`, 마지막 history id 5 = 2026-11-30T13:50:00Z.

## 포스트모템

> **초안** — 2026-12-03 19:00 KST, Claude 작성. IC 와 결제 서비스 오너가 리뷰해 PR 로 확정한다(`docs/requirements/lifecycle.md` "포스트모템").
> 근거는 이 파일의 타임라인 · 보고 · 사후 검증 · 증거와 저장소 기록뿐이다. 기록에 없는 것은 "모름 · 확인 필요" 로 남겼다.
> 사람 이름 대신 역할로 쓴다: IC, 주입한 사람(이번에는 IC 와 같은 사람), 기록 담당(Claude).

### 1. 요약

2026-12-03 16:04:37 부터 16:45:06 까지 약 40분 동안 쇼핑몰 dev(`otel-demo-dev`)의 주문이 전부 실패했다.
강의 실습을 위한 테스트로 장애 주입 플래그 `paymentUnreachable` 이 켜져 checkout 이 payment 의 주소를 얻지 못했고, 결제 호출이 모두 실패했다.
알람 `OrderFailureRateHigh`(14.4배 단계)가 시작 약 11분 뒤 firing 했고, IC 가 SEV1 로 선언한 뒤 플래그를 꺼서 복구했다.
끈 지 5분 안에 5분 주문 실패율이 0% 로 돌아왔고, 사후 검증 뒤 17:01 에 종료했다.

복구는 한 번에 됐다. 길어진 것은 **원인을 안 뒤 끄기까지의 16분**과 **주입 사실이 조사하는 쪽에 전달되기까지의 23분**이다.

### 2. 영향

| 항목 | 값 | 근거 |
| --- | --- | --- |
| 기간 | 16:04:37 ~ 16:45:06, 40분 29초 (첫 실패 주문 ~ 마지막 실패 주문) | T1 · T4 · Tempo |
| 실패율 | 16:08:03 부터 5분 주문 실패율 100%. 끈 뒤 16:50:18 에 0% | Q2 · Prometheus |
| 실패 건수 | 약 113건 (`increase` 외삽값이라 정수가 아니다: 3시간 창 112.7, 24시간 창 112.0) | Q13 · Q14 · Prometheus |
| 사용자가 본 것 | 주문 확정 실패. frontend 에서 본 실패 2.25건/분. 지연은 없었다(실패가 0.04ms 에 끝남, p95 48ms) | Q4 · Q5 · T3 |
| 영향받지 않은 것 | cart · currency · product-catalog · shipping ERROR 0%. Pod 재시작 0. 다른 firing 알람 없음 | Q7 · Q8 · Q9 |
| 영향받은 사용자 | dev 환경이라 load-generator(Locust 5명)의 주문이다. 사람이 낸 주문이 있었는지는 **모름** | 스펙 9장 |

SLO 오류 예산 (SLI-1, 99% · 30일 창)

- **24시간 창 실패율 2.96%** (ERROR 112.0 / 전체 3785.6). 목표 오류 예산 1% 의 약 3배다. Q14 · 12-02 18:58 ~ 12-03 18:58 KST · Prometheus.
- **30일 예산의 약 10% 사용 (추정)**. 한 식으로는 Q17 = 9.9%. dev 는 메트릭 보존이 2일이라 30일 주문 수를 잴 수 없다. 두 가지로 어림했다.
  - 건수 기준: 24시간 주문 3785.6건 × 30일 ≈ 113,600건 → 예산 약 1,136건. 그 중 112.7건 = 9.9%. 처리량이 30일 내내 같다는 **가정**이다.
  - 시간 기준: 실패율 100% × 40.5분 / (30일 × 1% = 432분) = 9.4%.
- 11-29 · 11-30 연습 장애가 같은 30일 창에서 쓴 예산은 보존 기간이 지나 **모름**. 이번 것만으로 남은 예산을 말할 수 없다.

### 3. 시간 지표

| 구간 | 시각 | 걸린 시간 | 출처 |
| --- | --- | --- | --- |
| 주입 → 시작 | 16:04:14 → 16:04:37 | 23초 | 터미널 출력 붙여넣기, T1 |
| 시작 → 탐지(pending) | → 16:14:04 | 9분 27초 | 시스템: Q1b |
| 시작 → 탐지(firing) | → 16:16:04 | 11분 27초 | 시스템(계산: activeAt + `for: 2m`) |
| 시작 → 조사 시작 | → 16:18:47 | 14분 10초 | 세션 기록 |
| 조사 시작 → 첫 보고 | 16:18:47 → 16:23 | 약 4분 (목표 5분 안) | 세션 기록, 분 단위 |
| 시작 → 선언 | → 16:27 | 약 22분 | IC 진술, 분 단위 |
| 실행 계획 → 복구 실행 | 16:29 → 16:45:11 | 약 16분 | 세션 기록, 터미널 출력 |
| 시작 → 완화 | → 16:45:24 | 40분 47초 | 터미널 출력 |
| 완화 → 실패율 0% | 16:45:24 → 16:50:18 | 약 5분 (5분 창이 비워지는 시간) | Q2 |
| 완화 → 종료 | 16:45:24 → 17:01 | 약 16분 | IC 진술, 분 단위 |
| 시작 → 종료 | → 17:01 | 약 56분 | — |
| 완화 → 알람 전부 해제 | → 18:44 ~ 18:45 | 약 2시간 (14.4배 5 ~ 6분, 6배 약 30분, 2배 약 2시간) | Q12 |

- "탐지" 는 알람 기준이다. 사람은 수신처가 없어 **Prometheus 화면에서 알람을 보고** 알았다(IC 진술, 19:10). 본 시각은 **모름** — firing(16:16:04)과 기록 담당에게 알린 16:18 사이다.
- SEV1 기준(5분 주문 실패율 50% 이상)은 16:06:03 에 이미 넘었다(51.8%, Q2). 알람 pending 보다 8분 빠르다.

### 4. 타임라인

전체는 위 "타임라인" 표다(덧붙이기만 해서 뒤늦게 받은 줄은 시각 순서가 아니다). 아래는 시각 순으로 추린 것이다.

| 시각 (KST) | 무슨 일 | 출처 |
| --- | --- | --- |
| 16:03:44 | 마지막 성공 주문 (플래그 평가 `off`) | 조회 T2 |
| 16:04:14 | 플래그 `paymentUnreachable` → `on` (테스트) | 진술 + 터미널 출력 (16:46 에 받음) |
| 16:04:37 | 첫 실패 주문. `Charge` client span `UNAVAILABLE`, 플래그 평가 `on` | 조회 T1 · T3 |
| 16:08:03 | 5분 주문 실패율 100% | 조회 Q2 |
| 16:14:04 → 16:16:04 | 알람 14.4배 pending → firing | 시스템 Q1b, 계산 |
| 16:18 | IC 가 알람을 알리고 장애 기록 시작을 요청. 16:18:47 조사 시작 | 진술, 세션 기록 |
| 16:23 | 첫 보고: 실패율 100%, SEV1 제안, 원인 후보 3개(플래그 · payment/DNS · 배포) | 세션 기록 |
| 16:27 | 장애 선언 · SEV1 확정. 주입한 사람이 "테스트로 켰다" 고 알림 | 진술 |
| 16:28:36 | 선언 공지 (`[SEV1][진행 중]`) | 시스템: Slack ts |
| 16:29 | 복구 실행 계획 제출 (플래그 끄기) | 세션 기록 |
| 16:29:26 · 16:35:26 | 알람 6배 · 2배 firing | 조회 Q10 |
| 16:33 · 16:43 | 보고 갱신이 나가지 않음 | 세션 기록 (정정 줄) |
| 16:45:06 | 마지막 실패 주문 | 조회 T4 |
| 16:45:11 → 16:45:24 | 복구 실행: 플래그 → `off` | 터미널 출력 |
| 16:46:37 | 끈 뒤 payment 의 첫 Charge 로그 | 조회 (kubectl logs) |
| 16:50:18 | 5분 주문 실패율 0%. 14.4배 해제(~ 16:51:18) | 조회 Q2 · Q1 |
| 16:50:58 | 완화 공지 (`[SEV1][완화됨]`) | 시스템: Slack ts |
| 16:56:14 | 사후 검증 3차: 1 · 2 · 4번 통과, 3번(p95 86ms) 미통과, 5번 모름 | 조회 |
| 17:01 | 테스트 통과(진술), p95 통과로 결정, 종료 결정 | 진술 |
| 17:01:46 | 종료 공지 (`[SEV1][종료]`) | 시스템: Slack ts |
| 17:14 ~ 17:15 · 18:44 ~ 18:45 | 알람 6배 · 2배 해제 | 조회 Q12 |

### 5. 원인과 기여 요인

**직접 원인** — 확신 높음

- 플래그 `paymentUnreachable` 이 `on` 이 되면서 checkout 이 payment 의 주소를 얻지 못했다. `oteldemo.PaymentService/Charge` client span 이 0.04ms 만에 `UNAVAILABLE`(`name resolver error: produced zero addresses`)로 끝났고 payment 까지 요청이 가지 않았다(T3, 실패 트레이스에 payment span 없음).
- 근거가 세 방향에서 맞는다: ① 트레이스의 플래그 평가 기록이 16:03:44 까지 `off`, 16:04:37 부터 `on`(T1 · T2) ② 주입한 사람의 진술과 터미널 출력(16:04:14 on, 16:45:24 off) ③ 마지막 실패(16:45:06)가 끄는 명령 시작(16:45:11) 직전이고 그 뒤 실패 0건(T4).
- 배제한 것: payment · DNS · 네트워크(Pod Ready · EndpointSlice 주소 있음 · NetworkPolicy 없음 · 다른 하위 서비스 호출은 정상), 직전 배포(마지막 배포 11-30 22:50, 그 뒤 약 2일 17시간 정상).
- 남은 빈칸: `scenarios/flag.sh --list` 출력은 받지 않았다. 끝까지 연 실패 트레이스는 1건이다(나머지는 서비스별 span 수로 같은 모양임을 확인).

**기여 요인** — 무엇이 이 일을 가능하게 · 길게 했나

| # | 요인 | 근거 | 결과 |
| --- | --- | --- | --- |
| 1 | 장애 주입을 켤 때 남기는 기록 · 사전 공지가 절차에 없다. `scenarios/flag.sh` 는 켠 사실을 어디에도 남기지 않고, flagd 는 emptyDir 파일이라 Git 에도 흔적이 없다 | 의사결정표 6장 미정 "켜는 쪽의 기록", 스펙 7장 D3 | 주입 사실이 조사하는 쪽에 전달된 것은 주입 23분 뒤(16:27), 정확한 시각은 42분 뒤(16:46)다. 그 사이 원인 후보 세 개를 처음부터 가렸다 |
| 2 | 플래그 상태는 메트릭으로 나오지 않고 기록 담당이 볼 수 없다 | 스펙 7장 A6, 팀 규칙 "장애 대응" | 트레이스에 평가 기록이 있었는데도 첫 보고의 확신은 "중간" 에 머물렀다 |
| 3 | 실행 계획 제출(16:29)부터 실행(16:45:11)까지 약 16분이 걸렸다. 테스트(강의 촬영)를 진행하느라 늦었다(IC 진술, 19:10). 승인 시각은 남지 않았다 | 타임라인 16:29 · 16:45:11 · 16:46 줄 | 전체 실패 113건 중 이 구간의 몫이 가장 크다(약 16분 / 40분) |
| 4 | 그 16분 동안 보고 갱신이 없었다. 기록 담당은 IC 의 입력이 있어야 움직이고, 10분 갱신을 스스로 깨우는 장치가 없다 | 타임라인 16:33 정정 줄 | 6배 · 2배 단계가 firing 된 것을 그때 알리지 못했다. 다음을 묻는 사람이 없었다 |
| 5 | burn-rate 14.4배 단계는 1시간 창이 14.4% 를 넘어야 해서 실패율 100% 에서도 pending 까지 약 9.5분이 걸린다. SEV1 기준(5분 50%)을 직접 보는 알람은 없다 | Q1b · Q2, 스펙 3장 | 시작부터 firing 까지 11분 27초. 설계대로이며 결함은 아니다 — 알람 정책 회의의 판단 거리다 |
| 6 | 알람에 수신처가 없다(알람 정책 회의 전) | 스펙 3장 제외 · 4장 예외 | 사람이 알람을 어떻게 알았는지 기록이 남지 않는다 |

테스트로 켠 장애가 SEV1 장애로 선언 · 공지됐다. 연습 · 테스트 주입을 실제 장애와 어떻게 구분해 알릴지는 정해진 것이 없다(후속 조치 2).

### 6. 잘된 점

- **첫 보고가 5분 안에 나왔다** (조사 시작 16:18:47 → 16:23). 원인 후보 세 개와 반증이 함께 있었다.
- **트레이스의 플래그 평가 기록으로 주입 구간을 53초 폭으로 좁혔다** (16:03:44 ~ 16:04:37). 뒤에 받은 실제 시각 16:04:14 가 그 안에 있다. 진술 없이도 원인을 가리킬 수 있었다.
- **켠 시각과 끈 시각이 초 단위로 남았다** (`&& date +%T`). 11-29 에는 끈 시각이 분 단위 진술뿐이었다.
- **실행 계획 → 승인 → 사람 실행 순서를 지켰고 복구가 한 번에 됐다**. 되돌릴 일이 없었다.
- **공지 세 번(선언 · 완화 · 종료)이 모두 `#ops-daily` 에 나갔고 시각이 기록에 있다**. 공지 사이 간격은 22분 · 11분으로 30분 규칙 안이다.
- **증거가 장애 중에 파일에 쌓였다**. 종료 시점까지 Prometheus 쿼리 18개의 원문 · 시각 · 결과값과 trace_id 6개. 이 초안은 기억이 아니라 그 기록으로 썼다.
- **알람 해제가 예상과 맞았다**: 6배 17:15 경 · 2배 18:45 경 예상 → 실제 17:14 ~ 17:15 · 18:44 ~ 18:45.

### 7. 막힌 점

| # | 막힌 곳 | 어떻게 넘겼나 | 반영할 곳 |
| --- | --- | --- | --- |
| 1 | 16:33 · 16:43 보고 갱신 누락 (기여 요인 4) | 16:46 에 정정 줄을 남김 | Runbook, 팀 규칙 "10분마다 갱신" |
| 2 | 주입 기록이 장애 중에 두 번에 나눠 들어옴(16:27 사실, 16:46 시각). 켠 명령 줄 자체는 끝까지 없다(가정으로 표시) | 타임라인에 뒤늦은 줄로 덧붙임 | 의사결정표 6장, `scenarios/` |
| 3 | 승인 시각이 없다. "실행보다 앞" 이라는 것만 안다 | 그대로 "모름" | 의사결정표 0장 · 3장 |
| 4 | `argocd app history otel-demo-dev` 실패 (`configmap "argocd-cm" not found`) | `kubectl -n argocd get application otel-demo-dev` 의 `status.history` 로 대신 봄 | Runbook 의 배포 이력 확인 단계, 스펙 7장 D2 |
| 5 | payment 서버 span 을 1분 창 range 로 본 쿼리(Q7b)가 장애 전 구간까지 빈 결과 | 해석 보류. 5분 창 instant 쿼리와 트레이스 · 로그로 대신 확인 | Runbook 주의할 점. 원인은 **확인 필요** |
| 6 | Tempo 검색이 부분 결과(작업 8개 중 3개)만 돌려줌(16:19) | 그 뒤 구간은 Prometheus 로 확인, 나중 검색은 정상 | Runbook 주의할 점 |
| 7 | 사후 검증 3번(p95): 2차 52.5ms · 3차 86.2ms 로 "50ms 이하 버킷" 밖. 경계가 미정이라 IC 결정으로 통과. 11-29 에도 같은 일(91.9ms)이 있었다. 18:58 의 30분 창은 48.5ms 로 돌아와 있다(Q16) | IC 결정 | 의사결정표 4장 3번 · 6장 |
| 8 | 사후 검증 5번(테스트): 실행 시각 · 출력 없이 진술로만 통과 | 진술로 표시 | 의사결정표 4장 5번 |
| 9 | 6배 · 2배 단계가 firing 인 채로 종료. 종료 뒤 해제를 누가 확인하는지 미정 | 이 초안을 쓰며 확인(Q12) | 의사결정표 6장 |
| 10 | Runbook 9장(285행)이 "타임라인 · 포스트모템의 형식과 위치는 아직 정하지 않았다" 고 해 `lifecycle.md` 와 어긋난다 | 회의 메모를 따름 | Runbook 9장 |
| 11 | 완화 공지: 지시(16:49)를 받고 수치를 다시 조회하다 IC 가 한 번 더 요청함 | 가진 수치로 바로 발송(16:50:58) | 공지 양식 — 상태 변화 공지는 가진 수치로 먼저 낸다 |
| 12 | 타임라인이 덧붙이기 전용이라 뒤늦게 받은 줄이 시각 순서 밖에 있다 | 이 포스트모템 4장에 시각 순으로 다시 추림 | 장애 기록 양식 |

### 8. 후속 조치

담당 · 기한은 사람이 정한다(`lifecycle.md`). 1 · 5번의 담당 · 기한은 IC 가 정했다(12-03 19:22 진술). 나머지 "미정" 은 IC 가 미정으로 두기로 했다. Issue 로 만들지 않았다(이번 작업 범위 밖).

| # | 무엇 | 왜 (기여 요인 · 막힌 점) | 어디 | 담당 | 기한 |
| --- | --- | --- | --- | --- | --- |
| 1 | 장애 주입을 켜고 끌 때 시각 · 플래그 · 목적을 남기는 방법을 정한다 (예: `scenarios/flag.sh` 가 시각을 함께 출력, 주입 전 `#ops-daily` 한 줄) | 요인 1 · 막힌 점 2. 11-29 RCA 후속 조치 2번과 같은 안건이 다시 나왔다 | `scenarios/`, 의사결정표 6장 | IC | 다음 주까지 (12-07 ~ 12-13 주) |
| 2 | 테스트 · 연습 주입으로 생긴 장애를 선언 · 공지할 때의 표시를 정한다 | 5장 끝 | `lifecycle.md` | 미정 | 미정 |
| 3 | 보고 갱신(10분)과 공지(30분) 주기를 누가 깨우는지 정한다 | 요인 4 · 막힌 점 1 | Runbook, 팀 규칙 | 미정 | 미정 |
| 4 | 승인 시각과 테스트 실행 결과(시각 · 출력)를 장애 기록에 남기는 칸을 둔다 | 막힌 점 3 · 8 | 의사결정표 3장 · 4장, 장애 기록 양식 | 미정 | 미정 |
| 5 | p95 "기준선 근처" 의 경계와 창을 정한다 (두 번 연속 IC 결정으로 넘어감) | 막힌 점 7 | 의사결정표 4장 3번 | IC | 다음 주까지 (12-07 ~ 12-13 주) |
| 6 | 느린 알람 단계가 남은 종료의 판정과 종료 뒤 확인 담당을 정한다 | 막힌 점 9 | 의사결정표 6장 | 미정 (다음 회의 안건) | 미정 |
| 7 | Runbook 9장을 `lifecycle.md` 에 맞게 고치고, `argocd app history` 실패 시의 대체 조회 · Tempo 부분 결과 · Q7b 를 "주의할 점" 에 더한다 | 막힌 점 4 · 5 · 6 · 10 | `docs/runbooks/OrderFailureRateHigh.md` | 미정 | 미정 |
| 8 | Q7b 가 왜 비었는지 확인한다 (payment 서버 span 의 `span_kind` · 이름을 목록 조회로) | 막힌 점 5 | 조회 (읽기 전용) | 미정 | 메트릭 보존(12-05 16:00 경) 안 |
| 9 | SEV1 기준(5분 50%)에 닿은 시각과 알람 pending 사이의 8분을 알람 정책 회의 안건으로 올린다 | 요인 5 · 6 | 알람 정책 회의 (스펙 3장 제외) | 미정 | 미정 |

7번은 문서 수정이라 요청하면 이 장애 기록과 같은 PR 에 넣을 수 있다.

### 9. 근거 목록

- 이 파일: 타임라인, 보고 1, 사후 검증(2차 · 3차 · 종료 시점 판정), 증거(Prometheus Q1 ~ Q16, Tempo T1 ~ T4, Loki L1, kubectl).
- 트레이스 (보존 24시간 — 12-04 16:00 경부터 조회 불가): 첫 실패 `c837759fcc3248479ef2787b07ae8ee3`, 마지막 성공 `d633360d200e5da8ed8e614688312d78`, 마지막 실패 `169f21c8901c82c18ac3253edb5c2f91`.
- Slack `#ops-daily` (`C0CKJRQ8326`) 공지: 선언 `p1796282916687249`, 완화 `p1796284258918659`, 종료 `p1796284906256189`.
- 저장소: Argo CD `otel-demo-dev` history id 5(2026-11-30T13:50:00Z). 이번 장애와 관련된 PR · merge 는 없다(플래그 변경은 Git 에 남지 않는다).
- 사람의 진술 · 붙여넣기: 선언 · 심각도 · 주입 사실(16:27), on/off 터미널 출력(16:46), 테스트 통과 · p95 판정 · 종료(17:01). 타임라인에 "진술" 로 표시돼 있다.
- 절차: `docs/requirements/lifecycle.md`, `docs/runbooks/OrderFailureRateHigh.md`, `docs/runbooks/recovery-actions.md`, `specs/observability.md` 9장 · 10장, `docs/incidents/2026-11-29-product-catalog-flag.md`.

모르는 것 (기억으로 채우지 않았다)

- 사람이 Prometheus 화면에서 알람을 본 시각.
- 실행 계획 승인 시각.
- `tests/smoke.sh` · `tests/signals.sh` 의 실행 시각과 출력, `scenarios/flag.sh --list` 출력.
- 테스트(강의 실습)의 계획된 범위 — 얼마 동안 켜 둘 예정이었는지.
- 같은 30일 창에서 앞선 장애가 쓴 오류 예산.
