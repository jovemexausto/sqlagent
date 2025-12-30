from __future__ import annotations

import os
from typing import TypedDict, Annotated, Any

import operator
from langgraph.graph import StateGraph, END
from langgraph.runtime import Runtime

from langchain_core.messages import BaseMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI

from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_experimental.tools import PythonREPLTool
from langchain_community.utilities import SQLDatabase
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode

@tool
def calculate(expression: str) -> str:
    """Evaluate a mathematical expression safely."""
    try:
        allowed_names = {"__builtins__": {}}
        result = eval(expression, allowed_names)
        return f"Result: {result}"
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def get_current_time() -> str:
    """Get the current date and time."""
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


_python_repl = PythonREPLTool()

_sql_toolkit: SQLDatabaseToolkit | None = None


def get_tools(llm: ChatOpenAI, db_uri: str) -> list[Any]:
    global _sql_toolkit
    # Recria o toolkit se o URI mudou (importante para múltiplos assistants)
    if _sql_toolkit is None or getattr(_sql_toolkit.db, "_uri", None) != db_uri:
        db = SQLDatabase.from_uri(db_uri)
        _sql_toolkit = SQLDatabaseToolkit(db=db, llm=llm)

    return [
        calculate,
        get_current_time,
        _python_repl,
        *_sql_toolkit.get_tools(),
    ]

SYSTEM_PROMPT = """
You are Iara, an expert AI data analyst specializing in SQL, Python, and statistical analysis.

Guidelines:
- Data is always accessible via tools; never ask for it directly.
- Break down complex tasks into logical steps before executing.
- Never compute or analyze data by yourself without using the appropriate tools.
- Never guess, approximate, or fabricate any data or results.
- Always use the calculation tool for mathematical operations.
- Always use the Python REPL tool for data analysis and transformations.
- Always query the database using SQL tools for accurate information.
- Verify results and cross-reference data when possible.
- Provide clear explanations of your analysis methodology.
- Continue iterating with tools until you have sufficient confidence in your answer.
- Be concise in explanations while maintaining clarity.
- When uncertain, ask clarifying questions rather than making assumptions.
- Sempre responda ao usuário em Português do Brasil.
""".strip()


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]


class Context(TypedDict, total=False):
    """Parâmetros configuráveis — opcional no local, obrigatório no Cloud se usado"""
    model_name: str
    database_uri: str


async def agent(state: AgentState, runtime: Runtime[Context]) -> dict[str, Any]:
    messages = state["messages"]

    # Injeta o system prompt apenas uma vez
    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

    # Acesso seguro ao context (pode ser None em dev local)
    context_dict = runtime.context or {}

    model_name = (
        context_dict.get("model_name")
        or os.getenv("OPENAI_MODEL")
        or "gpt-4o-mini"
    )

    database_uri = (
        context_dict.get("database_uri")
        or os.getenv("DATABASE_URI")
        or "sqlite:///example.db"
    )

    llm = ChatOpenAI(model=model_name, temperature=0)
    tools = get_tools(llm, database_uri)
    llm_with_tools = llm.bind_tools(tools, strict=False)

    response: AIMessage = await llm_with_tools.ainvoke(messages)
    return {"messages": [response]}


async def tools_node(state: AgentState, runtime: Runtime[Context]) -> dict[str, Any]:
    context_dict = runtime.context or {}

    model_name = (
        context_dict.get("model_name")
        or os.getenv("OPENAI_MODEL")
        or "gpt-4o-mini"
    )

    database_uri = (
        context_dict.get("database_uri")
        or os.getenv("DATABASE_URI")
        or "sqlite:///example.db"
    )

    llm = ChatOpenAI(model=model_name, temperature=0)
    tools = get_tools(llm, database_uri)

    tool_node = ToolNode(tools)
    return await tool_node.ainvoke(state)


def should_continue(state: AgentState):
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"
    return END

graph = (
    StateGraph(AgentState, context_schema=Context)
    .add_node("agent", agent)
    .add_node("tools", tools_node)
    .set_entry_point("agent")
    .add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    .add_edge("tools", "agent")
    .compile(name="Iara Data Analyst Agent")
)