from __future__ import annotations

import dataclasses
from typing import List

from models.cost import Cost
from models.labeling import Label
from models.sentiment import Sentiment
from models.task import Task


@dataclasses.dataclass
class Result:
    """Representa o resultado do processamento de uma tarefa."""
    task         : Task
    labels       : List[Label]
    sentiment    : Sentiment
    embedding    : List[float]
    cost         : Cost
    from_similar : bool = False