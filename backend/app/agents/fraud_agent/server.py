from app.agents.common import create_agent_service_app
from app.agents.fraud_agent.logic import run_fraud_detection
from app.communication.a2a_models import AgentCard
from app.config.settings import get_settings

settings = get_settings()

FRAUD_AGENT_CARD = AgentCard(
    agent_key="fraud-detection-agent",
    name="Fraud Detection Agent",
    description="Analyses transaction patterns, velocity indicators, behavioral anomalies, and calculates scored fraud assessments.",
    version="1.0.0",
    url=f"{settings.fraud_agent_url}/a2a/tasks/send",
    capabilities=["pattern_analysis", "velocity_check", "anomaly_scoring", "evidence_generation"],
)

app = create_agent_service_app(card=FRAUD_AGENT_CARD, handler=run_fraud_detection)
