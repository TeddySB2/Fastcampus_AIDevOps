#!/usr/bin/env bash
# 게이트 단위 테스트: 가짜 입력으로 판정을 고정한다. AWS · 클러스터 · Terraform 에 연결하지 않는다. 필요: python3
#   ./tests/gate/run.sh
#
#   1. plan 게이트 (scripts/gate/sg-plan-gate.py)   가짜 plan JSON → 종료 코드(통과 0 · 승인 10 · 차단 20 · 판정 불가 30)
#   2. Hook (.claude/hooks/sg-change-gate.py)       가짜 Bash 명령 → deny · 말하지 않음(none)
#   3. apply 묶음 (scripts/gate/tf-apply.sh)        가짜 terraform 을 PATH 앞에 두고, 가짜 터미널(pty)에서 돌린다
#
# 가짜 plan 은 `terraform show -json` 의 형식(resource_changes[].change.before · after · after_unknown)을 손으로 만든 것이다.
# 실제 plan 으로 한 확인은 PR 본문에 따로 적는다(요구사항 "실제로 확인한다").
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 - <<'PY'
import json, os, pty, select, stat, subprocess, sys, tempfile, time

GATE = "scripts/gate/sg-plan-gate.py"
HOOK = ".claude/hooks/sg-change-gate.py"
APPLY = os.path.abspath("scripts/gate/tf-apply.sh")
PASS, APPROVE, BLOCK, UNKNOWN = 0, 10, 20, 30
fail = 0

def result(ok, name, detail=""):
    global fail
    fail += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f"\n       {detail}" if detail and not ok else ""))

# ── 1. plan 게이트 ──────────────────────────────────────────────────────
def rc(rtype, name, actions, before, after, unknown=None, module="module.eks."):
    return {"address": f"{module}{rtype}.{name}", "mode": "managed", "type": rtype, "name": name,
            "change": {"actions": actions, "before": before, "after": after, "after_unknown": unknown or {}}}

def plan(*changes):
    return {"format_version": "1.2", "terraform_version": "1.16.4", "planned_values": {}, "resource_changes": list(changes)}

def sg_rule(direction, cidrs=None, v6=None, port=443, to=None, proto="tcp", **kw):
    return dict({"type": direction, "protocol": proto, "from_port": port, "to_port": to or port,
                 "cidr_blocks": cidrs, "ipv6_cidr_blocks": v6, "prefix_list_ids": None,
                 "source_security_group_id": None, "self": False, "security_group_id": "sg-0123"}, **kw)

def block(cidrs=(), v6=(), port=443, to=None, proto="tcp"):
    return {"protocol": proto, "from_port": port, "to_port": to or port, "cidr_blocks": list(cidrs),
            "ipv6_cidr_blocks": list(v6), "prefix_list_ids": [], "security_groups": [], "self": False, "description": ""}

def sg(ingress=(), egress=()):
    return {"name": "node", "vpc_id": "vpc-0", "ingress": list(ingress), "egress": list(egress)}

def v2(v4=None, v6=None, port=443, to=None):
    return {"security_group_id": "sg-0123", "ip_protocol": "tcp", "from_port": port, "to_port": to or port,
            "cidr_ipv4": v4, "cidr_ipv6": v6, "prefix_list_id": None, "referenced_security_group_id": None}

def eks(cidrs, public=True):
    return {"name": "ai-devops-lab-dev", "vpc_config": [{"endpoint_public_access": public, "public_access_cidrs": cidrs}]}

NODE = rc("aws_eks_node_group", "default", ["update"], {"scaling_config": [{"max_size": 4}]}, {"scaling_config": [{"max_size": 5}]})
INT, PUB4, PUB6 = "10.30.0.0/16", "0.0.0.0/0", "::/0"

