import React, { useCallback, useEffect, useState } from 'react';
import { Play, RefreshCw } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { JsonViewer } from '../components/ui/JsonViewer';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { AgentExecutionRecord, AgentRecord, AgentResponseRecord, TransactionRecord } from '../types/aipg';

const WORKSPACE_TABS = [
  { key: 'fraud-detection-agent', label: 'Fraud Detection Workspace' },
  { key: 'risk-assessment-agent', label: 'Risk Assessment Workspace' },
  { key: 'account-verification-agent', label: 'Account Verification Workspace' },
  { key: 'compliance-agent', label: 'Compliance Workspace' },
];

export const AgentWorkspacesPage: React.FC = () => {
  const [activeAgentKey, setActiveAgentKey] = useState(WORKSPACE_TABS[0].key);
  const [agent, setAgent] = useState<AgentRecord | null>(null);
  const [executions, setExecutions] = useState<AgentExecutionRecord[]>([]);
  const [responses, setResponses] = useState<AgentResponseRecord[]>([]);
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [selectedTxId, setSelectedTxId] = useState('');
  const [selectedExecution, setSelectedExecution] = useState<AgentExecutionRecord | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async (agentKey: string) => {
    setError(null);
    try {
      const [wsRes, txRes] = await Promise.all([
        apiClient.get<{
          agent: AgentRecord;
          executions: AgentExecutionRecord[];
          responses: AgentResponseRecord[];
        }>(`/agents/${agentKey}/executions`),
        apiClient.get<{ transactions: TransactionRecord[] }>('/transactions'),
      ]);
      setAgent(wsRes.agent);
      setExecutions(wsRes.executions);
      setResponses(wsRes.responses);
      setTransactions(txRes.transactions);
      setSelectedExecution(wsRes.executions[0] || null);
      if (txRes.transactions.length > 0 && !selectedTxId) {
        setSelectedTxId(txRes.transactions[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load agent workspace');
    }
  }, [selectedTxId]);

  useEffect(() => {
    loadWorkspace(activeAgentKey);
  }, [activeAgentKey, loadWorkspace]);

  const handleRunAgent = async () => {
    if (!selectedTxId) {
      setError('Select a transaction first (or create one in Transactions).');
      return;
    }
    setRunning(true);
    setError(null);
    try {
      await apiClient.post(`/agents/${activeAgentKey}/execute`, { transaction_id: selectedTxId });
      await loadWorkspace(activeAgentKey);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent execution failed');
    } finally {
      setRunning(false);
    }
  };

  const activeOut = (selectedExecution?.output_payload || {}) as Record<string, unknown>;
  const matchedResponse = responses.find((r) => r.execution_id === selectedExecution?.id);

  return (
    <div>
      <PageHeader
        title="Individual Agent Workspaces"
        description="Execute, inspect, and audit each independent banking AI agent in its own dedicated workspace."
      />

      {/* Dedicated Workspace Switcher */}
      <div className="flex flex-wrap gap-2 mb-6 border-b border-[#DCE5EF] pb-3">
        {WORKSPACE_TABS.map((tab) => {
          const active = tab.key === activeAgentKey;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveAgentKey(tab.key)}
              className={`px-4 py-2 rounded-lg text-xs font-medium border transition-colors cursor-pointer ${
                active
                  ? 'bg-[#102A43] text-white border-[#102A43]'
                  : 'bg-white text-[#172B4D] border-[#DCE5EF] hover:bg-[#F5F8FC]'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}

      {/* Independent Agent Control Bar */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl p-5 mb-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-base font-semibold text-[#172B4D]">{agent?.name || activeAgentKey}</h2>
            <StatusBadge status={agent?.operational_status || 'unknown'} />
          </div>
          <p className="text-xs text-[#62748A] mt-1">{agent?.description}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={selectedTxId}
            onChange={(e) => setSelectedTxId(e.target.value)}
            className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white min-w-[240px]"
          >
            <option value="">Select transaction to analyse...</option>
            {transactions.map((t) => (
              <option key={t.id} value={t.id}>
                {t.transaction_code} · {Number(t.amount).toLocaleString()} {t.currency} ({t.transaction_type})
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={running}
            onClick={handleRunAgent}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white disabled:opacity-60 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Running A2A Task...' : 'Run Agent'}
          </button>
          <button
            type="button"
            onClick={() => loadWorkspace(activeAgentKey)}
            className="p-2 rounded-lg border border-[#DCE5EF] text-[#62748A] hover:text-[#172B4D] cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Workspace Body: Execution History List + Dedicated Output Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-[#DCE5EF] text-xs font-semibold text-[#172B4D]">
            Execution History ({executions.length})
          </div>
          <div className="divide-y divide-[#DCE5EF] max-h-[600px] overflow-y-auto">
            {executions.length === 0 ? (
              <div className="p-6 text-center text-xs text-[#62748A]">
                No executions yet for this agent. Select a transaction and click "Run Agent".
              </div>
            ) : (
              executions.map((ex) => (
                <button
                  key={ex.id}
                  type="button"
                  onClick={() => setSelectedExecution(ex)}
                  className={`w-full text-left px-4 py-3 hover:bg-[#F5F8FC] cursor-pointer ${
                    selectedExecution?.id === ex.id ? 'bg-[#EAF3FF]' : ''
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-[#172B4D]">{ex.execution_code}</span>
                    <StatusBadge status={ex.status} />
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-[#62748A] mt-1">
                    <span>{ex.duration_ms ? `${ex.duration_ms} ms` : '—'}</span>
                    <span>{new Date(ex.started_at).toLocaleString()}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="lg:col-span-8 space-y-5">
          {selectedExecution ? (
            <>
              {/* Execution Metadata & Domain-Specific Summary */}
              <div className="bg-white border border-[#DCE5EF] rounded-xl p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#DCE5EF]">
                  <div>
                    <span className="font-mono text-sm font-semibold text-[#172B4D]">{selectedExecution.execution_code}</span>
                    <span className="ml-2 text-xs text-[#62748A]">Mode: {selectedExecution.analysis_mode}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={selectedExecution.status} />
                    <span className="text-xs text-[#62748A]">{selectedExecution.duration_ms ?? 0} ms</span>
                  </div>
                </div>

                {/* Specialized Domain Highlights per Agent */}
                <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {activeAgentKey === 'fraud-detection-agent' && (
                    <>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Fraud Risk Score</p>
                        <p className="text-lg font-semibold text-[#172B4D]">{String(activeOut.risk_score ?? '—')} / 100</p>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Classification</p>
                        <div className="mt-1"><StatusBadge status={String(activeOut.risk_classification || 'unknown')} /></div>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Indicators Triggered</p>
                        <p className="text-lg font-semibold text-[#172B4D]">
                          {Array.isArray(activeOut.suspicious_indicators) ? activeOut.suspicious_indicators.length : 0}
                        </p>
                      </div>
                    </>
                  )}

                  {activeAgentKey === 'risk-assessment-agent' && (
                    <>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Risk Score</p>
                        <p className="text-lg font-semibold text-[#172B4D]">{String(activeOut.risk_score ?? '—')} / 100</p>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Risk Category</p>
                        <div className="mt-1"><StatusBadge status={String(activeOut.risk_category || 'unknown')} /></div>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Factors Evaluated</p>
                        <p className="text-lg font-semibold text-[#172B4D]">
                          {Array.isArray(activeOut.identified_factors) ? activeOut.identified_factors.length : 0}
                        </p>
                      </div>
                    </>
                  )}

                  {activeAgentKey === 'account-verification-agent' && (
                    <>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Available Balance</p>
                        <p className="text-lg font-semibold text-[#172B4D]">
                          {activeOut.available_balance !== undefined ? `${Number(activeOut.available_balance).toLocaleString()} ${activeOut.currency || ''}` : '—'}
                        </p>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Balance Check</p>
                        <div className="mt-1"><StatusBadge status={String(activeOut.balance_verification || 'unknown')} /></div>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Eligibility Status</p>
                        <div className="mt-1"><StatusBadge status={String(activeOut.eligibility_status || 'unknown')} /></div>
                      </div>
                    </>
                  )}

                  {activeAgentKey === 'compliance-agent' && (
                    <>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Compliance Status</p>
                        <div className="mt-1"><StatusBadge status={String(activeOut.compliance_status || 'unknown')} /></div>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Missing Fields</p>
                        <p className="text-lg font-semibold text-[#172B4D]">
                          {Array.isArray(activeOut.missing_fields) ? activeOut.missing_fields.length : 0}
                        </p>
                      </div>
                      <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                        <p className="text-[11px] text-[#62748A]">Violations / Flags</p>
                        <p className="text-lg font-semibold text-[#172B4D]">
                          {Array.isArray(activeOut.identified_violations) ? activeOut.identified_violations.length : 0}
                        </p>
                      </div>
                    </>
                  )}
                </div>

                {matchedResponse?.summary && (
                  <div className="mt-4 p-3 rounded-lg bg-[#EAF3FF]/60 border border-[#1769E0]/20 text-xs text-[#172B4D]">
                    <strong>Agent Explanation:</strong> {matchedResponse.summary}
                  </div>
                )}

                {selectedExecution.error_logs && selectedExecution.error_logs.length > 0 && (
                  <div className="mt-4">
                    <JsonViewer data={selectedExecution.error_logs} title="Error Logs" maxHeightClass="max-h-40" />
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                <JsonViewer data={selectedExecution.input_payload} title="Agent Input Payload" maxHeightClass="max-h-80" />
                <JsonViewer data={selectedExecution.output_payload} title="Agent Output JSON" maxHeightClass="max-h-80" />
              </div>
            </>
          ) : (
            <div className="bg-white border border-[#DCE5EF] rounded-xl p-10 text-center text-xs text-[#62748A]">
              No execution selected. Run this agent on a transaction to inspect its structured output.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
