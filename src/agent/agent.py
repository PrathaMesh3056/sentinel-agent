# src/agent/agent.py
import sys
sys.path.insert(0, "src")
import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.prebuilt import create_react_agent
from agent.tools import AGENT_TOOLS
from agent.context_manager import SessionContext
from models import FrameAnalysis
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """You are a Drone Security Analyst AI for a property monitoring system.
You process drone video frames and telemetry in real-time to detect security threats.

RULES FOR EVERY FRAME:
1. If objects are detected, ALWAYS call log_security_event first.
2. If flags include after_hours, loitering, unknown_individual, or repeated_appearance, ALWAYS call check_alert_rules.
3. At the end of the session (when instructed), call generate_session_summary.
4. Use query_events only when asked a follow-up question about history.

Always complete your reasoning and provide a Final Answer summarising what happened and any alerts fired."""


def build_agent(session_context: SessionContext):
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite",
        temperature=0,
        google_api_key=os.getenv("GEMINI_API_KEY"),
    )
    agent = create_react_agent(model=llm, tools=AGENT_TOOLS)
    return agent


def run_frame(agent, analysis: FrameAnalysis, session_context: SessionContext) -> str:
    import json

    objects_json = json.dumps([obj.model_dump() for obj in analysis.objects])
    flags_json = json.dumps(analysis.flags)

    system_content = (
        SYSTEM_PROMPT
        + f"\n\nSESSION CONTEXT:\n{session_context.to_agent_context()}"
    )

    task = (
        f"Process frame {analysis.frame_id}.\n"
        f"Timestamp: {analysis.timestamp}\n"
        f"Location: {analysis.location_label}\n"
        f"Description: {analysis.raw_description}\n"
        f"Extracted objects (JSON): {objects_json}\n"
        f"Flags (JSON): {flags_json}\n"
        f"Concern level: {analysis.security_concern_level}\n"
        f"Activity: {analysis.activity}\n\n"
        f"Log this event and check for alerts if any flags are present."
    )

    result = agent.invoke({
        "messages": [
            SystemMessage(content=system_content),
            HumanMessage(content=task),
        ]
    })

    # Last message in the graph is the final AI response
    return result["messages"][-1].content
