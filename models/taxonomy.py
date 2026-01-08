from __future__ import annotations

from functools import cached_property
from toon_python import encode
import dataclasses
import hashlib

@dataclasses.dataclass
class Taxonomy:
    job_id      : int
    question_id : str
    data        : dict

    @cached_property
    def hash(self) -> str:
        """Calcula um hash md5 para cacheamento e verificação de integridade."""
        data_str = str(sorted(self.data.items())).encode('utf-8')
        return hashlib.md5(data_str).hexdigest()
    
    @cached_property
    def size(self) -> int:
        """Retorna o número de rótulos de taxonomia."""
        return len(self.data.items())

    @cached_property
    def for_llm(self) -> str:
        """Coverte a taxonomia em uma string codificada para LLM como TOON."""
        return encode(dict(sorted(self.data.items())))
