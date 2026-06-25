# PGAI Voice Bot — Patient Simulator
# Used Number: +16149530316

An outbound voice bot that calls a healthcare scheduling line and role-plays a
**patient** to stress-test the agent on the other end. It holds a real-time spoken
conversation (speech-to-text → LLM → text-to-speech), records both sides of the
call, and the recordings are then reviewed for bugs in the agent's behavior.

## Stack

- **Telephony:** Telnyx (places the outbound call, streams call audio over a WebSocket)
- **Orchestration:** [Pipecat](https://github.com/pipecat-ai/pipecat) (real-time voice pipeline)
- **STT:** Deepgram (low-latency streaming speech-to-text)
- **LLM:** Groq (fast persona "brain" — `llama-3.3-70b-versatile`)
- **TTS:** Deepgram Aura (low-latency neural voice)
- **Turn detection:** Silero VAD (detects when the other side stops talking)
- **Tunnel:** cloudflared (exposes the local server to Telnyx during testing)

## ⚠️ Important: only one number is ever dialed

This bot must only call the assessment line **+1-805-439-8008**. The signup
confirmation screen at pgai.us/athena shows a *different* number — never call that
one. `dialer/guard.py` hard-codes the allowed number and refuses anything else.

## Prerequisites

- Python 3.12
- Accounts + API keys for: **Telnyx**, **Deepgram**, **Groq**
- A Telnyx phone number linked to a Telnyx **Call Control App** (gives you the
  connection ID). The account must be permission-leveled to call external numbers.
- `ffmpeg` and `cloudflared` — bundled as static binaries in `.bin/` (no system install needed)

## Setup (one time)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env       # then fill in your real keys (see below)
```

Fill in `.env`:

| Variable | Where to get it |
|---|---|
| `TELNYX_API_KEY` | Telnyx portal → API Keys |
| `TELNYX_CONNECTION_ID` | Telnyx portal → Call Control App (the connection linked to your number) |
| `TELNYX_FROM_NUMBER` | Your purchased Telnyx number, E.164 (e.g. `+16416300120`) |
| `DEEPGRAM_API_KEY` | console.deepgram.com |
| `GROQ_API_KEY` | console.groq.com |

Optional overrides (sensible defaults live in `bot/config.py`): `GROQ_MODEL`,
`DEEPGRAM_TTS_VOICE`, and the simulated patient's identity — `PATIENT_NAME`, `PATIENT_DOB`,
`PATIENT_PHONE`, `PATIENT_PHARMACY`, `PATIENT_INSURANCE`. Rotate the identity to a fresh patient
when the agent's persistent memory starts interfering (e.g. "you already have an appointment").

## Running a test call

You need **three things running**: the bot server, the cloudflared tunnel, and
then the dialer. Open three terminals (or use `./run.sh`, see below).

**Terminal 1 — the bot server** (handles the live conversation):
```bash
source .venv/bin/activate
python -m bot.server scenarios/01_simple_scheduling.yaml
```
Argument: `<scenario_yaml>`. Each call auto-saves to its own timestamped folder
under `recordings/` (e.g. `recordings/simple_scheduling_20260623_205658/`), so
repeated calls never overwrite each other.

**Terminal 2 — the tunnel** (gives Telnyx a public URL to reach your server):
```bash
./.bin/cloudflared tunnel --url http://localhost:8765
```
Copy the `https://....trycloudflare.com` URL it prints.

**Terminal 3 — place the call** (this actually dials, for real, and costs money):
```bash
source .venv/bin/activate
python -m dialer.place_call https://<your-tunnel-url>.trycloudflare.com
```

The call connects, the bot talks to the agent, and when it ends the recording
(`full_call.mp3`) and transcript (`transcript.json` / `transcript.md`) are saved
to that call's timestamped folder under `recordings/`.

## One-command launcher

`./run.sh <scenario_yaml>` starts the server + tunnel, waits for the tunnel URL,
places the call, and tears everything down afterward:

```bash
./run.sh scenarios/01_simple_scheduling.yaml
```

## Recordings & transcripts

Every call writes to its own timestamped folder under `recordings/`, named
`<scenario>_<YYYYMMDD_HHMMSS>/` — so repeated or concurrent calls never overwrite each other.
Each folder holds four files:

```
recordings/
  simple_scheduling_20260624_163919/
    raw_call.wav      stereo WAV — channel 0 = the agent under test, channel 1 = our patient bot
    full_call.mp3     that audio exported to mp3 (the file you listen to)
    transcript.json   structured turns: [{ "speaker", "text", "start" }], sorted by time
    transcript.md     readable transcript — "**[12s] AGENT:** …" / "**[15s] PATIENT:** …"
```

How they're produced:
- The pipeline records **both legs in stereo** (agent on the left channel, bot on the right)
  via Pipecat's `AudioBufferProcessor` — see `bot/recorder.py`.
- The transcript is built **from that audio, not from the LLM's text**, so it always matches
  what was actually spoken. `bot/transcribe.py` sends the stereo WAV to Deepgram's
  *multichannel* transcription, maps channel 0 → agent / channel 1 → patient, and interleaves
  both sides by timestamp. Separate channels mean 100% reliable speaker attribution — no guessing.

Regenerate a transcript any time, without re-running the call:

```bash
python -m bot.transcribe recordings/<call_folder>   # one call
python -m bot.transcribe --all                       # rebuild every transcript
```

## Project layout

```
bot/
  server.py      FastAPI app — Telnyx connects its media WebSocket here
  pipeline.py    the Pipecat pipeline (VAD → STT → LLM → TTS), wiring + turn-taking config
  persona.py     builds the patient system prompt from a scenario
  scenario.py    loads a scenario YAML (Pydantic model)
  config.py      loads/validates env vars (single source of truth; .env overrides defaults)
  recorder.py    writes the stereo call audio and exports to mp3 via ffmpeg
  transcribe.py  builds transcript.json/.md from the recording (Deepgram multichannel)
  text_filter.py strips stage directions / leaked tokens before the TTS speaks them
dialer/
  place_call.py  CLI that tells Telnyx to dial the target number
  guard.py       hard-codes the ONLY number we're allowed to call
scenarios/       one YAML per test scenario (persona + goal)
recordings/      output: one timestamped folder per call (wav + mp3 + transcript.json/.md)
```
