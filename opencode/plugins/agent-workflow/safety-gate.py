#!/usr/bin/env python3
"""Shell policy for OpenCode's agent-workflow adapter.

Reads a JSON hook payload from stdin, auto-detects the harness format,
evaluates shell guardrails, and writes a JSON decision to stdout.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Any

# Decision severity ordering
DECISION_ALLOW = "allow"
DECISION_ASK = "ask"
DECISION_FORCE_ASK = "force_ask"
DECISION_DENY = "deny"

SEVERITY = {
    DECISION_ALLOW: 0,
    DECISION_ASK: 1,
    DECISION_FORCE_ASK: 2,
    DECISION_DENY: 3,
}

SUBPROCESS_TIMEOUT = 3
MAX_READ_BYTES = 512 * 1024

# AI attribution patterns for git commit messages
COAUTHOR_PREFIX_RE = re.compile(r"co-authored-by\s*:(.*)", re.IGNORECASE)
AI_EXPLICIT_RE = re.compile(
    r"\b(?:claude|gemini|antigravity|copilot|cursor|openai|anthropic|bot)\b",
    re.IGNORECASE,
)
AI_WORD_RE = re.compile(r"(?<!\.)\bai\b", re.IGNORECASE)
ANGLE_EMAIL_RE = re.compile(r"<[^>]*>")
AI_GENERATED_RE = re.compile(
    r"generated\s+(?:with|by)\b.*\b(claude|gemini|antigravity)\b",
    re.IGNORECASE,
)

# Local checkpoint commits that must be squashed before they leave the machine
WIP_SUBJECT_RE = re.compile(r"^\s*wip\s*:", re.IGNORECASE)

# Test files and the lines whose removal weakens them
TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$|Tests?\.(java|kt|cs)$"
)
ASSERTION_RE = re.compile(r"\b(assert\w*|expect|EXPECT_\w+|ASSERT_\w+|require\.\w+|should)\b")
SKIP_MARKER_RE = re.compile(
    r"@(pytest\.mark\.(skip|xfail)\w*|unittest\.skip\w*|Disabled|Ignore)\b"
    r"|\b(xit|xdescribe|t\.Skip)\(|\.skip\("
)

# MR/PR creation flags this workflow always passes
MR_CREATE_REQUIRED: dict[str, tuple[tuple[str, ...], list[tuple[str, tuple[str, ...]]]]] = {
    "glab": (("mr", "create"), [
        ("--assignee", ("--assignee", "-a")),
        ("--squash-before-merge", ("--squash-before-merge",)),
        ("--remove-source-branch", ("--remove-source-branch",)),
    ]),
    "gh": (("pr", "create"), [("--assignee", ("--assignee", "-a"))]),
}
CLI_REPO_VALUE_FLAGS = frozenset({"-R", "--repo"})

# High-confidence secret content patterns (checked against added diff lines / files)
SECRET_CONTENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private key header", re.compile(r"BEGIN [A-Z ]*PRIVATE KEY")),
    ("private_key field", re.compile(r'"private' + r'_key"\s*:\s*"')),
    ("GCP service account JSON", re.compile(r'"type":\s*"service' + r'_account"')),
    ("AWS access key ID", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GitLab personal access token", re.compile(r"glpat-[A-Za-z0-9_-]{10,}")),
    ("GitHub personal access token", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("Slack token", re.compile(r"xox[bp]-[A-Za-z0-9-]+")),
]

# Newly added/copied/renamed filenames that likely contain secrets
ENV_FILE_RE = re.compile(r"(^|/)\.env($|\.)", re.IGNORECASE)
ENV_ALLOWLIST_BASENAMES = frozenset({
    ".env.example",
    ".env.sample",
    ".env.template",
})
SECRET_FILENAME_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("PEM certificate/key file", re.compile(r"\.pem$", re.IGNORECASE)),
    ("PKCS#12 keystore file", re.compile(r"\.p12$", re.IGNORECASE)),
    ("key file", re.compile(r"\.key$", re.IGNORECASE)),
    ("service account JSON", re.compile(r"(^|/)service[_-]?account[^/]*\.json$", re.IGNORECASE)),
    ("credentials JSON", re.compile(r"(^|/)credentials[^/]*\.json$", re.IGNORECASE)),
    ("key JSON file", re.compile(r"(^|/)key(?:[-_.][^/]*)?\.json$", re.IGNORECASE)),
    (
        "secret key JSON file",
        re.compile(r"(^|/)(?:api|auth|gcp|service|private|secret)[_-]?key[^/]*\.json$", re.IGNORECASE),
    ),
]

# Shared/prod infra mutating subcommands
KUBECTL_MUTATING = frozenset({
    "apply", "delete", "patch", "edit", "replace",
    "scale", "cordon", "drain", "taint",
})
KUBECTL_ROLLOUT_MUTATING = frozenset({"restart", "undo", "pause", "resume"})
KUBECTL_GLOBAL_VALUE_FLAGS = frozenset({
    "-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user",
    "-s", "--server", "--token", "--as", "--as-group", "--as-uid",
    "--certificate-authority", "--client-certificate", "--client-key",
    "-v", "--v", "--request-timeout", "--cache-dir", "--tls-server-name",
})
KUBECTL_ALL_VALUE_FLAGS = KUBECTL_GLOBAL_VALUE_FLAGS | frozenset({
    "-f", "--filename", "-k", "--kustomize", "-p", "--patch", "--patch-file",
    "-o", "--output", "-l", "--selector", "--field-selector", "--field-manager",
    "--replicas", "-c", "--container", "--image", "--type", "--grace-period",
    "--timeout", "--from-literal", "--from-file", "--from-env-file",
    "--to-revision",
})

HELM_MUTATING = frozenset({
    "install", "upgrade", "uninstall", "rollback", "delete",
})
HELM_GLOBAL_VALUE_FLAGS = frozenset({
    "-n", "--namespace", "--kube-context", "--kubeconfig", "--kube-apiserver",
    "--kube-token", "--kube-as-user", "--kube-as-group", "--kube-ca-file",
    "--registry-config", "--repository-cache", "--repository-config",
    "--burst-limit", "--qps", "--kube-tls-server-name",
})
HELM_ALL_VALUE_FLAGS = HELM_GLOBAL_VALUE_FLAGS | frozenset({
    "-f", "--values", "--set", "--set-string", "--set-file", "--set-json",
    "--set-literal", "--version", "--repo", "--description", "--timeout",
    "--history-max", "-o", "--output", "--post-renderer",
})

TERRAFORM_MUTATING = frozenset({"apply", "destroy", "import", "taint"})
TERRAFORM_STATE_MUTATING = frozenset({"rm", "mv"})

# gcloud/gsutil: unknown commands ask; only recognised read-only verbs run without confirmation.
GCLOUD_RELEASE_TRACKS = frozenset({"alpha", "beta", "preview"})
GCLOUD_READ_ONLY_TOP_LEVEL = frozenset({"version", "info", "help", "topic", "cheat-sheet"})
GCLOUD_READ_ONLY_VERBS = frozenset({
    "list", "describe", "get", "read", "tail", "ls", "cat", "du", "hash", "stat",
    "sign-url", "access", "wait", "log", "search",
})
GCLOUD_READ_ONLY_PREFIXES = ("get-", "list-", "describe-", "print-", "search-")
GCLOUD_MUTATING_VERBS = frozenset({
    "create", "delete", "update", "deploy", "remove", "add", "set", "unset", "patch",
    "replace", "apply", "import", "export", "copy", "move", "rename", "restore",
    "rollback", "reset", "restart", "start", "stop", "suspend", "resume", "resize",
    "enable", "disable", "undelete", "destroy", "cancel", "publish", "submit", "call",
    "execute", "run", "ssh", "scp", "ack", "seek", "pull", "purge", "trigger",
    "promote", "abandon", "approve", "reject", "migrate", "upgrade", "failover",
    "clone", "rotate", "revoke", "grant", "upload", "write", "rm", "mv", "cp", "rsync",
    "snapshot", "drain",
})
GCLOUD_MUTATING_PREFIXES = (
    "add-", "remove-", "set-", "update-", "create-", "delete-", "attach-", "detach-",
    "enable-", "disable-", "import-", "export-", "recreate-", "abandon-", "drain-", "resize-",
)
# Longest read-only command path we allow, counting the group: `iam service-accounts keys list`.
GCLOUD_COMMAND_PATH_MAX = 4
GCLOUD_GLOBAL_VALUE_FLAGS = frozenset({
    "--account", "--billing-project", "--configuration", "--flags-file", "--flatten",
    "--format", "--project", "--verbosity", "--impersonate-service-account",
    "--access-token-file", "--trace-token", "--filter", "--limit", "--page-size",
    "--sort-by", "--region", "--zone", "--location",
})
GSUTIL_GLOBAL_VALUE_FLAGS = frozenset({"-h", "-i", "-o", "-u"})
GSUTIL_READ_ONLY = frozenset({"ls", "cat", "du", "stat", "hash", "version", "help", "signurl"})
GSUTIL_CONFIG_GROUPS = frozenset({
    "acl", "defacl", "iam", "cors", "lifecycle", "logging", "versioning", "web", "label",
    "retention", "notification", "kms", "defstorageclass", "ubla", "pap", "rpo", "hmac",
    "autoclass", "bucketpolicyonly", "requesterpays",
})
# Value-taking flags of `gsutil cp/rsync/mv` and `gcloud storage cp/rsync/mv`
STORAGE_COPY_VALUE_FLAGS = frozenset({
    "-a", "-j", "-z", "-L", "-s", "-x", "-y",
    "--manifest-path", "--storage-class", "--canned-acl", "--predefined-acl",
    "--gzip-in-flight", "--gzip-local", "--decryption-keys", "--encryption-key",
    "--cache-control", "--content-disposition", "--content-encoding", "--content-language",
    "--content-type", "--custom-time", "--custom-contexts", "--custom-contexts-file",
    "--custom-metadata", "--additional-headers", "--content-md5", "--if-generation-match",
    "--if-metageneration-match", "--retain-until", "--retention-mode", "--exclude",
})
STORAGE_STDIN_FLAGS = frozenset({"-I", "--read-paths-from-stdin"})
CLOUD_URL_RE = re.compile(r"^(gs|s3)://", re.IGNORECASE)

# Git global options that consume a separate argument
GIT_GLOBAL_VALUE_FLAGS = frozenset({
    "-C", "-c", "--git-dir", "--work-tree", "--namespace",
    "--super-prefix", "--config-env",
})

# Wrapper flags and shell control keywords
SUDO_SHORT_VALUE_FLAGS = frozenset({"u", "g", "p", "C", "h", "r", "t", "T", "U", "D", "R"})
SUDO_LONG_VALUE_FLAGS = frozenset({
    "--user", "--group", "--prompt", "--close-from", "--host", "--role",
    "--type", "--command-timeout", "--other-user", "--chdir", "--chroot",
})
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
HUNK_HEADER_RE = re.compile(r"^(@{2,}) ")
SHELL_CONTROL_KEYWORDS = frozenset({
    "{", "}", "!", "if", "then", "elif", "else", "do", "while", "until",
})
SHELL_BINARIES = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
TMP_FORBIDDEN_CHARS = frozenset({"$", "`", "{", "}", "*", "?", "["})


@dataclass
class Decision:
    level: str = DECISION_ALLOW
    reason: str = ""

    def escalate(self, level: str, reason: str) -> None:
        if SEVERITY[level] > SEVERITY[self.level]:
            self.level = level
            self.reason = reason


@dataclass
class CommandSegment:
    tokens: list[str] = field(default_factory=list)
    heredocs: list[str] = field(default_factory=list)
    stdin_files: list[str] = field(default_factory=list)
    kind: str = "cmd"  # "cmd", "push_scope", or "pop_scope"


@dataclass
class GitContext:
    repo_dir: str
    git_dir: str = ""
    work_tree: str = ""
    hooks_path_override: bool = False
    _toplevel_cached: str | None = field(default=None, init=False, repr=False)

    def toplevel(self) -> str:
        if self._toplevel_cached is None:
            proc = _run_git(
                self.repo_dir,
                ["rev-parse", "--show-toplevel"],
                git_dir=self.git_dir,
                work_tree=self.work_tree,
            )
            if proc and proc.returncode == 0 and proc.stdout.strip():
                self._toplevel_cached = os.path.realpath(proc.stdout.strip())
            else:
                self._toplevel_cached = ""
        return self._toplevel_cached

    def key(self) -> tuple[str, ...]:
        top = self.toplevel()
        if top:
            return ("repo", top)
        rd = os.path.realpath(self.repo_dir) if self.repo_dir and os.path.exists(self.repo_dir) else self.repo_dir
        gd = os.path.realpath(self.git_dir) if self.git_dir and os.path.exists(self.git_dir) else self.git_dir
        wt = os.path.realpath(self.work_tree) if self.work_tree and os.path.exists(self.work_tree) else self.work_tree
        return ("raw", rd, gd, wt)


@dataclass
class PendingGitAdd:
    add_all: bool = False
    force_all: bool = False
    add_update_only: bool = False
    paths: list[str] = field(default_factory=list)
    force_paths: list[str] = field(default_factory=list)
    moved_dsts: list[str] = field(default_factory=list)
    moved_srcs: list[str] = field(default_factory=list)


def _read_heredoc_delim(text: str, pos: int) -> tuple[str, bool, bool, int]:
    """Read heredoc delimiter after '<<' at pos.

    Returns (delim, strip_tabs, is_quoted, new_pos).
    """
    n = len(text)
    i = pos
    strip_tabs = False
    is_quoted = False
    if i < n and text[i] == "-":
        strip_tabs = True
        i += 1
    while i < n and text[i] in (" ", "\t"):
        i += 1
    delim_chars: list[str] = []
    while i < n and text[i] not in (" ", "\t", "\r", "\n", ";", "|", "&", "(", ")", "<", ">"):
        dc = text[i]
        if dc == "\\" and i + 1 < n:
            is_quoted = True
            delim_chars.append(text[i + 1])
            i += 2
        elif dc in ("'", '"'):
            is_quoted = True
            q = dc
            i += 1
            while i < n and text[i] != q:
                delim_chars.append(text[i])
                i += 1
            if i < n:
                i += 1
        else:
            delim_chars.append(dc)
            i += 1
    return "".join(delim_chars), strip_tabs, is_quoted, i


def _extract_backtick(text: str, start: int) -> tuple[str, int]:
    """Extract content inside `...` starting at the opening backtick index."""
    n = len(text)
    i = start + 1
    buf: list[str] = []
    while i < n and text[i] != "`":
        if text[i] == "\\" and i + 1 < n:
            buf.append(text[i + 1])
            i += 2
        else:
            buf.append(text[i])
            i += 1
    if i < n:
        i += 1
    return "".join(buf), i


def _extract_cmd_subst(text: str, start: int, _depth: int = 0) -> tuple[str, int]:
    """Extract content inside $(...) or <(...) starting at the '(' index.

    Recursively handles nested $(...) inside double quotes with fresh quote state.
    Returns (inner_content, next_index_after_closing_paren).
    """
    n = len(text)
    i = start + 1
    if _depth > 16:
        return text[i:], n

    depth = 1
    in_single = False
    in_double = False
    at_tok_start = True
    buf: list[str] = []
    pending_heredocs: list[tuple[str, bool]] = []

    while i < n and depth > 0:
        ch = text[i]
        if in_single:
            buf.append(ch)
            if ch == "'":
                in_single = False
                at_tok_start = False
            i += 1
            continue

        if in_double:
            if ch == "\\" and i + 1 < n:
                buf.append(ch)
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_double = False
                at_tok_start = False
                buf.append(ch)
                i += 1
                continue
            if ch == "$" and i + 1 < n and text[i + 1] == "(":
                inner, i = _extract_cmd_subst(text, i + 1, _depth + 1)
                buf.append("$(" + inner + ")")
                continue
            if ch == "`":
                inner, i = _extract_backtick(text, i)
                buf.append("`" + inner + "`")
                continue
            buf.append(ch)
            i += 1
            continue

        # Unquoted inside $(...)
        if ch == "#" and at_tok_start:
            nl = text.find("\n", i)
            if nl == -1:
                buf.append(text[i:])
                i = n
            else:
                buf.append(text[i:nl])
                i = nl
            continue

        if ch == "\n" and pending_heredocs:
            buf.append(ch)
            i += 1
            at_tok_start = True
            while pending_heredocs and i < n:
                delim, strip_tabs = pending_heredocs.pop(0)
                while i < n:
                    nl = text.find("\n", i)
                    if nl == -1:
                        line = text[i:]
                        buf.append(line)
                        i = n
                    else:
                        line = text[i:nl]
                        buf.append(line)
                        buf.append("\n")
                        i = nl + 1
                    candidate = line.lstrip("\t") if strip_tabs else line
                    if candidate == delim:
                        break
            continue

        if ch == "<" and i + 1 < n and text[i + 1] == "<" and not (i + 2 < n and text[i + 2] == "<"):
            delim, strip_tabs, _quoted, new_i = _read_heredoc_delim(text, i + 2)
            buf.append(text[i:new_i])
            if delim:
                pending_heredocs.append((delim, strip_tabs))
            i = new_i
            at_tok_start = True
            continue

        if ch == "$" and i + 1 < n and text[i + 1] == "(":
            inner, i = _extract_cmd_subst(text, i + 1, _depth + 1)
            buf.append("$(" + inner + ")")
            at_tok_start = False
            continue

        if ch == "`":
            inner, i = _extract_backtick(text, i)
            buf.append("`" + inner + "`")
            at_tok_start = False
            continue

        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(text[i + 1])
            if text[i + 1] != "\n":
                at_tok_start = False
            i += 2
            continue
        if ch == "'":
            in_single = True
            at_tok_start = False
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_double = True
            at_tok_start = False
            buf.append(ch)
            i += 1
            continue
        if ch == "(":
            depth += 1
            at_tok_start = True
            buf.append(ch)
            i += 1
            continue
        if ch == ")":
            depth -= 1
            if depth == 0:
                i += 1
                break
            at_tok_start = True
            buf.append(ch)
            i += 1
            continue
        at_tok_start = ch in (" ", "\t", "\r", "\n", ";", "&", "|")
        buf.append(ch)
        i += 1

    return "".join(buf), i


def _extract_unquoted_heredoc_substs(body: str) -> list[str]:
    """Extract $(...) and `...` command substitutions from an unquoted heredoc body."""
    found: list[str] = []
    n = len(body)
    i = 0
    while i < n:
        ch = body[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "$" and i + 1 < n and body[i + 1] == "(":
            inner, i = _extract_cmd_subst(body, i + 1)
            found.append(inner)
            continue
        if ch == "`":
            inner, i = _extract_backtick(body, i)
            found.append(inner)
            continue
        i += 1
    return found


def parse_shell_segments(command: str, _depth: int = 0) -> list[CommandSegment]:
    """Split a shell command string into individual command segments.

    Respects single/double/ANSI-C quotes, comments, redirections, grouping,
    heredocs, and recursively extracts nested command substitutions.
    """
    if not command or _depth > 6:
        return []

    segments: list[CommandSegment] = []
    nested_commands: list[str] = []

    current_seg = CommandSegment()
    current_tok: list[str] = []
    has_tok = False
    discard_next_token = False
    herestring_next_token = False
    stdin_file_next_token = False
    # Pending heredocs on the current line: (delimiter, strip_tabs, is_quoted, target_segment)
    pending_heredocs: list[tuple[str, bool, bool, CommandSegment]] = []

    def flush_token() -> None:
        nonlocal has_tok, discard_next_token, herestring_next_token, stdin_file_next_token
        if has_tok:
            val = "".join(current_tok)
            current_tok.clear()
            has_tok = False
            if herestring_next_token:
                current_seg.heredocs.append(val)
                herestring_next_token = False
            elif stdin_file_next_token:
                current_seg.stdin_files.append(val)
                stdin_file_next_token = False
            elif discard_next_token:
                discard_next_token = False
            else:
                current_seg.tokens.append(val)

    def flush_segment() -> None:
        nonlocal current_seg, discard_next_token, herestring_next_token, stdin_file_next_token
        flush_token()
        discard_next_token = False
        herestring_next_token = False
        stdin_file_next_token = False
        if current_seg.tokens or current_seg.heredocs or current_seg.stdin_files:
            segments.append(current_seg)
            current_seg = CommandSegment()

    def handle_fd_or_flush() -> str | None:
        nonlocal has_tok
        if has_tok:
            tok_str = "".join(current_tok)
            if tok_str.isdigit():
                current_tok.clear()
                has_tok = False
                return tok_str
            flush_token()
        return None

    n = len(command)
    i = 0

    while i < n:
        ch = command[i]

        # Newline ends the current command segment and consumes any pending heredocs
        if ch == "\n":
            flush_segment()
            i += 1
            while pending_heredocs and i < n:
                delim, strip_tabs, is_quoted, target_seg = pending_heredocs.pop(0)
                body_lines: list[str] = []
                while i < n:
                    nl = command.find("\n", i)
                    if nl == -1:
                        line = command[i:]
                        i = n
                    else:
                        line = command[i:nl]
                        i = nl + 1
                    candidate = line.lstrip("\t") if strip_tabs else line
                    if candidate == delim:
                        break
                    body_lines.append(line)
                body = "\n".join(body_lines)
                target_seg.heredocs.append(body)
                if not is_quoted:
                    nested_commands.extend(_extract_unquoted_heredoc_substs(body))
            continue

        # Whitespace separates tokens
        if ch in (" ", "\t", "\r"):
            flush_token()
            i += 1
            continue

        # Shell comment at token boundary
        if ch == "#" and not has_tok:
            nl = command.find("\n", i)
            if nl == -1:
                break
            i = nl
            continue

        # Command separators: ;, &&, ||, |&, |, & (and &> / &>> redirections)
        if ch == ";":
            flush_segment()
            i += 1
            continue

        if ch == "&":
            if i + 1 < n and command[i + 1] == "&":
                flush_segment()
                i += 2
                continue
            if i + 1 < n and command[i + 1] == ">":
                flush_token()
                i += 3 if (i + 2 < n and command[i + 2] == ">") else 2
                discard_next_token = True
                continue
            flush_segment()
            i += 1
            continue

        if ch == "|":
            flush_segment()
            if i + 1 < n and command[i + 1] in ("|", "&"):
                i += 2
            else:
                i += 1
            continue

        # Subshell / grouping parens always delimit commands and scope cwd
        if ch == "(":
            flush_segment()
            segments.append(CommandSegment(kind="push_scope"))
            i += 1
            continue
        if ch == ")":
            flush_segment()
            segments.append(CommandSegment(kind="pop_scope"))
            i += 1
            continue

        # Process substitution <(cmd) or >(cmd)
        if ch in ("<", ">") and i + 1 < n and command[i + 1] == "(":
            flush_token()
            inner, i = _extract_cmd_subst(command, i + 1)
            nested_commands.append(inner)
            continue

        # Heredoc << / <<- and here-string <<<
        if ch == "<" and i + 1 < n and command[i + 1] == "<":
            handle_fd_or_flush()
            if i + 2 < n and command[i + 2] == "<":
                i += 3
                herestring_next_token = True
                continue
            delim, strip_tabs, is_quoted, i = _read_heredoc_delim(command, i + 2)
            if delim:
                pending_heredocs.append((delim, strip_tabs, is_quoted, current_seg))
            continue

        # Unquoted redirections: >, >>, >|, >&, <, <>, <&
        if ch in (">", "<"):
            fd = handle_fd_or_flush()
            if ch == ">" and i + 1 < n and command[i + 1] in (">", "|", "&"):
                op2 = command[i + 1]
                i += 2
                if op2 == "&" and i < n and command[i] == "-":
                    i += 1
                else:
                    discard_next_token = True
            elif ch == "<" and i + 1 < n and command[i + 1] in (">", "&"):
                op2 = command[i + 1]
                i += 2
                if op2 == "&" and i < n and command[i] == "-":
                    i += 1
                else:
                    discard_next_token = True
            else:
                i += 1
                if ch == "<" and fd in (None, "0"):
                    stdin_file_next_token = True
                else:
                    discard_next_token = True
            continue

        # ANSI-C quoting: $'...'
        if ch == "$" and i + 1 < n and command[i + 1] == "'":
            has_tok = True
            i += 2
            while i < n and command[i] != "'":
                if command[i] == "\\" and i + 1 < n:
                    nxt = command[i + 1]
                    if nxt == "n":
                        current_tok.append("\n")
                    elif nxt == "t":
                        current_tok.append("\t")
                    elif nxt == "r":
                        current_tok.append("\r")
                    else:
                        current_tok.append(nxt)
                    i += 2
                else:
                    current_tok.append(command[i])
                    i += 1
            if i < n:
                i += 1
            continue

        # Command substitution: $(...)
        if ch == "$" and i + 1 < n and command[i + 1] == "(":
            has_tok = True
            inner, i = _extract_cmd_subst(command, i + 1)
            current_tok.append("$(" + inner + ")")
            nested_commands.append(inner)
            continue

        # Backtick command substitution: `...`
        if ch == "`":
            has_tok = True
            inner, i = _extract_backtick(command, i)
            current_tok.append("`" + inner + "`")
            nested_commands.append(inner)
            continue

        # Single-quoted string (literal, no expansion)
        if ch == "'":
            has_tok = True
            i += 1
            while i < n and command[i] != "'":
                current_tok.append(command[i])
                i += 1
            if i < n:
                i += 1
            continue

        # Double-quoted string (allows $(...) and `...`)
        if ch == '"':
            has_tok = True
            i += 1
            while i < n and command[i] != '"':
                dc = command[i]
                if dc == "\\" and i + 1 < n:
                    nxt = command[i + 1]
                    if nxt in ('"', "\\", "$", "`"):
                        current_tok.append(nxt)
                    elif nxt == "\n":
                        pass
                    else:
                        current_tok.append("\\" + nxt)
                    i += 2
                elif dc == "$" and i + 1 < n and command[i + 1] == "(":
                    inner, i = _extract_cmd_subst(command, i + 1)
                    current_tok.append("$(" + inner + ")")
                    nested_commands.append(inner)
                elif dc == "`":
                    inner, i = _extract_backtick(command, i)
                    current_tok.append("`" + inner + "`")
                    nested_commands.append(inner)
                else:
                    current_tok.append(dc)
                    i += 1
            if i < n:
                i += 1
            continue

        # Backslash escape outside quotes (line continuation \\\n does not start a token)
        if ch == "\\" and i + 1 < n:
            nxt = command[i + 1]
            if nxt != "\n":
                has_tok = True
                current_tok.append(nxt)
            i += 2
            continue

        # Regular character
        has_tok = True
        current_tok.append(ch)
        i += 1

    flush_segment()

    for nested in nested_commands:
        segments.append(CommandSegment(kind="push_scope"))
        segments.extend(parse_shell_segments(nested, _depth + 1))
        segments.append(CommandSegment(kind="pop_scope"))

    return segments


def strip_command_wrappers(tokens: list[str]) -> tuple[list[str], bool]:
    """Strip leading control keywords, env assignments, and wrapper commands.

    Returns (stripped_tokens, tmpdir_was_mutated).
    """
    work = list(tokens)
    idx = 0
    tmpdir_assigned = False

    while idx < len(work):
        tok = work[idx]
        if tok in SHELL_CONTROL_KEYWORDS:
            idx += 1
            continue

        if ENV_ASSIGN_RE.match(tok):
            if tok.startswith(("TMPDIR=", "TMPDIR+=")):
                tmpdir_assigned = True
            idx += 1
            continue

        base = os.path.basename(tok)
        if base == "sudo":
            idx += 1
            while idx < len(work) and work[idx].startswith("-"):
                flag = work[idx]
                if flag == "--":
                    idx += 1
                    break
                if flag in SUDO_LONG_VALUE_FLAGS:
                    idx += 2 if idx + 1 < len(work) else 1
                    continue
                if flag.startswith("--"):
                    idx += 1
                    continue
                # Short flag or combined short flag cluster (e.g. -Eu root, -Euroot)
                flags_part = flag[1:]
                consumed_next = False
                for idx_ch, ch in enumerate(flags_part):
                    if ch in SUDO_SHORT_VALUE_FLAGS:
                        if idx_ch == len(flags_part) - 1 and idx + 1 < len(work):
                            consumed_next = True
                        break
                idx += 2 if consumed_next else 1
            continue

        if base == "env":
            idx += 1
            while idx < len(work):
                flag = work[idx]
                if flag == "--":
                    idx += 1
                    break
                if flag == "-":
                    tmpdir_assigned = True
                    idx += 1
                    continue
                if flag.startswith("--"):
                    if flag == "--ignore-environment":
                        tmpdir_assigned = True
                        idx += 1
                    elif flag == "--split-string" and idx + 1 < len(work):
                        spliced = [t for subseg in parse_shell_segments(work[idx + 1]) for t in subseg.tokens]
                        work = work[:idx] + spliced + work[idx + 2:]
                    elif flag.startswith("--split-string="):
                        payload = flag.split("=", 1)[1]
                        spliced = [t for subseg in parse_shell_segments(payload) for t in subseg.tokens]
                        work = work[:idx] + spliced + work[idx + 1:]
                    elif flag == "--unset" and idx + 1 < len(work):
                        if work[idx + 1] == "TMPDIR":
                            tmpdir_assigned = True
                        idx += 2
                    elif flag.startswith("--unset="):
                        if flag.split("=", 1)[1] == "TMPDIR":
                            tmpdir_assigned = True
                        idx += 1
                    elif flag == "--chdir" and idx + 1 < len(work):
                        idx += 2
                    else:
                        idx += 1
                    continue
                if flag.startswith("-") and len(flag) > 1:
                    flags_part = flag[1:]
                    spliced_now = False
                    step = 1
                    for idx_ch, ch in enumerate(flags_part):
                        if ch == "i":
                            tmpdir_assigned = True
                        elif ch == "S":
                            rest = flags_part[idx_ch + 1:]
                            if rest:
                                payload = rest
                                consume = 1
                            elif idx + 1 < len(work):
                                payload = work[idx + 1]
                                consume = 2
                            else:
                                payload = ""
                                consume = 1
                            spliced = [t for subseg in parse_shell_segments(payload) for t in subseg.tokens]
                            work = work[:idx] + spliced + work[idx + consume:]
                            spliced_now = True
                            break
                        elif ch == "u":
                            rest = flags_part[idx_ch + 1:]
                            if rest:
                                if rest == "TMPDIR":
                                    tmpdir_assigned = True
                            elif idx + 1 < len(work):
                                if work[idx + 1] == "TMPDIR":
                                    tmpdir_assigned = True
                                step = 2
                            break
                        elif ch == "C":
                            rest = flags_part[idx_ch + 1:]
                            if not rest and idx + 1 < len(work):
                                step = 2
                            break
                    if not spliced_now:
                        idx += step
                    continue
                if ENV_ASSIGN_RE.match(flag):
                    if flag.startswith(("TMPDIR=", "TMPDIR+=")):
                        tmpdir_assigned = True
                    idx += 1
                    continue
                break
            continue

        if base in ("command", "builtin", "nohup", "time", "exec"):
            idx += 1
            while idx < len(work) and work[idx].startswith("-"):
                flag = work[idx]
                idx += 1
                if flag == "--":
                    break
                if base == "exec" and flag == "-a" and idx < len(work):
                    idx += 1
            continue

        break

    return work[idx:], tmpdir_assigned


def _run_git(
    repo_dir: str,
    args: list[str],
    git_dir: str = "",
    work_tree: str = "",
    no_color: bool = False,
) -> subprocess.CompletedProcess[str] | None:
    cmd = ["git"]
    if repo_dir:
        if not os.path.isdir(repo_dir):
            return None
        cmd.extend(["-C", repo_dir])
    if git_dir:
        cmd.extend(["--git-dir", git_dir])
    if work_tree:
        cmd.extend(["--work-tree", work_tree])
    if no_color:
        cmd.extend(["-c", "color.ui=never", "-c", "color.diff=never"])
    cmd.extend(args)

    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=SUBPROCESS_TIMEOUT,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None


def _check_secret_in_text(text: str) -> str | None:
    for label, pattern in SECRET_CONTENT_PATTERNS:
        if pattern.search(text):
            return f"Potential leaked secret detected ({label})"
    return None


def _check_secret_in_diff(diff_text: str) -> str | None:
    """Scan added lines in unified or combined (--cc) diff text for high-confidence secret patterns."""
    n_parents = 0
    for line in diff_text.splitlines():
        if line.startswith(("diff --git ", "diff --cc ", "diff --combined ", "commit ")):
            n_parents = 0
            continue
        m = HUNK_HEADER_RE.match(line)
        if m:
            n_parents = len(m.group(1)) - 1
            continue
        if n_parents > 0 and len(line) >= n_parents and line[:n_parents] == "+" * n_parents:
            hit = _check_secret_in_text(line[n_parents:])
            if hit:
                return hit
    return None


def _check_secret_in_filenames(filenames: list[str]) -> str | None:
    """Check newly added/copied/renamed filenames for secret file patterns."""
    for raw_name in filenames:
        path = raw_name.strip("\r\n").replace("\\", "/")
        if not path:
            continue
        basename = os.path.basename(path).lower()
        if ENV_FILE_RE.search(path) and basename not in ENV_ALLOWLIST_BASENAMES:
            return f"Secret environment file detected in diff ({os.path.basename(path)})"
        for label, pattern in SECRET_FILENAME_PATTERNS:
            if pattern.search(path):
                return f"Potential secret file detected in diff ({label}: {os.path.basename(path)})"
    return None


def _scan_git_diff_and_names(
    ctx: GitContext,
    name_args: list[str],
    diff_args: list[str],
) -> str | None:
    names_proc = _run_git(
        ctx.repo_dir,
        name_args,
        git_dir=ctx.git_dir,
        work_tree=ctx.work_tree,
        no_color=True,
    )
    if names_proc and names_proc.returncode == 0:
        hit = _check_secret_in_filenames([n for n in names_proc.stdout.split("\0") if n])
        if hit:
            return hit
    elif "--require-scan" in sys.argv[1:]:
        return "Git filename scan failed"

    diff_proc = _run_git(
        ctx.repo_dir,
        diff_args,
        git_dir=ctx.git_dir,
        work_tree=ctx.work_tree,
        no_color=True,
    )
    if diff_proc and diff_proc.returncode == 0:
        hit = _check_secret_in_diff(diff_proc.stdout)
        if hit:
            return hit
    elif "--require-scan" in sys.argv[1:]:
        return "Git content scan failed"

    return None


def _scan_working_tree_file(base_dir: str, rel_or_abs: str) -> str | None:
    """Check a working-tree file's name and content for secrets."""
    hit = _check_secret_in_filenames([rel_or_abs])
    if hit:
        return hit

    full_path = rel_or_abs if os.path.isabs(rel_or_abs) else os.path.join(base_dir, rel_or_abs)
    try:
        if not os.path.isfile(full_path):
            return None
        with open(full_path, "rb") as fh:
            raw = fh.read(MAX_READ_BYTES)
        if b"\x00" in raw:
            return None
        return _check_secret_in_text(raw.decode("utf-8", errors="replace"))
    except OSError:
        return None


