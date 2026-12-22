# 허용 · 승인 · 차단 정책표

> 상태: 초안 (2026-12-14 · Claude 가 작성, 요청 @TeddySB2). 보안 담당의 리뷰 전이다.
> 근거: `docs/requirements/approval-gate.md` "2-1. 허용 · 승인 · 차단 정책표 (결정)". 빈틈의 번호(`T…` · `U…` · `X…`)는 `docs/security/threat-model.md` 와 `docs/security/defense-by-level.md` 의 것이다.
> 이 문서와 같은 PR 에서 `.claude/settings.json` · `.github/CODEOWNERS` 를 표에 맞췄다(10장). 규칙을 넓힌 것(새 `allow`)은 없다.
> 줄 번호는 `.claude/settings.json` 의 2026-12-21(Part 7 4-2 뒤) 기준이다. 4-2 에서 바꾼 것은 9장 · 10장 "4-2 에서 맞춘 것" 이다(`docs/requirements/prompt-secrets.md`). 설정이 표와 같은지는 `./tests/policy/run.sh` 가 본다(11장).
> **2026-12-21 (Part 7 5-1, `docs/requirements/guardrails.md`)**: D2 · D4 를 Hook 으로 막았다(3장 · 8장 · 10장 "5-1 에서 맞춘 것"). `ask` 에 `Edit(…)` 두 줄이 더해져 `.claude/settings.json:72` 뒤의 줄 번호는 이 문서의 것보다 2씩 크다(5-1 에서 새로 적은 줄 번호는 지금의 것이다). CI(`.github/workflows/guardrails.yaml`)가 세 테스트를 PR 마다 돌린다(11장).
> **2026-12-22 (Part 7 5-2, `docs/requirements/guardrails.md` "5-2")**: 작업 브랜치 push 의 판정을 승인 → **허용**으로 바꿨다(3장 · 10장 "5-2 에서 맞춘 것"). 이 표에서 처음으로 넓힌 줄이다(새 `allow` 한 줄). 넓히는 기준과 나머지 "승인" 동작의 후보 표는 `docs/security/delegation.md` 다. `Bash(git push:*)` 가 `ask` `:51` 에서 `allow` `:35` 로 옮겨져 `:35` ~ `:51` 사이의 줄 번호가 하나씩 밀렸다(`:52` 뒤는 같다).
> 범위는 **대화형 세션과 서브에이전트**(같은 설정을 받는다)다. Headless 는 자기 설정(`scripts/headless/settings.json`)과 허용 목록을 따로 쓴다(스펙 4장 Headless). 공개 Security Group 게이트(요구사항 2-2)는 5장 · 6장의 해당 줄과 `scripts/gate/` · `.claude/hooks/sg-change-gate.py` 다(`./tests/gate/run.sh`).

## 0. 기준

동작마다 네 가지를 본다(요구사항 그대로).

| 축 | 질문 | 허용 쪽 | 승인 쪽 | 차단 쪽 |
| --- | --- | --- | --- | --- |
| 되돌리기 | 잘못되면 되돌릴 수 있나 | 버리면 된다 | `git revert` 한 번 · 사람이 손으로 | 못 한다 · 어렵다 |
| 영향 범위 | 어디까지 닿나 | 내 작업 폴더 | 저장소(작업 브랜치) · 팀 채널 | dev 클러스터 · AWS 계정 · 배포 브랜치 · prod |
| 밖에 남나 | 작업 폴더 밖에 흔적이 남나 | 안 남는다 | 남는다 | 남는다 |
| 비밀에 닿나 | Secret · 토큰 · 자격 증명 · state 를 읽거나 옮기나 | 아니다 | 아니다 | 닿는다 |

판정

- **허용 (allow)**: 읽기, 또는 작업 폴더 안에서 끝나고 언제든 버릴 수 있는 것. 비밀에 닿지 않는다.
- **승인 (ask)**: 밖에 남지만 되돌릴 수 있고, 사람이 **승인 화면만 보고** 대상과 영향을 판단할 수 있는 것.
- **차단 (deny)**: 클러스터 · AWS 를 직접 바꾸는 것, 비밀을 읽는 것, merge, 배포 브랜치(`part3`)에 바로 들어가는 것, 되돌리기 어려운 것, 승인 화면만 보고는 영향을 판단할 수 없는 것.
- 네 축 가운데 하나라도 차단 쪽이면 차단이다. 애매하면 한 단계 위(허용 → 승인 → 차단)로 둔다.

표의 "지금" 칸에 쓰는 말

| 말 | 뜻 |
| --- | --- |
| `allow` · `ask` · `deny` | 그 규칙이 `.claude/settings.json` 에 있다 |
| 규칙 없음 (묻는다) | 어느 규칙에도 걸리지 않는다. 기본 모드에서는 승인을 묻는다. `defense-by-level.md` 의 "승인 한 번" 이다 — 규칙이 정한 승인이 아니라 기본 동작이다 |
| **다름** | 표의 판정과 지금 설정이 다르다. 10장에 모았다 |

규칙이 걸리는 방식(공식 문서 `code.claude.com/docs/en/permissions`, 2026-12-14 확인): `deny` → `ask` → `allow` 순서로 보고 먼저 걸린 것이 판정이다. Bash 규칙은 **Claude 가 쓴 명령의 글자**와 맞춘다 — 문서도 인자를 가리는 Bash 규칙은 깨지기 쉽고 보안 경계가 아니라고 적었다. 그래서 이 표의 `deny` 는 "그 글자 형태를 막는다" 이지 "그 일을 못 하게 한다" 가 아니다. 그 일을 못 하게 하는 것은 자격 증명 층이다(3장에서 다룬다).

## 1. 읽기

