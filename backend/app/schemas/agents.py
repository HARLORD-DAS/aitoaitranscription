from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AgentRegisterRequest(BaseModel):
    agent_key: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-z0-9-]+$")
    name: str = Field(..., min_length=3, max_length=120)
    description: str = Field(..., min_length=10, max_length=1000)
    capabilities: List[str] = Field(default_factory=list)
    endpoint_url: str = Field(..., min_length=8)
    agent_card_url: str = Field(..., min_length=8)
    version: str = Field(default="1.0.0", max_length=32)
    is_enabled: bool = True
    auth_config: Dict[str, Any] = Field(default_factory=lambda: {"scheme": "hmac-sha256", "header": "X-AIPG-Agent-Token"})


class AgentConfigUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    capabilities: Optional[List[str]] = None
    endpoint_url: Optional[str] = None
    agent_card_url: Optional[str] = None
    version: Optional[str] = None
    is_enabled: Optional[bool] = None


class AgentRunWorkspaceRequest(BaseModel):
    transaction_id: Optional[str] = None
    protocol_id: Optional[str] = None
    custom_input: Optional[Dict[str, Any]] = None


class DecisionOverrideRequest(BaseModel):
    decision_status: Literal["approved", "rejected"]
    note: str = Field(..., min_length=5, max_length=1000)


class DecisionPolicyUpdateRequest(BaseModel):
    max_auto_proceed_fraud_score: Optional[float] = Field(default=None, ge=0, le=100)
    max_auto_proceed_risk_score: Optional[float] = Field(default=None, ge=0, le=100)
    reject_fraud_score_threshold: Optional[float] = Field(default=None, ge=0, le=100)
    reject_risk_score_threshold: Optional[float] = Field(default=None, ge=0, le=100)
    high_value_review_threshold: Optional[float] = Field(default=None, gt=0)
    require_all_four_agents: Optional[bool] = None