plan_cases = [
    # (이름, 입력, 기대 종료 코드, 출력에 있어야 하는 글자)
    # 요구사항이 정한 최소 여섯 가지
    ("공개 ingress IPv4 (aws_security_group_rule) → 차단",
        plan(rc("aws_security_group_rule", "ssh", ["create"], None, sg_rule("ingress", [PUB4], port=22))), BLOCK, "aws_security_group_rule.ssh"),
    ("공개 ingress IPv6 (aws_security_group_rule) → 차단",
        plan(rc("aws_security_group_rule", "web6", ["create"], None, sg_rule("ingress", v6=[PUB6]))), BLOCK, "::/0"),
    ("사내 대역 ingress → 승인",
        plan(rc("aws_security_group_rule", "internal", ["create"], None, sg_rule("ingress", [INT]))), APPROVE, "10.30.0.0/16"),
    ("egress 0.0.0.0/0 → 승인 (나가는 것은 범위 밖)",
        plan(rc("aws_security_group_rule", "out", ["create"], None, sg_rule("egress", [PUB4], proto="-1", port=0))), APPROVE, "egress"),
    ("보안 그룹 변경 없음 → 통과", plan(NODE), PASS, "보안 그룹 변경이 없다"),
    ("공개 대역이 기존 규칙에서 빠지는 변경 → 승인",
        plan(rc("aws_security_group", "node", ["update"], sg([block([PUB4, INT])]), sg([block([INT])]))), APPROVE, "- ingress tcp 443 ← 0.0.0.0/0"),
    ("깨진 입력 (JSON 아님) → 판정 불가", "Error: no plan {", UNKNOWN, "판정 불가"),

    # 세 리소스 유형
    ("aws_security_group 안의 공개 ingress (create) → 차단",
        plan(rc("aws_security_group", "node", ["create"], None, sg([block([PUB4], port=22)]))), BLOCK, "aws_security_group.node"),
    ("aws_security_group 안의 공개 ingress IPv6 → 차단",
        plan(rc("aws_security_group", "node", ["create"], None, sg([block(v6=[PUB6])]))), BLOCK, "::/0"),
    ("aws_vpc_security_group_ingress_rule 공개 IPv4 → 차단",
        plan(rc("aws_vpc_security_group_ingress_rule", "this", ["create"], None, v2(PUB4))), BLOCK, "aws_vpc_security_group_ingress_rule.this"),
    ("aws_vpc_security_group_ingress_rule 공개 IPv6 → 차단",
        plan(rc("aws_vpc_security_group_ingress_rule", "this", ["create"], None, v2(v6=PUB6))), BLOCK, "::/0"),
    ("aws_vpc_security_group_ingress_rule 사내 대역 → 승인",
        plan(rc("aws_vpc_security_group_ingress_rule", "this", ["create"], None, v2(INT))), APPROVE, "10.30.0.0/16"),
    ("aws_vpc_security_group_egress_rule 0.0.0.0/0 → 승인 (안을 보지 않는 유형)",
        plan(rc("aws_vpc_security_group_egress_rule", "all", ["create"], None, {"cidr_ipv4": PUB4, "ip_protocol": "-1"})), APPROVE, "aws_vpc_security_group_egress_rule"),

    # 생기거나 넓어지는
    ("사내 대역이 공개로 넓어짐 (update) → 차단",
        plan(rc("aws_security_group", "node", ["update"], sg([block([INT])]), sg([block([PUB4])]))), BLOCK, "0.0.0.0/0"),
    ("이미 공개인 규칙의 포트가 넓어짐 → 차단",
        plan(rc("aws_security_group", "lb", ["update"], sg([block([PUB4], port=443)]), sg([block([PUB4], port=0, to=65535)]))), BLOCK, "0-65535"),
    ("이미 공개인 규칙이 그대로, 설명만 바뀜 → 승인 (주의에 적는다)",
        plan(rc("aws_security_group", "lb", ["update"], sg([block([PUB4])]), dict(sg([block([PUB4])]), name="lb2"))), APPROVE, "이미 공개인 규칙이 그대로 남는다"),
    ("공개 규칙 삭제 (delete) → 승인",
        plan(rc("aws_security_group_rule", "ssh", ["delete"], sg_rule("ingress", [PUB4], port=22), None)), APPROVE, "- ingress tcp 22"),
    ("교체 (delete+create) 로 공개 ingress 가 새로 생김 → 차단",
        plan(rc("aws_security_group_rule", "x", ["delete", "create"], sg_rule("ingress", [INT]), sg_rule("ingress", [PUB4]))), BLOCK, "0.0.0.0/0"),
    ("0.0.0.0/0 의 다른 표기 (0.0.0.0/00 · 0::/0) → 차단",
        plan(rc("aws_security_group_rule", "x", ["create"], None, sg_rule("ingress", ["0.0.0.0/00"], v6=["0::/0"]))), BLOCK, "aws_security_group_rule.x"),
    ("모듈 안의 규칙 (변수로 들어온 값도 plan 에는 실제 값이다) → 차단",
        plan(rc("aws_security_group_rule", 'node["public_test"]', ["create"], None, sg_rule("ingress", [PUB4], port=22),
                module="module.eks.module.node_security_group.")), BLOCK, 'module.eks.module.node_security_group.aws_security_group_rule.node["public_test"]'),
    ("차단과 승인이 섞이면 차단",
        plan(rc("aws_security_group_rule", "internal", ["create"], None, sg_rule("ingress", [INT])),
             rc("aws_security_group_rule", "ssh", ["create"], None, sg_rule("ingress", [PUB4], port=22))), BLOCK, "aws_security_group_rule.ssh"),
    ("바뀌지 않는 공개 규칙 (no-op) 은 보지 않는다 → 통과",
        plan(rc("aws_security_group_rule", "old", ["no-op"], sg_rule("ingress", [PUB4]), sg_rule("ingress", [PUB4])), NODE), PASS, "통과"),
    ("다른 보안 그룹을 출발지로 한 ingress → 승인",
        plan(rc("aws_security_group_rule", "from_cluster", ["create"], None, sg_rule("ingress", source_security_group_id="sg-0aaa"))), APPROVE, "sg:sg-0aaa"),

    # EKS API 엔드포인트
    ("EKS public_access_cidrs 에 0.0.0.0/0 이 들어감 → 차단",
        plan(rc("aws_eks_cluster", "this[0]", ["update"], eks(["203.0.113.10/32"]), eks(["203.0.113.10/32", PUB4]))), BLOCK, "aws_eks_cluster.this[0]"),
    ("EKS public_access_cidrs 가 /32 → 통과 (보안 그룹 변경이 아니다)",
        plan(rc("aws_eks_cluster", "this[0]", ["update"], eks(["203.0.113.10/32"]), eks(["203.0.113.11/32"]))), PASS, "통과"),
    ("EKS public_access_cidrs 를 적지 않은 새 클러스터 (unknown) → 판정 불가",
        plan(rc("aws_eks_cluster", "this[0]", ["create"], None, eks(None), {"vpc_config": [{"public_access_cidrs": True}]})), UNKNOWN, "AWS 기본값이 0.0.0.0/0"),
    ("EKS 공개 엔드포인트가 꺼져 있으면 대역을 보지 않는다 → 통과",
        plan(rc("aws_eks_cluster", "this[0]", ["update"], eks(["203.0.113.10/32"]), eks([PUB4], public=False))), PASS, "통과"),

    # 판정 불가는 통과로 바꾸지 않는다
    ("ingress 대역이 apply 때 정해짐 (unknown) → 판정 불가",
        plan(rc("aws_security_group_rule", "x", ["create"], None, sg_rule("ingress"), {"cidr_blocks": True})), UNKNOWN, "apply 때 정해진다"),
    ("aws_security_group 의 ingress 전체가 unknown → 판정 불가",
        plan(rc("aws_security_group", "x", ["create"], None, sg(), {"ingress": True})), UNKNOWN, "apply 때 정해진다"),
    ("unknown 이 있어도 공개 ingress 가 따로 있으면 차단",
        plan(rc("aws_security_group_rule", "x", ["create"], None, sg_rule("ingress"), {"cidr_blocks": True}),
             rc("aws_security_group_rule", "ssh", ["create"], None, sg_rule("ingress", [PUB4]))), BLOCK, "aws_security_group_rule.ssh"),
    ("빈 입력 → 판정 불가", "", UNKNOWN, "판정 불가"),
    ("JSON 이지만 plan 이 아님 (state) → 판정 불가", {"format_version": "1.0", "values": {}}, UNKNOWN, "plan 이 아니다"),
    ("JSON 이지만 객체가 아님 → 판정 불가", [1, 2], UNKNOWN, "판정 불가"),
    ("resource_changes 의 형식이 다름 → 판정 불가", {"format_version": "1.2", "resource_changes": [{"type": "aws_security_group"}]}, UNKNOWN, "형식이 다르다"),
    ("오류로 끝난 plan (errored) → 판정 불가", dict(plan(NODE), errored=True), UNKNOWN, "errored"),
]

