from datetime import datetime, timezone
import time
import uuid
from typing import Optional

from app.communication.a2a_models import A2ATaskRequest, A2ATaskResponse
from app.services.account_service import get_account_service


async def run_account_verification(task_req: A2ATaskRequest, user_token: Optional[str]) -> A2ATaskResponse:
    """Deterministic Supabase-backed account and balance verification (no LLM used)."""
    start = time.perf_counter()
    tx = task_req.payload.get("transaction", {})
    sender_ref = str(tx.get("sender_account_ref", ""))
    receiver_ref = str(tx.get("receiver_account_ref", ""))
    amount = float(tx.get("amount", 0.0))
    currency = str(tx.get("currency", "INR")).upper()
    tx_type = str(tx.get("transaction_type", "Bank Transfer"))

    account_service = get_account_service()
    result = await account_service.verify_deterministic_eligibility(
        sender_ref=sender_ref,
        receiver_ref=receiver_ref,
        amount=amount,
        currency=currency,
        transaction_type=tx_type,
        access_token=user_token,
    )

    duration_ms = max(1, int((time.perf_counter() - start) * 1000))
    output = {
        "verification_id": f"ACCVER-{uuid.uuid4().hex[:10].upper()}",
        "transaction_id": task_req.transaction_id,
        "sender_account_ref": result["sender_account_ref"],
        "receiver_account_ref": result["receiver_account_ref"],
        "sender_account_status": result["sender_status"],
        "receiver_account_status": result["receiver_status"],
        "sender_kyc_verified": result["sender_kyc_verified"],
        "receiver_kyc_verified": result["receiver_kyc_verified"],
        "sender_risk_tier": result["sender_risk_tier"],
        "receiver_risk_tier": result["receiver_risk_tier"],
        "available_balance": result["available_balance"],
        "transaction_amount": result["transaction_amount"],
        "currency": result["currency"],
        "balance_verification": "passed" if result["balance_sufficient"] else "failed",
        "eligibility_status": result["eligibility_status"],
        "validation_findings": result["validation_findings"],
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return A2ATaskResponse(
        task_id=task_req.task_id,
        message_id=task_req.message_id,
        correlation_id=task_req.correlation_id,
        agent_key="account-verification-agent",
        status="completed",
        analysis_mode="deterministic_supabase_ledger",
        duration_ms=duration_ms,
        output=output,
    )
