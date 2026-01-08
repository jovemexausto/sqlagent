import math
from typing import Optional

from langchain_openai import ChatOpenAI

from models.task import Task
from models.taxonomy import Taxonomy

MODEL_TIERS = [
    {
        "name": "gpt-5-mini", 
        "max_complexity": 25,
        "reasoning_effort": "medium",
        "cost_per_1m_input": 0.25,
        "cost_per_1m_input_cached": 0.025,
        "cost_per_1m_output": 2.0,
        "kwargs": {},
    },
    {
        "name": "gpt-5.1",
        "max_complexity": 75,
        "reasoning_effort": "medium",
        "cost_per_1m_input": 1.25,
        "cost_per_1m_input_cached": 0.125,
        "cost_per_1m_output": 10.0,
        "kwargs": {
            "prompt_cache_retention": "24h",
        },
    },
    {
        "name": "gpt-5.2",
        "max_complexity": 100,
        "reasoning_effort": "medium",
        "cost_per_1m_input": 1.75,
        "cost_per_1m_input_cached": 0.175,
        "cost_per_1m_output": 14.0,
        "kwargs": {
            "prompt_cache_retention": "24h",
        },
    },

    # Modelo antigo, sem tier, apenas para compatibilidade.
    {
        "name": "gpt-4o", 
        "max_complexity": 0,
        "reasoning_effort": None,
        "cost_per_1m_input": 2.50,
        "cost_per_1m_input_cached": 0.25,
        "cost_per_1m_output": 10.0,
        "kwargs": {},
    },
]

def get_model_reasoning_effort(model_name: str) -> Optional[str]:
    for tier in MODEL_TIERS:
        if tier["name"] == model_name:
            return tier["reasoning_effort"]
    
    return None

def get_model_kwargs(model_name: str) -> dict:
    for tier in MODEL_TIERS:
        if tier["name"] == model_name:
           return tier.get("model_kwargs", {})
    
    return {}

def get_model_for_task(task: Task, taxonomy_size: int = 0) -> str:
    """
    Dynamically select GPT model based on task complexity using weighted scoring.
    """
    # TODO: implement config settings 
    # if Config.OPENAI_USE_LEGACY:
    #     return "gpt-4o"

    # Calculate complexity score (0-100)
    complexity = calculate_task_complexity(taxonomy_size, len(task.comment))
    
    # Select model based on complexity
    for tier in MODEL_TIERS:
        if complexity <= tier["max_complexity"]:
            return tier["name"]
    
    # Fallback to most capable model
    return MODEL_TIERS[-1]["name"]


def get_model_costs(model_name: str) -> tuple[float, float, float]:
    for tier in MODEL_TIERS:
        if tier["name"] == model_name:
            return (
                tier["cost_per_1m_input"], 
                tier["cost_per_1m_output"],
                tier.get("cost_per_1m_input_cached", tier["cost_per_1m_input"] * 0.1)
            )

    raise ValueError(f"Unknown model name: {model_name}")


def calculate_task_complexity(taxonomy_size: int, comment_length: int) -> float:
    if taxonomy_size == 0:
       return 100.0

    if taxonomy_size < 10:
       taxonomy_score = 0
    elif taxonomy_size < 100:
       taxonomy_score = 10 + ((taxonomy_size - 10) / 90) * 25
    else:
       taxonomy_score = min(100, 35 + (math.log10(taxonomy_size) - 2) * 40)
    
    if   comment_length < 50:
         comment_score  = 10
    elif comment_length < 150:
         comment_score  = 30
    elif comment_length < 250:
         comment_score  = 60
    else:
         comment_score  = min(100, 90 + (comment_length - 250) / 50)

    complexity = (taxonomy_score * 0.7) + (comment_score * 0.3)
    
    return min(100.0, max(0.0, complexity))


# single client instance per api-key
_clients: dict[str, ChatOpenAI] = {}

def get_openai_client(task: Task, taxonomy: Optional[Taxonomy] = None, model: Optional[str] = None) -> ChatOpenAI:
    global _clients
    
    if task.openai_api_key in _clients:
        return _clients[task.openai_api_key]
    else:
        if taxonomy:
            model_name = get_model_for_task(task, taxonomy.size)
        else:
            assert model is not None
            model_name = model

        model_reasoning = get_model_reasoning_effort(model_name)
        model_kwargs    = get_model_kwargs(model_name)

        model_explicit_kwargs = {}
        
        if  model_reasoning:
            model_explicit_kwargs["reasoning_effort"] = model_reasoning

        client = ChatOpenAI(
            model=model_name,
            temperature=1,
            api_key=lambda: task.openai_api_key,
            **model_explicit_kwargs,
            model_kwargs={
                **model_kwargs,
                "prompt_cache_key": taxonomy.hash if taxonomy else None
            },
        )

        _clients[task.openai_api_key] = client

        return client