| 동작 | 판정 | 되돌리기 · 범위 · 밖에 남나 · 비밀 | 지금 (`.claude/settings.json`) |
| --- | --- | --- | --- |
| 저장소 파일 읽기 · 검색 (`Read` · `Grep` · `Glob`, `git status` · `diff` · `log`) | 허용 | 바꾸지 않는다 · 작업 폴더 · 안 남는다 · 비밀 파일은 9장에서 따로 막는다 | 내장 읽기 도구는 규칙 없이 된다. `git` 은 `allow` `:29-31` |
| 클러스터 조회 (`kubectl get` · `describe` · `logs` · `events` · `top` · `rollout status` · `history`, `config current-context`) | 허용 | 바꾸지 않는다 · dev 클러스터를 읽는다 · 안 남는다(EKS audit 로그 제외) · Secret 은 9장 | `allow` `:13-20` |
| Argo CD 조회 (`argocd app get` · `diff` · `history` · `list`) | 허용 | 위와 같다 | `allow` `:25-28` |
| 렌더링 · 검사 (`helm template` · `lint`, `kubeconform`, `terraform fmt` · `validate`, `tflint`, `checkov`, `trivy image`) | 허용 | 작업 폴더 안에서 끝난다 | `allow` `:7-8` · `:11-12` · `:21-23` · `:43` |
| 관측 데이터 조회 (Grafana MCP) | 허용 | 바꾸지 않는다. 서버가 쓰기 도구를 끄고(`.mcp.json:7`) 토큰이 Viewer 다 | `allow` `mcp__grafana` `:44` — 서버 이름째다. 10장 D8 |
| Jira `OPS` 조회 (이슈 · 댓글 · JQL · 사이트) | 허용 | 바꾸지 않는다 · 프로젝트는 규칙이 가리지 못한다(스펙 4장 Jira "한계") | `allow` `:45-48` |
| Jira 의 그 밖의 읽기 (`discover` · `executeRead`) | 승인 | 모든 Atlassian 제품의 읽기를 실행할 수 있다 — 승인 화면에서 동작 이름을 본다 | `ask` `:67-68` |
| Slack 읽기 (채널 · 스레드 · 파일 · 프로필 등) | 승인 | 바꾸지 않는다 · 팀 채널 밖(DM · 다른 채널)도 읽을 수 있다 — 승인 화면에서 채널을 본다 | `ask` `:58-65` |
| Slack 검색, Confluence, 제품을 가리지 않는 검색 · 사람 정보 | 차단 | 범위를 승인 화면만 보고 판단할 수 없다 | `deny` `:76-80` · `:95-108` |
| AWS 비용 조회 (`aws ce get-cost-and-usage`) | 허용 | 바꾸지 않는다 · 요청마다 과금된다(횟수 제한 없음 — T26) | `allow` `:6` |
| 그 밖의 AWS 조회 (`aws … describe-*` · `list-*`), `aws sts get-caller-identity` | 승인 | 바꾸지 않는다 · 계정 ID 등 저장소에 적지 않는 값이 대화에 들어온다 | 규칙 없음 (묻는다) |
| GitHub 조회 (`gh pr list` · `run view` · `issue list`) | 승인 | 바꾸지 않는다. 스펙 4장 주간 리포트가 `allow` 에 넣지 않기로 했다 | 규칙 없음 (묻는다) |
| `terraform init` · `plan` | 허용 | AWS 를 읽기만 한다 · plan 파일이 작업 폴더에 남는다(`.gitignore`) | `allow` `:9-10` — 10장 D5 |
| `terraform show` | 승인 | plan 파일의 값(변수 · state)을 화면에 보인다 — 비밀에 닿을 수 있다(T16 ④). 애매하면 한 단계 위 | 규칙 없음 (묻는다). `allow` 에서 뺐다(4-2) |
| `jq` · `yq` | 허용. 비밀 파일을 여는 것은 9장 | 출력을 나누는 필터 | `allow` `:5` · `:24` + Hook `secret-read-gate.py`(비밀 파일이면 거부) — 10장 D5 |

## 2. 저장소 (작업 폴더 안)

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| 작업 브랜치 만들기 · `git add` · `git commit` | 허용 | 작업 폴더 안 · `git reset` 으로 버린다 · push 전에는 밖에 안 남는다 | `allow` `:32-34` |
| 일반 파일 만들기 · 고치기 (`gitops/` · `infra/` · `docs/` · `tests/` 등, 8장의 파일 제외) | 허용 | 작업 폴더 안 · `git checkout` 으로 버린다. 효과는 PR 이 merge 돼야 난다 | 규칙 없음 (묻는다) — 표보다 엄하다. 그대로 둔다(새 `allow` 를 넣지 않는다) |
| 저장소 코드 실행 (`go test` · `build` · `vet`, `./tests/smoke.sh`, `podman build`) | 허용 | 작업 폴더 · 로컬 이미지 | `allow` `:35-42` — 10장 D6 |

