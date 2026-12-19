from datetime import datetime, timezone
import uuid
from fastapi.testclient import TestClient
import pytest

from app.agents.account_agent.server import app as account_app
from app.agents.compliance_agent.server import app as compliance_app
from app.agents.fraud_agent.server import app as fraud_app
from app.agents.risk_agent.server import app as risk_app
from app.communication.a2a_models import A2ATaskRequest
from app.communication.security import sign_a2a_message
from app.config.settings import get_settings
from app.decision_engine.engine import DecisionEngine
from app.main import app as gateway_app
from app.protocol.generator import ProtocolService
from app.protocol.validator import validate_protocol_payload
from app.services.account_service import AccountService


class FakeAudit:
    async def record(self, **kwargs):
        return kwargs

    async def record_system_event(self, **kwargs):
        return kwargs


class FakeSupabaseForDecision:
    def __init__(self, responses, policy=None):
        self.responses = responses
        self.policy = policy or {
            "policy_name": "Test Policy",
            "version": "1.0",
            "max_auto_proceed_fraud_score": 35.0,
            "max_auto_proceed_risk_score": 45.0,
            "reject_fraud_score_threshold": 80.0,
            "reject_risk_score_threshold": 85.0,
            "high_value_review_threshold": 500000.0,
            "require_all_four_agents": True,
        }
        self.updated_tx = None

    async def select_one(self, table, **kwargs):
        if table == "decision_policies":
            return self.policy
        return None

    async def select(self, table, **kwargs):
        if table == "agent_responses":
            return self.responses, len(self.responses)
        return [], 0

    async def insert(self, table, payload, **kwargs):
        return [{"id": str(uuid.uuid4()), **payload}]

    async def update(self, table, filters, payload, **kwargs):
        if table == "transactions":
            self.updated_tx = payload
        return [payload]


class FakeSupabaseForAccounts:
    def __init__(self, accounts):
        self.accounts = accounts

    async def select_one(self, table, filters=None, **kwargs):
        ref = (filters or {}).get("account_ref", "").replace("eq.", "")
        return self.accounts.get(ref)


def _build_a2a_task(receiver: str, amount: float = 45000.0, tx_type: str = "NEFT", desc: str = "Vendor invoice settlement"):
    settings = get_settings()
    ts = datetime.now(timezone.utc).isoformat()
    msg_id = f"MSG-{uuid.uuid4().hex[:8]}"
    corr_id = f"CORR-{uuid.uuid4().hex[:8]}"
    req = A2ATaskRequest(
        protocol_id="PRT-TEST-001",
        message_id=msg_id,
        transaction_id="TXN-TEST-001",
        task_id=f"TSK-{uuid.uuid4().hex[:8]}",
        correlation_id=corr_id,
        sender_agent="aipg-orchestrator",
        receiver_agent=receiver,
        timestamp=ts,
        idempotency_key=f"IDEMP-{uuid.uuid4().hex[:10]}",
        payload={
            "transaction": {
                "sender_account_ref": "ACC-CORP-1001",
                "receiver_account_ref": "ACC-CORP-1002",
                "amount": amount,
                "currency": "INR",
                "transaction_type": tx_type,
                "transaction_timestamp": ts,
                "description": desc,
            }
        },
        response_requirements={"expected_format": "application/json"},
    )
    token = sign_a2a_message(settings.a2a_shared_secret, ts, msg_id, corr_id)
    return req.model_dump(), {"X-AIPG-Agent-Token": token}


