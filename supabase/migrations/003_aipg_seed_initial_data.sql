-- AIPG Initial Reference Data: Roles, Agents Registry, Simulated Accounts, Default Decision Policy

INSERT INTO public.roles (name, description, permissions) VALUES
    ('admin', 'Platform Administrator with full agent, policy, ledger, and user governance permissions', '["transactions:*","protocols:*","agents:*","decisions:*","reports:export","audit:read","settings:*"]'::jsonb),
    ('operator', 'Banking Operations Officer able to create/submit transactions, execute protocols, and trigger reviews', '["transactions:read","transactions:write","protocols:read","protocols:write","agents:execute","decisions:read","decisions:review","reports:read","audit:read"]'::jsonb),
    ('analyst', 'Risk & Fraud Analyst able to run independent agent workspaces, inspect protocols, and review flagged cases', '["transactions:read","protocols:read","protocols:write","agents:execute","decisions:read","decisions:review","reports:read","reports:export","audit:read"]'::jsonb),
    ('auditor', 'Compliance Auditor with read-only access across transactions, protocols, communications, reports, and immutable audit logs', '["transactions:read","protocols:read","agents:read","decisions:read","reports:read","reports:export","audit:read"]'::jsonb),
    ('viewer', 'Read-only observer', '["transactions:read","protocols:read","agents:read","decisions:read"]'::jsonb)
ON CONFLICT (name) DO NOTHING;

-- Backfill existing auth users into aipg_profiles if not already present
INSERT INTO public.aipg_profiles (id, email, full_name, role_id, role_name)
SELECT
    u.id,
    COALESCE(u.email, ''),
    COALESCE(u.raw_user_meta_data ->> 'full_name', 'AIPG Administrator'),
    (SELECT id FROM public.roles WHERE name = 'admin' LIMIT 1),
    'admin'
FROM auth.users u
ON CONFLICT (id) DO NOTHING;

-- Seed the four independent A2A agents
INSERT INTO public.agents (agent_key, name, description, capabilities, endpoint_url, agent_card_url, version, operational_status, is_enabled, auth_config) VALUES
    (
        'fraud-detection-agent',
        'Fraud Detection Agent',
        'Analyses transaction patterns, velocity indicators, behavioral anomalies, and produces a scored fraud risk assessment with supporting evidence.',
        '["pattern_analysis","velocity_check","anomaly_scoring","evidence_generation"]'::jsonb,
        'http://127.0.0.1:8101/a2a/tasks/send',
        'http://127.0.0.1:8101/.well-known/agent.json',
        '1.0.0',
        'unknown',
        true,
        '{"scheme":"hmac-sha256","header":"X-AIPG-Agent-Token"}'::jsonb
    ),
    (
        'risk-assessment-agent',
        'Risk Assessment Agent',
        'Evaluates holistic financial, counterparty, channel, and amount risk factors using weighted scoring methodology and mitigation recommendations.',
        '["contextual_risk","channel_risk","amount_tiering","mitigation_advisory"]'::jsonb,
        'http://127.0.0.1:8102/a2a/tasks/send',
        'http://127.0.0.1:8102/.well-known/agent.json',
        '1.0.0',
        'unknown',
        true,
        '{"scheme":"hmac-sha256","header":"X-AIPG-Agent-Token"}'::jsonb
    ),
    (
        'account-verification-agent',
        'Account Verification Agent',
        'Performs deterministic Supabase ledger verification of sender/receiver account existence, status, KYC flags, daily limits, and available balance.',
        '["account_lookup","balance_verification","kyc_status_check","eligibility_determination"]'::jsonb,
        'http://127.0.0.1:8103/a2a/tasks/send',
        'http://127.0.0.1:8103/.well-known/agent.json',
        '1.0.0',
        'unknown',
        true,
        '{"scheme":"hmac-sha256","header":"X-AIPG-Agent-Token"}'::jsonb
    ),
    (
        'compliance-agent',
        'Compliance Agent',
        'Validates mandatory transaction fields, channel rules (UPI/NEFT/RTGS/IMPS/Bank Transfer), high-value reporting thresholds, and missing field checks.',
        '["mandatory_field_check","channel_rule_validation","threshold_screening","violation_reporting"]'::jsonb,
        'http://127.0.0.1:8104/a2a/tasks/send',
        'http://127.0.0.1:8104/.well-known/agent.json',
        '1.0.0',
        'unknown',
        true,
        '{"scheme":"hmac-sha256","header":"X-AIPG-Agent-Token"}'::jsonb
    )
ON CONFLICT (agent_key) DO NOTHING;

-- Seed simulated banking ledger accounts for realistic testing
INSERT INTO public.simulated_accounts (account_ref, holder_name, account_type, bank_code, ifsc_or_bic, currency, available_balance, daily_limit, status, kyc_verified, risk_tier) VALUES
    ('ACC-CORP-1001', 'Apex Treasury Holdings Pvt Ltd', 'corporate', 'AIPG-IN-001', 'AIPG0001001', 'INR', 4850000.00, 2500000.00, 'active', true, 'low'),
    ('ACC-CORP-1002', 'Meridian Logistics & Supply Co', 'corporate', 'AIPG-IN-001', 'AIPG0001002', 'INR', 1750000.00, 1500000.00, 'active', true, 'low'),
    ('ACC-RET-2001', 'Aarav Sharma', 'savings', 'AIPG-IN-002', 'AIPG0002001', 'INR', 245000.00, 200000.00, 'active', true, 'low'),
    ('ACC-RET-2002', 'Priya Nair', 'checking', 'AIPG-IN-002', 'AIPG0002002', 'INR', 89500.00, 100000.00, 'active', true, 'low'),
    ('ACC-ESC-3001', 'National Settlement Escrow', 'settlement', 'AIPG-IN-003', 'AIPG0003001', 'INR', 12500000.00, 10000000.00, 'active', true, 'low'),
    ('ACC-REV-4001', 'Vanguard Imports Ltd', 'corporate', 'AIPG-IN-004', 'AIPG0004001', 'INR', 620000.00, 500000.00, 'under_review', true, 'high'),
    ('ACC-FRZ-5001', 'Dormant Legacy Holdings', 'checking', 'AIPG-IN-005', 'AIPG0005001', 'INR', 15000.00, 50000.00, 'frozen', false, 'high'),
    ('ACC-USD-6001', 'Global Clearing Treasury USD', 'corporate', 'AIPG-US-001', 'AIPGUS33XXX', 'USD', 450000.00, 250000.00, 'active', true, 'low')
ON CONFLICT (account_ref) DO NOTHING;

-- Seed default Decision Engine policy
INSERT INTO public.decision_policies (policy_name, version, is_active, max_auto_proceed_fraud_score, max_auto_proceed_risk_score, reject_fraud_score_threshold, reject_risk_score_threshold, high_value_review_threshold, require_all_four_agents)
VALUES ('Enterprise Default Policy', '1.0', true, 35.0, 45.0, 80.0, 85.0, 500000.00, true)
ON CONFLICT (policy_name) DO NOTHING;