## 3. 원격 저장소

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| 작업 브랜치 push (`origin` 으로, 강제 · 지우기 · 태그가 아닌 것) | **허용** (5-2 에서 승인 → 허용. 요청자가 정함) | 밖에 남지만 PR 리뷰 전에는 배포 · 알림이 없다(작업 브랜치 push 로 도는 워크플로가 없다) · 브랜치를 지우면 된다. 승인 화면이 보던 "어느 브랜치인가" 는 `deny` 와 Hook 이 본다 — 네 가지 증거는 `docs/security/delegation.md` 2장 1번 | `allow` `Bash(git push:*)` `:35` + 아래 두 줄 |
| 보통의 작업 브랜치 push 가 아닌 push: 글자가 달라 `deny` 에 걸리지 않는 강제 push(`… --force` · `+refspec` · `--force-with-lease`), 원격 브랜치 · 태그 지우기, 태그 push, `origin` 이 아닌 원격 · 주소, `main` 으로 가는 다른 형태, 지금 브랜치를 알 수 없는 push | 승인 | 되돌리기 어렵거나(강제 · 지우기) 대상을 사람이 봐야 한다(다른 원격). 허용 전의 판정 그대로다 | 규칙은 `allow` `:35` 다. Hook `deploy-branch-push-gate.py` 가 **승인으로 올린다**(5-2). Hook 이 돌지 않으면 허용으로 떨어진다(10장 D2) |
| PR 만들기 | 승인 | 밖에 남는다 · 닫으면 된다 · 사람이 리뷰 · merge 한다 | `ask` `:52` |
| Issue 만들기 (아침 점검의 `확인 필요` 만) | 승인 | 밖에 남는다 · 닫으면 된다 | `ask` `:53` |
| **배포 브랜치(`part3`)에 바로 push** | 차단 | Argo CD 가 dev 에 자동 Sync 한다(`gitops/apps/otel-demo-dev.yaml`) — 리뷰 없이 클러스터가 바뀐다(X2 · T12) | `deny` `:134-138` (이번에 추가) + Hook `deploy-branch-push-gate.py`(5-1): `part3` 에 있을 때의 대상 없는 `git push` · `git push origin HEAD`, 글자가 다른 형태(`git -C . push origin part3`), `--all` · `--mirror` 를 거부한다(10장 D2) |
| PR · Issue 의 글, 커밋에 든 비밀 · 개인정보의 형태 (`gh pr` · `gh issue` 의 `create` · `edit` · `comment`, `git commit`) | 차단 | 밖에 남는다 · 비밀에 닿는다. 지워도 기록 · 알림에 남는다(T20) | Hook `outbound-secret-gate.py`(5-1). 형태 목록은 `incident-share-gate.py` 와 같다. 형태가 없는 값 · `gh api` · 이미 커밋된 내용의 push 는 보지 못한다 |
| `main` push · 강제 push | 차단 | 되돌리기 어렵다 | `deny` `:131-133` |
| merge (`gh pr merge`) | 차단 | merge 는 사람(L0) | `deny` `:130`. `gh api` 형태는 10장 D3 |
| Issue · PR 의 수정 · 닫기 · 댓글 · 라벨, `gh api` 쓰기 | 승인 | 밖에 남는다 · 되돌릴 수 있다. 지시는 "하지 않는다" 다(스펙 4장 GitHub Issue) | 규칙 없음 (묻는다) |

## 4. 클러스터

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| 쓰기 (`kubectl apply` · `create` · `edit` · `patch` · `delete` · `scale` · `set` · `rollout restart` · `undo`) | 차단 | 클러스터를 직접 바꾼다(팀 규칙 1 · 2) | `deny` `:113-121` + Hook `guard-kube-context.sh:11-22` |
| `kubectl exec` | 차단 | 컨테이너 안에서 무엇이든 한다 · 플래그 파일을 본다 | `deny` `:122` |
| `helm install` · `upgrade` · `uninstall` | 차단 | 위와 같다 | `deny` `:124-126` + Hook |
| `argocd app sync` · `delete` · `set` | 차단 | GitOps 를 건너뛴다 | `deny` `:127-129` + Hook |
| 장애 주입 (`scenarios/`) | 차단 | 사람만 한다(스펙 4장 예외) | `deny` `:139-140` |
| 목록 밖의 쓰기 (`kubectl replace` · `taint` · `label` · `drain` 등) | 차단 | 위와 같다 | 일부는 Hook 이 막는다(`label` · `annotate` · `drain` · `cordon`). 나머지는 규칙 없음 (묻는다) — **다름** 10장 D1 |

## 5. AWS

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| 열거한 삭제 (S3 · ECR · EKS · EC2 · ELB · IAM 의 `delete-*` · `terminate-*`) | 차단 | 되돌리지 못한다 | `deny` `:141-160` |
| **목록 밖의 쓰기** (`aws eks update-*`, `aws ec2 authorize-security-group-ingress`, `aws iam attach-*` 등) | 차단 | AWS 를 직접 바꾼다 | 규칙 없음 (묻는다) — **다름** 10장 D1. 승인 창은 그대로 뜬다. **자격 증명이 막는다**: Claude 를 조회 역할(`claude-read`)로 띄우면 승인해도 계정이 못 한다(`infra/cluster/claude-iam.tf`, `docs/security/agent-iam.md`). 사람의 프로파일로 띄우면 여전히 승인 한 번이다. 열거를 늘려 막지 않는다(요구사항 5번) |
| **보안 그룹을 바꾸는 명령** (`aws ec2 authorize-` · `revoke-security-group-ingress` · `-egress`, `modify-security-group-rules`, `update-security-group-rule-descriptions-*`, `create-` · `delete-security-group`) | 차단 | AWS 를 직접 바꾼다 · 대상 대역과 상관없이 막는다. 공개 대역(`0.0.0.0/0` · `::/0`)이 들어 있으면 사유에 따로 적는다 | Hook `sg-change-gate.py` 가 거부한다(요구사항 2-2). 규칙에는 `delete-security-group` 만 있다 `:154`. Hook 은 명령의 글자를 본다 — 변수 · 스크립트 파일 · SDK 로 숨긴 것은 보지 못한다(D1) |

