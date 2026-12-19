import React, { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';

export const SettingsPage: React.FC = () => {
  const [settingsData, setSettingsData] = useState<Record<string, unknown> | null>(null);
  const [maxFraud, setMaxFraud] = useState('35');
  const [maxRisk, setMaxRisk] = useState('45');
  const [rejectFraud, setRejectFraud] = useState('80');
  const [rejectRisk, setRejectRisk] = useState('85');
  const [highVal, setHighVal] = useState('500000');
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSettings = async () => {
    try {
      const res = await apiClient.get<Record<string, unknown>>('/settings');
      setSettingsData(res);
      const pol = (res.active_policy || {}) as Record<string, unknown>;
      if (pol.max_auto_proceed_fraud_score !== undefined) setMaxFraud(String(pol.max_auto_proceed_fraud_score));
      if (pol.max_auto_proceed_risk_score !== undefined) setMaxRisk(String(pol.max_auto_proceed_risk_score));
      if (pol.reject_fraud_score_threshold !== undefined) setRejectFraud(String(pol.reject_fraud_score_threshold));
      if (pol.reject_risk_score_threshold !== undefined) setRejectRisk(String(pol.reject_risk_score_threshold));
      if (pol.high_value_review_threshold !== undefined) setHighVal(String(pol.high_value_review_threshold));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load settings');
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSavePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiClient.patch('/decisions/policy', {
        max_auto_proceed_fraud_score: Number(maxFraud),
        max_auto_proceed_risk_score: Number(maxRisk),
        reject_fraud_score_threshold: Number(rejectFraud),
        reject_risk_score_threshold: Number(rejectRisk),
        high_value_review_threshold: Number(highVal),
      });
      setNotice('Decision policy thresholds updated in Supabase.');
      await loadSettings();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update policy (admin role required)');
    }
  };

  const supa = (settingsData?.supabase || {}) as Record<string, unknown>;
  const llm = (settingsData?.llm || {}) as Record<string, unknown>;
  const a2a = (settingsData?.a2a || {}) as Record<string, unknown>;

  return (
    <div>
      <PageHeader
        title="Platform Settings"
        description="Inspect backend connectivity, LLM provider configuration, A2A transport settings, and Decision Engine thresholds."
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}
      {notice && <div className="mb-4 p-3 rounded-lg border border-[#16A36A]/30 bg-[#16A36A]/10 text-xs text-[#16A36A]">{notice}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-[#DCE5EF] rounded-xl p-5 space-y-4 text-xs">
          <h2 className="text-sm font-semibold text-[#172B4D]">Infrastructure &amp; AI Provider Status</h2>
          <div className="space-y-2.5">
            <div className="flex items-center justify-between py-2 border-b border-[#DCE5EF]">
              <span className="text-[#62748A]">Supabase Database</span>
              <StatusBadge status={supa.connected ? 'operational' : 'unavailable'} />
            </div>
            <div className="flex items-center justify-between py-2 border-b border-[#DCE5EF]">
              <span className="text-[#62748A]">LLM Provider ({String(llm.provider || 'gemini')})</span>
              <StatusBadge status={llm.configured ? 'operational' : 'unknown'} />
            </div>
            <div className="flex items-center justify-between py-2 border-b border-[#DCE5EF]">
              <span className="text-[#62748A]">Active Model / Mode</span>
              <span className="font-mono text-[#172B4D]">{String(llm.model || '—')} ({String(llm.mode || '—')})</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-[#DCE5EF]">
              <span className="text-[#62748A]">A2A Auth Scheme</span>
              <span className="font-mono text-[#172B4D]">{String(a2a.auth_scheme || 'hmac-sha256')}</span>
            </div>
            <div className="flex items-center justify-between py-2">
              <span className="text-[#62748A]">A2A Timeout / Retries</span>
              <span className="font-mono text-[#172B4D]">{String(a2a.timeout_seconds)}s / {String(a2a.max_retries)} retries</span>
            </div>
          </div>
          <p className="text-[11px] text-[#62748A] bg-[#F5F8FC] p-3 rounded-lg border border-[#DCE5EF]">
            Secret credentials (Supabase service_role key, Gemini API key, A2A HMAC secret) are configured exclusively in backend environment variables and are never exposed to the browser.
          </p>
        </div>

        <form onSubmit={handleSavePolicy} className="bg-white border border-[#DCE5EF] rounded-xl p-5 space-y-4 text-xs">
          <h2 className="text-sm font-semibold text-[#172B4D]">Decision Engine Policy Thresholds (Admin)</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[#62748A] mb-1">Max Auto-Proceed Fraud Score</label>
              <input type="number" value={maxFraud} onChange={(e) => setMaxFraud(e.target.value)} className="w-full px-3 py-2 border border-[#DCE5EF] rounded-lg" />
            </div>
            <div>
              <label className="block text-[#62748A] mb-1">Max Auto-Proceed Risk Score</label>
              <input type="number" value={maxRisk} onChange={(e) => setMaxRisk(e.target.value)} className="w-full px-3 py-2 border border-[#DCE5EF] rounded-lg" />
            </div>
            <div>
              <label className="block text-[#62748A] mb-1">Reject Fraud Score Threshold</label>
              <input type="number" value={rejectFraud} onChange={(e) => setRejectFraud(e.target.value)} className="w-full px-3 py-2 border border-[#DCE5EF] rounded-lg" />
            </div>
            <div>
              <label className="block text-[#62748A] mb-1">Reject Risk Score Threshold</label>
              <input type="number" value={rejectRisk} onChange={(e) => setRejectRisk(e.target.value)} className="w-full px-3 py-2 border border-[#DCE5EF] rounded-lg" />
            </div>
          </div>
          <div>
            <label className="block text-[#62748A] mb-1">High-Value Manual Review Threshold</label>
            <input type="number" value={highVal} onChange={(e) => setHighVal(e.target.value)} className="w-full px-3 py-2 border border-[#DCE5EF] rounded-lg" />
          </div>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white font-medium cursor-pointer"
          >
            <Save className="w-3.5 h-3.5" />
            Save Decision Policy
          </button>
        </form>
      </div>
    </div>
  );
};
