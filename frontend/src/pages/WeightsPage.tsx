import React, { useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { api } from '../lib/api';
import { fmtWeightGrams, newEventId, todayISO } from '../lib/format';
import type { Bird, Flock, WeightRecord } from '../types';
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

interface WeightSummary {
  avg_recorded_weight_g: number | null;
  avg_individual_weight_g: number | null;
  avg_flock_sample_weight_g: number | null;
  weight_basis_note: string;
}

export const WeightsPage: React.FC = () => {
  const [records, setRecords] = useState<WeightRecord[]>([]);
  const [summary, setSummary] = useState<WeightSummary | null>(null);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [birds, setBirds] = useState<Bird[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    recorded_date: todayISO(),
    record_type: 'flock_sample' as 'flock_sample' | 'individual',
    flock_id: '',
    bird_id: '',
    weight_value: '',
    unit: 'kg' as 'g' | 'kg',
    sample_size: '10',
    notes: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [r, s, f, b] = await Promise.all([
        api.get<WeightRecord[]>('/weights'),
        api.get<WeightSummary>('/weights/summary'),
        api.get<Flock[]>('/flocks'),
        api.get<Bird[]>('/birds'),
      ]);
      setRecords(r);
      setSummary(s);
      setFlocks(f);
      setBirds(b);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load weights' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/weights', {
        event_id: newEventId('wt'),
        recorded_date: form.recorded_date,
        record_type: form.record_type,
        flock_id: form.record_type === 'flock_sample' ? Number(form.flock_id) : null,
        bird_id: form.record_type === 'individual' ? Number(form.bird_id) : null,
        weight_value: Number(form.weight_value),
        unit: form.unit,
        sample_size: form.record_type === 'individual' ? 1 : Number(form.sample_size),
        notes: form.notes,
      });
      setOpen(false);
      setMsg({ type: 'success', text: 'Weight record saved.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to save weight' });
    } finally {
      setSaving(false);
    }
  };

  const chartData = [...records]
    .reverse()
    .map((r) => ({
      date: r.recorded_date,
      individual_g: r.record_type === 'individual' ? r.weight_grams : null,
      flock_sample_g: r.record_type === 'flock_sample' ? r.weight_grams : null,
    }));

  if (loading && !summary) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Weight Tracking"
        subtitle="Individual bird weights and flock sample averages are stored and charted separately (N/A when absent)."
        actions={
          <Button onClick={() => setOpen(true)} disabled={flocks.length === 0 && birds.length === 0}>
            <Plus className="w-4 h-4" /> Record Weight
          </Button>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      {summary && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-5">
          <StatCard label="Individual Bird Avg" value={fmtWeightGrams(summary.avg_individual_weight_g)} hint="From individual tagged bird records only" accent="blue" />
          <StatCard label="Flock Sample Avg" value={fmtWeightGrams(summary.avg_flock_sample_weight_g)} hint="Weighted by sample size (not individual records)" accent="amber" />
          <StatCard label="Overall Valid Avg" value={fmtWeightGrams(summary.avg_recorded_weight_g)} hint={summary.weight_basis_note} accent="green" />
        </div>
      )}

      {chartData.length > 0 && (
        <Card className="p-5 mb-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Growth Trend (grams)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" fontSize={11} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="flock_sample_g" name="Flock Sample Avg (g)" stroke="#d97706" strokeWidth={2} connectNulls dot={{ r: 4 }} />
                <Line type="monotone" dataKey="individual_g" name="Individual Bird (g)" stroke="#0284c7" strokeWidth={2} connectNulls dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      <Card>
        {records.length === 0 ? (
          <EmptyState title="No weight measurements yet" description="Record valid individual weights or flock sample averages to generate growth trends." />
        ) : (
          <TableWrap>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Record Basis</th>
                  <th className="px-4 py-3">Target</th>
                  <th className="px-4 py-3 text-right">Sample Size</th>
                  <th className="px-4 py-3 text-right">Recorded</th>
                  <th className="px-4 py-3 text-right">Normalized (g)</th>
                  <th className="px-4 py-3">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-3 tabular-nums">{r.recorded_date}</td>
                    <td className="px-4 py-3">
                      <Badge color={r.record_type === 'individual' ? 'blue' : 'amber'}>
                        {r.record_type === 'individual' ? 'Individual Bird' : 'Flock Sample Avg'}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {r.record_type === 'individual' ? r.bird_tag || '—' : r.flock_name || '—'}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">{r.sample_size}</td>
                    <td className="px-4 py-3 text-right tabular-nums font-semibold">
                      {r.weight_value} {r.unit}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-slate-600">{r.weight_grams.toFixed(1)} g</td>
                    <td className="px-4 py-3 text-xs text-slate-500">{r.notes || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        )}
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="Record Weight Measurement">
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required>
              <input type="date" className={inputCls} value={form.recorded_date} onChange={(e) => setForm({ ...form, recorded_date: e.target.value })} required />
            </Field>
            <Field label="Measurement Basis" required>
              <select
                className={inputCls}
                value={form.record_type}
                onChange={(e) =>
                  setForm({
                    ...form,
                    record_type: e.target.value as 'flock_sample' | 'individual',
                    sample_size: e.target.value === 'individual' ? '1' : form.sample_size,
                  })
                }
              >
                <option value="flock_sample">Flock Sample Average</option>
                <option value="individual">Individual Bird</option>
              </select>
            </Field>
          </div>
          {form.record_type === 'flock_sample' ? (
            <Field label="Flock" required>
              <select className={inputCls} value={form.flock_id} onChange={(e) => setForm({ ...form, flock_id: e.target.value })} required>
                <option value="">Select flock...</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </Field>
          ) : (
            <Field label="Individual Bird" required>
              <select className={inputCls} value={form.bird_id} onChange={(e) => setForm({ ...form, bird_id: e.target.value })} required>
                <option value="">Select bird...</option>
                {birds.map((b) => <option key={b.id} value={b.id}>{b.tag_id} {b.name ? `(${b.name})` : ''}</option>)}
              </select>
            </Field>
          )}
          <div className="grid grid-cols-3 gap-3">
            <Field label="Weight" required>
              <input type="number" step="0.01" min="0.01" className={inputCls} value={form.weight_value} onChange={(e) => setForm({ ...form, weight_value: e.target.value })} required />
            </Field>
            <Field label="Unit">
              <select className={inputCls} value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value as 'g' | 'kg' })}>
                <option value="kg">kg</option>
                <option value="g">g</option>
              </select>
            </Field>
            <Field label="Sample Size" required>
              <input
                type="number"
                min={1}
                disabled={form.record_type === 'individual'}
                className={inputCls}
                value={form.record_type === 'individual' ? '1' : form.sample_size}
                onChange={(e) => setForm({ ...form, sample_size: e.target.value })}
                required
              />
            </Field>
          </div>
          <Field label="Notes">
            <input className={inputCls} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Weight</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
