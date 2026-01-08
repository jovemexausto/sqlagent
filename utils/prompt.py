from functools import cache
from langchain_core.messages import SystemMessage

from models.task import Task

@cache
def formated_classification_prompt(taxonomy_str: str) -> SystemMessage:
    with open('prompts/classification.md') as f:
        text = f.read().strip().replace("{TAXONOMY_PLACEHOLDER}", taxonomy_str)
        return SystemMessage(content=text)
    
@cache
def formated_sentiment_prompt() -> SystemMessage:
    with open('prompts/sentiment.md') as f:
        text = f.read().strip()
        return SystemMessage(content=text)
    

def formated_task_context(task: Task) -> SystemMessage:
    context_parts = []
    if task.context:
        context_parts.append(task.context)
    if task.question_context:
        context_parts.append(task.question_context)

    if not context_parts:
        return SystemMessage(content="")

    context = "\n---\n".join([f"{part}" for part in context_parts])

    return SystemMessage(content=context)