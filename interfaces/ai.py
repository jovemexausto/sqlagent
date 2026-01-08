from abc import ABC, abstractmethod

from models.labeling import LabelPrediction
from models.sentiment import SentimentPrediction
from models.task import Task
from models.taxonomy import Taxonomy


class ModelProvider(ABC):
    @abstractmethod
    def predict_labels(self, task: Task, taxonomy: Taxonomy) -> LabelPrediction:
        ...
    
    @abstractmethod
    def predict_sentiment(self, task: Task) -> SentimentPrediction:
        ...

    @abstractmethod
    def extract_embedding(self, task: Task) -> list[float]:
        ...