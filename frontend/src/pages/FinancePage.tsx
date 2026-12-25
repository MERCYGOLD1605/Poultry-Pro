import React, { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtCurrency, humanize, monthStartISO, newEventId, todayISO } from '../lib/format';
import type { Expense, FinanceSummary } from '../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Modal,
  PageHeader,
  Spinner,
  StatCard,
  TableWrap,
  inputCls,
} from '../components/ui';

export const FinancePage: React.FC = () => {
  const { isAdmin } = useAuth();
  const [startDate, setStartDate] = useState(monthStartISO());
  const [endDate, setEndDate] = useState(todayISO());
  const [summary, setSummary] = useState<FinanceSummary | null>(null);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    expense_date: todayISO(),
    category: 'utilities',
    description: '',
    amount: '',
    payment_method: 'cash',
    vendor: '',
    notes: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const qs = `?start_date=${startDate}&end_date=${endDate}`;
      const [su, ex] = await Promise.all([
        api.get<FinanceSummary>(`/finance/summary${qs}`),
        api.get<Expense[]>(`/expenses${qs}`),
      ]);
      setSummary(su);
      setExpenses(ex);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load finance' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [startDate, endDate]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/expenses', {
        event_id: newEventId('exp'),
        ...form,
        amount: Number(form.amount),
      });
      setOpen(false);
      setForm({ expense_date: todayISO(), category: 'utilities', description: '', amount: '', payment_method: 'cash', vendor: '', notes: '' });
      setMsg({ type: 'success', text: 'Expense recorded.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to save expense' });
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id: number) => {
    try {
      await api.del(`/expenses/${id}`);
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Delete failed' });
    }
  };

  if (loading && !summary) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Finance & Expenses"
        subtitle="Accrual revenue, operating profit, and cash received are reported separately with zero double counting."
        actions={
          <>
            <input type="date" className={`${inputCls} w-auto`} value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            <input type="date" className={`${inputCls} w-auto`} value={endDate} onChange={(e) => setEndDate(e.target.value)} />
            <Button onClick={() => setOpen(true)}>
              <Plus className="w-4 h-4" /> Record Expense
            </Button>
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4 mb-6">
          <StatCard label="Recognized Revenue" value={fmtCurrency(summary.recognized_revenue, summary.currency)} hint="Net sales in period" accent="blue" />
          <StatCard label="Operating Expenses" value={fmtCurrency(summary.recorded_expenses, summary.currency)} hint="No double counting" accent="red" />
          <StatCard label="Operating Profit" value={fmtCurrency(summary.operating_profit, summary.currency)} hint="Revenue - Expenses" accent={summary.operating_profit >= 0 ? 'green' : 'red'} />
          <StatCard label="Cash Collected" value={fmtCurrency(summary.cash_collected, summary.currency)} hint="Actual payments received" accent="green" />
          <StatCard label="Receivables (Total)" value={fmtCurrency(summary.accounts_receivable, summary.currency)} hint="Unpaid sale balances" accent="amber" />
        </div>
      )}

      <Card>
        <div className="px-5 py-3.5 border-b border-slate-100">
          <h2 className="text-sm font-semibold text-slate-900">Recorded Expenses ({expenses.length})</h2>
        </div>
        {expenses.length === 0 ? (
          <EmptyState title="No expenses in this period" description="Record operating expenses or link feed/health purchases automatically." />
        ) : (
          <TableWrap>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Description</th>
                  <th className="px-4 py-3">Vendor</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {expenses.map((e) => (
                  <tr key={e.id}>
                    <td className="px-4 py-3 tabular-nums">{e.expense_date}</td>
                    <td className="px-4 py-3"><Badge>{humanize(e.category)}</Badge></td>
                    <td className="px-4 py-3 font-medium">{e.description}</td>
                    <td className="px-4 py-3 text-slate-600">{e.vendor || '—'}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {e.source_type ? <Badge color="blue">{humanize(e.source_type)}</Badge> : 'Manual'}
                    </td>
                    <td className="px-4 py-3 text-right font-bold tabular-nums">{fmtCurrency(e.amount, summary?.currency)}</td>
                    <td className="px-4 py-3 text-right">
                      {isAdmin && !e.source_type && (
                        <button onClick={() => remove(e.id)} className="text-slate-400 hover:text-red-600" title="Delete expense">
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        )}
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="Record Operating Expense">
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required><input type="date" className={inputCls} value={form.expense_date} onChange={(e) => setForm({ ...form, expense_date: e.target.value })} required /></Field>
            <Field label="Category" required>
              <select className={inputCls} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="feed">Feed</option>
                <option value="health">Health / Vet</option>
                <option value="utilities">Utilities</option>
                <option value="labor">Labor</option>
                <option value="equipment">Equipment</option>
                <option value="bedding">Bedding</option>
                <option value="transport">Transport</option>
                <option value="maintenance">Maintenance</option>
                <option value="other">Other</option>
              </select>
            </Field>
          </div>
          <Field label="Description" required><input className={inputCls} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Amount" required><input type="number" step="0.01" min="0.01" className={inputCls} value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} required /></Field>
            <Field label="Vendor"><input className={inputCls} value={form.vendor} onChange={(e) => setForm({ ...form, vendor: e.target.value })} /></Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Expense</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
