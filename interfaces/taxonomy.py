from abc import ABC, abstractmethod

from models.task import Task
from models.taxonomy import Taxonomy


class TaxonomyProvider(ABC):
    """Interface para buscar tarefas a processar"""
    _cache: dict[str, Taxonomy] = {}
    
    @abstractmethod
    def _get_taxonomy_json(self, question_id: str, job_id: int) -> dict:
        """Busca rótulos de taxonomia como { categoria: [subcategoria{ id, name }] }"""
        pass

    def get_taxonomy_for_task(self, task: Task) -> Taxonomy:
        """Busca taxonomia para uma tarefa específica"""
        if  task.taxonomy_cache_key in self._cache:
            return self._cache[task.taxonomy_cache_key]
        else:
            taxonomy_data = self._get_taxonomy_json(task.question, task.job_id)
            taxonomy = Taxonomy(
                question_id = task.question,
                job_id      = task.job_id,
                data        = taxonomy_data
            )
            self._cache[task.taxonomy_cache_key] = taxonomy
            return taxonomy