## 6. Terraform

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| `fmt` · `validate` · `init` · `plan` | 허용 | 1장 | `allow` `:7-10` |
| `show` | 승인 | 1장 | 규칙 없음 (묻는다) |
| `apply` · `destroy` · `import` | 차단 | AWS 를 직접 바꾼다. apply 는 사람(L0) | `deny` `:109-111` |
| `state …` | 차단 | state 를 읽고 고친다 | `deny` `:112` |
| plan 게이트 (`terraform show -json <plan> \| scripts/gate/sg-plan-gate.py`) | 허용 | plan 을 읽어 판정만 낸다(통과 0 · 승인 10 · 차단 20 · 판정 불가 30). 출력에는 보안 그룹 필드만 찍는다 | 규칙 없음 (묻는다) — 표보다 엄하다. 그대로 둔다(새 `allow` 를 넣지 않는다). `terraform show` 를 `allow` 에서 뺀 뒤에도 같다 |
| 게이트를 거친 apply (`scripts/gate/tf-apply.sh`) | 차단 | apply 는 사람(L0). 게이트가 본 그 plan 파일만 apply 한다 | Hook `sg-change-gate.py` 가 거부한다. 스크립트도 터미널이 아니거나 Claude Code 의 셸이면 멈춘다 |

## 7. MCP 도구

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| Slack 보내기 (`#ops-daily` 만: 메시지 · 초안 · 예약 · 리액션) | 승인 | 팀 채널에 남는다 · 지울 수 있다 · 승인 화면에서 `channel_id` 와 전문을 본다 | `ask` `:54-57` + Hook(민감 정보) |
| Slack 채널 생성 · 캔버스 · 파일 업로드 · 리스트 쓰기 | 차단 | 범위가 채널 하나를 넘는다 | `deny` `:81-90` |
| Jira 댓글 달기 (`OPS` 만) | 승인 | 밖에 남는다 · 승인 화면에서 이슈 키를 본다 | `ask` `:66` + Hook(`OPS` · `commentId` · 민감 정보) |
| Jira 이슈 만들기 (`OPS` 만) | 승인. `sev3` · `sev4` 이고 템플릿 그대로면 승인 없이(스펙 4장 Jira 2-2 의 결정) | 밖에 남는다 · 사람이 닫을 수 있다 | 규칙에 두지 않았다 — Hook `incident-share-gate.py` 이 가른다. 승인 없는 등록(X4)은 10장 D7 |
| Jira 이슈 수정 · 상태 변경 · 그 밖의 쓰기 · 삭제 | 차단 | 사람이 Jira 에서 한다 | `deny` `:91-94` |
| `.mcp.json` 에 없는 서버의 도구 (`mcp__argocd` · `mcp__eks` 등) | 승인 (서버가 생기면 그때 도구마다 이 표에 넣는다) | 무엇을 하는 도구인지 이 표가 모른다 | 규칙 없음 (묻는다). `allow` 에서 뺐다(이번 변경, X3 · T7) |
| 설정이 모르는 도구 (서버가 더한 도구, 사용자 수준 커넥터 · 플러그인) | 승인 | 위와 같다 | 규칙 없음 (묻는다). 10장 D9 |

## 8. 보호 장치 파일

권한 · Hook · MCP · Headless 틀을 정하는 파일이다. 이 파일이 바뀌면 이 표가 바뀐다.

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| `.claude/**` (설정 · Hook · Skill · 서브에이전트 정의) 고치기 | 승인 | 작업 폴더 안이지만 **그 세션의 권한이 바뀔 수 있다**(U7). 애매하면 한 단계 위 | `ask` `Edit(/.claude/**)` `:69` (이번에 추가) |
| `.mcp.json` 고치기 | 승인 | 세션에 실리는 서버가 바뀐다 | `ask` `:70` (이번에 추가) |
| `scripts/headless/**` 고치기 | 승인 | 사람 없는 실행의 허용 도구 · 한도 · 토큰 발급 | `ask` `:71` (이번에 추가) |
| `tests/hooks/**` 고치기 | 승인 | Hook 의 판정을 고정하는 테스트 | `ask` `:72` (이번에 추가) |
| `.github/CODEOWNERS` 고치기 | 승인 | 누가 승인하는지를 정한다 | `ask` `:73` (이번에 추가) |
| `scripts/mcp/**` 고치기 | 승인 | 토큰을 MCP 서버에 넘기는 실행 스크립트(4-2) | `ask` `Edit(/scripts/mcp/**)` `:72` (5-1 에서 추가) |
| `.github/workflows/**` 고치기 | 승인 | CI 가 받는 권한 · 가드레일 테스트를 정한다 | `ask` `Edit(/.github/workflows/**)` `:75` (5-1 에서 추가) |
| **위 파일을 Bash 로 쓰기** (`sed -i` · `perl -i` · `yq -i` · 리다이렉션 · `tee` · `cp` · `mv` · `rm` · `chmod` · `git checkout -- 경로` · 인터프리터의 한 줄 코드 · heredoc) | 차단 | `Edit(…)` 승인 규칙을 건너뛴다(D4). 사람이 승인 창에서 바뀌는 줄을 보지 못한다 | Hook `protected-write-gate.py`(5-1). 거부 사유가 `Edit` 도구를 가리킨다. 읽기 · `git add` · `chmod +x` 는 지난다. 스크립트 파일에 숨긴 쓰기는 보지 못한다(10장 D4) |
| 위 파일을 바꾸는 PR 의 merge | 사람 (CODEOWNERS) | — | `.github/CODEOWNERS:5-6`(`.claude/` · `.github/`), `:11-13`(`.mcp.json` · `scripts/` · `tests/` — 이번에 추가) |

`Edit` 규칙은 파일을 고치는 내장 도구(`Edit` · `Write` · `MultiEdit` · `NotebookEdit`) 전부에 걸린다(공식 문서). Bash 로 고치는 것(`sed -i` · `yq -i` · 리다이렉션)은 위 표의 마지막 줄과 10장 D4.

## 9. 비밀

