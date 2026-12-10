# EKS 비용 구조와 배부 기준 (2026-W49)

| 항목 | 값 |
| --- | --- |
| 집계 기간 | 2026-11-30 ~ 2026-12-06 (지난주 월 ~ 일). Cost Explorer 는 UTC 일 단위라 실제로는 2026-11-30 09:00 ~ 2026-12-07 09:00 KST 다 |
| 만든 시각 | 2026-12-10 15:58 KST |
| 만든 방법 | Claude (대화형 · 읽기 전용 조회). 근거: `docs/requirements/finops.md` |
| 대상 | 클러스터 `ai-devops-lab-dev` 가 있는 dev 계정. 계정 대조는 사람이 한다(확인 안 됨) |
| 통화 · 지표 | USD · `UnblendedCost` |

이 문서는 비용이 어떤 줄로 나가는지(구조)와 누구 몫으로 나누는지(배부 기준)까지다. 절감 제안은 없다(다음 작업).

## 1. 비용 구조 (지난주 실제 값)

지난주 합계는 **136.99 USD** 다(출처 A1). 7일 중 6일이 미확정(`Estimated`)이다.

| 층 | 지난주 | 비중 | 나누는가 |
| --- | --- | --- | --- |
| 노드 | 79.30 USD | 57.9% | 나눈다 (2장의 기준으로 네임스페이스마다) |
| 클러스터 공용 | 41.49 USD | 30.3% | 나누지 않는다. 한 줄 |
| 계정 공용 | 16.20 USD | 11.8% | 클러스터 비용에서 뺀다. 한 줄 |
| 합계 | 136.99 USD | 100% | |

- 클러스터 비용(노드 + 클러스터 공용)은 120.79 USD 다(79.296 + 41.490).
- 주간 리포트(`docs/reports/weekly/2026-W49.md` 5장)의 합계는 135.18 USD 였다. 차이 1.81 USD 는 `Tax` 줄이 13.55 → 15.36 USD 로 바뀐 것이다. 나머지 줄은 같다. 미확정 값이 그 사이에 갱신됐다.

### 줄별 (0.01 USD 이상)

"태그" 는 2026-12-01 ~ 12-06 의 비용에 `Project=ai-devops-lab` · `Environment=dev` 가 붙었는지다(출처 A2 · A3. 두 태그의 결과는 줄마다 같다).

| 층 | 서비스 (Cost Explorer) | 사용 유형 | 무엇 | 지난주 (USD) | 태그 |
| --- | --- | --- | --- | --- | --- |
| 노드 | Amazon Elastic Compute Cloud - Compute | `APN2-BoxUsage:m6i.xlarge` | 노드 EC2 (온디맨드) | 79.30 | 있음 |
| 클러스터 공용 | Amazon Elastic Container Service for Kubernetes | `APN2-AmazonEKS-Hours:perCluster` | EKS 컨트롤 플레인 | 16.80 | 있음 |
| 클러스터 공용 | EC2 - Other | `APN2-NatGateway-Hours` | NAT Gateway 시간 | 9.91 | 있음 |
| 클러스터 공용 | EC2 - Other | `APN2-DataTransfer-Regional-Bytes` | 리전 안(AZ 사이) 데이터 전송 | 8.22 | 있음 |
| 클러스터 공용 | AmazonCloudWatch | `APN2-VendedLog-Bytes` | CloudWatch 로 들어간 AWS 서비스 로그 | 3.41 | 있음 |
| 클러스터 공용 | EC2 - Other | `APN2-EBS:VolumeUsage.gp3` | 노드 디스크 (gp3) | 2.07 | 있음 |
| 클러스터 공용 | EC2 - Other | `APN2-NatGateway-Bytes` | NAT Gateway 처리량 | 0.84 | 있음 |
| 클러스터 공용 | AWS Key Management Service | `ap-northeast-2-KMS-Keys` | KMS 키 | 0.23 | 있음 |
| 계정 공용 | Tax | `NoUsageType` | 세금. 12-01 하루에 전액이 잡혔다 | 15.36 | 없음 |
| 계정 공용 | Amazon Virtual Private Cloud | `APN2-PublicIPv4:InUseAddress` | 공인 IPv4 주소 (하루 0.12 USD) | 0.84 | 없음 — **확인 필요** |

- 0.01 USD 미만은 합쳐서 0.001 USD 다: ECR 저장(클러스터 공용, 태그 있음), S3 · Secrets Manager 요청(계정 공용, 태그 없음), 리전 밖 전송.
- "EC2 - Other" 21.05 USD 는 NAT Gateway 10.75(시간 9.91 + 처리량 0.84) · AZ 사이 데이터 전송 8.22 · 노드 디스크 2.07 이다.
- 노드 줄 검산: 79.296 USD ÷ 336시간(2대 × 24시간 × 7일) = 시간당 0.236 USD. 7일 모두 하루 11.328 USD 로 같다.

