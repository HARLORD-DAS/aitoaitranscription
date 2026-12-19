import csv
import io
from typing import Any, Dict, List, Optional

from app.database.supabase_client import SupabaseClient, get_supabase_client


class ReportingService:
    """Computes live analytics and CSV exports from Supabase records."""

    def __init__(self, db: Optional[SupabaseClient] = None):
        self.db = db or get_supabase_client()

    async def generate_reports(
        self,
        *,
        access_token: str,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        agent_key: Optional[str] = None,
        transaction_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        tx_filters: Dict[str, str] = {}
        if transaction_id:
            tx_filters["id"] = f"eq.{transaction_id}"
        if date_from and date_to:
            tx_filters["and"] = f"(created_at.gte.{date_from},created_at.lte.{date_to})"
        elif date_from:
            tx_filters["created_at"] = f"gte.{date_from}"
        elif date_to:
            tx_filters["created_at"] = f"lte.{date_to}"

        transactions, _ = await self.db.select("transactions", filters=tx_filters or None, order="created_at.desc", limit=500, access_token=access_token)
        agents, _ = await self.db.select("agents", order="agent_key.asc", access_token=access_token)

        exec_filters: Dict[str, str] = {}
        if agent_key:
            exec_filters["agent_key"] = f"eq.{agent_key}"
        if transaction_id:
            exec_filters["transaction_id"] = f"eq.{transaction_id}"
        executions, _ = await self.db.select("agent_executions", filters=exec_filters or None, order="started_at.desc", limit=500, access_token=access_token)
        responses, _ = await self.db.select("agent_responses", filters=exec_filters or None, order="created_at.desc", limit=500, access_token=access_token)

        msg_filters: Dict[str, str] = {}
        if transaction_id:
            msg_filters["transaction_id"] = f"eq.{transaction_id}"
        messages, _ = await self.db.select("agent_messages", filters=msg_filters or None, order="sent_at.desc", limit=500, access_token=access_token)
        protocols, _ = await self.db.select("protocols", order="created_at.desc", limit=500, access_token=access_token)
        findings, _ = await self.db.select("compliance_findings", filters=msg_filters or None, order="created_at.desc", limit=500, access_token=access_token)

        # A. Transaction Reports
        by_category: Dict[str, int] = {}
        by_status: Dict[str, int] = {}
        total_volume = 0.0
        for tx in transactions:
            cat = tx.get("transaction_type", "Unknown")
            st = tx.get("status", "unknown")
            by_category[cat] = by_category.get(cat, 0) + 1
            by_status[st] = by_status.get(st, 0) + 1
            total_volume += float(tx.get("amount") or 0.0)

        transaction_report = {
            "total_count": len(transactions),
            "total_volume": round(total_volume, 2),
            "successful_count": by_status.get("processed", 0),
            "failed_count": by_status.get("failed", 0) + by_status.get("rejected", 0),
            "flagged_count": by_status.get("requires_review", 0),
            "by_category": [{"name": k, "count": v} for k, v in by_category.items()],
            "by_status": [{"name": k, "count": v} for k, v in by_status.items()],
            "history": transactions[:50],
        }

        # B. Agent Performance Reports
        agent_perf: List[Dict[str, Any]] = []
        for ag in agents:
            ag_key = ag["agent_key"]
            ag_execs = [e for e in executions if e.get("agent_key") == ag_key]
            completed = [e for e in ag_execs if e.get("status") == "completed"]
            failed = [e for e in ag_execs if e.get("status") in ("failed", "timed_out")]
            durations = [int(e["duration_ms"]) for e in completed if e.get("duration_ms") is not None]
            avg_ms = round(sum(durations) / len(durations), 2) if durations else 0.0
            agent_perf.append({
                "agent_key": ag_key,
                "name": ag["name"],
                "operational_status": ag["operational_status"],
                "execution_count": len(ag_execs),
                "successful_executions": len(completed),
                "failed_executions": len(failed),
                "avg_duration_ms": avg_ms,
                "availability": "available" if ag["operational_status"] == "operational" else ag["operational_status"],
            })

        # C. Fraud Analysis Reports
        fraud_responses = [r for r in responses if r.get("agent_key") == "fraud-detection-agent"]
        fraud_classifications: Dict[str, int] = {}
        indicator_counts: Dict[str, int] = {}
        flagged_fraud = []
        for fr in fraud_responses:
            cls = fr.get("classification") or "unknown"
            fraud_classifications[cls] = fraud_classifications.get(cls, 0) + 1
            out = fr.get("structured_output") or {}
            for ind in out.get("suspicious_indicators") or []:
                lbl = ind.get("label") or ind.get("code") or "Indicator"
                indicator_counts[lbl] = indicator_counts.get(lbl, 0) + 1
            if (fr.get("risk_score") or 0) >= 25:
                flagged_fraud.append(fr)

        fraud_report = {
            "total_assessments": len(fraud_responses),
            "flagged_count": len(flagged_fraud),
            "classifications": [{"name": k, "count": v} for k, v in fraud_classifications.items()],
            "top_indicators": [{"name": k, "count": v} for k, v in indicator_counts.items()],
            "history": fraud_responses[:50],
        }

        # D. Protocol Performance Reports
        latencies = [int(m["response_time_ms"]) for m in messages if m.get("response_time_ms") is not None]
        protocol_report = {
            "total_protocols": len(protocols),
            "valid_protocols": sum(1 for p in protocols if p.get("validation_status") == "valid"),
            "invalid_protocols": sum(1 for p in protocols if p.get("validation_status") == "invalid"),
            "total_messages": len(messages),
            "successful_messages": sum(1 for m in messages if m.get("delivery_status") in ("delivered", "acknowledged")),
            "failed_messages": sum(1 for m in messages if m.get("delivery_status") in ("failed", "timed_out")),
            "validation_errors": sum(1 for m in messages if m.get("validation_status") == "invalid"),
            "avg_communication_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        }

        # E. Compliance Reports
        comp_outcomes: Dict[str, int] = {}
        for f in findings:
            st = f.get("status", "unknown")
            comp_outcomes[st] = comp_outcomes.get(st, 0) + 1
        compliance_report = {
            "total_findings": len(findings),
            "passed_count": comp_outcomes.get("passed", 0),
            "flagged_count": comp_outcomes.get("flagged", 0),
            "failed_count": comp_outcomes.get("failed", 0),
            "pending_reviews": sum(1 for f in findings if f.get("requires_additional_verification")),
            "history": findings[:50],
        }

        return {
            "transactions": transaction_report,
            "agents": agent_perf,
            "fraud": fraud_report,
            "protocols": protocol_report,
            "compliance": compliance_report,
        }

    async def export_csv(self, *, section: str, access_token: str) -> str:
        report = await self.generate_reports(access_token=access_token)
        buf = io.StringIO()
        writer = csv.writer(buf)

        if section == "agents":
            writer.writerow(["agent_key", "name", "status", "executions", "successful", "failed", "avg_duration_ms"])
            for row in report["agents"]:
                writer.writerow([
                    row["agent_key"], row["name"], row["operational_status"],
                    row["execution_count"], row["successful_executions"], row["failed_executions"], row["avg_duration_ms"],
                ])
        elif section == "compliance":
            writer.writerow(["transaction_id", "rule_code", "rule_name", "severity", "status", "detail", "created_at"])
            for row in report["compliance"]["history"]:
                writer.writerow([
                    row["transaction_id"], row["rule_code"], row["rule_name"],
                    row["severity"], row["status"], row["finding_detail"], row["created_at"],
                ])
        elif section == "fraud":
            writer.writerow(["transaction_id", "agent_key", "risk_score", "classification", "summary", "created_at"])
            for row in report["fraud"]["history"]:
                writer.writerow([
                    row["transaction_id"], row["agent_key"], row["risk_score"],
                    row["classification"], row["summary"], row["created_at"],
                ])
        else:
            writer.writerow(["transaction_code", "sender", "receiver", "amount", "currency", "type", "status", "decision", "timestamp"])
            for row in report["transactions"]["history"]:
                writer.writerow([
                    row["transaction_code"], row["sender_account_ref"], row["receiver_account_ref"],
                    row["amount"], row["currency"], row["transaction_type"], row["status"],
                    row.get("decision_outcome") or "", row["transaction_timestamp"],
                ])

        return buf.getvalue()


def get_reporting_service() -> ReportingService:
    return ReportingService()
