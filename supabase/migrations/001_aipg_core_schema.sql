-- AIPG (AI-to-AI Protocol Generator) Core Schema
-- Safe additive migration: preserves all existing tables in public schema.

-- 1. Roles
CREATE TABLE IF NOT EXISTS public.roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE CHECK (name IN ('admin', 'operator', 'analyst', 'auditor', 'viewer')),
    description text NOT NULL,
    permissions jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 2. AIPG User Profiles (separate from existing Cerebra public.profiles)
CREATE TABLE IF NOT EXISTS public.aipg_profiles (
    id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email text NOT NULL,
    full_name text,
    role_id uuid REFERENCES public.roles(id) ON DELETE SET NULL,
    role_name text NOT NULL DEFAULT 'operator',
    department text NOT NULL DEFAULT 'Banking Operations',
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3. Simulated Accounts (Simulated Banking Ledger)
CREATE TABLE IF NOT EXISTS public.simulated_accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    account_ref text NOT NULL UNIQUE,
    holder_name text NOT NULL,
    account_type text NOT NULL CHECK (account_type IN ('checking', 'savings', 'corporate', 'escrow', 'settlement')),
    bank_code text NOT NULL DEFAULT 'AIPG-IN-001',
    ifsc_or_bic text,
    currency text NOT NULL DEFAULT 'INR',
    available_balance numeric(18, 2) NOT NULL CHECK (available_balance >= 0),
    daily_limit numeric(18, 2) NOT NULL DEFAULT 1000000.00 CHECK (daily_limit >= 0),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen', 'closed', 'under_review')),
    kyc_verified boolean NOT NULL DEFAULT true,
    risk_tier text NOT NULL DEFAULT 'low' CHECK (risk_tier IN ('low', 'medium', 'high')),
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 4. Transactions
CREATE TABLE IF NOT EXISTS public.transactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_code text NOT NULL UNIQUE,
    idempotency_key text UNIQUE,
    sender_account_ref text NOT NULL,
    receiver_account_ref text NOT NULL,
    amount numeric(18, 2) NOT NULL CHECK (amount > 0),
    currency text NOT NULL DEFAULT 'INR',
    transaction_type text NOT NULL CHECK (transaction_type IN ('Bank Transfer', 'UPI', 'NEFT', 'RTGS', 'IMPS', 'Deposits', 'Withdrawals')),
    transaction_timestamp timestamptz NOT NULL DEFAULT now(),
    description text,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('draft', 'pending', 'validated', 'processing', 'processed', 'requires_review', 'rejected', 'failed')),
    decision_outcome text CHECK (decision_outcome IN ('eligible_to_proceed', 'requires_manual_review', 'rejected')),
    protocol_id uuid,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 5. Protocols
CREATE TABLE IF NOT EXISTS public.protocols (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_code text NOT NULL UNIQUE,
    name text NOT NULL,
    transaction_id uuid REFERENCES public.transactions(id) ON DELETE SET NULL,
    description text,
    natural_language_prompt text,
    current_version integer NOT NULL DEFAULT 1,
    schema_standard text NOT NULL DEFAULT 'AIPG-A2A-ISO20022-Inspired-v1',
    template_name text,
    validation_status text NOT NULL DEFAULT 'pending' CHECK (validation_status IN ('pending', 'valid', 'invalid')),
    validation_errors jsonb NOT NULL DEFAULT '[]'::jsonb,
    execution_status text NOT NULL DEFAULT 'draft' CHECK (execution_status IN ('draft', 'ready', 'executing', 'completed', 'failed')),
    payload_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.transactions
    DROP CONSTRAINT IF EXISTS transactions_protocol_id_fkey;
ALTER TABLE public.transactions
    ADD CONSTRAINT transactions_protocol_id_fkey
    FOREIGN KEY (protocol_id) REFERENCES public.protocols(id) ON DELETE SET NULL;

-- 6. Protocol Versions
CREATE TABLE IF NOT EXISTS public.protocol_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_id uuid NOT NULL REFERENCES public.protocols(id) ON DELETE CASCADE,
    version_number integer NOT NULL,
    payload_json jsonb NOT NULL,
    validation_status text NOT NULL DEFAULT 'pending' CHECK (validation_status IN ('pending', 'valid', 'invalid')),
    validation_errors jsonb NOT NULL DEFAULT '[]'::jsonb,
    change_note text,
    created_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (protocol_id, version_number)
);

