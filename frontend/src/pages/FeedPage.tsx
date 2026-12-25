import React, { useEffect, useState } from 'react';
import { Plus, PackagePlus } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtNumber, humanize, newEventId, todayISO } from '../lib/format';
import type { FeedLedgerEntry, FeedProduct, Flock } from '../types';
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

export const FeedPage: React.FC = () => {
  const { isAdminOrManager } = useAuth();
  const [tab, setTab] = useState('products');
  const [products, setProducts] = useState<FeedProduct[]>([]);
  const [ledger, setLedger] = useState<FeedLedgerEntry[]>([]);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [prodOpen, setProdOpen] = useState(false);
  const [moveOpen, setMoveOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const [prodForm, setProdForm] = useState({
    name: '',
    category: 'layer',
    unit: 'kg',
    reorder_threshold: '50',
    unit_cost_default: '0',
    supplier: '',
    notes: '',
  });
  const [moveForm, setMoveForm] = useState({
    event_date: todayISO(),
    feed_product_id: '',
    event_type: 'purchase',
    quantity: '',
    unit_cost: '',
    flock_id: '',
    supplier: '',
    record_expense: true,
    payment_method: 'cash',
    notes: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [p, l, f] = await Promise.all([
        api.get<FeedProduct[]>('/feed/products'),
        api.get<FeedLedgerEntry[]>('/feed/ledger'),
        api.get<Flock[]>('/flocks'),
      ]);
      setProducts(p);
      setLedger(l);
      setFlocks(f);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load feed data' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitProd = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/feed/products', {
        ...prodForm,
        reorder_threshold: Number(prodForm.reorder_threshold),
        unit_cost_default: Number(prodForm.unit_cost_default),
      });
      setProdOpen(false);
      setProdForm({ name: '', category: 'layer', unit: 'kg', reorder_threshold: '50', unit_cost_default: '0', supplier: '', notes: '' });
      setMsg({ type: 'success', text: 'Feed product added.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to add product' });
    } finally {
      setSaving(false);
    }
  };

  const submitMove = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/feed/ledger', {
        event_id: newEventId('feed'),
        event_date: moveForm.event_date,
        feed_product_id: Number(moveForm.feed_product_id),
        event_type: moveForm.event_type,
        quantity: Number(moveForm.quantity),
        unit_cost: Number(moveForm.unit_cost || 0),
        flock_id: moveForm.flock_id ? Number(moveForm.flock_id) : null,
        supplier: moveForm.supplier,
        record_expense: moveForm.event_type === 'purchase' ? moveForm.record_expense : false,
        payment_method: moveForm.payment_method,
        notes: moveForm.notes,
      });
      setMoveOpen(false);
      setMsg({ type: 'success', text: 'Feed stock movement recorded.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to record movement' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && products.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Feed Management"
        subtitle="Track purchases, consumption, wastage, adjustments, and low-stock reorder thresholds."
        actions={
          <>
            <Button variant="secondary" onClick={() => setMoveOpen(true)} disabled={products.length === 0}>
              <Plus className="w-4 h-4" /> Record Movement
            </Button>
            {isAdminOrManager && (
              <Button onClick={() => setProdOpen(true)}>
                <PackagePlus className="w-4 h-4" /> Add Feed Product
              </Button>
            )}
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { key: 'products', label: `Feed Products (${products.length})` },
          { key: 'ledger', label: `Stock Ledger (${ledger.length})` },
        ]}
      />

      {tab === 'products' && (
        <Card>
          {products.length === 0 ? (
            <EmptyState title="No feed products yet" description="Add feed products such as Starter Crumble or Layer Mash to manage stock." />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3 text-right">On Hand</th>
                    <th className="px-4 py-3 text-right">Reorder At</th>
                    <th className="px-4 py-3">Supplier</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {products.map((p) => (
                    <tr key={p.id}>
                      <td className="px-4 py-3 font-semibold text-slate-900">{p.name}</td>
                      <td className="px-4 py-3"><Badge color="blue">{humanize(p.category)}</Badge></td>
                      <td className="px-4 py-3 text-right font-bold tabular-nums">{fmtNumber(p.on_hand, 1)} {p.unit}</td>
                      <td className="px-4 py-3 text-right text-slate-600 tabular-nums">{fmtNumber(p.reorder_threshold, 1)} {p.unit}</td>
                      <td className="px-4 py-3 text-slate-500">{p.supplier || '—'}</td>
                      <td className="px-4 py-3">
                        <Badge color={p.is_low_stock ? 'amber' : 'green'}>{p.is_low_stock ? 'Low Stock' : 'Healthy'}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === 'ledger' && (
        <Card>
          {ledger.length === 0 ? (
            <EmptyState title="Feed ledger is empty" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3 text-right">Delta</th>
                    <th className="px-4 py-3 text-right">Total Cost</th>
                    <th className="px-4 py-3">Flock / Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ledger.map((l) => (
                    <tr key={l.id}>
                      <td className="px-4 py-3 tabular-nums">{l.event_date}</td>
                      <td className="px-4 py-3 font-medium">{l.feed_product_name}</td>
                      <td className="px-4 py-3">
                        <Badge color={l.quantity_delta > 0 ? 'green' : 'red'}>{humanize(l.event_type)}</Badge>
                      </td>
                      <td className={`px-4 py-3 text-right font-bold tabular-nums ${l.quantity_delta > 0 ? 'text-emerald-700' : 'text-red-600'}`}>
                        {l.quantity_delta > 0 ? `+${l.quantity_delta}` : l.quantity_delta} {l.unit}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">{l.total_cost > 0 ? l.total_cost.toFixed(2) : '—'}</td>
                      <td className="px-4 py-3 text-xs text-slate-500">{l.flock_name ? `${l.flock_name} · ` : ''}{l.notes || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      <Modal open={prodOpen} onClose={() => setProdOpen(false)} title="Add Feed Product">
        <form onSubmit={submitProd} className="space-y-3">
          <Field label="Product Name" required>
            <input className={inputCls} value={prodForm.name} onChange={(e) => setProdForm({ ...prodForm, name: e.target.value })} required />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Category">
              <select className={inputCls} value={prodForm.category} onChange={(e) => setProdForm({ ...prodForm, category: e.target.value })}>
                <option value="starter">Starter</option>
                <option value="grower">Grower</option>
                <option value="layer">Layer</option>
                <option value="finisher">Finisher</option>
                <option value="supplement">Supplement</option>
                <option value="other">Other</option>
              </select>
            </Field>
            <Field label="Unit">
              <select className={inputCls} value={prodForm.unit} onChange={(e) => setProdForm({ ...prodForm, unit: e.target.value })}>
                <option value="kg">kg</option>
                <option value="bag">bag</option>
                <option value="ton">ton</option>
                <option value="lb">lb</option>
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Reorder Threshold" required>
              <input type="number" step="0.1" min="0" className={inputCls} value={prodForm.reorder_threshold} onChange={(e) => setProdForm({ ...prodForm, reorder_threshold: e.target.value })} required />
            </Field>
            <Field label="Default Unit Cost">
              <input type="number" step="0.01" min="0" className={inputCls} value={prodForm.unit_cost_default} onChange={(e) => setProdForm({ ...prodForm, unit_cost_default: e.target.value })} />
            </Field>
          </div>
          <Field label="Default Supplier">
            <input className={inputCls} value={prodForm.supplier} onChange={(e) => setProdForm({ ...prodForm, supplier: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setProdOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Product</Button>
          </div>
        </form>
      </Modal>

      <Modal open={moveOpen} onClose={() => setMoveOpen(false)} title="Record Feed Movement">
        <form onSubmit={submitMove} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required>
              <input type="date" className={inputCls} value={moveForm.event_date} onChange={(e) => setMoveForm({ ...moveForm, event_date: e.target.value })} required />
            </Field>
            <Field label="Movement Type" required>
              <select className={inputCls} value={moveForm.event_type} onChange={(e) => setMoveForm({ ...moveForm, event_type: e.target.value })}>
                <option value="purchase">Purchase (+)</option>
                <option value="opening">Opening Stock (+)</option>
                <option value="consumption">Consumption (-)</option>
                <option value="wastage">Wastage (-)</option>
                {isAdminOrManager && <option value="adjustment_in">Adjustment In (+)</option>}
                {isAdminOrManager && <option value="adjustment_out">Adjustment Out (-)</option>}
              </select>
            </Field>
          </div>
          <Field label="Feed Product" required>
            <select className={inputCls} value={moveForm.feed_product_id} onChange={(e) => setMoveForm({ ...moveForm, feed_product_id: e.target.value })} required>
              <option value="">Select product...</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>{p.name} ({p.on_hand} {p.unit} on hand)</option>
              ))}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Quantity" required>
              <input type="number" step="0.01" min="0.01" className={inputCls} value={moveForm.quantity} onChange={(e) => setMoveForm({ ...moveForm, quantity: e.target.value })} required />
            </Field>
            {moveForm.event_type === 'purchase' ? (
              <Field label="Unit Cost">
                <input type="number" step="0.01" min="0" className={inputCls} value={moveForm.unit_cost} onChange={(e) => setMoveForm({ ...moveForm, unit_cost: e.target.value })} />
              </Field>
            ) : (
              <Field label="Flock (optional)">
                <select className={inputCls} value={moveForm.flock_id} onChange={(e) => setMoveForm({ ...moveForm, flock_id: e.target.value })}>
                  <option value="">General</option>
                  {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
                </select>
              </Field>
            )}
          </div>
          {moveForm.event_type === 'purchase' && (
            <label className="flex items-center gap-2 text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded-lg p-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={moveForm.record_expense}
                onChange={(e) => setMoveForm({ ...moveForm, record_expense: e.target.checked })}
                className="rounded border-slate-300 text-brand-700"
              />
              <span>Automatically record linked expense in Finance (prevents double counting).</span>
            </label>
          )}
          <Field label="Notes">
            <input className={inputCls} value={moveForm.notes} onChange={(e) => setMoveForm({ ...moveForm, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setMoveOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Post Movement</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
