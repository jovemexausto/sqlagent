from typing import Any
from models.cost import Usage


def parse_usage_from_request(model_name: str, response_metadata: Any) -> Usage:
    data = response_metadata.get("token_usage", {})
    prompt_details    = data.get("prompt_tokens_details", {})
    prompt_tokens_cached     = prompt_details.get("prompt_tokens_cached", 0)
    completion_tokens = data.get("completion_tokens", 0)
    prompt_tokens     = data.get("prompt_tokens", 0)
    total_tokens      = data.get("total_tokens", 0)

    return Usage(
        model_name,
        prompt_tokens,
        completion_tokens,
        prompt_tokens_cached,
        total_tokens
    )