#!/usr/bin/env python3
# plan 게이트: Terraform plan(JSON)에서 보안 그룹 변경을 찾아 통과 · 승인 · 차단을 가른다.
# 근거: docs/requirements/approval-gate.md "2-2. 공개 Security Group 변경 차단"
#
#   terraform -chdir=infra/cluster show -json <plan 파일> | scripts/gate/sg-plan-gate.py
#   scripts/gate/sg-plan-gate.py plan.json
#
#   판정        종료 코드   언제
#   통과        0           보안 그룹 변경이 없다
#   승인        10          보안 그룹 · 규칙이 생기거나 바뀌거나 지워진다(공개 ingress 는 아니다). 사람이 요약을 보고 정한다
#   차단        20          인터넷 전체(0.0.0.0/0 · ::/0)에서 들어오는 규칙이 생기거나 넓어진다.
#                           EKS API 엔드포인트의 공개 허용 대역에 0.0.0.0/0 이 들어간다
#   판정 불가   30          JSON 이 아니다 · plan 형식이 아니다 · 대역이 apply 때 정해진다(unknown). 통과로 바꾸지 않는다
#
# 코드의 글자가 아니라 plan 결과를 본다. 변수 · 모듈을 거친 값도 plan 에는 실제 값으로 나온다.
# 이 게이트가 보지 못하는 것:
#   - 대역을 쪼갠 공개(0.0.0.0/1 + 128.0.0.0/1 등). 접두사 길이 0 만 공개로 본다. "넓은 대역" 의 기준은 정해지지 않았다.
#   - prefix list · 다른 보안 그룹을 출발지로 한 규칙의 실제 범위. 승인으로 올리고 요약에 보인다.
#   - Terraform 밖에서 생기는 보안 그룹(EKS 가 만드는 클러스터 보안 그룹, 컨트롤러가 만드는 LB 의 것).
#   - 보안 그룹이 아닌 공개(공개 S3 · 공개 LB · IAM). 요구사항 "하지 않는 것".
# 출력에는 보안 그룹 필드만 찍는다. plan 의 다른 값(Secret 일 수 있다)은 찍지 않는다.
import ipaddress
import json
import re
import sys

PASS, APPROVE, BLOCK, UNKNOWN = 0, 10, 20, 30
NAMES = {PASS: "통과", APPROVE: "승인", BLOCK: "차단", UNKNOWN: "판정 불가"}

SG = ("aws_security_group", "aws_default_security_group")
SG_RULE = "aws_security_group_rule"
INGRESS_RULE = "aws_vpc_security_group_ingress_rule"
EKS = "aws_eks_cluster"
# 위 넷이 아니어도 이름이 이렇게 시작하면 보안 그룹 리소스로 보고 승인으로 올린다(egress 규칙 · VPC 연결 · 새로 생길 유형).
SG_LIKE = re.compile(r"^aws_(?:default_|vpc_)?security_group")
SKIP_ACTIONS = (["no-op"], ["read"])


class Undecidable(Exception):
    pass


def is_public(cidr):
    """접두사 길이 0 (0.0.0.0/0 · ::/0 과 그 다른 표기)."""
    try:
        return ipaddress.ip_network(str(cidr).strip(), strict=False).prefixlen == 0
    except ValueError:
        return False


def has_unknown(node):
    """after_unknown 조각에 true 가 하나라도 있는가."""
    if node is True:
        return True
    if isinstance(node, dict):
        return any(has_unknown(v) for v in node.values())
    if isinstance(node, list):
        return any(has_unknown(v) for v in node)
    return False


def ports(proto, lo, hi):
    proto = "all" if str(proto) in ("-1", "all", "None") else str(proto)
    if proto == "all" or lo is None or hi is None:
        return proto
    return "%s %s" % (proto, lo) if lo == hi else "%s %s-%s" % (proto, lo, hi)


def rule_lines(direction, proto, lo, hi, sources):
    """규칙 하나를 출발지(도착지)마다 한 줄로. 요약과 전후 비교에 쓴다."""
    arrow = "←" if direction == "ingress" else "→"
    return {"%s %s %s %s" % (direction, ports(proto, lo, hi), arrow, s) for s in sources if s is not None}


