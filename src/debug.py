"""Debug utilities for transparent agent execution."""

import json
from typing import Any, Dict, Optional
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box
from .token_tracker import TokenUsage, SessionStats


console = Console()


class DebugLogger:
    """Logger for agent state changes and tool executions."""
    
    def __init__(self, verbose: bool = True, track_tokens: bool = True):
        self.verbose = verbose
        self.track_tokens = track_tokens
        self.iteration = 0
        self.tool_call_count = 0
    
    def log_state_change(self, stage: str, state: Dict[str, Any]):
        """Log state changes during execution."""
        if not self.verbose:
            return
        
        self.iteration += 1
        
        console.print()
        console.print(Panel(
            f"[bold cyan]State Change: {stage}[/bold cyan]\n"
            f"Iteration: {self.iteration}",
            border_style="cyan",
            box=box.ROUNDED
        ))
        
        # Show message count
        messages = state.get("messages", [])
        console.print(f"  Messages in state: [yellow]{len(messages)}[/yellow]")
    
    def log_agent_thinking(self, message: Any):
        """Log when agent is processing (thinking)."""
        if not self.verbose:
            return
        
        console.print()
        console.print(Panel(
            "[bold magenta]🤔 Agent Thinking[/bold magenta]",
            border_style="magenta",
            box=box.ROUNDED
        ))
        
        # Show if there are tool calls
        if hasattr(message, "tool_calls") and message.tool_calls:
            tools = ", ".join([call.get("name", "Unknown") for call in message.tool_calls])
            console.print(f"  Decision: [green]Call tool(s): {tools}[/green]")
        elif hasattr(message, "content") and message.content:
            console.print(f"  Decision: [green]Generate response[/green]")
        else:
            console.print(f"  Decision: [yellow]No action taken[/yellow]")
    
    def log_token_usage(self, usage: TokenUsage):
        """Log token usage for an operation."""
        if not self.verbose or not self.track_tokens:
            return
        
        console.print()
        console.print(Panel(
            f"[bold yellow]📊 Token Usage - {usage.operation}[/bold yellow]",
            border_style="yellow",
            box=box.ROUNDED
        ))
        
        # Create usage table
        table = Table(show_header=False, box=box.SIMPLE, padding=(0, 2))
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="yellow")
        
        table.add_row("Prompt tokens", f"{usage.prompt_tokens:,}")
        table.add_row("Completion tokens", f"{usage.completion_tokens:,}")
        table.add_row("Total tokens", f"[bold]{usage.total_tokens:,}[/bold]")
        table.add_row("Cached input tokens", f"{usage.cached_tokens:,}")
        
        if usage.operation == "agent_call":
            table.add_row("Cost", f"[green]${usage.cost:.6f}[/green]")
        
        console.print(table)
    
    def log_tool_call(self, tool_name: str, args: Dict[str, Any]):
        """Log tool execution with parameters."""
        if not self.verbose:
            return
        
        self.tool_call_count += 1
        
        console.print()
        console.print(Panel(
            f"[bold green]🔧 Tool Call #{self.tool_call_count}: {tool_name}[/bold green]",
            border_style="green",
            box=box.ROUNDED
        ))
        
        # Show arguments in a table
        if args:
            table = Table(show_header=True, header_style="bold cyan", box=box.SIMPLE)
            table.add_column("Parameter", style="cyan")
            table.add_column("Value", style="yellow")
            
            for key, value in args.items():
                # Format value based on type
                if isinstance(value, (dict, list)):
                    value_str = json.dumps(value, indent=2)
                else:
                    value_str = str(value)
                
                # Truncate long values
                if len(value_str) > 100:
                    value_str = value_str[:100] + "..."
                
                table.add_row(key, value_str)
            
            console.print(table)
        else:
            console.print("  [dim]No parameters[/dim]")
    
    def log_tool_result(self, tool_name: str, result: Any, error: bool = False):
        """Log tool execution result."""
        if not self.verbose:
            return
        
        if error:
            console.print(Panel(
                f"[bold red]❌ Tool Error: {tool_name}[/bold red]\n\n{result}",
                border_style="red",
                box=box.ROUNDED
            ))
        else:
            console.print(Panel(
                f"[bold green]✓ Tool Result: {tool_name}[/bold green]",
                border_style="green",
                box=box.ROUNDED
            ))
            
            # Format result
            result_str = str(result)
            if len(result_str) > 500:
                result_str = result_str[:500] + "..."
            
            console.print(f"  [dim]{result_str}[/dim]")
    
    def log_routing_decision(self, decision: str):
        """Log routing decisions."""
        if not self.verbose:
            return
        
        console.print()
        if decision == "tools":
            console.print("[bold blue]→ Routing to: TOOLS[/bold blue]")
        elif decision == "end":
            console.print("[bold blue]→ Routing to: END[/bold blue]")
        else:
            console.print(f"[bold blue]→ Routing to: {decision.upper()}[/bold blue]")
    
    def log_direct_response_attempt(self, content: str):
        """Log when agent tries to respond directly (forbidden)."""
        console.print()
        console.print(Panel(
            f"[bold red]⚠️  FORBIDDEN: Agent tried to respond directly![/bold red]\n\n"
            f"[dim]Content:[/dim] {content[:200]}...\n\n"
            f"[yellow]Agent must use communication tools to respond.[/yellow]",
            border_style="red",
            box=box.HEAVY
        ))
    
    def log_session_summary(self, stats: Optional[SessionStats] = None):
        """Log summary at end of session."""
        if not self.verbose:
            return
        
        console.print()
        console.print(Panel(
            f"[bold cyan]Session Summary[/bold cyan]\n\n"
            f"Total iterations: [yellow]{self.iteration}[/yellow]\n"
            f"Total tool calls: [yellow]{self.tool_call_count}[/yellow]",
            border_style="cyan",
            box=box.DOUBLE
        ))
        
        # Add token statistics if available
        if stats and self.track_tokens:
            console.print()
            self.log_token_summary(stats)
    
    def log_token_summary(self, stats: SessionStats):
        """Log comprehensive token usage summary."""
        console.print(Panel(
            "[bold yellow]💰 Token Usage Summary[/bold yellow]",
            border_style="yellow",
            box=box.DOUBLE
        ))
        
        summary = stats.get_summary()
        
        # Create summary table
        table = Table(show_header=False, box=box.SIMPLE, padding=(0, 2))
        table.add_column("Metric", style="cyan", no_wrap=True)
        table.add_column("Value", style="yellow", justify="right")
        
        table.add_row("Total Tokens", f"{summary['total_tokens']:,}")
        table.add_row("├─ Prompt", f"{summary['prompt_tokens']:,}")
        table.add_row("└─ Completion", f"{summary['completion_tokens']:,}")
        table.add_row("", "")
        table.add_row("Agent Calls", f"{summary['agent_calls']}")
        table.add_row("Tool Calls", f"{summary['tool_calls']}")
        table.add_row("Avg Tokens/Call", f"{summary['avg_tokens_per_call']:,}")
        table.add_row("", "")
        table.add_row("[bold]Total Cost[/bold]", f"[bold green]{summary['total_cost']}[/bold green]")
        
        console.print(table)
        
        # Show breakdown by operation type
        if stats.operations:
            console.print()
            console.print("[bold cyan]Operation Breakdown:[/bold cyan]")
            
            op_table = Table(show_header=True, header_style="bold cyan", box=box.SIMPLE)
            op_table.add_column("#", justify="right", style="dim")
            op_table.add_column("Operation", style="cyan")
            op_table.add_column("Tokens", justify="right", style="yellow")
            op_table.add_column("Cost", justify="right", style="green")
            op_table.add_column("Time", style="dim")
            
            for i, op in enumerate(stats.operations, 1):
                op_table.add_row(
                    str(i),
                    op.operation,
                    f"{op.total_tokens:,}",
                    f"${op.cost:.6f}",
                    op.timestamp.strftime("%H:%M:%S")
                )
            
            console.print(op_table)
    
    def log_error(self, error: str):
        """Log errors."""
        console.print()
        console.print(Panel(
            f"[bold red]❌ Error[/bold red]\n\n{error}",
            border_style="red",
            box=box.HEAVY
        ))


def print_welcome():
    """Print welcome message."""
    console.print()
    console.print(Panel(
        "[bold cyan]LangGraph Agent CLI with Token Tracking[/bold cyan]\n\n"
        "Features:\n"
        "  • Full state transparency\n"
        "  • Tool call debugging\n"
        "  • Token usage tracking\n"
        "  • Cost calculation\n"
        "  • Tool-only communication\n"
        "  • Rich console output\n\n"
        "[dim]Type 'quit' or 'exit' to stop[/dim]",
        border_style="cyan",
        box=box.DOUBLE,
        title="🤖 Agent",
        title_align="left"
    ))
    console.print()


def print_user_prompt():
    """Print user input prompt."""
    console.print("[bold green]You:[/bold green] ", end="")