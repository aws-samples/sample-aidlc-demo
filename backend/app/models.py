"""Domain models for the AI-DLC pipeline."""
from __future__ import annotations
from enum import Enum
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field
import uuid


class Stage(str, Enum):
    REQUIREMENTS = "requirements"
    GROOMING = "grooming"
    DEVELOPMENT = "development"
    CODE_REVIEW = "code_review"
    QA = "qa"
    DEPLOYMENT = "deployment"
    DONE = "done"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Requirement(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    title: str
    description: str
    acceptance_criteria: list[str] = []
    story_points: Optional[int] = None
    stage: Stage = Stage.REQUIREMENTS
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    ai_output: dict = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ApprovalRequest(BaseModel):
    requirement_id: str
    stage: Stage
    approved: bool
    feedback: Optional[str] = None


class AgentEvent(BaseModel):
    """Rich event model for real-time UI updates.

    event_type values:
      - created: requirement created
      - started: stage started
      - thinking: agent is reasoning (shows thought bubble)
      - tool_call: agent is calling an MCP tool
      - tool_result: MCP tool returned a result
      - agent_message: agent produced a chat-style message
      - progress: incremental progress within a stage
      - approval_needed: waiting for human
      - approved / rejected: human responded
      - completed: stage finished
      - error: something went wrong
    """
    requirement_id: str
    stage: Stage
    event_type: str
    message: str
    data: dict = {}
    agent_name: str = ""       # which agent persona is acting
    agent_avatar: str = ""     # emoji avatar for the agent
    agent_arn: str = ""        # AgentCore Runtime ARN
    thinking: str = ""         # internal reasoning shown to user
    progress_pct: int = 0      # 0-100 progress within stage
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Agent persona definitions — shown in the UI
AGENT_PERSONAS = {
    Stage.REQUIREMENTS: {
        "name": "Sarah — Product Manager",
        "avatar": "📋",
        "color": "#f0883e",
        "description": "Analyzes requirements and defines acceptance criteria",
    },
    Stage.GROOMING: {
        "name": "Alex — Tech Lead",
        "avatar": "🏗️",
        "color": "#f7c948",
        "description": "Breaks stories into tasks and estimates effort",
    },
    Stage.DEVELOPMENT: {
        "name": "Dev — Senior Developer",
        "avatar": "💻",
        "color": "#58a6ff",
        "description": "Writes production-quality code",
    },
    Stage.CODE_REVIEW: {
        "name": "Riley — Code Reviewer",
        "avatar": "🔍",
        "color": "#bc8cff",
        "description": "Reviews code for quality, security, and best practices",
    },
    Stage.QA: {
        "name": "Jordan — QA Engineer",
        "avatar": "🧪",
        "color": "#3fb950",
        "description": "Creates tests and validates quality",
    },
    Stage.DEPLOYMENT: {
        "name": "Morgan — DevOps Engineer",
        "avatar": "🚀",
        "color": "#f85149",
        "description": "Handles deployment and infrastructure",
    },
}
