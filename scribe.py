#!/usr/bin/env python3
"""
scribe.py - turn raw safety-walk notes into a completed record.

What it does
    Takes your raw notes (a rough transcript or scrappy dot points) plus
    your organisation's picklists (your-org.md) and asks an LLM to draft a
    completed safety walk record in the field structure described in
    guide/record-schema.md. The model never invents facts: anything it
    can't confirm from your notes gets marked [confirm], so you fix it in
    a ten-minute review instead of making something up later.

Inputs
    notes            path to your raw notes or transcript (markdown or plain text)
    --org PATH       path to your organisation's picklists file
                      (default: your-org.md, falling back to your-org.md.example)
    --template PATH  path to the record template (default: templates/record.md)
    --prompt PATH    path to the scribe instructions (default: prompts/scribe.md)
    --out PATH       write the drafted record here (default: print to stdout)
    --provider       "anthropic" (default), "openai", or "claude-cli"
    --model          override the default model for the chosen provider
                      (claude-cli takes one of: haiku, sonnet, opus)
    --dry-run        print the assembled prompt and exit; makes no API call

Usage
    python scribe.py examples/riverside-depot/notes-raw.md --org your-org.md.example --out record.md
    python scribe.py notes.md --dry-run
    python scribe.py notes.md --provider openai --model gpt-4o-mini
    python scribe.py notes.md --provider claude-cli --model sonnet

Keys
    anthropic and openai read ANTHROPIC_API_KEY / OPENAI_API_KEY from the
    environment, or from a .env file in the repo root. Never commit a real
    key: see .env.example.

    claude-cli needs no API key at all. It shells out to the Claude Code CLI
    (`claude`), which is billed on your existing subscription if you're
    already signed in. Install: https://claude.com/claude-code
"""
import argparse
import os
import subprocess
import tempfile
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent

DEFAULT_MODEL = {
    "anthropic": "claude-haiku-4-5-20251001",
    "openai": "gpt-4o-mini",
    "claude-cli": "sonnet",
}

CLAUDE_CLI_TIMEOUT_SEC = 180


def load_env(path: Path) -> None:
    """Load KEY=value pairs from a .env file into os.environ, without
    overwriting anything already set in the real environment."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def read_text(path, label: str) -> str:
    p = Path(path)
    if not p.exists():
        sys.exit(f"ERROR: {label} not found: {path}")
    return p.read_text()


def resolve_org_path(org_arg: str) -> Path:
    """your-org.md is gitignored and personal; fall back to the tracked
    example file if the user hasn't set one up yet."""
    org_path = Path(org_arg)
    if org_path.exists():
        return org_path
    if org_arg == "your-org.md":
        fallback = REPO_ROOT / "your-org.md.example"
        if fallback.exists():
            return fallback
    return org_path  # let read_text() raise the missing-file error


def assemble_prompt(instructions: str, org: str, template: str, notes: str) -> str:
    return (
        f"{instructions}\n\n"
        f"--- YOUR ORGANISATION'S SETTINGS ---\n{org}\n\n"
        f"--- RECORD TEMPLATE (fill this structure) ---\n{template}\n\n"
        f"--- RAW NOTES ---\n{notes}\n"
    )


def call_anthropic(prompt: str, model: str, api_key: str) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=model,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


def call_openai(prompt: str, model: str, api_key: str) -> str:
    import openai

    client = openai.OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


def build_claude_cli_argv(prompt: str, model: str) -> list:
    """Build the argv for the Claude Code CLI. Kept separate from the actual
    subprocess call so tests can check the command without running it.

    `--setting-sources ""` matters: without it the CLI loads the operator's own
    user-level CLAUDE.md and memory, and that personal context can bleed into the
    drafted record. With it, the model sees only this prompt."""
    return [
        "claude", "-p", prompt, "--model", model, "--output-format", "text",
        "--setting-sources", "",
    ]


def call_claude_cli(prompt: str, model: str, timeout: int = CLAUDE_CLI_TIMEOUT_SEC) -> str:
    """Draft the record via the Claude Code CLI instead of an API key. Needs
    `claude` on PATH and an active Claude Code login; billed on whatever
    subscription that login uses, not per-token API pricing."""
    argv = build_claude_cli_argv(prompt, model)
    try:
        # neutral cwd: keeps any project-level CLAUDE.md out of the model's context too
        result = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, cwd=tempfile.gettempdir()
        )
    except FileNotFoundError:
        sys.exit(
            "ERROR: 'claude' CLI not found on PATH. Install Claude Code "
            "(https://claude.com/claude-code), or use --provider anthropic/openai instead."
        )
    except subprocess.TimeoutExpired:
        sys.exit(f"ERROR: claude CLI timed out after {timeout}s.")
    if result.returncode != 0:
        sys.exit(f"ERROR: claude CLI exited {result.returncode}: {result.stderr.strip()}")
    return result.stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft a safety walk record from raw notes.")
    parser.add_argument("notes", help="path to raw notes or a transcript")
    parser.add_argument("--org", default="your-org.md", help="path to your organisation's picklist file")
    parser.add_argument("--template", default=None, help="path to the record template")
    parser.add_argument("--prompt", default=None, help="path to the scribe instructions")
    parser.add_argument("--out", default=None, help="write the drafted record here (default: stdout)")
    parser.add_argument("--provider", choices=["anthropic", "openai", "claude-cli"], default="anthropic")
    parser.add_argument("--model", default=None, help="override the default model")
    parser.add_argument("--dry-run", action="store_true", help="print the assembled prompt and exit, no API call")
    args = parser.parse_args()

    load_env(REPO_ROOT / ".env")

    org_path = resolve_org_path(args.org)
    template_path = Path(args.template) if args.template else REPO_ROOT / "templates" / "record.md"
    prompt_path = Path(args.prompt) if args.prompt else REPO_ROOT / "prompts" / "scribe.md"

    notes = read_text(args.notes, "notes file")
    org = read_text(org_path, "organisation settings file")
    template = read_text(template_path, "record template")
    instructions = read_text(prompt_path, "scribe instructions")

    prompt = assemble_prompt(instructions, org, template, notes)

    if args.dry_run:
        print(prompt)
        return

    model = args.model or DEFAULT_MODEL[args.provider]

    if args.provider == "anthropic":
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            sys.exit("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or the environment.")
        result = call_anthropic(prompt, model, api_key)
    elif args.provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            sys.exit("ERROR: OPENAI_API_KEY not set. Add it to .env or the environment.")
        result = call_openai(prompt, model, api_key)
    else:
        result = call_claude_cli(prompt, model)

    if args.out:
        Path(args.out).write_text(result)
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        print(result)


if __name__ == "__main__":
    main()
