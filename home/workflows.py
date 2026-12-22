"""The path: "we're going away". Read `run` top to bottom and you know what can happen."""

import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

with workflow.unsafe.imports_passed_through():
    from home import activities
    from home.models import Action, ApplyInput, AwayRequest, AwayResult, ProposalInput

MAX_PROPOSALS = 3
# Coming home restores comfort. Opening up the house is left to a person.
STAYS_SECURE = {"front_door", "alarm"}

STEP = {
    "start_to_close_timeout": timedelta(seconds=30),
    "retry_policy": RetryPolicy(
        initial_interval=timedelta(milliseconds=200),
        maximum_interval=timedelta(seconds=5),
        maximum_attempts=10,
    ),
}


@workflow.defn
class AwayPath:
    def __init__(self) -> None:
        self._stages: list[str] = []
        self._plan: list[Action] = []
        self._approved: bool | None = None
        self._back_early = False
        self._proposals = 0
        self._used_default = False
        self._problems: list[str] = []

    @workflow.run
    async def run(self, request: AwayRequest) -> AwayResult:
        self._enter("read_home")
        before = await workflow.execute_activity(activities.read_home, request.home_id, **STEP)

        self._plan = await self._agree_on_plan(before, request.nights)

        self._enter("approval")
        try:
            await workflow.wait_condition(
                lambda: self._approved is not None,
                timeout=timedelta(seconds=request.approval_timeout_seconds),
            )
        except asyncio.TimeoutError:
            return self._finish("expired")
        if not self._approved:
            return self._finish("declined")

        self._enter("secure_home")
        applied: list[Action] = []
        try:
            for action in self._plan:
                await self._apply(request.home_id, action)
                applied.append(action)
            # Every step said it worked. Look at the house before believing it.
            self._enter("verify")
            self._problems = await workflow.execute_activity(
                activities.verify_home, request.home_id, **STEP
            )
        except ActivityError as err:
            self._problems = [f"a step failed: {err.cause}"]
        if self._problems:
            self._enter("undo")
            for action in reversed(applied):
                await self._apply(request.home_id, Action(action.device, before[action.device]))
            return self._finish("rolled_back")

        self._enter("away")
        try:
            await workflow.wait_condition(
                lambda: self._back_early,
                timeout=timedelta(seconds=request.nights * request.seconds_per_night),
            )
        except asyncio.TimeoutError:
            pass  # the trip lasted as long as planned

        self._enter("welcome_back")
        for action in self._plan:
            if action.device not in STAYS_SECURE:
                await self._apply(request.home_id, Action(action.device, before[action.device]))
        return self._finish("completed")

    async def _agree_on_plan(self, before: dict[str, str], nights: int) -> list[Action]:
        """The agent proposes, the rules decide, and the number of tries is fixed."""
        feedback: list[str] = []
        for _ in range(MAX_PROPOSALS):
            self._enter("propose")
            self._proposals += 1
            proposal = await workflow.execute_activity(
                activities.propose_plan, ProposalInput(before, nights, feedback), **STEP
            )
            self._enter("check")
            verdict = await workflow.execute_activity(activities.check_plan, proposal, **STEP)
            if not verdict.problems:
                return verdict.actions
            feedback = verdict.problems
        self._enter("default_plan")
        self._used_default = True
        return await workflow.execute_activity(activities.default_plan, **STEP)

    async def _apply(self, home_id: str, action: Action) -> None:
        await workflow.execute_activity(activities.apply_action, ApplyInput(home_id, action), **STEP)

    def _enter(self, stage: str) -> None:
        self._stages.append(stage)

    def _finish(self, outcome: str) -> AwayResult:
        return AwayResult(
            outcome, self._proposals, self._used_default, self._stages, self._problems
        )

    @workflow.update
    async def decide(self, approve: bool) -> str:
        self._approved = approve
        return "approved" if approve else "declined"

    @decide.validator
    def _can_decide(self, approve: bool) -> None:
        if self._stages[-1:] != ["approval"] or self._approved is not None:
            raise ValueError("there is no plan waiting for a decision")

    @workflow.signal
    def back_early(self) -> None:
        self._back_early = True

    @workflow.query
    def status(self) -> dict:
        return {
            "stage": self._stages[-1] if self._stages else "starting",
            "plan": [f"{a.device} -> {a.value}" for a in self._plan],
            "proposals": self._proposals,
            "used_default_plan": self._used_default,
        }