def _has_git_head(ctx: GitContext) -> bool:
    proc = _run_git(ctx.repo_dir, ["rev-parse", "--verify", "--quiet", "HEAD"], ctx.git_dir, ctx.work_tree)
    return bool(proc and proc.returncode == 0)


def _toplevel_ctx(ctx: GitContext) -> GitContext:
    top = ctx.toplevel()
    if top and not ctx.work_tree:
        tctx = GitContext(top, ctx.git_dir, ctx.work_tree, ctx.hooks_path_override)
        tctx._toplevel_cached = top
        return tctx
    return ctx


def _scan_untracked_files(
    ctx: GitContext,
    pathspecs: list[str] | None = None,
    include_ignored: bool = False,
) -> str | None:
    scan_ctx = _toplevel_ctx(ctx)
    base_dir = scan_ctx.work_tree or scan_ctx.repo_dir
    if not base_dir or not os.path.isdir(base_dir):
        return None

    args = ["ls-files", "--others"]
    if not include_ignored:
        args.append("--exclude-standard")
    args.append("-z")
    if pathspecs:
        args.append("--")
        args.extend(pathspecs)

    proc = _run_git(scan_ctx.repo_dir, args, git_dir=scan_ctx.git_dir, work_tree=scan_ctx.work_tree)
    if proc and proc.returncode == 0:
        for rel in proc.stdout.split("\0"):
            if not rel:
                continue
            hit = _scan_working_tree_file(base_dir, rel)
            if hit:
                return hit

    return None


