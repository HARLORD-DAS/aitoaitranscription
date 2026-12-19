from datetime import datetime, timezone
import time
import uuid
from typing import Any, Dict, List, Optional
import httpx

from app.communication.a2a_models import A2ATaskRequest, A2ATaskResponse, PeerA2AExchange
from app.communication.security import sign_a2a_message
from app.config.settings import get_settings
from app.services.llm_service import get_llm_service

CHANNEL_RISK_WEIGHTS = {
    "Deposits": 6.0,
    "Withdrawals": 14.0,
    "UPI": 12.0,
    "IMPS": 15.0,
    "NEFT": 11.0,
    "Bank Transfer": 16.0,
    "RTGS": 20.0,
}


async def _query_peer_account_agent(
    task_req: A2ATaskRequest,
    peer_url: str,
    user_token: Optional[str],
) -> Optional[PeerA2AExchange]:
    """Perform a genuine A2A peer query to the Account Verification Agent microservice."""
    settings = get_settings()
    msg_id = f"MSG-PEER-{uuid.uuid4().hex[:10].upper()}"
    ts = datetime.now(timezone.utc).isoformat()
    sub_req = A2ATaskRequest(
        protocol_id=task_req.protocol_id,
        message_id=msg_id,
        transaction_id=task_req.transaction_id,
        task_id=f"{task_req.task_id}-PEER-ACCT",
        correlation_id=task_req.correlation_id,
        sender_agent="risk-assessment-agent",
        receiver_agent="account-verification-agent",
        message_type="a2a.agent.query",
        timestamp=ts,
        idempotency_key=f"{task_req.idempotency_key}:peer:account",
        payload={"transaction": task_req.payload.get("transaction", {})},
        response_requirements={"expected_format": "application/json"},
    )
    headers = {
        "X-AIPG-Agent-Token": sign_a2a_message(settings.a2a_shared_secret, ts, msg_id, task_req.correlation_id),
    }
    if user_token:
        headers["X-Supabase-User-Token"] = user_token

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(peer_url, json=sub_req.model_dump(), headers=headers)
        elapsed = max(1, int((time.perf_counter() - start) * 1000))
        if resp.status_code == 200:
            body = resp.json()
            return PeerA2AExchange(
                message_id=msg_id,
                sender_agent="risk-assessment-agent",
                receiver_agent="account-verification-agent",
                message_type="a2a.agent.query",
                request_payload=sub_req.model_dump(),
                response_payload=body,
                delivery_status="acknowledged",
                response_time_ms=elapsed,
            )
    except Exception:
        elapsed = max(1, int((time.perf_counter() - start) * 1000))
        return PeerA2AExchange(
            message_id=msg_id,
            sender_agent="risk-assessment-agent",
            receiver_agent="account-verification-agent",
            message_type="a2a.agent.query",
            request_payload=sub_req.model_dump(),
            response_payload={"error": "Peer account-verification-agent unreachable"},
            delivery_status="failed",
            response_time_ms=elapsed,
        )
    return None


