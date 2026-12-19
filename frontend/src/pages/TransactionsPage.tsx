import React, { useCallback, useEffect, useState } from 'react';
import { Eye, Landmark, Pencil, Play, Plus, Search } from 'lucide-react';
import { PageHeader } from '../components/ui/EmptyState';
import { JsonViewer } from '../components/ui/JsonViewer';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { apiClient } from '../services/apiClient';
import type { SimulatedAccount, TransactionCategory, TransactionRecord } from '../types/aipg';

const TX_CATEGORIES: TransactionCategory[] = [
  'Bank Transfer',
  'UPI',
  'NEFT',
  'RTGS',
  'IMPS',
  'Deposits',
  'Withdrawals',
];

export const TransactionsPage: React.FC = () => {
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [accounts, setAccounts] = useState<SimulatedAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');

  // Create / Edit modal
  const [createOpen, setCreateOpen] = useState(false);
  const [editingTx, setEditingTx] = useState<TransactionRecord | null>(null);
  const [senderRef, setSenderRef] = useState('ACC-CORP-1001');
  const [receiverRef, setReceiverRef] = useState('ACC-CORP-1002');
  const [amount, setAmount] = useState('75000');
  const [currency, setCurrency] = useState('INR');
  const [txType, setTxType] = useState<TransactionCategory>('NEFT');
  const [description, setDescription] = useState('Quarterly vendor settlement');

  // Detail modal & Ledger modal
  const [detailData, setDetailData] = useState<Record<string, unknown> | null>(null);
  const [ledgerOpen, setLedgerOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set('search', search.trim());
      if (typeFilter) params.set('transaction_type', typeFilter);
      if (statusFilter) params.set('status', statusFilter);
      if (dateFrom) params.set('date_from', new Date(dateFrom).toISOString());
      const qs = params.toString() ? `?${params.toString()}` : '';

      const [txRes, acctRes] = await Promise.all([
        apiClient.get<{ transactions: TransactionRecord[] }>(`/transactions${qs}`),
        apiClient.get<{ accounts: SimulatedAccount[] }>('/accounts'),
      ]);
      setTransactions(txRes.transactions);
      setAccounts(acctRes.accounts);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load transactions');
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter, statusFilter, dateFrom]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreateModal = () => {
    setEditingTx(null);
    setSenderRef(accounts[0]?.account_ref || 'ACC-CORP-1001');
    setReceiverRef(accounts[1]?.account_ref || 'ACC-CORP-1002');
    setAmount('75000');
    setCurrency('INR');
    setTxType('NEFT');
    setDescription('Enterprise supplier invoice settlement');
    setCreateOpen(true);
  };

  const openEditModal = (tx: TransactionRecord) => {
    setEditingTx(tx);
    setSenderRef(tx.sender_account_ref);
    setReceiverRef(tx.receiver_account_ref);
    setAmount(String(tx.amount));
    setCurrency(tx.currency);
    setTxType(tx.transaction_type);
    setDescription(tx.description || '');
    setCreateOpen(true);
  };

  const handleSaveTransaction = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const payload = {
        sender_account_ref: senderRef.trim(),
        receiver_account_ref: receiverRef.trim(),
        amount: Number(amount),
        currency: currency.trim().toUpperCase(),
        transaction_type: txType,
        description: description.trim(),
      };
      if (editingTx) {
        await apiClient.patch(`/transactions/${editingTx.id}`, payload);
        setNotice(`Transaction ${editingTx.transaction_code} updated.`);
      } else {
        const res = await apiClient.post<{ transaction: TransactionRecord }>('/transactions', payload);
        setNotice(`Transaction ${res.transaction.transaction_code} created and pre-validated.`);
      }
      setCreateOpen(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save transaction');
    }
  };

  const handleSubmitForAI = async (tx: TransactionRecord) => {
    setSubmittingId(tx.id);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.post<{
        transaction: TransactionRecord;
        decision: { decision: string; decision_code: string };
        a2a_summary: { completed_count: number; dispatched_count: number };
      }>(`/transactions/${tx.id}/submit`);
      setNotice(
        `Transaction ${tx.transaction_code} processed via A2A (${res.a2a_summary.completed_count}/${res.a2a_summary.dispatched_count} agents) -> Decision: ${res.decision.decision.replace(/_/g, ' ')}.`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AI submission failed');
    } finally {
      setSubmittingId(null);
    }
  };

  const handleViewDetails = async (txId: string) => {
    try {
      const full = await apiClient.get<Record<string, unknown>>(`/transactions/${txId}`);
      setDetailData(full);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load transaction details');
    }
  };

  return (
    <div>
      <PageHeader
        title="Transaction Management"
        description="Create, validate, and dispatch banking transactions across the multi-agent A2A processing pipeline."
        actions={
          <>
            <button
              type="button"
              onClick={() => setLedgerOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg border border-[#DCE5EF] bg-white hover:bg-[#F5F8FC] text-[#172B4D] cursor-pointer"
            >
              <Landmark className="w-3.5 h-3.5" />
              Simulated Ledger ({accounts.length})
            </button>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              New Transaction
            </button>
          </>
        }
      />

      {error && (
        <div className="mb-4 p-3 rounded-lg border border-[#DC4545]/30 bg-[#DC4545]/10 text-xs text-[#DC4545]">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-4 p-3 rounded-lg border border-[#16A36A]/30 bg-[#16A36A]/10 text-xs text-[#16A36A]">
          {notice}
        </div>
      )}

      {/* Search & Filter Bar */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl p-4 mb-5 grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-[#62748A] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, account, description..."
            className="w-full pl-9 pr-3 py-2 text-xs border border-[#DCE5EF] rounded-lg focus:outline-none focus:border-[#1769E0]"
          />
        </div>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white focus:outline-none focus:border-[#1769E0]"
        >
          <option value="">All Categories</option>
          {TX_CATEGORIES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white focus:outline-none focus:border-[#1769E0]"
        >
          <option value="">All Statuses</option>
          {['draft', 'pending', 'validated', 'processing', 'processed', 'requires_review', 'rejected', 'failed'].map((st) => (
            <option key={st} value={st}>{st.replace(/_/g, ' ')}</option>
          ))}
        </select>
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          className="px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg focus:outline-none focus:border-[#1769E0]"
        />
      </div>

      {/* Transactions Table */}
      <div className="bg-white border border-[#DCE5EF] rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
              <tr>
                <th className="px-4 py-3 font-medium">Transaction ID</th>
                <th className="px-4 py-3 font-medium">Sender -&gt; Receiver</th>
                <th className="px-4 py-3 font-medium">Category</th>
                <th className="px-4 py-3 font-medium">Amount</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Decision</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5EF]">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#62748A]">Loading transactions...</td>
                </tr>
              ) : transactions.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#62748A]">
                    No transactions found. Click "New Transaction" to create one.
                  </td>
                </tr>
              ) : (
                transactions.map((tx) => (
                  <tr key={tx.id} className="hover:bg-[#F5F8FC]/60">
                    <td className="px-4 py-3">
                      <div className="font-mono font-medium text-[#172B4D]">{tx.transaction_code}</div>
                      <div className="text-[11px] text-[#62748A]">
                        {new Date(tx.transaction_timestamp).toLocaleString()}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-[#172B4D]">
                      {tx.sender_account_ref} -&gt; {tx.receiver_account_ref}
                    </td>
                    <td className="px-4 py-3 text-[#62748A]">{tx.transaction_type}</td>
                    <td className="px-4 py-3 font-semibold text-[#172B4D]">
                      {Number(tx.amount).toLocaleString()} {tx.currency}
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={tx.status} /></td>
                    <td className="px-4 py-3">
                      {tx.decision_outcome ? <StatusBadge status={tx.decision_outcome} /> : <span className="text-[#62748A]">—</span>}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {['draft', 'pending', 'validated'].includes(tx.status) && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEditModal(tx)}
                              className="p-1.5 rounded border border-[#DCE5EF] text-[#62748A] hover:text-[#172B4D] cursor-pointer"
                              title="Edit transaction"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              disabled={submittingId === tx.id}
                              onClick={() => handleSubmitForAI(tx)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-[#1769E0] hover:bg-[#1255BA] text-white font-medium disabled:opacity-60 cursor-pointer"
                            >
                              <Play className="w-3 h-3" />
                              {submittingId === tx.id ? 'Processing...' : 'Submit for AI'}
                            </button>
                          </>
                        )}
                        <button
                          type="button"
                          onClick={() => handleViewDetails(tx.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-[#DCE5EF] hover:bg-[#F5F8FC] text-[#172B4D] cursor-pointer"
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

      {/* Create / Edit Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={editingTx ? `Edit ${editingTx.transaction_code}` : 'Create Simulated Transaction'}
        subtitle="Uses simulated banking ledger in Supabase. Real payments are never executed."
      >
        <form onSubmit={handleSaveTransaction} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#172B4D] mb-1">Sender Account Reference</label>
              <input
                list="aipg-accounts-list"
                required
                value={senderRef}
                onChange={(e) => setSenderRef(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono border border-[#DCE5EF] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#172B4D] mb-1">Receiver Account Reference</label>
              <input
                list="aipg-accounts-list"
                required
                value={receiverRef}
                onChange={(e) => setReceiverRef(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono border border-[#DCE5EF] rounded-lg"
              />
            </div>
          </div>

          <datalist id="aipg-accounts-list">
            {accounts.map((a) => (
              <option key={a.id} value={a.account_ref}>
                {a.holder_name} ({a.currency} {Number(a.available_balance).toLocaleString()} - {a.status})
              </option>
            ))}
          </datalist>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#172B4D] mb-1">Amount</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#172B4D] mb-1">Currency</label>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
              >
                <option value="INR">INR</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
                <option value="GBP">GBP</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[#172B4D] mb-1">Transaction Category</label>
              <select
                value={txType}
                onChange={(e) => setTxType(e.target.value as TransactionCategory)}
                className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg bg-white"
              >
                {TX_CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#172B4D] mb-1">Remittance Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-[#DCE5EF] rounded-lg"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="px-4 py-2 text-xs font-medium border border-[#DCE5EF] rounded-lg text-[#62748A] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-xs font-medium bg-[#1769E0] hover:bg-[#1255BA] text-white rounded-lg cursor-pointer"
            >
              {editingTx ? 'Save Changes' : 'Create Transaction'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Transaction Full Inspection Modal */}
      <Modal
        open={Boolean(detailData)}
        onClose={() => setDetailData(null)}
        title="Transaction Execution Trace"
        subtitle="Full end-to-end record across Protocol, A2A Messages, Agent Outputs, and Decision Engine."
        maxWidthClass="max-w-4xl"
      >
        {detailData && <JsonViewer data={detailData} title="Complete Transaction Trace" maxHeightClass="max-h-[65vh]" />}
      </Modal>

      {/* Simulated Accounts Ledger Modal */}
      <Modal
        open={ledgerOpen}
        onClose={() => setLedgerOpen(false)}
        title="Simulated Banking Ledger Accounts"
        subtitle="Deterministic Supabase account balances and KYC status used by Account Verification Agent."
        maxWidthClass="max-w-4xl"
      >
        <div className="overflow-x-auto border border-[#DCE5EF] rounded-lg">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#62748A] border-b border-[#DCE5EF]">
              <tr>
                <th className="px-3 py-2 font-medium">Account Ref</th>
                <th className="px-3 py-2 font-medium">Holder</th>
                <th className="px-3 py-2 font-medium">Type</th>
                <th className="px-3 py-2 font-medium">Balance</th>
                <th className="px-3 py-2 font-medium">Daily Limit</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Risk Tier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE5EF]">
              {accounts.map((acc) => (
                <tr key={acc.id}>
                  <td className="px-3 py-2 font-mono font-medium">{acc.account_ref}</td>
                  <td className="px-3 py-2">{acc.holder_name}</td>
                  <td className="px-3 py-2 capitalize text-[#62748A]">{acc.account_type}</td>
                  <td className="px-3 py-2 font-medium">
                    {Number(acc.available_balance).toLocaleString()} {acc.currency}
                  </td>
                  <td className="px-3 py-2 text-[#62748A]">
                    {Number(acc.daily_limit).toLocaleString()} {acc.currency}
                  </td>
                  <td className="px-3 py-2"><StatusBadge status={acc.status} /></td>
                  <td className="px-3 py-2"><StatusBadge status={acc.risk_tier} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Modal>
    </div>
  );
};