### 가르지 못한 것 · 메모와 다르게 둔 것

- **2026-11-30 하루(17.90 USD)는 태그로 가르지 못했다.** 이 날의 비용은 전부 태그가 비어 있다. 태그가 붙은 비용은 12-01 부터 보인다(A2). 비용 할당 태그 `Project` · `Environment` 의 활성화 기록은 2026-12-06 이다(A4). 위 표는 이 날의 줄을 **사용 유형이 같은 줄의 층**에 넣었다. 그 가운데 노드 줄은 11.33 USD 다.
- **공인 IPv4 0.84 USD**: 7일 내내 태그가 없다. 클러스터의 NAT Gateway 주소인지 계정의 다른 리소스인지 Cost Explorer 로는 알 수 없다. 태그 없는 비용이라 계정 공용에 두었다.
- **CloudWatch 3.41 USD 는 클러스터 공용이다 (결정: @TeddySB2, 2026-12-10).** 회의 메모는 CloudWatch 를 계정 공용의 예로 들었지만, 12-04 ~ 12-06 의 이 줄에는 클러스터 태그가 붙어 있다. 어느 로그인지(가정: EKS 컨트롤 플레인 로그)는 확인하지 않았다. 12-01 ~ 12-03 은 0 USD 였다.

## 2. 배부 기준

회의에서 정한 값이다(`docs/requirements/finops.md` "배부 기준").

| 항목 | 기준 |
| --- | --- |
| 나누는 대상 | 노드 층만. 클러스터 공용 · 계정 공용은 나누지 않는다 |
| 단위 | 네임스페이스: `otel-demo-dev`(결제 서비스) · `otel-demo-prod` · `observability` · `argocd` · `kube-system` |
| 기준 | requests (예약한 만큼 낸다). 실제 사용량이 아니다 |
| CPU 와 메모리 | 노드 비용을 반반으로 본다 |
| 유휴 | 어느 네임스페이스도 요청하지 않은 자리. 나누지 않고 한 줄로 둔다 |
| 플랫폼 | `observability` · `argocd` · `kube-system` 은 서비스에 다시 나누지 않고 묶어 보인다 |
| requests 의 시점 | 조회한 시점의 값. 메트릭 보존이 2일이라 지난주 7일 평균은 못 낸다 |

```
네임스페이스 몫 = 노드 비용 × (0.5 × CPU requests / 전체 allocatable CPU + 0.5 × 메모리 requests / 전체 allocatable 메모리)
유휴         = 노드 비용 − 네임스페이스 몫의 합
```

## 3. 지난주 배부 결과

입력
- 노드 비용: 79.296 USD (1장. 11-30 의 11.328 USD 는 태그로 확인하지 못한 값이다)
- 노드: m6i.xlarge 2대 (온디맨드). allocatable 합계 CPU 7840m · 메모리 29424.68Mi (K1)
- requests: 2026-12-10 15:58 KST 의 값 (K2). 지난주의 값이 아니다

| 네임스페이스 | 묶음 | CPU requests | 메모리 requests | 비율 | 지난주 몫 (USD) |
| --- | --- | --- | --- | --- | --- |
| `otel-demo-dev` | 결제 서비스 | 150m (1.91%) | 7246Mi (24.63%) | 13.27% | 10.52 |
| `observability` | 플랫폼 | 550m (7.02%) | 1956Mi (6.65%) | 6.83% | 5.42 |
| `kube-system` | 플랫폼 | 700m (8.93%) | 540Mi (1.84%) | 5.38% | 4.27 |
| `argocd` | 플랫폼 | 0m | 0Mi | 0% | 0.00 |
| `otel-demo-prod` | 미정 | — | — | — | 대상 없음 (네임스페이스가 없다, K3) |
| **유휴** | — | 6440m (82.14%) | 19682.68Mi (66.89%) | 74.52% | 59.09 |
| 합계 | | 7840m | 29424.68Mi | 100% | 79.30 |

- 비율 = 0.5 × CPU 비율 + 0.5 × 메모리 비율. 예: `otel-demo-dev` = 0.5 × 150/7840 + 0.5 × 7246/29424.68 = 13.27%.
- 플랫폼 합계는 9.69 USD (12.22%) 다.
- 검산: 네임스페이스 requests 합계 1400m · 9742Mi 는 `kubectl describe nodes` 의 노드별 예약량 합(760m + 640m, 4589Mi + 5153Mi)과 같다(K4).

지난주 클러스터 비용 한 장

| 줄 | 지난주 (USD) | 클러스터 비용 중 |
| --- | --- | --- |
| 결제 서비스 (`otel-demo-dev`) | 10.52 | 8.7% |
| 플랫폼 (`observability` · `kube-system` · `argocd`) | 9.69 | 8.0% |
| 유휴 | 59.09 | 48.9% |
| 클러스터 공용 | 41.49 | 34.4% |
| 클러스터 비용 | 120.79 | 100% |
| 계정 공용 (따로) | 16.20 | — |

