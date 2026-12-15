# Claude 행위 감사와 추적

> 근거: `docs/requirements/agent-iam.md` 3-2, `docs/security/agent-iam.md`(3-1 결과: 역할 `claude-read` · `claude-plan`, 세션 이름 `claude-code`).
> 이 문서는 설계와 절차까지다. 기록을 모으는 설정(OpenTelemetry 내보내기)은 켜지 않았고, 권한 · 설정 · 클러스터를 바꾸지 않았다.
> 화면과 수치는 2026-12-15 3-1 촬영 때의 실제 기록이다.

## 1. 답할 질문

어떤 변경 · 조회가 있었을 때:

1. 사람이 했나, Claude 가 했나
2. Claude 라면 어느 세션에서, 어떤 명령으로 했나
3. 결과가 어땠나 (성공 · 거절 · 실패)

## 2. 기록은 세 군데

| 기록 | 무엇이 남나 | 신원 | 어디서 보나 | 보관 |
| --- | --- | --- | --- | --- |
| AWS CloudTrail (이미 있다) | AWS API 호출 | 역할 · 세션 이름 (`assumed-role/ai-devops-lab-dev-claude-read/claude-code`) | 콘솔 Event history, `aws cloudtrail lookup-events` | 관리 이벤트 90일 (트레일 없음) |
| EKS 감사 로그 (이미 켜져 있다) | 클러스터 API 호출 | `user.username` 에 역할 · 세션 이름, `user.extra.sessionName` | CloudWatch Logs `/aws/eks/ai-devops-lab-dev/cluster` 의 `kube-apiserver-audit-*` | 7일 (`infra/cluster/eks.tf:16-17`) |
| Claude Code 이벤트 (기본 기능, 켜지 않았다) | 세션 · 도구 호출 · 허용 / 거절 · 결과 | Claude 계정 · `session.id` | OpenTelemetry 로 보낸 곳 | 보낸 곳의 보관 기간 (미정) |

### CloudTrail 을 볼 때 알아 둘 것

- 콘솔의 **Trails** 는 비어 있다("No trails"). 트레일은 기록을 S3 에 오래 보관하는 설정이고, 없어도 최근 90일은 **Event history** 에 있다.
- Event history 는 리전별이다. 서울 리전에는 서울에서 일어난 호출만 나온다. IAM 이벤트는 `us-east-1` 에서 본다.
- 처음 열면 기본 필터가 "Read-only = false" 라 읽기 호출이 숨겨진다. Claude 의 호출은 대부분 읽기다 — 필터를 지운다.
- 몇 분 늦게 들어온다. 방금 한 일이 안 보이면 없는 것이 아니라 아직 안 들어온 것일 수 있다.

### 2026-12-15 에 실제로 본 것

| 기록 | 찾은 것 |
| --- | --- |
| CloudTrail | 사용자 이름 `claude-code` 로 `DescribeCluster` · `DescribeAccessEntry` · KMS `DescribeKey` 등(계획 역할의 plan, 19:58:59 KST), `CreateTags` 오류 `Client.UnauthorizedOperation`(조회 역할의 dry-run, 19:58:19 KST), `GetCallerIdentity` 세 건(20:09 ~ 20:20 KST) |
| EKS 감사 로그 | `"claude-code" "otel-demo-dev"` 로 검색 → `selfsubjectrulesreviews` `create`(= `kubectl auth can-i`), `user.username` 이 조회 역할 · `claude-code`, `userAgent` 가 kubectl (19:58:33 KST) |

## 3. 왜 Claude Code 쪽 기록이 필요한가

CloudTrail 과 EKS 감사 로그만으로는 1 · 2번 질문에 답하지 못한다.

- **신원이 역할 · 세션 이름까지만 보인다.** 위 `GetCallerIdentity` 세 건은 사람이 `--profile claude-read` 로 직접 실행한 것인데 똑같이 `claude-code` 로 찍혔다. 역할은 알 수 있지만, 그 호출을 Claude 가 했는지 사람이 했는지, 어느 Claude 세션이 어떤 명령으로 했는지는 모른다.
- **AWS · 클러스터 밖의 일은 남지 않는다.** 파일 수정, `git` 커밋, `gh` 로 PR 만들기.
- **실행되기 전에 막힌 시도는 남지 않는다.** 2026-12-15 에 Hook 이 막은 두 건(PR 본문의 `kubectl` 글자, `kubectl auth can-i delete …`)은 AWS · 클러스터에 닿지 않았다.