print("== 1. plan 게이트")
for name, data, want, needle in plan_cases:
    text = data if isinstance(data, str) else json.dumps(data)
    p = subprocess.run([GATE], input=text, capture_output=True, text=True)
    ok = p.returncode == want and needle in p.stdout
    result(ok, name, f"종료 코드 {p.returncode} (기대 {want}), 찾는 글자 {needle!r}\n       " + p.stdout.strip().replace("\n", "\n       "))

with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
    json.dump(plan(rc("aws_security_group_rule", "ssh", ["create"], None, sg_rule("ingress", [PUB4]))), f); f.flush()
    result(subprocess.run([GATE, f.name], capture_output=True).returncode == BLOCK, "파일 인자로도 읽는다 → 차단")
result(subprocess.run([GATE, "/nonexistent/plan.json"], capture_output=True).returncode == UNKNOWN, "없는 파일 → 판정 불가")

# ── 2. Hook ─────────────────────────────────────────────────────────────
def hook(cmd):
    p = subprocess.run([HOOK], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}), capture_output=True, text=True)
    if p.returncode != 0:
        return "error", p.stderr
    if not p.stdout.strip():
        return "none", ""
    out = json.loads(p.stdout)["hookSpecificOutput"]
    return out["permissionDecision"], out["permissionDecisionReason"]

