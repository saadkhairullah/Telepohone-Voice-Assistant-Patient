"""Strips stage directions / narration so the TTS never speaks them aloud.

The persona LLM sometimes emits things like "(pausing, waiting for a live person)",
"*holds*", or "[silence]" — which a phone caller would never say out loud. This filter
removes any parenthesized, bracketed, or asterisk-wrapped content before synthesis. If
that leaves the utterance empty (e.g. the bot's whole turn was a stage direction), nothing
is spoken — which is exactly the "wait silently" behavior we want.
"""

import re

from pipecat.utils.text.base_text_filter import BaseTextFilter

# (...), [...], *...*  (also tolerate an unclosed trailing "(foo" with no ")")
_PATTERNS = [
    re.compile(r"\([^)]*\)"),
    re.compile(r"\[[^\]]*\]"),
    re.compile(r"\*[^*]*\*"),
    re.compile(r"\([^)]*$"),
    # Llama/Scout chat-template tokens that occasionally leak into output, e.g.
    # "<|header_start|>assistant<|header_end|>" — never speak these.
    re.compile(r"<\|[^|]*\|>"),
]

# A bare role label left behind after the template tokens above are stripped.
_LEADING_ROLE = re.compile(r"^\s*(assistant|user|system)\b[:,]?\s*", re.IGNORECASE)


# Placeholders the LLM emits when told to stay silent — should never be spoken aloud.
_SILENCE_PLACEHOLDERS = {"no response", "no reply", "silence", "silent", "nothing", "..."}


class StageDirectionFilter(BaseTextFilter):
    async def filter(self, text: str) -> str:
        for pat in _PATTERNS:
            text = pat.sub("", text)
        text = _LEADING_ROLE.sub("", text)  # drop a bare "assistant"/"user" left by template tokens
        # Replace hyphens with spaces so the TTS never chokes/truncates on dashed sequences
        # like "B-E-N-N-E-T-T" (spelling) or "676-583-7072" (phone) — it reads them cleanly
        # as spaced letters/digits instead.
        text = text.replace("-", " ")
        # Collapse the whitespace/space-before-punctuation left behind.
        text = re.sub(r"\s{2,}", " ", text)
        text = re.sub(r"\s+([.,!?])", r"\1", text)
        text = text.strip()
        low = text.rstrip(".!? ").lower()
        # Drop standalone "non-speech" placeholders (e.g. the bot saying "No response").
        if low in _SILENCE_PLACEHOLDERS:
            return ""
        # Safety net: drop self-narration about waiting/listening/non-response (e.g. "Waiting for
        # the office to greet me." or "No response. We do...") that the LLM emits at the open —
        # even when trailing words keep it from being an exact placeholder match above.
        if re.match(r"^(waiting|still waiting|listening|i'?m waiting|i am waiting|no response|no reply)\b", low):
            return ""
        return text
