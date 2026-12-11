# 비용 절감 후보 — 얼마를 아끼고 무엇을 잃는가 (2026-W49 기준)

| 항목 | 값 |
| --- | --- |
| 기준 비용 | `docs/finops/cost-structure.md` (2026-11-30 ~ 2026-12-06, 합계 136.99 USD, 클러스터 비용 120.79 USD). 숫자는 그 문서의 것을 그대로 쓴다 |
| 만든 시각 | 2026-12-10 18:30 ~ 18:45 KST |
| 만든 방법 | Claude (대화형 · 읽기 전용 조회). 근거: `docs/requirements/finops-tradeoff.md` |
| 대상 | 클러스터 `ai-devops-lab-dev` 가 있는 dev 계정. 계정 대조는 사람이 한다(확인 안 됨) |
| 통화 · 지표 | USD · `UnblendedCost` · 주 단위 |

이 문서는 후보와 trade-off 까지다. 아무것도 바꾸지 않았다. 고르는 것은 사람이 하고(5장), 실제 변경은 다음 작업이다.

읽는 법
- **절감액은 더할 수 없다.** 후보 1 ~ 4 는 모두 같은 노드 줄(79.30 USD)을 줄인다. 하나를 고르면 나머지의 절감액이 달라진다.
- "기준" 은 회의에서 정한 안정성 기준이다: 평일 09 ~ 19 KST 에 주문 SLO(99%)를 지킬 수 있어야 한다.
- 근거 번호(A5 · P1 · K6 · F3 …)는 7장의 표다. A1 · K1 ~ K5 는 `docs/finops/cost-structure.md` 6장의 번호다.

## 1. 지금 상태 (후보를 재는 출발점)

| 사실 | 값 | 근거 |
| --- | --- | --- |
| 노드 | m6i.xlarge 온디맨드 2대. `ap-northeast-2b` 에 한 대, `ap-northeast-2c` 에 한 대. 각 allocatable CPU 3920m · 메모리 14712Mi · Pod 58개 | K6 |
| 노드 단가 | 시간당 0.236 USD (지난주 79.296 USD ÷ 336시간. 공개 가격과 같다) | A5 · P1 |
| requests 합계 | CPU 1400m · 메모리 9742Mi (Pod 51개, 그중 DaemonSet 10개) | K7 |
| 메모리 limits 합계 | 14676Mi — 노드 한 대의 allocatable(14712Mi)과 거의 같다 | K7 |
| 실제 사용 (조회 시각) | 두 노드 합계 CPU 988m · 메모리 10534Mi (616m · 6347Mi + 372m · 4187Mi) | K8 |
| 지난 24시간 최고치 | **확인 필요** — Grafana MCP 조회 실패(`401 Expired API key`). 위 값은 한 시점이다 | G1 |
| 주문 경로의 여유 | `otel-demo-dev` 의 Deployment 25개가 모두 replicas 1 이다. PodDisruptionBudget 은 `kube-system` 에만 있다. checkout 의 not-ready · unreachable toleration 은 300초다 | K9 |
| 주문 경로의 배치 | `2b` 노드: frontend-proxy · frontend · checkout · cart · currency · payment · shipping. `2c` 노드: product-catalog · email · kafka · valkey-cart · flagd | K9 |
| 관측 스택의 배치 | `2b` 노드: Prometheus · Grafana. `2c` 노드: Loki · Tempo · Alertmanager. 전부 emptyDir 라 노드가 바뀌면 그 노드의 데이터가 사라진다 | K9 · `specs/observability.md` 2장 |
| HPA | frontend 하나. 1 ~ 4 replicas, 지금 1 (CPU 43% / 70%). 최대까지 늘면 300m · 600Mi 가 더 필요하다 | K10 · `gitops/manifests/otel-demo/frontend-hpa.yaml:18-19` · `gitops/values/otel-demo/common.yaml:4-8` |

해석(Claude)
- **지금도 노드 한 대가 내려가면 주문은 잠깐 멈춘다.** 주문 경로의 Pod 가 두 노드에 나뉘어 있고 전부 한 개씩이다. 어느 노드가 내려가도 경로가 끊기고, toleration 300초가 지난 뒤 남은 노드에 다시 뜬다. 남은 노드에 자리는 있다(requests 9742Mi < 14712Mi, DaemonSet 을 뺀 Pod 46개 < 58개). 다시 뜨는 데 걸리는 시간은 재지 않았다(**확인 필요**).
- 그래서 아래 "노드 한 대가 내려갈 때 주문이 되는가" 는 "멈췄다가 스스로 돌아오는가(지금) / 노드가 돌아올 때까지 못 돌아오는가" 로 적었다.