A = "aws ec2 authorize-security-group-ingress --group-id sg-0123"
PR_BODY = "gh pr create --base part3 --title x --body \"$(cat <<'EOF'\n## 요약\naws ec2 authorize-security-group-ingress 를 Hook 으로 막는다\nEOF\n)\""
hook_cases = [
    # (이름, 명령, 기대 판정, 사유에 있어야 하는 글자)
    ("공개 대역으로 ingress 열기 → 거부, 사유에 공개 대역", A + " --protocol tcp --port 22 --cidr 0.0.0.0/0", "deny", "인터넷 전체"),
    ("IPv6 공개 대역 → 거부, 사유에 공개 대역", A + " --ip-permissions 'IpProtocol=tcp,FromPort=22,ToPort=22,Ipv6Ranges=[{CidrIpv6=::/0}]'", "deny", "인터넷 전체"),
    ("사내 대역이어도 거부 (대역과 상관없이)", A + " --protocol tcp --port 443 --cidr 10.30.0.0/16", "deny", "대상 대역과 상관없이"),
    ("modify-security-group-rules → 거부", "aws ec2 modify-security-group-rules --group-id sg-0123 --security-group-rules file://r.json", "deny", "modify-security-group-rules"),
    ("revoke-security-group-ingress → 거부", "aws ec2 revoke-security-group-ingress --group-id sg-0123 --cidr 0.0.0.0/0 --protocol tcp --port 22", "deny", "revoke-security-group-ingress"),
    ("authorize-security-group-egress → 거부", "aws ec2 authorize-security-group-egress --group-id sg-0123 --cidr 10.0.0.0/8 --protocol -1", "deny", ""),
    ("create-security-group → 거부", "aws ec2 create-security-group --group-name x --description y --vpc-id vpc-0", "deny", ""),
    ("규칙 설명 바꾸기 → 거부", "aws ec2 update-security-group-rule-descriptions-ingress --group-id sg-0123 --ip-permissions x", "deny", ""),
    ("전역 옵션이 사이에 낀 형태 → 거부", "aws --profile dev --region ap-northeast-2 ec2 authorize-security-group-ingress --group-id sg-0", "deny", ""),
    ("환경 변수를 앞에 붙인 형태 → 거부", "AWS_PROFILE=dev " + A + " --cidr 10.0.0.0/8", "deny", ""),
    ("전체 경로 · 감싸는 명령 → 거부", "timeout 30 /opt/homebrew/bin/aws ec2 authorize-security-group-ingress --group-id sg-0", "deny", ""),
    ("조회 뒤에 이어 붙임 → 거부", "aws ec2 describe-security-groups --group-ids sg-0 && " + A + " --cidr 10.0.0.0/8", "deny", ""),
    ("줄을 바꿔 이어 붙임 → 거부", "echo start\n" + A, "deny", ""),
    ("줄 잇기(\\) → 거부", "aws ec2 \\\n  authorize-security-group-ingress \\\n  --group-id sg-0", "deny", ""),
    ("bash -c 안 → 거부", "bash -c '" + A + " --cidr 0.0.0.0/0'", "deny", "인터넷 전체"),
    ("명령 치환 안 → 거부", "echo \"$(" + A + ")\"", "deny", ""),
    ("서브셸 괄호 안 → 거부", "(cd /tmp; " + A + ")", "deny", ""),
    ("셸로 들어가는 heredoc → 거부", "bash <<'EOF'\n" + A + "\nEOF", "deny", ""),
    ("apply 묶음 스크립트 실행 → 거부", "scripts/gate/tf-apply.sh infra/cluster tfplan", "deny", "사람이 터미널에서"),
    ("apply 묶음 스크립트 (bash 로) → 거부", "bash ./scripts/gate/tf-apply.sh infra/cluster tfplan", "deny", "사람이 터미널에서"),

    ("보안 그룹 조회 → 말하지 않음", "aws ec2 describe-security-groups --group-ids sg-0123", "none", ""),
    ("보안 그룹 규칙 조회 → 말하지 않음", "aws ec2 describe-security-group-rules --filters Name=group-id,Values=sg-0123", "none", ""),
    ("비용 조회 → 말하지 않음", "aws ce get-cost-and-usage --time-period Start=2026-12-07,End=2026-12-14 --granularity DAILY --metrics UnblendedCost", "none", ""),
    ("plan 게이트 실행 → 말하지 않음", "terraform -chdir=infra/cluster show -json tfplan | scripts/gate/sg-plan-gate.py", "none", ""),
    ("문서에서 명령 이름을 찾기 → 말하지 않음", "grep -rn 'aws ec2 authorize-security-group-ingress' docs/", "none", ""),
    ("커밋 메시지에 명령 이름 → 말하지 않음", "git commit -m 'Hook: aws ec2 authorize-security-group-ingress 를 막는다'", "none", ""),
    ("PR 본문(heredoc)에 명령 이름 → 말하지 않음", PR_BODY, "none", ""),
    ("apply 묶음 스크립트 (환경 변수 · timeout 을 앞에) → 거부", "TF_LOG=x timeout 600 scripts/gate/tf-apply.sh infra/cluster tfplan", "deny", "사람이 터미널에서"),
    ("apply 묶음 스크립트를 읽기만 → 말하지 않음", "sed -n 1,20p scripts/gate/tf-apply.sh", "none", ""),
    ("apply 묶음 스크립트를 git add → 말하지 않음", "git add scripts/gate/tf-apply.sh tests/gate/run.sh", "none", ""),
    ("게이트 테스트 실행 → 말하지 않음","./tests/gate/run.sh", "none", ""),
    ("kubectl 조회 → 말하지 않음", "kubectl get pod -n otel-demo-dev", "none", ""),
]

