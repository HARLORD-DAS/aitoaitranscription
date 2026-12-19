from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AgentCard(BaseModel):
    """A2A-compatible agent discovery card served at /.well-known/agent.json."""

    agent_key: str
    name: str
    description: str
    version: str
    url: str
    capabilities: List[str]
    default_input_modes: List[str] = Field(default_factory=lambda: ["application/json"])
    default_output_modes: List[str] = Field(default_factory=lambda: ["application/json"])
    authentication: Dict[str, str] = Field(
        default_factory=lambda: {"scheme": "hmac-sha256", "header": "X-AIPG-Agent-Token"}
    )


class A2ATaskRequest(BaseModel):
    protocol_id: str
    message_id: str
    transaction_id: str
    task_id: str
    correlation_id: str
    sender_agent: str
    receiver_agent: str
    message_type: str = "a2a.task.request"
    timestamp: str
    idempotency_key: str
    payload: Dict[str, Any]
    response_requirements: Dict[str, Any] = Field(default_factory=dict)


class PeerA2AExchange(BaseModel):
    message_id: str
    sender_agent: str
    receiver_agent: str
    message_type: str
    request_payload: Dict[str, Any]
    response_payload: Optional[Dict[str, Any]] = None
    delivery_status: str
    response_time_ms: int


class A2ATaskResponse(BaseModel):
    task_id: str
    message_id: str
    correlation_id: str
    agent_key: str
    status: Literal["completed", "failed"]
    analysis_mode: str
    duration_ms: int
    output: Dict[str, Any] = Field(default_factory=dict)
    peer_exchanges: List[PeerA2AExchange] = Field(default_factory=list)
    error: Optional[str] = None
