from typing import List, Optional

from infraestructure.database import DB
from infraestructure.database_queries import fetch_batch_query
from interfaces.task import TaskProvider
from models.result import Result
from models.task import Task


class SqlTaskProvider(TaskProvider):
    def __init__(self, db: DB):
        super().__init__()
        self.db = db

    async def fetch_tasks_count(self) -> int:
        return 1

    async def fetch_batch(self, limit: Optional[int]) -> List[Task]:
        """Obtém uma lista de tarefas não processadas."""
        return self.db.query(fetch_batch_query(limit), model=Task)
    

    async def mark_processed(self, task_ids: List[int]) -> None:
        """Marca as tarefas como processadas."""
        self.db.execute_many(
            "UPDATE Comentarios SET flag = 1 WHERE id = ?",
            [(task_id,) for task_id in task_ids]
        )
    
    async def save_results(self, results: List[Result]) -> None:
        """Salva os resultados processados."""
        ...
        print(results)