-- 7. Agents Registry
CREATE TABLE IF NOT EXISTS public.agents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_key text NOT NULL UNIQUE,
    name text NOT NULL,
    description text NOT NULL,
    capabilities jsonb NOT NULL DEFAULT '[]'::jsonb,
    endpoint_url text NOT NULL,
    agent_card_url text NOT NULL,
    version text NOT NULL DEFAULT '1.0.0',
    operational_status text NOT NULL DEFAULT 'unknown' CHECK (operational_status IN ('operational', 'degraded', 'offline', 'disabled', 'unknown')),
    is_enabled boolean NOT NULL DEFAULT true,
    auth_config jsonb NOT NULL DEFAULT '{}'::jsonb,
    avg_response_time_ms double precision NOT NULL DEFAULT 0,
    last_health_check_at timestamptz,
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 8. Agent Tasks
CREATE TABLE IF NOT EXISTS public.agent_tasks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    task_code text NOT NULL UNIQUE,
    transaction_id uuid REFERENCES public.transactions(id) ON DELETE CASCADE,
    protocol_id uuid REFERENCES public.protocols(id) ON DELETE SET NULL,
    agent_id uuid NOT NULL REFERENCES public.agents(id) ON DELETE CASCADE,
    agent_key text NOT NULL,
    correlation_id text NOT NULL,
    idempotency_key text UNIQUE,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'dispatched', 'running', 'completed', 'failed', 'timed_out', 'retrying')),
    attempt_count integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL DEFAULT 3,
    timeout_ms integer NOT NULL DEFAULT 15000,
    input_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_message text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 9. Agent Executions
CREATE TABLE IF NOT EXISTS public.agent_executions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_code text NOT NULL UNIQUE,
    task_id uuid REFERENCES public.agent_tasks(id) ON DELETE SET NULL,
    transaction_id uuid REFERENCES public.transactions(id) ON DELETE CASCADE,
    protocol_id uuid REFERENCES public.protocols(id) ON DELETE SET NULL,
    agent_id uuid NOT NULL REFERENCES public.agents(id) ON DELETE CASCADE,
    agent_key text NOT NULL,
    correlation_id text,
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed', 'timed_out')),
    analysis_mode text NOT NULL DEFAULT 'deterministic_rules',
    duration_ms integer,
    input_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    output_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_logs jsonb NOT NULL DEFAULT '[]'::jsonb,
    started_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    triggered_by uuid REFERENCES auth.users(id) ON DELETE SET NULL
);

-- 10. Agent Messages (A2A Communication Log)
CREATE TABLE IF NOT EXISTS public.agent_messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    message_code text NOT NULL UNIQUE,
    protocol_id uuid REFERENCES public.protocols(id) ON DELETE SET NULL,
    transaction_id uuid REFERENCES public.transactions(id) ON DELETE CASCADE,
    task_id uuid REFERENCES public.agent_tasks(id) ON DELETE SET NULL,
    correlation_id text NOT NULL,
    sender_agent text NOT NULL,
    receiver_agent text NOT NULL,
    message_type text NOT NULL,
    request_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    response_payload jsonb,
    response_requirements jsonb NOT NULL DEFAULT '{}'::jsonb,
    delivery_status text NOT NULL DEFAULT 'pending' CHECK (delivery_status IN ('pending', 'sent', 'delivered', 'acknowledged', 'failed', 'timed_out')),
    validation_status text NOT NULL DEFAULT 'pending' CHECK (validation_status IN ('pending', 'valid', 'invalid')),
    validation_errors jsonb NOT NULL DEFAULT '[]'::jsonb,
    response_time_ms integer,
    error_detail text,
    sent_at timestamptz NOT NULL DEFAULT now(),
    responded_at timestamptz
);