def _scan_worktree_diff(ctx: GitContext, has_head: bool, pathspecs: list[str] | None = None) -> str | None:
    base_ref = ["HEAD"] if has_head else []
    tail = ["--", *pathspecs] if pathspecs else []
    return _scan_git_diff_and_names(
        ctx,
        ["diff", *base_ref, "--name-only", "--diff-filter=ACR", "--no-renames", "-z", *tail],
        ["diff", *base_ref, "--no-ext-diff", "--no-textconv", "-U0", *tail],
    )


def _scan_git_commit_secrets(
    ctx: GitContext,
    include_all: bool,
    pathspecs: list[str],
    pending_add: PendingGitAdd | None,
) -> str | None:
    """Scan staged changes, -a/--all working tree diffs, commit pathspecs, and prior git add/mv targets."""
    hit = _scan_git_diff_and_names(
        ctx,
        ["diff", "--cached", "--name-only", "--diff-filter=ACR", "--no-renames", "-z"],
        ["diff", "--cached", "--no-ext-diff", "--no-textconv", "-U0"],
    )
    if hit:
        return hit

    has_head = _has_git_head(ctx)
    top_ctx = _toplevel_ctx(ctx)

    scan_all_tracked = include_all or bool(pending_add and (pending_add.add_all or pending_add.add_update_only))
    if scan_all_tracked:
        hit = _scan_worktree_diff(top_ctx, has_head)
        if hit:
            return hit

    if pending_add:
        if pending_add.moved_dsts:
            hit = _check_secret_in_filenames(pending_add.moved_dsts)
            if hit:
                return hit

        explicit_paths = pending_add.paths + pending_add.force_paths + pending_add.moved_srcs
        if not scan_all_tracked and explicit_paths:
            hit = _scan_worktree_diff(top_ctx, has_head, explicit_paths)
            if hit:
                return hit

        if pending_add.add_all:
            hit = _scan_untracked_files(top_ctx, include_ignored=pending_add.force_all)
            if hit:
                return hit
        elif pending_add.paths:
            hit = _scan_untracked_files(top_ctx, pending_add.paths, include_ignored=False)
            if hit:
                return hit

        if pending_add.force_paths and not pending_add.force_all:
            hit = _scan_untracked_files(top_ctx, pending_add.force_paths, include_ignored=True)
            if hit:
                return hit

    if pathspecs:
        hit = _scan_worktree_diff(ctx, has_head, pathspecs)
        if hit:
            return hit

    return None


