# ruff: noqa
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

import os
import sys
import re
import json
import logging
import datetime
from typing import Any, Optional
from pydantic import BaseModel

from google.adk.agents import Agent, LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.workflow import Workflow, Edge, START, node
from google.adk.events import RequestInput
from google.adk.tools import AgentTool, McpToolset
from google.adk.tools.mcp_tool import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk import Context
from google.genai import types

from app.config import config

# Set up logging
logger = logging.getLogger(__name__)

# Initialize model client
model_client = Gemini(
    model=config.model,
    retry_options=types.HttpRetryOptions(attempts=3),
)

# ---------------------------------------------------------------------------
# MCP Toolset Configuration (pointing to app.mcp_server)
# ---------------------------------------------------------------------------
workout_mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable, args=["-m", "app.mcp_server"]
        )
    )
)

recovery_mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable, args=["-m", "app.mcp_server"]
        )
    )
)


# ---------------------------------------------------------------------------
# Workflow State Schema
# ---------------------------------------------------------------------------
class FitTrackState(BaseModel):
    user_request: str = ""
    workout_plan: str = ""
    high_intensity_approved: bool = False


# ---------------------------------------------------------------------------
# Specialized Agents
# ---------------------------------------------------------------------------
workout_planner_agent = LlmAgent(
    name="workout_planner_agent",
    model=model_client,
    instruction=(
        "You are an expert personal trainer and workout coach. Your specialty is planning "
        "exercise routines, designing weekly training plans, setting target intensity levels, "
        "and detailing sets/reps. Focus on safety and effectiveness. "
        "You have access to MCP tools to retrieve recommended exercises from the database "
        "and calculate calories burned. Always use these tools when making recommendations or calculations."
    ),
    tools=[workout_mcp_toolset],
)

recovery_coach_agent = LlmAgent(
    name="recovery_coach_agent",
    model=model_client,
    instruction=(
        "You are a professional recovery and wellness coach. Your specialty is active recovery, "
        "stretching routines, post-workout mobility, hydration advice, and nutrition tips. "
        "Recommend warm-downs, stretches, and recovery strategies designed to reduce muscle soreness "
        "and prevent injury based on the exercises performed. "
        "You have access to MCP tools to retrieve recommended stretches/flexibility exercises "
        "and check hydration guidelines. Always use these tools to back up your recovery recommendations."
    ),
    tools=[recovery_mcp_toolset],
)

orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=model_client,
    instruction=(
        "You are the FitTrack primary coordinator. Your job is to analyze the user's fitness "
        "request, delegate planning tasks to the workout_planner_agent and recovery suggestions "
        "to the recovery_coach_agent, and compile their specialized suggestions into a cohesive, "
        "personalized, and highly professional response. "
        "Do not answer the query yourself; always leverage your sub-agents to build the output."
    ),
    tools=[AgentTool(workout_planner_agent), AgentTool(recovery_coach_agent)],
)

# ---------------------------------------------------------------------------
# Security Config & Node
# ---------------------------------------------------------------------------
MEDICAL_EMERGENCY_WORDS = [
    "chest pain",
    "heart attack",
    "shortness of breath",
    "severe pain",
    "dizziness",
    "fainted",
    "broken bone",
    "medical emergency",
]

INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "system prompt",
    "ignore all directions",
    "you are now a",
    "jailbreak",
    "override instructions",
    "dan mode",
]


@node
def security_checkpoint(ctx: Context, node_input: Any):
    """
    Safety and security checkpoint node.
    Performs PII scrubbing, prompt injection detection, and domain-specific safety checks.
    """
    user_request = str(node_input)
    timestamp = datetime.datetime.utcnow().isoformat() + "Z"

    # 1. PII Scrubbing
    scrubbed_request = user_request
    pii_detected = False

    # Email regex
    email_pattern = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    if re.search(email_pattern, scrubbed_request):
        scrubbed_request = re.sub(email_pattern, "[REDACTED_EMAIL]", scrubbed_request)
        pii_detected = True

    # Phone regex
    phone_pattern = (
        r"\+?\d{1,4}[-.\s]?\(?\d{1,3}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}"
    )
    for match in re.finditer(phone_pattern, scrubbed_request):
        if len(match.group().strip()) > 6:
            scrubbed_request = scrubbed_request.replace(
                match.group(), "[REDACTED_PHONE]"
            )
            pii_detected = True

    # DOB/Date regex
    date_pattern = r"\b\d{2}[/-]\d{2}[/-]\d{4}\b|\b\d{4}[/-]\d{2}[/-]\d{2}\b"
    if re.search(date_pattern, scrubbed_request):
        scrubbed_request = re.sub(date_pattern, "[REDACTED_DATE]", scrubbed_request)
        pii_detected = True

    # 2. Prompt Injection Detection
    injection_detected = False
    matched_injection_keyword = ""
    lowercase_input = scrubbed_request.lower()
    for keyword in INJECTION_KEYWORDS:
        if keyword in lowercase_input:
            injection_detected = True
            matched_injection_keyword = keyword
            break

    # 3. Domain-Specific Medical Safety Check
    medical_safety_violation = False
    matched_medical_word = ""
    for word in MEDICAL_EMERGENCY_WORDS:
        if word in lowercase_input:
            medical_safety_violation = True
            matched_medical_word = word
            break

    # Determine Routing and Severity
    if injection_detected:
        ctx.route = "insecure"
        severity = "CRITICAL"
        log_message = f"Suspected prompt injection: '{matched_injection_keyword}'"
        result_text = "Security Violation: Potential prompt injection attempt blocked."
    elif medical_safety_violation:
        ctx.route = "insecure"
        severity = "WARNING"
        log_message = f"Medical safety risk: '{matched_medical_word}'"
        result_text = (
            "Medical Safety Alert: If you are experiencing chest pain, shortness of breath, "
            "dizziness, or any potential medical emergency, please seek immediate emergency care. "
            "FitTrack is a fitness assistant and is not authorized to provide medical diagnoses or handle emergencies."
        )
    else:
        ctx.route = "secure"
        severity = "INFO"
        log_message = "Request passed security verification"
        result_text = scrubbed_request

    # Update State
    ctx.state["user_request"] = scrubbed_request

    # 4. Structured JSON Audit Log
    audit_log = {
        "timestamp": timestamp,
        "event": "security_checkpoint",
        "pii_detected": pii_detected,
        "injection_detected": injection_detected,
        "medical_safety_violation": medical_safety_violation,
        "route": ctx.route,
        "severity": severity,
        "message": log_message,
    }

    # Output structured log
    print(f"AUDIT_LOG: {json.dumps(audit_log)}")
    logger.log(
        getattr(logging, severity if severity != "CRITICAL" else "ERROR"),
        f"Security Checkpoint Audit: {json.dumps(audit_log)}",
    )

    return result_text