## 4. Claude Code 에 이미 있는 기록 기능

새로 만들지 않고 기본 기능을 쓴다.

| 기능 | 남는 것 | 쓰임 | 한계 |
| --- | --- | --- | --- |
| 로컬 세션 기록 | `~/.claude/projects/<프로젝트>/<세션 ID>.jsonl` 에 세션 전체 | 본인이 다시 보기 | 그 맥에만 있다. 기본 30일 뒤 지워진다(`cleanupPeriodDays`). 암호화되지 않는다 — 명령이 출력한 비밀도 그대로 남는다 |
| OpenTelemetry 이벤트 | `claude_code.tool_result`(도구 · 성공 여부 · 걸린 시간), `claude_code.tool_decision`(허용 · 거절 · 누가 정했나: 설정 · Hook · 사람), `claude_code.user_prompt` 등. 모든 이벤트에 `session.id` · 사용자 신원 | **감사 기록**. 공식 문서가 Claude Code 활동의 감사 데이터 원천으로 이것을 든다 | 명령 내용은 `OTEL_LOG_TOOL_DETAILS=1` 일 때만 남는다(기본은 꺼짐). 켜면 명령에 섞인 비밀도 보낸 곳에 남는다 |
| Compliance API | 조직 단위 활동(로그인 · 설정 · 세션 등) | 보안 · 법무 팀의 조직 감사 | Enterprise 요금제. 명령 하나하나는 아니다 |

OpenTelemetry 를 고른 이유:

- `tool_decision` 의 `source` 가 `hook` · `config` · 사람 응답을 가르므로, **막힌 시도도 남는다**(3장 세 번째 빈틈).
- `tool_use_id` 가 Hook 이 받는 값과 같아서, 필요하면 Hook 의 기록과 이을 수 있다.
- 관리 설정(managed settings)의 `env` 로 켜면 저장소의 `.claude/settings.json` 은 보내는 곳을 바꾸지 못한다. Claude 가 저장소 설정을 고쳐 기록을 끄거나 돌리지 못한다.

## 5. 이 저장소에서 켤 때의 설계 (켜지 않았다)

```
사람의 맥 (관리 설정 env)
  CLAUDE_CODE_ENABLE_TELEMETRY=1
  OTEL_LOGS_EXPORTER=otlp
  OTEL_LOG_TOOL_DETAILS=1          # 명령 내용까지 — 비밀 가림이 먼저다
  OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=<수집처>   # 미정
        │ OTLP (이벤트)
        ▼
  수집처 (Collector) ── 가림 처리 ──▶ 로그 저장소 (Loki · SIEM)
                                         │
  CloudTrail (claude-code) ──────────────┤  시각 · 신원으로 잇는다 (6장)
  EKS 감사 로그 (claude-code) ───────────┘
```

정할 것 (미정):

- **수집처**: 지금 클러스터의 Collector(`otel-collector`)는 `otel-demo-dev` 의 신호를 받는다. 감사 기록을 같은 파이프라인 · 같은 Loki 에 섞을지, 따로 둘지.
- **보관 기간**: Loki 는 48시간이다(스펙 2장). 감사 기록으로는 짧다. CloudTrail 90일 · EKS 감사 로그 7일과 맞출 기간.
- **가림**: `OTEL_LOG_TOOL_DETAILS=1` 이면 명령 문자열이 그대로 간다. 수집처에서 토큰 · 이메일 · 카드번호 · 계정 ID 형태를 가린다(`.claude/hooks/incident-share-gate.py` 의 형태 목록, Collector 의 `redaction` 처리기).
- **켜는 자리**: 저장소 설정에서는 켤 수 없다(4장). 사람의 맥 관리 설정 또는 실행 환경 변수. Headless 실행 틀(`scripts/headless/run.sh`)도 같은 값을 줄지.

## 6. 세 기록을 잇는 절차 (사람이 한다)

