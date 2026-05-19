# src/main.py
import sys
sys.path.insert(0, "src")
import json
import os
import argparse
from dotenv import load_dotenv

load_dotenv()

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from simulator.telemetry_simulator import get_telemetry_stream
from simulator.video_simulator import get_video_stream
from vision.object_extractor import extract_objects
from vision.video_processor import process_video_file
from storage.event_store import init_db, get_all_events
from agent.context_manager import SessionContext
from agent.agent import build_agent, run_frame

console = Console()

EVENT_LOG_PATH = "outputs/event_log.json"


def save_event_log(events: list[dict]):
    os.makedirs("outputs", exist_ok=True)
    with open(EVENT_LOG_PATH, "w") as f:
        json.dump(events, f, indent=2)


def print_alert_summary():
    alert_path = "outputs/alert_log.json"
    if not os.path.exists(alert_path):
        console.print("[yellow]No alerts triggered.[/yellow]")
        return
    with open(alert_path) as f:
        alerts = json.load(f)

    table = Table(title="Security Alerts", show_header=True, header_style="bold red")
    table.add_column("Time", style="cyan")
    table.add_column("Severity", style="red")
    table.add_column("Location", style="yellow")
    table.add_column("Message")

    for alert in alerts:
        table.add_row(
            alert["timestamp"],
            alert["severity"],
            alert["location"],
            alert["message"],
        )
    console.print(table)


def qa_mode(session_context: SessionContext):
    """Interactive Q&A about the session."""
    from agent.agent import build_agent
    from langchain_core.messages import SystemMessage, HumanMessage
    from storage.frame_index import query_natural, format_results

    agent = build_agent(session_context)

    console.print(Panel(
        "[bold cyan]Q&A Mode[/bold cyan]\nAsk questions about today's monitoring session.\nType 'exit' to quit.",
        border_style="cyan"
    ))

    while True:
        question = input("\nYour question: ").strip()
        if question.lower() in ("exit", "quit", "q"):
            break
        if not question:
            continue

        # Pre-fetch relevant events and inject into the question
        # so the agent has real data to answer from
        rows = query_natural(question)
        if not rows:
            rows = query_natural(question.split()[0] if question.split() else question)

        context_data = format_results(rows) if rows else "No matching events found in index."

        enriched_input = (
            f"The user asks: '{question}'\n\n"
            f"Here are the relevant events from the database that match this query:\n"
            f"{context_data}\n\n"
            f"Answer the user's question based on these events. "
            f"If the events show nothing relevant, say so honestly and suggest what was detected instead."
        )

        result = agent.invoke({
            "messages": [
                SystemMessage(content=f"You are a drone security analyst.\n\nSESSION CONTEXT:\n{session_context.to_agent_context()}"),
                HumanMessage(content=enriched_input),
            ]
        })
        
        msg_content = result["messages"][-1].content
        if isinstance(msg_content, list):
            msg_text = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in msg_content)
        else:
            msg_text = str(msg_content)
        console.print(Panel(msg_text, border_style="green"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa", action="store_true", help="Skip frame processing, go straight to Q&A mode")
    args = parser.parse_args()

    console.print(Panel(
        "[bold blue]Drone Security Analyst Agent[/bold blue]\nFlytBase Assignment — Starting session...",
        border_style="blue"
    ))

    # Init DB
    init_db()
    console.print("[green]* Database initialized[/green]")

    # Init session context
    session_context = SessionContext(window_size=5)

    if args.qa:
        existing = get_all_events()
        console.print(f"[cyan]Q&A mode — loaded {len(existing)} events from previous session[/cyan]")

    # Build agent (once)
    console.print("[green]* Building LangChain agent...[/green]")
    executor = build_agent(session_context)

    if not args.qa:
        # Decide mode: real video or text simulation
        use_video = os.getenv("USE_VIDEO", "false").lower() == "true"
        video_path = os.getenv("VIDEO_PATH", "data/security_footage.mp4")

        if use_video and os.path.exists(video_path):
            console.print(f"[bold green]VIDEO MODE — processing real MP4: {video_path}[/bold green]")
            analyses = process_video_file(video_path, max_frames=15)
            console.print(f"[green]* Extracted and analysed {len(analyses)} frames from video[/green]")
        else:
            if use_video:
                console.print(f"[yellow]VIDEO MODE requested but file not found: {video_path}[/yellow]")
                console.print("[yellow]Falling back to text simulation.[/yellow]")
            else:
                console.print("[cyan]TEXT SIMULATION MODE[/cyan]")

            video_frames = list(get_video_stream())
            telem_frames = list(get_telemetry_stream())
            console.print(f"[green]* Loaded {len(video_frames)} text frames[/green]")

            # Run object extraction on text frames
            analyses = []
            for video_frame, telem_frame in zip(video_frames, telem_frames):
                analysis = extract_objects(video_frame, telem_frame)
                analyses.append(analysis)

        console.print("\n[bold]Starting agent analysis...[/bold]\n")

        all_unique_objects = set()
        alert_count = 0

        for analysis in analyses:
            console.print(f"[bold cyan]── Frame {analysis.frame_id} | {analysis.timestamp} | {analysis.location_label}[/bold cyan]")

            # Collect unique objects
            for obj in analysis.objects:
                all_unique_objects.add(f"{obj.color or ''} {obj.type}".strip())

            # Update session context
            session_context.add_frame(analysis)

            # Skip agent for empty frames to save API calls
            if not analysis.objects and not analysis.flags:
                console.print(f"  [dim]No objects detected. Skipping agent.[/dim]")
                continue

            # Run agent
            try:
                result = run_frame(executor, analysis, session_context)
                console.print(f"  [green]Agent: {result[:200]}[/green]")
            except Exception as e:
                console.print(f"  [red]Agent error: {e}[/red]")

        # Save event log
        all_events = get_all_events()
        save_event_log(all_events)

        # Count alerts
        alert_path = "outputs/alert_log.json"
        if os.path.exists(alert_path):
            with open(alert_path) as f:
                alert_count = len(json.load(f))

        # Generate summary via agent
        console.print("\n[bold]Generating session summary...[/bold]")
        try:
            from langchain_core.messages import SystemMessage, HumanMessage
            summary_result = executor.invoke({
                "messages": [
                    SystemMessage(content=session_context.to_agent_context()),
                    HumanMessage(content=(
                        f"Call generate_session_summary with: total_frames={len(video_frames)}, "
                        f"alert_count={alert_count}, "
                        f"unique_objects_json={json.dumps(list(all_unique_objects))}"
                    )),
                ]
            })
            msg_content = summary_result["messages"][-1].content
            if isinstance(msg_content, list):
                msg_text = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in msg_content)
            else:
                msg_text = str(msg_content)
            console.print(Panel(msg_text, title="Daily Summary", border_style="green"))
        except Exception as e:
            console.print(f"[red]Summary error: {e}[/red]")

        # Print alert table
        console.print("\n")
        print_alert_summary()

        console.print(f"\n[bold green]Session complete.[/bold green]")
        console.print(f"  Events logged: {len(all_events)}")
        console.print(f"  Alerts triggered: {alert_count}")
        console.print(f"  Event log: outputs/event_log.json")
        console.print(f"  Alert log: outputs/alert_log.json")
        console.print(f"  Daily summary: outputs/daily_summary.txt")

        # Q&A mode
        answer = input("\nEnter Q&A mode? (y/n): ").strip().lower()
        if answer == "y":
            qa_mode(session_context)
    else:
        qa_mode(session_context)


if __name__ == "__main__":
    main()