def _scan_git_push_range(ctx: GitContext, range_args: list[str]) -> str | None:
    return _scan_git_diff_and_names(
        ctx,
        ["log", "--cc", "--format=", "--name-only", "--diff-filter=ACR", "--no-renames", "-z", *range_args],
        ["log", "--cc", "-p", "--no-ext-diff", "--no-textconv", "-U0", *range_args],
    )


def _push_ref_range(ctx: GitContext, ref: str) -> list[str] | None:
    """Return the rev-list args for commits on `ref` that the remote does not have yet."""
    ref_check = _run_git(ctx.repo_dir, ["rev-parse", "--verify", "--quiet", ref], ctx.git_dir, ctx.work_tree)
    if not ref_check or ref_check.returncode != 0:
        return None

    upstream_expr = "@{u}" if ref == "HEAD" else f"{ref}@{{u}}"
    upstream = _run_git(ctx.repo_dir, ["rev-parse", "--verify", "--quiet", upstream_expr], ctx.git_dir, ctx.work_tree)
    if upstream and upstream.returncode == 0:
        return [ref, "--not", upstream_expr, "--remotes"]
    unpushed = _run_git(
        ctx.repo_dir,
        ["rev-list", "--max-count=1", ref, "--not", "--remotes"],
        ctx.git_dir,
        ctx.work_tree,
    )
    if unpushed and unpushed.returncode == 0:
        if unpushed.stdout.strip():
            return [ref, "--not", "--remotes"]
        remotes = _run_git(ctx.repo_dir, ["rev-list", "--max-count=1", "--remotes"], ctx.git_dir, ctx.work_tree)
        if remotes and remotes.returncode == 0 and remotes.stdout.strip():
            return None
    return [ref]


