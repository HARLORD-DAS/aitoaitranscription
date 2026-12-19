from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

TransactionCategory = Literal[
    "Bank Transfer",
    "UPI",
    "NEFT",
    "RTGS",
    "IMPS",
    "Deposits",
    "Withdrawals",
]

TransactionStatus = Literal[
    "draft",
    "pending",
    "validated",
    "processing",
    "processed",
    "requires_review",
    "rejected",
    "failed",
]


class SimulatedAccountCreate(BaseModel):
    account_ref: str = Field(..., min_length=4, max_length=64)
    holder_name: str = Field(..., min_length=2, max_length=120)
    account_type: Literal["checking", "savings", "corporate", "escrow", "settlement"]
    bank_code: str = Field(default="AIPG-IN-001", max_length=32)
    ifsc_or_bic: Optional[str] = Field(default=None, max_length=32)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    available_balance: float = Field(..., ge=0)
    daily_limit: float = Field(default=1000000.0, ge=0)
    status: Literal["active", "frozen", "closed", "under_review"] = "active"
    kyc_verified: bool = True
    risk_tier: Literal["low", "medium", "high"] = "low"


class TransactionCreate(BaseModel):
    sender_account_ref: str = Field(..., min_length=3, max_length=64)
    receiver_account_ref: str = Field(..., min_length=3, max_length=64)
    amount: float = Field(..., gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    transaction_type: TransactionCategory
    transaction_timestamp: Optional[datetime] = None
    description: Optional[str] = Field(default="", max_length=500)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TransactionUpdate(BaseModel):
    sender_account_ref: Optional[str] = Field(default=None, min_length=3, max_length=64)
    receiver_account_ref: Optional[str] = Field(default=None, min_length=3, max_length=64)
    amount: Optional[float] = Field(default=None, gt=0)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    transaction_type: Optional[TransactionCategory] = None
    description: Optional[str] = Field(default=None, max_length=500)
    metadata: Optional[Dict[str, Any]] = None


class TransactionSubmitResponse(BaseModel):
    transaction: Dict[str, Any]
    protocol: Dict[str, Any]
    a2a_summary: Dict[str, Any]
    decision: Dict[str, Any]
