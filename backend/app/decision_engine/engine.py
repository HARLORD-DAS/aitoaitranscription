from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.audit.service import AuditService, get_audit_service
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.schemas.agents import DecisionOverrideRequest, DecisionPolicyUpdateRequest

EXPECTED_AGENTS = [
    "fraud-detection-agent",
    "risk-assessment-agent",
    "account-verification-agent",
    "compliance-agent",
]


class DecisionEngine:
    """Deterministic multi-agent response consolidation and decision rules engine."""

    def __init__(self, db: Optional[SupabaseClient] = None, audit: Optional[AuditService] = None):
        self.db = db or get_supabase_client()
        self.audit = audit or get_audit_service()

    async def get_active_policy(self, *, access_token: str) -> Dict[str, Any]:
        policy = await self.db.select_one(
            "decision_policies",
            filters={"is_active": "eq.true"},
            access_token=access_token,
        )
        if policy:
            return policy
        return {
            "policy_name": "Default Fallback Policy",
            "version": "1.0",
            "max_auto_proceed_fraud_score": 35.0,
            "max_auto_proceed_risk_score": 45.0,
            "reject_fraud_score_threshold": 80.0,
            "reject_risk_score_threshold": 85.0,
            "high_value_review_threshold": 500000.0,
            "require_all_four_agents": True,
        }

    async def update_policy(
        self,
        req: DecisionPolicyUpdateRequest,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        policy = await self.get_active_policy(access_token=access_token)
        if not policy.get("id"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active decision policy not found")
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        updates["updated_by"] = user_id
        rows = await self.db.update(
            "decision_policies",
            filters={"id": f"eq.{policy['id']}"},
            payload=updates,
            access_token=access_token,
        )
        await self.audit.record(
            action="decision_policy.updated",
            entity_type="decision_policy",
            entity_id=policy["id"],
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            details={"updates": updates},
            access_token=access_token,
        )
        return rows[0]

    async def evaluate_transaction(
        self,
        *,
        transaction: Dict[str, Any],
        protocol_id: Optional[str],
        correlation_id: Optional[str],
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        tx_id = transaction["id"]
        policy = await self.get_active_policy(access_token=access_token)

        responses, _ = await self.db.select(
            "agent_responses",
            filters={"transaction_id": f"eq.{tx_id}"},
            order="created_at.desc",
            access_token=access_token,
        )

        # Latest response per agent
        latest_by_agent: Dict[str, Dict[str, Any]] = {}
        for resp in responses:
            key = resp["agent_key"]
            if key not in latest_by_agent:
                latest_by_agent[key] = resp

        missing_agents = [k for k in EXPECTED_AGENTS if k not in latest_by_agent]
        invalid_agents = [k for k, r in latest_by_agent.items() if not r.get("schema_valid", False)]

        fraud_out = (latest_by_agent.get("fraud-detection-agent") or {}).get("structured_output") or {}
        risk_out = (latest_by_agent.get("risk-assessment-agent") or {}).get("structured_output") or {}
        acct_out = (latest_by_agent.get("account-verification-agent") or {}).get("structured_output") or {}
        comp_out = (latest_by_agent.get("compliance-agent") or {}).get("structured_output") or {}

        fraud_score = float(fraud_out["risk_score"]) if "risk_score" in fraud_out else None
        risk_score = float(risk_out["risk_score"]) if "risk_score" in risk_out else None
        acct_eligible = acct_out.get("eligibility_status")
        comp_status = comp_out.get("compliance_status")
        tx_amount = float(transaction.get("amount", 0.0))

        reasons: List[str] = []
        rules_evaluated: List[Dict[str, Any]] = []
        conflicts: List[str] = []

        # Detect conflicting findings
        if fraud_score is not None and fraud_score < 25 and comp_status == "non_compliant":
            conflicts.append("Fraud Detection rated transaction low risk while Compliance Agent reported rule violations.")
        if risk_score is not None and risk_score < 30 and acct_eligible == "ineligible":
            conflicts.append("Risk Assessment rated low risk while Account Verification reported ineligible account/balance.")

        decision = "eligible_to_proceed"

        # Rule 1: Account Verification Deterministic Gate
        if acct_eligible == "ineligible":
            decision = "rejected"
            findings = acct_out.get("validation_findings") or ["Account/balance eligibility failed."]
            reasons.extend(findings)
            rules_evaluated.append({"rule": "ACCOUNT_ELIGIBILITY_GATE", "outcome": "rejected"})
        elif acct_eligible == "eligible":
            rules_evaluated.append({"rule": "ACCOUNT_ELIGIBILITY_GATE", "outcome": "passed"})

        # Rule 2: Compliance Hard Violation Gate
        if comp_status == "non_compliant":
            decision = "rejected"
            reasons.append("Compliance Agent identified blocking rule violations.")
            rules_evaluated.append({"rule": "COMPLIANCE_HARD_GATE", "outcome": "rejected"})
        elif comp_status == "review_required":
            if decision != "rejected":
                decision = "requires_manual_review"
            reasons.append("Compliance Agent flagged missing fields or EDD/FX review requirements.")
            rules_evaluated.append({"rule": "COMPLIANCE_REVIEW_GATE", "outcome": "manual_review"})
        elif comp_status == "compliant":
            rules_evaluated.append({"rule": "COMPLIANCE_GATE", "outcome": "passed"})

        # Rule 3: Fraud & Risk Rejection Thresholds
        reject_fraud = float(policy.get("reject_fraud_score_threshold", 80.0))
        reject_risk = float(policy.get("reject_risk_score_threshold", 85.0))
        if (fraud_score is not None and fraud_score >= reject_fraud) or (risk_score is not None and risk_score >= reject_risk):
            decision = "rejected"
            reasons.append(
                f"Risk/Fraud score exceeded rejection ceiling (fraud={fraud_score}/{reject_fraud}, risk={risk_score}/{reject_risk})."
            )
            rules_evaluated.append({"rule": "HIGH_RISK_REJECTION_THRESHOLD", "outcome": "rejected"})

        # Rule 4: Missing or Invalid Agent Outputs Gate
        if (missing_agents or invalid_agents) and policy.get("require_all_four_agents", True):
            if decision != "rejected":
                decision = "requires_manual_review"
            if missing_agents:
                reasons.append(f"Missing required agent output(s): {', '.join(missing_agents)}.")
            if invalid_agents:
                reasons.append(f"Schema validation failed for agent(s): {', '.join(invalid_agents)}.")
            rules_evaluated.append({"rule": "COMPLETENESS_GATE", "outcome": "manual_review"})

        # Rule 5: Auto-Proceed Ceilings & High-Value Gate
        max_fraud = float(policy.get("max_auto_proceed_fraud_score", 35.0))
        max_risk = float(policy.get("max_auto_proceed_risk_score", 45.0))
        high_val = float(policy.get("high_value_review_threshold", 500000.0))
        if decision == "eligible_to_proceed":
            if (fraud_score is not None and fraud_score > max_fraud) or (risk_score is not None and risk_score > max_risk):
                decision = "requires_manual_review"
                reasons.append(
                    f"Elevated score requires manual review (fraud={fraud_score}>{max_fraud} or risk={risk_score}>{max_risk})."
                )
                rules_evaluated.append({"rule": "SCORE_REVIEW_CEILING", "outcome": "manual_review"})
            elif tx_amount >= high_val:
                decision = "requires_manual_review"
                reasons.append(f"Transaction amount {tx_amount:,.2f} meets/exceeds high-value review threshold ({high_val:,.2f}).")
                rules_evaluated.append({"rule": "HIGH_VALUE_REVIEW_GATE", "outcome": "manual_review"})
            else:
                reasons.append("All four agents completed with valid outputs inside auto-proceed policy thresholds.")
                rules_evaluated.append({"rule": "POLICY_AUTO_PROCEED", "outcome": "eligible_to_proceed"})

        scores = [s for s in (fraud_score, risk_score) if s is not None]
        consolidated_score = round(sum(scores) / len(scores), 2) if scores else None

        snapshot = {k: v.get("structured_output") for k, v in latest_by_agent.items()}
        decision_code = f"DEC-{uuid.uuid4().hex[:10].upper()}"
        rows = await self.db.insert(
            "transaction_decisions",
            {
                "decision_code": decision_code,
                "transaction_id": tx_id,
                "protocol_id": protocol_id,
                "correlation_id": correlation_id,
                "decision": decision,
                "consolidated_score": consolidated_score,
                "missing_agents": missing_agents,
                "conflicting_findings": conflicts,
                "rules_evaluated": rules_evaluated,
                "reasons": reasons,
                "agent_outputs_snapshot": snapshot,
                "policy_version": str(policy.get("version", "1.0")),
            },
            access_token=access_token,
        )
        decision_row = rows[0]

        tx_status_map = {
            "eligible_to_proceed": "processed",
            "requires_manual_review": "requires_review",
            "rejected": "rejected",
        }
        await self.db.update(
            "transactions",
            filters={"id": f"eq.{tx_id}"},
            payload={
                "status": tx_status_map[decision],
                "decision_outcome": decision,
            },
            access_token=access_token,
        )

        await self.audit.record(
            action="decision.generated",
            entity_type="transaction_decision",
            entity_id=decision_row["id"],
            transaction_id=tx_id,
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success" if decision == "eligible_to_proceed" else "warning",
            details={
                "decision_code": decision_code,
                "decision": decision,
                "consolidated_score": consolidated_score,
                "missing_agents": missing_agents,
            },
            access_token=access_token,
        )
        await self.audit.record_system_event(
            event_type="decision_recorded",
            severity="info" if decision == "eligible_to_proceed" else "warning",
            source="decision_engine",
            message=f"Decision {decision_code} for {transaction.get('transaction_code')}: {decision}.",
            metadata={"transaction_id": tx_id, "decision": decision},
            access_token=access_token,
        )
        return decision_row

    async def manual_override(
        self,
        decision_id: str,
        req: DecisionOverrideRequest,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        existing = await self.db.select_one(
            "transaction_decisions", filters={"id": f"eq.{decision_id}"}, access_token=access_token
        )
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Decision not found")

        now_iso = datetime.now(timezone.utc).isoformat()
        rows = await self.db.update(
            "transaction_decisions",
            filters={"id": f"eq.{decision_id}"},
            payload={
                "manual_override_status": req.decision_status,
                "manual_override_note": req.note,
                "reviewed_by": user_id,
                "reviewed_at": now_iso,
            },
            access_token=access_token,
        )
        new_tx_status = "processed" if req.decision_status == "approved" else "rejected"
        new_outcome = "eligible_to_proceed" if req.decision_status == "approved" else "rejected"
        await self.db.update(
            "transactions",
            filters={"id": f"eq.{existing['transaction_id']}"},
            payload={"status": new_tx_status, "decision_outcome": new_outcome},
            access_token=access_token,
        )
        await self.audit.record(
            action="decision.manual_review",
            entity_type="transaction_decision",
            entity_id=decision_id,
            transaction_id=existing["transaction_id"],
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success",
            details={"override_status": req.decision_status, "note": req.note},
            access_token=access_token,
        )
        return rows[0]


def get_decision_engine() -> DecisionEngine:
    return DecisionEngine()