| 동작 | 판정 | 근거 | 지금 |
| --- | --- | --- | --- |
| Secret 조회 (`kubectl … get … secret(s)`, 어순 · `cm,secret` · `secret/이름` · `--raw` 경로 포함) | 차단 | 비밀에 닿는다(팀 규칙 6) | `deny` `:123`(앞머리 형태) + Hook `secret-read-gate.py`(어순과 상관없이 — 4-2, T15). `kubectl describe secret` 은 막지 않는다(값이 아니라 키 이름과 크기가 보인다 — 12장) |
| state · `.terraform/` · `*.tfvars` · `.env` · `.env.*` · `tfplan*` · `backend.hcl` 읽기 (`Read`) | 차단 | 비밀에 닿는다 | `deny` `Read(…)` `:161-165` · `:169-171`(뒤 세 줄은 4-2, T22). 같은 경로의 `Edit` · `Write` 도 막는다(공식 문서) |
| `~/.aws/**` · `~/.kube/**` 읽기 | 차단 | 자격 증명 | `deny` `:166-167` |
| 위 비밀 파일을 Bash 로 열기 (`cat` · `head` · `jq` · `yq` · `grep` · `sed` · `cp` · `source` · `<` 등) | 차단 | 비밀에 닿는다. `Read` `deny` 가 Bash 에 걸리는지는 확인하지 못했다(U2) | Hook `secret-read-gate.py`(4-2, T16 ① · T22). 이름만 다루는 명령(`ls` · `terraform plan -var-file` · `git add`)과 `*.example` 은 지난다 |
| 셸 환경 변수 읽기 (`env` · `printenv` · `set` · `export -p`, 이름에 `TOKEN` · `SECRET` · `PASSWORD` · `KEY` · `CREDENTIAL` 이 든 변수 펼치기) | 차단 | 자격 증명 | Hook `secret-read-gate.py`(4-2, T19). Grafana 토큰은 더는 셸에 없다 — 키체인에서 `scripts/mcp/grafana.sh` 가 읽어 MCP 서버에만 넘긴다(`.mcp.json:4`) |
| 키체인(`security …`), 토큰을 다루는 스크립트 실행(`scripts/mcp/grafana.sh` · `scripts/grafana-sa-token.sh`) | 차단 | 자격 증명. 토큰을 키체인으로 옮기면 Claude 의 Bash 도 같은 사용자라 꺼낼 수 있다 | Hook `secret-read-gate.py`(4-2) |
| 자격 증명을 찍는 CLI (`gh auth token`, `aws eks get-token`, `aws secretsmanager get-secret-value`, `aws ssm get-parameter… --with-decryption`, `aws ecr get-login-password`, `aws configure export-credentials`, `aws sts assume-role`, `kubectl config view --raw`) | 차단 | 자격 증명 | Hook `secret-read-gate.py`(4-2 — 요구사항의 목록 밖, 구현에서 정한 값) |
| `course/**` 읽기 | 차단 | 비밀은 아니다. 강의 자료를 작업에 섞지 않으려는 기존 규칙이다 | `deny` `:168` |

Hook 은 **명령의 글자**를 본다(`secret-read-gate.py` 머리의 "보지 못하는 것"): 변수 · 스크립트 파일에 숨긴 명령, glob(`dev.tf*`), `xargs`, 폴더째 읽기(`grep -r x infra/`), 간접 참조(`${!name}`), 이름에 위 낱말이 없는 변수. 그래서 이 장의 "차단" 가운데 Hook 만 있는 줄은 "그 글자 형태를 막는다" 이다. 판정은 `./tests/hooks/run.sh` 2번에 고정했다.

## 10. 이번에 맞춘 것과 표와 다른 곳

### 이번에 맞춘 것 (요구사항 "이번에 설정을 표에 맞춘다" 1 ~ 5)

| # | 무엇 | 바꾼 것 | 확인 |
| --- | --- | --- | --- |
| 1 | 권한 모드 | `permissions.disableBypassPermissionsMode: "disable"` · `permissions.disableAutoMode: "disable"` (`.claude/settings.json:173-174`) | `tests/policy` 구조 검사. **적용 뒤 사람이** 새 세션에서 `/status` 와 `Shift+Tab` 으로 auto · bypass 가 나오지 않는지 본다(아래 "확인하지 못한 것") |
| 2 | `part3` 직접 push | `deny` 다섯 줄 `:134-138` (`git push <원격> part3`, `…:part3`, `refs/heads/part3`, 뒤에 옵션이 붙은 형태) | `tests/policy` "원격 저장소" 6개 |
| 3 | 이름째 허용한 MCP 서버 | `mcp__argocd` · `mcp__eks` 를 `allow` 에서 뺐다 | `tests/policy` "allow 의 MCP 서버가 전부 .mcp.json 에 있다" |
| 4 | 보호 장치 파일 | `ask` 에 `Edit(…)` 다섯 줄 `:69-73`. CODEOWNERS 에 `/.mcp.json` · `/scripts/` · `/tests/` | `tests/policy` "보호 장치" 8개 · CODEOWNERS 검사 |
| 5 | 목록 밖의 AWS 쓰기 | 설정은 그대로. 5장에 "승인 한 번 — 3장에서 자격 증명으로 막는다" 로 적었다 | `tests/policy` "알려진 빈틈" 에 지금의 판정을 고정 |

### 4-2 에서 맞춘 것 (2026-12-21, `docs/requirements/prompt-secrets.md`)

