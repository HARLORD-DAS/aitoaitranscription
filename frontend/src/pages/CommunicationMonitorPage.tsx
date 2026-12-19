import React, { useCallback, useEffect, useState } from 'react';
import { Eye, RefreshCw, RotateCcw, Search } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { JsonViewer } from '../components/ui/JsonViewer';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { AgentMessageRecord, TransactionRecord } from '../types/aipg';

export const CommunicationMonitorPage: React.FC = () => {
  const [messages, setMessages] = useState<AgentMessageRecord[]>([]);
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [txFilter, setTxFilter] = useState('');
  const [agentFilter, setAgentFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [selectedMsg, setSelectedMsg] = useState<AgentMessageRecord | null>(null);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const params = new URLSearchParams();
      if (txFilter) params.set('transaction_id', txFilter);
      if (agentFilter) params.set('agent', agentFilter);
      if (statusFilter) params.set('delivery_status', statusFilter);
      if (search.trim()) params.set('search', search.trim());
      const qs = params.toString() ? `?${params.toString()}` : '';

      const [mRes, txRes] = await Promise.all([
        apiClient.get<{ messages: AgentMessageRecord[] }>(`/communication/messages${qs}`),
        apiClient.get<{ transactions: TransactionRecord[] }>('/transactions'),
      ]);
      setMessages(mRes.messages);
      setTransactions(txRes.transactions);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load A2A messages');
    }
  }, [txFilter, agentFilter, statusFilter, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRetryTask = async (msg: AgentMessageRecord) => {
    if (!msg.task_id) return;
    setRetryingId(msg.task_id);
    setError(null);
    setNotice(null);
    try {
      await apiClient.post(`/communication/tasks/${msg.task_id}/retry`);
      setNotice(`Retried A2A task for message ${msg.message_code}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed');
    } finally {
      setRetryingId(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="A2A Communication Monitor"
        description="Chronological audit of real HTTP/JSON agent-to-agent messages, delivery status, latency, and schema validation."
        actions={
          <button
            type="button"
            onClick={loadData}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg border border-[#DCE5EF] bg-white hover:bg-[#F5F8FC] cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        }
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}
      {notice && <div className="mb-4 p-3 rounded-lg border border-[#16A36A]/30 bg-[#16A36A]/10 text-xs text-[#16A36A]">{notice}</div>}

      {/* Filters */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl p-4 mb-5 grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-[#62748A] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search message or correlation ID..."
            className="w-full pl-9 pr-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
          />
        </div>
        <select
          value={txFilter}
          onChange={(e) => setTxFilter(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
        >
          <option value="">All Transactions</option>
          {transactions.map((t) => (
            <option key={t.id} value={t.id}>{t.transaction_code}</option>
          ))}
        </select>
        <select
          value={agentFilter}
          onChange={(e) => setAgentFilter(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
        >
          <option value="">All Agents</option>
          <option value="aipg-orchestrator">aipg-orchestrator</option>
          <option value="fraud-detection-agent">fraud-detection-agent</option>
          <option value="risk-assessment-agent">risk-assessment-agent</option>
          <option value="account-verification-agent">account-verification-agent</option>
          <option value="compliance-agent">compliance-agent</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
        >
          <option value="">All Delivery Statuses</option>
          {['sent', 'delivered', 'acknowledged', 'failed', 'timed_out'].map((st) => (
            <option key={st} value={st}>{st.replace(/_/g, ' ')}</option>
          ))}
        </select>
      </div>

      {/* Messages Table */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
              <tr>
                <th className="px-4 py-3 font-medium">Message / Correlation</th>
                <th className="px-4 py-3 font-medium">Sender -&gt; Receiver</th>
                <th className="px-4 py-3 font-medium">Type</th>
                <th className="px-4 py-3 font-medium">Delivery</th>
                <th className="px-4 py-3 font-medium">Validation</th>
                <th className="px-4 py-3 font-medium">Latency</th>
                <th className="px-4 py-3 font-medium">Timestamp</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5EF]">
              {messages.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-[#62748A]">
                    No A2A communication events recorded yet. Submit a transaction or run an Agent Workspace.
                  </td>
                </tr>
              ) : (
                messages.map((m) => (
                  <tr key={m.id} className="hover:bg-[#F5F8FC]/60">
                    <td className="px-4 py-3">
                      <div className="font-mono font-semibold text-[#172B4D]">{m.message_code}</div>
                      <div className="font-mono text-[11px] text-[#62748A]">{m.correlation_id}</div>
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {m.sender_agent} -&gt; {m.receiver_agent}
                    </td>
                    <td className="px-4 py-3 text-[#62748A]">{m.message_type}</td>
                    <td className="px-4 py-3"><StatusBadge status={m.delivery_status} /></td>
                    <td className="px-4 py-3"><StatusBadge status={m.validation_status} /></td>
                    <td className="px-4 py-3 text-[#62748A]">
                      {m.response_time_ms !== undefined && m.response_time_ms !== null ? `${m.response_time_ms} ms` : '—'}
                    </td>
                    <td className="px-4 py-3 text-[#62748A]">{new Date(m.sent_at).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {['failed', 'timed_out'].includes(m.delivery_status) && m.task_id && (
                          <button
                            type="button"
                            disabled={retryingId === m.task_id}
                            onClick={() => handleRetryTask(m)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#E5A12B]/15 text-[#B87B14] hover:bg-[#E5A12B]/25 font-medium cursor-pointer"
                          >
                            <RotateCcw className="w-3 h-3" />
                            Retry
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setSelectedMsg(m)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#DCE5EF] hover:bg-[#F5F8FC] cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          Payloads
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal
        open={Boolean(selectedMsg)}
        onClose={() => setSelectedMsg(null)}
        title={`A2A Exchange ${selectedMsg?.message_code || ''}`}
        subtitle={selectedMsg ? `${selectedMsg.sender_agent} -> ${selectedMsg.receiver_agent} (${selectedMsg.correlation_id})` : ''}
        maxWidthClass="max-w-4xl"
      >
        {selectedMsg && (
          <div className="space-y-4">
            {selectedMsg.error_detail && (
              <div className="p-3 rounded-lg bg-[#DC4545]/10 border border-[#DC4545]/25 text-xs text-[#DC4545]">
                Error Detail: {selectedMsg.error_detail}
              </div>
            )}
            <JsonViewer data={selectedMsg.request_payload} title="Request Envelope" maxHeightClass="max-h-72" />
            <JsonViewer data={selectedMsg.response_payload || { status: 'No response payload' }} title="Response Payload" maxHeightClass="max-h-72" />
          </div>
        )}
      </Modal>
    </div>
  );
};
