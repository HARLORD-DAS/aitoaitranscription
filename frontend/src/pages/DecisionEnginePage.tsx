import React, { useEffect, useState } from 'react';
import { Check, Eye, XCircle } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { JsonViewer } from '../components/ui/JsonViewer';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { DecisionRecord } from '../types/aipg';

export const DecisionEnginePage: React.FC = () => {
  const [decisions, setDecisions] = useState<DecisionRecord[]>([]);
  const [policy, setPolicy] = useState<Record<string, unknown> | null>(null);
  const [selected, setSelected] = useState<DecisionRecord | null>(null);
  const [overrideTarget, setOverrideTarget] = useState<DecisionRecord | null>(null);
  const [overrideNote, setOverrideNote] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [dRes, pRes] = await Promise.all([
        apiClient.get<{ decisions: DecisionRecord[] }>('/decisions'),
        apiClient.get<{ policy: Record<string, unknown> }>('/decisions/policy'),
      ]);
      setDecisions(dRes.decisions);
      setPolicy(pRes.policy);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load decisions');
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleOverride = async (statusChoice: 'approved' | 'rejected') => {
    if (!overrideTarget || overrideNote.trim().length < 5) {
      setError('Enter a review rationale of at least 5 characters.');
      return;
    }
    setError(null);
    try {
      await apiClient.post(`/decisions/${overrideTarget.id}/override`, {
        decision_status: statusChoice,
        note: overrideNote.trim(),
      });
      setNotice(`Manual review recorded as '${statusChoice}' for ${overrideTarget.decision_code}.`);
      setOverrideTarget(null);
      setOverrideNote('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Manual review update failed');
    }
  };

  return (
    <div>
      <PageHeader
        title="Decision Engine"
        description="Deterministic consolidation of multi-agent outputs, conflict checks, policy thresholds, and manual review gates."
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}
      {notice && <div className="mb-4 p-3 rounded-lg border border-[#16A36A]/30 bg-[#16A36A]/10 text-xs text-[#16A36A]">{notice}</div>}

      {policy && (
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-4 mb-6 grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
          <div>
            <span className="text-[#62748A] block">Active Policy</span>
            <strong className="text-[#172B4D]">{String(policy.policy_name)} (v{String(policy.version)})</strong>
          </div>
          <div>
            <span className="text-[#62748A] block">Max Auto Fraud Score</span>
            <strong className="text-[#172B4D]">{String(policy.max_auto_proceed_fraud_score)}</strong>
          </div>
          <div>
            <span className="text-[#62748A] block">Max Auto Risk Score</span>
            <strong className="text-[#172B4D]">{String(policy.max_auto_proceed_risk_score)}</strong>
          </div>
          <div>
            <span className="text-[#62748A] block">Reject Fraud / Risk</span>
            <strong className="text-[#DC4545]">
              {String(policy.reject_fraud_score_threshold)} / {String(policy.reject_risk_score_threshold)}
            </strong>
          </div>
          <div>
            <span className="text-[#62748A] block">High-Value Review</span>
            <strong className="text-[#172B4D]">{Number(policy.high_value_review_threshold).toLocaleString()}</strong>
          </div>
        </div>
      )}

      <div className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
              <tr>
                <th className="px-4 py-3 font-medium">Decision ID</th>
                <th className="px-4 py-3 font-medium">Consolidated Outcome</th>
                <th className="px-4 py-3 font-medium">Score</th>
                <th className="px-4 py-3 font-medium">Missing Agents</th>
                <th className="px-4 py-3 font-medium">Manual Override</th>
                <th className="px-4 py-3 font-medium">Decided At</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5EF]">
              {decisions.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#62748A]">
                    No consolidated decisions recorded yet.
                  </td>
                </tr>
              ) : (
                decisions.map((d) => (
                  <tr key={d.id} className="hover:bg-[#F5F8FC]/60">
                    <td className="px-4 py-3 font-mono font-semibold text-[#172B4D]">{d.decision_code}</td>
                    <td className="px-4 py-3"><StatusBadge status={d.decision} /></td>
                    <td className="px-4 py-3 font-medium">{d.consolidated_score ?? '—'}</td>
                    <td className="px-4 py-3 text-[#62748A]">
                      {d.missing_agents.length > 0 ? d.missing_agents.join(', ') : 'None'}
                    </td>
                    <td className="px-4 py-3">
                      {d.manual_override_status ? <StatusBadge status={d.manual_override_status} /> : <span className="text-[#62748A]">—</span>}
                    </td>
                    <td className="px-4 py-3 text-[#62748A]">{new Date(d.decided_at).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {d.decision === 'requires_manual_review' && !d.manual_override_status && (
                          <button
                            type="button"
                            onClick={() => {
                              setOverrideTarget(d);
                              setOverrideNote('');
                            }}
                            className="px-2.5 py-1 rounded bg-[#1769E0] text-white font-medium cursor-pointer"
                          >
                            Review
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setSelected(d)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#DCE5EF] hover:bg-[#F5F8FC] cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          Inspect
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

      {/* Inspect Consolidated Decision */}
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={`Decision Assessment ${selected?.decision_code || ''}`}
        maxWidthClass="max-w-4xl"
      >
        {selected && (
          <div className="space-y-4">
            <div className="p-3 rounded-lg bg-[#F5F8FC] border border-[#DCE5EF] text-xs space-y-1">
              <div><strong>Outcome:</strong> <StatusBadge status={selected.decision} /></div>
              <div><strong>Supporting Reasons:</strong></div>
              <ul className="list-disc pl-5 text-[#172B4D]">
                {selected.reasons.map((r, i) => <li key={i}>{r}</li>)}
              </ul>
              {selected.conflicting_findings.length > 0 && (
                <div className="pt-2 text-[#B87B14]">
                  <strong>Conflicting Findings:</strong> {selected.conflicting_findings.join(' | ')}
                </div>
              )}
            </div>
            <JsonViewer data={selected.agent_outputs_snapshot} title="Consolidated Agent Outputs Snapshot" />
          </div>
        )}
      </Modal>

      {/* Manual Review Modal */}
      <Modal
        open={Boolean(overrideTarget)}
        onClose={() => setOverrideTarget(null)}
        title={`Manual Review — ${overrideTarget?.decision_code || ''}`}
        subtitle="Record deterministic officer review decision (never executes real banking funds)."
      >
        <div className="space-y-4">
          <textarea
            rows={3}
            value={overrideNote}
            onChange={(e) => setOverrideNote(e.target.value)}
            placeholder="Enter compliance/operations review rationale..."
            className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => handleOverride('rejected')}
              className="inline-flex items-center gap-1 px-4 py-2 text-xs font-medium rounded-lg bg-[#DC4545] text-white cursor-pointer"
            >
              <XCircle className="w-3.5 h-3.5" />
              Reject Transaction
            </button>
            <button
              type="button"
              onClick={() => handleOverride('approved')}
              className="inline-flex items-center gap-1 px-4 py-2 text-xs font-medium rounded-lg bg-[#16A36A] text-white cursor-pointer"
            >
              <Check className="w-3.5 h-3.5" />
              Approve Eligibility
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
