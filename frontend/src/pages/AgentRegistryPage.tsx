import React, { useEffect, useState } from 'react';
import { Activity, Plus, Power, RefreshCw } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { AgentRecord } from '../types/aipg';

export const AgentRegistryPage: React.FC = () => {
  const [agents, setAgents] = useState<AgentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [probing, setProbing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [registerOpen, setRegisterOpen] = useState(false);
  const [agentKey, setAgentKey] = useState('');
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [endpointUrl, setEndpointUrl] = useState('http://127.0.0.1:8105/a2a/tasks/send');
  const [cardUrl, setCardUrl] = useState('http://127.0.0.1:8105/.well-known/agent.json');
  const [capabilities, setCapabilities] = useState('custom_analysis');

  const loadAgents = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get<{ agents: AgentRecord[] }>('/agents');
      setAgents(res.agents);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load agents');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAgents();
  }, []);

  const handleProbeAll = async () => {
    setProbing(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.post<{ agents: AgentRecord[] }>('/agents/health-check');
      setAgents(res.agents);
      const opCount = res.agents.filter((a) => a.operational_status === 'operational').length;
      setNotice(`Live HTTP health check completed: ${opCount}/${res.agents.length} agents operational.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Health probe failed');
    } finally {
      setProbing(false);
    }
  };

  const handleToggleEnabled = async (agent: AgentRecord) => {
    setError(null);
    try {
      await apiClient.patch(`/agents/${agent.agent_key}`, { is_enabled: !agent.is_enabled });
      await loadAgents();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update agent (admin role required)');
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.post('/agents', {
        agent_key: agentKey.trim(),
        name: name.trim(),
        description: description.trim(),
        endpoint_url: endpointUrl.trim(),
        agent_card_url: cardUrl.trim(),
        capabilities: capabilities.split(',').map((s) => s.trim()).filter(Boolean),
      });
      setRegisterOpen(false);
      setNotice(`Agent '${agentKey}' registered.`);
      await loadAgents();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to register agent (admin role required)');
    }
  };

  return (
    <div>
      <PageHeader
        title="AI Agent Registry"
        description="Discover, configure, enable/disable, and verify live HTTP health of independent A2A agent microservices."
        actions={
          <>
            <button
              type="button"
              disabled={probing}
              onClick={handleProbeAll}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg border border-[#DCE5EF] bg-white hover:bg-[#F5F8FC] text-[#172B4D] cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${probing ? 'animate-spin' : ''}`} />
              {probing ? 'Probing Endpoints...' : 'Probe Agent Health'}
            </button>
            <button
              type="button"
              onClick={() => setRegisterOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              Register Agent
            </button>
          </>
        }
      />

      {error && <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">{error}</div>}
      {notice && <div className="mb-4 p-3 rounded-lg border border-[#16A36A]/30 bg-[#16A36A]/10 text-xs text-[#16A36A]">{notice}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {loading ? (
          <div className="col-span-2 bg-white border border-[#DCE5EF] rounded-xl p-8 text-center text-xs text-[#62748A]">
            Loading registered agents...
          </div>
        ) : (
          agents.map((ag) => (
            <div key={ag.id} className="bg-white border border-[#DCE5EF] rounded-xl p-5 flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-sm font-semibold text-[#172B4D]">{ag.name}</h3>
                      <StatusBadge status={ag.operational_status} />
                    </div>
                    <p className="text-[11px] font-mono text-[#62748A] mt-0.5">
                      {ag.agent_key} · v{ag.version}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleToggleEnabled(ag)}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium border cursor-pointer ${
                      ag.is_enabled
                        ? 'border-[#16A36A]/30 text-[#16A36A] bg-[#16A36A]/10'
                        : 'border-[#62748A]/30 text-[#62748A] bg-[#F5F8FC]'
                    }`}
                  >
                    <Power className="w-3 h-3" />
                    {ag.is_enabled ? 'Enabled' : 'Disabled'}
                  </button>
                </div>

                <p className="text-xs text-[#62748A] mt-3 leading-relaxed">{ag.description}</p>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {(ag.capabilities || []).map((cap) => (
                    <span key={cap} className="px-2 py-0.5 text-[11px] rounded bg-[#EAF3FF] text-[#1769E0] font-medium">
                      {cap}
                    </span>
                  ))}
                </div>

                <div className="mt-4 pt-3 border-t border-[#DCE5EF] text-[11px] text-[#62748A] space-y-1 font-mono">
                  <div>Endpoint: {ag.endpoint_url}</div>
                  <div>Agent Card: {ag.agent_card_url}</div>
                  <div className="flex items-center gap-4 pt-1 font-sans">
                    <span className="inline-flex items-center gap-1">
                      <Activity className="w-3 h-3 text-[#1769E0]" />
                      Avg latency: {ag.avg_response_time_ms} ms
                    </span>
                    <span>
                      Last probe: {ag.last_health_check_at ? new Date(ag.last_health_check_at).toLocaleTimeString() : 'Never'}
                    </span>
                  </div>
                </div>

                {ag.last_error && (
                  <div className="mt-3 p-2.5 rounded-lg bg-[#DC4545]/10 border border-[#DC4545]/25 text-[11px] text-[#DC4545]">
                    Last Error: {ag.last_error}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      <Modal open={registerOpen} onClose={() => setRegisterOpen(false)} title="Register A2A Agent Service">
        <form onSubmit={handleRegister} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Agent Key (slug)</label>
              <input
                required
                pattern="[a-z0-9-]+"
                value={agentKey}
                onChange={(e) => setAgentKey(e.target.value)}
                placeholder="sanctions-screening-agent"
                className="w-full px-3 py-2 text-xs font-mono border border-[#DCE5EF] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Display Name</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Sanctions Screening Agent"
                className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Description</label>
            <textarea
              required
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">A2A Task Endpoint URL</label>
            <input
              required
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
              className="w-full px-3 py-2 text-xs font-mono border border-[#DCE5EF] rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Agent Card URL</label>
            <input
              required
              value={cardUrl}
              onChange={(e) => setCardUrl(e.target.value)}
              className="w-full px-3 py-2 text-xs font-mono border border-[#DCE5EF] rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Capabilities (comma-separated)</label>
            <input
              value={capabilities}
              onChange={(e) => setCapabilities(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRegisterOpen(false)} className="px-4 py-2 text-xs border border-[#DCE5EF] rounded-lg cursor-pointer">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 text-xs bg-[#1769E0] text-white rounded-lg cursor-pointer">
              Register Agent
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
