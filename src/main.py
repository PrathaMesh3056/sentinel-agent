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
    import json
    from storage.frame_index import query_natural, query_by_object, query_by_location, format_results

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

        # Search database directly using all keywords from the question
        all_rows = []
        seen_ids = set()

        # Detect time-based questions and add time range search
        import re
        time_keywords = {
            "midnight": ("00:00", "03:59"),
            "after midnight": ("00:00", "03:59"),
            "night": ("22:00", "05:59"),
            "morning": ("05:00", "09:00"),
            "evening": ("18:00", "22:00"),
        }
        for keyword, (start, end) in time_keywords.items():
            if keyword in question.lower():
                from storage.frame_index import query_by_time_range
                for row in query_by_time_range(start, end):
                    if row["id"] not in seen_ids:
                        all_rows.append(row)
                        seen_ids.add(row["id"])

        # Search with full question
        for row in query_natural(question):
            if row["id"] not in seen_ids:
                all_rows.append(row)
                seen_ids.add(row["id"])

        # Also search each individual word (catches "white", "car", "person" etc)
        for word in question.lower().split():
            if len(word) > 3:  # skip short words like "any", "was", "the"
                for row in query_natural(word):
                    if row["id"] not in seen_ids:
                        all_rows.append(row)
                        seen_ids.add(row["id"])

        # Build a direct human-readable answer using the LLM
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.messages import SystemMessage, HumanMessage
        
        if not all_rows:
            context_str = "No events matched the specific keywords in your query. The logs do not contain those exact terms."
        else:
            context_lines = []
            for row in all_rows[:15]:  # cap at 15 results
                objects = json.loads(row.get("objects_json", "[]"))
                obj_str = ", ".join(
                    f"{o.get('color') or ''} {o.get('detail') or ''} {o.get('type','')}".strip()
                    for o in objects
                ) or "no objects"
                flags = json.loads(row.get("flags_json", "[]"))
                flag_str = f" [{', '.join(flags)}]" if flags else ""
                context_lines.append(
                    f"Frame {row['frame_id']} | Time: {row['timestamp']} | "
                    f"Location: {row['location_label']} | Objects: {obj_str}{flag_str} | Activity: {row.get('activity', '')}"
                )
            context_str = "\n".join(context_lines)
        
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.1-flash-lite",
            temperature=0,
            max_retries=2,
        )
        
        prompt = (
            f"You are a Drone Security Analyst answering a property owner's question about today's patrol.\n"
            f"User Question: '{question}'\n\n"
            f"Based ONLY on the following retrieved database events, provide a direct, helpful, and concise answer. "
            f"If the question asks for a count (e.g., 'how many', 'number of'), make sure to actually count them and state the final number. "
            f"If the events do not contain the answer, say you don't have that information.\n\n"
            f"Retrieved Events:\n{context_str}"
        )

        try:
            response = llm.invoke([HumanMessage(content=prompt)])
            
            msg_content = response.content
            if isinstance(msg_content, list):
                msg_text = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in msg_content)
            else:
                msg_text = str(msg_content)
            
            # Print the agent's answer
            console.print(Panel(msg_text, title="Agent Answer", border_style="cyan"))
        except Exception as e:
            console.print(f"[red]Error calling QA Agent: {e}[/red]")
            # Fallback to just printing the rows
            console.print(Panel(context_str, title=f"Found {len(all_rows)} matching event(s) (Fallback)", border_style="green"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa", action="store_true", help="Skip frame processing, go straight to Q&A mode")
    args = parser.parse_args()

    # Init DB
    init_db()
    existing_count = len(get_all_events())
    if existing_count > 0:
        console.print(f"[dim]Database has {existing_count} events from previous sessions[/dim]")

    # Init session context
    session_context = SessionContext(window_size=5)

    if args.qa:
        existing = get_all_events()
        console.print(f"[cyan]Q&A mode — loaded {len(existing)} events from previous session[/cyan]")
        qa_mode(session_context)
        return

    console.print(Panel(
        "[bold blue]Drone Security Analyst Agent[/bold blue]\nFlytBase Assignment — Starting session...",
        border_style="blue"
    ))
    console.print("[green]* Database initialized[/green]")

    # Build agent (once)
    console.print("[green]* Building LangGraph agent...[/green]")
    executor = build_agent(session_context)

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
                    f"Call generate_session_summary with: total_frames={len(analyses)}, "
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


if __name__ == "__main__":
    main()