def _push_ranges(
    ctx: GitContext,
    push_all: bool = False,
    target_refs: list[str] | None = None,
    has_explicit_refspecs: bool = False,
) -> list[list[str]]:
    """Rev-list args covering every unpushed commit a git push would send (merges and non-HEAD refs too)."""
    if push_all:
        unpushed = _run_git(
            ctx.repo_dir,
            ["rev-list", "--max-count=1", "--branches", "--not", "--remotes"],
            ctx.git_dir,
            ctx.work_tree,
        )
        if unpushed and unpushed.returncode == 0:
            if unpushed.stdout.strip():
                return [["--branches", "--not", "--remotes"]]
            remotes = _run_git(ctx.repo_dir, ["rev-list", "--max-count=1", "--remotes"], ctx.git_dir, ctx.work_tree)
            if remotes and remotes.returncode == 0 and remotes.stdout.strip():
                return []
        return [["--branches"]]

    refs = (target_refs or []) if has_explicit_refspecs else ["HEAD"]
    ranges = []
    for ref in refs:
        rng = _push_ref_range(ctx, ref)
        if rng:
            ranges.append(rng)
    return ranges


def _scan_git_push_secrets(ctx: GitContext, ranges: list[list[str]]) -> str | None:
    for rng in ranges:
        hit = _scan_git_push_range(ctx, rng)
        if hit:
            return hit
    return None


def _check_push_messages(ctx: GitContext, ranges: list[list[str]]) -> str | None:
    """Find unpushed wip: checkpoint commits or AI attribution in commit messages."""
    for rng in ranges:
        proc = _run_git(ctx.repo_dir, ["log", "--format=%h%x00%s%x00%B%x1e", *rng], ctx.git_dir, ctx.work_tree)
        if not proc or proc.returncode != 0:
            continue
        for record in proc.stdout.split("\x1e"):
            parts = record.lstrip("\n").split("\x00")
            if len(parts) < 3:
                continue
            sha, subject, body = parts[0], parts[1], parts[2]
            if WIP_SUBJECT_RE.match(subject):
                return f"commit {sha} is an unsquashed wip: checkpoint; squash wip: commits before pushing"
            if _has_ai_attribution(body):
                return f"commit {sha} carries AI attribution; strip it before pushing"
    return None


def _resolve_path_arg(base: str, raw_target: str) -> str:
    expanded = os.path.expanduser(raw_target)
    if os.path.isabs(expanded):
        return os.path.normpath(expanded)
    return os.path.normpath(os.path.join(base or os.getcwd(), expanded))


def _parse_git_command(tokens: list[str], base_cwd: str) -> tuple[str, list[str], GitContext]:
    """Parse git global options and return (subcommand, sub_args, GitContext)."""
    repo_dir = base_cwd
    git_dir = ""
    work_tree = ""
    hooks_path_override = False

    i = 1
    n = len(tokens)

    while i < n:
        tok = tokens[i]
        if tok == "--":
            i += 1
            break
        if tok == "-C" and i + 1 < n:
            repo_dir = _resolve_path_arg(repo_dir, tokens[i + 1])
            i += 2
            continue
        if tok.startswith("-C") and len(tok) > 2:
            repo_dir = _resolve_path_arg(repo_dir, tok[2:])
            i += 1
            continue
        if tok == "--git-dir" and i + 1 < n:
            git_dir = _resolve_path_arg(repo_dir, tokens[i + 1])
            i += 2
            continue
        if tok.startswith("--git-dir="):
            git_dir = _resolve_path_arg(repo_dir, tok.split("=", 1)[1])
            i += 1
            continue
        if tok == "--work-tree" and i + 1 < n:
            work_tree = _resolve_path_arg(repo_dir, tokens[i + 1])
            i += 2
            continue
        if tok.startswith("--work-tree="):
            work_tree = _resolve_path_arg(repo_dir, tok.split("=", 1)[1])
            i += 1
            continue
        if tok == "-c" and i + 1 < n:
            cfg = tokens[i + 1]
            if cfg.split("=", 1)[0].strip().lower() == "core.hookspath":
                hooks_path_override = True
            i += 2
            continue
        if tok.startswith("-c") and len(tok) > 2:
            cfg = tok[2:]
            if cfg.split("=", 1)[0].strip().lower() == "core.hookspath":
                hooks_path_override = True
            i += 1
            continue
        if tok in GIT_GLOBAL_VALUE_FLAGS and i + 1 < n:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok, tokens[i + 1:], GitContext(repo_dir, git_dir, work_tree, hooks_path_override)

    return "", [], GitContext(repo_dir, git_dir, work_tree, hooks_path_override)


def _has_ai_attribution(text: str) -> bool:
    for line in re.split(r"(?:\r?\n|\\n)", text):
        if AI_GENERATED_RE.search(line):
            return True
        coauthor = COAUTHOR_PREFIX_RE.search(line)
        if coauthor:
            rest = coauthor.group(1)
            if AI_EXPLICIT_RE.search(rest):
                return True
            without_emails = ANGLE_EMAIL_RE.sub(" ", rest)
            if AI_WORD_RE.search(without_emails):
                return True
    return False


def _read_commit_message_file(msg_file: str, base_dir: str) -> str | None:
    if not msg_file or msg_file == "-":
        return None
    full_msg_file = _resolve_path_arg(base_dir, msg_file)
    try:
        if os.path.isfile(full_msg_file) and os.path.getsize(full_msg_file) <= 65536:
            with open(full_msg_file, encoding="utf-8", errors="replace") as fh:
                return fh.read()
    except OSError:
        pass
    return None


def _normalize_repo_pathspec(ctx: GitContext, pathspec: str) -> str:
    """Normalize a pathspec relative to the git repo toplevel so cross-dir chains match."""
    if not pathspec:
        return pathspec
    if pathspec.startswith(":/"):
        return pathspec[2:] or "."
    if pathspec.startswith(":"):
        return pathspec
    top = ctx.toplevel()
    base = ctx.repo_dir or ctx.work_tree or os.getcwd()
    abs_p = _resolve_path_arg(base, pathspec)
    if top:
        real_p = os.path.realpath(abs_p) if os.path.exists(abs_p) else os.path.normpath(
            os.path.join(os.path.realpath(os.path.dirname(abs_p)), os.path.basename(abs_p))
            if os.path.exists(os.path.dirname(abs_p)) else abs_p
        )
        try:
            rel = os.path.relpath(real_p, top)
            if not rel.startswith(".."):
                return rel
        except ValueError:
            pass
    return pathspec


def _record_git_add(sub_args: list[str], ctx: GitContext, pending_adds: dict[tuple[str, ...], PendingGitAdd]) -> None:
    """Record pending git add targets for a subsequent git commit in the same command."""
    add_value_flags = {"--pathspec-from-file", "--chmod"}
    add_all = False
    add_update = False
    force = False
    dry_run = False
    paths: list[str] = []
    after_dd = False

    i = 0
    while i < len(sub_args):
        arg = sub_args[i]
        if after_dd:
            paths.append(arg)
            i += 1
            continue
        if arg == "--":
            after_dd = True
            i += 1
            continue
        if arg in ("-n", "--dry-run"):
            dry_run = True
            i += 1
            continue
        if arg in ("-f", "--force"):
            force = True
            i += 1
            continue
        if arg in ("-A", "--all", "--no-ignore-removal"):
            add_all = True
            i += 1
            continue
        if arg in ("-u", "--update"):
            add_update = True
            i += 1
            continue
        if arg in add_value_flags:
            i += 2
            continue
        if arg.startswith("--"):
            i += 1
            continue
        if arg.startswith("-") and len(arg) > 1:
            flags = arg[1:]
            if "n" in flags:
                dry_run = True
            if "f" in flags:
                force = True
            if "A" in flags:
                add_all = True
            if "u" in flags:
                add_update = True
            i += 1
            continue
        paths.append(arg)
        i += 1

    if dry_run:
        return

    entry = pending_adds.setdefault(ctx.key(), PendingGitAdd())
    if add_all:
        entry.add_all = True
        if force:
            entry.force_all = True
    if add_update:
        entry.add_update_only = True
    for p in paths:
        if p in (":/", ":"):
            entry.add_all = True
            if force:
                entry.force_all = True
            continue
        norm = _normalize_repo_pathspec(ctx, p)
        if norm in (".", "./"):
            entry.add_all = True
            if force:
                entry.force_all = True
        elif force:
            entry.force_paths.append(norm)
        else:
            entry.paths.append(norm)


def _record_git_mv(sub_args: list[str], ctx: GitContext, pending_adds: dict[tuple[str, ...], PendingGitAdd]) -> None:
    """Record pending git mv source/destination paths for a subsequent git commit."""
    dry_run = False
    positionals: list[str] = []
    after_dd = False

    for arg in sub_args:
        if after_dd:
            positionals.append(arg)
            continue
        if arg == "--":
            after_dd = True
            continue
        if arg in ("-n", "--dry-run"):
            dry_run = True
            continue
        if arg.startswith("--"):
            continue
        if arg.startswith("-") and len(arg) > 1:
            if "n" in arg[1:]:
                dry_run = True
            continue
        positionals.append(arg)

    if dry_run or len(positionals) < 2:
        return

    sources = positionals[:-1]
    dest = positionals[-1]
    base = ctx.repo_dir or ctx.work_tree or os.getcwd()
    dest_abs = _resolve_path_arg(base, dest)
    dest_is_dir = os.path.isdir(dest_abs)

    entry = pending_adds.setdefault(ctx.key(), PendingGitAdd())
    for src in sources:
        norm_src = _normalize_repo_pathspec(ctx, src)
        entry.moved_srcs.append(norm_src)
        if dest_is_dir:
            norm_dst = _normalize_repo_pathspec(ctx, os.path.join(dest, os.path.basename(src)))
        else:
            norm_dst = _normalize_repo_pathspec(ctx, dest)
        entry.moved_dsts.append(norm_dst)