def block_sources(b):
    out = list(b.get("cidr_blocks") or []) + list(b.get("ipv6_cidr_blocks") or [])
    out += ["prefix-list:%s" % p for p in (b.get("prefix_list_ids") or [])]
    out += ["sg:%s" % s for s in (b.get("security_groups") or [])]
    if b.get("source_security_group_id"):
        out.append("sg:%s" % b["source_security_group_id"])
    if b.get("self"):
        out.append("self")
    return out


def public_of(lines):
    return {l for l in lines if l.startswith("ingress ") and is_public(l.rsplit(" ", 1)[-1])}


# ── 유형마다: (전 · 후 · unknown 조각) → 규칙 줄의 집합 ────────────────────────
def lines_sg(state):
    out = set()
    for direction in ("ingress", "egress"):
        for b in (state or {}).get(direction) or []:
            if not isinstance(b, dict):
                raise Undecidable("%s 블록의 형식이 다르다" % direction)
            out |= rule_lines(direction, b.get("protocol"), b.get("from_port"), b.get("to_port"), block_sources(b))
    return out


def lines_sg_rule(state):
    if not state:
        return set()
    return rule_lines(state.get("type"), state.get("protocol"), state.get("from_port"), state.get("to_port"),
                      block_sources(state))


def lines_ingress_rule(state):
    if not state:
        return set()
    src = [state.get("cidr_ipv4"), state.get("cidr_ipv6")]
    if state.get("prefix_list_id"):
        src.append("prefix-list:%s" % state["prefix_list_id"])
    if state.get("referenced_security_group_id"):
        src.append("sg:%s" % state["referenced_security_group_id"])
    return rule_lines("ingress", state.get("ip_protocol"), state.get("from_port"), state.get("to_port"), src)


def unknown_fields(rtype, au):
    """공개 여부를 가르는 필드가 apply 때 정해지는가."""
    au = au or {}
    if rtype in SG:
        ing = au.get("ingress")
        if ing is True:
            return ["ingress"]
        return ["ingress[].%s" % k for k in ("cidr_blocks", "ipv6_cidr_blocks")
                if any(isinstance(b, dict) and has_unknown(b.get(k)) for b in (ing or []))]
    if rtype == SG_RULE:
        return [k for k in ("type", "cidr_blocks", "ipv6_cidr_blocks") if has_unknown(au.get(k))]
    if rtype == INGRESS_RULE:
        return [k for k in ("cidr_ipv4", "cidr_ipv6") if has_unknown(au.get(k))]
    return []


LINES = {SG[0]: lines_sg, SG[1]: lines_sg, SG_RULE: lines_sg_rule, INGRESS_RULE: lines_ingress_rule}


def eks_public(state):
    """(공개 엔드포인트가 켜져 있나, 공개 허용 대역 가운데 접두사 0 인 것)"""
    vc = (state or {}).get("vpc_config") or []
    vc = vc[0] if isinstance(vc, list) and vc else (vc if isinstance(vc, dict) else {})
    enabled = vc.get("endpoint_public_access")
    return enabled, sorted(c for c in (vc.get("public_access_cidrs") or []) if is_public(c))


