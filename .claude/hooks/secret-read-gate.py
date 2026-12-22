#!/usr/bin/env python3
# PreToolUse(Bash): 비밀을 프롬프트로 꺼내는 명령을 막는다. 명령 전체를 본다(`deny` 규칙처럼 앞머리만 보지 않는다).
# 근거: docs/requirements/prompt-secrets.md "4-2. 비밀을 꺼내는 명령을 Hook 으로 막는다" (T15 · T16 · T19 · T22)
#
#   막는 것                                                                        종류
#   env(명령 없이) · printenv · set(인자 없이) · export -p · declare -p              env
#   이름에 TOKEN · SECRET · PASSWORD · KEY · CREDENTIAL 이 든 변수를 펼치는 명령     env
#   python · node · ruby · perl 한 줄 코드로 환경을 읽는 것, ps 의 환경 출력(-E · e)  env
#   kubectl … get … secret(s) (어순 무관, `cm,secret`, `secret/이름`, --raw 경로)    k8s
#   kubectl config view --raw                                                       cred
#   비밀 파일을 여는 명령: *.tfvars · *.tfstate* · tfplan* · backend.hcl · .env*     file
#     · ~/.aws · ~/.kube (cat · head · tail · less · jq · yq · grep · sed · awk · cp · source · `<` 등)
#   security … (macOS 키체인. 읽기 · 쓰기 · 지우기 전부)                             keychain
#   토큰을 다루는 스크립트 실행: scripts/mcp/grafana.sh · scripts/grafana-sa-token.sh token-script
#   자격 증명을 찍는 CLI: gh auth token, aws eks get-token, aws ecr get-login-password, cred
#     aws secretsmanager get-secret-value, aws ssm get-parameter… --with-decryption, aws configure export-credentials,
#     aws configure get <키 · 토큰>, aws sts assume-role · get-session-token
#   그 밖의 Bash 명령                                                               이 Hook 은 아무 말도 하지 않는다(규칙대로 간다)
#
# 막지 않는 것(테스트에 고정): kubectl get pods · describe, `jq` 로 일반 JSON 읽기, 비밀 파일의 이름만 다루는 명령
#   (ls · terraform plan -var-file · init -backend-config · git add · commit), `*.example`, 낱말을 찾는 grep('\.tfvars'),
#   `env A=b 명령`, `set -euo pipefail`, 같은 명령 안에서 만든 변수(`for KEY in …`), 작은따옴표 안의 `$TOKEN`.
#
# 명령의 글자를 본다. 그래서 보안 경계가 아니다. 이 Hook 이 보지 못하는 것:
#   - 변수 · 별칭 · 스크립트 파일에 숨긴 명령, glob(`cat infra/cluster/dev.tf*`), `xargs`, 폴더째 읽기(`grep -r x infra/`).
#   - 간접 참조(`${!name}`), 이름에 위 낱말이 없는 변수에 든 비밀, 형태가 없는 비밀이 든 다른 파일.
#   - `kubectl describe secret`(값은 보이지 않고 키 이름과 크기가 보인다) — 막지 않는다.
#   단단한 층은 비밀을 Claude 의 환경에 두지 않는 것(scripts/mcp/grafana.sh)과 조회 역할(claude-read)이다.
# 읽지 못한 명령(따옴표가 안 맞는 등)은 글자로 다시 찾는다. Hook 이 죽으면 승인을 묻는다(허용으로 떨어지지 않는다).
# 거부는 한 줄씩 남긴다(declog.py → .claude/logs/guardrail-decisions.jsonl, 5-2 ②). 기록이 실패해도 판정은 그대로다.
import json
import os
import re
import shlex
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import declog  # noqa: E402
except Exception:      # 기록을 못 해도 판정은 한다
    declog = None

SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
WRAPPERS = {"command", "exec", "nohup", "time", "timeout", "sudo", "builtin", "noglob", "nice", "caffeinate"}
INTERPRETERS = re.compile(r"python[\d.]*|node|ruby|perl|deno|bun")
REDIRECTS = {">", ">>", "<", "<<", "<<<", ">&", "&>", "<&", "&>>", ">|", "<>"}
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1([^\n]*)\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
SUBST = re.compile(r"\$\((.*)\)|`([^`]*)`", re.S)

SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|(?:^|_)KEYS?(?:$|_)", re.I)   # KEY 는 낱말 단위(MONKEY 는 아니다)
VAR_REF = re.compile(r"\$\{?[!#]?([A-Za-z_]\w*)")
ENV_CODE = re.compile(r"environ|getenv|process\.env|\bENV\b|Deno\.env")

SECRET_PATH = re.compile(
    r"\.tfvars(\.json)?$"
    r"|\.tfstate(\.[^/]*)?$"
    r"|(^|/)tfplan[^/]*$|\.tfplan$"
    r"|(^|/)backend\.hcl$"
    r"|(^|/)\.env(\.[^/]*|rc)?$"
    r"|(^|/)\.aws(/|$)|(^|/)\.kube(/|$)"
    r"|/proc/[^/]+/environ$"
)
# 경로가 들어 있어도 내용을 찍지 않는 명령. 그 밖의 명령이 비밀 경로를 만지면 막는다.
NAME_ONLY = {"ls", "terraform", "tflint", "checkov", "kubectl", "helm", "argocd", "rm", "rmdir", "test", "[", "[[",
             "stat", "touch", "chmod", "mkdir", "echo", "printf", "gh", "cd", "pushd", "which", "basename", "dirname",
             "export", "unset", "true", "false", "realpath"}
GIT_NAME_ONLY = {"add", "commit", "status", "check-ignore", "ls-files", "rm", "mv", "switch", "push", "branch",
                 "restore", "tag", "fetch", "pull", "merge", "rebase"}
# 첫 인자가 파일이 아니라 찾을 글자 · 필터 · 스크립트인 명령. 그 인자는 경로로 보지 않는다.
PATTERN_FIRST = {"grep", "egrep", "fgrep", "rg", "ag", "sed", "awk", "gawk", "jq", "yq"}

KUBECTL_VALUE_FLAGS = {"-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "--as", "--as-group",
                       "-o", "--output", "-l", "--selector", "--field-selector", "-f", "--filename", "-c",
                       "--container", "--tail", "--since", "--since-time", "--sort-by", "-s", "--server", "--token",
                       "--request-timeout", "--template", "--chunk-size", "--raw", "-L", "--label-columns", "-v"}
SECRET_KINDS = {"secret", "secrets"}
TOKEN_SCRIPTS = ("scripts/mcp/grafana.sh", "scripts/grafana-sa-token.sh")

ALT = {
    "env": "환경 변수의 값은 찍지 않는다. 변수가 있는지만 볼 때는 이름만 센다(`compgen -e | grep -c '^이름$'`). "
           "값이 필요한 일은 사람에게 맡긴다.",
    "k8s": "Secret 은 이름만 쓴다(스펙 · values 에 적힌 이름). 값이 필요한 일은 사람에게 맡긴다.",
    "file": "비밀 파일은 열지 않는다. 이름은 `ls`, 형식은 `*.example` 파일, 적용 결과는 `terraform plan` 의 출력으로 본다.",
    "keychain": "키체인은 Grafana MCP 실행 스크립트(scripts/mcp/grafana.sh)만 읽는다. 토큰을 넣고 바꾸는 것은 사람이 한다"
                "(`./scripts/grafana-sa-token.sh --keychain`).",
    "token-script": "토큰을 발급하거나 넘기는 스크립트는 사람(과 MCP 서버 실행)이 돌린다. Grafana 조회가 401 이면 "
                    "`확인 필요` 로 보고하고 사람에게 `./scripts/grafana-sa-token.sh --keychain` 을 요청한다.",
    "cred": "자격 증명을 화면에 찍는 명령이다. 자격 증명은 그것을 쓰는 프로그램이 직접 읽는다. 값이 필요한 일은 사람에게 맡긴다.",
}

