-- AIPG RLS, Triggers, and Immutability Functions

-- Updated_at trigger helper
CREATE OR REPLACE FUNCTION public.aipg_set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_aipg_profiles_updated_at ON public.aipg_profiles;
CREATE TRIGGER trg_aipg_profiles_updated_at
    BEFORE UPDATE ON public.aipg_profiles
    FOR EACH ROW EXECUTE FUNCTION public.aipg_set_updated_at();

DROP TRIGGER IF EXISTS trg_simulated_accounts_updated_at ON public.simulated_accounts;
CREATE TRIGGER trg_simulated_accounts_updated_at
    BEFORE UPDATE ON public.simulated_accounts
    FOR EACH ROW EXECUTE FUNCTION public.aipg_set_updated_at();

DROP TRIGGER IF EXISTS trg_transactions_updated_at ON public.transactions;
CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON public.transactions
    FOR EACH ROW EXECUTE FUNCTION public.aipg_set_updated_at();

DROP TRIGGER IF EXISTS trg_protocols_updated_at ON public.protocols;
CREATE TRIGGER trg_protocols_updated_at
    BEFORE UPDATE ON public.protocols
    FOR EACH ROW EXECUTE FUNCTION public.aipg_set_updated_at();

DROP TRIGGER IF EXISTS trg_agents_updated_at ON public.agents;
CREATE TRIGGER trg_agents_updated_at
    BEFORE UPDATE ON public.agents
    FOR EACH ROW EXECUTE FUNCTION public.aipg_set_updated_at();

DROP TRIGGER IF EXISTS trg_agent_tasks_updated_at ON public.agent_tasks;
CREATE TRIGGER trg_agent_tasks_updated_at
    BEFORE UPDATE ON public.agent_tasks
    FOR EACH ROW EXECUTE FUNCTION public.aipg_set_updated_at();

-- Audit log immutability trigger
CREATE OR REPLACE FUNCTION public.aipg_prevent_audit_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    RAISE EXCEPTION 'Audit log records are immutable and cannot be modified or deleted';
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON public.audit_logs;
CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON public.audit_logs
    FOR EACH ROW EXECUTE FUNCTION public.aipg_prevent_audit_mutation();

-- Automatic AIPG profile creation on auth.users insert (preserves existing handle_new_user trigger)
CREATE OR REPLACE FUNCTION public.handle_new_aipg_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_role_id uuid;
    v_role_name text;
    v_existing_count integer;
BEGIN
    SELECT count(*) INTO v_existing_count FROM public.aipg_profiles;
    IF v_existing_count = 0 THEN
        v_role_name := 'admin';
    ELSE
        v_role_name := 'operator';
    END IF;

    SELECT id INTO v_role_id FROM public.roles WHERE name = v_role_name LIMIT 1;

    INSERT INTO public.aipg_profiles (id, email, full_name, role_id, role_name)
    VALUES (
        NEW.id,
        COALESCE(NEW.email, ''),
        COALESCE(NEW.raw_user_meta_data ->> 'full_name', ''),
        v_role_id,
        v_role_name
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created_aipg ON auth.users;
CREATE TRIGGER on_auth_user_created_aipg
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_aipg_user();

-- Role helper (uses aipg_profiles, never raw_user_meta_data)
CREATE OR REPLACE FUNCTION public.aipg_current_user_role()
RETURNS text
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT COALESCE(
        (SELECT role_name FROM public.aipg_profiles WHERE id = (SELECT auth.uid())),
        'viewer'
    );
$$;

-- Enable RLS on all AIPG tables
ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aipg_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.simulated_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.protocols ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.protocol_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.decision_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transaction_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.compliance_findings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.system_events ENABLE ROW LEVEL SECURITY;

-- Policies: authenticated users with active AIPG profiles can operate according to role
-- Roles: readable by authenticated
CREATE POLICY "aipg_roles_select" ON public.roles
    FOR SELECT TO authenticated USING (true);

-- Profiles: read own or admin reads all; update own (cannot escalate role_name/role_id unless admin)
CREATE POLICY "aipg_profiles_select" ON public.aipg_profiles
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = id OR public.aipg_current_user_role() = 'admin');

