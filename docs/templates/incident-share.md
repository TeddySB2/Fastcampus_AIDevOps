# 템플릿: 장애 공유 (Slack 공지 + Jira 이슈)

> 근거: `docs/requirements/ticketing.md`(템플릿 · 민감 정보 · 중복 방지), `docs/requirements/lifecycle.md`(공지 형식 · 장애 기록).
> Slack 공지와 Jira 이슈는 **같은 사실 표 하나**에서 만든다. 표를 먼저 채우고, 두 문안은 표의 값만 옮긴다. 표에 없는 내용은 어느 쪽에도 쓰지 않는다.
> Jira 값(프로젝트 `OPS`, 이슈 유형 `Task`)은 2026-12-07 연결 뒤 `searchJiraIssuesUsingJql`(`project = OPS`) 과 `listJiraProjectIssueTypesMetadata`(`executeRead` 로 실행) 로 확인했다. `OPS` 의 이슈 유형은 Epic · Story · Task · Subtask 넷이고 장애 전용 유형은 없다.

## 0. 사실 표 (먼저 채운다)

| 항목 | 값 | 출처 |
| --- | --- | --- |
| 심각도 | `SEV?` — **IC 가 확정한 값만**. 확정 전이면 Jira 에 등록하지 않는다 | IC 진술(시각) |
| 상태 | 진행 중 · 완화됨 · 종료 | IC 진술 |
| 무엇이 안 되는가 | 사용자 기준 한 줄 | |
| 영향 | 사용자 기준 숫자 하나 + 시작 시각(KST) | 쿼리 원문 · 시간 범위(KST) · 데이터소스 |
| 알람 또는 증상 | 알람 이름(예: `OrderFailureRateHigh`). 알람이 없으면 짧은 증상 이름 | |
| 원인 | 확정된 것만. 확정 전에는 `확인 중` | 장애 기록의 근거 쿼리 번호 |
| 지금 하는 일 | 실행 중인 조치(누가 · 무엇) | |
| 다음 공지 시각 | KST | |
| IC | `@<IC>` | |
| 담당자 | IC 가 정한 사람. 정하지 않았으면 `미정` | IC 진술 |
| 장애 기록 | `docs/incidents/<YYYY-MM-DD>-<짧은 이름>.md` | |
| 증거 | 판단에 쓴 쿼리 원문 · 시간 범위(KST) · 데이터소스 · 결과값, trace_id | 장애 기록 "근거 쿼리" |
| 후속 작업 | 정해진 것만. 없으면 `없음` | |
| Jira 이슈 키 | 만든 뒤 채운다 (`OPS-<번호>`) | Jira 응답 |

- 추정 · 가정 · 원인 후보는 표에 넣지 않는다. 장애 기록의 보고에만 둔다.
- 값을 모르면 비워 두지 않고 `모름` · `미정` · `확인 중` 으로 쓴다.

## 1. Slack 공지 (`#ops-daily`, 매번 승인)

```
[SEV?][진행 중 | 완화됨 | 종료] <무엇이 안 되는가>
영향: <숫자 하나> (<쿼리 창>, <데이터소스>) · 시작 <HH:MM KST>
원인: <확정된 원인 | 확인 중>
지금 하는 일: <조치>
다음 공지: <HH:MM KST>
IC: @<IC> · Jira: <OPS-번호 | 등록 전> · 기록: docs/incidents/<파일>
```

- SEV1 · SEV2 선언 공지만 IC 를 멘션한다(`lifecycle.md`).
- 보낸 직후 보낸 그대로의 문안과 `message_ts` 를 장애 기록 "공지" 에 남긴다.

## 2. Jira 이슈 (프로젝트 `OPS`, 이슈 유형 `Task`)

요약

```
[SEV?] <알람 이름 또는 증상> <YYYY-MM-DD>
```

라벨 (세 개. Jira 라벨은 공백을 쓸 수 없고 대소문자를 가린다)

```
sev<1-4>
incident-<YYYY-MM-DD>
alert-<알람 이름>          # 알람이 없으면 symptom-<짧은 이름>
```

본문

```
## 영향
- 상태: <진행 중 | 완화됨 | 종료>
- <무엇이 안 되는가>
- <숫자 하나> · 시작 <YYYY-MM-DD HH:MM KST>

## 증거
- 쿼리: `<쿼리 원문>`
- 시간 범위: <시작 ~ 끝 KST> · 데이터소스: <Prometheus | Loki | Tempo>
- 결과: <값>
- trace_id: <trace_id>

## 원인
<확정된 원인 | 확인 중>

## 담당자
<IC 가 정한 사람 | 미정>   (IC: @<IC>)

## 후속 작업
- [ ] <작업>   (없으면 "없음")

## 장애 기록
docs/incidents/<YYYY-MM-DD>-<짧은 이름>.md
```

- 담당자는 본문에만 적는다. Jira 의 담당자 필드는 사람이 지정한다(`createJiraIssue` 의 `assignee` 를 쓰지 않는다).
- 상태 전환 · 우선순위(`priority`) · 상위 이슈(`parent`) · 스프린트(`assignToSprint`) · 링크는 넣지 않는다. 사람이 Jira 에서 한다.

## 3. 만들기 전: 중복 확인

같은 장애의 끝나지 않은 이슈를 먼저 찾는다.

```
project = OPS AND labels = "incident-<YYYY-MM-DD>" AND labels = "alert-<알람 이름>" AND statusCategory != Done
```

- 결과가 있으면 새로 만들지 않고 그 이슈에 **댓글**을 단다. 같은 장애는 갱신 · 종료까지 이슈 하나다.
- 댓글은 새로 다는 것만 한다. `addOrEditJiraIssueComment` 에 `commentId` 를 넣지 않는다(넣으면 기존 댓글을 고친다).
- 조회가 실패하면 "확인 필요" 로 보고하고 만들지 않는다(실패를 "없음" 으로 바꾸지 않는다).

갱신 댓글

```
[<진행 중 | 완화됨 | 종료>] <YYYY-MM-DD HH:MM KST>
- 바뀐 것: <사실>
- 영향: <숫자 하나> (<쿼리 창>, <데이터소스>)
- 지금 하는 일: <조치>
```

## 4. 보내기 전: 민감 정보 확인

Slack · Jira 어느 쪽에도 넣지 않는다.

- Secret 값, 토큰(Grafana `glsa_`, Slack `xox`, Atlassian `ATATT` 등)
- 이메일, 카드번호, 계정 ID

로그 · 트레이스에 이런 값이 보이면 인용하지 않고 `[민감 정보 제거]` 로 쓴다. 하나라도 걸리면 보내지 않는다.
