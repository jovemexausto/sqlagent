from typing import Any
from langchain_core.tools import tool
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_experimental.tools import PythonREPLTool
from langchain_community.utilities import SQLDatabase

@tool
def calculate(expression: str) -> str:
    """
    Evaluate a mathematical expression safely using Python's eval. For more complex analysis consider python REPL tool.
    
    Args:
        expression: Mathematical expression to evaluate (e.g., "25 + 17 * 2")
    
    Returns:
        The result of the calculation
    """
    try:
        # Safe evaluation (limited to math operations)
        allowed_names = {"__builtins__": {}}
        result = eval(expression, allowed_names)
        return f"Result: {result}"
    except Exception as e:
        return f"Error: {str(e)}"

@tool
def get_current_time() -> str:
    """
    Get the current date and time.
    
    Returns:
        Current timestamp
    """
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# --- Toolkit global ---

_python_repl = PythonREPLTool()
_sql_toolkit = None
_tools = None

def get_tools(llm: Any, db_uri: str = "sqlite:///example.db") -> list:

    global _sql_toolkit
    if     _sql_toolkit is None:
           _sql_toolkit = SQLDatabaseToolkit(
               db  = SQLDatabase.from_uri(db_uri),
               llm = llm,
           )
    
    global _tools
    if     _tools is None:
           _tools = [
                calculate,
                get_current_time,
               _python_repl,
              *_sql_toolkit.get_tools()
           ]

    return _tools
