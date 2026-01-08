from functools import cache
from typing import List

from langchain_openai import OpenAIEmbeddings
from models.labeling import LabelPrediction
from models.sentiment import SentimentPrediction
from utils.cache import remember
from utils.misc import get_openai_client
from interfaces.ai import ModelProvider
from models.task import Task
from models.taxonomy import Taxonomy
from utils.prompt import formated_classification_prompt, formated_sentiment_prompt, formated_task_context
from langchain_core.messages import HumanMessage


class OpenaiModelProvider(ModelProvider):
    @remember(maxsize=1024, key_args=['task.comment', 'taxonomy.hash'], persist=True, per_instance=False)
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
        model = get_openai_client(task, model="gpt-5-mini") 
        tools = model.with_structured_output(schema=SentimentPrediction)

        system  = formated_sentiment_prompt()
        context = formated_task_context(task)
        input   = HumanMessage(content=f"Entrada:\n{task.comment}")

        return tools.invoke([ system, context, input ]) # type: ignore

    
    @remember(maxsize=1024, key_args=['task.comment'], persist=True, per_instance=False)
    def extract_embedding(self, task: Task) -> List[float]:
        
        @cache
        def get_model(opena_api_key: str):
            return OpenAIEmbeddings(model="text-embedding-3-small", api_key=lambda: opena_api_key)
    
        return get_model(task.openai_api_key).embed_query(task.comment)
    