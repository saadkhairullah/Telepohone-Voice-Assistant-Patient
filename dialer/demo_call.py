"""DEMO ONLY — dials an arbitrary number to show off the bot live.

This deliberately bypasses dialer/guard.py, so it is NOT for the PGAI assessment.
Never use this to call the PGAI test line, and don't put demo recordings in the
submission. Use dialer/place_call.py (guarded) for all real assessment calls.

Usage: python -m dialer.demo_call <public_base_url> <to_number_e164>
  e.g. python -m dialer.demo_call https://xxxx.trycloudflare.com +14155551234
"""

import sys

import telnyx

from bot import config
from dialer.guard import TARGET_NUMBER


def demo_call(public_base_url: str, to_number: str) -> str:
    if to_number == TARGET_NUMBER:
        raise SystemExit("Use dialer.place_call for the PGAI test line, not the demo dialer.")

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
    if len(sys.argv) != 3:
        print("Usage: python -m dialer.demo_call <public_base_url> <to_number_e164>")
        sys.exit(1)
    cid = demo_call(sys.argv[1], sys.argv[2])
    print(f"DEMO call placed to {sys.argv[2]}. call_control_id={cid}")
