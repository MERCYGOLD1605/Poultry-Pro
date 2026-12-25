import React, { useEffect, useState } from 'react';
import { Plus, ArrowLeftRight } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { newEventId, todayISO } from '../lib/format';
import type { Flock, Shed } from '../types';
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
  inputCls,
} from '../components/ui';

export const ShedsPage: React.FC = () => {
  const { isAdminOrManager } = useAuth();
  const [sheds, setSheds] = useState<Shed[]>([]);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [transferOpen, setTransferOpen] = useState(false);
  const [form, setForm] = useState({ name: '', code: '', shed_type: 'layer', capacity: '500', notes: '' });
  const [xfer, setXfer] = useState({
    event_date: todayISO(),
    flock_id: '',
    from_shed_id: '',
    to_shed_id: '',
    quantity: '',
    notes: '',
  });
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [s, f] = await Promise.all([api.get<Shed[]>('/sheds'), api.get<Flock[]>('/flocks')]);
      setSheds(s);
      setFlocks(f);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load sheds' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/sheds', {
        ...form,
        capacity: Number(form.capacity),
      });
      setCreateOpen(false);
      setForm({ name: '', code: '', shed_type: 'layer', capacity: '500', notes: '' });
      setMsg({ type: 'success', text: 'Shed created successfully.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to create shed' });
    } finally {
      setSaving(false);
    }
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      const res = await api.post<{ message: string }>('/population-ledger/transfer', {
        event_id: newEventId('xfer'),
        event_date: xfer.event_date,
        flock_id: Number(xfer.flock_id),
        from_shed_id: Number(xfer.from_shed_id),
        to_shed_id: Number(xfer.to_shed_id),
        quantity: Number(xfer.quantity),
        notes: xfer.notes,
      });
      setTransferOpen(false);
      setMsg({ type: 'success', text: res.message });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Transfer failed' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && sheds.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Sheds & Capacity"
        subtitle="Manage housing capacity, live occupancy, and internal shed transfers (farm total stays unchanged)."
        actions={
          <>
            <Button variant="secondary" onClick={() => setTransferOpen(true)} disabled={sheds.length < 2 || flocks.length === 0}>
              <ArrowLeftRight className="w-4 h-4" /> Transfer Birds
            </Button>
            {isAdminOrManager && (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="w-4 h-4" /> Add Shed
              </Button>
            )}
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      {sheds.length === 0 ? (
        <Card>
          <EmptyState
            title="No sheds yet"
            description="Create your first poultry shed to track capacity and register flocks."
            action={
              isAdminOrManager ? (
                <Button onClick={() => setCreateOpen(true)}>
                  <Plus className="w-4 h-4" /> Create Shed
                </Button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {sheds.map((s) => {
            const pct = Math.min(100, s.utilization_pct);
            return (
              <Card key={s.id} className="p-5">
                <div className="flex items-start justify-between gap-2 mb-3">
                  <div>
                    <h3 className="text-base font-semibold text-slate-900">{s.name}</h3>
                    <p className="text-xs text-slate-500">
                      Code: {s.code} · Type: {s.shed_type}
                    </p>
                  </div>
                  <Badge color={s.is_active ? 'green' : 'slate'}>
                    {s.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                </div>

                <div className="grid grid-cols-3 gap-2 text-center bg-slate-50 rounded-lg p-3 mb-3">
                  <div>
                    <div className="text-lg font-bold text-slate-900 tabular-nums">{s.current_occupancy}</div>
                    <div className="text-[11px] text-slate-500">Occupied</div>
                  </div>
                  <div>
                    <div className="text-lg font-bold text-brand-700 tabular-nums">{s.available_capacity}</div>
                    <div className="text-[11px] text-slate-500">Available</div>
                  </div>
                  <div>
                    <div className="text-lg font-bold text-slate-700 tabular-nums">{s.capacity}</div>
                    <div className="text-[11px] text-slate-500">Capacity</div>
                  </div>
                </div>

                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-500">Utilization</span>
                  <span className="font-medium">{s.utilization_pct.toFixed(1)}%</span>
                </div>
                <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      pct >= 95 ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-brand-600'
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                {s.notes && <p className="text-xs text-slate-500 mt-3">{s.notes}</p>}
              </Card>
            );
          })}
        </div>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Poultry Shed">
        <form onSubmit={handleCreate} className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Shed Name" required>
              <input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
            </Field>
            <Field label="Shed Code" required>
              <input className={inputCls} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="SH-A" required />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Shed Type">
              <select className={inputCls} value={form.shed_type} onChange={(e) => setForm({ ...form, shed_type: e.target.value })}>
                <option value="layer">Layer House</option>
                <option value="brooder">Brooder House</option>
                <option value="grower">Grower House</option>
                <option value="general">General</option>
              </select>
            </Field>
            <Field label="Capacity (birds)" required>
              <input type="number" min={1} className={inputCls} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} required />
            </Field>
          </div>
          <Field label="Notes">
            <textarea className={inputCls} rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Create Shed</Button>
          </div>
        </form>
      </Modal>

      <Modal open={transferOpen} onClose={() => setTransferOpen(false)} title="Transfer Birds Between Sheds">
        <form onSubmit={handleTransfer} className="space-y-3.5">
          <p className="text-xs text-slate-600 bg-sky-50 border border-sky-200 rounded-lg p-2.5">
            Internal shed transfers create paired outbound and inbound ledger entries so farm-wide live population remains unchanged.
          </p>
          <Field label="Date" required>
            <input type="date" className={inputCls} value={xfer.event_date} onChange={(e) => setXfer({ ...xfer, event_date: e.target.value })} required />
          </Field>
          <Field label="Flock" required>
            <select className={inputCls} value={xfer.flock_id} onChange={(e) => setXfer({ ...xfer, flock_id: e.target.value })} required>
              <option value="">Select flock...</option>
              {flocks.map((f) => (
                <option key={f.id} value={f.id}>{f.name} ({f.live_birds} live)</option>
              ))}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="From Shed" required>
              <select className={inputCls} value={xfer.from_shed_id} onChange={(e) => setXfer({ ...xfer, from_shed_id: e.target.value })} required>
                <option value="">Select shed...</option>
                {sheds.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({s.current_occupancy})</option>
                ))}
              </select>
            </Field>
            <Field label="To Shed" required>
              <select className={inputCls} value={xfer.to_shed_id} onChange={(e) => setXfer({ ...xfer, to_shed_id: e.target.value })} required>
                <option value="">Select shed...</option>
                {sheds.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({s.current_occupancy})</option>
                ))}
              </select>
            </Field>
          </div>
          <Field label="Quantity" required>
            <input type="number" min={1} className={inputCls} value={xfer.quantity} onChange={(e) => setXfer({ ...xfer, quantity: e.target.value })} required />
          </Field>
          <Field label="Notes">
            <input className={inputCls} value={xfer.notes} onChange={(e) => setXfer({ ...xfer, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setTransferOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Execute Transfer</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
