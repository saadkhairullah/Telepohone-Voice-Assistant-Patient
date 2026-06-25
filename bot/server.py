"""FastAPI server: bridges a Telnyx call's media-streaming WebSocket into the Pipecat pipeline.

Telnyx connects to /media-stream once the outbound call (placed by dialer/place_call.py)
is answered. It sends a "connected" event, then a "start" event carrying the stream_id and
call_control_id, then a stream of "media" events — handled from there by TelnyxFrameSerializer.
"""

import asyncio
import sys
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket
from loguru import logger
from pipecat.pipeline.runner import PipelineRunner

from bot import config
from bot.transcribe import transcribe
from bot.pipeline import build_pipeline_task
from bot.recorder import save_call_recording
from bot.scenario import ScenarioConfig

app = FastAPI()

# Set by serve() before uvicorn starts.
_scenario: ScenarioConfig | None = None
_output_base: Path | None = None


def _extract_start_fields(message: dict) -> tuple[str | None, str | None]:
    start = message.get("start", {})
    stream_id = start.get("stream_id") or start.get("streamId") or message.get("stream_id")
    call_control_id = (
        start.get("call_control_id") or start.get("callControlId") or message.get("call_control_id")
    )
    return stream_id, call_control_id


@app.websocket("/media-stream")
async def media_stream(websocket: WebSocket):
    await websocket.accept()

    stream_id = None
    call_control_id = None
    while stream_id is None or call_control_id is None:
        message = await websocket.receive_json()
        event = message.get("event")
        if event == "start":
            stream_id, call_control_id = _extract_start_fields(message)
            if stream_id is None or call_control_id is None:
                logger.warning(f"Could not find stream_id/call_control_id in start event: {message}")
        elif event == "connected":
            continue
        else:
            logger.warning(f"Unexpected message before 'start' event: {message}")

    assert _scenario is not None and _output_base is not None

    # Unique dir per call so concurrent/repeated calls never overwrite each other.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    call_dir = _output_base / f"{_scenario.name}_{timestamp}"
    logger.info(f"Call output dir: {call_dir}")

    async def on_call_audio(_buffer, audio: bytes, sample_rate: int, num_channels: int):
        # Save the recording, then build the transcript FROM that audio (what was actually
        # spoken), not from the LLM's intended text.
        path = await save_call_recording(call_dir, audio, sample_rate, num_channels)
        logger.info(f"Saved call recording to {path}")
        result = await asyncio.to_thread(transcribe, call_dir)
        if result:
            logger.info(f"Saved audio transcript to {result[0]}")

    task, audio_buffer, _context = build_pipeline_task(
        websocket, stream_id, call_control_id, _scenario, on_call_audio
    )
    await audio_buffer.start_recording()

    async def _max_duration_watchdog():
        await asyncio.sleep(config.MAX_CALL_SECONDS)
        logger.warning(f"Max call duration ({config.MAX_CALL_SECONDS}s) reached; ending call.")
        await task.cancel(reason="max call duration reached")

    watchdog = asyncio.create_task(_max_duration_watchdog())

    runner = PipelineRunner(handle_sigint=False)
    try:
        await runner.run(task)
    finally:
        watchdog.cancel()
        await audio_buffer.stop_recording()


@app.get("/health")
async def health():
    return {"status": "ok"}


def serve(scenario_path: str, output_base: str = "recordings") -> None:
    global _scenario, _output_base
    _scenario = ScenarioConfig.load(scenario_path)
    _output_base = Path(output_base)
    uvicorn.run(app, host="0.0.0.0", port=config.PORT)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print("Usage: python -m bot.server <scenario_yaml_path> [output_base_dir]")
        sys.exit(1)
    serve(*sys.argv[1:])