-- 11. Agent Responses
CREATE TABLE IF NOT EXISTS public.agent_responses (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id uuid NOT NULL REFERENCES public.agent_executions(id) ON DELETE CASCADE,
    message_id uuid REFERENCES public.agent_messages(id) ON DELETE SET NULL,
    transaction_id uuid REFERENCES public.transactions(id) ON DELETE CASCADE,
    agent_id uuid NOT NULL REFERENCES public.agents(id) ON DELETE CASCADE,
    agent_key text NOT NULL,
    schema_valid boolean NOT NULL DEFAULT false,
    validation_errors jsonb NOT NULL DEFAULT '[]'::jsonb,
    risk_score double precision,
    classification text,
    confidence double precision,
    summary text,
    structured_output jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 12. Decision Policies
CREATE TABLE IF NOT EXISTS public.decision_policies (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    policy_name text NOT NULL UNIQUE,
    version text NOT NULL DEFAULT '1.0',
    is_active boolean NOT NULL DEFAULT true,
    max_auto_proceed_fraud_score double precision NOT NULL DEFAULT 35.0,
    max_auto_proceed_risk_score double precision NOT NULL DEFAULT 45.0,
    reject_fraud_score_threshold double precision NOT NULL DEFAULT 80.0,
    reject_risk_score_threshold double precision NOT NULL DEFAULT 85.0,
    high_value_review_threshold numeric(18, 2) NOT NULL DEFAULT 500000.00,
    require_all_four_agents boolean NOT NULL DEFAULT true,
    updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 13. Transaction Decisions
CREATE TABLE IF NOT EXISTS public.transaction_decisions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    decision_code text NOT NULL UNIQUE,
    transaction_id uuid NOT NULL REFERENCES public.transactions(id) ON DELETE CASCADE,
    protocol_id uuid REFERENCES public.protocols(id) ON DELETE SET NULL,
    correlation_id text,
    decision text NOT NULL CHECK (decision IN ('eligible_to_proceed', 'requires_manual_review', 'rejected')),
    consolidated_score double precision,
    missing_agents jsonb NOT NULL DEFAULT '[]'::jsonb,
    conflicting_findings jsonb NOT NULL DEFAULT '[]'::jsonb,
    rules_evaluated jsonb NOT NULL DEFAULT '[]'::jsonb,
    reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
    agent_outputs_snapshot jsonb NOT NULL DEFAULT '{}'::jsonb,
    policy_version text NOT NULL DEFAULT '1.0',
    manual_override_status text CHECK (manual_override_status IN ('approved', 'rejected')),
    manual_override_note text,
    reviewed_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    reviewed_at timestamptz,
    decided_at timestamptz NOT NULL DEFAULT now()
);

-- 14. Compliance Findings
CREATE TABLE IF NOT EXISTS public.compliance_findings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id uuid NOT NULL REFERENCES public.transactions(id) ON DELETE CASCADE,
    execution_id uuid REFERENCES public.agent_executions(id) ON DELETE SET NULL,
    rule_code text NOT NULL,
    rule_name text NOT NULL,
    severity text NOT NULL CHECK (severity IN ('info', 'warning', 'violation', 'critical')),
    status text NOT NULL CHECK (status IN ('passed', 'flagged', 'failed')),
    missing_fields jsonb NOT NULL DEFAULT '[]'::jsonb,
    finding_detail text NOT NULL,
    requires_additional_verification boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 15. Audit Logs (Immutable append-only)
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    audit_code text NOT NULL UNIQUE,
    actor_id uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    actor_email text,
    actor_role text,
    action text NOT NULL,
    entity_type text NOT NULL,
    entity_id text,
    transaction_id uuid REFERENCES public.transactions(id) ON DELETE SET NULL,
    agent_key text,
    result text NOT NULL CHECK (result IN ('success', 'failure', 'warning')),
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    ip_address text,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 16. System Events
CREATE TABLE IF NOT EXISTS public.system_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type text NOT NULL,
    severity text NOT NULL DEFAULT 'info' CHECK (severity IN ('info', 'warning', 'error')),
    source text NOT NULL,
    message text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Indexes for query performance and foreign keys
CREATE INDEX IF NOT EXISTS idx_aipg_profiles_role_id ON public.aipg_profiles(role_id);
CREATE INDEX IF NOT EXISTS idx_simulated_accounts_ref ON public.simulated_accounts(account_ref);
CREATE INDEX IF NOT EXISTS idx_transactions_status ON public.transactions(status);
CREATE INDEX IF NOT EXISTS idx_transactions_type ON public.transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON public.transactions(transaction_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_created_by ON public.transactions(created_by);
CREATE INDEX IF NOT EXISTS idx_transactions_protocol_id ON public.transactions(protocol_id);
CREATE INDEX IF NOT EXISTS idx_protocols_tx_id ON public.protocols(transaction_id);
CREATE INDEX IF NOT EXISTS idx_protocol_versions_protocol_id ON public.protocol_versions(protocol_id);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_tx_id ON public.agent_tasks(transaction_id);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_agent_id ON public.agent_tasks(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_correlation_id ON public.agent_tasks(correlation_id);
CREATE INDEX IF NOT EXISTS idx_agent_executions_tx_id ON public.agent_executions(transaction_id);
CREATE INDEX IF NOT EXISTS idx_agent_executions_agent_id ON public.agent_executions(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_executions_started_at ON public.agent_executions(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_messages_tx_id ON public.agent_messages(transaction_id);
CREATE INDEX IF NOT EXISTS idx_agent_messages_protocol_id ON public.agent_messages(protocol_id);
CREATE INDEX IF NOT EXISTS idx_agent_messages_correlation_id ON public.agent_messages(correlation_id);
CREATE INDEX IF NOT EXISTS idx_agent_messages_sent_at ON public.agent_messages(sent_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_responses_tx_id ON public.agent_responses(transaction_id);
CREATE INDEX IF NOT EXISTS idx_agent_responses_execution_id ON public.agent_responses(execution_id);
CREATE INDEX IF NOT EXISTS idx_transaction_decisions_tx_id ON public.transaction_decisions(transaction_id);
CREATE INDEX IF NOT EXISTS idx_compliance_findings_tx_id ON public.compliance_findings(transaction_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON public.audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_tx_id ON public.audit_logs(transaction_id);
CREATE INDEX IF NOT EXISTS idx_system_events_created_at ON public.system_events(created_at DESC);
