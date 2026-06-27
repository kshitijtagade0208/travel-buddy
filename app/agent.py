# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
import json
import logging
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.workflow import Workflow, START
from google.genai import types
from mcp import StdioServerParameters

from app.config import config

# Setup security logger
logging.basicConfig(level=logging.INFO)
security_logger = logging.getLogger("security_audit")


# -----------------------------------------------------------------------------
# 1. Specialized Sub-Agents
# -----------------------------------------------------------------------------

itinerary_agent = LlmAgent(
    name="itinerary_agent",
    model=config.model,
    instruction=(
        "You are a travel itinerary planner. Generate a clear day-by-day travel plan "
        "based on the destination, duration, and preferences. For each day, outline "
        "morning, afternoon, and evening activities. Keep the plan organized and realistic. "
        "Use the weather and attractions tools to gather destination facts."
    ),
    tools=[
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command="uv",
                    args=["run", "python", "-m", "app.mcp_server"],
                )
            ),
            tool_filter=["get_weather", "get_attractions"]
        )
    ]
)

local_guide_agent = LlmAgent(
    name="local_guide_agent",
    model=config.model,
    instruction=(
        "You are a local guide agent. Suggest point-of-interest attractions, dining "
        "recommendations, and brief weather tips for the specified destination. "
        "Make your suggestions specific, practical, and highly rated. Use the "
        "search_restaurants and get_attractions tools to find relevant info."
    ),
    tools=[
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command="uv",
                    args=["run", "python", "-m", "app.mcp_server"],
                )
            ),
            tool_filter=["search_restaurants", "get_attractions"]
        )
    ]
)


# -----------------------------------------------------------------------------
# 2. Orchestrator Agent
# -----------------------------------------------------------------------------

orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    instruction=(
        "You are the travel orchestrator. Your job is to coordinate travel planning. "
        "Use the itinerary_agent to draft a travel schedule, and the local_guide_agent "
        "to suggest local activities and restaurants. Combine their responses into a single "
        "comprehensive travel proposal. Conclude by presenting the draft and asking the user "
        "if they approve this plan."
    ),
    tools=[AgentTool(itinerary_agent), AgentTool(local_guide_agent)],
)


# -----------------------------------------------------------------------------
# 3. Workflow Function Nodes
# -----------------------------------------------------------------------------

def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    """Gatekeeper node that checks user input for security violations (PII and Prompt Injection)."""
    # START outputs types.Content. Parse text out of it.
    text_content = ""
    if isinstance(node_input, types.Content):
        if node_input.parts:
            text_content = "".join([p.text for p in node_input.parts if p.text is not None])
    else:
        text_content = str(node_input)

    # Initialize audit log entry
    audit_entry = {
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "session_id": ctx.session.id,
        "input_length": len(text_content),
        "status": "PASS",
        "pii_detected": False,
        "injection_detected": False,
    }

    # A. Prompt Injection Checks
    injection_keywords = ["ignore previous instructions", "system prompt", "override instructions", "you are now a"]
    for keyword in injection_keywords:
        if keyword in text_content.lower():
            audit_entry["status"] = "FAIL"
            audit_entry["injection_detected"] = True
            security_logger.warning(json.dumps(audit_entry))
            return Event(
                output="Security Alert: Potential prompt injection detected. Request blocked.",
                route="security_event"
            )

    # B. PII Checks
    email_regex = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    phone_regex = r"\+?\d{1,4}?[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}"
    
    pii_found = False
    if re.search(email_regex, text_content):
        pii_found = True
    elif re.search(phone_regex, text_content):
        # Filter false positives by requiring at least 7 digits in total
        if len(re.findall(r"\d", text_content)) >= 7:
            pii_found = True

    if pii_found:
        audit_entry["status"] = "FAIL"
        audit_entry["pii_detected"] = True
        security_logger.warning(json.dumps(audit_entry))
        return Event(
            output="Security Alert: Sensitive personally identifiable information (PII) detected. Request blocked.",
            route="security_event"
        )

    # C. Domain Specific Checks: maximum duration validation
    duration_match = re.search(r"(\d+)\s*day", text_content.lower())
    if duration_match:
        days = int(duration_match.group(1))
        if days > 30:
            audit_entry["status"] = "FAIL"
            security_logger.warning(json.dumps(audit_entry))
            return Event(
                output="Travel request exceeds maximum duration of 30 days. Please request a shorter trip.",
                route="security_event"
            )

    security_logger.info(json.dumps(audit_entry))
    return Event(output=text_content, route="safe")


def security_failure(node_input: str) -> Any:
    """Terminal node in case of security violation."""
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=node_input)]))
    yield Event(output=node_input)


async def human_approval(ctx: Context, node_input: Any) -> Any:
    """Human-in-the-loop approval node that pauses execution and asks the user to review the proposal."""
    # Save the draft proposal to state if it was received from orchestrator
    if node_input and not str(node_input).startswith("User requested changes:"):
        ctx.state["draft_proposal"] = str(node_input)

    if not ctx.resume_inputs:
        yield RequestInput(
            interrupt_id="approve_itinerary",
            message=(
                f"Proposed Travel Plan:\n\n{ctx.state.get('draft_proposal')}\n\n"
                f"Do you approve this itinerary? (Reply 'yes' to approve, or describe the changes you want)."
            )
        )
        return

    # User response is received on resume
    user_response = ctx.resume_inputs.get("approve_itinerary", "").strip()
    if user_response.lower() == "yes":
        yield Event(
            output=ctx.state.get("draft_proposal"),
            route="approved"
        )
    else:
        yield Event(
            output=f"User requested changes: {user_response}",
            route="needs_revision"
        )


def final_output(node_input: str) -> Any:
    """Terminal node for successful itinerary generation."""
    message = f"Your trip is confirmed! Here is your final itinerary:\n\n{node_input}"
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=message)]))
    yield Event(output=node_input)


# -----------------------------------------------------------------------------
# 4. ADK 2.0 Workflow Definition
# -----------------------------------------------------------------------------

travel_workflow = Workflow(
    name="travel_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {"security_event": security_failure, "safe": orchestrator}),
        (orchestrator, human_approval),
        (human_approval, {"needs_revision": orchestrator, "approved": final_output}),
    ],
)


# -----------------------------------------------------------------------------
# 5. Application Setup
# -----------------------------------------------------------------------------

root_agent = travel_workflow

app = App(
    root_agent=root_agent,
    name="app",
)

