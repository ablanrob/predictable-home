"""The interface. A voice assistant or an app could replace it without touching the path."""

import argparse
import asyncio
import json
import os

from temporalio.client import Client, WorkflowUpdateFailedError
from temporalio.exceptions import WorkflowAlreadyStartedError

from home import devices
from home.models import DAY, AwayRequest
from home.worker import TASK_QUEUE
from home.workflows import AwayPath


def nights(text: str) -> int:
    value = int(text)
    if not 1 <= value <= 60:
        raise argparse.ArgumentTypeError("must be between 1 and 60")
    return value


async def main() -> None:
    parser = argparse.ArgumentParser(prog="home")
    parser.add_argument("--home", default="my-home")
    commands = parser.add_subparsers(dest="command", required=True)
    away = commands.add_parser("away", help="we're going away")
    away.add_argument("--nights", type=nights, required=True)
    away.add_argument("--fast", action="store_true", help="one night lasts 5 seconds")
    for name in ("status", "approve", "decline", "back", "result", "devices"):
        commands.add_parser(name)
    args = parser.parse_args()

    if args.command == "devices":
        print(json.dumps(devices.read(args.home), indent=2))
        return

    client = await Client.connect(os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"))
    path_id = f"away-{args.home}"  # one trip at a time per home

    if args.command == "away":
        request = AwayRequest(args.home, args.nights, 5 if args.fast else DAY)
        try:
            await client.start_workflow(AwayPath.run, request, id=path_id, task_queue=TASK_QUEUE)
        except WorkflowAlreadyStartedError:
            raise SystemExit("this home already has a trip in progress") from None
        print(f"started {path_id}")
        return

    path = client.get_workflow_handle_for(AwayPath.run, path_id)
    if args.command == "status":
        print(json.dumps(await path.query(AwayPath.status), indent=2))
    elif args.command in ("approve", "decline"):
        try:
            print(await path.execute_update(AwayPath.decide, args.command == "approve"))
        except WorkflowUpdateFailedError as err:
            raise SystemExit(str(err.cause)) from None
    elif args.command == "back":
        await path.signal(AwayPath.back_early)
        print("welcome back")
    elif args.command == "result":
        print(await path.result())


if __name__ == "__main__":
    asyncio.run(main())