조회 역할에는 CloudTrail · CloudWatch Logs 를 읽는 권한이 없다(`infra/cluster/claude-iam.tf`, 3-1 에서 필요한 것만 줬다). 아래는 사람의 권한으로 한다. Claude 에게 맡기려면 조회 역할에 `cloudtrail:LookupEvents` · `logs:FilterLogEvents`(이 로그 그룹)를 더하는 PR 이 먼저다(미정).

1. **시각 범위를 정한다.** KST 와 UTC 를 섞지 않는다(EKS 감사 로그 콘솔은 UTC).
2. **CloudTrail**: 사용자 이름 `claude-code`, 읽기 포함.
   ```
   aws cloudtrail lookup-events --region ap-northeast-2 \
     --lookup-attributes AttributeKey=Username,AttributeValue=claude-code \
     --start-time <시작> --end-time <끝> \
     --query 'Events[].[EventTime,EventName,EventSource]' --output table
   ```
   상세(JSON)의 `userIdentity.arn` 에서 역할(`claude-read` · `claude-plan`)을, `errorCode` 에서 결과를 본다.
3. **EKS 감사 로그**: 세션 이름으로 찾는다.
   ```
   aws logs filter-log-events --region ap-northeast-2 \
     --log-group-name /aws/eks/ai-devops-lab-dev/cluster \
     --log-stream-name-prefix kube-apiserver-audit \
     --filter-pattern '"claude-code"' --start-time <ms> --end-time <ms>
   ```
   `verb` · `objectRef.resource` · `objectRef.namespace` · `responseStatus.code` 를 본다.
4. **Claude Code 이벤트**(5장을 켠 뒤): 같은 시각의 `tool_result` · `tool_decision` 에서 `session.id` 와 `tool_parameters`(명령)를 본다.
5. **시각순으로 합친다.** 같은 시각에 Claude Code 이벤트가 있으면 Claude 가 한 것, CloudTrail 에만 있고 Claude Code 이벤트가 없으면 사람이 그 프로파일로 한 것이다.

## 7. 실무에서 쓰는 곳

| 쓰임 | 어떻게 |
| --- | --- |
| 사고 조사 — "이거 누가 했어?" | 6장 절차. 사람 · Claude · 세션 · 명령 · 결과를 가른다 |
| 이상 탐지 | 로그 저장소에 규칙: Claude 세션의 `aws iam` · `kubectl delete` 시도, 같은 세션의 거절이 몇 분 안에 여러 번 |
| 권한 규칙 다듬기 | `tool_decision` 의 거절 · 승인 빈도를 보고 정책표(`docs/security/approval-policy.md`)와 `.claude/settings.json` 을 고친다 |
| 감사 대응 | "AI 가 운영 환경에서 무엇을 했나" 를 기간별로 낸다 |
| 사용량 · 비용 | 같은 텔레메트리의 메트릭(세션 수 · 토큰 · 비용)을 팀별로 본다 |

## 8. 한계와 미정

- Claude Code 이벤트는 켜지 않았다(5장의 수집처 · 보관 · 가림 미정). 지금 Claude 의 행동은 CloudTrail · EKS 감사 로그의 역할 이름과 로컬 세션 기록으로만 가린다.
- 세션 이름 `claude-code` 는 그 프로파일을 쓴 사람의 호출에도 붙는다(3장). 사람이 Claude 용 프로파일을 직접 쓰지 않는 것은 절차다.
- 트레일이 없어 CloudTrail 은 90일 뒤 사라진다. 오래 보관할지는 미정(요구사항 "미정").
- 로컬 세션 기록은 사람의 맥에 평문으로 남는다. 보관 기간(`cleanupPeriodDays`)은 정하지 않았다.
- MFA 요구는 미정이다(`docs/security/agent-iam.md` 7장).

## 참고

- Claude Code — Monitoring (OpenTelemetry 이벤트 · 감사 · 관리 설정): https://code.claude.com/docs/en/monitoring-usage
- Claude Code — `.claude` 디렉터리 (세션 기록 · `cleanupPeriodDays`): https://code.claude.com/docs/en/claude-directory
- Compliance API: https://platform.claude.com/docs/en/manage-claude/compliance-api
- AWS CloudTrail — Event history: https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events-console.html
- Amazon EKS — control plane logs: https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html
