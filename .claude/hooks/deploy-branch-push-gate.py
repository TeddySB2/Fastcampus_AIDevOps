#!/usr/bin/env python3
# PreToolUse(Bash) · H3: 배포 브랜치(part3)로 들어가는 `git push` 를 막는다. 대상을 적지 않은 push 도 본다.
# 근거: docs/requirements/guardrails.md 5-1 ③ H3 (T12 · 정책표 D2)
#
# 배포 브랜치는 Argo CD 가 읽는다(gitops/apps). 거기에 바로 들어간 변경은 리뷰 없이 dev 클러스터에 Sync 된다.
# settings.json 의 deny(`git push * part3` 등)는 명령의 글자만 본다. 지금 어느 브랜치에 있는지는 이 Hook 이 본다.
#
#   막는 것                                                                    보기
#   지금 브랜치가 part3 인데 대상을 적지 않은 push                              git push · git push origin · git push -u origin
#   지금 브랜치가 part3 인데 HEAD 를 미는 push                                  git push origin HEAD · git push origin @
#   도착지가 part3 인 refspec (어느 브랜치에 있든, 글자가 달라도)                 git -C . push origin part3 · x:part3 · :part3 · --delete part3
#   모든 브랜치를 미는 push                                                     git push --all · --mirror · --branches
#   upstream 이 part3 이고 push.default 가 upstream 인 작업 브랜치의 대상 없는 push
#   그 밖의 Bash 명령                                                          이 Hook 은 아무 말도 하지 않는다(`git push` 는 규칙이 승인을 묻는다)
#
# 막지 않는 것(테스트에 고정): 작업 브랜치의 `git push` · `git push -u origin <작업 브랜치>`, part3 에 있어도
#   다른 브랜치를 적은 push(`git push origin feat/x`), 같은 명령에서 브랜치를 만든 뒤의 push
#   (`git switch -c feat/x && git push -u origin feat/x`), `git push --tags`, 커밋 메시지 안의 글자.
#
# 지금 브랜치를 알 수 없으면(저장소가 아님 · git 실패) 대상 없는 push 는 승인을 묻는다.
# 명령의 글자와 그때의 브랜치를 본다. 보지 못하는 것: 변수 · 별칭 · 스크립트 파일 속의 push, `gh api` 로 하는 merge(D3),
#   `remote.<이름>.push` · `branch.<이름>.merge` 설정으로 도착지가 바뀌는 것. 단단한 층은 GitHub 의 브랜치 보호다(사람이 건다).
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cmdparse  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEPLOY = {"part3"}     # .github/workflows/ci.yaml 의 push 브랜치, infra/platform 의 gitops_revision 과 같게 둔다
PUSH_VALUE_OPTS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
ALL_FLAGS = {"--all", "--mirror", "--branches"}


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": "[deploy-branch-push-gate] " + reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def git(cwd, *args):
    try:
        p = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def current_branch(cwd):
    """지금 브랜치 이름. 알 수 없으면 None, 브랜치가 아니면(detached) ""."""
    if git(cwd, "rev-parse", "--git-dir") is None:
        return None
    return git(cwd, "symbolic-ref", "--short", "-q", "HEAD") or ""


def upstream_push_target(cwd):
    """push.default 가 upstream 일 때 대상 없는 push 가 가는 브랜치. 아니면 None."""
    if (git(cwd, "config", "--get", "push.default") or "") not in ("upstream", "tracking"):
        return None
    up = git(cwd, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}") or ""
    return up.split("/", 1)[1] if "/" in up else None


def short(ref):
    return ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref


def switched_to(sub, tail):
    """`git switch -c x` · `git checkout -b x` · `git switch x` 뒤의 브랜치 이름. 아니면 None."""
    if sub not in ("switch", "checkout") or "--" in tail:
        return None
    for k, a in enumerate(tail[:-1]):
        if a in ("-c", "-C", "-b", "-B", "--create", "--force-create"):
            return tail[k + 1]
    names = [a for a in tail if not a.startswith("-")]
    return names[0] if len(names) == 1 else None


