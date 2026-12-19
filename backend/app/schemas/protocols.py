from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ProtocolMessageEnvelope(BaseModel):
    """Standardized A2A-compatible and ISO 20022-inspired AIPG protocol message."""

    protocol_id: str
    message_id: str
    transaction_id: str
    task_id: str
    sender_agent: str
    receiver_agent: str
    message_type: str
    timestamp: str
    correlation_id: str
    payload: Dict[str, Any]
    response_requirements: Dict[str, Any]
    execution_status: Literal["draft", "ready", "dispatched", "completed", "failed"] = "ready"


class ProtocolGenerateRequest(BaseModel):
    transaction_id: Optional[str] = None
    natural_language_prompt: Optional[str] = Field(default=None, max_length=4000)
    template_name: Optional[str] = None
    name: Optional[str] = Field(default=None, max_length=160)
    target_agents: List[str] = Field(
        default_factory=lambda: [
            "fraud-detection-agent",
            "risk-assessment-agent",
            "account-verification-agent",
            "compliance-agent",
        ]
    )


class ProtocolUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    description: Optional[str] = Field(default=None, max_length=1000)
    payload_json: Dict[str, Any]
    change_note: Optional[str] = Field(default="Manual protocol edit", max_length=300)


class ProtocolValidateRequest(BaseModel):
    payload_json: Dict[str, Any]
