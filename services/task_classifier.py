from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import sys
from typing import Callable, Optional

from interfaces.task import TaskProvider
from interfaces.result import ResultFlusher
from interfaces.taxonomy import TaxonomyProvider
from models.task import Task
from models.result import Result

class TaskClassifier:
    def __init__(
        self,
        task_provider        : TaskProvider,
        taxonomy_provider    : TaxonomyProvider,
        result_queue         : ResultFlusher,
        classify_fn          : Callable[[Task], Result],
        batch_size           : int = 100,
        auto_flush_threshold : Optional[int] = 50,
        max_concurrency      : int = 8,
    ):
        self.task_provider        = task_provider
        self.taxonomy_provider    = taxonomy_provider
        self.result_queue         = result_queue
        self.classify_fn          = classify_fn
        self.batch_size           = batch_size
        self.auto_flush_threshold = auto_flush_threshold
        self.max_concurrency      = max_concurrency

        self.stats = {
            "processed"  : 0,
            "successful" : 0,
            "failed"     : 0,
            "flushed"    : 0,
        }

        self._executor = ThreadPoolExecutor(max_workers=max_concurrency)

    async def _classify_single(self, task: Task) -> Optional[Result]:
        try:
            result = await asyncio.to_thread(self.classify_fn, task)
            return result
        except Exception as exc:
            import traceback
            traceback.print_stack(file=sys.stdout)
            print(f"Failed to classify task {getattr(task, 'comment_id', 'unknown')}: {exc}")
            return None

    async def process_task(self, task: Task) -> None:
        self.stats["processed"] += 1
        result = await self._classify_single(task)

        if result:
            await self.result_queue.add(result)
            self.stats["successful"] += 1

            if self.auto_flush_threshold and len(self.result_queue) >= self.auto_flush_threshold:
                await self.flush()
        else:
            self.stats["failed"] += 1

    async def process_batch(self) -> int:
        tasks = await self.task_provider.fetch_batch(self.batch_size)
        
        if not tasks:
            return 0

        print(f"Processing {len(tasks)} tasks in parallel...")

        # Process all tasks concurrently
        await asyncio.gather(*(self.process_task(task) for task in tasks))

        # Flush after batch
        await self.flush()
        return len(tasks)

    async def run(self, max_batches: Optional[int] = None) -> None:
        batch_count = 0
        try:
            while True:
                processed = await self.process_batch()
                if processed == 0:
                    print("No more tasks available. Stopping.")
                    break

                batch_count += 1
                if max_batches and batch_count >= max_batches:
                    print(f"Reached max_batches ({max_batches}). Stopping.")
                    break

        except (KeyboardInterrupt, asyncio.CancelledError):
            print("\nShutdown requested...")
        finally:
            await self.shutdown()

    async def flush(self) -> int:
        flushed = await self.result_queue.flush()
        if flushed:
            print(f"Flushed {flushed} results.")
        return flushed

    async def shutdown(self) -> None:
        print("Shutting down gracefully...")
        await self.flush()
        await self.result_queue.close()
        self._executor.shutdown(wait=True)