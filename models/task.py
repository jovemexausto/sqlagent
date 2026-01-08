from __future__ import annotations

import dataclasses
from typing import Optional


@dataclasses.dataclass
class Task:
    """Representa uma tarefa de classificação com todos os seus atributos."""
    job_id                : int
    comment_id            : int
    # Texto do comentário a ser classificado
    comment               : str
    # Instruções extras para o Job de classificação
    context               : Optional[str]
    company               : str
    openai_api_key        : str
    # Código de Pergunta
    question              : str
    # Instrução ou a pergunta propriamente
    question_context      : Optional[str]
    # Configuração da analise de sentimento
    should_generate_score : bool
    # CAMPOS DESCONTINUADOS
    desired_similarity    : float # usando configuração de nível de aplicação: SIMILARITY_THRESHOLD
    vector_store_id       : str   # usando taxonomy hash em vez disso para garantir isolamento e eficiência

    @property
    def id(self) -> int:
        return self.comment_id
    
    @property
    def taxonomy_cache_key(self) -> str:
        return f"{self.job_id}_{self.question}"