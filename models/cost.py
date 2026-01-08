from dataclasses import dataclass
from typing import Any, List

from models.task import Task
from utils.misc import get_model_costs, get_model_for_task

@dataclass
class Usage:
    model_name           : str = ""
    prompt_tokens        : int = 0
    completion_tokens    : int = 0
    prompt_tokens_cached : int = 0
    total_tokens         : int = 0

    def update(self, data: Any):
        keys = ['total_tokens', 'prompt_tokens', 'completion_tokens', 'prompt_tokens_cached']
        for key in keys:
            if hasattr(data, key) and hasattr(self, key):
                setattr(self, key, getattr(data, key))
        
        return self
    
    def for_task(self, task: Task):
        self.model_name = get_model_for_task(task)
        
        return self

@dataclass
class Cost:
    cost       : float = 0.0
    tokens_in  : int   = 0
    tokens_out : int   = 0

def calculate_total_cost(usages: List[Usage]) -> Cost:
    """
    Calculate the total cost and token usage from a list of Usage records.
    
    Args:
        usages: List of Usage objects (can be empty)
    
    Returns:
        Cost object with aggregated cost, input tokens, and output tokens
    """
    total_cost = 0.0
    total_tokens_in = 0
    total_tokens_out = 0

    for usage in usages:
        if usage.total_tokens == 0:
            continue  # Skip empty usages

        # Get costs per million tokens for the model
        cost_per_1m_input, cost_per_1m_output, cost_per_1m_input_cached = get_model_costs(usage.model_name)

        # Convert to cost per single token
        input_cost = cost_per_1m_input / 1_000_000.0
        cached_cost = cost_per_1m_input_cached / 1_000_000.0
        output_cost = cost_per_1m_output / 1_000_000.0

        # Regular (non-cached) input tokens
        regular_input_tokens = max(0, usage.prompt_tokens - usage.prompt_tokens_cached)

        # Calculate cost for this usage
        price = (
            regular_input_tokens * input_cost +
            usage.prompt_tokens_cached * cached_cost +
            usage.completion_tokens * output_cost
        )

        total_cost += float(price)
        total_tokens_in += usage.prompt_tokens
        total_tokens_out += usage.completion_tokens

    return Cost(
        cost=total_cost,
        tokens_in=total_tokens_in,
        tokens_out=total_tokens_out
    )