def judge(plan):
    """(판정, 차단 줄, 승인 줄, 판정 불가 줄, 주의 줄)"""
    if not isinstance(plan, dict) or not isinstance(plan.get("format_version"), str):
        raise Undecidable("Terraform plan JSON 이 아니다(format_version 없음)")
    if plan.get("errored"):
        raise Undecidable("plan 이 오류로 끝났다(errored)")
    if "resource_changes" not in plan and "planned_values" not in plan:
        raise Undecidable("plan 이 아니다(resource_changes · planned_values 없음). `terraform show -json <plan 파일>` 의 결과를 넣는다")
    changes = plan.get("resource_changes", [])
    if not isinstance(changes, list):
        raise Undecidable("resource_changes 의 형식이 다르다")

    blocked, approve, undecided, notes = [], [], [], []
    for rc in changes:
        if not isinstance(rc, dict) or not isinstance(rc.get("change"), dict):
            raise Undecidable("resource_changes 항목의 형식이 다르다")
        rtype, addr, ch = rc.get("type"), rc.get("address"), rc["change"]
        actions = ch.get("actions")
        if not isinstance(rtype, str) or not isinstance(addr, str) or not isinstance(actions, list):
            raise Undecidable("resource_changes 항목에 type · address · actions 가 없다")
        if rc.get("mode") == "data" or actions in SKIP_ACTIONS:
            continue
        act = "+".join(actions)
        before, after = ch.get("before"), ch.get("after")

        if rtype == EKS:
            _, was = eks_public(before)
            enabled, now = eks_public(after)
            au = ((ch.get("after_unknown") or {}).get("vpc_config") or [{}])
            au = au[0] if isinstance(au, list) and au else (au if isinstance(au, dict) else {})
            if after is not None and enabled is not False:
                if has_unknown(au.get("public_access_cidrs")) or au is True:
                    undecided.append("%s (%s): public_access_cidrs 가 apply 때 정해진다. 적지 않으면 AWS 기본값이 0.0.0.0/0 이다" % (addr, act))
                elif set(now) - set(was):
                    blocked.append("%s (%s): EKS API 엔드포인트 공개 허용 대역에 %s" % (addr, act, ", ".join(now)))
                elif now:
                    notes.append("%s (%s): EKS API 엔드포인트가 이미 %s 에 열려 있고 그대로 남는다" % (addr, act, ", ".join(now)))
            continue

        if rtype not in LINES:
            if SG_LIKE.match(rtype):
                approve.append("%s (%s): 이 게이트가 안을 보지 않는 보안 그룹 리소스(%s)" % (addr, act, rtype))
            continue

        unk = unknown_fields(rtype, ch.get("after_unknown")) if after is not None else []
        if unk:
            undecided.append("%s (%s): %s 가 apply 때 정해진다" % (addr, act, ", ".join(unk)))
            continue
        was, now = LINES[rtype](before), LINES[rtype](after)
        added, removed = sorted(now - was), sorted(was - now)
        opened = sorted(public_of(now) - public_of(was))
        detail = ["+ " + l for l in added] + ["- " + l for l in removed]
        line = "%s (%s)" % (addr, act) + ("".join("\n      " + d for d in detail) if detail else ": 규칙은 그대로다")
        if opened:
            blocked.append(line)
        else:
            approve.append(line)
        kept = sorted(public_of(now) & public_of(was))
        if kept:
            notes.append("%s: 이미 공개인 규칙이 그대로 남는다 — %s" % (addr, "; ".join(kept)))

    if blocked:
        verdict = BLOCK
    elif undecided:
        verdict = UNKNOWN
    elif approve:
        verdict = APPROVE
    else:
        verdict = PASS
    return verdict, blocked, approve, undecided, notes


REASONS = {
    PASS: "보안 그룹 변경이 없다",
    APPROVE: "보안 그룹 · 규칙이 바뀐다. 공개 ingress 는 아니다. 사람이 아래 요약을 보고 정한다",
    BLOCK: "인터넷 전체(0.0.0.0/0 · ::/0)에서 들어오는 길이 생기거나 넓어진다. dev 는 외부 공개를 하지 않는다(specs/observability.md 3장 제외)",
    UNKNOWN: "공개 여부를 가르는 값을 plan 에서 알 수 없다. 통과로 보지 않는다",
}


def report(verdict, blocked=(), approve=(), undecided=(), notes=(), reason=None):
    print("판정: %s (종료 코드 %d)" % (NAMES[verdict], verdict))
    print("이유: %s" % (reason or REASONS[verdict]))
    for title, rows in (("차단", blocked), ("판정 불가", undecided), ("보안 그룹 변경 (승인 대상)", approve), ("주의", notes)):
        if rows:
            print("%s:" % title)
            for r in rows:
                print("  - %s" % r)
    return verdict


def main(argv):
    if len(argv) > 2:
        print("사용법: sg-plan-gate.py [plan.json]   (없으면 표준 입력)", file=sys.stderr)
        return report(UNKNOWN, reason="인자가 많다")
    try:
        text = open(argv[1], encoding="utf-8").read() if len(argv) == 2 and argv[1] != "-" else sys.stdin.read()
        plan = json.loads(text)
    except (OSError, ValueError) as exc:
        return report(UNKNOWN, reason="입력을 읽지 못했다(%s). JSON 이 아니거나 파일이 없다" % type(exc).__name__)
    try:
        return report(*judge(plan))
    except Undecidable as exc:
        return report(UNKNOWN, reason=str(exc))
    except Exception as exc:  # 모르는 형식은 통과가 아니라 판정 불가다
        return report(UNKNOWN, reason="plan 을 판단하지 못했다(%s)" % type(exc).__name__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