CREATE POLICY "aipg_profiles_insert_own" ON public.aipg_profiles
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) = id);

CREATE POLICY "aipg_profiles_update_admin" ON public.aipg_profiles
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() = 'admin')
    WITH CHECK (public.aipg_current_user_role() = 'admin');

-- Simulated accounts: authenticated read; admin/operator/analyst insert/update
CREATE POLICY "aipg_accounts_select" ON public.simulated_accounts
    FOR SELECT TO authenticated USING (true);

CREATE POLICY "aipg_accounts_insert" ON public.simulated_accounts
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_accounts_update" ON public.simulated_accounts
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Transactions
CREATE POLICY "aipg_transactions_select" ON public.transactions
    FOR SELECT TO authenticated USING (true);

CREATE POLICY "aipg_transactions_insert" ON public.transactions
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_transactions_update" ON public.transactions
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Protocols & versions
CREATE POLICY "aipg_protocols_select" ON public.protocols
    FOR SELECT TO authenticated USING (true);

CREATE POLICY "aipg_protocols_insert" ON public.protocols
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_protocols_update" ON public.protocols
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_protocol_versions_select" ON public.protocol_versions
    FOR SELECT TO authenticated USING (true);

CREATE POLICY "aipg_protocol_versions_insert" ON public.protocol_versions
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Agents Registry (admin can modify config/register; others read; operators can trigger health updates via backend)
CREATE POLICY "aipg_agents_select" ON public.agents
    FOR SELECT TO authenticated USING (true);

CREATE POLICY "aipg_agents_insert" ON public.agents
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() = 'admin');

CREATE POLICY "aipg_agents_update" ON public.agents
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Agent Tasks, Executions, Messages, Responses
CREATE POLICY "aipg_agent_tasks_select" ON public.agent_tasks
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_agent_tasks_insert" ON public.agent_tasks
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));
CREATE POLICY "aipg_agent_tasks_update" ON public.agent_tasks
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_agent_executions_select" ON public.agent_executions
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_agent_executions_insert" ON public.agent_executions
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));
CREATE POLICY "aipg_agent_executions_update" ON public.agent_executions
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_agent_messages_select" ON public.agent_messages
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_agent_messages_insert" ON public.agent_messages
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));
CREATE POLICY "aipg_agent_messages_update" ON public.agent_messages
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

CREATE POLICY "aipg_agent_responses_select" ON public.agent_responses
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_agent_responses_insert" ON public.agent_responses
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Decision policies & transaction decisions
CREATE POLICY "aipg_decision_policies_select" ON public.decision_policies
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_decision_policies_update" ON public.decision_policies
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() = 'admin')
    WITH CHECK (public.aipg_current_user_role() = 'admin');

CREATE POLICY "aipg_transaction_decisions_select" ON public.transaction_decisions
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_transaction_decisions_insert" ON public.transaction_decisions
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));
CREATE POLICY "aipg_transaction_decisions_update" ON public.transaction_decisions
    FOR UPDATE TO authenticated
    USING (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Compliance findings
CREATE POLICY "aipg_compliance_findings_select" ON public.compliance_findings
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_compliance_findings_insert" ON public.compliance_findings
    FOR INSERT TO authenticated
    WITH CHECK (public.aipg_current_user_role() IN ('admin', 'operator', 'analyst'));

-- Audit logs: SELECT and INSERT only (immutable)
CREATE POLICY "aipg_audit_logs_select" ON public.audit_logs
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_audit_logs_insert" ON public.audit_logs
    FOR INSERT TO authenticated WITH CHECK ((SELECT auth.uid()) IS NOT NULL);

-- System events
CREATE POLICY "aipg_system_events_select" ON public.system_events
    FOR SELECT TO authenticated USING (true);
CREATE POLICY "aipg_system_events_insert" ON public.system_events
    FOR INSERT TO authenticated WITH CHECK ((SELECT auth.uid()) IS NOT NULL);
