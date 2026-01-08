from __future__ import annotations

import dataclasses
from pydantic import BaseModel, Field, field_validator

@dataclasses.dataclass
class Sentiment:
    """Representa o resultado de sentimento para uma tarefa"""
    score      : float = 0.0
    sentiment  : str   = "neutro"
    emotion    : str   = "neutro"


class SentimentPrediction(BaseModel):
    score: float = Field(
        description="Pontuação de sentimento variando de -1.0 (negativo) a 1.0 (positivo), em que 0.0 é neutro",
        default=0.0
    )

    sentiment: str = Field(
        description="Sentimento do conteúdo (positivo, negativo ou neutro)",
        default="neutro"
    )

    emotion: str = Field(
        description="Tom emocional do conteúdo (felicidade, alegria, neutro, tristeza, raiva, indefinido etc)",
        default="neutro"
    )

    @field_validator("sentiment")
    def validar_sentimento(cls, v: str) -> str:
        if v in ["positivo", "negativo", "neutro"]:
            return v
        else:
            raise ValueError("Sentimento inválido")