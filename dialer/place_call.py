"""CLI: places one outbound call to the PGAI test line via Telnyx, streaming
media to our local Pipecat server.

Usage: python -m dialer.place_call <public_base_url>
  <public_base_url> is the cloudflared tunnel URL, e.g. https://xxxx.trycloudflare.com
"""

import sys

import telnyx

from bot import config
from dialer.guard import TARGET_NUMBER, validate_target


def place_call(public_base_url: str) -> str:
    """Dial the target number. Returns the call_control_id."""
    to_number = validate_target(TARGET_NUMBER)

    stream_url = public_base_url.rstrip("/").replace("https://", "wss://").replace(
        "http://", "ws://"
    ) + "/media-stream"

    client = telnyx.Telnyx(api_key=config.TELNYX_API_KEY)
    response = client.calls.dial(
        connection_id=config.TELNYX_CONNECTION_ID,
        from_=config.TELNYX_FROM_NUMBER,
        to=to_number,
        stream_url=stream_url,
        stream_bidirectional_mode="rtp",
        stream_bidirectional_codec="PCMU",
        stream_bidirectional_target_legs="both",
    )
    return response.data.call_control_id


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m dialer.place_call <public_base_url>")
        sys.exit(1)
    call_control_id = place_call(sys.argv[1])
    print(f"Call placed to {TARGET_NUMBER}. call_control_id={call_control_id}")
