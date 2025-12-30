"""Enhanced CLI with rich output, debug mode, and token tracking."""

import os
from dotenv import load_dotenv
from rich.panel import Panel
from rich import box

from .agent import Agent
from .debug import print_welcome, print_user_prompt, console


def main():
    """Main CLI loop with debug mode and token tracking."""
    # Load environment variables
    load_dotenv()
    
    # Check for API key
    if not os.getenv("OPENAI_API_KEY"):
        console.print("[bold red]Error:[/bold red] OPENAI_API_KEY not found")
        console.print("Please create a .env file with your API key")
        return
    
    # Print welcome
    print_welcome()
    
    console.print("[dim]Creating agent...[/dim]")
    
    # Create agent with debug mode and token tracking enabled
    agent = Agent(debug=True, track_tokens=True)
    
    console.print("[green]✓[/green] Agent ready!")
    console.print()
    
    # Main interaction loop
    while True:
        # Get user input
        try:
            print_user_prompt()
            user_input = input().strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n\n[yellow]Goodbye![/yellow]")
            stats = agent.get_stats()
            if stats:
                agent.logger.log_session_summary(stats)
            else:
                agent.logger.log_session_summary()
            break
        
        # Check for exit commands
        if user_input.lower() in ["quit", "exit", "q"]:
            console.print("\n[yellow]Goodbye![/yellow]")
            stats = agent.get_stats()
            if stats:
                agent.logger.log_session_summary(stats)
            else:
                agent.logger.log_session_summary()
            break
        
        # Check for stats command
        if user_input.lower() in ["stats", "tokens", "usage"]:
            console.print()
            stats = agent.get_stats()
            if stats:
                agent.logger.log_token_summary(stats)
            else:
                console.print("[yellow]Token tracking is disabled[/yellow]")
            console.print()
            continue
        
        # Skip empty input
        if not user_input:
            continue
        
        # Run agent
        try:
            responses = agent.run(user_input)
            
            # Display responses
            if responses:
                console.print()
                for msg_type, message in responses:
                    # Color based on message type
                    color_map = {
                        "info"   : "blue",
                        "success": "green",
                        "warning": "yellow",
                        "error"  : "red"
                    }
                    color = color_map.get(msg_type, "white")
                    
                    console.print(Panel(
                        f"[{color}]{message}[/{color}]",
                        title=f"[bold] {msg_type} [/bold]",
                        border_style=color,
                        box=box.ROUNDED
                    ))
            else:
                console.print("\n[yellow]No response received (agent may not have used send_message tool)[/yellow]")
                
        except Exception as e:
            agent.logger.log_error(str(e))
            import traceback
            console.print(f"[dim]{traceback.format_exc()}[/dim]")
        
        console.print()


if __name__ == "__main__":
    main()