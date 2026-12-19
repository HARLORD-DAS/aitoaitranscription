from app.agents.common import create_agent_service_app
from app.agents.risk_agent.logic import run_risk_assessment
from app.communication.a2a_models import AgentCard
from app.config.settings import get_settings

settings = get_settings()

RISK_AGENT_CARD = AgentCard(
    agent_key="risk-assessment-agent",
    name="Risk Assessment Agent",
    description="Evaluates holistic financial, counterparty, channel, and amount risk factors with mitigation recommendations.",
    version="1.0.0",
    url=f"{settings.risk_agent_url}/a2a/tasks/send",
    capabilities=["contextual_risk", "channel_risk", "amount_tiering", "mitigation_advisory"],
)

app = create_agent_service_app(card=RISK_AGENT_CARD, handler=run_risk_assessment)
