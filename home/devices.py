"""A pretend house, kept in one JSON file per home so it outlives any process."""

import json
import os
import random
import re
from pathlib import Path

from home.models import Action
from home.rules import is_valid_value

STATE_DIR = Path(os.environ.get("HOME_STATE_DIR", ".home"))
FLAKINESS = float(os.environ.get("HOME_FLAKINESS", "0.2"))

INITIAL_STATE = {
    "lights": "on",
    "heating": "21",
    "water": "open",
    "front_door": "unlocked",
    "alarm": "disarmed",
    "fridge": "on",
}


class DeviceOffline(Exception):
    """Worth retrying: home networks are like this."""


class DeviceBroken(Exception):
    """Not worth retrying: somebody has to go and look."""


def _file(home_id: str) -> Path:
    if not re.fullmatch(r"[a-z0-9-]{1,64}", home_id):
        raise ValueError("home_id may only contain a-z, 0-9 and dashes")
    return STATE_DIR / f"{home_id}.json"


def read(home_id: str) -> dict[str, str]:
    path = _file(home_id)
    return json.loads(path.read_text()) if path.exists() else dict(INITIAL_STATE)


def write(home_id: str, state: dict[str, str]) -> None:
    path = _file(home_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(path)


def apply(home_id: str, action: Action, rng: random.Random | None = None) -> None:
    """Set a device to a value. Setting it twice is harmless, so retries are safe."""
    if not is_valid_value(action):
        raise ValueError(f"cannot set {action.device} to {action.value}")
    state = read(home_id)
    if state.get(action.device) == "broken":
        raise DeviceBroken(action.device)
    if (rng or random).random() < FLAKINESS:
        raise DeviceOffline(action.device)
    if state.get("stuck") == action.device:
        return  # the worst kind of failure: it says yes and does nothing
    state[action.device] = action.value
    write(home_id, state)
