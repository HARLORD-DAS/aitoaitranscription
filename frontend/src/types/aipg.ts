export type NavTabId =
  | 'overview'
  | 'transactions'
  | 'protocol-studio'
  | 'agent-registry'
  | 'agent-workspaces'
  | 'communication-monitor'
  | 'decision-engine'
  | 'reports'
  | 'audit-logs'
  | 'settings';

export type TransactionCategory =
  | 'Bank Transfer'
  | 'UPI'
  | 'NEFT'
  | 'RTGS'
  | 'IMPS'
  | 'Deposits'
  | 'Withdrawals';

export interface AuthProfile {
  id: string;
  email: string;
  full_name: string;
  role: string;
  permissions: string[];
}

export interface SimulatedAccount {
  id: string;
  account_ref: string;
  holder_name: string;
  account_type: 'checking' | 'savings' | 'corporate' | 'escrow' | 'settlement';
  bank_code: string;
  ifsc_or_bic?: string;
  currency: string;
  available_balance: number;
  daily_limit: number;
  status: 'active' | 'frozen' | 'closed' | 'under_review';
  kyc_verified: boolean;
  risk_tier: 'low' | 'medium' | 'high';
  created_at: string;
}

export interface TransactionRecord {
  id: string;
  transaction_code: string;
  idempotency_key?: string;
  sender_account_ref: string;
  receiver_account_ref: string;
  amount: number;
  currency: string;
  transaction_type: TransactionCategory;
  transaction_timestamp: string;
  description?: string;
  status: string;
  decision_outcome?: string;
  protocol_id?: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface ProtocolRecord {
  id: string;
  protocol_code: string;
  name: string;
  transaction_id?: string;
  description?: string;
  natural_language_prompt?: string;
  current_version: number;
  schema_standard: string;
  template_name?: string;
  validation_status: 'pending' | 'valid' | 'invalid';
  validation_errors: string[];
  execution_status: string;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  versions?: ProtocolVersionRecord[];
}

export interface ProtocolVersionRecord {
  id: string;
  protocol_id: string;
  version_number: number;
  payload_json: Record<string, unknown>;
  validation_status: string;
  validation_errors: string[];
  change_note?: string;
  created_at: string;
}

export interface AgentRecord {
  id: string;
  agent_key: string;
  name: string;
  description: string;
  capabilities: string[];
  endpoint_url: string;
  agent_card_url: string;
  version: string;
  operational_status: 'operational' | 'degraded' | 'offline' | 'disabled' | 'unknown';
  is_enabled: boolean;
  auth_config: Record<string, unknown>;
  avg_response_time_ms: number;
  last_health_check_at?: string;
  last_error?: string;
}

export interface AgentExecutionRecord {
  id: string;
  execution_code: string;
  task_id?: string;
  transaction_id?: string;
  protocol_id?: string;
  agent_key: string;
  correlation_id?: string;
  status: string;
  analysis_mode: string;
  duration_ms?: number;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown>;
  error_logs: unknown[];
  started_at: string;
  completed_at?: string;
}

export interface AgentResponseRecord {
  id: string;
  execution_id: string;
  message_id?: string;
  transaction_id?: string;
  agent_key: string;
  schema_valid: boolean;
  validation_errors: string[];
  risk_score?: number;
  classification?: string;
  summary?: string;
  structured_output: Record<string, unknown>;
  created_at: string;
}

export interface AgentMessageRecord {
  id: string;
  message_code: string;
  protocol_id?: string;
  transaction_id?: string;
  task_id?: string;
  correlation_id: string;
  sender_agent: string;
  receiver_agent: string;
  message_type: string;
  request_payload: Record<string, unknown>;
  response_payload?: Record<string, unknown>;
  delivery_status: string;
  validation_status: string;
  validation_errors: string[];
  response_time_ms?: number;
  error_detail?: string;
  sent_at: string;
  responded_at?: string;
}

export interface DecisionRecord {
  id: string;
  decision_code: string;
  transaction_id: string;
  protocol_id?: string;
  correlation_id?: string;
  decision: 'eligible_to_proceed' | 'requires_manual_review' | 'rejected';
  consolidated_score?: number;
  missing_agents: string[];
  conflicting_findings: string[];
  rules_evaluated: Array<{ rule: string; outcome: string }>;
  reasons: string[];
  agent_outputs_snapshot: Record<string, unknown>;
  policy_version: string;
  manual_override_status?: 'approved' | 'rejected';
  manual_override_note?: string;
  reviewed_at?: string;
  decided_at: string;
}

export interface AuditLogRecord {
  id: string;
  audit_code: string;
  actor_email?: string;
  actor_role?: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  transaction_id?: string;
  agent_key?: string;
  result: 'success' | 'failure' | 'warning';
  details: Record<string, unknown>;
  created_at: string;
}

export interface OverviewData {
  total_transactions: number;
  processed_transactions: number;
  pending_transactions: number;
  requires_review_transactions: number;
  active_agents: number;
  total_agents: number;
  system_health: string;
  database_connected: boolean;
  recent_transactions: TransactionRecord[];
  recent_events: Array<{
    id: string;
    event_type: string;
    severity: string;
    source: string;
    message: string;
    created_at: string;
  }>;
}
