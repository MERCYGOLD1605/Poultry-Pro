import React, { useEffect, useState } from 'react';
import { Plus, SlidersHorizontal } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtNumber, fmtPct, humanize, newEventId, todayISO } from '../lib/format';
import type { EggCollection, EggInventoryLedgerEntry, EggInventorySummary, Flock, Shed } from '../types';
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
  Tabs,
  inputCls,
} from '../components/ui';

export const EggsPage: React.FC = () => {
  const { isAdminOrManager } = useAuth();
  const [tab, setTab] = useState('collections');
  const [collections, setCollections] = useState<EggCollection[]>([]);
  const [summary, setSummary] = useState<EggInventorySummary | null>(null);
  const [ledger, setLedger] = useState<EggInventoryLedgerEntry[]>([]);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [sheds, setSheds] = useState<Shed[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);

  const [colOpen, setColOpen] = useState(false);
  const [adjOpen, setAdjOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const [colForm, setColForm] = useState({
    collection_date: todayISO(),
    flock_id: '',
    shed_id: '',
    morning_qty: '0',
    afternoon_qty: '0',
    evening_qty: '0',
    good_qty: '0',
    small_qty: '0',
    cracked_qty: '0',
    dirty_qty: '0',
    rejected_qty: '0',
    notes: '',
  });
  const [adjForm, setAdjForm] = useState({
    event_date: todayISO(),
    event_type: 'opening',
    quantity: '1',
    notes: '',
  });

  const shiftTotal = Number(colForm.morning_qty || 0) + Number(colForm.afternoon_qty || 0) + Number(colForm.evening_qty || 0);
  const qualityTotal =
    Number(colForm.good_qty || 0) +
    Number(colForm.small_qty || 0) +
    Number(colForm.cracked_qty || 0) +
    Number(colForm.dirty_qty || 0) +
    Number(colForm.rejected_qty || 0);
  const balanced = shiftTotal > 0 && shiftTotal === qualityTotal;

  const load = async () => {
    setLoading(true);
    try {
      const [c, s, l, f, sh] = await Promise.all([
        api.get<EggCollection[]>('/eggs/collections'),
        api.get<EggInventorySummary>('/eggs/inventory/summary'),
        api.get<EggInventoryLedgerEntry[]>('/eggs/inventory/ledger'),
        api.get<Flock[]>('/flocks'),
        api.get<Shed[]>('/sheds'),
      ]);
      setCollections(c);
      setSummary(s);
      setLedger(l);
      setFlocks(f);
      setSheds(sh);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load eggs data' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitCol = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/eggs/collections', {
        event_id: newEventId('egg'),
        collection_date: colForm.collection_date,
        flock_id: Number(colForm.flock_id),
        shed_id: Number(colForm.shed_id),
        morning_qty: Number(colForm.morning_qty),
        afternoon_qty: Number(colForm.afternoon_qty),
        evening_qty: Number(colForm.evening_qty),
        good_qty: Number(colForm.good_qty),
        small_qty: Number(colForm.small_qty),
        cracked_qty: Number(colForm.cracked_qty),
        dirty_qty: Number(colForm.dirty_qty),
        rejected_qty: Number(colForm.rejected_qty),
        notes: colForm.notes,
      });
      setColOpen(false);
      setMsg({ type: 'success', text: 'Egg collection recorded and inventory updated.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to record collection' });
    } finally {
      setSaving(false);
    }
  };

  const submitAdj = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/eggs/inventory/adjust', {
        event_id: newEventId('eggadj'),
        event_date: adjForm.event_date,
        event_type: adjForm.event_type,
        quantity: Number(adjForm.quantity),
        notes: adjForm.notes,
      });
      setAdjOpen(false);
      setMsg({ type: 'success', text: 'Egg inventory adjustment posted.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Adjustment failed' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && !summary) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Eggs & Inventory"
        subtitle="Daily shift collections with strict quality reconciliation and nonnegative usable egg stock."
        actions={
          <>
            {isAdminOrManager && (
              <Button variant="secondary" onClick={() => setAdjOpen(true)}>
                <SlidersHorizontal className="w-4 h-4" /> Adjust Stock
              </Button>
            )}
            <Button onClick={() => setColOpen(true)} disabled={flocks.length === 0}>
              <Plus className="w-4 h-4" /> Record Collection
            </Button>
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
          <StatCard label="Available Usable Eggs" value={fmtNumber(summary.available_eggs)} accent="green" />
          <StatCard label="Collected Usable" value={fmtNumber(summary.total_collected_usable)} accent="blue" />
          <StatCard label="Collected Rejected" value={fmtNumber(summary.total_collected_rejected)} hint="Excluded from sellable stock" accent="red" />
          <StatCard label="Sold / Hatchery Set" value={`${fmtNumber(summary.total_sold)} / ${fmtNumber(summary.total_hatchery_set)}`} accent="amber" />
        </div>
      )}

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { key: 'collections', label: `Daily Collections (${collections.length})` },
          { key: 'ledger', label: `Inventory Ledger (${ledger.length})` },
        ]}
      />

      {tab === 'collections' && (
        <Card>
          {collections.length === 0 ? (
            <EmptyState title="No egg collections yet" description="Record morning, afternoon, and evening collections to track production and hen-day %." />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Flock / Shed</th>
                    <th className="px-4 py-3 text-right">M / A / E</th>
                    <th className="px-4 py-3 text-right">Total</th>
                    <th className="px-4 py-3 text-right">Usable</th>
                    <th className="px-4 py-3 text-right">Rejected</th>
                    <th className="px-4 py-3 text-right">Laying Hens</th>
                    <th className="px-4 py-3 text-right">Hen-Day %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {collections.map((c) => (
                    <tr key={c.id}>
                      <td className="px-4 py-3 tabular-nums">{c.collection_date}</td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{c.flock_name}</div>
                        <div className="text-xs text-slate-500">{c.shed_name}</div>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums text-xs text-slate-600">
                        {c.morning_qty} / {c.afternoon_qty} / {c.evening_qty}
                      </td>
                      <td className="px-4 py-3 text-right font-bold tabular-nums">{c.total_qty}</td>
                      <td className="px-4 py-3 text-right text-emerald-700 font-medium tabular-nums">{c.usable_qty}</td>
                      <td className="px-4 py-3 text-right text-red-600 tabular-nums">{c.rejected_qty}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{c.laying_hens_on_date}</td>
                      <td className="px-4 py-3 text-right">
                        <Badge color={c.hen_day_pct === null ? 'slate' : 'green'}>
                          {fmtPct(c.hen_day_pct)}
                        </Badge>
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
            <EmptyState title="Egg inventory ledger is empty" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Event Type</th>
                    <th className="px-4 py-3 text-right">Quantity</th>
                    <th className="px-4 py-3 text-right">Usable Delta</th>
                    <th className="px-4 py-3">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ledger.map((l) => (
                    <tr key={l.id}>
                      <td className="px-4 py-3 tabular-nums">{l.event_date}</td>
                      <td className="px-4 py-3">
                        <Badge color={l.quantity_delta > 0 ? 'green' : l.quantity_delta < 0 ? 'red' : 'slate'}>
                          {humanize(l.event_type)}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">{l.quantity}</td>
                      <td className={`px-4 py-3 text-right font-bold tabular-nums ${l.quantity_delta > 0 ? 'text-emerald-700' : l.quantity_delta < 0 ? 'text-red-600' : 'text-slate-400'}`}>
                        {l.quantity_delta > 0 ? `+${l.quantity_delta}` : l.quantity_delta}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500">{l.notes || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      <Modal open={colOpen} onClose={() => setColOpen(false)} title="Record Egg Collection" maxWidth="max-w-xl">
        <form onSubmit={submitCol} className="space-y-4">
          <div className="grid grid-cols-3 gap-3">
            <Field label="Date" required>
              <input type="date" className={inputCls} value={colForm.collection_date} onChange={(e) => setColForm({ ...colForm, collection_date: e.target.value })} required />
            </Field>
            <Field label="Flock" required>
              <select className={inputCls} value={colForm.flock_id} onChange={(e) => setColForm({ ...colForm, flock_id: e.target.value })} required>
                <option value="">Select...</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </Field>
            <Field label="Shed" required>
              <select className={inputCls} value={colForm.shed_id} onChange={(e) => setColForm({ ...colForm, shed_id: e.target.value })} required>
                <option value="">Select...</option>
                {sheds.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
          </div>

          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <div className="text-xs font-semibold text-slate-700 mb-2">Collection by Shift (Total: {shiftTotal})</div>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Morning">
                <input type="number" min={0} className={inputCls} value={colForm.morning_qty} onChange={(e) => setColForm({ ...colForm, morning_qty: e.target.value })} />
              </Field>
              <Field label="Afternoon">
                <input type="number" min={0} className={inputCls} value={colForm.afternoon_qty} onChange={(e) => setColForm({ ...colForm, afternoon_qty: e.target.value })} />
              </Field>
              <Field label="Evening">
                <input type="number" min={0} className={inputCls} value={colForm.evening_qty} onChange={(e) => setColForm({ ...colForm, evening_qty: e.target.value })} />
              </Field>
            </div>
          </div>

          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-slate-700">Quality Breakdown (Total: {qualityTotal})</span>
              <Badge color={balanced ? 'green' : 'red'}>
                {balanced ? 'Reconciled' : `Diff: ${qualityTotal - shiftTotal}`}
              </Badge>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
              <Field label="Good">
                <input type="number" min={0} className={inputCls} value={colForm.good_qty} onChange={(e) => setColForm({ ...colForm, good_qty: e.target.value })} />
              </Field>
              <Field label="Small">
                <input type="number" min={0} className={inputCls} value={colForm.small_qty} onChange={(e) => setColForm({ ...colForm, small_qty: e.target.value })} />
              </Field>
              <Field label="Cracked">
                <input type="number" min={0} className={inputCls} value={colForm.cracked_qty} onChange={(e) => setColForm({ ...colForm, cracked_qty: e.target.value })} />
              </Field>
              <Field label="Dirty">
                <input type="number" min={0} className={inputCls} value={colForm.dirty_qty} onChange={(e) => setColForm({ ...colForm, dirty_qty: e.target.value })} />
              </Field>
              <Field label="Rejected">
                <input type="number" min={0} className={inputCls} value={colForm.rejected_qty} onChange={(e) => setColForm({ ...colForm, rejected_qty: e.target.value })} />
              </Field>
            </div>
          </div>

          <Field label="Notes">
            <input className={inputCls} value={colForm.notes} onChange={(e) => setColForm({ ...colForm, notes: e.target.value })} />
          </Field>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setColOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving} disabled={!balanced}>Save Collection</Button>
          </div>
        </form>
      </Modal>

      <Modal open={adjOpen} onClose={() => setAdjOpen(false)} title="Adjust Egg Inventory">
        <form onSubmit={submitAdj} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required>
              <input type="date" className={inputCls} value={adjForm.event_date} onChange={(e) => setAdjForm({ ...adjForm, event_date: e.target.value })} required />
            </Field>
            <Field label="Adjustment Type" required>
              <select className={inputCls} value={adjForm.event_type} onChange={(e) => setAdjForm({ ...adjForm, event_type: e.target.value })}>
                <option value="opening">Opening Stock (+)</option>
                <option value="adjustment_in">Adjustment In (+)</option>
                <option value="adjustment_out">Adjustment Out (-)</option>
                <option value="spoilage">Spoilage (-)</option>
                <option value="breakage">Breakage (-)</option>
                <option value="other_removal">Other Removal (-)</option>
              </select>
            </Field>
          </div>
          <Field label="Quantity" required>
            <input type="number" min={1} className={inputCls} value={adjForm.quantity} onChange={(e) => setAdjForm({ ...adjForm, quantity: e.target.value })} required />
          </Field>
          <Field label="Notes">
            <input className={inputCls} value={adjForm.notes} onChange={(e) => setAdjForm({ ...adjForm, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setAdjOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Post Adjustment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