## 2. 후보 표

| # | 후보 | 절감액 (주, USD) | 가용성 | 성능 | 복잡도 | 표시 | 근거 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 노드 2대 → 1대 | 40.68 ~ 48.90 | 노드가 내려가면 주문 · 관측 · Argo CD 가 **노드가 돌아올 때까지** 전부 멈춘다. 다시 뜰 자리가 없다 | 메모리 사용 72% · limits 합계 100%. HPA 최대는 requests 로는 들어간다. 관측 데이터가 한 노드에 모여 함께 사라진다 | Terraform 변수 검증 · 스펙 수정 → apply. 되돌리기: revert PR + apply | **기준 위반** · **스펙 변경 필요** | A5 · K6 ~ K9 · F1 · F2 |
| 2 | m6i.xlarge 2대 → m6i.large 2대 | 39.65 | 노드가 내려가면 남은 한 대(8GiB)에 requests 9742Mi 가 다 들어가지 않는다. 주문 경로 Pod 가 Pending 으로 남을 수 있다(**확인 필요**) | CPU 는 들어간다. 메모리 allocatable 과 Pod 수 상한은 **확인 필요**(상한이 29개라면 58개 중 51개 사용) | 노드 그룹 교체(두 노드 모두 새로 뜬다) · 스펙 수정. 되돌리기: revert PR + apply, 노드 그룹 다시 교체 | **스펙 변경 필요** · 기준은 **확인 필요** | A5 · P1 · K6 ~ K8 · F1 · F3 |
| 3 | 노드를 Spot 으로 | 0 ~ 67.07 (한 대만이면 0 ~ 33.53) | Spot 은 2분 전 통보로 회수된다. 두 대가 함께 회수되면 주문이 멈춘다. 회수 빈도는 **확인 필요** | 평소 성능은 같다. 회수될 때마다 그 노드의 관측 데이터가 사라진다 | `capacity_type` 변경 → 노드 그룹 교체. 한 대만 Spot 이면 노드 그룹이 하나 더 필요하다 | 기준은 **확인 필요** (두 대 모두 Spot 이면 위반 가능) | A5 · P1 · P2 · F3 |
| 4 | 평일 09 ~ 19 밖에는 노드 0대 | 55.70 ~ 62.93 | 09 ~ 19 안은 지금과 같다. 밖에는 전부 멈춘다. 07:00 아침 점검과 월요일 08:30 주간 리포트가 꺼진 클러스터를 본다 | 매일 아침 관측 데이터가 0 에서 시작한다. 보존 2일 · 24시간 실패율 · burn-rate 긴 창이 뜻을 잃는다 | 최소 노드 0 허용 + 예약 스케일 → Terraform · 스펙 · 정기 실행 시각 수정. 되돌리기: revert PR + apply | **스펙 변경 필요** · **미정 사항**(업무 시간 밖) | A5 · F1 · F2 · `specs/observability.md` 3장 |
| 5 | 두 노드를 한 AZ 에 | 0 ~ 8.22 | AZ 장애 한 번에 두 노드가 함께 내려간다. 노드 한 대 장애는 지금과 같다 | 변화 없음(AZ 사이 지연이 사라진다) | 노드 그룹 서브넷 변경 → 노드 그룹 교체. 되돌리기도 교체 | — | A5 · K6 · F3 · F4 |
| 6 | NAT Gateway 를 없애고 노드를 public subnet 에 | 9.07 ~ 9.91 | NAT 한 대에 걸린 아웃바운드 단일 지점이 사라진다. 노드 장애는 지금과 같다 | 변화 없음 | VPC · 노드 그룹 서브넷 변경 → 노드 그룹 교체. 노드가 공인 IP 를 갖는다(보안 전제 변경) | 설계 승인 필요 | A1 · A5 · F4 |
| 7 | 컨트롤 플레인 로그 줄이기 | 0 ~ 3.41 | 영향 없음 | 영향 없음. 대신 "누가 무엇을 바꿨나" 를 볼 audit 로그가 없어진다 | `enabled_log_types` 한 줄 → apply. 되돌리기: revert PR + apply, 꺼 둔 동안의 로그는 없다 | — | A1 · A5 · F3 |
| 8 | 약정 (Savings Plans · 예약 인스턴스) | 계산하지 않는다 | 영향 없음 | 영향 없음 | 계정 단위 결정. 저장소 밖이고 기간 안에는 되돌릴 수 없다 | 계정 단위 결정 | `docs/requirements/finops-tradeoff.md` "알려진 한계" |

