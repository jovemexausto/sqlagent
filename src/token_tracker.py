from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

import tiktoken
from langchain_core.messages import AIMessage

from .token_pricing import PRICING


@dataclass
class TokenUsage:
    """Track token usage for a single operation."""
    model             : str = ""
    operation         : str = ""  # e.g., "agent_call", "tool_execution"
    timestamp         : datetime = field(default_factory=datetime.now)
    tool_name         : Optional[str] = None
    cached_tokens     : int = 0
    completion_tokens : int = 0
    prompt_tokens     : int = 0
    total_tokens      : int = 0

    @property
    def cost(self) -> float:
        """Calculate cost based on model pricing."""
        return calculate_cost(self.model, self.prompt_tokens, self.completion_tokens, cached_tokens=self.cached_tokens)


@dataclass
class SessionStats:
    """Track cumulative statistics for a session."""
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_cached_tokens: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    
    tool_calls: int = 0
    agent_calls: int = 0
    
    operations: List[TokenUsage] = field(default_factory=list)
    
    def add_usage(self, usage: TokenUsage):
        """Add token usage to session stats."""
        self.total_prompt_tokens     += usage.prompt_tokens
        self.total_completion_tokens += usage.completion_tokens
        self.total_tokens            += usage.total_tokens
        self.total_cost              += usage.cost
        self.total_cached_tokens     += usage.cached_tokens
        
        self.agent_calls += 1 if usage.operation == "agent_call"     else 0
        self.tool_calls  += 1 if usage.operation == "tool_execution" else 0
        
        self.operations.append(usage)
    
    def get_summary(self) -> Dict:
        """Get summary statistics."""
        return {
            "total_tokens"        : self.total_tokens,
            "prompt_tokens"       : self.total_prompt_tokens,
            "completion_tokens"   : self.total_completion_tokens,
            "cached_tokens"       : self.total_cached_tokens,
            "total_cost"          : f"${self.total_cost:.6f}",
            "agent_calls"         : self.agent_calls,
            "tool_calls"          : self.tool_calls,
            "avg_tokens_per_call" : self.total_tokens // max(self.agent_calls, 1),
        }

def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> float:
    """
    Calculate cost for token usage.
    
    Args:
        model: Model name
        prompt_tokens: Number of prompt tokens
        completion_tokens: Number of completion tokens
        cached_tokens: Number of cached input tokens
    
    Returns:
        Cost in USD
    """
    pricing = PRICING.get(model)

    if not pricing:
        raise ValueError(f"Pricing not found for model: {model}")
    
    # Calculate cost (pricing is per 1M tokens)
    prompt_cost = ((prompt_tokens - cached_tokens) / 1_000_000) * pricing["prompt"]
    completion_cost = (completion_tokens / 1_000_000) * pricing["completion"]
    cached_input_cost = (cached_tokens / 1_000_000) * pricing.get("cached_input", 0)
    
    return prompt_cost + completion_cost + cached_input_cost


def count_tokens(text: str, model: str = "gpt-4") -> int:
    """
    Count tokens in text using tiktoken.
    
    Args:
        text: Text to count tokens for
        model: Model name for encoding
    
    Returns:
        Number of tokens
    """
    try:
        encoding = tiktoken.encoding_for_model(model)
    except KeyError:
        # Default to cl100k_base for newer models
        encoding = tiktoken.get_encoding("cl100k_base")
    
    return len(encoding.encode(text))


def count_messages_tokens(messages: List, model: str = "gpt-4") -> int:
    """
    Count tokens in a list of messages.
    
    Args:
        messages: List of message dictionaries
        model: Model name
    
    Returns:
        Approximate token count
    """
    try:
        encoding = tiktoken.encoding_for_model(model)
    except KeyError:
        encoding = tiktoken.get_encoding("cl100k_base")
    
    tokens_per_message = 3  # Every message follows <|start|>{role/name}\n{content}<|end|>\n
    tokens_per_name = 1     # If there's a name, the role is omitted
    
    num_tokens = 0
    for message in messages:
        num_tokens += tokens_per_message
        
        if isinstance(message, dict):
            for key, value in message.items():
                if value:
                    num_tokens += len(encoding.encode(str(value)))
                if key == "name":
                    num_tokens += tokens_per_name
        else:
            # Handle LangChain message objects
            if hasattr(message, "content"):
                num_tokens += len(encoding.encode(str(message.content)))
    
    num_tokens += 3  # Every reply is primed with <|start|>assistant<|message|>
    
    return num_tokens


class TokenTracker:
    """Real-time token usage tracker."""
    
    def __init__(self, model: str = "gpt-5-mini"):
        self.model = model
        self.session_stats = SessionStats()
    
    def track_agent_call(self, messages: List, response: AIMessage) -> TokenUsage:
        """
        Track tokens for an agent call.
        
        Args:
            messages: Input messages
            response: LLM response
        
        Returns:
            TokenUsage object
        """
        metadata   = response.response_metadata
        usage_data = metadata["token_usage"]

        usage = TokenUsage(
            prompt_tokens     = usage_data.get("prompt_tokens", 0),
            completion_tokens = usage_data.get("completion_tokens", 0),
            cached_tokens     = usage_data.get("prompt_tokens_details", {}).get("cached_tokens", 0),
            total_tokens      = usage_data.get("total_tokens", 0),
            model             = self.model,
            operation         = "agent_call"
        )
        
        self.session_stats.add_usage(usage)
        return usage

    def track_tool_call(self, tool_name: str, args: Dict, result: str) -> TokenUsage:
        """
        Track tokens for a tool call.
        Note: Tool calls do not contribute to token totals or cost.
        
        Args:
            tool_name: Name of tool
            args: Tool arguments
            result: Tool result
        
        Returns:
            TokenUsage object
        """
        usage = TokenUsage(
            prompt_tokens       = 0,
            completion_tokens   = 0,
            cached_tokens = 0,
            total_tokens        = 0,
            model               = self.model,
            operation           = "tool_execution",
            tool_name           = tool_name
        )
        
        self.session_stats.add_usage(usage)
        return usage
    
    def get_stats(self) -> SessionStats:
        """Get current session statistics."""
        return self.session_stats
    
    def reset(self):
        """Reset session statistics."""
        self.session_stats = SessionStats()