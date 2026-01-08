from typing import List
from models.labeling import LabelPrediction
from models.sentiment import SentimentPrediction
from utils.cache import remember
from utils.misc import get_openai_client
from interfaces.ai import ModelProvider
from models.task import Task
from models.taxonomy import Taxonomy
from utils.prompt import formated_classification_prompt, formated_task_context
from langchain_core.messages import HumanMessage


class OpenaiModelProvider(ModelProvider):
        
    @remember(maxsize=1024, key_args=['task.comment', 'taxonomy.hash'], persist=True)
    def predict_labels(self, task: Task, taxonomy: Taxonomy) -> LabelPrediction:
        # Modelo obtido dinamicamente para a terefa
        model = get_openai_client(task, taxonomy)
        tools = model.with_structured_output(schema=LabelPrediction)

        # Instruções em formato de chat history
        system  = formated_classification_prompt(taxonomy.for_llm)
        context = formated_task_context(task)
        input   = HumanMessage(content=f"Entrada:\n{task.comment}")
        
        # Retorna a interface LabelPrediction esperada
        return tools.invoke([ system, context, input ]) # type: ignore

    @remember(maxsize=1024, key_args=['task.comment'])
    def predict_sentiment(self, task: Task) -> SentimentPrediction:
        raise NotImplementedError()
    
    @remember(maxsize=1024, key_args=['task.comment'])
    def extract_embedding(self, task: Task) -> List[float]:
        return []
    

    