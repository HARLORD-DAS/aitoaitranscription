import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { NavTabId, OverviewData } from '../types/aipg';

export const OverviewPage: React.FC<{ onNavigate: (tab: NavTabId) => void }> = ({ onNavigate }) => {
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.get<OverviewData>('/overview');
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load overview');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <PageHeader
        title="Operational Overview"
        description="Real-time operational status across banking transactions, active A2A agents, and system health."
        actions={
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg border border-[#DCE5EF] bg-white hover:bg-[#F5F8FC] text-[#172B4D] cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      />

      {error && (
        <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">
          {error}
        </div>
      )}

      {/* Concise 6-metric operational summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4 mb-6">
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4">
          <p className="text-xs font-medium text-[#62748A]">Total Transactions</p>
          <p className="text-2xl font-semibold text-[#172B4D] mt-1">{data?.total_transactions ?? '—'}</p>
        </div>
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4">
          <p className="text-xs font-medium text-[#62748A]">Processed</p>
          <p className="text-2xl font-semibold text-[#16A36A] mt-1">{data?.processed_transactions ?? '—'}</p>
        </div>
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4">
          <p className="text-xs font-medium text-[#62748A]">Pending</p>
          <p className="text-2xl font-semibold text-[#1769E0] mt-1">{data?.pending_transactions ?? '—'}</p>
        </div>
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4">
          <p className="text-xs font-medium text-[#62748A]">Requires Review</p>
          <p className="text-2xl font-semibold text-[#B87B14] mt-1">{data?.requires_review_transactions ?? '—'}</p>
        </div>
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4">
          <p className="text-xs font-medium text-[#62748A]">Active Agents</p>
          <p className="text-2xl font-semibold text-[#172B4D] mt-1">
            {data ? `${data.active_agents} / ${data.total_agents}` : '—'}
          </p>
        </div>
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4">
          <p className="text-xs font-medium text-[#62748A]">System Health</p>
          <div className="mt-2">
            <StatusBadge status={data?.system_health || 'unknown'} />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Transaction Activity */}
        <section className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#DCE5EF] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#172B4D]">Recent Transaction Activity</h2>
            <button
              type="button"
              onClick={() => onNavigate('transactions')}
              className="text-xs font-medium text-[#1769E0] hover:underline cursor-pointer"
            >
              Manage Transactions
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Transaction ID</th>
                  <th className="px-4 py-2.5 font-medium">Type</th>
                  <th className="px-4 py-2.5 font-medium">Amount</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE5EF]">
                {(data?.recent_transactions || []).length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-[#62748A]">
                      No transactions recorded yet. Create one in Transactions.
                    </td>
                  </tr>
                ) : (
                  data?.recent_transactions.map((tx) => (
                    <tr key={tx.id} className="hover:bg-[#F5F8FC]/60">
                      <td className="px-4 py-2.5 font-mono text-[#172B4D]">{tx.transaction_code}</td>
                      <td className="px-4 py-2.5 text-[#62748A]">{tx.transaction_type}</td>
                      <td className="px-4 py-2.5 font-medium text-[#172B4D]">
                        {Number(tx.amount).toLocaleString()} {tx.currency}
                      </td>
                      <td className="px-4 py-2.5">
                        <StatusBadge status={tx.status} />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* Recent Operational Events */}
        <section className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#DCE5EF] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#172B4D]">Recent System Events</h2>
            <button
              type="button"
              onClick={() => onNavigate('audit-logs')}
              className="text-xs font-medium text-[#1769E0] hover:underline cursor-pointer"
            >
              View Audit Logs
            </button>
          </div>
          <div className="divide-y divide-[#DCE5EF]">
            {(data?.recent_events || []).length === 0 ? (
              <div className="px-5 py-8 text-center text-xs text-[#62748A]">
                No operational events recorded yet.
              </div>
            ) : (
              data?.recent_events.map((ev) => (
                <div key={ev.id} className="px-5 py-3 flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={ev.severity} />
                      <span className="text-xs font-medium text-[#172B4D]">{ev.source}</span>
                    </div>
                    <p className="text-xs text-[#62748A] mt-1">{ev.message}</p>
                  </div>
                  <span className="text-[11px] text-[#62748A] whitespace-nowrap">
                    {new Date(ev.created_at).toLocaleTimeString()}
                  </span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
};
