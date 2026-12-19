# AIPG Architecture & Database Documentation

## End-to-End Workflow
1. **Customer Transaction Input**: Operator submits a transaction (`Bank Transfer`, `UPI`, `NEFT`, `RTGS`, `IMPS`, `Deposits`, `Withdrawals`) in `TransactionsPage`.
2. **Deterministic Pre-Check**: `AccountService` verifies sender/receiver existence, KYC status, daily limit, and simulated balance in `public.simulated_accounts`.
3. **Protocol Generation & Validation**: `ProtocolService` builds an A2A-compatible, ISO 20022-inspired envelope (`GrpHdr`, `CdtTrfTxInf`) and validates it via `validate_protocol_payload`, storing versions in `protocols` and `protocol_versions`.
4. **Agent Discovery & A2A Task Distribution**: `A2ACommunicationEngine` discovers enabled agents from `public.agents`, signs each task with HMAC-SHA256 (`X-AIPG-Agent-Token`), and sends HTTP/JSON requests to the independent FastAPI agent servers (`8101`–`8104`) with timeouts, retries, and idempotency keys.
5. **Agent-to-Agent Peer Communication**: `risk-assessment-agent` (`8102`) queries `account-verification-agent` (`8103`) over A2A HTTP when peer verification context is needed, logging the exchange in `agent_messages`.
6. **Response Validation & Storage**: Returned JSON outputs are schema-validated and stored in `agent_executions`, `agent_responses`, and `compliance_findings`.
7. **Deterministic Decision Engine**: `DecisionEngine` evaluates agent outputs against `decision_policies`, detects missing/conflicting outputs, and records `eligible_to_proceed`, `requires_manual_review`, or `rejected` in `transaction_decisions`.
8. **Immutable Audit Trail**: Every operation writes to `audit_logs` (protected by RLS and `trg_audit_logs_immutable` trigger preventing updates/deletes).

> **Note**: AIPG operates strictly on a simulated banking ledger and uses ISO 20022-inspired message structures. It does not process real banking payments or claim regulatory certification.