해석(Claude)
- requests 를 하나도 적지 않은 컨테이너는 몫이 0 이고 그만큼이 유휴로 간다. `argocd` 는 컨테이너 5개 모두 CPU · 메모리 requests 가 없다. `otel-demo-dev` 는 컨테이너 28개 중 26개에 CPU requests 가 없다(메모리는 전부 있다). 그래서 유휴 59.09 USD 를 "아무도 쓰지 않는 자리" 로 읽으면 안 된다. "아무도 예약하지 않은 자리" 다.
- 참고로 같은 시각의 실제 사용량(K5)은 `otel-demo-dev` CPU 672m · 메모리 4301Mi, `argocd` 8m · 409Mi 다. `otel-demo-dev` 는 CPU 를 예약(150m)보다 많이 쓰고 메모리는 예약(7246Mi)보다 적게 쓴다. 배부에는 쓰지 않았다.

## 4. 한계

- Cost Explorer 는 하루쯤 늦게 반영된다. 7일 중 6일이 미확정이다(11-30 만 확정). 주간 리포트 뒤로 `Tax` 가 이미 한 번 바뀌었다.
- 일 단위가 UTC 라 집계 기간이 KST 주보다 9시간 늦다.
- dev 계정 전체의 비용이다. 클러스터 몫은 비용 할당 태그로 가르는데 11-30 하루는 태그가 없다. 활성화 전 기간은 관리 계정에서 백필을 요청할 수 있다(사람이 할 일).
- 네임스페이스 단위 비용은 Cost Explorer 에 없다. 노드 비용을 requests 로 직접 나눈 계산값이다.
- requests 는 만든 시각의 값이다. 지난주에 Pod 수나 requests 가 달랐다면 비율도 달랐다. 주간 리포트(12-09 19:57 KST)의 노드별 예약량과는 같다.
- 노드 비용을 CPU 50 · 메모리 50 으로 본 것은 회의에서 정한 단순화다.

## 5. 미정 · 사람이 할 일

미정 (`docs/requirements/finops.md` 그대로)
- 월 예산 상한과 알림 받을 사람
- `otel-demo-prod` 몫을 결제 서비스가 낼지 플랫폼이 낼지 (지금은 네임스페이스가 없어 0 이다)
- 서비스(Deployment) 단위 배부를 할지
- EKS 분할 비용 데이터를 켤지

사람이 할 일
- AWS 계정이 dev 계정인지 대조한다 (`aws sts get-caller-identity`)
- 공인 IPv4 주소 0.84 USD 가 어느 리소스의 것인지 확인한다
- 11-30 을 태그로 가르려면 관리 계정에서 비용 할당 태그 백필을 요청한다
- requests 가 없는 컨테이너의 몫을 0 으로 둘지 정한다 (3장 해석)

## 6. 실행한 명령

전부 읽기다. Cost Explorer 는 세 번 호출했다(요청마다 과금).

| 번호 | 출처 | 원문 | 기간 · 시각 (KST) |
| --- | --- | --- | --- |
| A1 | AWS Cost Explorer | `aws ce get-cost-and-usage --time-period Start=2026-11-30,End=2026-12-07 --granularity DAILY --metrics UnblendedCost --group-by Type=DIMENSION,Key=SERVICE Type=DIMENSION,Key=USAGE_TYPE --output json` | 2026-11-30 09:00 ~ 2026-12-07 09:00. 실행 12-10 15:58 |
| A2 | AWS Cost Explorer | A1 과 같고 `--group-by Type=TAG,Key=Project Type=DIMENSION,Key=USAGE_TYPE` | 같음 |
| A3 | AWS Cost Explorer | A1 과 같고 `--group-by Type=TAG,Key=Environment Type=DIMENSION,Key=USAGE_TYPE` | 같음 |
| A4 | AWS Cost Explorer | `aws ce list-cost-allocation-tags --output json` → `Project` · `Environment` · `expires` 가 `Active` (갱신 2026-12-06), 나머지는 `Inactive` | 실행 12-10 15:58 의 상태 |
| K1 | kubectl | `kubectl get nodes -o custom-columns=…` (인스턴스 유형 · 용량 유형 · allocatable) → m6i.xlarge `ON_DEMAND` 2대, 각 CPU 3920m, 메모리 15065436Ki · 15065440Ki | 실행 12-10 15:58 |
| K2 | kubectl | `kubectl get pods -A -o json` 을 `jq` 로 네임스페이스별 컨테이너 requests 합산 (Running 51개, Pending 0개) | 실행 12-10 15:58 |
| K3 | kubectl | `kubectl get ns otel-demo-prod` → `NotFound` | 실행 12-10 15:58 |
| K4 | kubectl | `kubectl describe nodes` (Allocated resources) | 실행 12-10 15:58 |
| K5 | kubectl | `kubectl top pod -A` 를 네임스페이스별로 합산 | 실행 12-10 15:58 |
