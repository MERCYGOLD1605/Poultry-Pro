import React, { useEffect, useState } from 'react';
import { Plus, CheckCircle } from 'lucide-react';
import { api } from '../lib/api';
import { fmtPct, humanize, newEventId, todayISO } from '../lib/format';
import type { Flock, HatcheryBatch, Shed } from '../types';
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
  inputCls,
} from '../components/ui';

export const HatcheryPage: React.FC = () => {
  const [batches, setBatches] = useState<HatcheryBatch[]>([]);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [sheds, setSheds] = useState<Shed[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [completeBatch, setCompleteBatch] = useState<HatcheryBatch | null>(null);

  const [form, setForm] = useState({
    batch_code: '',
    set_date: todayISO(),
    expected_hatch_date: '',
    source_flock_id: '',
    eggs_set: '',
    deduct_from_egg_stock: true,
    notes: '',
  });
  const [outForm, setOutForm] = useState({
    actual_hatch_date: todayISO(),
    fertile_eggs: '0',
    hatched_chicks: '0',
    unhatched_eggs: '0',
    culled_chicks: '0',
    destination_shed_id: '',
    destination_flock_id: '',
    notes: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [b, f, s] = await Promise.all([
        api.get<HatcheryBatch[]>('/hatchery/batches'),
        api.get<Flock[]>('/flocks'),
        api.get<Shed[]>('/sheds'),
      ]);
      setBatches(b);
      setFlocks(f);
      setSheds(s);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load hatchery' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/hatchery/batches', {
        event_id: newEventId('hb'),
        batch_code: form.batch_code,
        set_date: form.set_date,
        expected_hatch_date: form.expected_hatch_date,
        source_flock_id: form.source_flock_id ? Number(form.source_flock_id) : null,
        eggs_set: Number(form.eggs_set),
        deduct_from_egg_stock: form.deduct_from_egg_stock,
        notes: form.notes,
      });
      setCreateOpen(false);
      setMsg({ type: 'success', text: 'Incubation batch created.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to create batch' });
    } finally {
      setSaving(false);
    }
  };

  const submitComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!completeBatch) return;
    setSaving(true);
    setMsg(null);
    try {
      await api.post(`/hatchery/batches/${completeBatch.id}/complete`, {
        event_id: newEventId('hc'),
        actual_hatch_date: outForm.actual_hatch_date,
        fertile_eggs: Number(outForm.fertile_eggs),
        hatched_chicks: Number(outForm.hatched_chicks),
        unhatched_eggs: Number(outForm.unhatched_eggs),
        culled_chicks: Number(outForm.culled_chicks),
        destination_shed_id: outForm.destination_shed_id ? Number(outForm.destination_shed_id) : null,
        destination_flock_id: outForm.destination_flock_id ? Number(outForm.destination_flock_id) : null,
        notes: outForm.notes,
      });
      setCompleteBatch(null);
      setMsg({ type: 'success', text: 'Hatch outcome recorded and surviving chicks posted to population ledger.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to complete batch' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && batches.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Hatchery"
        subtitle="Manage incubation batches, hatch rates, and automatic chick arrival entries in the population ledger."
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="w-4 h-4" /> New Incubation Batch
          </Button>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Card>
        {batches.length === 0 ? (
          <EmptyState title="No hatchery batches yet" description="Create an incubation batch to track eggs set and chick hatches." />
        ) : (
          <TableWrap>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Batch Code</th>
                  <th className="px-4 py-3">Set / Expected Hatch</th>
                  <th className="px-4 py-3 text-right">Eggs Set</th>
                  <th className="px-4 py-3 text-right">Hatched / Culled</th>
                  <th className="px-4 py-3 text-right">Hatch Rate</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batches.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-3 font-mono font-semibold">{b.batch_code}</td>
                    <td className="px-4 py-3 text-xs tabular-nums">
                      <div>Set: {b.set_date}</div>
                      <div className="text-slate-500">Exp: {b.expected_hatch_date}</div>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums font-medium">{b.eggs_set}</td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {b.status === 'hatched' ? `${b.hatched_chicks} / ${b.culled_chicks}` : '—'}
                    </td>
                    <td className="px-4 py-3 text-right">{fmtPct(b.hatch_rate_pct)}</td>
                    <td className="px-4 py-3">
                      <Badge color={b.status === 'hatched' ? 'green' : b.status === 'incubating' ? 'amber' : 'slate'}>
                        {humanize(b.status)}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {b.status === 'incubating' && (
                        <Button size="sm" variant="secondary" onClick={() => setCompleteBatch(b)}>
                          <CheckCircle className="w-3.5 h-3.5" /> Record Hatch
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

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="New Incubation Batch">
        <form onSubmit={submitCreate} className="space-y-3">
          <Field label="Batch Code" required>
            <input className={inputCls} value={form.batch_code} onChange={(e) => setForm({ ...form, batch_code: e.target.value })} placeholder="HB-2026-01" required />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Set Date" required><input type="date" className={inputCls} value={form.set_date} onChange={(e) => setForm({ ...form, set_date: e.target.value })} required /></Field>
            <Field label="Expected Hatch Date" required><input type="date" className={inputCls} value={form.expected_hatch_date} onChange={(e) => setForm({ ...form, expected_hatch_date: e.target.value })} required /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Eggs Set" required><input type="number" min={1} className={inputCls} value={form.eggs_set} onChange={(e) => setForm({ ...form, eggs_set: e.target.value })} required /></Field>
            <Field label="Source Flock">
              <select className={inputCls} value={form.source_flock_id} onChange={(e) => setForm({ ...form, source_flock_id: e.target.value })}>
                <option value="">Optional</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </Field>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input type="checkbox" checked={form.deduct_from_egg_stock} onChange={(e) => setForm({ ...form, deduct_from_egg_stock: e.target.checked })} />
            Deduct eggs set from available usable egg inventory
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Create Batch</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!completeBatch} onClose={() => setCompleteBatch(null)} title={`Record Hatch Outcome — ${completeBatch?.batch_code}`}>
        <form onSubmit={submitComplete} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Actual Hatch Date" required><input type="date" className={inputCls} value={outForm.actual_hatch_date} onChange={(e) => setOutForm({ ...outForm, actual_hatch_date: e.target.value })} required /></Field>
            <Field label="Fertile Eggs"><input type="number" min={0} className={inputCls} value={outForm.fertile_eggs} onChange={(e) => setOutForm({ ...outForm, fertile_eggs: e.target.value })} /></Field>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Hatched Chicks" required><input type="number" min={0} className={inputCls} value={outForm.hatched_chicks} onChange={(e) => setOutForm({ ...outForm, hatched_chicks: e.target.value })} required /></Field>
            <Field label="Culled Chicks"><input type="number" min={0} className={inputCls} value={outForm.culled_chicks} onChange={(e) => setOutForm({ ...outForm, culled_chicks: e.target.value })} /></Field>
            <Field label="Unhatched"><input type="number" min={0} className={inputCls} value={outForm.unhatched_eggs} onChange={(e) => setOutForm({ ...outForm, unhatched_eggs: e.target.value })} /></Field>
          </div>
          <Field label="Destination Shed (for surviving chicks)" required={Number(outForm.hatched_chicks) - Number(outForm.culled_chicks) > 0}>
            <select className={inputCls} value={outForm.destination_shed_id} onChange={(e) => setOutForm({ ...outForm, destination_shed_id: e.target.value })}>
              <option value="">Select shed...</option>
              {sheds.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          <Field label="Destination Flock (leave blank to auto-create)">
            <select className={inputCls} value={outForm.destination_flock_id} onChange={(e) => setOutForm({ ...outForm, destination_flock_id: e.target.value })}>
              <option value="">Auto-create new chick flock</option>
              {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
            </select>
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCompleteBatch(null)}>Cancel</Button>
            <Button type="submit" loading={saving}>Complete Batch</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
