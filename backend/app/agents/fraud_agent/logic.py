from datetime import datetime, timezone
import time
import uuid
from typing import Any, Dict, List, Optional

from app.communication.a2a_models import A2ATaskRequest, A2ATaskResponse
from app.database.supabase_client import get_supabase_client
from app.services.llm_service import get_llm_service

SUSPICIOUS_KEYWORDS = ("urgent", "crypto", "offshore", "bypass", "anonymous", "unverified", "emergency", "ransom")


async def run_fraud_detection(task_req: A2ATaskRequest, user_token: Optional[str]) -> A2ATaskResponse:
    start = time.perf_counter()
    tx = task_req.payload.get("transaction", {})
    amount = float(tx.get("amount", 0.0))
    currency = str(tx.get("currency", "INR")).upper()
    tx_type = str(tx.get("transaction_type", "Bank Transfer"))
    sender = str(tx.get("sender_account_ref", ""))
    receiver = str(tx.get("receiver_account_ref", ""))
    description = str(tx.get("description") or "")
    ts_raw = str(tx.get("transaction_timestamp") or datetime.now(timezone.utc).isoformat())

    score = 5.0
    indicators: List[Dict[str, Any]] = []
    evidence: List[str] = []

    # 1. Amount anomaly check
    if amount >= 1_000_000:
        score += 32.0
        indicators.append({"code": "FRD-AMT-01", "label": "Very High Transaction Amount", "weight": 32.0})
        evidence.append(f"Transaction amount {amount:,.2f} {currency} exceeds 1,000,000 high-value anomaly threshold.")
    elif amount >= 250_000:
        score += 18.0
        indicators.append({"code": "FRD-AMT-02", "label": "Elevated Transaction Amount", "weight": 18.0})
        evidence.append(f"Transaction amount {amount:,.2f} {currency} exceeds 250,000 elevated threshold.")

    # 2. Structuring / exact round-amount pattern
    if amount >= 50_000 and amount % 50_000 == 0:
        score += 12.0
        indicators.append({"code": "FRD-STR-01", "label": "Exact Round-Value Structuring Pattern", "weight": 12.0})
        evidence.append(f"Amount {amount:,.2f} is an exact multiple of 50,000, a common structuring indicator.")

    # 3. Off-hours activity check
    try:
        parsed_ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
        if parsed_ts.hour >= 22 or parsed_ts.hour < 5:
            score += 10.0
            indicators.append({"code": "FRD-TIME-01", "label": "Off-Hours Transaction Window", "weight": 10.0})
            evidence.append(f"Transaction initiated during off-hours UTC ({parsed_ts.strftime('%H:%M')} UTC).")
    except ValueError:
        pass

    # 4. Watchlist / flagged account reference prefix or description keywords
    if any(tag in sender.upper() or tag in receiver.upper() for tag in ("FRZ", "REV", "SUSP", "BLK")):
        score += 25.0
        indicators.append({"code": "FRD-ACCT-01", "label": "Flagged Account Reference Pattern", "weight": 25.0})
        evidence.append(f"Counterparty reference ({sender} -> {receiver}) matches review/frozen tier naming.")

    matched_kw = [kw for kw in SUSPICIOUS_KEYWORDS if kw in description.lower()]
    if matched_kw:
        kw_weight = min(24.0, 12.0 * len(matched_kw))
        score += kw_weight
        indicators.append({"code": "FRD-NLP-01", "label": "High-Risk Remittance Keywords", "weight": kw_weight})
        evidence.append(f"Remittance description contains flagged terms: {', '.join(matched_kw)}.")

    # 5. Historical velocity check against Supabase transactions
    recent_count = 0
    if user_token or get_supabase_client().settings.has_service_role:
        try:
            db = get_supabase_client()
            rows, _ = await db.select(
                "transactions",
                columns="id,amount,receiver_account_ref,created_at",
                filters={"sender_account_ref": f"eq.{sender}"},
                order="created_at.desc",
                limit=10,
                access_token=user_token,
                use_service_role=user_token is None,
            )
            recent_count = len(rows)
            if recent_count >= 5:
                score += 15.0
                indicators.append({"code": "FRD-VEL-01", "label": "Elevated Sender Velocity", "weight": 15.0})
                evidence.append(f"Sender {sender} has {recent_count} recent transactions recorded in Supabase.")
        except Exception:
            evidence.append("Historical velocity lookup unavailable for this execution.")

    # 6. Channel-specific anomaly (e.g. high-value UPI)
    if tx_type == "UPI" and amount > 100_000:
        score += 20.0
        indicators.append({"code": "FRD-CHN-01", "label": "UPI Channel Anomaly", "weight": 20.0})
        evidence.append(f"UPI transaction amount {amount:,.2f} exceeds standard 100,000 channel ceiling.")

    final_score = round(min(100.0, score), 2)
    if final_score >= 75:
        classification = "critical"
    elif final_score >= 50:
        classification = "elevated"
    elif final_score >= 25:
        classification = "moderate"
    else:
        classification = "low"

    if not evidence:
        evidence.append("No anomalous velocity, structuring, or keyword indicators detected.")

    explanation = (
        f"Fraud Detection Agent scored transaction at {final_score}/100 ({classification}) using weighted rule analysis "
        f"across amount tier, structuring, off-hours window, velocity ({recent_count} recent sender txs), and semantic cues."
    )
    analysis_mode = "deterministic_rules"

    llm = get_llm_service()
    if llm.is_configured:
        llm_res = await llm.generate_structured_json(
            system_instruction=(
                "You are a banking Fraud Detection Agent. Given deterministic fraud indicators and transaction details, "
                "return JSON with keys: explanation (concise 2-sentence professional summary) and additional_observation (string)."
            ),
            prompt=(
                f"Transaction: {amount} {currency} via {tx_type} from {sender} to {receiver}. "
                f"Description: '{description}'. Deterministic score: {final_score}. Evidence: {evidence}"
            ),
        )
        if llm_res and isinstance(llm_res, dict) and llm_res.get("explanation"):
            explanation = str(llm_res["explanation"])
            if llm_res.get("additional_observation"):
                evidence.append(f"LLM Advisory: {llm_res['additional_observation']}")
            analysis_mode = "gemini_hybrid"

    duration_ms = max(1, int((time.perf_counter() - start) * 1000))
    now_iso = datetime.now(timezone.utc).isoformat()
    output = {
        "fraud_assessment_id": f"FRD-{uuid.uuid4().hex[:10].upper()}",
        "transaction_id": task_req.transaction_id,
        "risk_score": final_score,
        "risk_classification": classification,
        "suspicious_indicators": indicators,
        "supporting_evidence": evidence,
        "scoring_methodology": "Weighted Additive Indicator Scoring (Base 5 + Amount + Structuring + Off-Hours + Velocity + Account/Keyword Signals, capped at 100)",
        "explanation": explanation,
        "timestamp": now_iso,
        "agent_execution_id": task_req.task_id,
    }
    return A2ATaskResponse(
        task_id=task_req.task_id,
        message_id=task_req.message_id,
        correlation_id=task_req.correlation_id,
        agent_key="fraud-detection-agent",
        status="completed",
        analysis_mode=analysis_mode,
        duration_ms=duration_ms,
        output=output,
    )
