
from typing import List
from pydantic import BaseModel, Field


class Label(BaseModel):
    name: str = Field(..., description="Label name (e.g., 'Elenco', 'Roteiro', 'Outros')")
    id:   int = Field(..., description="Label ID from taxonomy")


class LabelPrediction(BaseModel):
    labels: List[Label] = Field(
        ...,
        description="List of labels that apply to the text. Each label must have both name and ID from the taxonomy.",
        min_length=1
    )

    @property
    def label_ids(self):
        return [label.id for label in self.labels]