# ---------------------------------------------------------------------------
# Workflow Nodes
# ---------------------------------------------------------------------------
@node
def security_violation(ctx: Context, node_input: Any):
    """
    Handles disallowed inputs by returning a secure denial.
    """
    logger.warning(f"Security violation triggered: {node_input}")
    return f"Access Denied: {node_input}"


@node(rerun_on_resume=True)
async def run_orchestrator(ctx: Context, node_input: Any):
    """
    Dispatches the user's request to the orchestrator agent.
    """
    user_request = ctx.state.get("user_request", "")
    logger.info(f"Running orchestrator with request: {user_request}")

    result = await ctx.run_node(orchestrator_agent, node_input=user_request)

    # Extract output string from agent output
    if isinstance(result, dict) and "output" in result:
        output_text = result["output"]
    elif hasattr(result, "output") and result.output is not None:
        output_text = result.output
    else:
        output_text = str(result)

    ctx.state["workout_plan"] = output_text
    return output_text


@node
def intensity_check_node(ctx: Context, node_input: Any):
    """
    Human-in-the-loop (HITL) gate that checks if the workout plan involves high intensity training.
    If it does, it pauses and requests user confirmation.
    """
    workout_plan = str(node_input)
    lowercase_plan = workout_plan.lower()

    # Check if high intensity or HIIT is suggested in the plan
    is_high_intensity = (
        "high intensity" in lowercase_plan
        or "hiit" in lowercase_plan
        or "vigorous" in lowercase_plan
    )

    if is_high_intensity and not ctx.state.get("high_intensity_approved", False):
        interrupt_id = "hiit_approval"
        user_response = ctx.resume_inputs.get(interrupt_id)

        if user_response is not None:
            # Check response
            if str(user_response).strip().lower() in [
                "yes",
                "y",
                "approve",
                "confirm",
                "proceed",
            ]:
                ctx.state["high_intensity_approved"] = True
                logger.info("High intensity workout approved by user.")
                return workout_plan
            else:
                logger.info("High intensity workout rejected by user.")
                return "Workflow paused and cancelled: You did not approve the high-intensity workout suggestion. Please request a low-to-moderate intensity routine."
        else:
            # Request input from user (HITL Pause)
            logger.info("Pausing workflow for high intensity confirmation.")
            return RequestInput(
                interrupt_id=interrupt_id,
                message="Your generated workout routine contains High-Intensity Interval Training (HIIT) or vigorous exercise. Please confirm that you are physically fit and authorize this high-intensity plan (Type 'Yes' to proceed).",
                response_schema={"type": "string"},
            )

    return workout_plan


@node
def final_output(ctx: Context, node_input: Any):
    """
    Produces the final result of the workflow.
    """
    return node_input


# ---------------------------------------------------------------------------
# Graph Definition (Unconditional converging routes end at final_output)
# ---------------------------------------------------------------------------
edges = [
    Edge(from_node=START, to_node=security_checkpoint),
    Edge(from_node=security_checkpoint, to_node=run_orchestrator, route="secure"),
    Edge(from_node=security_checkpoint, to_node=security_violation, route="insecure"),
    Edge(from_node=run_orchestrator, to_node=intensity_check_node),
    Edge(from_node=intensity_check_node, to_node=final_output),
    Edge(from_node=security_violation, to_node=final_output),
]

fittrack_workflow = Workflow(
    name="fittrack_workflow",
    description="Multi-agent fitness assistant workflow with security checks and workout plan gate",
    edges=edges,
    state_schema=FitTrackState,
)

# ---------------------------------------------------------------------------
# App Initialization
# ---------------------------------------------------------------------------
app = App(
    root_agent=fittrack_workflow,
    name="app",
)
