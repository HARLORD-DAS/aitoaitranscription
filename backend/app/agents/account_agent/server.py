from app.agents.account_agent.logic import run_account_verification
from app.agents.common import create_agent_service_app
from app.communication.a2a_models import AgentCard
from app.config.settings import get_settings

settings = get_settings()

ACCOUNT_AGENT_CARD = AgentCard(
    agent_key="account-verification-agent",
    name="Account Verification Agent",
    description="Deterministic Supabase ledger verification for sender/receiver status, KYC, limits, and balance eligibility.",
    version="1.0.0",
    url=f"{settings.account_agent_url}/a2a/tasks/send",
    capabilities=["account_lookup", "balance_verification", "kyc_status_check", "eligibility_determination"],
)

app = create_agent_service_app(card=ACCOUNT_AGENT_CARD, handler=run_account_verification)