def test_protocol_validation_and_nl_builder():
    svc = ProtocolService()
    parsed = svc._parse_nl_deterministically("Send 125000 INR via RTGS from ACC-CORP-1001 to ACC-CORP-1002")
    assert parsed["amount"] == 125000.0
    assert parsed["currency"] == "INR"
    assert parsed["transaction_type"] == "RTGS"
    assert parsed["sender_account_ref"] == "ACC-CORP-1001"
    assert parsed["receiver_account_ref"] == "ACC-CORP-1002"

    env = svc._build_envelope(
        protocol_code="PRT-TEST-001",
        tx_data=parsed,
        target_agents=["fraud-detection-agent", "risk-assessment-agent", "account-verification-agent", "compliance-agent"],
        template_name="high_value_rtgs_settlement",
        generation_mode="deterministic_nl_parser",
    )
    ok, errs = validate_protocol_payload(env)
    assert ok is True
    assert errs == []

    bad = {**env, "payload": {"transaction": {"amount": -10}}}
    ok2, errs2 = validate_protocol_payload(bad)
    assert ok2 is False
    assert len(errs2) >= 2


def test_agent_cards_and_hmac_security():
    for client_app, key in [
        (fraud_app, "fraud-detection-agent"),
        (risk_app, "risk-assessment-agent"),
        (account_app, "account-verification-agent"),
        (compliance_app, "compliance-agent"),
    ]:
        client = TestClient(client_app)
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["agent_key"] == key

        card = client.get("/.well-known/agent.json")
        assert card.status_code == 200
        assert card.json()["agent_key"] == key

        body, _ = _build_a2a_task(key)
        unauth = client.post("/a2a/tasks/send", json=body)
        assert unauth.status_code == 401


def test_fraud_risk_compliance_agent_execution():
    f_client = TestClient(fraud_app)
    body, headers = _build_a2a_task(
        "fraud-detection-agent",
        amount=1_500_000.0,
        tx_type="RTGS",
        desc="Urgent offshore crypto settlement",
    )
    f_resp = f_client.post("/a2a/tasks/send", json=body, headers=headers)
    assert f_resp.status_code == 200
    f_data = f_resp.json()
    assert f_data["status"] == "completed"
    assert f_data["output"]["risk_score"] >= 50
    assert len(f_data["output"]["suspicious_indicators"]) >= 2

    # Idempotency replay returns identical assessment id
    f_replay = f_client.post("/a2a/tasks/send", json=body, headers=headers)
    assert f_replay.json()["output"]["fraud_assessment_id"] == f_data["output"]["fraud_assessment_id"]

    c_client = TestClient(compliance_app)
    c_body, c_headers = _build_a2a_task("compliance-agent", amount=150_000.0, tx_type="UPI", desc="UPI test")
    c_resp = c_client.post("/a2a/tasks/send", json=c_body, headers=c_headers)
    assert c_resp.status_code == 200
    assert c_resp.json()["output"]["compliance_status"] == "non_compliant"

    r_client = TestClient(risk_app)
    r_body, r_headers = _build_a2a_task("risk-assessment-agent", amount=750_000.0, tx_type="RTGS")
    r_resp = r_client.post("/a2a/tasks/send", json=r_body, headers=r_headers)
    assert r_resp.status_code == 200
    assert r_resp.json()["output"]["risk_category"] in ("medium", "high", "critical")


@pytest.mark.asyncio
async def test_deterministic_account_verification_rules():
    fake_db = FakeSupabaseForAccounts({
        "ACC-1": {"account_ref": "ACC-1", "status": "active", "kyc_verified": True, "currency": "INR", "available_balance": 100000.0, "daily_limit": 50000.0, "risk_tier": "low"},
        "ACC-2": {"account_ref": "ACC-2", "status": "active", "kyc_verified": True, "currency": "INR", "available_balance": 50000.0, "daily_limit": 50000.0, "risk_tier": "low"},
        "ACC-FRZ": {"account_ref": "ACC-FRZ", "status": "frozen", "kyc_verified": False, "currency": "INR", "available_balance": 500000.0, "daily_limit": 500000.0, "risk_tier": "high"},
    })
    svc = AccountService(db=fake_db, audit=FakeAudit())

    ok_res = await svc.verify_deterministic_eligibility(
        sender_ref="ACC-1", receiver_ref="ACC-2", amount=25000.0, currency="INR", transaction_type="NEFT"
    )
    assert ok_res["eligibility_status"] == "eligible"
    assert ok_res["balance_sufficient"] is True

    over_limit = await svc.verify_deterministic_eligibility(
        sender_ref="ACC-1", receiver_ref="ACC-2", amount=75000.0, currency="INR", transaction_type="NEFT"
    )
    assert over_limit["eligibility_status"] == "ineligible"

    frozen = await svc.verify_deterministic_eligibility(
        sender_ref="ACC-1", receiver_ref="ACC-FRZ", amount=10000.0, currency="INR", transaction_type="NEFT"
    )
    assert frozen["eligibility_status"] == "ineligible"


