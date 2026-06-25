"""Scenario config: defines a 'patient' persona and the conversational goal it pursues."""

from pathlib import Path

import yaml
from pydantic import BaseModel


class ScenarioConfig(BaseModel):
    name: str
    category: str
    persona_description: str
    goal: str
    success_criteria: list[str] = []
    edge_case_behavior: str | None = None
    max_turns: int = 20

    @classmethod
    def load(cls, path: str | Path) -> "ScenarioConfig":
        with open(path) as f:
            data = yaml.safe_load(f)
        return cls(**data)
