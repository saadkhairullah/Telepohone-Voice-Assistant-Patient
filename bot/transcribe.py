"""Generate a transcript from a call's recorded audio — i.e. what was ACTUALLY spoken.

The live LLM context reflects the bot's *intended* text, which can diverge from what was
actually said (interruptions, overlaps). This transcribes the real stereo recording instead,
so the transcript matches the audio. Channel 0 = the agent under test, channel 1 = our patient bot.
"""

import json
from pathlib import Path

import requests

from bot import config

DEEPGRAM_URL = (
    "https://api.deepgram.com/v1/listen"
    "?model=nova-2&multichannel=true&utterances=true&punctuate=true&smart_format=true"
)
CHANNEL_SPEAKER = {0: "agent", 1: "patient"}


def transcribe(call_dir: Path) -> tuple[Path, Path] | None:
    """Transcribe raw_call.wav and write transcript.json + transcript.md. Returns the paths."""
    call_dir = Path(call_dir)
    wav = call_dir / "raw_call.wav"
    if not wav.exists():
        return None

    resp = requests.post(
        DEEPGRAM_URL,
        headers={"Authorization": f"Token {config.DEEPGRAM_API_KEY}", "Content-Type": "audio/wav"},
        data=wav.read_bytes(),
        timeout=300,
    )
    resp.raise_for_status()
    utterances = resp.json().get("results", {}).get("utterances", [])

    turns = []
    for u in sorted(utterances, key=lambda x: x.get("start", 0.0)):
        text = (u.get("transcript") or "").strip()
        if not text:
            continue
        turns.append(
            {
                "speaker": CHANNEL_SPEAKER.get(u.get("channel", 0), "unknown"),
                "text": text,
                "start": round(u.get("start", 0.0), 2),
            }
        )

    json_path = call_dir / "transcript.json"
    json_path.write_text(json.dumps(turns, indent=2))

    md = [f"# Call transcript — {call_dir.name}", "", "_Transcribed from the recorded audio._", ""]
    for t in turns:
        label = "AGENT" if t["speaker"] == "agent" else "PATIENT"
        md.append(f"**[{t['start']:.0f}s] {label}:** {t['text']}")
        md.append("")
    md_path = call_dir / "transcript.md"
    md_path.write_text("\n".join(md))
    return json_path, md_path


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "--all":
        for d in sorted(Path("recordings").glob("*/")):
            r = transcribe(d)
            if r:
                print(f"transcribed {d.name}")
    elif len(sys.argv) == 2:
        transcribe(Path(sys.argv[1]))
    else:
        print("Usage: python -m bot.transcribe <call_dir> | --all")
