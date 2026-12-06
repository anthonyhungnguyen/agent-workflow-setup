#!/usr/bin/env python3
"""Extract compact, redacted workflow signals from Antigravity transcript.jsonl files."""

import argparse
import collections
import datetime
import glob
import json
import os
import re
import sys
import time

CORRECTION_PATTERNS = [
    r"\bsai\b",
    r"\bkh[oô]ng ph[aả]i\b",
    r"\bko ph[aả]i\b",
    r"\bđ[uừ]ng\b",
    r"\bnh[aầ]m\b",
    r"\bs[uử]a l[aạ]i\b",
    r"\bthi[eế]u\b",
    r"\bv[aẫ]n l[oỗ]i\b",
    r"\bch[uư]a đ[uú]ng\b",
    r"\bl[aà]m l[aạ]i\b",
    r"\bwrong\b",
    r"\bnot what\b",
    r"\bdon'?t\b",
    r"\bundo\b",
    r"\brollback\b",
    r"\bstill fail",
    r"\bagain\b",
    r"\bactually\b",
]
CORRECTION_RE = re.compile("|".join(CORRECTION_PATTERNS), re.IGNORECASE)

SECRET_RES = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{12,}", re.I), r"\1[REDACTED]"),
    (re.compile(r"\b(sk-[A-Za-z0-9_\-]{12,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,})"), "[REDACTED]"),
    (re.compile(r"((?:token|api_?key|secret|password)\s*[=:]\s*[\"']?)[^\s\"',;]{8,}", re.I), r"\1[REDACTED]"),
]

ERROR_OUTPUT_RE = re.compile(
    r"(Command exited with code [1-9]\d*|Traceback \(most recent call last\)|\bFailed\b|\bERROR:|HTTP [45]\d{2}|PermissionError|SyntaxError)",
    re.MULTILINE,
)


def redact(text: str) -> str:
    """Mask common tokens and secret patterns before printing."""
    for pat, repl in SECRET_RES:
        text = pat.sub(repl, text)
    return text


def clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_user_prompt(raw: str) -> str:
    """Extract clean user prompt from <USER_REQUEST> or strip injected metadata."""
    m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", raw, re.S)
    if m:
        return clean_ws(m.group(1))
    stripped = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", raw, flags=re.S)
    stripped = re.sub(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", "", stripped, flags=re.S)
    return clean_ws(stripped)


def parse_iso(ts: str):
    if not ts:
        return None
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def discover_installed_skills() -> list[str]:
    """List user-installed custom skills across ~/.agents/skills and ~/.gemini/config/skills."""
    found = set()
    for base in [
        os.path.expanduser("~/.agents/skills"),
        os.path.expanduser("~/.gemini/config/skills"),
    ]:
        if not os.path.isdir(base):
            continue
        for entry in os.listdir(base):
            p = os.path.join(base, entry)
            if os.path.isdir(p) and os.path.isfile(os.path.join(p, "SKILL.md")):
                found.add(entry)
    return sorted(found)


def tool_target(tc: dict) -> str:
    name = tc.get("name") or "unknown"
    args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    if "Path" in args:
        return f"{name}:{str(args['Path']).strip().strip('\"\'')}"
    if "CommandLine" in args:
        cmd = clean_ws(str(args["CommandLine"]).strip().strip("\"'"))[:40]
        return f"{name}:{cmd}"
    return name


def parse_session(path: str, max_prompt_chars: int) -> dict:
    """Parse a single transcript.jsonl into compact metrics and friction signals."""
    conv_id = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(path))))
    user_prompts = []
    models = collections.Counter()
    tools = collections.Counter()
    skills_loaded = []
    skills_seen = set()
    error_snippets = []
    retry_loops = []

    input_tokens = 0
    cache_read_tokens = 0
    output_tokens = 0
    planner_turns = 0
    error_count = 0
    first_ts = None
    last_ts = None

    streak_key = None
    streak_count = 0
    last_step_errors = 0

    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except Exception:
                continue

            ts = parse_iso(entry.get("created_at", ""))
            if ts:
                first_ts = first_ts or ts
                last_ts = ts

            etype = entry.get("type")
            status = entry.get("status")
            source = entry.get("source")
            content = entry.get("content") or ""

            if etype == "USER_INPUT" and source == "USER_EXPLICIT":
                prompt = redact(extract_user_prompt(content))
                if prompt:
                    is_corr = len(user_prompts) >= 1 and bool(CORRECTION_RE.search(prompt))
                    user_prompts.append(
                        {
                            "turn": len(user_prompts) + 1,
                            "text": prompt[:max_prompt_chars] + ("..." if len(prompt) > max_prompt_chars else ""),
                            "correction": is_corr,
                        }
                    )
                streak_key = None
                streak_count = 0

            elif etype == "PLANNER_RESPONSE":
                planner_turns += 1
                if entry.get("model"):
                    models[entry["model"]] += 1
                input_tokens += int(entry.get("input_tokens") or 0)
                cache_read_tokens += int(entry.get("cache_read_tokens") or 0)
                output_tokens += int(entry.get("output_tokens") or 0)

                tcs = [tc for tc in (entry.get("tool_calls") or []) if isinstance(tc, dict)]
                for tc in tcs:
                    tname = tc.get("name") or "unknown"
                    tools[tname] += 1
                    args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
                    if tname == "read_file":
                        fpath = str(args.get("Path") or "").strip().strip("\"'")
                        if fpath.endswith("/SKILL.md"):
                            sname = os.path.basename(os.path.dirname(fpath))
                            if sname and sname not in skills_seen:
                                skills_seen.add(sname)
                                skills_loaded.append(sname)

                if len(tcs) == 1:
                    key = tool_target(tcs[0])
                    if key == streak_key:
                        streak_count += 1
                        if streak_count == 3:
                            retry_loops.append(redact(key))
                    else:
                        streak_key = key
                        streak_count = 1
                else:
                    streak_key = None
                    streak_count = 0

            if etype == "ERROR_MESSAGE" or status == "ERROR":
                error_count += 1
                if len(error_snippets) < 3 and content:
                    error_snippets.append(redact(clean_ws(content))[:180])
            elif etype == "GENERIC" and content:
                m = ERROR_OUTPUT_RE.search(content)
                if m:
                    error_count += 1
                    if len(error_snippets) < 3:
                        idx = max(0, m.start() - 30)
                        snippet = clean_ws(content[idx : idx + 200])
                        error_snippets.append(redact(snippet))

    corrections = sum(1 for p in user_prompts if p["correction"])
    duration_min = round((last_ts - first_ts).total_seconds() / 60, 1) if first_ts and last_ts else 0.0
    friction_score = error_count + 2 * corrections + 2 * len(retry_loops)

    return {
        "conversation_id": conv_id,
        "started_at": first_ts.isoformat() if first_ts else "",
        "mtime": os.path.getmtime(path),
        "duration_min": duration_min,
        "user_turns": len(user_prompts),
        "planner_turns": planner_turns,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "output_tokens": output_tokens,
        "models": dict(models),
        "tools": dict(tools),
        "skills_loaded": skills_loaded,
        "error_count": error_count,
        "corrections": corrections,
        "retry_loops": retry_loops,
        "friction_score": friction_score,
        "user_prompts": user_prompts,
        "error_snippets": error_snippets,
    }


