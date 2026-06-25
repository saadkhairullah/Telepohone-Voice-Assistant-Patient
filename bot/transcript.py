"""Writes a call's conversation transcript to disk as JSON + Markdown.

The transcript is read from the Pipecat LLMContext at the end of the call. Role
mapping in our pipeline:
  - "user"      = the agent under test (what our STT heard from PGAI's line)
  - "assistant" = our patient bot (Maria)
  - "system"    = our persona prompt (excluded from the transcript)
"""

import json
from pathlib import Path

_ROLE_TO_SPEAKER = {"user": "agent", "assistant": "patient"}


def save_transcript(call_dir: Path, messages: list[dict]) -> tuple[Path, Path]:
    """Write transcript.json and transcript.md. Returns (json_path, md_path)."""
    call_dir.mkdir(parents=True, exist_ok=True)

    turns = []
    for msg in messages:
        speaker = _ROLE_TO_SPEAKER.get(msg.get("role"))
        if speaker is None:
            continue  # skip system prompt / tool messages
        content = msg.get("content")
        if not isinstance(content, str) or not content.strip():
            continue
        turns.append({"speaker": speaker, "text": content.strip()})

    json_path = call_dir / "transcript.json"
    json_path.write_text(json.dumps(turns, indent=2))

    md_lines = [f"# Call transcript — {call_dir.name}", ""]
    for turn in turns:
        label = "AGENT" if turn["speaker"] == "agent" else "PATIENT"
        md_lines.append(f"**{label}:** {turn['text']}")
        md_lines.append("")
    md_path = call_dir / "transcript.md"
    md_path.write_text("\n".join(md_lines))

    return json_path, md_path
