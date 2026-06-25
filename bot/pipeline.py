"""Builds the Pipecat pipeline that drives one outbound call leg.

Audio path: Telnyx media stream -> FastAPI WebSocket -> Silero VAD -> Deepgram STT
-> Groq LLM (persona brain) -> Groq TTS -> back out to Telnyx.

An AudioBufferProcessor taps both legs (user/agent audio on the left channel,
bot/persona audio on the right) for the call recording.
"""

from typing import Awaitable, Callable

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.serializers.telnyx import TelnyxFrameSerializer
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.services.groq.llm import GroqLLMService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from starlette.websockets import WebSocket

from bot import config
from bot.noise_gate import NoiseGateFilter
from bot.persona import build_system_prompt
from bot.scenario import ScenarioConfig
from bot.text_filter import StageDirectionFilter

AudioDataHandler = Callable[..., Awaitable[None]]


def build_pipeline_task(
    websocket: WebSocket,
    stream_id: str,
    call_control_id: str,
    scenario: ScenarioConfig,
    on_call_audio: AudioDataHandler,
) -> tuple[PipelineTask, AudioBufferProcessor, LLMContext]:
    serializer = TelnyxFrameSerializer(
        stream_id=stream_id,
        outbound_encoding="PCMU",
        inbound_encoding="PCMU",
        call_control_id=call_control_id,
        api_key=config.TELNYX_API_KEY,
    )

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=config.VAD_STOP_SECS)),
            audio_in_filter=(
                NoiseGateFilter(config.NOISE_GATE_RMS) if config.NOISE_GATE_RMS > 0 else None
            ),
            serializer=serializer,
        ),
    )

    stt = DeepgramSTTService(api_key=config.DEEPGRAM_API_KEY)
    llm = GroqLLMService(api_key=config.GROQ_API_KEY, model=config.GROQ_MODEL)
    tts = DeepgramTTSService(
        api_key=config.DEEPGRAM_API_KEY,
        voice=config.DEEPGRAM_TTS_VOICE,
        encoding="linear16",  # emit 16-bit PCM; the Telnyx serializer converts to 8kHz mulaw at output
        sample_rate=24000,
        text_filters=[StageDirectionFilter()],  # never speak "(pausing...)" / "*holds*" aloud
    )

    system_prompt = build_system_prompt(scenario)
    context = LLMContext(messages=[{"role": "system", "content": system_prompt}])

    # Turn-taking: a plain, predictable silence timer (no model). The bot only treats the agent as
    # finished after VAD_STOP_SECS of continuous silence — long enough to sit through the agent's
    # mid-sentence pauses and streamed-TTS gaps, so it stops cutting the agent off. No
    # mute-while-speaking, so if it does start at a bad moment it can hear the agent and yield.
    user_params = LLMUserAggregatorParams(
        user_turn_strategies=UserTurnStrategies(
            stop=[SpeechTimeoutUserTurnStopStrategy(user_speech_timeout=0.2, wait_for_transcript=True)]
        ),
    )
    context_aggregator = LLMContextAggregatorPair(context, user_params=user_params)

    # Stereo: user/agent audio on the left channel, persona bot audio on the right.
    audio_buffer = AudioBufferProcessor(sample_rate=8000, num_channels=2)
    audio_buffer.add_event_handler("on_audio_data", on_call_audio)

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            context_aggregator.user(),
            llm,
            tts,
            transport.output(),
            audio_buffer,
            context_aggregator.assistant(),
        ]
    )

    # NOTE: interruptions are controlled on the user turn-start strategies above, not here.
    # PipelineParams has no allow_interruptions field in Pipecat 1.4.
    task = PipelineTask(pipeline)

    # When Telnyx drops the call, end the pipeline immediately so the recording/
    # transcript save fires right away instead of waiting for an idle timeout.
    @transport.event_handler("on_client_disconnected")
    async def _on_disconnected(_transport, _client):
        await task.cancel(reason="call ended (client disconnected)")

    return task, audio_buffer, context
