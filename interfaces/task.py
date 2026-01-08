from abc import ABC, abstractmethod
from typing import List

from models.result import Result
from models.task import Task


class TaskProvider(ABC):
    """Interface for fetching tasks to process"""
    
    @abstractmethod
    async def fetch_tasks_count(self) -> int:
        """Fetch total of pending tasks"""
        pass

    @abstractmethod
    async def fetch_batch(self, limit: int) -> List[Task]:
        """Fetch a batch of unprocessed tasks"""
        pass
    
    @abstractmethod
    async def mark_processed(self, task_ids: List[int]) -> None:
        """Mark tasks as processed"""
        pass
    
    @abstractmethod
    async def save_results(self, results: List[Result]) -> None:
        """Save processing results"""
        pass