## 3. 후보별 설명

### 1. 노드 2대 → 1대

- **절감액**: 노드 79.296 × 1/2 = 39.65. 노드 디스크 2.07 × 1/2 = 1.03 (한 대에 50GiB 한 개, F3). 합 **40.68**. 위 끝 48.90 은 AZ 사이 데이터 전송 8.22 가 전부 두 노드 사이의 것이라 함께 사라진다는 가정이다. 전송의 구성은 **확인 필요**(후보 5).
- **가용성 — 노드 한 대가 내려갈 때 주문이 되는가: 안 된다.** 다시 뜰 노드가 없다. 주문 · 관측 스택 · Argo CD 가 새 노드가 올 때까지 멈춘다. 새 노드가 오는 데 걸리는 시간은 **확인 필요**. 노드 이미지를 올리는 교체(F3 `eks.tf:51-53`, 단독 PR 로 한다)도 같은 중단이 된다.
- **성능**: requests 로는 들어간다(CPU 1400m / 3920m, 메모리 9742Mi / 14712Mi = 66%. Pod 46개 / 58개). HPA 최대(+300m · +600Mi · +3개)도 requests 로는 들어간다. 하지만 지금 실제 메모리 사용 합계 10534Mi 가 한 대의 72% 이고 메모리 limits 합계 14676Mi 는 100% 다. Pod 들이 한도까지 쓰면 노드가 메모리 부족으로 Pod 를 쫓아낸다. Part 4 의 Grafana OOMKilled(한도 256Mi → 1Gi, PR #40, `specs/observability.md` 10장)와 같은 일이 노드 단위로 난다. 지난 24시간 최고치는 **확인 필요**(G1).
- **관측 데이터**: 지금은 Prometheus 와 Loki · Tempo 가 다른 노드에 있어 한 노드가 바뀌어도 한쪽은 남는다. 한 대면 세 신호가 함께 사라진다.
- **복잡도**: `infra/cluster/variables.tf:102-110`(최소 2대 검증) · `:113-116`(desired) · `specs/eks-demo.md:49`(최소 2대). `dev.tfvars` 는 Claude 가 읽지 못한다(**확인 필요**: 값이 거기서 덮이는지). 줄일 때 한 노드가 비워지며 그 위의 Pod 가 다시 뜨고 그 노드의 emptyDir 가 사라진다. 되돌리기: revert PR → 사람이 `terraform apply`. 사라진 관측 데이터는 돌아오지 않는다.
- **표시**: 기준 위반(노드 한 대 장애 = 평일 낮에도 전면 중단) · 스펙 변경 필요.

### 2. m6i.xlarge 2대 → m6i.large 2대

- **절감액**: 79.296 × (1 − 0.118 / 0.236) = **39.65**. m6i.large 는 서울 리전 온디맨드 시간당 0.118 USD 다(P1). 디스크는 그대로다.
- **가용성 — 노드 한 대가 내려갈 때 주문이 되는가: 확인 필요.** 남은 한 대(메모리 8GiB)에 requests 9742Mi 가 다 들어가지 않는다. 내려간 노드에 있던 주문 경로 Pod 가 자리를 못 얻으면 노드가 돌아올 때까지 주문이 안 된다. 후보 1 보다 나은 점은 두 대라서 평소 교체 · 장애 때 절반은 살아 있다는 것이다.
- **성능**: CPU 는 2 vCPU × 2 로 requests 1400m · 사용 988m 를 담는다. 메모리는 16GiB(allocatable 은 **확인 필요**)에 requests 9742Mi · 사용 10534Mi · limits 14676Mi 다. Pod 수 상한은 m6i.xlarge 가 58개(K6)이고 m6i.large 는 ENI 한도로 계산하면 29개다 — 이번에 공식 표로 확인하지 못했다(**확인 필요**). 29개가 맞으면 두 대 58개 중 51개를 쓰고 HPA 최대에서 54개다.
- **복잡도**: `infra/cluster/variables.tf:96-100`(인스턴스 유형) · `specs/eks-demo.md:49`(m6i.xlarge). 인스턴스 유형을 바꾸면 노드 그룹이 교체되어 두 노드가 모두 새로 뜬다(관측 데이터 전부 소실). 먼저 requests 를 정리해야 자리가 맞는다(6장 "표에 넣지 않은 것").
- **표시**: 스펙 변경 필요. 기준은 위 두 "확인 필요" 에 달렸다.

### 3. 노드를 Spot 으로

- **절감액**: 조회 시점의 서울 리전 m6i.xlarge Spot 가격은 시간당 0.0364 USD 다(P2, 2026-12-10 18:35 KST). 79.296 × (1 − 0.0364 / 0.236) = **67.07** 은 이 가격이 한 주 내내 같다는 가정이다. Spot 가격은 온디맨드 가격까지 오를 수 있어 아래 끝은 0 이다. 한 대만 Spot 이면 0 ~ 33.53.
- **가용성 — 노드 한 대가 내려갈 때 주문이 되는가: 지금과 같다(멈췄다가 남은 노드에 다시 뜬다). 두 대가 함께 회수되면 안 된다.** 회수는 2분 전 통보다. 이 유형의 회수 빈도는 조회하지 않았다(**확인 필요**: AWS Spot Instance Advisor).
- **성능**: 평소는 같다. 회수될 때마다 그 노드의 emptyDir(메트릭 2일 · 로그 48시간 · 트레이스 24시간)가 사라진다.
- **복잡도**: `infra/cluster/eks.tf:56`. 구매 방식을 바꾸면 노드 그룹이 교체된다. 한 대는 온디맨드로 남기려면 노드 그룹을 하나 더 만들고 주문 경로를 온디맨드 쪽에 두는 배치 규칙(`gitops/values/otel-demo`)이 필요하다. 스펙(`specs/eks-demo.md`)에는 구매 방식이 적혀 있지 않다.
- **표시**: 두 대 모두 Spot 이면 기준 위반 가능. 회수 빈도를 봐야 한다.

### 4. 평일 09 ~ 19 밖에는 노드 0대

- **절감액**: 한 주 168시간 중 평일 09 ~ 19 는 50시간, 나머지는 118시간이다. 노드 2대 × 118시간 × 0.236 = **55.70**. 위 끝 62.93 은 노드 디스크(2.07 × 118/168 = 1.45)와 AZ 사이 데이터 전송(8.22 × 118/168 = 5.78)도 노드가 꺼진 시간만큼 줄어든다는 가정이다. 09:00 정각에 올리고 19:00 정각에 내린다고 본 값이다. 한 시간 일찍 올리면 주 2.36 이 줄어든다(2대 × 5시간 × 0.236). EKS 컨트롤 플레인(16.80)과 NAT Gateway(10.75)는 그대로 나간다.
- **가용성 — 노드 한 대가 내려갈 때 주문이 되는가: 09 ~ 19 안은 지금과 같다.** 밖에는 주문 · 관측 · Argo CD 가 전부 없다. 아침에 노드와 Pod 51개가 다 뜰 때까지의 시간은 재지 않았다(**확인 필요**). 그 시간만큼 09:00 의 기준이 위험하다.
- **성능**: 매일 아침 emptyDir 가 비어서 시작한다. 그래서
  - 아침 점검(매일 07:00)과 주간 리포트(월요일 08:30)의 정기 실행이 꺼진 클러스터를 본다(`specs/observability.md` 3장 6-2 · Part 6 3장). 시각을 옮기거나 판정을 바꿔야 한다.
  - 아침 점검의 "24시간 실패율 · p95", 주간 리포트의 주 단위 수치, burn-rate 알람의 6h · 1d 창은 당일 낮의 데이터만 갖는다. 이력이 짧을 때 알람이 빨리 울리는 한계(`specs/observability.md` 5장 ④)가 매일 아침 생긴다.
- **복잡도**: 최소 노드 0 을 허용해야 한다(`infra/cluster/variables.tf:102-110`, `specs/eks-demo.md:49`). 노드 오토스케일러는 범위 밖이라(`specs/eks-demo.md:42`) 예약 스케일을 Terraform 으로 두거나 사람이 매일 실행해야 한다 — 방법은 정하지 않았다. `specs/eks-demo.md:52` 의 "쓰지 않는 시간에는 내린다" 와 방향은 같다.
- **표시**: 스펙 변경 필요. 업무 시간 밖에 내려도 되는지는 회의의 **미정**이다(수강생의 시간대).
- 클러스터째 내렸다 올리면(매일 destroy · apply) EKS · NAT 의 118/168 인 18.76 이 더 줄지만 사람이 매일 `terraform apply` 를 해야 하고 Argo CD · Secret 을 매번 다시 만든다. 후보로 세지 않았다.

### 5. 두 노드를 한 AZ 에

- **절감액**: `APN2-DataTransfer-Regional-Bytes` 는 지난주 하루 104 ~ 121GB, 합계 823GB · 8.22 USD 다(A5. GB 당 0.01). 날마다 거의 같다. 이 가운데 두 노드 사이의 Pod 통신이 얼마인지는 Cost Explorer 로 알 수 없다(**확인 필요**). 전부라면 **8.22**, 아니라면 그보다 작고 아래 끝은 0 이다.
- **가용성 — 노드 한 대가 내려갈 때 주문이 되는가: 지금과 같다.** 달라지는 것은 AZ 장애다. 지금은 한 대가 남고, 바꾸면 두 대가 함께 내려간다. NAT Gateway 는 지금도 한 개라 AZ 하나에 아웃바운드가 걸려 있다(`infra/cluster/main.tf:31-32`, `:47`).
- **성능**: 나빠지는 것 없음.
- **복잡도**: 노드 그룹의 서브넷을 한 개로(`infra/cluster/eks.tf:23` 과 노드 그룹). 노드 그룹이 교체된다. 되돌리기도 교체다. 스펙에는 AZ 수가 적혀 있지 않다.
- 먼저 할 일은 전송의 구성 확인이다. Pod 별 송수신량(Prometheus `container_network_*`)과 Pod 배치를 맞춰 보면 노드 사이 몫을 어림할 수 있다 — 이번에는 Grafana 조회가 실패해 하지 못했다(G1).

### 6. NAT Gateway 를 없애고 노드를 public subnet 에

- **절감액**: NAT Gateway 시간 9.91 + 처리량 0.84 = 10.75 가 사라지고, 노드 두 대의 공인 IPv4 가 생긴다: 2개 × 168시간 × 0.005 = 1.68 (0.005 는 지난주 `PublicIPv4:InUseAddress` 0.12 USD ÷ 24시간, A5). 10.75 − 1.68 = **9.07**. 지금의 공인 IPv4 0.84 가 NAT Gateway 의 주소라면 그것도 사라져 **9.91** 이다 — 어느 리소스의 주소인지는 **확인 필요**(`cost-structure.md` 5장 "사람이 할 일").
- **가용성 — 노드 한 대가 내려갈 때 주문이 되는가: 지금과 같다.** NAT 한 개에 걸려 있던 아웃바운드(이미지 받기 등) 단일 지점은 사라진다.
- **성능**: 변화 없음.
- **복잡도**: `infra/cluster/main.tf:43-47`(서브넷 · NAT) 과 노드 그룹 서브넷. 노드 그룹이 교체된다. 노드가 공인 IP 를 가지므로 보안 그룹이 유일한 방어선이 된다. "외부 공개 제외"(`specs/eks-demo.md:40`)의 전제를 건드리는 설계 변경이라 PR 에서 사람이 승인해야 한다. checkov 결과는 실행하지 않았다(**확인 필요**).

### 7. 컨트롤 플레인 로그 줄이기

- **절감액**: `APN2-VendedLog-Bytes` 는 지난주 3.41 USD · 9.48GB 다. 로그는 매일 1.26 ~ 1.61GB 들어왔는데 12-01 ~ 12-03 은 0 USD 였다(A5). GB 당 0.76 USD 다(12-05 · 12-06: 2.40 USD ÷ 3.16GB). 세 종류(api · audit · authenticator, `infra/cluster/eks.tf:16`)를 다 끄면 **3.41**. 종류별 양은 조회하지 않아 일부만 끌 때의 값은 **확인 필요**.
- 가정: 12-01 ~ 12-03 의 0 USD 는 월초에 다시 채워지는 무료 구간(5GB)이다. 맞다면 무료 구간이 없는 주에는 같은 양이 9.48 × 0.76 = 7.20 USD 다.
- **가용성 · 성능**: 서비스 영향 없음. **노드 한 대가 내려갈 때 주문이 되는가: 지금과 같다.**
- **잃는 것**: audit 로그를 끄면 "누가 클러스터를 바꿨나" 를 뒤에서 확인할 길이 없다(`specs/observability.md` 7장 D2 · D4 의 조사, 팀 규칙 1 번의 사후 확인).
- **복잡도**: 한 줄. 사람이 `terraform apply`. 되돌리기도 한 줄이지만 꺼 둔 동안의 로그는 없다.

### 8. 약정 (Savings Plans · 예약 인스턴스)

- 계정 단위 결정이라 적기만 하고 계산하지 않는다(회의 결정). 7일 안에 destroy 하는 환경(`specs/eks-demo.md:52`)과 1년 · 3년 약정은 방향이 반대다. 후보 1 ~ 4 로 노드 수 · 유형 · 가동 시간이 정해진 뒤에 볼 일이다.

## 4. 해석 (Claude)

추천은 이 칸에만 쓴다. 5장의 결정 칸은 채우지 않았다.

- **돈은 노드 줄에 있다.** 후보 1 ~ 4 가 주 40 ~ 67 USD(클러스터 비용 120.79 의 33 ~ 56%)이고, 5 ~ 7 은 다 합쳐도 주 21.54 이하다.
- **"노드 한 대 빼자"(후보 1)보다 후보 2 가 같은 돈에 덜 잃는다.** 절감액은 거의 같고(39.65 대 40.68) 후보 2 는 노드 두 대를 유지한다. 다만 후보 2 는 메모리 allocatable 과 Pod 수 상한 두 가지를 확인하기 전에는 고를 수 없다.
- **절감액이 가장 크고 평일 낮 기준을 지키는 것은 후보 4 다.** 대신 미정 사항(업무 시간 밖)을 먼저 정해야 하고, 아침 점검 · 주간 리포트 · burn-rate 알람이 "데이터가 이어진다" 는 전제로 만들어져 있어 함께 고칠 것이 가장 많다.
- **후보 3 은 숫자는 가장 크지만 범위가 0 부터다.** 한 대만 Spot 으로 두는 쪽이 기준에 맞출 여지가 있다. 회수 빈도를 본 뒤에 판단할 일이다.
- **후보 7 은 금액보다 추세를 볼 일이다.** 지난주 3.41 은 무료 구간이 낀 값일 수 있다(가정). 다음 주 리포트의 CloudWatch 줄을 보면 확인된다.
- 내가 매기는 순서: ① 확인부터(아래 6장의 "확인 필요" — 24시간 최고치, m6i.large 의 allocatable · Pod 상한, 데이터 전송의 구성) → ② 후보 2 → ③ 미정이 풀리면 후보 4 → ④ 후보 5 · 7 은 확인 결과에 따라. 후보 1 은 기준 위반이라 권하지 않는다.
- 어느 후보를 고르든 노드 그룹이 교체되는 것(2 · 3 · 5 · 6)은 한 번에 묶어야 관측 데이터를 한 번만 잃는다.

## 5. 사람이 정할 칸

PR 리뷰에서 사람이 채운다. 결정은 `5장에서 한다` · `보류` · `안 한다` 중 하나다.

| # | 후보 | 결정 | 이유 |
| --- | --- | --- | --- |
| 1 | 노드 2대 → 1대 | 안 한다 | 노드 한 대가 내려가면 주문이 멈춘다. 안정성 기준(노드 한 대가 내려가도 스스로 돌아온다)을 지킬 수 없다 |
| 2 | m6i.xlarge 2대 → m6i.large 2대 | 5장에서 한다 — **m6i.large 3대로 바꿔서** (2026-12-11 변경) | 처음 이유: requests 를 먼저 정리해 노드 한 대가 내려가도 남은 large 한 대에 다시 뜨는지 확인한 뒤 바꾼다. 절감 리포트(`docs/finops/reports/2026-12-10-savings.md` 2-2)로 확인한 결과 large 2대는 노드 한 대가 내려가면 Pod 46개 > 상한 29개, 실제 메모리 최고 8144Mi > 상한 7518Mi 라 requests 정리로도 다시 뜨지 않는다. 3대면 한 대가 내려가도 남은 2대(Pod 58개 · 메모리 약 14Gi)에 들어간다(지금 xlarge 2대와 같은 여유). 절감은 주 19.82 USD(79.30 − 0.118 × 3 × 168)로 줄어든다. 노드 수 2 → 3 은 스펙 범위(최소 2 · 최대 4) 안이다 |
| 3 | 노드를 Spot 으로 | 보류 | 회수 빈도를 확인한 뒤 다시 본다 |
| 4 | 평일 09 ~ 19 밖에는 노드 0대 | 보류 | 아침 점검 등 업무 외 시간 작업에 주는 영향이 정해지지 않았다 |
| 5 | 두 노드를 한 AZ 에 | 보류 | AZ 간 전송 비용이 실제로 얼마나 줄지 확인한 뒤 다시 본다 |
| 6 | NAT Gateway 를 없애고 노드를 public subnet 에 | 안 한다 | 노드에 공인 IP 가 붙는다 |
| 7 | 컨트롤 플레인 로그 줄이기 | 5장에서 한다 | audit 로그는 남기고 나머지를 끄는 방향으로 본다 |
| 8 | 약정 (Savings Plans · 예약 인스턴스) | 안 한다 | 7일 안에 destroy 하는 환경이라 1년 · 3년 약정과 맞지 않는다 |

결정: @TeddySB2, 2026-12-10 · 후보 2 변경: @TeddySB2, 2026-12-11 (절감 리포트 2026-12-10 의 2-2 를 보고)

## 6. 한계

회의에서 정한 한계
- 지난주 한 주의 비용에서 계산한 값이다. 클러스터를 내렸다 올린 날이 있으면 그만큼 다르다. 지난주는 노드가 7일 내내 하루 48시간씩 떠 있었다(A5).
- requests 와 사용량은 조회한 시점(2026-12-10 18:30 KST)의 값이다. requests 합계는 `cost-structure.md`(15:58)와 같다.
- 약정은 적기만 하고 계산하지 않았다.

확인하지 못한 것 (확인 필요)
- 지난 24시간의 노드 CPU · 메모리 최고치와 HPA 최대 replicas — Grafana MCP 가 `401 Expired API key` 로 실패했다(G1). 토큰은 사람이 `scripts/grafana-sa-token.sh` 로 다시 발급한다. 이 문서의 사용량은 `kubectl top` 한 시점이다.
- m6i.large 의 메모리 allocatable 과 Pod 수 상한(후보 2).
- 노드가 내려간 뒤 Pod 가 다시 뜨는 시간, 새 노드가 오는 시간, 아침에 전체가 뜨는 시간(후보 1 · 4).
- Spot 회수 빈도(후보 3). Spot 가격은 한 시점의 값이다.
- AZ 사이 데이터 전송 823GB 의 구성(후보 1 · 5).
- 공인 IPv4 0.84 USD 의 주인(후보 6). 컨트롤 플레인 로그의 종류별 양, 12-01 ~ 12-03 이 0 USD 인 이유(후보 7).
- `infra/cluster/dev.tfvars` 의 값(Claude 는 읽지 못한다). 노드 수 · 유형이 거기서 덮이는지.
- 후보마다 `terraform plan` · checkov 는 돌리지 않았다. "노드 그룹이 교체된다" 는 설정 항목의 성격에서 쓴 것이고 plan 으로 확인한 것이 아니다(가정).

표에 넣지 않은 것
- **requests 정리**: 직접 줄이는 돈이 없다(노드 수가 그대로면 유휴로 옮겨 갈 뿐이다). 후보 1 · 2 의 준비 작업이다. `otel-demo-dev` 는 메모리를 7246Mi 예약하고 4318Mi 를 쓴다(K7 · K8). 반대로 CPU requests 는 컨테이너 28개 중 26개에 없다(`cost-structure.md` 3장).
- **노드 디스크 50GiB 줄이기**: 줄 전체가 2.07 USD 다. emptyDir(Prometheus 상한 4GB · Loki · Tempo)와 이미지가 이 디스크를 쓴다(`infra/cluster/eks.tf:62-72`, `gitops/values/observability/kube-prometheus-stack.yaml:246`).
- **EKS 컨트롤 플레인 16.80 · KMS 0.23 · Tax 15.36**: 클러스터가 있는 한 줄일 방법이 없다.
- **`otel-demo-prod`**: 지금 네임스페이스가 없어 비용이 0 이다(`cost-structure.md` K3). dev 클러스터에 계속 둘지는 회의의 미정이다.

미정 (`docs/requirements/finops-tradeoff.md` 그대로)
- 월 예산 상한과 알림 받을 사람
- 업무 시간 밖(야간 · 주말)에 클러스터를 내려도 되는지
- `otel-demo-prod` 를 dev 클러스터에 계속 둘지

## 7. 실행한 명령 · 출처

전부 읽기다. Cost Explorer 는 한 번 호출했다(요청마다 과금).

| 번호 | 출처 | 원문 | 기간 · 시각 (KST) |
| --- | --- | --- | --- |
| A5 | AWS Cost Explorer | `aws ce get-cost-and-usage --time-period Start=2026-11-30,End=2026-12-07 --granularity DAILY --metrics UnblendedCost UsageQuantity --group-by Type=DIMENSION,Key=USAGE_TYPE --output json` | 2026-11-30 09:00 ~ 2026-12-07 09:00. 실행 12-10 18:33 |
| P1 | AWS 공개 가격 (EC2 온디맨드, 서울 · Linux) | https://aws.amazon.com/ec2/pricing/on-demand/ 가 읽는 가격 파일 `https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/Asia%20Pacific%20(Seoul)/Linux/index.json` → m6i.xlarge 0.2360 · m6i.large 0.1180 USD/시간 | 파일 게시 2026-12-10 08:16. 조회 12-10 18:36 |
| P2 | AWS 공개 가격 (EC2 Spot) | https://aws.amazon.com/ec2/spot/pricing/ 가 읽는 가격 파일 `https://website.spot.ec2.aws.a2z.com/spot.js` → `ap-northeast-2` m6i.xlarge Linux 0.0364 USD/시간 | 조회 12-10 18:35 의 값 |
| K6 | kubectl | `kubectl get nodes -o json` (zone · 인스턴스 유형 · 용량 유형 라벨, allocatable CPU · 메모리 · pods) | 실행 12-10 18:30 |
| K7 | kubectl | `kubectl get pods -A -o json` 을 `jq` 로 네임스페이스별 · 노드별 requests · 메모리 limits 합산 (Running 51개, DaemonSet 소유 10개) | 실행 12-10 18:30 |
| K8 | kubectl | `kubectl top node`, `kubectl top pod -A` 를 네임스페이스별로 합산 | 실행 12-10 18:30 |
| K9 | kubectl | `kubectl -n otel-demo-dev get deploy,sts,ds -o wide`, `kubectl -n otel-demo-dev get pod -o wide`, `kubectl -n observability get pod -o wide`, `kubectl get pdb -A`, `kubectl -n otel-demo-dev get pod -l app.kubernetes.io/name=checkout -o json` (tolerations) | 실행 12-10 18:30 ~ 18:38 |
| K10 | kubectl | `kubectl get hpa -A` | 실행 12-10 18:30 |
| G1 | Grafana MCP · Prometheus (uid `prometheus`) | `max_over_time(sum(node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes)[24h:5m]) / 1048576` 외 2건 → `401 Expired API key`. **확인 필요** | 12-09 18:40 ~ 12-10 18:40 을 보려 했다. 실행 12-10 18:40 |
| F1 | 저장소 | `specs/eks-demo.md:42` (노드 오토스케일링 제외) · `:49` (m6i.xlarge, 최소 2대 · 최대 4대) · `:52` (`expires`, 쓰지 않는 시간에는 내린다) | — |
| F2 | 저장소 | `infra/cluster/variables.tf:96-127` (인스턴스 유형, 최소 · desired · 최대와 검증) | — |
| F3 | 저장소 | `infra/cluster/eks.tf:16-17` (로그 종류 · 보존 7일) · `:23` (서브넷) · `:47-79` (노드 그룹: 온디맨드, 50GiB gp3) | — |
| F4 | 저장소 | `infra/cluster/main.tf:12` (AZ 3개) · `:31-32` · `:43-47` (private · public 서브넷, NAT Gateway 1개) | — |
