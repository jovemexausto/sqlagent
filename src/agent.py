import os
import operator
import hashlib

from typing import TypedDict, Annotated, Literal, Tuple, List
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI

from .tools import get_tools
from .debug import DebugLogger
from .token_tracker import TokenTracker


class AgentState(TypedDict):
    """State of the agent."""
    messages: Annotated[list[BaseMessage], operator.add]


class Agent:
    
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
    - Sempre responda ao usuário Português do Brasil.
    """.strip()
    
    def __init__(self, debug: bool = True, track_tokens: bool = True):
        self.debug = debug
        self.track_tokens = track_tokens
    
        self.model_name = os.getenv("OPENAI_MODEL", "gpt-5-mini")
        
        self.token_tracker = TokenTracker(model=self.model_name) if track_tokens else None
      
        self.llm = ChatOpenAI(
            model=self.model_name,
            model_kwargs={"prompt_cache_key": hashlib.md5(self.SYSTEM_PROMPT.encode()).hexdigest()},
            temperature=0,
        )

        self.llm_with_tools = self.llm.bind_tools(get_tools(self.llm), strict=False)

        self.graph = self._build_graph()
        
        self.logger = DebugLogger(verbose=debug, track_tokens=track_tokens)
    
    def _build_graph(self):
        """Build and compile the LangGraph workflow."""
        
        def agent_node(state: AgentState) -> AgentState:
            """Main agent reasoning node."""
            self.logger.log_state_change("AGENT NODE", dict(state))
            
            messages = state["messages"]
            
            if not any(isinstance(msg, SystemMessage) for msg in messages):
                message = SystemMessage(content=self.SYSTEM_PROMPT)
                messages.insert(0, message)

            response = self.llm_with_tools.invoke(messages)

            if self.token_tracker:
               usage = self.token_tracker.track_agent_call(messages, response)
               self.logger.log_token_usage(usage)

            self.logger.log_agent_thinking(response)
            
            if hasattr(response, "content") and response.content:
                if not (isinstance(response, AIMessage) and response.tool_calls):
                    self.logger.log_direct_response_attempt(str(response.content))
            
            return {"messages": [response]}
        
        base_tool_node = ToolNode(get_tools(self.llm))
        
        def debug_tool_node(state: AgentState) -> AgentState:
            """Tool execution node with debug logging."""
            self.logger.log_state_change("TOOL NODE", dict(state))
            
            messages = state["messages"]
            last_message = messages[-1]
            
            if isinstance(last_message, AIMessage) and last_message.tool_calls:
                for tool_call in last_message.tool_calls:
                    self.logger.log_tool_call(
                        tool_call["name"],
                        tool_call["args"]
                    )
            
            result = base_tool_node.invoke(state)
            
            for msg in result["messages"]:
                if isinstance(msg, ToolMessage):
                    is_error = msg.status == "error" if hasattr(msg, "status") else False
                    self.logger.log_tool_result(
                        getattr(msg, "name", "unknown"),
                        msg.content,
                        error=is_error
                    )
                    
                    if self.token_tracker:
                       self.token_tracker.track_tool_call(
                            getattr(msg, "name", "unknown"),
                            {},
                            str(msg.content).strip()
                        )

            return result
        
        def should_continue(state: AgentState) -> Literal["tools", "end"]:
            """Determine whether to continue to tools or end."""
            last_message = state["messages"][-1]
            
            if isinstance(last_message, AIMessage) and last_message.tool_calls:
                self.logger.log_routing_decision("tools")
                return "tools"
            
            self.logger.log_routing_decision("end")
            return "end"
        
        workflow = StateGraph(AgentState)
        
        workflow.add_node("agent", agent_node)
        workflow.add_node("tools", debug_tool_node)
        
        workflow.set_entry_point("agent")
        
        workflow.add_conditional_edges(
            "agent",
            should_continue,
            {
                "tools": "tools",
                "end": END
            }
        )
        workflow.add_edge("tools", "agent")
        
        return workflow.compile()
    
    def run(self, user_input: str) -> List[Tuple[str, str]]:
        """
        Run the agent with user input.
        
        Args:
            user_input: User's question or command
        
        Returns:
            List of (message_type, message) tuples
        """
    
        initial_state: AgentState = {
            "messages": [HumanMessage(content=user_input)]
        }
        
    
        result = self.graph.invoke(initial_state)
        
        responses = []
        for msg in result["messages"]:
            if msg.content:
                responses.append((type(msg).__name__, msg.content))
        
        return responses
    
    def get_stats(self):
        """Get token usage statistics."""
        if self.token_tracker:
            return self.token_tracker.get_stats()
        return None