def judge(command, cwd=None, branch_of=current_branch, upstream_of=upstream_push_target):
    """테스트가 부르는 입구. ("deny" | "ask", 사유) 또는 None. 읽지 못하면 ValueError."""
    cwd = cwd or ROOT
    virtual = {}          # 같은 명령 안에서 바꾼 브랜치: 폴더 → 이름
    for cmd in cmdparse.commands(command):
        if cmd.name in ("cd", "pushd") and len(cmd.args) > 1 and not cmd.args[1].startswith("-"):
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(cmd.args[1])))
            continue
        if cmd.name != "git":
            continue
        cdir, sub, tail = cmdparse.git_parts(cmd.args)
        gcwd = os.path.normpath(os.path.join(cwd, cdir)) if cdir else cwd
        moved = switched_to(sub, tail)
        if moved:
            virtual[gcwd] = short(moved)
        if sub != "push":
            continue
        flags, pos, i = set(), [], 0
        while i < len(tail):
            a = tail[i]
            if a == "--":
                pos += tail[i + 1:]
                break
            if a in PUSH_VALUE_OPTS:
                i += 2
                continue
            if a.startswith("-"):
                flags.add(a.split("=", 1)[0])
            else:
                pos.append(a)
            i += 1
        refspecs = pos[1:]
        deleting = bool(flags & {"--delete", "-d"})

        def here():
            return virtual[gcwd] if gcwd in virtual else branch_of(gcwd)

        if flags & ALL_FLAGS:
            return "deny", reason("모든 브랜치를 미는 push(`%s`)다. 로컬의 배포 브랜치도 같이 올라간다" % sorted(flags & ALL_FLAGS)[0])
        for spec in refspecs:
            spec = spec.lstrip("+")
            src, _, dst = spec.partition(":")
            if not _:
                dst = src
            if deleting:
                dst = spec
            if dst in ("HEAD", "@"):
                cur = here()
                if cur is None:
                    return "ask", "지금 브랜치를 알 수 없어 `%s` 가 어디로 가는지 판단하지 못했다. 사람이 승인한다." % spec
                dst = cur
            if short(dst) in DEPLOY:
                return "deny", reason("도착지가 `%s` 인 push(`%s`)다" % (short(dst), spec))
        if refspecs or "--tags" in flags:
            continue
        cur = here()          # 대상을 적지 않은 push: 지금 브랜치가 간다
        if cur is None:
            return "ask", "지금 브랜치를 알 수 없어 대상 없는 `git push` 가 어디로 가는지 판단하지 못했다. 사람이 승인한다."
        if cur in DEPLOY:
            return "deny", reason("지금 브랜치가 `%s` 인데 대상을 적지 않은 push 다" % cur)
        up = upstream_of(gcwd) if gcwd not in virtual else None
        if up and short(up) in DEPLOY:
            return "deny", reason("이 브랜치의 upstream 이 `%s` 이고 push.default 가 upstream 이라 대상 없는 push 가 거기로 간다" % short(up))
    return None


def reason(what):
    return ("배포 브랜치에 바로 들어가는 push 라 막는다: %s. Argo CD 가 dev 에 자동 Sync 하므로 리뷰 없이 클러스터가 바뀐다. "
            "작업 브랜치를 만들어(`git switch -c <이름>`) `git push -u origin <이름>` 으로 올리고 PR 로 낸다. "
            "다른 방법(`gh api` · 스크립트 · 다른 원격 이름)으로 돌아가지 않는다." % what)


def main():
    data = json.load(sys.stdin)
    command = (data.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or not re.search(r"\bpush\b", command):
        sys.exit(0)
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else None
    try:
        got = judge(command, cwd)
    except ValueError:
        if re.search(r"\bgit\b", command):
            respond("ask", "명령을 읽지 못했다(따옴표 · 괄호가 안 맞는다). `git push` 가 들어 있을 수 있어 사람이 승인한다.")
        sys.exit(0)
    if got:
        respond(*got)
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # 실패하면 승인을 묻는다. 허용으로 떨어지지 않는다.
        respond("ask", "Hook 이 명령을 판단하지 못했다(%s). 사람이 승인한다." % type(exc).__name__)
