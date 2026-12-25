import React, { useEffect, useState } from 'react';
import { Plus, UserPlus, Banknote } from 'lucide-react';
import { api } from '../lib/api';
import { fmtCurrency, humanize, newEventId, todayISO } from '../lib/format';
import type { Customer, Flock, Payment, Sale, Shed } from '../types';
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
  TableWrap,
  Tabs,
  inputCls,
} from '../components/ui';

export const SalesPage: React.FC = () => {
  const [tab, setTab] = useState('sales');
  const [sales, setSales] = useState<Sale[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [sheds, setSheds] = useState<Shed[]>([]);
  const [currency, setCurrency] = useState('USD');
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const [saleOpen, setSaleOpen] = useState(false);
  const [custOpen, setCustOpen] = useState(false);
  const [paySale, setPaySale] = useState<Sale | null>(null);

  const [sForm, setSForm] = useState({
    sale_date: todayISO(),
    customer_id: '',
    customer_name: '',
    sale_type: 'eggs' as 'eggs' | 'birds' | 'other',
    flock_id: '',
    shed_id: '',
    quantity: '',
    unit_price: '',
    discount: '0',
    initial_payment_amount: '0',
    payment_method: 'cash',
    notes: '',
  });
  const [cForm, setCForm] = useState({ name: '', phone: '', email: '', address: '', notes: '' });
  const [pForm, setPForm] = useState({ payment_date: todayISO(), amount: '', method: 'cash', reference: '', notes: '' });

  const load = async () => {
    setLoading(true);
    try {
      const [sa, cu, pa, fl, sh, st] = await Promise.all([
        api.get<Sale[]>('/sales'),
        api.get<Customer[]>('/customers'),
        api.get<Payment[]>('/payments'),
        api.get<Flock[]>('/flocks'),
        api.get<Shed[]>('/sheds'),
        api.get<{ currency: string }>('/admin/settings'),
      ]);
      setSales(sa);
      setCustomers(cu);
      setPayments(pa);
      setFlocks(fl);
      setSheds(sh);
      setCurrency(st.currency);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load sales' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitSale = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/sales', {
        event_id: newEventId('sale'),
        sale_date: sForm.sale_date,
        customer_id: sForm.customer_id ? Number(sForm.customer_id) : null,
        customer_name: sForm.customer_name || null,
        sale_type: sForm.sale_type,
        flock_id: sForm.sale_type === 'birds' ? Number(sForm.flock_id) : null,
        shed_id: sForm.sale_type === 'birds' ? Number(sForm.shed_id) : null,
        quantity: Number(sForm.quantity),
        unit_price: Number(sForm.unit_price),
        discount: Number(sForm.discount || 0),
        initial_payment_amount: Number(sForm.initial_payment_amount || 0),
        payment_method: sForm.payment_method,
        notes: sForm.notes,
      });
      setSaleOpen(false);
      setMsg({ type: 'success', text: 'Sale recorded and stock reconciled atomically.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to record sale' });
    } finally {
      setSaving(false);
    }
  };

  const submitCust = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/customers', cForm);
      setCustOpen(false);
      setCForm({ name: '', phone: '', email: '', address: '', notes: '' });
      setMsg({ type: 'success', text: 'Customer added.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to add customer' });
    } finally {
      setSaving(false);
    }
  };

  const submitPay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!paySale) return;
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/payments', {
        event_id: newEventId('pay'),
        sale_id: paySale.id,
        payment_date: pForm.payment_date,
        amount: Number(pForm.amount),
        method: pForm.method,
        reference: pForm.reference,
        notes: pForm.notes,
      });
      setPaySale(null);
      setMsg({ type: 'success', text: 'Payment recorded.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Payment failed' });
    } finally {
      setSaving(false);
    }
  };

  const netPreview = Math.max(0, Number(sForm.quantity || 0) * Number(sForm.unit_price || 0) - Number(sForm.discount || 0));

  if (loading && sales.length === 0 && customers.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Sales & Customers"
        subtitle="Egg and bird sales with atomic inventory reconciliation and partial/full payment tracking."
        actions={
          <>
            <Button variant="secondary" onClick={() => setCustOpen(true)}>
              <UserPlus className="w-4 h-4" /> Add Customer
            </Button>
            <Button onClick={() => setSaleOpen(true)}>
              <Plus className="w-4 h-4" /> New Sale
            </Button>
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { key: 'sales', label: `Sales (${sales.length})` },
          { key: 'payments', label: `Payments (${payments.length})` },
          { key: 'customers', label: `Customers (${customers.length})` },
        ]}
      />

      {tab === 'sales' && (
        <Card>
          {sales.length === 0 ? (
            <EmptyState title="No sales recorded yet" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Sale # / Date</th>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Item</th>
                    <th className="px-4 py-3 text-right">Net Amount</th>
                    <th className="px-4 py-3 text-right">Paid / Due</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sales.map((s) => (
                    <tr key={s.id}>
                      <td className="px-4 py-3">
                        <div className="font-mono text-xs font-semibold">{s.sale_number}</div>
                        <div className="text-xs text-slate-500">{s.sale_date}</div>
                      </td>
                      <td className="px-4 py-3 font-medium">{s.customer_name_snapshot}</td>
                      <td className="px-4 py-3 text-xs">
                        <Badge color="blue">{humanize(s.sale_type)}</Badge>{' '}
                        <span className="font-medium ml-1">{s.quantity}</span>
                      </td>
                      <td className="px-4 py-3 text-right font-semibold tabular-nums">{fmtCurrency(s.net_amount, currency)}</td>
                      <td className="px-4 py-3 text-right tabular-nums text-xs">
                        <div className="text-emerald-700 font-medium">{fmtCurrency(s.amount_paid, currency)}</div>
                        <div className="text-slate-500">Due: {fmtCurrency(s.balance_due, currency)}</div>
                      </td>
                      <td className="px-4 py-3">
                        <Badge color={s.payment_status === 'paid' ? 'green' : s.payment_status === 'partial' ? 'amber' : 'red'}>
                          {humanize(s.payment_status)}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {s.balance_due > 0 && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setPaySale(s);
                              setPForm({ ...pForm, amount: String(s.balance_due) });
                            }}
                          >
                            <Banknote className="w-3.5 h-3.5" /> Pay
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === 'payments' && (
        <Card>
          {payments.length === 0 ? (
            <EmptyState title="No payments recorded yet" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Sale #</th>
                    <th className="px-4 py-3">Method</th>
                    <th className="px-4 py-3 text-right">Amount</th>
                    <th className="px-4 py-3">Reference</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {payments.map((p) => (
                    <tr key={p.id}>
                      <td className="px-4 py-3 tabular-nums">{p.payment_date}</td>
                      <td className="px-4 py-3 font-mono text-xs">{p.sale_number}</td>
                      <td className="px-4 py-3"><Badge>{humanize(p.method)}</Badge></td>
                      <td className="px-4 py-3 text-right font-bold text-emerald-700 tabular-nums">{fmtCurrency(p.amount, currency)}</td>
                      <td className="px-4 py-3 text-xs text-slate-500">{p.reference || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === 'customers' && (
        <Card>
          {customers.length === 0 ? (
            <EmptyState title="No customers added yet" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Phone</th>
                    <th className="px-4 py-3">Email</th>
                    <th className="px-4 py-3">Address</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {customers.map((c) => (
                    <tr key={c.id}>
                      <td className="px-4 py-3 font-medium">{c.name}</td>
                      <td className="px-4 py-3 text-slate-600">{c.phone || '—'}</td>
                      <td className="px-4 py-3 text-slate-600">{c.email || '—'}</td>
                      <td className="px-4 py-3 text-xs text-slate-500">{c.address || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      <Modal open={saleOpen} onClose={() => setSaleOpen(false)} title="Record Sale">
        <form onSubmit={submitSale} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required><input type="date" className={inputCls} value={sForm.sale_date} onChange={(e) => setSForm({ ...sForm, sale_date: e.target.value })} required /></Field>
            <Field label="Sale Type" required>
              <select className={inputCls} value={sForm.sale_type} onChange={(e) => setSForm({ ...sForm, sale_type: e.target.value as 'eggs' | 'birds' | 'other' })}>
                <option value="eggs">Eggs</option>
                <option value="birds">Live Birds</option>
                <option value="other">Other</option>
              </select>
            </Field>
          </div>
          <Field label="Customer">
            <select className={inputCls} value={sForm.customer_id} onChange={(e) => setSForm({ ...sForm, customer_id: e.target.value })}>
              <option value="">Walk-in Customer</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          {sForm.sale_type === 'birds' && (
            <div className="grid grid-cols-2 gap-3">
              <Field label="Flock" required>
                <select className={inputCls} value={sForm.flock_id} onChange={(e) => setSForm({ ...sForm, flock_id: e.target.value })} required>
                  <option value="">Select flock...</option>
                  {flocks.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.live_birds})</option>)}
                </select>
              </Field>
              <Field label="Shed" required>
                <select className={inputCls} value={sForm.shed_id} onChange={(e) => setSForm({ ...sForm, shed_id: e.target.value })} required>
                  <option value="">Select shed...</option>
                  {sheds.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.current_occupancy})</option>)}
                </select>
              </Field>
            </div>
          )}
          <div className="grid grid-cols-3 gap-3">
            <Field label="Quantity" required><input type="number" min={1} className={inputCls} value={sForm.quantity} onChange={(e) => setSForm({ ...sForm, quantity: e.target.value })} required /></Field>
            <Field label="Unit Price" required><input type="number" step="0.01" min="0" className={inputCls} value={sForm.unit_price} onChange={(e) => setSForm({ ...sForm, unit_price: e.target.value })} required /></Field>
            <Field label="Discount"><input type="number" step="0.01" min="0" className={inputCls} value={sForm.discount} onChange={(e) => setSForm({ ...sForm, discount: e.target.value })} /></Field>
          </div>
          <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 flex justify-between text-sm">
            <span className="font-medium text-emerald-800">Net Sale Amount</span>
            <span className="font-bold text-brand-700">{fmtCurrency(netPreview, currency)}</span>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Initial Payment Received"><input type="number" step="0.01" min="0" className={inputCls} value={sForm.initial_payment_amount} onChange={(e) => setSForm({ ...sForm, initial_payment_amount: e.target.value })} /></Field>
            <Field label="Method">
              <select className={inputCls} value={sForm.payment_method} onChange={(e) => setSForm({ ...sForm, payment_method: e.target.value })}>
                <option value="cash">Cash</option>
                <option value="bank_transfer">Bank Transfer</option>
                <option value="card">Card</option>
                <option value="mobile_money">Mobile Money</option>
                <option value="cheque">Cheque</option>
              </select>
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setSaleOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Record Sale</Button>
          </div>
        </form>
      </Modal>

      <Modal open={custOpen} onClose={() => setCustOpen(false)} title="Add Customer">
        <form onSubmit={submitCust} className="space-y-3">
          <Field label="Customer Name" required><input className={inputCls} value={cForm.name} onChange={(e) => setCForm({ ...cForm, name: e.target.value })} required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Phone"><input className={inputCls} value={cForm.phone} onChange={(e) => setCForm({ ...cForm, phone: e.target.value })} /></Field>
            <Field label="Email"><input type="email" className={inputCls} value={cForm.email} onChange={(e) => setCForm({ ...cForm, email: e.target.value })} /></Field>
          </div>
          <Field label="Address"><input className={inputCls} value={cForm.address} onChange={(e) => setCForm({ ...cForm, address: e.target.value })} /></Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCustOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Customer</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!paySale} onClose={() => setPaySale(null)} title={`Record Payment — ${paySale?.sale_number}`}>
        <form onSubmit={submitPay} className="space-y-3">
          <div className="text-xs text-slate-600 bg-slate-50 rounded-lg p-2.5">
            Balance remaining: <strong>{fmtCurrency(paySale?.balance_due || 0, currency)}</strong>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required><input type="date" className={inputCls} value={pForm.payment_date} onChange={(e) => setPForm({ ...pForm, payment_date: e.target.value })} required /></Field>
            <Field label="Amount" required><input type="number" step="0.01" min="0.01" max={paySale?.balance_due} className={inputCls} value={pForm.amount} onChange={(e) => setPForm({ ...pForm, amount: e.target.value })} required /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Method">
              <select className={inputCls} value={pForm.method} onChange={(e) => setPForm({ ...pForm, method: e.target.value })}>
                <option value="cash">Cash</option>
                <option value="bank_transfer">Bank Transfer</option>
                <option value="card">Card</option>
                <option value="mobile_money">Mobile Money</option>
                <option value="cheque">Cheque</option>
              </select>
            </Field>
            <Field label="Reference"><input className={inputCls} value={pForm.reference} onChange={(e) => setPForm({ ...pForm, reference: e.target.value })} /></Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setPaySale(null)}>Cancel</Button>
            <Button type="submit" loading={saving}>Post Payment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
