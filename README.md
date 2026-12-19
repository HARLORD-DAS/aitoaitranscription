# AIPG — AI-to-AI Protocol for Intelligent Banking Transactions

AIPG (AI-to-AI Protocol Generator) is a full-stack intelligent banking transaction processing and multi-agent A2A communication platform built with **React + TypeScript + Tailwind CSS**, **Python + FastAPI**, **four independently executable A2A agent microservices**, and **Supabase (PostgreSQL + Auth + RLS)**.

## Architecture Highlights

- **Frontend (`frontend/`)**: Enterprise fintech UI (`#102A43` navy sidebar, `#F5F8FC` workspace, `#FFFFFF` cards) with 10 dedicated navigation modules:
  1. Overview
  2. Transactions (+ Simulated Ledger)
  3. Protocol Studio (NL & transaction-based generation, ISO 20022-inspired JSON, validation, versioning)
  4. AI Agent Registry (live HTTP `/health` & `/.well-known/agent.json` discovery, admin controls)
  5. Agent Workspaces (4 isolated workspaces: Fraud Detection, Risk Assessment, Account Verification, Compliance)
  6. Communication Monitor (chronological A2A logs, latency, retry failed tasks)
  7. Decision Engine (deterministic consolidation, conflict detection, manual override gate)
  8. Reports & Analytics (Recharts visualizations, CSV & PDF exports)
  9. Audit Logs (immutable append-only database trail)
  10. Settings (infrastructure status, LLM config, policy thresholds)
- **Backend Gateway (`backend/app/main.py`, port `8000`)**: Modular FastAPI REST API with Supabase JWT authentication, RBAC, Pydantic validation, protocol generation/validation, A2A orchestration, deterministic Decision Engine, reporting, and immutable audit logging.
- **Independent A2A Agent Services (`backend/app/agents/`)**:
  - `fraud-detection-agent` (`127.0.0.1:8101`)
  - `risk-assessment-agent` (`127.0.0.1:8102`) — includes real peer A2A HTTP call to Account Verification Agent
  - `account-verification-agent` (`127.0.0.1:8103`) — deterministic Supabase-backed ledger verification
  - `compliance-agent` (`127.0.0.1:8104`)
- **Database (`supabase/migrations/`)**: 16 normalized PostgreSQL tables with foreign keys, covering indexes, RLS policies, and an immutability trigger on `audit_logs`.

## Running Locally

### 1. Backend & All 4 Independent Agent Microservices
Configure `backend/.env` (set `GEMINI_API_KEY` optionally for Gemini hybrid reasoning and `SUPABASE_SERVICE_ROLE_KEY` optionally for privileged server tasks):

```powershell
cd backend
.\.venv\Scripts\python.exe run_all.py
```

### 2. Frontend
```powershell
cd frontend
npm.cmd run dev
```

### 3. Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