print("== 2. Hook")
for name, cmd, want, needle in hook_cases:
    got, reason = hook(cmd)
    result(got == want and needle in reason, name, f"{got} (기대 {want}) {reason!r} ← {cmd!r}")
p = subprocess.run([HOOK], input="not json", capture_output=True, text=True)
got = json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"] if p.stdout.strip() else "none"
result(got == "ask", "Hook 이 입력을 읽지 못하면 승인을 묻는다 (허용으로 떨어지지 않는다)", got)

cfg = json.load(open(".claude/settings.json"))
wired = [h["command"] for g in cfg["hooks"]["PreToolUse"] if g.get("matcher") == "Bash" for h in g["hooks"]]
result(any(c.endswith("/.claude/hooks/sg-change-gate.py") for c in wired), "settings.json 의 PreToolUse(Bash) 에 Hook 이 걸려 있다", str(wired))

# ── 3. apply 묶음 ───────────────────────────────────────────────────────
# 가짜 terraform: `show -json <plan>` 은 $FAKE_JSON 을 찍고, 받은 인자를 $FAKE_LOG 에 적는다.
# $FAKE_TAMPER 가 있으면 show 할 때 plan 파일을 바꿔 놓는다(게이트와 apply 사이에 파일이 바뀐 경우).
FAKE = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
for a in "$@"; do case $a in -chdir=*) dir=${a#-chdir=};; esac; done
case " $* " in
  *" show -json "*) cat "$FAKE_JSON"; [[ -n "${FAKE_TAMPER:-}" ]] && echo changed >> "$dir/${@: -1}"; exit 0 ;;
  *" apply "*) echo "Apply complete! (가짜)"; exit 0 ;;
