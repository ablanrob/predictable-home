"""Runs the path's code. Stop it whenever you like; runs continue when it is back."""

import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor

from temporalio.client import Client
from temporalio.worker import Worker

from home import activities
from home.workflows import AwayPath

TASK_QUEUE = "home"


def make_worker(client: Client, **options) -> Worker:
    return Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[AwayPath],
        activities=activities.ALL,
        activity_executor=ThreadPoolExecutor(10),
        **options,
    )


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    client = await Client.connect(os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"))
    print("worker ready, Ctrl+C to stop", flush=True)
    await make_worker(client).run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
