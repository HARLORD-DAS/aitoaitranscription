import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Search } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { JsonViewer } from '../components/ui/JsonViewer';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { AuditLogRecord } from '../types/aipg';

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLogRecord[]>([]);
  const [search, setSearch] = useState('');
  const [resultFilter, setResultFilter] = useState('');
  const [selected, setSelected] = useState<AuditLogRecord | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    setError(null);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set('search', search.trim());
      if (resultFilter) params.set('result', resultFilter);
      const qs = params.toString() ? `?${params.toString()}` : '';
      const res = await apiClient.get<{ audit_logs: AuditLogRecord[] }>(`/audit-logs${qs}`);
      setLogs(res.audit_logs);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load audit logs');
    }
  }, [search, resultFilter]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div>
      <PageHeader
        title="Immutable Audit Logs"
        description="Tamper-protected record of every transaction, protocol, agent execution, A2A exchange, and decision."
        actions={
          <button
            type="button"
            onClick={loadLogs}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg border border-[#DCE5EF] bg-white hover:bg-[#F5F8FC] cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        }
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}

      <div className="bg-white border border-[#DCE5EF] rounded-xl p-4 mb-5 grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-[#62748A] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search audit code, action, actor email..."
            className="w-full pl-9 pr-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
          />
        </div>
        <select
          value={resultFilter}
          onChange={(e) => setResultFilter(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
        >
          <option value="">All Outcomes</option>
          <option value="success">Success</option>
          <option value="warning">Warning</option>
          <option value="failure">Failure</option>
        </select>
      </div>

      <div className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
              <tr>
                <th className="px-4 py-3 font-medium">Audit ID</th>
                <th className="px-4 py-3 font-medium">Timestamp</th>
                <th className="px-4 py-3 font-medium">Actor</th>
                <th className="px-4 py-3 font-medium">Action</th>
                <th className="px-4 py-3 font-medium">Agent</th>
                <th className="px-4 py-3 font-medium">Result</th>
                <th className="px-4 py-3 font-medium text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5EF]">
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#62748A]">No audit entries recorded yet.</td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#F5F8FC]/60">
                    <td className="px-4 py-3 font-mono font-medium">{log.audit_code}</td>
                    <td className="px-4 py-3 text-[#62748A]">{new Date(log.created_at).toLocaleString()}</td>
                    <td className="px-4 py-3">
                      <div>{log.actor_email || 'system'}</div>
                      <div className="text-[11px] text-[#62748A] capitalize">{log.actor_role}</div>
                    </td>
                    <td className="px-4 py-3 font-mono text-[#172B4D]">{log.action}</td>
                    <td className="px-4 py-3 font-mono text-[#62748A]">{log.agent_key || '—'}</td>
                    <td className="px-4 py-3"><StatusBadge status={log.result} /></td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelected(log)}
                        className="px-2.5 py-1 rounded border border-[#DCE5EF] hover:bg-[#F5F8FC] cursor-pointer"
                      >
                        View JSON
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(selected)} onClose={() => setSelected(null)} title={`Audit Record ${selected?.audit_code || ''}`}>
        {selected && <JsonViewer data={selected} title="Immutable Audit Record" />}
      </Modal>
    </div>
  );
};