@pytest.mark.asyncio
async def test_decision_engine_rules():
    tx = {"id": "tx-1", "transaction_code": "TXN-1", "amount": 50000.0}

    # Case 1: All 4 valid within thresholds -> eligible_to_proceed
    db_ok = FakeSupabaseForDecision([
        {"agent_key": "fraud-detection-agent", "schema_valid": True, "structured_output": {"risk_score": 12}},
        {"agent_key": "risk-assessment-agent", "schema_valid": True, "structured_output": {"risk_score": 20}},
        {"agent_key": "account-verification-agent", "schema_valid": True, "structured_output": {"eligibility_status": "eligible"}},
        {"agent_key": "compliance-agent", "schema_valid": True, "structured_output": {"compliance_status": "compliant"}},
    ])
    eng_ok = DecisionEngine(db=db_ok, audit=FakeAudit())
    dec_ok = await eng_ok.evaluate_transaction(
        transaction=tx, protocol_id="p-1", correlation_id="c-1",
        user_id="u-1", user_email="op@aipg.test", user_role="operator", access_token="tok"
    )
    assert dec_ok["decision"] == "eligible_to_proceed"
    assert db_ok.updated_tx["status"] == "processed"

    # Case 2: Missing agent -> requires_manual_review
    db_miss = FakeSupabaseForDecision([
        {"agent_key": "fraud-detection-agent", "schema_valid": True, "structured_output": {"risk_score": 10}},
        {"agent_key": "account-verification-agent", "schema_valid": True, "structured_output": {"eligibility_status": "eligible"}},
    ])
    eng_miss = DecisionEngine(db=db_miss, audit=FakeAudit())
    dec_miss = await eng_miss.evaluate_transaction(
        transaction=tx, protocol_id="p-1", correlation_id="c-2",
        user_id="u-1", user_email="op@aipg.test", user_role="operator", access_token="tok"
    )
    assert dec_miss["decision"] == "requires_manual_review"
    assert len(dec_miss["missing_agents"]) == 2

    # Case 3: Ineligible account -> rejected + conflict detected if risk low
    db_rej = FakeSupabaseForDecision([
        {"agent_key": "fraud-detection-agent", "schema_valid": True, "structured_output": {"risk_score": 10}},
        {"agent_key": "risk-assessment-agent", "schema_valid": True, "structured_output": {"risk_score": 15}},
        {"agent_key": "account-verification-agent", "schema_valid": True, "structured_output": {"eligibility_status": "ineligible", "validation_findings": ["Insufficient balance"]}},
        {"agent_key": "compliance-agent", "schema_valid": True, "structured_output": {"compliance_status": "compliant"}},
    ])
    eng_rej = DecisionEngine(db=db_rej, audit=FakeAudit())
    dec_rej = await eng_rej.evaluate_transaction(
        transaction=tx, protocol_id="p-1", correlation_id="c-3",
        user_id="u-1", user_email="op@aipg.test", user_role="operator", access_token="tok"
    )
    assert dec_rej["decision"] == "rejected"
    assert len(dec_rej["conflicting_findings"]) == 1


def test_gateway_requires_auth_on_protected_routes():
    client = TestClient(gateway_app)
    resp = client.get("/api/v1/transactions")
    assert resp.status_code == 401
