"""Environment configuration for the PGAI voice bot.

Single source of truth for settings: every other module reads from here (`from bot import config`)
instead of calling os.getenv directly. The actual VALUES live in `.env` (gitignored — keeps secrets
out of the repo); the strings below are only FALLBACK DEFAULTS used when `.env` doesn't set a key.
So `.env` always wins — e.g. if `.env` has PATIENT_NAME=John Doe, the "Test Patient" default here
is never used. `_require(...)` keys have no default and must be present in `.env`.
"""

import os

from dotenv import load_dotenv

load_dotenv()


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


# Telephony (Telnyx)
TELNYX_API_KEY = _require("TELNYX_API_KEY")
TELNYX_CONNECTION_ID = _require("TELNYX_CONNECTION_ID")  # the Call Control App connection ID linked to your number
TELNYX_FROM_NUMBER = _require("TELNYX_FROM_NUMBER")  # the one E.164 caller-ID number used for every call

# Speech-to-text + TTS — both on Deepgram (one key): streaming STT, plus Aura-2 TTS
DEEPGRAM_API_KEY = _require("DEEPGRAM_API_KEY")
DEEPGRAM_TTS_VOICE = os.getenv("DEEPGRAM_TTS_VOICE", "aura-2-thalia-en")

# LLM (persona brain) — Groq, fast inference for low-latency turn-taking
GROQ_API_KEY = _require("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# The simulated patient's identity — set the real values in `.env` (PATIENT_NAME, etc.) so you can
# rotate to a fresh patient when the agent's persistent memory derails booking tests. The values
# below are neutral placeholders, only used if `.env` omits them.
PATIENT_NAME = os.getenv("PATIENT_NAME", "Test Patient")
PATIENT_DOB = os.getenv("PATIENT_DOB", "January 1, 1990")
PATIENT_PHONE = os.getenv("PATIENT_PHONE", "555-555-0100")
PATIENT_PHARMACY = os.getenv("PATIENT_PHARMACY", "CVS at 110 West 20th Street, Houston, Texas 77008")
PATIENT_INSURANCE = os.getenv("PATIENT_INSURANCE", "Blue Cross Blue Shield")

# Hard cap on call length so a looping agent can't drag a call past the target 1-3 min window.
MAX_CALL_SECONDS = int(os.getenv("MAX_CALL_SECONDS", "240"))  # 4 min

# VAD just feeds speech boundaries to the smart-turn model now (which makes the real end-of-turn
# call). stop_secs is the silence the VAD needs to mark speech ended. start_secs is left at the
# Silero default so the agent's (often choppy) speech is detected immediately and the bot yields
# fast instead of talking over it.
VAD_STOP_SECS = float(os.getenv("VAD_STOP_SECS", "1.8"))
# Noise gate on incoming audio: silences chunks quieter than this RMS (blocks typing noise before
# VAD/STT see it). Higher = blocks more (risks clipping quiet speech); 0 = disabled.
NOISE_GATE_RMS = float(os.getenv("NOISE_GATE_RMS", "200"))
# Server / tunnel
PORT = int(os.getenv("PORT", "8765"))
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "")  # the cloudflared tunnel URL, e.g. https://xxxx.trycloudflare.com