def _evaluate_git(
    tokens: list[str],
    heredocs: list[str],
    stdin_files: list[str],
    base_cwd: str,
    decision: Decision,
    pending_adds: dict[tuple[str, ...], PendingGitAdd],
) -> None:
    subcmd, sub_args, ctx = _parse_git_command(tokens, base_cwd)
    if not subcmd:
        return

    if subcmd == "add":
        _record_git_add(sub_args, ctx, pending_adds)
        return

    if subcmd == "mv":
        _record_git_mv(sub_args, ctx, pending_adds)
        return

    if ctx.hooks_path_override and subcmd in ("commit", "push"):
        decision.escalate(
            DECISION_DENY,
            f"Blocked git -c core.hooksPath override on {subcmd} (bypassing git hooks is forbidden).",
        )
        return

    if subcmd == "commit":
        # Note: -S/--gpg-sign and -u/--untracked-files take optional ATTACHED values only,
        # so they are intentionally NOT in commit_value_flags.
        commit_value_flags = {
            "-m", "--message", "-F", "--file", "-C", "--reuse-message",
            "-c", "--reedit-message", "--fixup", "--squash", "--author",
            "--date", "-t", "--template", "--cleanup", "--trailer",
            "--pathspec-from-file",
        }
        messages: list[str] = list(heredocs)
        include_all = False
        reads_stdin_msg = False
        pathspecs: list[str] = []
        after_dd = False
        msg_base = ctx.work_tree or ctx.repo_dir

        i = 0
        while i < len(sub_args):
            arg = sub_args[i]
            if after_dd:
                pathspecs.append(arg)
                i += 1
                continue
            if arg == "--":
                after_dd = True
                i += 1
                continue
            if arg == "--no-verify":
                decision.escalate(DECISION_DENY, "Blocked git --no-verify (bypassing git hooks is forbidden).")
                return
            if arg in ("-a", "--all"):
                include_all = True
                i += 1
                continue
            if arg in ("-m", "--message"):
                if i + 1 < len(sub_args):
                    messages.append(sub_args[i + 1])
                    i += 2
                else:
                    i += 1
                continue
            if arg.startswith("--message="):
                messages.append(arg.split("=", 1)[1])
                i += 1
                continue
            if arg == "--trailer":
                if i + 1 < len(sub_args):
                    messages.append(sub_args[i + 1])
                    i += 2
                else:
                    i += 1
                continue
            if arg.startswith("--trailer="):
                messages.append(arg.split("=", 1)[1])
                i += 1
                continue
            if arg in ("-F", "--file"):
                if i + 1 < len(sub_args):
                    target_f = sub_args[i + 1]
                    if target_f == "-":
                        reads_stdin_msg = True
                    else:
                        content = _read_commit_message_file(target_f, msg_base)
                        if content is not None:
                            messages.append(content)
                    i += 2
                else:
                    i += 1
                continue
            if arg.startswith("--file="):
                target_f = arg.split("=", 1)[1]
                if target_f == "-":
                    reads_stdin_msg = True
                else:
                    content = _read_commit_message_file(target_f, msg_base)
                    if content is not None:
                        messages.append(content)
                i += 1
                continue
            if arg in commit_value_flags:
                i += 2
                continue
            if arg.startswith("--"):
                i += 1
                continue
            if arg.startswith("-") and len(arg) > 1:
                flags_part = arg[1:]
                consumed_next = False
                for idx_ch, ch in enumerate(flags_part):
                    if ch == "n":
                        decision.escalate(
                            DECISION_DENY,
                            "Blocked git commit -n/--no-verify (bypassing git hooks is forbidden).",
                        )
                        return
                    if ch == "a":
                        include_all = True
                    elif ch == "m":
                        rest = flags_part[idx_ch + 1:]
                        if rest:
                            messages.append(rest)
                        elif i + 1 < len(sub_args):
                            messages.append(sub_args[i + 1])
                            consumed_next = True
                        break
                    elif ch == "F":
                        rest = flags_part[idx_ch + 1:]
                        if rest:
                            if rest == "-":
                                reads_stdin_msg = True
                            else:
                                content = _read_commit_message_file(rest, msg_base)
                                if content is not None:
                                    messages.append(content)
                        elif i + 1 < len(sub_args):
                            target_f = sub_args[i + 1]
                            if target_f == "-":
                                reads_stdin_msg = True
                            else:
                                content = _read_commit_message_file(target_f, msg_base)
                                if content is not None:
                                    messages.append(content)
                            consumed_next = True
                        break
                    elif ch in ("C", "c", "t"):
                        rest = flags_part[idx_ch + 1:]
                        if not rest and i + 1 < len(sub_args):
                            consumed_next = True
                        break
                    elif ch in ("S", "u"):
                        # Optional attached value only; if anything follows in this token, it's the value
                        if idx_ch + 1 < len(flags_part):
                            break
                i += 2 if consumed_next else 1
                continue
            pathspecs.append(arg)
            i += 1

        if reads_stdin_msg and stdin_files:
            for sf in stdin_files:
                content = _read_commit_message_file(sf, base_cwd)
                if content is not None:
                    messages.append(content)

        for msg in messages:
            if _has_ai_attribution(msg):
                decision.escalate(
                    DECISION_DENY,
                    "Blocked git commit containing AI attribution (Co-Authored-By / Generated with).",
                )
                return

        pending_add = pending_adds.get(ctx.key())
        secret_hit = _scan_git_commit_secrets(ctx, include_all, pathspecs, pending_add)
        if secret_hit:
            decision.escalate(DECISION_DENY, f"Blocked git commit: {secret_hit}.")
            return
        weakened = _check_commit_weakens_tests(ctx, include_all, pathspecs, pending_add)
        if weakened:
            decision.escalate(DECISION_ASK, f"git commit {weakened}; confirm this is intended.")
        return

    if subcmd == "push":
        push_value_flags = {"--repo", "--receive-pack", "--exec", "-o", "--push-option"}
        has_repo_flag = False
        push_all = False
        force_flag: str | None = None
        positionals: list[str] = []
        after_dd = False

        i = 0
        while i < len(sub_args):
            arg = sub_args[i]
            if after_dd:
                positionals.append(arg)
                i += 1
                continue
            if arg == "--":
                after_dd = True
                i += 1
                continue
            if arg == "--no-verify":
                decision.escalate(DECISION_DENY, "Blocked git --no-verify (bypassing git hooks is forbidden).")
                return
            if arg in ("--all", "--branches", "--mirror"):
                push_all = True
                i += 1
                continue
            if arg == "--repo":
                has_repo_flag = True
                i += 2
                continue
            if arg.startswith("--repo="):
                has_repo_flag = True
                i += 1
                continue
            if arg in push_value_flags:
                i += 2
                continue
            if arg in ("--force", "--force-with-lease") or arg.startswith("--force-with-lease="):
                force_flag = force_flag or arg
                i += 1
                continue
            if arg.startswith("--"):
                i += 1
                continue
            if arg.startswith("-") and len(arg) > 1:
                consumed_next = False
                flags_part = arg[1:]
                for idx_ch, ch in enumerate(flags_part):
                    if ch == "o":
                        if idx_ch == len(flags_part) - 1 and i + 1 < len(sub_args):
                            consumed_next = True
                        break
                    if ch == "f":
                        force_flag = force_flag or arg
                i += 2 if consumed_next else 1
                continue
            positionals.append(arg)
            i += 1

        refspecs = positionals if has_repo_flag else positionals[1:]
        target_refs: list[str] = []
        for spec in refspecs:
            clean = spec[1:] if spec.startswith("+") else spec
            src = clean.split(":", 1)[0]
            if src:
                target_refs.append(src)

        ranges = _push_ranges(
            ctx,
            push_all=push_all,
            target_refs=target_refs,
            has_explicit_refspecs=bool(refspecs),
        )
        push_hit = _scan_git_push_secrets(ctx, ranges) or _check_push_messages(ctx, ranges)
        if push_hit:
            decision.escalate(DECISION_DENY, f"Blocked git push: {push_hit}.")
            return

        if force_flag:
            decision.escalate(
                DECISION_FORCE_ASK,
                f"Destructive git push ({force_flag}) requires explicit confirmation.",
            )
            return

        for ref in refspecs:
            if ref.startswith("+"):
                decision.escalate(
                    DECISION_FORCE_ASK,
                    f"Destructive force-push refspec ({ref}) requires explicit confirmation.",
                )
                return
        return

    # Other git subcommands: check --no-verify before --
    for arg in sub_args:
        if arg == "--":
            break
        if arg == "--no-verify":
            decision.escalate(DECISION_DENY, "Blocked git --no-verify (bypassing git hooks is forbidden).")
            return

    if subcmd == "reset":
        for arg in sub_args:
            if arg == "--":
                break
            if arg == "--hard":
                decision.escalate(
                    DECISION_FORCE_ASK,
                    "Destructive git reset --hard requires explicit confirmation.",
                )
                break

    elif subcmd == "clean":
        i = 0
        while i < len(sub_args):
            arg = sub_args[i]
            if arg == "--":
                break
            if arg == "--force":
                decision.escalate(
                    DECISION_FORCE_ASK,
                    f"Destructive git clean ({arg}) requires explicit confirmation.",
                )
                break
            if arg in ("-e", "--exclude"):
                i += 2
                continue
            if arg.startswith("--"):
                i += 1
                continue
            if arg.startswith("-") and len(arg) > 1:
                flags_part = arg[1:]
                consumed_next = False
                for idx_ch, ch in enumerate(flags_part):
                    if ch == "e":
                        if idx_ch == len(flags_part) - 1:
                            consumed_next = True
                        break
                    if ch == "f":
                        decision.escalate(
                            DECISION_FORCE_ASK,
                            f"Destructive git clean ({arg}) requires explicit confirmation.",
                        )
                        return
                i += 2 if consumed_next else 1
                continue
            i += 1


