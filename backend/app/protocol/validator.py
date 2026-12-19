from typing import Any, Dict, List, Tuple

REQUIRED_TOP_LEVEL_FIELDS = [
    "protocol_id",
    "message_id",
    "transaction_id",
    "task_id",
    "sender_agent",
    "receiver_agent",
    "message_type",
    "timestamp",
    "correlation_id",
    "payload",
    "response_requirements",
    "execution_status",
]


def validate_protocol_payload(protocol_json: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate an AIPG A2A protocol payload against required structural and financial rules."""
    errors: List[str] = []

    if not isinstance(protocol_json, dict):
        return False, ["Protocol payload must be a JSON object."]

    for field in REQUIRED_TOP_LEVEL_FIELDS:
        if field not in protocol_json or protocol_json[field] in (None, ""):
            errors.append(f"Missing required field '{field}'.")

    payload = protocol_json.get("payload")
    if isinstance(payload, dict):
        tx_data = payload.get("transaction")
        if not isinstance(tx_data, dict):
            errors.append("payload.transaction object is required.")
        else:
            for tf in ("sender_account_ref", "receiver_account_ref", "amount", "currency", "transaction_type"):
                if tf not in tx_data or tx_data[tf] in (None, ""):
                    errors.append(f"payload.transaction.{tf} is required.")
            amount = tx_data.get("amount")
            if amount is not None:
                try:
                    if float(amount) <= 0:
                        errors.append("payload.transaction.amount must be greater than zero.")
                except (TypeError, ValueError):
                    errors.append("payload.transaction.amount must be numeric.")
            currency = tx_data.get("currency")
            if isinstance(currency, str) and len(currency.strip()) != 3:
                errors.append("payload.transaction.currency must be a 3-letter ISO currency code.")

        iso_block = payload.get("iso20022_inspired")
        if not isinstance(iso_block, dict):
            errors.append("payload.iso20022_inspired structure is required.")
        else:
            if "GrpHdr" not in iso_block or "CdtTrfTxInf" not in iso_block:
                errors.append("payload.iso20022_inspired must include 'GrpHdr' and 'CdtTrfTxInf'.")
    elif "payload" in protocol_json:
        errors.append("Field 'payload' must be a JSON object.")

    resp_req = protocol_json.get("response_requirements")
    if isinstance(resp_req, dict):
        if "expected_format" not in resp_req:
            errors.append("response_requirements.expected_format is required.")
        if "target_agents" not in resp_req or not isinstance(resp_req.get("target_agents"), list) or not resp_req.get("target_agents"):
            errors.append("response_requirements.target_agents must be a non-empty list of agent keys.")
    elif "response_requirements" in protocol_json:
        errors.append("Field 'response_requirements' must be a JSON object.")

    return len(errors) == 0, errors
