import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';
import { PageHeader } from '../components/ui/EmptyState';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';

interface ReportsPayload {
  transactions: {
    total_count: number;
    total_volume: number;
    successful_count: number;
    failed_count: number;
    flagged_count: number;
    by_category: Array<{ name: string; count: number }>;
    by_status: Array<{ name: string; count: number }>;
    history: Array<Record<string, unknown>>;
  };
  agents: Array<{
    agent_key: string;
    name: string;
    operational_status: string;
    execution_count: number;
    successful_executions: number;
    failed_executions: number;
    avg_duration_ms: number;
  }>;
  fraud: {
    total_assessments: number;
    flagged_count: number;
    classifications: Array<{ name: string; count: number }>;
    top_indicators: Array<{ name: string; count: number }>;
  };
  protocols: {
    total_protocols: number;
    valid_protocols: number;
    invalid_protocols: number;
    total_messages: number;
    successful_messages: number;
    failed_messages: number;
    validation_errors: number;
    avg_communication_latency_ms: number;
  };
  compliance: {
    total_findings: number;
    passed_count: number;
    flagged_count: number;
    failed_count: number;
    pending_reviews: number;
  };
}

export const ReportsPage: React.FC = () => {
  const [report, setReport] = useState<ReportsPayload | null>(null);
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [agentFilter, setAgentFilter] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    setError(null);
    try {
      const params = new URLSearchParams();
      if (dateFrom) params.set('date_from', new Date(dateFrom).toISOString());
      if (dateTo) params.set('date_to', new Date(dateTo).toISOString());
      if (agentFilter) params.set('agent_key', agentFilter);
      const qs = params.toString() ? `?${params.toString()}` : '';
      const res = await apiClient.get<ReportsPayload>(`/reports${qs}`);
      setReport(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate reports');
    }
  }, [dateFrom, dateTo, agentFilter]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleExportCsv = async (section: string) => {
    try {
      const csv = await apiClient.downloadCsv(section);
      const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `aipg_${section}_report.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CSV export failed');
    }
  };

  const handleExportPdf = () => {
    if (!report) return;
    const doc = new jsPDF();
    doc.setFontSize(14);
    doc.text('AIPG Enterprise Analytics Report', 14, 16);
    doc.setFontSize(10);
    doc.text(`Generated: ${new Date().toLocaleString()}`, 14, 23);

    autoTable(doc, {
      startY: 30,
      head: [['Metric', 'Value']],
      body: [
        ['Total Transactions', String(report.transactions.total_count)],
        ['Total Volume', String(report.transactions.total_volume)],
        ['Processed Transactions', String(report.transactions.successful_count)],
        ['Flagged / Review Transactions', String(report.transactions.flagged_count)],
        ['Total A2A Messages', String(report.protocols.total_messages)],
        ['Avg Communication Latency (ms)', String(report.protocols.avg_communication_latency_ms)],
      ],
    });

    autoTable(doc, {
      head: [['Agent', 'Status', 'Executions', 'Successful', 'Failed', 'Avg Duration (ms)']],
      body: report.agents.map((a) => [
        a.name,
        a.operational_status,
        String(a.execution_count),
        String(a.successful_executions),
        String(a.failed_executions),
        String(a.avg_duration_ms),
      ]),
    });
    doc.save('aipg_analytics_report.pdf');
  };

  return (
    <div>
      <PageHeader
        title="Reports & Analytics"
        description="Dedicated analytical reporting generated from live Supabase transaction, protocol, agent, fraud, and compliance records."
        actions={
          <>
            <button
              type="button"
              onClick={() => handleExportCsv('transactions')}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg border border-[#DCE5EF] bg-white hover:bg-[#F5F8FC] cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              Export CSV
            </button>
            <button
              type="button"
              onClick={handleExportPdf}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white cursor-pointer"
            >
              <FileText className="w-3.5 h-3.5" />
              Export PDF
            </button>
          </>
        }
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}

      {/* Filter Controls */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl p-4 mb-6 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label className="block text-[11px] text-[#62748A] mb-1">Date From</label>
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="w-full px-3 py-1.5 text-xs border border-[#DCE5EF] rounded-lg" />
        </div>
        <div>
          <label className="block text-[11px] text-[#62748A] mb-1">Date To</label>
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="w-full px-3 py-1.5 text-xs border border-[#DCE5EF] rounded-lg" />
        </div>
        <div>
          <label className="block text-[11px] text-[#62748A] mb-1">Filter Agent</label>
          <select value={agentFilter} onChange={(e) => setAgentFilter(e.target.value)} className="w-full px-3 py-1.5 text-xs border border-[#DCE5EF] rounded-lg bg-white">
            <option value="">All Agents</option>
            <option value="fraud-detection-agent">Fraud Detection Agent</option>
            <option value="risk-assessment-agent">Risk Assessment Agent</option>
            <option value="account-verification-agent">Account Verification Agent</option>
            <option value="compliance-agent">Compliance Agent</option>
          </select>
        </div>
      </div>

      {report && (
        <div className="space-y-6">
          {/* A. Transaction & D. Protocol Summaries */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white border border-[#DCE5EF] rounded-xl p-5">
              <h3 className="text-sm font-semibold text-[#172B4D] mb-4">Transaction Category Distribution</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={report.transactions.by_category}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#DCE5EF" />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#62748A' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#62748A' }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#1769E0" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white border border-[#DCE5EF] rounded-xl p-5">
              <h3 className="text-sm font-semibold text-[#172B4D] mb-4">Protocol &amp; A2A Communication Metrics</h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                  <span className="text-[#62748A]">Total Protocols</span>
                  <p className="text-lg font-semibold mt-0.5">{report.protocols.total_protocols}</p>
                </div>
                <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                  <span className="text-[#62748A]">Total A2A Messages</span>
                  <p className="text-lg font-semibold mt-0.5">{report.protocols.total_messages}</p>
                </div>
                <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                  <span className="text-[#62748A]">Avg A2A Latency</span>
                  <p className="text-lg font-semibold mt-0.5">{report.protocols.avg_communication_latency_ms} ms</p>
                </div>
                <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF]">
                  <span className="text-[#62748A]">Validation / Delivery Errors</span>
                  <p className="text-lg font-semibold text-[#DC4545] mt-0.5">
                    {report.protocols.validation_errors + report.protocols.failed_messages}
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* B. Agent Performance Report Table */}
          <div className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#DCE5EF] flex items-center justify-between">
              <h3 className="text-sm font-semibold text-[#172B4D]">Agent Performance Report</h3>
              <button type="button" onClick={() => handleExportCsv('agents')} className="text-xs text-[#1769E0] hover:underline cursor-pointer">
                Export Agents CSV
              </button>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Agent</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Executions</th>
                  <th className="px-4 py-2.5 font-medium">Successful</th>
                  <th className="px-4 py-2.5 font-medium">Failed</th>
                  <th className="px-4 py-2.5 font-medium">Avg Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE5EF]">
                {report.agents.map((a) => (
                  <tr key={a.agent_key}>
                    <td className="px-4 py-2.5 font-medium">{a.name}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={a.operational_status} /></td>
                    <td className="px-4 py-2.5">{a.execution_count}</td>
                    <td className="px-4 py-2.5 text-[#16A36A]">{a.successful_executions}</td>
                    <td className="px-4 py-2.5 text-[#DC4545]">{a.failed_executions}</td>
                    <td className="px-4 py-2.5">{a.avg_duration_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* C. Fraud & E. Compliance Summaries */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white border border-[#DCE5EF] rounded-xl p-5 text-xs">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold text-[#172B4D]">Fraud Analysis Summary</h3>
                <button type="button" onClick={() => handleExportCsv('fraud')} className="text-xs text-[#1769E0] hover:underline cursor-pointer">
                  Export Fraud CSV
                </button>
              </div>
              <p className="text-[#62748A]">
                Total Assessments: <strong>{report.fraud.total_assessments}</strong> · Flagged (&ge;25):{' '}
                <strong className="text-[#B87B14]">{report.fraud.flagged_count}</strong>
              </p>
              <div className="mt-3 space-y-1.5">
                {report.fraud.top_indicators.map((ind) => (
                  <div key={ind.name} className="flex justify-between px-3 py-1.5 bg-[#F5F8FC] rounded">
                    <span>{ind.name}</span>
                    <strong>{ind.count}</strong>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-white border border-[#DCE5EF] rounded-xl p-5 text-xs">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold text-[#172B4D]">Compliance Screening Summary</h3>
                <button type="button" onClick={() => handleExportCsv('compliance')} className="text-xs text-[#1769E0] hover:underline cursor-pointer">
                  Export Compliance CSV
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 bg-[#F5F8FC] rounded-lg">Passed Rules: <strong className="text-[#16A36A]">{report.compliance.passed_count}</strong></div>
                <div className="p-3 bg-[#F5F8FC] rounded-lg">Flagged Rules: <strong className="text-[#B87B14]">{report.compliance.flagged_count}</strong></div>
                <div className="p-3 bg-[#F5F8FC] rounded-lg">Failed Violations: <strong className="text-[#DC4545]">{report.compliance.failed_count}</strong></div>
                <div className="p-3 bg-[#F5F8FC] rounded-lg">Pending Verification: <strong>{report.compliance.pending_reviews}</strong></div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
