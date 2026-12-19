from typing import Any, Dict, List

PROTOCOL_TEMPLATES: List[Dict[str, Any]] = [
    {
        "template_name": "standard_multi_agent_credit_transfer",
        "title": "Standard Multi-Agent Credit Transfer (ISO 20022-Inspired)",
        "description": "Dispatches a Bank Transfer / NEFT / RTGS / IMPS transaction across Fraud, Risk, Account Verification, and Compliance agents.",
        "default_agents": [
            "fraud-detection-agent",
            "risk-assessment-agent",
            "account-verification-agent",
            "compliance-agent",
        ],
        "iso_message_family": "pacs.008.001-inspired",
        "response_sla_ms": 15000,
    },
    {
        "template_name": "high_value_rtgs_settlement",
        "title": "High-Value RTGS / Corporate Treasury Verification",
        "description": "Strict multi-agent verification with mandatory compliance screening and manual review gate for large corporate transfers.",
        "default_agents": [
            "account-verification-agent",
            "compliance-agent",
            "fraud-detection-agent",
            "risk-assessment-agent",
        ],
        "iso_message_family": "pacs.009.001-inspired",
        "response_sla_ms": 20000,
    },
    {
        "template_name": "instant_upi_velocity_screen",
        "title": "Instant UPI / IMPS Velocity & Fraud Screen",
        "description": "Low-latency A2A screening prioritizing Fraud Detection, Account Balance Verification, and UPI limits.",
        "default_agents": [
            "fraud-detection-agent",
            "account-verification-agent",
            "compliance-agent",
            "risk-assessment-agent",
        ],
        "iso_message_family": "pain.001.001-inspired",
        "response_sla_ms": 10000,
    },
]
