from typing import Any, Dict, List, Optional
from app.audit.service import AuditService, get_audit_service
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.schemas.transactions import SimulatedAccountCreate


class AccountService:
    """Deterministic simulated banking ledger service backed by Supabase."""

    def __init__(self, db: Optional[SupabaseClient] = None, audit: Optional[AuditService] = None):
        self.db = db or get_supabase_client()
        self.audit = audit or get_audit_service()

    async def list_accounts(self, *, access_token: str) -> List[Dict[str, Any]]:
        rows, _ = await self.db.select(
            "simulated_accounts",
            order="account_ref.asc",
            access_token=access_token,
        )
        return rows

    async def get_account_by_ref(self, account_ref: str, *, access_token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        return await self.db.select_one(
            "simulated_accounts",
            filters={"account_ref": f"eq.{account_ref}"},
            access_token=access_token,
            use_service_role=access_token is None,
        )

    async def create_account(
        self,
        data: SimulatedAccountCreate,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        payload = data.model_dump()
        payload["currency"] = payload["currency"].upper()
        payload["created_by"] = user_id
        rows = await self.db.insert("simulated_accounts", payload, access_token=access_token)
        account = rows[0]
        await self.audit.record(
            action="simulated_account.created",
            entity_type="simulated_account",
            entity_id=account["id"],
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            details={"account_ref": account["account_ref"], "currency": account["currency"]},
            access_token=access_token,
        )
        return account

    async def verify_deterministic_eligibility(
        self,
        *,
        sender_ref: str,
        receiver_ref: str,
        amount: float,
        currency: str,
        transaction_type: str,
        access_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Deterministic balance, limit, KYC, and status verification against simulated_accounts."""
        sender = await self.get_account_by_ref(sender_ref, access_token=access_token)
        receiver = await self.get_account_by_ref(receiver_ref, access_token=access_token)

        findings: List[str] = []
        eligible = True

        is_deposit = transaction_type == "Deposits"
        is_withdrawal = transaction_type == "Withdrawals"

        if not sender:
            findings.append(f"Sender account '{sender_ref}' not found in simulated ledger.")
            eligible = False
        if not receiver and not is_withdrawal:
            findings.append(f"Receiver account '{receiver_ref}' not found in simulated ledger.")
            eligible = False

        if sender and receiver and sender_ref == receiver_ref and not (is_deposit or is_withdrawal):
            findings.append("Sender and receiver account references must differ for transfers.")
            eligible = False

        sender_balance = float(sender["available_balance"]) if sender else 0.0
        balance_sufficient = False

        if sender:
            if sender["status"] != "active":
                findings.append(f"Sender account status is '{sender['status']}' (must be 'active').")
                eligible = False
            if not sender.get("kyc_verified", False):
                findings.append("Sender account KYC verification is incomplete.")
                eligible = False
            if sender["currency"].upper() != currency.upper():
                findings.append(
                    f"Currency mismatch: sender account uses {sender['currency']}, transaction uses {currency.upper()}."
                )
                eligible = False

            if is_deposit:
                balance_sufficient = True
            else:
                balance_sufficient = sender_balance >= amount
                if not balance_sufficient:
                    findings.append(
                        f"Insufficient balance: available {sender_balance:.2f} {sender['currency']} < requested {amount:.2f} {currency.upper()}."
                    )
                    eligible = False
                daily_limit = float(sender.get("daily_limit") or 0)
                if daily_limit > 0 and amount > daily_limit:
                    findings.append(
                        f"Transaction amount {amount:.2f} exceeds sender daily limit of {daily_limit:.2f}."
                    )
                    eligible = False

        if receiver:
            if receiver["status"] in ("frozen", "closed"):
                findings.append(f"Receiver account status is '{receiver['status']}' and cannot accept funds.")
                eligible = False
            elif receiver["status"] == "under_review":
                findings.append("Receiver account is flagged 'under_review'; requires manual review.")
            if receiver["currency"].upper() != currency.upper():
                findings.append(
                    f"Currency mismatch: receiver account uses {receiver['currency']}, transaction uses {currency.upper()}."
                )
                eligible = False

        if eligible and not findings:
            findings.append("Sender and receiver accounts verified active with sufficient balance and limits.")

        return {
            "sender_account_ref": sender_ref,
            "receiver_account_ref": receiver_ref,
            "sender_found": sender is not None,
            "receiver_found": receiver is not None,
            "sender_status": sender["status"] if sender else "not_found",
            "receiver_status": receiver["status"] if receiver else "not_found",
            "sender_kyc_verified": bool(sender.get("kyc_verified")) if sender else False,
            "receiver_kyc_verified": bool(receiver.get("kyc_verified")) if receiver else False,
            "sender_risk_tier": sender.get("risk_tier", "unknown") if sender else "unknown",
            "receiver_risk_tier": receiver.get("risk_tier", "unknown") if receiver else "unknown",
            "available_balance": sender_balance,
            "transaction_amount": float(amount),
            "currency": currency.upper(),
            "balance_sufficient": balance_sufficient,
            "eligibility_status": "eligible" if eligible else "ineligible",
            "validation_findings": findings,
        }


def get_account_service() -> AccountService:
    return AccountService()