def _test_weakening_by_file(diff_text: str) -> dict[str, tuple[int, int]]:
    """Per test file: (assertion lines removed minus added, skip markers added)."""
    stats: dict[str, list[int]] = {}
    current: str | None = None
    old_path: str | None = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            current = old_path = None
            continue
        if line.startswith("--- ") and current is None:
            old_path = line[4:].strip()
            old_path = old_path[2:] if old_path.startswith("a/") else old_path
            continue
        if line.startswith("+++ "):
            path = line[4:].strip()
            path = path[2:] if path.startswith("b/") else path
            if path == "/dev/null":  # deleted file: every assertion in it is removed
                path = old_path or path
            current = path if path != "/dev/null" and TEST_PATH_RE.search(path) else None
            continue
        if current is None:
            continue
        entry = stats.setdefault(current, [0, 0])
        if line.startswith("-") and ASSERTION_RE.search(line):
            entry[0] += 1
        elif line.startswith("+"):
            if ASSERTION_RE.search(line):
                entry[0] -= 1
            if SKIP_MARKER_RE.search(line):
                entry[1] += 1
    return {path: (v[0], v[1]) for path, v in stats.items()}


def _check_commit_weakens_tests(
    ctx: GitContext,
    include_all: bool,
    pathspecs: list[str],
    pending_add: PendingGitAdd | None,
) -> str | None:
    diff_flags = ["--no-ext-diff", "--no-textconv", "--no-renames", "-U0"]
    views: list[tuple[GitContext, list[str]]] = [(ctx, ["diff", "--cached", *diff_flags])]
    if _has_git_head(ctx):
        top_ctx = _toplevel_ctx(ctx)
        if include_all or (pending_add and (pending_add.add_all or pending_add.add_update_only)):
            views.append((top_ctx, ["diff", "HEAD", *diff_flags]))
        elif pending_add and (pending_add.paths or pending_add.force_paths):
            views.append((top_ctx, ["diff", "HEAD", *diff_flags, "--", *pending_add.paths, *pending_add.force_paths]))
        if pathspecs:
            views.append((ctx, ["diff", "HEAD", *diff_flags, "--", *pathspecs]))

    merged: dict[str, tuple[int, int]] = {}
    for view_ctx, args in views:
        proc = _run_git(view_ctx.repo_dir, args, view_ctx.git_dir, view_ctx.work_tree, no_color=True)
        if not proc or proc.returncode != 0:
            continue
        for path, (removed, skips) in _test_weakening_by_file(proc.stdout).items():
            old = merged.get(path, (0, 0))
            merged[path] = (max(old[0], removed), max(old[1], skips))

    for path, (removed, skips) in sorted(merged.items()):
        if removed > 0:
            return f"removes {removed} assertion line(s) from {path}"
        if skips > 0:
            return f"adds a test skip marker in {path}"
    return None


def _evaluate_mr_create(binary: str, tokens: list[str], decision: Decision) -> None:
    subcommand, required = MR_CREATE_REQUIRED[binary]
    args = tokens[1:]
    words: list[str] = []
    i = 0
    while i < len(args) and len(words) < len(subcommand):
        arg = args[i]
        if arg in CLI_REPO_VALUE_FLAGS:
            i += 2
            continue
        if not arg.startswith("-"):
            words.append(arg)
        i += 1
    if tuple(words) != subcommand:
        return

    present = {arg.split("=", 1)[0] for arg in args if arg.startswith("-")}
    missing = [name for name, spellings in required if not present.intersection(spellings)]
    if missing:
        decision.escalate(
            DECISION_DENY,
            f"Blocked {binary} {' '.join(subcommand)} without {', '.join(missing)} "
            "(this workflow always assigns the author and squashes/deletes the source branch on merge).",
        )


def _is_safe_tmp_target(path: str, tmpdir_mutated: bool) -> bool:
    """Return True iff path is strictly under /tmp/ or $TMPDIR/ with no traversal or glob/expansion."""
    if not path:
        return False

    remainder: str | None = None
    # /private/tmp is /tmp's real path on macOS; Claude Code's scratchpad lives there.
    for prefix in ("/tmp/", "/private/tmp/"):
        if path.startswith(prefix):
            remainder = path[len(prefix):]
            break
    if remainder is None and not tmpdir_mutated:
        for prefix in ("$TMPDIR/", "${TMPDIR}/"):
            if path.startswith(prefix):
                remainder = path[len(prefix):]
                break

    if remainder is None:
        return False

    if any(ch in TMP_FORBIDDEN_CHARS for ch in remainder):
        return False

    if ".." in path.split("/"):
        return False

    sub_parts = [p for p in remainder.split("/") if p and p != "."]
    return len(sub_parts) > 0


def _evaluate_rm(tokens: list[str], tmpdir_mutated: bool, decision: Decision) -> None:
    has_recursive = False
    has_force = False
    targets: list[str] = []
    after_double_dash = False

    for arg in tokens[1:]:
        if after_double_dash:
            targets.append(arg)
            continue
        if arg == "--":
            after_double_dash = True
            continue
        if arg.startswith("--"):
            if arg == "--recursive":
                has_recursive = True
            elif arg == "--force":
                has_force = True
            continue
        if arg.startswith("-") and len(arg) > 1:
            flags = arg[1:]
            if "r" in flags or "R" in flags:
                has_recursive = True
            if "f" in flags:
                has_force = True
            continue
        targets.append(arg)

    if not (has_recursive and has_force):
        return

    if targets and all(_is_safe_tmp_target(t, tmpdir_mutated) for t in targets):
        return

    decision.escalate(
        DECISION_FORCE_ASK,
        "Destructive recursive force rm outside /tmp/ or $TMPDIR/ requires explicit confirmation.",
    )


def _has_dry_run_flag(args: list[str], value_flags: frozenset[str]) -> bool:
    """Return the effective boolean of the last --dry-run flag before --, skipping option values."""
    dry_run = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            break
        if arg in value_flags:
            i += 2
            continue
        if arg == "--dry-run":
            if i + 1 < len(args) and args[i + 1].lower() in ("none", "false"):
                dry_run = False
                i += 2
                continue
            if i + 1 < len(args) and args[i + 1].lower() in ("client", "server", "true"):
                dry_run = True
                i += 2
                continue
            dry_run = True
            i += 1
            continue
        if arg.startswith("--dry-run="):
            val = arg.split("=", 1)[1].strip().lower()
            dry_run = val not in ("none", "false", "")
            i += 1
            continue
        i += 1
    return dry_run


def _find_subcommand(args: list[str], value_flags: frozenset[str]) -> tuple[str, list[str]]:
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            return "", []
        if arg in value_flags:
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return arg, args[i + 1:]
    return "", []


def _evaluate_kubectl(tokens: list[str], decision: Decision) -> None:
    args = tokens[1:]
    if _has_dry_run_flag(args, KUBECTL_ALL_VALUE_FLAGS):
        return
    subcmd, rest = _find_subcommand(args, KUBECTL_GLOBAL_VALUE_FLAGS)
    if subcmd in KUBECTL_MUTATING:
        decision.escalate(
            DECISION_FORCE_ASK,
            f"Mutating kubectl command ({subcmd}) requires explicit confirmation.",
        )
    elif subcmd == "rollout":
        rollout_sub, _ = _find_subcommand(rest, KUBECTL_ALL_VALUE_FLAGS)
        if rollout_sub in KUBECTL_ROLLOUT_MUTATING:
            decision.escalate(
                DECISION_FORCE_ASK,
                f"Mutating kubectl rollout command (rollout {rollout_sub}) requires explicit confirmation.",
            )


def _evaluate_helm(tokens: list[str], decision: Decision) -> None:
    args = tokens[1:]
    if _has_dry_run_flag(args, HELM_ALL_VALUE_FLAGS):
        return
    subcmd, _ = _find_subcommand(args, HELM_GLOBAL_VALUE_FLAGS)
    if subcmd in HELM_MUTATING:
        decision.escalate(
            DECISION_FORCE_ASK,
            f"Mutating helm command ({subcmd}) requires explicit confirmation.",
        )


def _evaluate_terraform(tokens: list[str], decision: Decision) -> None:
    args = tokens[1:]
    subcmd, rest = _find_subcommand(args, frozenset({"-chdir"}))
    if subcmd in TERRAFORM_MUTATING:
        decision.escalate(
            DECISION_FORCE_ASK,
            f"Mutating terraform command ({subcmd}) requires explicit confirmation.",
        )
    elif subcmd == "state":
        state_sub, _ = _find_subcommand(rest, frozenset())
        if state_sub in TERRAFORM_STATE_MUTATING:
            decision.escalate(
                DECISION_FORCE_ASK,
                f"Mutating terraform state command (state {state_sub}) requires explicit confirmation.",
            )


def _positionals(args: list[str], value_flags: frozenset[str]) -> tuple[list[tuple[int, str]], set[str]]:
    """Return (index, word) for each positional in args and the set of flag names seen.

    Values of `value_flags` are skipped. A bare `-` (stdin/stdout) counts as a positional;
    everything after `--` is positional.
    """
    positionals: list[tuple[int, str]] = []
    flags: set[str] = set()
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            positionals.extend((j, a) for j, a in enumerate(args[i + 1:], i + 1))
            break
        if arg.startswith("-") and arg != "-":
            name = arg.split("=", 1)[0]
            flags.add(name)
            i += 2 if "=" not in arg and name in value_flags else 1
            continue
        positionals.append((i, arg))
        i += 1
    return positionals, flags


def _storage_copy_mutates(verb: str, args: list[str], extra_value_flags: frozenset[str]) -> bool:
    """True when cp/rsync writes into a bucket, or mv touches a bucket at all.

    Any bucket URL after the first positional counts as a destination, so an unknown
    flag value can only add a prompt, never hide an upload. A word that starts with a shell
    expansion (`"$DEST"`, `$(...)`) may hold a bucket URL, so it counts as one.
    """
    positionals, flags = _positionals(args, STORAGE_COPY_VALUE_FLAGS | extra_value_flags)
    is_cloud = [bool(CLOUD_URL_RE.match(word)) or word.startswith(("$", "`")) for _, word in positionals]
    reads_stdin = any(
        f in STORAGE_STDIN_FLAGS or (not f.startswith("--") and "I" in f) for f in flags
    )
    if verb == "mv" or reads_stdin:
        return any(is_cloud)
    return any(is_cloud[1:])