async def run_risk_assessment(task_req: A2ATaskRequest, user_token: Optional[str]) -> A2ATaskResponse:
    start = time.perf_counter()
    tx = task_req.payload.get("transaction", {})
    amount = float(tx.get("amount", 0.0))
    currency = str(tx.get("currency", "INR")).upper()
    tx_type = str(tx.get("transaction_type", "Bank Transfer"))
    description = str(tx.get("description") or "")

    peer_exchanges: List[PeerA2AExchange] = []
    peer_endpoints = task_req.payload.get("peer_endpoints") or {}
    acct_context = task_req.payload.get("account_verification")

    if not acct_context and peer_endpoints.get("account-verification-agent"):
        peer_exchange = await _query_peer_account_agent(
            task_req, peer_endpoints["account-verification-agent"], user_token
        )
        if peer_exchange:
            peer_exchanges.append(peer_exchange)
            if peer_exchange.delivery_status == "acknowledged" and peer_exchange.response_payload:
                acct_context = peer_exchange.response_payload.get("output")

    factors: List[Dict[str, Any]] = []
    recommendations: List[str] = []

    # Factor 1: Channel settlement risk
    channel_score = CHANNEL_RISK_WEIGHTS.get(tx_type, 15.0)
    factors.append({"factor": "Settlement Channel Risk", "detail": f"Channel '{tx_type}' base exposure", "score_contribution": channel_score})

    # Factor 2: Amount exposure tier
    if amount >= 1_000_000:
        amt_score = 35.0
        recommendations.append("Require dual-officer treasury sign-off for transfers >= 1,000,000.")
    elif amount >= 500_000:
        amt_score = 25.0
        recommendations.append("Apply enhanced settlement review above 500,000 threshold.")
    elif amount >= 100_000:
        amt_score = 15.0
    else:
        amt_score = 6.0
    factors.append({"factor": "Transaction Value Exposure", "detail": f"{amount:,.2f} {currency}", "score_contribution": amt_score})

    # Factor 3: Counterparty & eligibility context (from peer A2A or payload)
    acct_score = 4.0
    if isinstance(acct_context, dict):
        if acct_context.get("eligibility_status") == "ineligible":
            acct_score = 32.0
            recommendations.append("Halt automated release until account eligibility defects are resolved.")
        elif acct_context.get("receiver_risk_tier") == "high" or acct_context.get("sender_risk_tier") == "high":
            acct_score = 22.0
            recommendations.append("Counterparty carries high risk tier; route to analyst review queue.")
        factors.append({
            "factor": "Counterparty Account Standing",
            "detail": f"Eligibility={acct_context.get('eligibility_status', 'unknown')}, Receiver tier={acct_context.get('receiver_risk_tier', 'unknown')}",
            "score_contribution": acct_score,
        })
    else:
        acct_score = 12.0
        factors.append({"factor": "Counterparty Context", "detail": "Account verification context unavailable", "score_contribution": acct_score})

    # Factor 4: Cross-currency / narrative completeness
    fx_score = 10.0 if currency != "INR" else 2.0
    if len(description.strip()) < 5:
        fx_score += 8.0
        recommendations.append("Request explicit remittance purpose before settlement.")
    factors.append({"factor": "Currency & Narrative Clarity", "detail": f"Currency={currency}, Description length={len(description.strip())}", "score_contribution": fx_score})

    total_score = round(min(100.0, channel_score + amt_score + acct_score + fx_score), 2)
    if total_score >= 75:
        category = "critical"
    elif total_score >= 55:
        category = "high"
    elif total_score >= 30:
        category = "medium"
    else:
        category = "low"

    if not recommendations:
        recommendations.append("Standard straight-through monitoring is sufficient under current risk thresholds.")

    explanation = (
        f"Risk Assessment Agent computed an overall risk score of {total_score}/100 ({category}) across "
        f"channel exposure ({tx_type}), value tier ({amount:,.2f} {currency}), counterparty standing, and narrative clarity."
    )
    analysis_mode = "deterministic_rules"

    llm = get_llm_service()
    if llm.is_configured:
        llm_res = await llm.generate_structured_json(
            system_instruction=(
                "You are a banking Risk Assessment Agent. Provide concise enterprise risk commentary in JSON with keys: "
                "assessment_explanation (string) and mitigation_note (string)."
            ),
            prompt=f"Factors: {factors}. Total risk score: {total_score} ({category}). Transaction: {amount} {currency} {tx_type}.",
        )
        if llm_res and isinstance(llm_res, dict) and llm_res.get("assessment_explanation"):
            explanation = str(llm_res["assessment_explanation"])
            if llm_res.get("mitigation_note"):
                recommendations.append(str(llm_res["mitigation_note"]))
            analysis_mode = "gemini_hybrid"

    duration_ms = max(1, int((time.perf_counter() - start) * 1000))
    now_iso = datetime.now(timezone.utc).isoformat()
    output = {
        "risk_assessment_id": f"RSK-{uuid.uuid4().hex[:10].upper()}",
        "transaction_id": task_req.transaction_id,
        "risk_score": total_score,
        "risk_category": category,
        "identified_factors": factors,
        "scoring_methodology": "Four-Factor Additive Risk Model (Channel Risk + Value Exposure + Counterparty Standing + FX/Narrative Clarity)",
        "assessment_explanation": explanation,
        "recommendations": recommendations,
        "execution_timestamp": now_iso,
    }
    return A2ATaskResponse(
        task_id=task_req.task_id,
        message_id=task_req.message_id,
        correlation_id=task_req.correlation_id,
        agent_key="risk-assessment-agent",
        status="completed",
        analysis_mode=analysis_mode,
        duration_ms=duration_ms,
        output=output,
        peer_exchanges=peer_exchanges,
    )