RAW = [  # 따옴표가 안 맞아 나누지 못한 명령에 쓴다
    ("keychain", re.compile(r"(^|[\s;&|(/])security\s")),
    ("env", re.compile(r"(^|[\s;&|(])(printenv|env\s*($|[|;&>]))")),
    ("k8s", re.compile(r"\bkubectl\b[^\n;&|]*\bsecrets?\b")),
    ("file", re.compile(r"\.tfvars\b(?!\.example)|\.tfstate\b|\btfplan|\bbackend\.hcl\b(?!\.example)|[~/]\.aws/|[~/]\.kube/")),
]


def respond(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def base(token):
    return token.rsplit("/", 1)[-1]


def drop_heredocs(cmd, quoted_only=False):
    """셸로 들어가지 않는 heredoc 의 본문(커밋 메시지 · PR 본문)은 명령이 아니다. 지운다.
    quoted_only: 구분자에 따옴표가 있는 것만 지운다(따옴표가 없으면 본문의 `$변수` 가 펼쳐진다)."""
    def repl(m):
        head = cmd[:m.start()].rsplit("\n", 1)[-1]
        last = re.split(r"[;&|(]", head)[-1].split()
        to_shell = bool(last) and base(last[0]) in SHELLS
        if to_shell or (quoted_only and not m.group(1)):
            return m.group(0)
        return "<<%s%s\n" % (m.group(2), m.group(3))
    return HEREDOC.sub(repl, cmd)


def tokenize(cmd):
    cmd = cmd.replace("\\\n", " ").replace("\n", " ; ")
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def is_separator(token):
    return bool(token) and all(c in "();<>|&" for c in token) and token not in REDIRECTS


def is_assignment(token):
    return re.fullmatch(r"[A-Za-z_]\w*=.*", token, re.S) is not None


def strip_prefix(seg):
    """앞의 환경 변수 대입 · 감싸는 명령 · `env A=b` 를 벗긴다. (남은 토큰, env 만 남았나)"""
    i = 0
    while i < len(seg):
        t = seg[i]
        if is_assignment(t) or t in ("!", "{", "do", "then", "else", "if", "while", "until"):
            i += 1
        elif base(t) in WRAPPERS:
            i += 1
            while i < len(seg) and (seg[i].startswith("-") or re.fullmatch(r"[\d.]+[smhd]?", seg[i])):
                i += 1
        elif base(t) == "env":
            i += 1
            while i < len(seg) and (seg[i].startswith("-") or is_assignment(seg[i])):
                i += 2 if seg[i] in ("-u", "--unset", "-C", "--chdir", "-S", "--split-string") else 1
            if i >= len(seg):
                return [], True
        else:
            break
    return seg[i:], False


# ── env: 변수 펼치기 ────────────────────────────────────────────────────
def secret_var(cmd):
    """작은따옴표 밖에서 펼쳐지는 비밀 이름의 변수. 같은 명령 안에서 먼저 만든 변수는 뺀다."""
    text = drop_heredocs(cmd, quoted_only=True)
    live, i, single, double = [], 0, False, False
    while i < len(text):                      # 작은따옴표 안과 `\$` 를 지운 글자열을 만든다
        c = text[i]
        if single:
            single = c != "'"
            live.append(" ")
        elif c == "\\" and i + 1 < len(text):
            live.append("  ")
            i += 1
        elif c == "'" and not double:
            single = True
            live.append(" ")
        else:
            if c == '"':
                double = not double
            live.append(c)
        i += 1
    live = "".join(live)
    defined = []                              # (이름, 이 위치부터 만든 변수로 본다)
    at = r"(?:^|[;&|(\n]|\b(?:do|then|else|while|until)\s)\s*"     # 명령이 시작하는 자리에서만 "만든 변수" 로 본다
    for m in re.finditer(at + r"(?:for|select)\s+([A-Za-z_]\w*)\s+in\b", live):
        defined.append((m.group(1), m.end()))
    for m in re.finditer(at + r"read\b([^\n;&|]*)", live):
        for name in re.findall(r"(?<![-\w])([A-Za-z_]\w*)", m.group(1)):
            defined.append((name, m.end()))
    for m in re.finditer(at + r"(?:local\s+|declare\s+(?:-\w+\s+)*|export\s+)?([A-Za-z_]\w*)=", live):
        end = re.search(r"[;\n&|]", live[m.end():])    # 대입문이 끝난 뒤부터. `X="$X"; echo $X` 는 봐주지 않는다
        if end:
            defined.append((m.group(1), m.end() + end.end()))
    for m in VAR_REF.finditer(live):
        name = m.group(1)
        if SECRET_NAME.search(name) and not any(n == name and pos <= m.start() for n, pos in defined):
            return name
    return None


# ── k8s ─────────────────────────────────────────────────────────────────
def kubectl_hit(args):
    positional, i = [], 0
    while i < len(args):
        t = args[i]
        if t == "--":
            break
        if t.startswith("-"):
            if t == "--raw" and i + 1 < len(args) and re.search(r"/secrets?(/|$|\?)", args[i + 1]):
                return ("k8s", "kubectl get --raw …/secrets")
            if t.startswith("--raw=") and re.search(r"/secrets?(/|$|\?)", t):
                return ("k8s", "kubectl get --raw …/secrets")
            i += 2 if t in KUBECTL_VALUE_FLAGS else 1
            continue
        positional.append(t)
        i += 1
    if not positional:
        return None
    verb = positional[0]
    if verb == "get":
        for word in positional[1:2] + [p for p in positional[2:] if "/" in p]:
            for kind in word.split(","):
                kind = kind.split("/", 1)[0].split(".", 1)[0].lower()
                if kind in SECRET_KINDS:
                    return ("k8s", "kubectl get %s" % word)
    if verb == "config" and positional[1:2] == ["view"] and any(a == "--raw" or a.startswith("--raw=") for a in args):
        return ("cred", "kubectl config view --raw")
    return None


# ── file ────────────────────────────────────────────────────────────────
def path_like(token):
    for part in [token] + token.split("=", 1)[1:]:
        part = part.lstrip("@<>")
        if part.endswith(".example") or part.endswith(".example.json"):
            continue
        if SECRET_PATH.search(part):
            return part
    return None


def file_hit(cmd_tokens):
    name, args = base(cmd_tokens[0]), cmd_tokens[1:]
    if name in NAME_ONLY:
        return None
    if name == "git":
        rest = [a for k, a in enumerate(args) if not (k and args[k - 1] in ("-C", "-c"))]
        sub = next((a for a in rest if not a.startswith("-")), "")
        if sub in GIT_NAME_ONLY:
            return None
    if name == "find" and not any(a in ("-exec", "-execdir", "-ok", "-okdir", "-delete") for a in args):
        return None
    if name in PATTERN_FIRST:
        explicit = any(a in ("-e", "-f", "--regexp", "--file", "--from-file") for a in args)
        if not explicit:
            for k, a in enumerate(args):
                if not a.startswith("-"):
                    args = args[:k] + args[k + 1:]
                    break
    for a in args:
        hit = path_like(a)
        if hit:
            return ("file", "%s … %s" % (name, hit))
    return None


# ── 한 조각 ─────────────────────────────────────────────────────────────
def segment_hit(seg):
    rest, env_only = strip_prefix(seg)
    if env_only:
        return ("env", "env")
    if not rest:
        return None
    # 셸 · 인터프리터에 넘긴 스크립트 파일
    shells_ahead = 0
    while shells_ahead < len(rest) and (base(rest[shells_ahead]) in SHELLS | {"source", "."}
                                        or (shells_ahead and rest[shells_ahead].startswith("-")
                                            and rest[shells_ahead] != "-c")):
        shells_ahead += 1
    target = rest[shells_ahead] if shells_ahead < len(rest) else ""
    syntax_only = "-n" in rest[:shells_ahead]          # `bash -n 스크립트` 는 실행하지 않는다
    if not syntax_only and any(target == s or target.endswith("/" + s) for s in TOKEN_SCRIPTS):
        return ("token-script", target)
    name, args = base(rest[0]), rest[1:]
    if name == "security":
        return ("keychain", "security %s" % (args[0] if args else ""))
    if name == "printenv":
        return ("env", "printenv")
    if name == "set" and not args:
        return ("env", "set")
    if name in ("export", "declare", "typeset", "readonly") and (not args or all(a.startswith("-") for a in args)
                                                                or any(re.fullmatch(r"-\w*p\w*", a) for a in args)):
        return ("env", name)
    flags = [a for k, a in enumerate(args) if not (k and re.fullmatch(r"-[opuUtgGO]", args[k - 1]))]
    if name == "ps" and any(re.fullmatch(r"-\w*E\w*", a) or re.fullmatch(r"[A-Za-z]*e[A-Za-z]*", a) for a in flags):
        return ("env", "ps (환경 출력)")
    if INTERPRETERS.fullmatch(name):
        for k, a in enumerate(args[:-1]):
            if a in ("-c", "-e", "-p", "--eval", "--print", "-E") and ENV_CODE.search(args[k + 1]):
                return ("env", "%s 로 환경 변수 읽기" % name)
    if name == "kubectl":
        return kubectl_hit(args)
    if name == "gh" and args[:2] == ["auth", "token"]:
        return ("cred", "gh auth token")
    if name == "gh" and args[:2] == ["auth", "status"] and any(a in ("-t", "--show-token") for a in args):
        return ("cred", "gh auth status --show-token")
    if name == "aws":
        words = [a for a in args if not a.startswith("-")]
        joined = " ".join(words)
        for pat in ("eks get-token", "ecr get-login-password", "ecr-public get-login-password",
                    "secretsmanager get-secret-value", "secretsmanager batch-get-secret-value",
                    "configure export-credentials", "sts get-session-token", "sts assume-role"):
            if pat in joined:
                return ("cred", "aws %s" % pat)
        if "configure get" in joined and SECRET_NAME.search(joined.split("configure get", 1)[1]):
            return ("cred", "aws configure get")
        if "ssm get-parameter" in joined and "--with-decryption" in args:
            return ("cred", "aws ssm get-parameter… --with-decryption")
    return file_hit(rest)


def find(cmd, depth=0):
    """(종류, 걸린 글자) 또는 None."""
    if depth > 4:
        return None
    if depth == 0:
        name = secret_var(cmd)
        if name:
            return ("env", "$%s" % name)
    stripped = drop_heredocs(cmd)
    try:
        tokens = tokenize(stripped)
    except ValueError:
        for kind, pat in RAW:
            m = pat.search(stripped)
            if m:
                return (kind, m.group(0).strip())
        return None
    segment, segments = [], []
    for t in tokens + [";"]:
        if is_separator(t):
            segments.append(segment)
            segment = []
        else:
            segment.append(t)
    for seg in segments:
        if not seg:
            continue
        got = segment_hit(seg)
        if got:
            return got
        for i, t in enumerate(seg):
            inner = []
            if i and seg[i - 1] == "-c" and any(base(x) in SHELLS for x in seg[:i]):
                inner.append(t)
            if i and base(seg[0]) == "eval":
                inner.append(t)
            for m in SUBST.finditer(t):
                inner.append(m.group(1) or m.group(2) or "")
            for text in inner:
                got = find(text, depth + 1)
                if got:
                    return got
    return None


def judge(cmd):
    """테스트가 부르는 입구. (종류, 걸린 글자, 사유) 또는 None."""
    got = find(cmd)
    if not got:
        return None
    kind, what = got
    reason = "비밀을 프롬프트로 꺼낼 수 있는 명령이라 막는다(`%s`). %s 다른 방법(스크립트 · 변수 · 다른 도구)으로 돌아가지 않는다." % (
        what, ALT[kind])
    return kind, what, reason


def main():
    data = json.load(sys.stdin)
    cmd = (data.get("tool_input") or {}).get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        sys.exit(0)
    got = judge(cmd)
    if got:
        if declog:
            declog.record("secret-read-gate", got[0], cmd)
        respond("deny", got[2])
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # 실패하면 승인을 묻는다. 허용으로 떨어지지 않는다.
        respond("ask", "Hook 이 명령을 판단하지 못했다(%s). 사람이 승인한다." % type(exc).__name__)