def _evaluate_gcloud(tokens: list[str], decision: Decision) -> None:
    args = tokens[1:]
    positionals, _ = _positionals(args, GCLOUD_GLOBAL_VALUE_FLAGS)
    while positionals and positionals[0][1] in GCLOUD_RELEASE_TRACKS:
        positionals = positionals[1:]
    if not positionals or positionals[0][1] in GCLOUD_READ_ONLY_TOP_LEVEL:
        return
    words = [word for _, word in positionals]
    label = " ".join(words[:4])
    if words[0] == "storage" and len(words) > 1 and words[1] in ("cp", "mv", "rsync"):
        verb_idx = positionals[1][0]
        if _storage_copy_mutates(words[1], args[verb_idx + 1:], GCLOUD_GLOBAL_VALUE_FLAGS):
            decision.escalate(
                DECISION_FORCE_ASK,
                f"gcloud storage {words[1]} touching a bucket requires explicit confirmation.",
            )
        return
    # words[0] is the command group (`deploy`, `run`, ...), not a verb. A mutating verb anywhere
    # asks; otherwise the first verb-like word decides, so `describe delete-me` stays read-only.
    rest = words[1:]
    if any(w in GCLOUD_MUTATING_VERBS for w in rest):
        decision.escalate(
            DECISION_FORCE_ASK,
            f"Mutating gcloud command ({label}) requires explicit confirmation.",
        )
        return
    # Only the command path (group, subgroups, command) can make it read-only; a resource name or an
    # unknown flag's value such as `list-bkp` must not.
    for w in rest[:GCLOUD_COMMAND_PATH_MAX - 1]:
        if w in GCLOUD_READ_ONLY_VERBS or w.startswith(GCLOUD_READ_ONLY_PREFIXES):
            return
        if w.startswith(GCLOUD_MUTATING_PREFIXES):
            decision.escalate(
                DECISION_FORCE_ASK,
                f"Mutating gcloud command ({label}) requires explicit confirmation.",
            )
            return
    decision.escalate(
        DECISION_FORCE_ASK,
        f"Unrecognized gcloud command ({label}) requires explicit confirmation; "
        "only known read-only commands run without asking.",
    )


def _evaluate_gsutil(tokens: list[str], decision: Decision) -> None:
    args = tokens[1:]
    positionals, _ = _positionals(args, GSUTIL_GLOBAL_VALUE_FLAGS)
    if not positionals:
        return
    cmd_idx, cmd = positionals[0]
    if cmd in GSUTIL_READ_ONLY:
        return
    if cmd in ("cp", "mv", "rsync"):
        if _storage_copy_mutates(cmd, args[cmd_idx + 1:], frozenset()):
            decision.escalate(
                DECISION_FORCE_ASK,
                f"gsutil {cmd} touching a bucket requires explicit confirmation.",
            )
        return
    if cmd in GSUTIL_CONFIG_GROUPS and len(positionals) > 1 and positionals[1][1] in ("get", "list"):
        return
    label = " ".join(word for _, word in positionals[:2])
    decision.escalate(
        DECISION_FORCE_ASK,
        f"gsutil {label} may change cloud resources and requires explicit confirmation.",
    )


def _extract_shell_c_payload(tokens: list[str]) -> str | None:
    """Extract the command payload passed to `sh/bash/zsh -c ...` (handling `--` and `-o`)."""
    has_c = False
    i = 1
    while i < len(tokens):
        arg = tokens[i]
        if arg == "--":
            i += 1
            break
        if arg in ("-o", "+o"):
            i += 2
            continue
        if arg.startswith("-") and not arg.startswith("--") and len(arg) > 1:
            if "c" in arg[1:]:
                has_c = True
            i += 1
            continue
        if arg.startswith("--") or arg.startswith("+"):
            i += 1
            continue
        break
    if has_c and i < len(tokens):
        return tokens[i]
    return None


def _extract_cd_target(tokens: list[str]) -> str | None:
    i = 1
    while i < len(tokens):
        arg = tokens[i]
        if arg == "--":
            return tokens[i + 1] if i + 1 < len(tokens) else None
        if arg.startswith("-") and len(arg) > 1:
            i += 1
            continue
        return arg
    return None


def _segment_assigns_tmpdir(tokens: list[str]) -> bool:
    if not tokens:
        return False
    base = os.path.basename(tokens[0])
    if base in ("export", "declare", "typeset", "local", "readonly"):
        has_unexport = False
        for arg in tokens[1:]:
            if arg.startswith(("TMPDIR=", "TMPDIR+=")):
                return True
            if base == "export" and arg.startswith("-") and not arg.startswith("--") and "n" in arg[1:]:
                has_unexport = True
        if has_unexport and "TMPDIR" in tokens[1:]:
            return True
    if base == "unset":
        return "TMPDIR" in tokens[1:]
    return False


def evaluate_shell_command(
    command: str,
    cwd: str,
    decision: Decision,
    _depth: int = 0,
    _tmpdir_mutated: bool = False,
) -> None:
    if not command or _depth > 4:
        return

    eff_cwd = cwd
    cwd_stack: list[str] = []
    segments = parse_shell_segments(command)
    pending_adds: dict[tuple[str, ...], PendingGitAdd] = {}

    # Pre-scan all segments for TMPDIR mutations (assignments, export, env TMPDIR=...)
    tmpdir_mutated = _tmpdir_mutated
    stripped_segments: list[tuple[str, list[str], list[str], list[str]]] = []
    for seg in segments:
        if seg.kind != "cmd":
            stripped_segments.append((seg.kind, [], [], []))
            continue
        tokens, seg_assigned_tmpdir = strip_command_wrappers(seg.tokens)
        if seg_assigned_tmpdir or _segment_assigns_tmpdir(tokens):
            tmpdir_mutated = True
        stripped_segments.append(("cmd", tokens, seg.heredocs, seg.stdin_files))

    for kind, tokens, heredocs, stdin_files in stripped_segments:
        if kind == "push_scope":
            cwd_stack.append(eff_cwd)
            continue
        if kind == "pop_scope":
            if cwd_stack:
                eff_cwd = cwd_stack.pop()
            continue
        if not tokens:
            continue

        binary = os.path.basename(tokens[0])

        # Track working directory changes across chained commands (e.g. cd repo && git commit)
        if binary == "cd":
            target = _extract_cd_target(tokens)
            if target and target != "-":
                eff_cwd = _resolve_path_arg(eff_cwd, target)
            continue

        # Recurse into `sh -c "..."`, `bash -c -- "..."`, etc.
        if binary in SHELL_BINARIES:
            payload = _extract_shell_c_payload(tokens)
            if payload is not None:
                evaluate_shell_command(payload, eff_cwd, decision, _depth + 1, tmpdir_mutated)
            continue

        # Recurse into `eval ...`
        if binary == "eval":
            eval_args = tokens[2:] if len(tokens) >= 2 and tokens[1] == "--" else tokens[1:]
            if eval_args:
                evaluate_shell_command(" ".join(eval_args), eff_cwd, decision, _depth + 1, tmpdir_mutated)
            continue

        if binary == "git":
            _evaluate_git(tokens, heredocs, stdin_files, eff_cwd, decision, pending_adds)
        elif binary == "rm":
            _evaluate_rm(tokens, tmpdir_mutated, decision)
        elif binary == "kubectl":
            _evaluate_kubectl(tokens, decision)
        elif binary == "helm":
            _evaluate_helm(tokens, decision)
        elif binary == "terraform":
            _evaluate_terraform(tokens, decision)
        elif binary == "gcloud":
            _evaluate_gcloud(tokens, decision)
        elif binary == "gsutil":
            _evaluate_gsutil(tokens, decision)
        elif binary in MR_CREATE_REQUIRED:
            _evaluate_mr_create(binary, tokens, decision)


def _is_truthy_bypass(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() not in ("", "false", "0", "no")
    return bool(value)


def format_antigravity_response(decision: Decision) -> dict[str, Any]:
    resp: dict[str, Any] = {"decision": decision.level}
    if decision.level != DECISION_ALLOW and decision.reason:
        resp["reason"] = decision.reason
    return resp


def format_claude_response(decision: Decision) -> dict[str, Any]:
    if decision.level == DECISION_ALLOW:
        return {}
    perm = DECISION_DENY if decision.level == DECISION_DENY else DECISION_ASK
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": perm,
            "permissionDecisionReason": decision.reason,
        }
    }


def handle_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}

    raw_cwd = payload.get("cwd")
    cwd = os.path.expanduser(raw_cwd) if isinstance(raw_cwd, str) and raw_cwd.strip() else os.getcwd()

    # 1. Antigravity format
    if isinstance(payload.get("toolCall"), dict):
        tool_call = payload["toolCall"]
        tool_name = tool_call.get("name") if isinstance(tool_call.get("name"), str) else ""
        args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}

        if tool_name != "run_command":
            return {}

        decision = Decision()

        if _is_truthy_bypass(args.get("BypassSandbox")):
            decision.escalate(
                DECISION_ASK,
                "BypassSandbox requested — requires user confirmation.",
            )
        cmd = args.get("CommandLine")
        if isinstance(cmd, str):
            evaluate_shell_command(cmd, cwd, decision)

        return format_antigravity_response(decision)

    # 2. Claude Code format
    if isinstance(payload.get("tool_name"), str):
        tool_name = payload["tool_name"]
        if tool_name != "Bash":
            return {}

        tool_input = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
        decision = Decision()
        cmd = tool_input.get("command")
        if isinstance(cmd, str):
            evaluate_shell_command(cmd, cwd, decision)

        return format_claude_response(decision)

    return {}


def main() -> int:
    try:
        raw = sys.stdin.read()
        if not raw or not raw.strip():
            sys.stdout.write("{}\n")
            return 0
        payload = json.loads(raw)
    except Exception:
        sys.stdout.write("{}\n")
        return 0

    try:
        response = handle_payload(payload)
    except Exception:
        # Preserve BypassSandbox safety even on unexpected internal error
        if (
            isinstance(payload, dict)
            and isinstance(payload.get("toolCall"), dict)
            and payload["toolCall"].get("name") == "run_command"
            and isinstance(payload["toolCall"].get("args"), dict)
            and _is_truthy_bypass(payload["toolCall"]["args"].get("BypassSandbox"))
        ):
            response = {"decision": DECISION_ASK, "reason": "BypassSandbox requested."}
        else:
            response = {}

    sys.stdout.write(json.dumps(response) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
