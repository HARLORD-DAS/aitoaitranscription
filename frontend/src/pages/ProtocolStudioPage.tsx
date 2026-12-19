import React, { useEffect, useState } from 'react';
import { CheckCircle2, Play, Save, Sparkles } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { JsonViewer } from '../components/ui/JsonViewer';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { ProtocolRecord, TransactionRecord } from '../types/aipg';

interface TemplateItem {
  template_name: string;
  title: string;
  description: string;
}

export const ProtocolStudioPage: React.FC = () => {
  const [protocols, setProtocols] = useState<ProtocolRecord[]>([]);
  const [templates, setTemplates] = useState<TemplateItem[]>([]);
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [selected, setSelected] = useState<ProtocolRecord | null>(null);

  const [nlPrompt, setNlPrompt] = useState('Generate an RTGS transfer of 450000 INR from ACC-CORP-1001 to ACC-CORP-1002 for infrastructure settlement');
  const [selectedTxId, setSelectedTxId] = useState('');
  const [templateName, setTemplateName] = useState('standard_multi_agent_credit_transfer');
  const [editorText, setEditorText] = useState('');
  const [validationResult, setValidationResult] = useState<{ valid: boolean; errors: string[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadAll = async () => {
    try {
      const [pRes, tRes, txRes] = await Promise.all([
        apiClient.get<{ protocols: ProtocolRecord[] }>('/protocols'),
        apiClient.get<{ templates: TemplateItem[] }>('/protocols/templates'),
        apiClient.get<{ transactions: TransactionRecord[] }>('/transactions'),
      ]);
      setProtocols(pRes.protocols);
      setTemplates(tRes.templates);
      setTransactions(txRes.transactions);
      if (pRes.protocols.length > 0 && !selected) {
        selectProtocol(pRes.protocols[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Protocol Studio');
    }
  };

  const selectProtocol = async (protocolId: string) => {
    try {
      const detail = await apiClient.get<ProtocolRecord>(`/protocols/${protocolId}`);
      setSelected(detail);
      setEditorText(JSON.stringify(detail.payload_json, null, 2));
      setValidationResult({
        valid: detail.validation_status === 'valid',
        errors: detail.validation_errors || [],
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load protocol details');
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleGenerate = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const body = selectedTxId
        ? { transaction_id: selectedTxId, template_name: templateName }
        : { natural_language_prompt: nlPrompt, template_name: templateName };
      const res = await apiClient.post<{ protocol: ProtocolRecord }>('/protocols/generate', body);
      setNotice(`Generated protocol ${res.protocol.protocol_code} (v${res.protocol.current_version}).`);
      await loadAll();
      await selectProtocol(res.protocol.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Protocol generation failed');
    } finally {
      setBusy(false);
    }
  };

  const handleValidateEditor = async () => {
    setError(null);
    try {
      const parsed = JSON.parse(editorText);
      const res = await apiClient.post<{ valid: boolean; errors: string[] }>('/protocols/validate', {
        payload_json: parsed,
      });
      setValidationResult(res);
    } catch (err) {
      setError(err instanceof Error ? `Invalid JSON syntax: ${err.message}` : 'Validation failed');
    }
  };

  const handleSaveVersion = async () => {
    if (!selected) return;
    setError(null);
    setNotice(null);
    try {
      const parsed = JSON.parse(editorText);
      const res = await apiClient.put<{ protocol: ProtocolRecord }>(`/protocols/${selected.id}`, {
        payload_json: parsed,
        change_note: `Edited in Protocol Studio (v${selected.current_version + 1})`,
      });
      setSelected(res.protocol);
      setNotice(`Saved protocol ${res.protocol.protocol_code} v${res.protocol.current_version}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save protocol version');
    }
  };

  const handleTestExecute = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.post<{ tested: boolean; valid: boolean; execution_result?: { decision: { decision: string } } }>(
        `/protocols/${selected.id}/test`
      );
      if (res.tested) {
        setNotice(`Protocol test executed across A2A agents -> Decision: ${res.execution_result?.decision.decision}`);
        await selectProtocol(selected.id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Protocol test failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Protocol Studio"
        description="Generate, validate, edit, version, and test A2A-compatible ISO 20022-inspired banking protocols."
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}
      {notice && <div className="mb-4 p-3 rounded-lg border border-[#16A36A]/30 bg-[#16A36A]/10 text-xs text-[#16A36A]">{notice}</div>}

      {/* Protocol Generator Panel */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl p-5 mb-6">
        <h2 className="text-sm font-semibold text-[#172B4D] mb-3">Generate Standardized Protocol Message</h2>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-[#62748A] mb-1">Source Transaction (Optional)</label>
            <select
              value={selectedTxId}
              onChange={(e) => setSelectedTxId(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
            >
              <option value="">Use Natural-Language Requirement Below</option>
              {transactions.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.transaction_code} — {Number(t.amount).toLocaleString()} {t.currency} ({t.transaction_type})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[#62748A] mb-1">Protocol Template</label>
            <select
              value={templateName}
              onChange={(e) => setTemplateName(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
            >
              {templates.map((tpl) => (
                <option key={tpl.template_name} value={tpl.template_name}>{tpl.title}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              disabled={busy}
              onClick={handleGenerate}
              className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-medium rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white disabled:opacity-60 cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {busy ? 'Generating...' : 'Generate Protocol JSON'}
            </button>
          </div>
        </div>
        {!selectedTxId && (
          <div className="mt-3">
            <label className="block text-xs font-medium text-[#62748A] mb-1">Natural-Language Banking Requirement</label>
            <textarea
              rows={2}
              value={nlPrompt}
              onChange={(e) => setNlPrompt(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
            />
          </div>
        )}
      </div>

      {/* Main Split Workspace: List + Editor/Versioning */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-[#DCE5EF] text-xs font-semibold text-[#172B4D]">
            Protocols ({protocols.length})
          </div>
          <div className="divide-y divide-[#DCE5EF] max-h-[540px] overflow-y-auto">
            {protocols.length === 0 ? (
              <div className="p-6 text-center text-xs text-[#62748A]">No protocols generated yet.</div>
            ) : (
              protocols.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => selectProtocol(p.id)}
                  className={`w-full text-left px-4 py-3 hover:bg-[#F5F8FC] cursor-pointer ${
                    selected?.id === p.id ? 'bg-[#EAF3FF]' : ''
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-[#172B4D]">{p.protocol_code}</span>
                    <StatusBadge status={p.validation_status} />
                  </div>
                  <p className="text-xs text-[#62748A] mt-1 truncate">{p.name}</p>
                  <div className="flex items-center justify-between mt-1.5 text-[11px] text-[#62748A]">
                    <span>v{p.current_version}</span>
                    <span className="capitalize">{p.execution_status}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="lg:col-span-8 space-y-4">
          {selected ? (
            <div className="bg-white border border-[#DCE5EF] rounded-xl p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-semibold text-[#172B4D] font-mono">{selected.protocol_code}</h3>
                    <StatusBadge status={selected.validation_status} />
                    <span className="text-xs text-[#62748A]">Version {selected.current_version}</span>
                  </div>
                  <p className="text-xs text-[#62748A] mt-0.5">{selected.schema_standard}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleValidateEditor}
                    className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-[#DCE5EF] hover:bg-[#F5F8FC] cursor-pointer"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#16A36A]" />
                    Validate
                  </button>
                  <button
                    type="button"
                    onClick={handleSaveVersion}
                    className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-[#1769E0] text-[#1769E0] hover:bg-[#EAF3FF] cursor-pointer"
                  >
                    <Save className="w-3.5 h-3.5" />
                    Save Version
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleTestExecute}
                    className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-[#1769E0] text-white hover:bg-[#1255BA] cursor-pointer"
                  >
                    <Play className="w-3.5 h-3.5" />
                    Test A2A
                  </button>
                </div>
              </div>

              {validationResult && (
                <div
                  className={`mb-3 p-3 rounded-lg text-xs border ${
                    validationResult.valid
                      ? 'bg-[#16A36A]/10 border-[#16A36A]/25 text-[#16A36A]'
                      : 'bg-[#DC4545]/10 border-[#DC4545]/25 text-[#DC4545]'
                  }`}
                >
                  {validationResult.valid ? (
                    <span>Protocol schema validated cleanly against AIPG A2A &amp; ISO 20022-inspired rules.</span>
                  ) : (
                    <ul className="list-disc pl-4 space-y-0.5">
                      {validationResult.errors.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <textarea
                rows={16}
                value={editorText}
                onChange={(e) => setEditorText(e.target.value)}
                className="w-full p-3 text-xs font-mono border border-[#DCE5EF] rounded-lg bg-[#F8FAFD] focus:outline-none focus:border-[#1769E0]"
              />

              {selected.versions && selected.versions.length > 0 && (
                <div className="mt-4 pt-4 border-t border-[#DCE5EF]">
                  <h4 className="text-xs font-semibold text-[#172B4D] mb-2">Version History</h4>
                  <div className="space-y-1.5">
                    {selected.versions.map((v) => (
                      <div key={v.id} className="flex items-center justify-between text-xs px-3 py-2 bg-[#F5F8FC] rounded-lg">
                        <span>
                          <strong>v{v.version_number}</strong> — {v.change_note || 'Update'}
                        </span>
                        <div className="flex items-center gap-2">
                          <StatusBadge status={v.validation_status} />
                          <span className="text-[#62748A]">{new Date(v.created_at).toLocaleString()}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <JsonViewer data={{ info: 'Select or generate a protocol to inspect and edit its A2A JSON.' }} />
          )}
        </div>
      </div>
    </div>
  );
};
