from __future__ import annotations

import asyncio
import sys
from typing import List, Callable, Awaitable
from models.result import Result
from interfaces.result import ResultFlusher


class AsyncResultQueue(ResultFlusher):
    """
    Async-aware result queue that supports both sync and async flush callbacks.
    Graceful shutdown with final flush.
    """

    def __init__(
        self,
        flush_callback: Callable[[List[Result]], Awaitable[None] | None],
    ):
        self._queue: asyncio.Queue[Result] = asyncio.Queue()
        self._flush_callback = flush_callback
        self._shutdown = False

    async def add(self, result: Result) -> None:
        if self._shutdown:
            return
        await self._queue.put(result)

    async def flush(self) -> int:
        if self._queue.empty():
            return 0

        items: List[Result] = []
        while not self._queue.empty():
            try:
                items.append(self._queue.get_nowait())
            except asyncio.QueueEmpty:
                break  # Safety in case of concurrent access

        if not items:
            return 0

        try:
            # Support both sync and async callbacks seamlessly
            result = self._flush_callback(items)
            if asyncio.iscoroutine(result):
                await result
            # If sync, it runs immediately (no await needed)
            return len(items)
        except Exception as exc:
            print(f"Error during flush: {exc}", file=sys.stderr)
            # Re-queue on failure to avoid data loss
            for item in reversed(items):  # Preserve order
                if not self._shutdown:
                    await self._queue.put(item)
            raise

    def __len__(self) -> int:
        return self._queue.qsize()

    async def close(self) -> None:
        """Flush remaining items on shutdown"""
        if self._shutdown:
            return
        self._shutdown = True

        pending = self._queue.qsize()
        if pending > 0:
            print(f"Flushing {pending} pending results on shutdown...")
            try:
                await self.flush()
            except Exception as exc:
                print(f"Failed to flush remaining results during shutdown: {exc}", file=sys.stderr)