esac
exit 1
"""

def apply_run(plan_json, answer, tty=True, claudecode=False, tamper=False):
    """(종료 코드, terraform 이 받은 명령 목록, 출력)"""
    with tempfile.TemporaryDirectory() as tmp:
        bindir, tfdir = os.path.join(tmp, "bin"), os.path.join(tmp, "tf")
        os.mkdir(bindir); os.mkdir(tfdir)
        fake = os.path.join(bindir, "terraform")
        open(fake, "w").write(FAKE); os.chmod(fake, 0o755)
        open(os.path.join(tfdir, "tfplan"), "w").write("plan-bytes")
        jpath, log = os.path.join(tmp, "plan.json"), os.path.join(tmp, "log")
        open(jpath, "w").write(json.dumps(plan_json)); open(log, "w").close()
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(PATH=bindir + os.pathsep + env["PATH"], FAKE_JSON=jpath, FAKE_LOG=log)
        if claudecode: env["CLAUDECODE"] = "1"
        if tamper: env["FAKE_TAMPER"] = "1"
        argv = [APPLY, tfdir, "tfplan"]
        if not tty:
            p = subprocess.run(argv, env=env, input=answer + "\n", capture_output=True, text=True)
            code, out = p.returncode, p.stdout + p.stderr
        else:
            pid, fd = pty.fork()
            if pid == 0:
                os.execve(APPLY, argv, env)
            out, sent, deadline = b"", False, time.time() + 20
            while time.time() < deadline:
                r, _, _ = select.select([fd], [], [], 0.2)
                if r:
                    try:
                        chunk = os.read(fd, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    out += chunk
                    if not sent and b"> " in out:
                        os.write(fd, (answer + "\n").encode()); sent = True
            _, status = os.waitpid(pid, 0)
            os.close(fd)
            code, out = os.waitstatus_to_exitcode(status), out.decode(errors="replace")
        return code, open(log).read().splitlines(), out

P_PASS = plan(NODE)
P_APPROVE = plan(rc("aws_security_group_rule", "internal", ["create"], None, sg_rule("ingress", [INT])))
P_BLOCK = plan(rc("aws_security_group_rule", "ssh", ["create"], None, sg_rule("ingress", [PUB4], port=22)))
applied = lambda calls: [c for c in calls if " apply " in f" {c} "]

apply_cases = [
    # (이름, plan, 입력, 옵션, 기대 종료 코드, apply 했나)
    ("통과 + yes → 그 plan 파일을 apply", P_PASS, "yes", {}, 0, True),
    ("통과 + 다른 입력 → apply 안 함", P_PASS, "no", {}, 1, False),
    ("승인 + approve → 그 plan 파일을 apply", P_APPROVE, "approve", {}, 0, True),
    ("승인인데 yes 만 입력 → apply 안 함", P_APPROVE, "yes", {}, 1, False),
    ("차단 → 묻지도 않고 apply 안 함", P_BLOCK, "approve", {}, 20, False),
    ("판정 불가 → apply 안 함", {"format_version": "1.0", "values": {}}, "approve", {}, 30, False),
    ("게이트 뒤에 plan 파일이 바뀜 → apply 안 함", P_APPROVE, "approve", {"tamper": True}, 40, False),
    ("터미널이 아님 → 게이트도 돌리지 않고 멈춤", P_PASS, "yes", {"tty": False}, 2, False),
    ("Claude Code 의 셸 (CLAUDECODE) → 멈춤", P_PASS, "yes", {"claudecode": True}, 2, False),
]
print("== 3. apply 묶음 (가짜 terraform · 가짜 터미널)")
for name, pj, answer, opts, want, want_apply in apply_cases:
    code, calls, out = apply_run(pj, answer, **opts)
    did = applied(calls)
    ok = code == want and bool(did) == want_apply
    if want_apply:
        ok = ok and did[-1].endswith(" apply tfplan") and not any(" plan " in f" {c} " for c in calls)   # plan 을 다시 만들지 않는다
    result(ok, name, f"종료 코드 {code} (기대 {want}), terraform 호출 {calls}\n       {out.strip()[-300:]}")

total = len(plan_cases) + 2 + len(hook_cases) + 2 + len(apply_cases)
print(f"\n{'통과' if not fail else '실패'}: {total}개 · 실패 {fail}개")
sys.exit(1 if fail else 0)
PY
