from datetime import datetime, timezone
import time
import uuid
from typing import Any, Dict, List, Optional

from app.communication.a2a_models import A2ATaskRequest, A2ATaskResponse
from app.services.llm_service import get_llm_service

MANDATORY_FIELDS = [
    "sender_account_ref",
    "receiver_account_ref",
    "amount",
    "currency",
    "transaction_type",
    "transaction_timestamp",
]


async def run_compliance_check(task_req: A2ATaskRequest, user_token: Optional[str]) -> A2ATaskResponse:
    start = time.perf_counter()
    tx = task_req.payload.get("transaction", {})

    missing_fields: List[str] = []
    for field in MANDATORY_FIELDS:
        if tx.get(field) in (None, ""):
            missing_fields.append(field)

    description = str(tx.get("description") or "").strip()
    if len(description) < 3:
        missing_fields.append("description (remittance purpose)")

    amount = float(tx.get("amount") or 0.0)
    currency = str(tx.get("currency") or "INR").upper()
    tx_type = str(tx.get("transaction_type") or "")

    rules_applied: List[Dict[str, Any]] = []
    violations: List[Dict[str, Any]] = []
    review_requirements: List[str] = []

    # Rule 1: Mandatory Fields Completeness
    r1_passed = len(missing_fields) == 0
    rules_applied.append({
        "rule_code": "CMP-001",
        "rule_name": "Mandatory Transaction Fields",
        "status": "passed" if r1_passed else "flagged",
    })
    if not r1_passed:
        violations.append({
            "rule_code": "CMP-001",
            "rule_name": "Mandatory Transaction Fields",
            "severity": "warning" if missing_fields == ["description (remittance purpose)"] else "violation",
            "detail": f"Missing or incomplete fields: {', '.join(missing_fields)}.",
        })
        review_requirements.append("Supply missing mandatory remittance details before final settlement.")

    # Rule 2: Channel Limit Rules
    r2_passed = True
    r2_detail = f"Channel {tx_type} amount limits satisfied."
    if tx_type == "UPI" and amount > 100_000:
        r2_passed = False
        r2_detail = f"UPI transfer amount {amount:,.2f} {currency} exceeds 100,000 configured single-transfer limit."
    elif tx_type == "IMPS" and amount > 500_000:
        r2_passed = False
        r2_detail = f"IMPS transfer amount {amount:,.2f} {currency} exceeds 500,000 configured channel limit."
    elif tx_type == "RTGS" and amount < 200_000:
        r2_passed = False
        r2_detail = f"RTGS transfer amount {amount:,.2f} {currency} is below 200,000 minimum RTGS threshold."

    rules_applied.append({
        "rule_code": "CMP-002",
        "rule_name": "Payment Channel Threshold Policy",
        "status": "passed" if r2_passed else "failed",
    })
    if not r2_passed:
        violations.append({
            "rule_code": "CMP-002",
            "rule_name": "Payment Channel Threshold Policy",
            "severity": "violation",
            "detail": r2_detail,
        })
        review_requirements.append("Adjust payment rail or split/re-authorize transaction per channel limits.")

    # Rule 3: High-Value Enhanced Due Diligence (EDD)
    r3_flagged = amount >= 1_000_000
    rules_applied.append({
        "rule_code": "CMP-003",
        "rule_name": "High-Value EDD Screening (>= 1,000,000)",
        "status": "flagged" if r3_flagged else "passed",
    })
    if r3_flagged:
        violations.append({
            "rule_code": "CMP-003",
            "rule_name": "High-Value EDD Screening (>= 1,000,000)",
            "severity": "warning",
            "detail": f"Amount {amount:,.2f} {currency} triggers Enhanced Due Diligence (EDD) compliance review.",
        })
        review_requirements.append("Compliance officer sign-off required under high-value EDD threshold.")

    # Rule 4: Cross-Currency Screening
    r4_flagged = currency != "INR"
    rules_applied.append({
        "rule_code": "CMP-004",
        "rule_name": "Cross-Currency / FX Declaration Check",
        "status": "flagged" if r4_flagged else "passed",
    })
    if r4_flagged:
        violations.append({
            "rule_code": "CMP-004",
            "rule_name": "Cross-Currency / FX Declaration Check",
            "severity": "info",
            "detail": f"Non-domestic currency '{currency}' requires FX purpose verification.",
        })
        review_requirements.append("Confirm cross-currency purpose code.")

    hard_violations = [v for v in violations if v["severity"] in ("violation", "critical")]
    if hard_violations:
        compliance_status = "non_compliant"
    elif violations or missing_fields:
        compliance_status = "review_required"
    else:
        compliance_status = "compliant"

    explanation = (
        f"Compliance Agent evaluated {len(rules_applied)} configured banking rules; "
        f"status='{compliance_status}' with {len(violations)} finding(s) and {len(missing_fields)} missing field(s)."
    )
    analysis_mode = "deterministic_rules"

    llm = get_llm_service()
    if llm.is_configured:
        llm_res = await llm.generate_structured_json(
            system_instruction=(
                "You are a banking Compliance Rule Screening Agent. Do not claim regulatory certification. "
                "Return JSON with key: summary_note (concise 1-2 sentence explanation of findings)."
            ),
            prompt=f"Rules applied: {rules_applied}. Violations: {violations}. Missing: {missing_fields}.",
        )
        if llm_res and isinstance(llm_res, dict) and llm_res.get("summary_note"):
            explanation = str(llm_res["summary_note"])
            analysis_mode = "gemini_hybrid"

    duration_ms = max(1, int((time.perf_counter() - start) * 1000))
    output = {
        "compliance_assessment_id": f"CMP-{uuid.uuid4().hex[:10].upper()}",
        "transaction_id": task_req.transaction_id,
        "compliance_status": compliance_status,
        "rules_applied": rules_applied,
        "validation_results": {
            "all_mandatory_present": r1_passed,
            "channel_rules_satisfied": r2_passed,
            "edd_triggered": r3_flagged,
            "fx_check_triggered": r4_flagged,
            "explanation": explanation,
            "disclaimer": "Internal rule-engine validation only; not regulatory compliance certification.",
        },
        "missing_fields": missing_fields,
        "identified_violations": violations,
        "review_requirements": review_requirements,
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return A2ATaskResponse(
        task_id=task_req.task_id,
        message_id=task_req.message_id,
        correlation_id=task_req.correlation_id,
        agent_key="compliance-agent",
        status="completed",
        analysis_mode=analysis_mode,
        duration_ms=duration_ms,
        output=output,
    )
