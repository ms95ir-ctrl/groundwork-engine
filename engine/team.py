"""The team on the screen: project managers and agents (config/team.yaml) and the example prompts (config/prompts.yaml).

  pms()                 -> [pm profile]            3, one per sector
  agents()              -> [agent profile + tools] 6, one per department, tools from the catalog
  pm(pm_id) / agent(id) -> one profile (KeyError if unknown)
  pm_for_sector(sector) -> the PM whose sector it is
  example_prompts()     -> [{id, text, kind}]      the scrollable bar under the prompt box
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from engine.coordinator import catalog

ROOT = Path(__file__).resolve().parent.parent
TEAM_FILE = ROOT / "config" / "team.yaml"
PROMPTS_FILE = ROOT / "config" / "prompts.yaml"


@lru_cache(maxsize=None)
def _team() -> dict:
    return yaml.safe_load(TEAM_FILE.read_text(encoding="utf-8"))


def pms() -> list[dict]:
    return [dict(p) for p in _team()["project_managers"]]


def pm(pm_id: str) -> dict:
    for p in pms():
        if p["id"] == pm_id:
            return p
    raise KeyError(f"unknown project manager {pm_id}")


def pm_for_sector(sector: str) -> dict:
    return next((p for p in pms() if p["sector"] == sector), pms()[0])


def agents() -> list[dict]:
    cat = catalog()
    return [{**a, "tools": [{"id": t["id"], "name": t["name"]} for t in cat if t["department"] == a["id"]]}
            for a in _team()["agents"]]


def agent(agent_id: str) -> dict:
    for a in agents():
        if a["id"] == agent_id:
            return a
    raise KeyError(f"unknown agent {agent_id}")


@lru_cache(maxsize=None)
def _prompts() -> tuple[dict, ...]:
    return tuple(yaml.safe_load(PROMPTS_FILE.read_text(encoding="utf-8"))["prompts"])


def example_prompts() -> list[dict]:
    return [dict(p) for p in _prompts()]
