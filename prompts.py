from pathlib import Path


def load_system_prompt() -> str:
    """Load prompts/system_prompt.md relative to this file's parent directory."""
    path = Path(__file__).parent / "prompts" / "system_prompt.md"
    return path.read_text(encoding="utf-8")
