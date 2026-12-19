from app.agents.common import create_agent_service_app
from app.agents.compliance_agent.logic import run_compliance_check
from app.communication.a2a_models import AgentCard
from app.config.settings import get_settings

settings = get_settings()

COMPLIANCE_AGENT_CARD = AgentCard(
    agent_key="compliance-agent",
    name="Compliance Agent",
    description="Validates mandatory transaction fields, payment channel rules, and high-value screening policies.",
    version="1.0.0",
    url=f"{settings.compliance_agent_url}/a2a/tasks/send",
    capabilities=["mandatory_field_check", "channel_rule_validation", "threshold_screening", "violation_reporting"],
)

app = create_agent_service_app(card=COMPLIANCE_AGENT_CARD, handler=run_compliance_check)
