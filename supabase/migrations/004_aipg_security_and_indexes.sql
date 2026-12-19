-- Move SECURITY DEFINER helpers out of exposed public schema and add covering FK indexes

CREATE SCHEMA IF NOT EXISTS aipg_private;
REVOKE ALL ON SCHEMA aipg_private FROM PUBLIC, anon;
GRANT USAGE ON SCHEMA aipg_private TO authenticated;

CREATE OR REPLACE FUNCTION aipg_private.handle_new_aipg_user()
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

REVOKE ALL ON FUNCTION aipg_private.handle_new_aipg_user() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS on_auth_user_created_aipg ON auth.users;
CREATE TRIGGER on_auth_user_created_aipg
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION aipg_private.handle_new_aipg_user();

CREATE OR REPLACE FUNCTION aipg_private.current_user_role()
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

REVOKE ALL ON FUNCTION aipg_private.current_user_role() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION aipg_private.current_user_role() TO authenticated;

-- Update RLS policies to reference aipg_private.current_user_role()
DROP POLICY IF EXISTS "aipg_profiles_select" ON public.aipg_profiles;
CREATE POLICY "aipg_profiles_select" ON public.aipg_profiles
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = id OR aipg_private.current_user_role() = 'admin');

DROP POLICY IF EXISTS "aipg_profiles_update_admin" ON public.aipg_profiles;
CREATE POLICY "aipg_profiles_update_admin" ON public.aipg_profiles
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() = 'admin')
    WITH CHECK (aipg_private.current_user_role() = 'admin');

DROP POLICY IF EXISTS "aipg_accounts_insert" ON public.simulated_accounts;
CREATE POLICY "aipg_accounts_insert" ON public.simulated_accounts
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_accounts_update" ON public.simulated_accounts;
CREATE POLICY "aipg_accounts_update" ON public.simulated_accounts
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_transactions_insert" ON public.transactions;
CREATE POLICY "aipg_transactions_insert" ON public.transactions
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_transactions_update" ON public.transactions;
CREATE POLICY "aipg_transactions_update" ON public.transactions
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_protocols_insert" ON public.protocols;
CREATE POLICY "aipg_protocols_insert" ON public.protocols
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_protocols_update" ON public.protocols;
CREATE POLICY "aipg_protocols_update" ON public.protocols
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_protocol_versions_insert" ON public.protocol_versions;
CREATE POLICY "aipg_protocol_versions_insert" ON public.protocol_versions
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agents_insert" ON public.agents;
CREATE POLICY "aipg_agents_insert" ON public.agents
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() = 'admin');

DROP POLICY IF EXISTS "aipg_agents_update" ON public.agents;
CREATE POLICY "aipg_agents_update" ON public.agents
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_tasks_insert" ON public.agent_tasks;
CREATE POLICY "aipg_agent_tasks_insert" ON public.agent_tasks
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_tasks_update" ON public.agent_tasks;
CREATE POLICY "aipg_agent_tasks_update" ON public.agent_tasks
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_executions_insert" ON public.agent_executions;
CREATE POLICY "aipg_agent_executions_insert" ON public.agent_executions
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_executions_update" ON public.agent_executions;
CREATE POLICY "aipg_agent_executions_update" ON public.agent_executions
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_messages_insert" ON public.agent_messages;
CREATE POLICY "aipg_agent_messages_insert" ON public.agent_messages
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_messages_update" ON public.agent_messages;
CREATE POLICY "aipg_agent_messages_update" ON public.agent_messages
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_agent_responses_insert" ON public.agent_responses;
CREATE POLICY "aipg_agent_responses_insert" ON public.agent_responses
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_decision_policies_update" ON public.decision_policies;
CREATE POLICY "aipg_decision_policies_update" ON public.decision_policies
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() = 'admin')
    WITH CHECK (aipg_private.current_user_role() = 'admin');

DROP POLICY IF EXISTS "aipg_transaction_decisions_insert" ON public.transaction_decisions;
CREATE POLICY "aipg_transaction_decisions_insert" ON public.transaction_decisions
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_transaction_decisions_update" ON public.transaction_decisions;
CREATE POLICY "aipg_transaction_decisions_update" ON public.transaction_decisions
    FOR UPDATE TO authenticated
    USING (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'))
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

DROP POLICY IF EXISTS "aipg_compliance_findings_insert" ON public.compliance_findings;
CREATE POLICY "aipg_compliance_findings_insert" ON public.compliance_findings
    FOR INSERT TO authenticated
    WITH CHECK (aipg_private.current_user_role() IN ('admin', 'operator', 'analyst'));

-- Drop the exposed public SECURITY DEFINER functions now that policies use aipg_private
DROP FUNCTION IF EXISTS public.handle_new_aipg_user();
DROP FUNCTION IF EXISTS public.aipg_current_user_role();

-- Covering FK indexes for AIPG tables
CREATE INDEX IF NOT EXISTS idx_agent_executions_protocol_id ON public.agent_executions(protocol_id);
CREATE INDEX IF NOT EXISTS idx_agent_executions_task_id ON public.agent_executions(task_id);
CREATE INDEX IF NOT EXISTS idx_agent_executions_triggered_by ON public.agent_executions(triggered_by);
CREATE INDEX IF NOT EXISTS idx_agent_messages_task_id ON public.agent_messages(task_id);
CREATE INDEX IF NOT EXISTS idx_agent_responses_agent_id ON public.agent_responses(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_responses_message_id ON public.agent_responses(message_id);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_protocol_id ON public.agent_tasks(protocol_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_id ON public.audit_logs(actor_id);
CREATE INDEX IF NOT EXISTS idx_compliance_findings_execution_id ON public.compliance_findings(execution_id);
CREATE INDEX IF NOT EXISTS idx_decision_policies_updated_by ON public.decision_policies(updated_by);
CREATE INDEX IF NOT EXISTS idx_protocol_versions_created_by ON public.protocol_versions(created_by);
CREATE INDEX IF NOT EXISTS idx_protocols_created_by ON public.protocols(created_by);
CREATE INDEX IF NOT EXISTS idx_simulated_accounts_created_by ON public.simulated_accounts(created_by);
CREATE INDEX IF NOT EXISTS idx_transaction_decisions_protocol_id ON public.transaction_decisions(protocol_id);
CREATE INDEX IF NOT EXISTS idx_transaction_decisions_reviewed_by ON public.transaction_decisions(reviewed_by);