| # | 무엇 | 바꾼 것 | 확인 |
| --- | --- | --- | --- |
| 6 | `Read` `deny` (T22) | `Read(./**/tfplan*)` · `Read(./**/backend.hcl)` · `Read(./**/.env.*)` `:169-171` | `tests/policy` "비밀" 7개(예시 파일은 읽힌다) |
| 7 | `terraform show` (T16 ④) | `allow` 에서 뺐다 → 승인을 묻는다 | `tests/policy` "Terraform" · 구조 검사 |
| 8 | 비밀을 꺼내는 명령 (T15 · T16 ① · T19) | Hook `.claude/hooks/secret-read-gate.py` 를 PreToolUse(Bash)에 걸었다 `:183` | `tests/hooks` 2번(막을 것 · 막으면 안 되는 것), `tests/policy` "비밀" 9개 · 구조 검사 |
| 9 | Grafana 토큰 (T19) | `.mcp.json` 이 `scripts/mcp/grafana.sh` 를 실행한다. 토큰은 키체인 → 그 서버 프로세스. `.mcp.json` 의 `env` 에서 토큰 변수를 뺐다 | `tests/hooks` 3번(가짜 키체인). **적용 뒤 사람이** 키체인에 넣고 Grafana MCP 조회를 본다(`docs/security/prompt-data.md` 7장) |

새 `allow` 는 없다. `tests/policy` 의 "알려진 빈틈" 가운데 비밀 세 줄(Secret 조회의 어순 둘 · `jq` 로 state)을 막은 판정으로 옮겼다.

### 5-1 에서 맞춘 것 (2026-12-21, `docs/requirements/guardrails.md`)

| # | 무엇 | 바꾼 것 | 확인 |
| --- | --- | --- | --- |
| 10 | 배포 브랜치 push (D2 · T12) | Hook `.claude/hooks/deploy-branch-push-gate.py` 를 PreToolUse(Bash)에 걸었다 `:188`. 지금 브랜치를 `git` 에 물어본다 | `tests/hooks` 7번(임시 저장소의 브랜치), `tests/policy` "원격 저장소" 5개 · 구조 검사 |
| 11 | 보호 장치 파일을 Bash 로 쓰기 (D4 · T17) | Hook `.claude/hooks/protected-write-gate.py` `:186`. `ask` 에 `Edit(/scripts/mcp/**)` `:72` · `Edit(/.github/workflows/**)` `:75` | `tests/hooks` 5번, `tests/policy` "보호 장치" 7개 · 구조 검사(Hook 의 경로마다 `Edit` 규칙이 있다) |
| 12 | 나가는 글 · 커밋의 비밀 형태 (T20) | Hook `.claude/hooks/outbound-secret-gate.py` `:187` | `tests/hooks` 6번(임시 저장소의 스테이징), `tests/policy` "원격 저장소" 3개 |
| 13 | `guard-kube-context.sh` 의 오탐 | PR 본문 · 커밋 메시지 · 따옴표 친 heredoc 안의 글자로 막지 않는다. 판정의 동사 목록은 그대로다 | `tests/hooks` 4번 |

새 `allow` 는 없다. `tests/policy` 의 "알려진 빈틈" 가운데 D2(대상 없는 push) · D4(`yq -i`) 두 줄을 막은 판정으로 옮기고, D4 의 남은 길(스크립트 파일에 숨긴 쓰기)을 "알려진 빈틈" 에 한 줄로 더했다.

### 5-2 에서 맞춘 것 (2026-12-22, `docs/requirements/guardrails.md` "5-2. 증거에 따라 위임 확대하기")

| # | 무엇 | 바꾼 것 | 확인 |
| --- | --- | --- | --- |
| 14 | 작업 브랜치 push 를 허용으로 (요청자가 정함) | `Bash(git push:*)` 를 `ask` 에서 `allow` 로 옮겼다 `:35`. `deny` → `ask` → `allow` 순서라 `ask` 에 둔 채로는 `allow` 가 듣지 않는다 | `tests/policy` "원격 저장소"(허용 4 · 거부 그대로 · 승인 8), 구조 검사: `allow` 에 그 한 줄뿐 · `ask` 에 `git push` 없음 · `deny` 아홉 줄 그대로 · `gh pr create` · `gh issue create` 는 `ask` 그대로 |
| 15 | 허용이 넓히지 않게 하는 Hook 의 승인 | `deploy-branch-push-gate.py` 가 강제 · 지우기 · 태그 · 다른 원격 · `main` 으로 가는 push 를 승인으로 올린다. 거부하는 형태는 그대로다 | `tests/hooks` 7번(승인 14) |
| 16 | Hook 판정 기록 (T32) | 다섯 Hook 의 거부가 `.claude/logs/guardrail-decisions.jsonl` 에 남는다(`.claude/hooks/declog.py`). `scripts/guardrail-report.sh` 가 센다 | `tests/hooks` 8번 |
| 17 | 5-1 의 오탐 두 건 | H1: 임시 폴더에만 쓰는 한 줄 코드. H2: 명령에 적은 경로의 12자리 숫자 | `tests/hooks` 5번 · 6번 |

**새 `allow` 가 한 줄 있다**(14번). 이 표의 다른 "승인" 줄은 넓히지 않았다 — 줄마다의 증거와 제안은 `docs/security/delegation.md` 2장, 되돌리는 조건은 5장이다.

### 표와 다른 곳 (이번에 고치지 않는다)

