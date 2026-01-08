from abc import ABC, abstractmethod
from typing import Any, Dict, List

from models.result import Result


class VectorStore(ABC):
    """Interface for vector database operations"""
    
    @abstractmethod
    async def search_similar(
        self, 
        embedding: List[float], 
        limit: int = 5,
        threshold: float = 0.9
    ) -> List[Dict[str, Any]]:
        """Search for similar embeddings"""
        pass
    
    @abstractmethod
    async def store(
        self, 
        task_id: str,
        embedding: List[float], 
        result: Result
    ) -> None:
        """Store embedding with result"""
        pass