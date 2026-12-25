import React, { useEffect, useState } from 'react';
import { Plus, CheckCircle2 } from 'lucide-react';
import { api } from '../lib/api';
import { humanize, newEventId, todayISO } from '../lib/format';
import type { Flock, HealthEvent, MortalityRecord, Shed, Vaccination } from '../types';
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

export const HealthPage: React.FC = () => {
  const [tab, setTab] = useState('health');
  const [healthEvents, setHealthEvents] = useState<HealthEvent[]>([]);
  const [vaccinations, setVaccinations] = useState<Vaccination[]>([]);
  const [mortality, setMortality] = useState<MortalityRecord[]>([]);
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [sheds, setSheds] = useState<Shed[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const [healthOpen, setHealthOpen] = useState(false);
  const [vaxOpen, setVaxOpen] = useState(false);
  const [mortOpen, setMortOpen] = useState(false);

  const [hForm, setHForm] = useState({
    event_date: todayISO(),
    event_type: 'illness',
    flock_id: '',
    symptoms: '',
    affected_count: '1',
    treatment: '',
    medication: '',
    follow_up_date: '',
    cost: '0',
    record_expense: false,
    notes: '',
  });
  const [vForm, setVForm] = useState({
    flock_id: '',
    vaccine_name: '',
    scheduled_date: todayISO(),
    dose: '',
    route: 'drinking_water',
    follow_up_date: '',
    notes: '',
  });
  const [mForm, setMForm] = useState({
    event_date: todayISO(),
    flock_id: '',
    shed_id: '',
    quantity: '1',
    cause: 'unknown',
    cause_details: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [h, v, m, f, s] = await Promise.all([
        api.get<HealthEvent[]>('/health-events'),
        api.get<Vaccination[]>('/vaccinations'),
        api.get<MortalityRecord[]>('/mortality'),
        api.get<Flock[]>('/flocks'),
        api.get<Shed[]>('/sheds'),
      ]);
      setHealthEvents(h);
      setVaccinations(v);
      setMortality(m);
      setFlocks(f);
      setSheds(s);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load health data' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitHealth = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/health-events', {
        event_id: newEventId('hlth'),
        ...hForm,
        flock_id: Number(hForm.flock_id),
        affected_count: Number(hForm.affected_count),
        follow_up_date: hForm.follow_up_date || null,
        cost: Number(hForm.cost || 0),
      });
      setHealthOpen(false);
      setMsg({ type: 'success', text: 'Health observation recorded.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to save health event' });
    } finally {
      setSaving(false);
    }
  };

  const resolveHealth = async (id: number) => {
    try {
      await api.put(`/health-events/${id}`, { status: 'resolved' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Update failed' });
    }
  };

  const submitVax = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/vaccinations', {
        event_id: newEventId('vax'),
        ...vForm,
        flock_id: Number(vForm.flock_id),
        follow_up_date: vForm.follow_up_date || null,
      });
      setVaxOpen(false);
      setMsg({ type: 'success', text: 'Vaccination scheduled.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to schedule vaccination' });
    } finally {
      setSaving(false);
    }
  };

  const completeVax = async (id: number) => {
    try {
      await api.put(`/vaccinations/${id}`, { status: 'completed', administered_date: todayISO() });
      setMsg({ type: 'success', text: 'Vaccination marked completed.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Update failed' });
    }
  };

  const submitMort = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/mortality', {
        event_id: newEventId('mort'),
        event_date: mForm.event_date,
        flock_id: Number(mForm.flock_id),
        shed_id: Number(mForm.shed_id),
        quantity: Number(mForm.quantity),
        cause: mForm.cause,
        cause_details: mForm.cause_details,
      });
      setMortOpen(false);
      setMsg({ type: 'success', text: 'Mortality recorded and deducted from population ledger.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to record mortality' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && flocks.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Health, Vaccinations & Mortality"
        subtitle="Record symptoms, treatments, vaccination schedules, and deaths (auto-reconciled with live population)."
        actions={
          <>
            <Button variant="secondary" onClick={() => setVaxOpen(true)} disabled={flocks.length === 0}>
              <Plus className="w-4 h-4" /> Schedule Vaccine
            </Button>
            <Button variant="secondary" onClick={() => setHealthOpen(true)} disabled={flocks.length === 0}>
              <Plus className="w-4 h-4" /> Health Event
            </Button>
            <Button variant="danger" onClick={() => setMortOpen(true)} disabled={flocks.length === 0}>
              <Plus className="w-4 h-4" /> Record Death
            </Button>
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { key: 'health', label: `Health Events (${healthEvents.length})` },
          { key: 'vaccinations', label: `Vaccinations (${vaccinations.length})` },
          { key: 'mortality', label: `Mortality (${mortality.length})` },
        ]}
      />

      {tab === 'health' && (
        <Card>
          {healthEvents.length === 0 ? (
            <EmptyState title="No health events recorded" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Symptoms / Treatment</th>
                    <th className="px-4 py-3 text-right">Affected</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {healthEvents.map((h) => (
                    <tr key={h.id}>
                      <td className="px-4 py-3 tabular-nums">{h.event_date}</td>
                      <td className="px-4 py-3 font-medium">{h.flock_name}</td>
                      <td className="px-4 py-3"><Badge color="amber">{humanize(h.event_type)}</Badge></td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        <div>{h.symptoms || '—'}</div>
                        {h.treatment && <div className="text-slate-500">Tx: {h.treatment}</div>}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">{h.affected_count}</td>
                      <td className="px-4 py-3"><Badge color={h.status === 'resolved' ? 'green' : 'red'}>{humanize(h.status)}</Badge></td>
                      <td className="px-4 py-3 text-right">
                        {h.status === 'active' && (
                          <Button size="sm" variant="ghost" onClick={() => resolveHealth(h.id)}>
                            <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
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

      {tab === 'vaccinations' && (
        <Card>
          {vaccinations.length === 0 ? (
            <EmptyState title="No vaccinations scheduled" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Scheduled</th>
                    <th className="px-4 py-3">Vaccine</th>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3">Dose / Route</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {vaccinations.map((v) => (
                    <tr key={v.id}>
                      <td className="px-4 py-3 tabular-nums">{v.scheduled_date}</td>
                      <td className="px-4 py-3 font-semibold">{v.vaccine_name}</td>
                      <td className="px-4 py-3">{v.flock_name}</td>
                      <td className="px-4 py-3 text-xs text-slate-600">{v.dose || '—'} / {humanize(v.route || '—')}</td>
                      <td className="px-4 py-3">
                        <Badge color={v.status === 'completed' ? 'green' : v.status === 'scheduled' ? 'amber' : 'red'}>
                          {humanize(v.status)}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {v.status === 'scheduled' && (
                          <Button size="sm" variant="secondary" onClick={() => completeVax(v.id)}>
                            Mark Done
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

      {tab === 'mortality' && (
        <Card>
          {mortality.length === 0 ? (
            <EmptyState title="No mortality events recorded" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3">Shed</th>
                    <th className="px-4 py-3 text-right">Deaths</th>
                    <th className="px-4 py-3">Cause</th>
                    <th className="px-4 py-3">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {mortality.map((m) => (
                    <tr key={m.id}>
                      <td className="px-4 py-3 tabular-nums">{m.event_date}</td>
                      <td className="px-4 py-3 font-medium">{m.flock_name}</td>
                      <td className="px-4 py-3 text-slate-600">{m.shed_name}</td>
                      <td className="px-4 py-3 text-right font-bold text-red-600 tabular-nums">{m.quantity}</td>
                      <td className="px-4 py-3"><Badge color="red">{humanize(m.cause)}</Badge></td>
                      <td className="px-4 py-3 text-xs text-slate-500">{m.cause_details || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      <Modal open={healthOpen} onClose={() => setHealthOpen(false)} title="Record Health Event">
        <form onSubmit={submitHealth} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required><input type="date" className={inputCls} value={hForm.event_date} onChange={(e) => setHForm({ ...hForm, event_date: e.target.value })} required /></Field>
            <Field label="Type"><select className={inputCls} value={hForm.event_type} onChange={(e) => setHForm({ ...hForm, event_type: e.target.value })}><option value="observation">Observation</option><option value="illness">Illness</option><option value="treatment">Treatment</option><option value="recovery">Recovery</option></select></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Flock" required>
              <select className={inputCls} value={hForm.flock_id} onChange={(e) => setHForm({ ...hForm, flock_id: e.target.value })} required>
                <option value="">Select flock...</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </Field>
            <Field label="Affected Count"><input type="number" min={0} className={inputCls} value={hForm.affected_count} onChange={(e) => setHForm({ ...hForm, affected_count: e.target.value })} /></Field>
          </div>
          <Field label="Symptoms"><textarea className={inputCls} rows={2} value={hForm.symptoms} onChange={(e) => setHForm({ ...hForm, symptoms: e.target.value })} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Medication"><input className={inputCls} value={hForm.medication} onChange={(e) => setHForm({ ...hForm, medication: e.target.value })} /></Field>
            <Field label="Cost"><input type="number" step="0.01" min="0" className={inputCls} value={hForm.cost} onChange={(e) => setHForm({ ...hForm, cost: e.target.value })} /></Field>
          </div>
          <Field label="Treatment / Guidance"><textarea className={inputCls} rows={2} value={hForm.treatment} onChange={(e) => setHForm({ ...hForm, treatment: e.target.value })} /></Field>
          <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input type="checkbox" checked={hForm.record_expense} onChange={(e) => setHForm({ ...hForm, record_expense: e.target.checked })} />
            Record cost as linked health expense
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setHealthOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Event</Button>
          </div>
        </form>
      </Modal>

      <Modal open={vaxOpen} onClose={() => setVaxOpen(false)} title="Schedule Vaccination">
        <form onSubmit={submitVax} className="space-y-3">
          <Field label="Flock" required>
            <select className={inputCls} value={vForm.flock_id} onChange={(e) => setVForm({ ...vForm, flock_id: e.target.value })} required>
              <option value="">Select flock...</option>
              {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
            </select>
          </Field>
          <Field label="Vaccine Name" required><input className={inputCls} value={vForm.vaccine_name} onChange={(e) => setVForm({ ...vForm, vaccine_name: e.target.value })} placeholder="Newcastle / Gumboro" required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Scheduled Date" required><input type="date" className={inputCls} value={vForm.scheduled_date} onChange={(e) => setVForm({ ...vForm, scheduled_date: e.target.value })} required /></Field>
            <Field label="Follow-up Date"><input type="date" className={inputCls} value={vForm.follow_up_date} onChange={(e) => setVForm({ ...vForm, follow_up_date: e.target.value })} /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Dose"><input className={inputCls} value={vForm.dose} onChange={(e) => setVForm({ ...vForm, dose: e.target.value })} /></Field>
            <Field label="Route">
              <select className={inputCls} value={vForm.route} onChange={(e) => setVForm({ ...vForm, route: e.target.value })}>
                <option value="drinking_water">Drinking Water</option>
                <option value="eye_drop">Eye Drop</option>
                <option value="injection">Injection</option>
                <option value="spray">Spray</option>
              </select>
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setVaxOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Schedule</Button>
          </div>
        </form>
      </Modal>

      <Modal open={mortOpen} onClose={() => setMortOpen(false)} title="Record Mortality Event">
        <form onSubmit={submitMort} className="space-y-3">
          <p className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg p-2.5">
            This automatically posts a death deduction to the population ledger in the same transaction.
          </p>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required><input type="date" className={inputCls} value={mForm.event_date} onChange={(e) => setMForm({ ...mForm, event_date: e.target.value })} required /></Field>
            <Field label="Quantity" required><input type="number" min={1} className={inputCls} value={mForm.quantity} onChange={(e) => setMForm({ ...mForm, quantity: e.target.value })} required /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Flock" required>
              <select className={inputCls} value={mForm.flock_id} onChange={(e) => setMForm({ ...mForm, flock_id: e.target.value })} required>
                <option value="">Select flock...</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.live_birds} live)</option>)}
              </select>
            </Field>
            <Field label="Shed" required>
              <select className={inputCls} value={mForm.shed_id} onChange={(e) => setMForm({ ...mForm, shed_id: e.target.value })} required>
                <option value="">Select shed...</option>
                {sheds.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Cause">
            <select className={inputCls} value={mForm.cause} onChange={(e) => setMForm({ ...mForm, cause: e.target.value })}>
              <option value="unknown">Unknown</option>
              <option value="disease">Disease</option>
              <option value="heat_stress">Heat Stress</option>
              <option value="predator">Predator</option>
              <option value="injury">Injury</option>
              <option value="other">Other</option>
            </select>
          </Field>
          <Field label="Cause Details"><input className={inputCls} value={mForm.cause_details} onChange={(e) => setMForm({ ...mForm, cause_details: e.target.value })} /></Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setMortOpen(false)}>Cancel</Button>
            <Button type="submit" variant="danger" loading={saving}>Record Death</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
