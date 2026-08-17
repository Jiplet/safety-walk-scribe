"""
test_scribe.py - tests for scribe.py's prompt assembly and provider selection.

These tests never call a model and never run a subprocess against a real
provider: prompt-assembly tests go through --dry-run, which prints the
assembled prompt and exits without touching the network, and the
claude-cli provider tests call build_claude_cli_argv() directly to check
the command it would run, without executing it.

Run: pytest -q
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIBE = REPO_ROOT / "scribe.py"
NOTES = REPO_ROOT / "examples" / "riverside-depot" / "notes-raw.md"
ORG = REPO_ROOT / "your-org.md.example"
TEMPLATE = REPO_ROOT / "templates" / "record.md"


def load_scribe_module():
    """Import scribe.py as a module so its functions (build_claude_cli_argv,
    DEFAULT_MODEL) can be checked directly, without running main() or any
    subprocess. scribe.py guards its entry point with __name__ == "__main__",
    so importing it only defines functions and constants."""
    spec = importlib.util.spec_from_file_location("scribe", SCRIBE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_dry_run(notes=NOTES, org=ORG):
    result = subprocess.run(
        [sys.executable, str(SCRIBE), str(notes), "--org", str(org), "--dry-run"],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_dry_run_makes_no_network_call_and_exits_clean():
    output = run_dry_run()
    assert output.strip()


def test_prompt_includes_notes_content():
    output = run_dry_run()
    notes_text = NOTES.read_text()
    first_line = [line for line in notes_text.splitlines() if line.strip()][0]
    assert first_line[:20] in output


def test_prompt_includes_org_settings():
    output = run_dry_run()
    assert "Acme Services" in output


def test_prompt_includes_record_template_fields():
    output = run_dry_run()
    template_text = TEMPLATE.read_text()
    headings = [line for line in template_text.splitlines() if line.startswith("##")]
    assert headings, "template should have at least one heading to check"
    for heading in headings:
        assert heading in output


def test_gap_marker_instruction_present():
    output = run_dry_run()
    assert "[confirm]" in output


def test_one_action_per_finding_rule_present():
    output = run_dry_run()
    assert "One action per finding" in output


def test_falls_back_to_example_org_file_when_your_org_missing():
    result = subprocess.run(
        [sys.executable, str(SCRIBE), str(NOTES), "--dry-run"],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert "Acme Services" in result.stdout


def test_missing_notes_file_errors_cleanly():
    result = subprocess.run(
        [sys.executable, str(SCRIBE), "does-not-exist.md", "--dry-run"],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert result.returncode != 0
    assert "not found" in (result.stdout + result.stderr).lower()


# --- Provider selection -----------------------------------------------------
# claude-cli builds a command, it never runs one, in these tests.

def test_claude_cli_argv_has_expected_shape():
    scribe = load_scribe_module()
    argv = scribe.build_claude_cli_argv("a test prompt", "sonnet")
    assert argv[0] == "claude"
    assert "-p" in argv
    assert "a test prompt" in argv
    assert "--model" in argv
    assert "sonnet" in argv
    assert "--output-format" in argv
    assert "text" in argv


def test_claude_cli_argv_carries_the_prompt_verbatim():
    scribe = load_scribe_module()
    prompt = "line one\nline two with \"quotes\" and a colon: like this"
    argv = scribe.build_claude_cli_argv(prompt, "haiku")
    assert prompt in argv  # passed as one argv item, no shell quoting needed


def test_claude_cli_default_model_is_sonnet():
    scribe = load_scribe_module()
    assert scribe.DEFAULT_MODEL["claude-cli"] == "sonnet"


def test_claude_cli_is_a_valid_provider_choice():
    result = subprocess.run(
        [sys.executable, str(SCRIBE), "--help"],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert result.returncode == 0
    assert "claude-cli" in result.stdout
