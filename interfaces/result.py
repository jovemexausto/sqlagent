from abc import ABC, abstractmethod

from models.result import Result


class ResultFlusher(ABC):
    """Abstract interface for anything that can queue and flush results."""

    @abstractmethod
    async def add(self, result: Result) -> None:
        ...

    @abstractmethod
    async def flush(self) -> int:
        """Flush pending results and return count flushed."""
        ...

    @abstractmethod
    async def close(self) -> None:
        """Perform any necessary cleanup."""
        ...

    @abstractmethod
    def __len__(self) -> int:
        """Return number of pending items."""
        ...