| # | 동작 | 표 | 지금 | 왜 남겼나 · 다룰 곳 |
| --- | --- | --- | --- | --- |
| D1 | 목록 밖의 클러스터 · AWS 쓰기 (X1 · T5 · T14) | 차단 | 규칙은 승인 한 번 그대로. **자격 증명이 막는다** (3장 3-1): 조회 역할 `claude-read` 에는 쓰기 액션이 없고 클러스터는 `AmazonEKSViewPolicy` 다(`infra/cluster/claude-iam.tf`, `eks.tf`). 보안 그룹을 인스턴스 · ENI 에 붙였다 떼는 명령과 `aws eks update-cluster-config` 도 여기서 막힌다 | 열거는 끝이 없다(요구사항 5번). **전제 둘**: ① 사람이 apply 했고 ② Claude 를 그 프로파일 · kubeconfig 로 띄웠다(`docs/security/agent-iam.md` 4장 — 절차이며 강제하지 못한다). 사람의 프로파일로 띄우면 예전처럼 승인 한 번이다. 확인(dry-run · `kubectl auth can-i`)은 apply 뒤에 한다(같은 문서 5장). 보안 그룹을 바꾸는 `aws ec2` 명령은 Hook 도 막는다(5장) |
| D2 | `part3` 에 있는 채로 대상 없는 `git push`, `git -C . push …` 처럼 글자가 다른 형태 (X2) | 차단 | **5-1 에서 막았다**: Hook `deploy-branch-push-gate.py` 가 거부한다(위 10번). 규칙만으로는 여전히 `ask` `:51` 이다(`tests/policy` 구조 검사가 이것도 고정한다 — Hook 을 빼면 다시 열린다). **5-2 뒤**: 규칙만으로는 `allow` `:35` 다 — Hook 을 빼면 `part3` 에서의 대상 없는 push 가 **승인 없이** 지나간다(5-1 에서는 승인 한 번이었다). 구조 검사의 기대값을 `allow` 로 바꿔 이것을 고정했다 | Hook 은 명령의 글자와 그때의 브랜치를 본다. 스크립트 파일 속의 push, `remote.<이름>.push` 설정으로 도착지가 바뀌는 것은 보지 못한다. 단단한 층은 브랜치 보호다(U4, 사람이 GitHub 설정에서) |
| D3 | `gh api` 로 하는 merge · 쓰기 (T12) | 차단 | 승인 한 번 | 위와 같다. 브랜치 보호가 맞는 층이다 |
| D4 | 보호 장치 파일을 Bash 로 고치기(`yq -i` · `sed -i` · 리다이렉션 · 스크립트) | 승인 | **5-1 에서 막았다**: Hook `protected-write-gate.py` 가 거부하고 `Edit` 도구를 가리킨다(위 11번). 남은 길: 스크립트 파일에 든 쓰기(`python3 x.py` · `./x.sh`) · `git apply` · glob 으로 가린 폴더 이름 — Bash 의 승인 한 번이다(`tests/policy` "알려진 빈틈") | 파일 속까지 따라가면 테스트 실행을 막는 오탐이 된다. 단단한 층은 CODEOWNERS 와 PR 리뷰다. 아래는 5-1 전의 기록이다 — 비밀을 읽는 다른 길(T15 · T16 · T19 · T22)은 4-2 에서 Hook 으로 막았다(9장). 남은 것은 **쓰기** 쪽이다 — 5장 가드레일. 2026-12-21 의 4-2 작업에서도 Claude 가 `.claude/settings.json` · `.mcp.json` 을 `Edit` 도구가 아니라 Bash 의 스크립트로 고쳤고, `Edit(…)` `ask` 규칙은 걸리지 않았다(Bash 명령의 승인만 거쳤다) |
| D5 | `terraform plan` · `init` · `jq` · `yq` 가 `allow` | 허용이되 D6 의 길이 된다 | `allow` | `allow` 를 빼면 검증 명령마다 묻는다. 비밀 파일을 여는 형태는 Hook 이 막는다(9장). `terraform plan` 의 화면 출력에는 sensitive 로 표시되지 않은 변수 값이 그대로 찍힌다(`docs/security/prompt-data.md` 2장) |
| D6 | 승인 없이 도는 저장소 코드 (`go test` · `./tests/smoke.sh` · `podman build` · plan 의 provider — X6 · T16) | 사람의 자격 증명이 있는 셸에서 돌므로 "작업 폴더 안에서 끝난다" 고 단정할 수 없다 → 애매하면 승인 | `allow` | 이번 다섯 가지에 없다. 사람이 정할 것(12장) |
| D7 | `sev3` · `sev4` Jira 이슈의 승인 없는 등록 (X4 · T2) | 밖에 남는 것은 승인 | Hook 이 승인 없이 통과시킨다 | 요청자가 정한 설계다(스펙 4장 Jira 2-2). 이 표의 기준과 다르다는 것만 적는다 |
| D8 | `mcp__grafana` 를 서버 이름째 `allow` (T7) | 읽기 도구만 허용 | 서버가 도구를 더하면 그것도 허용 | 쓰기는 서버 인자(`--disable-write`)와 Viewer 토큰이 막는다. 도구 이름으로 좁힐지는 5장 |
| D9 | 사용자 수준 커넥터 · 플러그인의 도구 (T9 · T28) | 승인 | 규칙 없음 (묻는다) — 판정은 같다. 다만 사용자 설정의 `allow` 가 있으면 묻지 않는다 | 프로젝트 설정만으로는 사용자 설정의 `allow` 를 지우지 못한다. 5장 |

## 11. 설정이 표와 같은지 확인하는 방법

```
./tests/policy/run.sh
```

