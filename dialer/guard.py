"""Single source of truth for which number this bot is allowed to dial.

PGAI's challenge instructions warn that the test-account confirmation screen
shows a different phone number. This module exists so there is exactly one
place in the codebase where the target number is allowed to be changed.
"""

TARGET_NUMBER = "+18054398008"


def validate_target(number: str) -> str:
    if number != TARGET_NUMBER:
        raise ValueError(
            f"Refusing to call {number!r} — this bot is only allowed to call {TARGET_NUMBER}."
        )
    return number