def render_markdown(data: dict) -> str:
    g = data["global"]
    lines = [
        "# Antigravity Session Audit Digest",
        "",
        f"- **Window:** last {g['days']} days | **Generated:** {g['generated_at']}",
        f"- **Interactive sessions:** {g['interactive_sessions']} (empty/subagent skipped from detail: {g['non_interactive_sessions']})",
        f"- **Total user turns:** {g['total_user_turns']} | **Total planner steps:** {g['total_planner_turns']}",
        f"- **Tokens:** input={g['input_tokens']:,}, cache_read={g['cache_read_tokens']:,} ({g['cache_hit_pct']}% hit), output={g['output_tokens']:,}",
        f"- **Models:** {', '.join(f'{k} ({v})' for k, v in g['models'].items()) or 'none'}",
        f"- **Top tools:** {', '.join(f'{k} ({v})' for k, v in g['top_tools']) or 'none'}",
        f"- **Skills loaded:** {', '.join(f'{k} ({v})' for k, v in g['skills_loaded'].items()) or 'none'}",
        f"- **Installed custom skills never loaded in window:** {', '.join(g['unused_custom_skills']) or 'none'}",
        "",
        "## Interactive Sessions (sorted by friction score desc)",
        "",
    ]
    for s in data["sessions"]:
        lines.append(
            f"### `{s['conversation_id']}` — friction={s['friction_score']} "
            f"(errors={s['error_count']}, corrections={s['corrections']}, loops={len(s['retry_loops'])})"
        )
        lines.append(
            f"- **When:** {s['started_at']} | **Duration:** {s['duration_min']}m | "
            f"**Turns:** {s['user_turns']} user / {s['planner_turns']} model | "
            f"**Tokens:** in={s['input_tokens']:,}, out={s['output_tokens']:,}"
        )
        lines.append(f"- **Skills loaded:** {', '.join(s['skills_loaded']) or 'none'}")
        if s["retry_loops"]:
            lines.append(f"- **Retry loops (>=3x):** {', '.join(s['retry_loops'])}")
        lines.append("- **User prompts:**")
        for p in s["user_prompts"]:
            tag = " `[CORRECTION?]`" if p["correction"] else ""
            lines.append(f"  {p['turn']}.{tag} {p['text']}")
        if s["error_snippets"]:
            lines.append("- **Sample errors:**")
            for es in s["error_snippets"]:
                lines.append(f"  - `{es}`")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract workflow audit signals from Antigravity transcripts.")
    ap.add_argument("--days", type=int, default=14, help="Include transcripts modified within N days (default: 14)")
    ap.add_argument("--brain-dir", default=os.path.expanduser("~/.gemini/antigravity/brain"))
    ap.add_argument("--exclude", default="", help="Comma-separated conversation IDs to exclude")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--max-prompt-chars", type=int, default=220)
    args = ap.parse_args()

    exclude_ids = {x.strip() for x in args.exclude.split(",") if x.strip()}
    cutoff = time.time() - args.days * 86400
    pattern = os.path.join(args.brain_dir, "*", ".system_generated", "logs", "transcript.jsonl")
    paths = [p for p in glob.glob(pattern) if os.path.getmtime(p) >= cutoff]

    interactive = []
    non_interactive_count = 0
    total_models = collections.Counter()
    total_tools = collections.Counter()
    total_skills = collections.Counter()
    tot_in = tot_cache = tot_out = tot_uturns = tot_pturns = 0

    for p in paths:
        s = parse_session(p, args.max_prompt_chars)
        if s["conversation_id"] in exclude_ids:
            continue
        if s["user_turns"] == 0:
            non_interactive_count += 1
            continue
        interactive.append(s)
        tot_uturns += s["user_turns"]
        tot_pturns += s["planner_turns"]
        tot_in += s["input_tokens"]
        tot_cache += s["cache_read_tokens"]
        tot_out += s["output_tokens"]
        total_models.update(s["models"])
        total_tools.update(s["tools"])
        total_skills.update(s["skills_loaded"])

    interactive.sort(key=lambda x: (-x["friction_score"], -x["mtime"]))
    installed_custom = discover_installed_skills()
    unused_custom = [sk for sk in installed_custom if sk not in total_skills]
    cache_pct = round((tot_cache / tot_in) * 100, 1) if tot_in else 0.0

    result = {
        "global": {
            "days": args.days,
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "interactive_sessions": len(interactive),
            "non_interactive_sessions": non_interactive_count,
            "total_user_turns": tot_uturns,
            "total_planner_turns": tot_pturns,
            "input_tokens": tot_in,
            "cache_read_tokens": tot_cache,
            "cache_hit_pct": cache_pct,
            "output_tokens": tot_out,
            "models": dict(total_models.most_common()),
            "top_tools": total_tools.most_common(15),
            "skills_loaded": dict(total_skills.most_common()),
            "unused_custom_skills": unused_custom,
        },
        "sessions": interactive,
    }

    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