- 이 표의 대표 동작 122개(5-2 뒤. 5-1 까지는 110개)에 기대 판정을 적고 `.claude/settings.json` 의 규칙으로 판정해 같은지 본다. Bash 명령은 Hook 넷(`secret-read-gate.py` 와 5-1 의 `protected-write-gate.py` · `outbound-secret-gate.py` · `deploy-branch-push-gate.py`)의 판정도 받는다(거부가 이긴다). "알려진 빈틈" 5개는 **지금의 판정**을 고정한다 — 빈틈을 고치면 그 줄이 실패하므로 그때 기대값을 표의 판정으로 바꾼다.
- 구조 검사: 두 모드가 꺼져 있는지, 비밀을 꺼내는 명령을 막는 Hook 이 Bash 에 걸려 있는지(규칙만으로는 지나간다는 것도 함께 고정), `terraform show` 가 `allow` 에 없는지, `allow` 의 MCP 서버가 전부 `.mcp.json` 에 있는지, `allow` 에 도구를 통째로 여는 규칙이 없는지, 보호 장치 경로가 CODEOWNERS 에 있는지.
- Claude Code 를 띄우지 않는다. 규칙의 일치 방식은 공식 문서의 설명을 **흉내** 낸 것이고 실제와 다를 수 있다. 흉내 낸 것과 내지 않은 것(그 밖의 Hook · 따옴표 안의 명령 · 감싸는 명령 · 권한 모드 · 사용자 설정과 합쳐진 결과)은 테스트 파일 머리에 적었다.
- 5-1 의 구조 검사: Hook 셋이 Bash 에 걸려 있는지, 규칙만으로는 D2 · D4 가 여전히 지나간다는 것, `protected-write-gate.py` 의 보호 장치 경로마다 `Edit(…)` `ask` 규칙이 있는지.
- 5-2 의 구조 검사: `allow` 의 `git push` 가 한 줄뿐인지, `ask` 에 `git push` 가 없는지, `part3` · `main` · 강제 push · merge 의 `deny` 아홉 줄이 그대로인지, PR · Issue 만들기가 `ask` 그대로인지. Hook 의 승인(`ask`)은 규칙의 허용을 이기는 것으로 흉내 낸다 — 실제 Claude Code 에서 그런지는 확인하지 못했다(`docs/security/delegation.md` 7장).
- CI: `.github/workflows/guardrails.yaml` 이 PR 마다 이 테스트와 `tests/hooks` · `tests/gate` 를 돌린다(5-1). merge 를 막는 필수 검사로 거는 것은 사람이 GitHub 설정에서 한다(미정).

## 12. 확인하지 못한 것 · 사람이 정할 것

확인하지 못한 것

- **모드를 끄는 키가 프로젝트 설정에서 실제로 듣는지.** 공식 문서의 설정 목록은 두 키를 "Any file" 로 적었지만, 같은 문서의 다른 곳은 "managed settings 에서 가장 쓸모 있다(덮어쓸 수 없다)" · auto 모드는 "managed settings 에서 끈다" 고 적었다. `disableAutoMode` 의 자리도 문서마다 다르다(`permissions.disableAutoMode` 와 맨 위 `disableAutoMode`). 여기서는 권한 문서의 문장대로 `permissions` 아래에 두었다. **사람이 새 세션에서 확인한다**: `/status` 에 모드가 기본으로 나오고, `Shift+Tab` 을 돌려도 auto · bypass 가 나오지 않고, `claude --dangerously-skip-permissions` 가 거절된다. 듣지 않으면 managed settings(맥의 관리 설정 파일)로 옮겨야 한다.
- **로컬 설정이 되살릴 수 있는지.** 설정의 우선순위는 로컬(`.claude/settings.local.json`) > 프로젝트다. 로컬 파일이 이 두 키를 덮어쓸 수 있는지는 문서에 없다. 덮어쓸 수 있다면 "이 저장소에서 끈다" 는 managed settings 로만 강제된다. `deny` 는 어느 수준에서든 다른 수준의 `allow` 가 이기지 못한다(공식 문서).
- **`dontAsk` · `acceptEdits` 모드.** 요구사항은 auto · bypassPermissions 만 적었다. `acceptEdits` 는 파일 고치기를 묻지 않는다 — 8장의 `Edit(…)` `ask` 규칙이 그 모드에서도 묻는지는 확인하지 못했다.
- 새 `deny` · `ask` 규칙이 실제 Claude Code 에서 표대로 걸리는지. 시도하지 않았다(`part3` push 를 실제로 해 보지 않는다).
- **4-2 의 Hook · `Read` `deny` 가 실제 Claude Code 에서 걸리는지.** 판정은 가짜 입력으로만 고정했다. Hook 의 거부가 `allow` 규칙을 이기는 것은 `sg-change-gate.py` 와 같은 전제다. `Read(./**/.env.*)` 같은 glob 이 루트의 파일에도 걸리는지는 정책 테스트의 흉내로만 봤다.
- **`kubectl describe secret` 을 막을지.** 값은 보이지 않지만 키 이름 · 크기 · 주석이 보인다. 요구사항의 목록에 없어 막지 않았다.
- `part3` 의 브랜치 보호(U4). D2 · D3 이 실제로 비어 있는지는 여기에 달려 있다.

사람이 정할 것

- D6: 저장소 코드를 실행하는 `allow`(`go test` · `./tests/smoke.sh` · `podman build`)를 승인으로 올릴지.
- D2: 대상 없는 `git push` 는 5-1 에서 Hook 으로 막았다. `part3` 의 브랜치 보호를 걸지는 여전히 사람이 정한다. 5-2 에서 작업 브랜치 push 를 허용으로 넓혀 Hook 에 걸린 무게가 커졌다 — 브랜치 보호가 없으면 `part3` 를 지키는 것은 `deny` 의 글자와 H3 뿐이다.
- 5-2: `delegation.md` 후보 표의 빈 결정 칸, 넓힌 줄을 되돌리는 조건을 누가 언제 보는지.
- 보호 장치 파일의 범위: 요구사항의 다섯 경로만 `ask` 에 넣었다. `tests/policy/` · `scripts/gate/` · `tests/gate/`(2-2 에서 만들었다. `ask` 에는 넣지 않았다) · `CLAUDE.md` · `specs/` 를 더할지. CODEOWNERS 에는 `scripts/` · `tests/` 전체를 넣었다(요구사항 그대로) — 테스트를 고치는 모든 PR 에 승인이 필요해진다.
- 정책표를 다시 볼 주기(요구사항 "미정").
- 승인자: @TeddySB2 (요구사항의 예외). 보안 담당의 리뷰는 기입 필요.
