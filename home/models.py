"""The contract of the path: what goes in, what moves between steps, what comes out."""

from dataclasses import dataclass, field

DAY = 24 * 60 * 60


@dataclass
class AwayRequest:
    """Input: the intent of whoever lives here."""

    home_id: str
    nights: int
    seconds_per_night: float = DAY  # shortened for demos and tests
    approval_timeout_seconds: float = DAY


@dataclass
class Action:
    device: str
    value: str


@dataclass
class ProposalInput:
    home_state: dict[str, str]
    nights: int
    feedback: list[str]


@dataclass
class ApplyInput:
    home_id: str
    action: Action


@dataclass
class GateResult:
    problems: list[str]
    actions: list[Action]  # the same actions, in the order the house wants


@dataclass
class AwayResult:
    """Output: always one of a short, known list of outcomes."""

    outcome: str  # completed | declined | expired | rolled_back
    proposals: int
    used_default_plan: bool
    stages: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)  # why it was rolled back
