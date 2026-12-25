import React, { useEffect, useState } from 'react';
import { Plus, Layers, Tag } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { humanize, newEventId, todayISO } from '../lib/format';
import type { Bird, Breed, Flock, LayingStatusRecord, PopulationLedgerEntry, Shed } from '../types';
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

export const LivestockPage: React.FC = () => {
  const { isAdminOrManager } = useAuth();
  const [tab, setTab] = useState('flocks');
  const [flocks, setFlocks] = useState<Flock[]>([]);
  const [birds, setBirds] = useState<Bird[]>([]);
  const [breeds, setBreeds] = useState<Breed[]>([]);
  const [sheds, setSheds] = useState<Shed[]>([]);
  const [ledger, setLedger] = useState<PopulationLedgerEntry[]>([]);
  const [layingEvents, setLayingEvents] = useState<LayingStatusRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);

  const [flockModal, setFlockModal] = useState(false);
  const [birdModal, setBirdModal] = useState(false);
  const [breedModal, setBreedModal] = useState(false);
  const [layingModal, setLayingModal] = useState(false);
  const [ledgerModal, setLedgerModal] = useState(false);
  const [saving, setSaving] = useState(false);

  const [flockForm, setFlockForm] = useState({
    code: '',
    name: '',
    breed_id: '',
    primary_shed_id: '',
    hatch_date: '',
    age_class_override: '',
    sex: 'mixed',
    purpose: 'layer',
    source: 'opening',
    initial_quantity: '0',
    entry_date: todayISO(),
    notes: '',
  });
  const [birdForm, setBirdForm] = useState({
    tag_id: '',
    name: '',
    flock_id: '',
    breed_id: '',
    shed_id: '',
    hatch_date: '',
    sex: 'female',
    source: 'opening',
    entry_date: todayISO(),
    notes: '',
  });
  const [breedForm, setBreedForm] = useState({ name: '', purpose: 'layer', description: '' });
  const [layingForm, setLayingForm] = useState({
    flock_id: '',
    effective_date: todayISO(),
    eligible_hens: '0',
    laying_hens: '0',
    status: 'laying',
    notes: '',
  });
  const [ledgerForm, setLedgerForm] = useState({
    event_date: todayISO(),
    event_type: 'purchase',
    flock_id: '',
    shed_id: '',
    quantity: '1',
    notes: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [fl, bi, br, sh, le, la] = await Promise.all([
        api.get<Flock[]>('/flocks'),
        api.get<Bird[]>('/birds'),
        api.get<Breed[]>('/breeds'),
        api.get<Shed[]>('/sheds'),
        api.get<PopulationLedgerEntry[]>('/population-ledger'),
        api.get<LayingStatusRecord[]>('/laying-status'),
      ]);
      setFlocks(fl);
      setBirds(bi);
      setBreeds(br);
      setSheds(sh);
      setLedger(le);
      setLayingEvents(la);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load livestock' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitFlock = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/flocks', {
        event_id: newEventId('flk'),
        code: flockForm.code,
        name: flockForm.name,
        breed_id: flockForm.breed_id ? Number(flockForm.breed_id) : null,
        primary_shed_id: Number(flockForm.primary_shed_id),
        hatch_date: flockForm.hatch_date || null,
        age_class_override: flockForm.age_class_override || null,
        sex: flockForm.sex,
        purpose: flockForm.purpose,
        source: flockForm.source,
        initial_quantity: Number(flockForm.initial_quantity),
        entry_date: flockForm.entry_date,
        notes: flockForm.notes,
      });
      setFlockModal(false);
      setMsg({ type: 'success', text: 'Flock registered and posted to population ledger.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to register flock' });
    } finally {
      setSaving(false);
    }
  };

  const submitBird = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/birds', {
        event_id: newEventId('bird'),
        tag_id: birdForm.tag_id,
        name: birdForm.name,
        flock_id: birdForm.flock_id ? Number(birdForm.flock_id) : null,
        breed_id: birdForm.breed_id ? Number(birdForm.breed_id) : null,
        shed_id: Number(birdForm.shed_id),
        hatch_date: birdForm.hatch_date || null,
        sex: birdForm.sex,
        source: birdForm.source,
        entry_date: birdForm.entry_date,
        notes: birdForm.notes,
      });
      setBirdModal(false);
      setMsg({ type: 'success', text: 'Individual bird registered.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to register bird' });
    } finally {
      setSaving(false);
    }
  };

  const submitBreed = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/breeds', breedForm);
      setBreedModal(false);
      setBreedForm({ name: '', purpose: 'layer', description: '' });
      setMsg({ type: 'success', text: 'Breed added.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to add breed' });
    } finally {
      setSaving(false);
    }
  };

  const submitLaying = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/laying-status', {
        event_id: newEventId('lay'),
        flock_id: Number(layingForm.flock_id),
        effective_date: layingForm.effective_date,
        eligible_hens: Number(layingForm.eligible_hens),
        laying_hens: Number(layingForm.laying_hens),
        status: layingForm.status,
        notes: layingForm.notes,
      });
      setLayingModal(false);
      setMsg({ type: 'success', text: 'Laying status updated with effective date.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to update laying status' });
    } finally {
      setSaving(false);
    }
  };

  const submitLedger = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/population-ledger', {
        event_id: newEventId('pop'),
        event_date: ledgerForm.event_date,
        event_type: ledgerForm.event_type,
        flock_id: Number(ledgerForm.flock_id),
        shed_id: Number(ledgerForm.shed_id),
        quantity: Number(ledgerForm.quantity),
        notes: ledgerForm.notes,
      });
      setLedgerModal(false);
      setMsg({ type: 'success', text: 'Population ledger event recorded.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to record event' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && flocks.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Birds & Flocks"
        subtitle="Auditable live population, individual birds, dated laying status, and movement ledger."
        actions={
          <>
            {isAdminOrManager && (
              <Button variant="secondary" onClick={() => setBreedModal(true)}>
                <Layers className="w-4 h-4" /> Add Breed
              </Button>
            )}
            <Button variant="secondary" onClick={() => setLayingModal(true)} disabled={flocks.length === 0}>
              Update Laying Status
            </Button>
            <div className="flex items-center gap-2">
              <Button variant="secondary" onClick={() => setBirdModal(true)} disabled={sheds.length === 0}>
                <Tag className="w-4 h-4" /> Add Bird
              </Button>
              <Button onClick={() => setFlockModal(true)} disabled={sheds.length === 0}>
                <Plus className="w-4 h-4" /> Register Flock
              </Button>
            </div>
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { key: 'flocks', label: `Flocks (${flocks.length})` },
          { key: 'birds', label: `Individual Birds (${birds.length})` },
          { key: 'laying', label: `Laying Status (${layingEvents.length})` },
          { key: 'ledger', label: `Population Ledger (${ledger.length})` },
          { key: 'breeds', label: `Breeds (${breeds.length})` },
        ]}
      />

      {tab === 'flocks' && (
        <Card>
          {flocks.length === 0 ? (
            <EmptyState
              title="No flocks registered"
              description={sheds.length === 0 ? 'First create a shed on the Sheds page.' : 'Register a flock to start tracking population and production.'}
            />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3">Breed</th>
                    <th className="px-4 py-3">Age Class</th>
                    <th className="px-4 py-3 text-right">Live Birds</th>
                    <th className="px-4 py-3 text-right">Laying / Eligible</th>
                    <th className="px-4 py-3">Shed Distribution</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {flocks.map((f) => (
                    <tr key={f.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">{f.name}</div>
                        <div className="text-xs text-slate-500">{f.code} · {humanize(f.sex)} · {f.purpose}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{f.breed_name || '—'}</td>
                      <td className="px-4 py-3"><Badge color="blue">{humanize(f.current_age_class)}</Badge></td>
                      <td className="px-4 py-3 text-right font-bold tabular-nums">{f.live_birds}</td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        <span className="font-medium">{f.laying_hens}</span>
                        <span className="text-slate-400"> / {f.eligible_hens}</span>
                        <div className="text-[11px] text-slate-500">{humanize(f.laying_status)}</div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {f.shed_breakdown.length === 0
                          ? '—'
                          : f.shed_breakdown.map((sb) => `${sb.shed_name}: ${sb.live_birds}`).join(', ')}
                      </td>
                      <td className="px-4 py-3">
                        <Badge color={f.status === 'active' ? 'green' : 'slate'}>{humanize(f.status)}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === 'birds' && (
        <Card>
          {birds.length === 0 ? (
            <EmptyState title="No individual birds recorded" description="Use Add Bird to register tagged birds individually." />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Tag ID</th>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3">Shed</th>
                    <th className="px-4 py-3">Age Class</th>
                    <th className="px-4 py-3">Sex</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {birds.map((b) => (
                    <tr key={b.id}>
                      <td className="px-4 py-3 font-mono font-semibold text-slate-900">{b.tag_id}</td>
                      <td className="px-4 py-3">{b.name || '—'}</td>
                      <td className="px-4 py-3 text-slate-600">{b.flock_name || '—'}</td>
                      <td className="px-4 py-3 text-slate-600">{b.shed_name || '—'}</td>
                      <td className="px-4 py-3"><Badge color="blue">{humanize(b.current_age_class)}</Badge></td>
                      <td className="px-4 py-3">{humanize(b.sex)}</td>
                      <td className="px-4 py-3"><Badge color={b.status === 'alive' ? 'green' : 'red'}>{humanize(b.status)}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === 'laying' && (
        <Card>
          <div className="p-4 border-b border-slate-100 flex items-center justify-between text-xs text-slate-600">
            <span>Laying hens are explicitly tracked as a dated subset of eligible hens — never assumed equal to all adult birds.</span>
          </div>
          {layingEvents.length === 0 ? (
            <EmptyState title="No laying status records" description="Record dated eligible and laying hen counts so Hen-Day % calculates accurately." />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Effective Date</th>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3 text-right">Eligible Hens</th>
                    <th className="px-4 py-3 text-right">Laying Hens</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {layingEvents.map((e) => (
                    <tr key={e.id}>
                      <td className="px-4 py-3 tabular-nums">{e.effective_date}</td>
                      <td className="px-4 py-3 font-medium">{e.flock_name}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{e.eligible_hens}</td>
                      <td className="px-4 py-3 text-right font-bold tabular-nums">{e.laying_hens}</td>
                      <td className="px-4 py-3"><Badge color={e.status === 'laying' ? 'green' : 'amber'}>{humanize(e.status)}</Badge></td>
                      <td className="px-4 py-3 text-slate-500 text-xs">{e.notes || '—'}</td>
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
          <div className="p-4 border-b border-slate-100 flex justify-end">
            <Button size="sm" variant="secondary" onClick={() => setLedgerModal(true)} disabled={flocks.length === 0}>
              <Plus className="w-3.5 h-3.5" /> Record Stock Event
            </Button>
          </div>
          {ledger.length === 0 ? (
            <EmptyState title="Population ledger is empty" />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Flock</th>
                    <th className="px-4 py-3">Shed</th>
                    <th className="px-4 py-3 text-right">Delta</th>
                    <th className="px-4 py-3">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ledger.map((l) => (
                    <tr key={l.id}>
                      <td className="px-4 py-3 tabular-nums">{l.event_date}</td>
                      <td className="px-4 py-3">
                        <Badge color={l.quantity_delta > 0 ? 'green' : 'red'}>{humanize(l.event_type)}</Badge>
                      </td>
                      <td className="px-4 py-3">{l.flock_name}</td>
                      <td className="px-4 py-3 text-slate-600">{l.shed_name}</td>
                      <td className={`px-4 py-3 text-right font-bold tabular-nums ${l.quantity_delta > 0 ? 'text-emerald-700' : 'text-red-600'}`}>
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

      {tab === 'breeds' && (
        <Card>
          {breeds.length === 0 ? (
            <EmptyState title="No breeds added" description="Add breeds like Isa Brown, Rhode Island Red, or Cobb 500." />
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Breed Name</th>
                    <th className="px-4 py-3">Purpose</th>
                    <th className="px-4 py-3">Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {breeds.map((b) => (
                    <tr key={b.id}>
                      <td className="px-4 py-3 font-medium">{b.name}</td>
                      <td className="px-4 py-3"><Badge>{humanize(b.purpose)}</Badge></td>
                      <td className="px-4 py-3 text-slate-500 text-xs">{b.description || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {/* Modals */}
      <Modal open={flockModal} onClose={() => setFlockModal(false)} title="Register Flock">
        <form onSubmit={submitFlock} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Flock Code" required>
              <input className={inputCls} value={flockForm.code} onChange={(e) => setFlockForm({ ...flockForm, code: e.target.value })} placeholder="FLK-01" required />
            </Field>
            <Field label="Flock Name" required>
              <input className={inputCls} value={flockForm.name} onChange={(e) => setFlockForm({ ...flockForm, name: e.target.value })} placeholder="Layer Batch A" required />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Primary Shed" required>
              <select className={inputCls} value={flockForm.primary_shed_id} onChange={(e) => setFlockForm({ ...flockForm, primary_shed_id: e.target.value })} required>
                <option value="">Select shed...</option>
                {sheds.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
            <Field label="Breed">
              <select className={inputCls} value={flockForm.breed_id} onChange={(e) => setFlockForm({ ...flockForm, breed_id: e.target.value })}>
                <option value="">None / Mixed</option>
                {breeds.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Initial Qty" required>
              <input type="number" min={0} className={inputCls} value={flockForm.initial_quantity} onChange={(e) => setFlockForm({ ...flockForm, initial_quantity: e.target.value })} required />
            </Field>
            <Field label="Source">
              <select className={inputCls} value={flockForm.source} onChange={(e) => setFlockForm({ ...flockForm, source: e.target.value })}>
                <option value="opening">Opening Stock</option>
                <option value="purchase">Purchase</option>
                <option value="hatch">Hatch</option>
              </select>
            </Field>
            <Field label="Entry Date">
              <input type="date" className={inputCls} value={flockForm.entry_date} onChange={(e) => setFlockForm({ ...flockForm, entry_date: e.target.value })} />
            </Field>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Hatch Date">
              <input type="date" className={inputCls} value={flockForm.hatch_date} onChange={(e) => setFlockForm({ ...flockForm, hatch_date: e.target.value })} />
            </Field>
            <Field label="Sex">
              <select className={inputCls} value={flockForm.sex} onChange={(e) => setFlockForm({ ...flockForm, sex: e.target.value })}>
                <option value="mixed">Mixed</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="unknown">Unknown</option>
              </select>
            </Field>
            <Field label="Age Class Override">
              <select className={inputCls} value={flockForm.age_class_override} onChange={(e) => setFlockForm({ ...flockForm, age_class_override: e.target.value })}>
                <option value="">Auto (from hatch date)</option>
                <option value="chick">Chick</option>
                <option value="grower">Grower</option>
                <option value="adult">Adult</option>
              </select>
            </Field>
          </div>
          <Field label="Notes">
            <input className={inputCls} value={flockForm.notes} onChange={(e) => setFlockForm({ ...flockForm, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setFlockModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Register Flock</Button>
          </div>
        </form>
      </Modal>

      <Modal open={birdModal} onClose={() => setBirdModal(false)} title="Register Individual Bird">
        <form onSubmit={submitBird} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Tag ID" required>
              <input className={inputCls} value={birdForm.tag_id} onChange={(e) => setBirdForm({ ...birdForm, tag_id: e.target.value })} placeholder="B-001" required />
            </Field>
            <Field label="Name">
              <input className={inputCls} value={birdForm.name} onChange={(e) => setBirdForm({ ...birdForm, name: e.target.value })} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Shed" required>
              <select className={inputCls} value={birdForm.shed_id} onChange={(e) => setBirdForm({ ...birdForm, shed_id: e.target.value })} required>
                <option value="">Select shed...</option>
                {sheds.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
            <Field label="Flock (optional)">
              <select className={inputCls} value={birdForm.flock_id} onChange={(e) => setBirdForm({ ...birdForm, flock_id: e.target.value })}>
                <option value="">Standalone individual group</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Sex">
              <select className={inputCls} value={birdForm.sex} onChange={(e) => setBirdForm({ ...birdForm, sex: e.target.value })}>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="unknown">Unknown</option>
              </select>
            </Field>
            <Field label="Hatch Date">
              <input type="date" className={inputCls} value={birdForm.hatch_date} onChange={(e) => setBirdForm({ ...birdForm, hatch_date: e.target.value })} />
            </Field>
            <Field label="Entry Date">
              <input type="date" className={inputCls} value={birdForm.entry_date} onChange={(e) => setBirdForm({ ...birdForm, entry_date: e.target.value })} />
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setBirdModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Add Bird</Button>
          </div>
        </form>
      </Modal>

      <Modal open={breedModal} onClose={() => setBreedModal(false)} title="Add Breed">
        <form onSubmit={submitBreed} className="space-y-3">
          <Field label="Breed Name" required>
            <input className={inputCls} value={breedForm.name} onChange={(e) => setBreedForm({ ...breedForm, name: e.target.value })} required />
          </Field>
          <Field label="Purpose">
            <select className={inputCls} value={breedForm.purpose} onChange={(e) => setBreedForm({ ...breedForm, purpose: e.target.value })}>
              <option value="layer">Layer</option>
              <option value="broiler">Broiler</option>
              <option value="dual">Dual Purpose</option>
            </select>
          </Field>
          <Field label="Description">
            <textarea className={inputCls} rows={2} value={breedForm.description} onChange={(e) => setBreedForm({ ...breedForm, description: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setBreedModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Add Breed</Button>
          </div>
        </form>
      </Modal>

      <Modal open={layingModal} onClose={() => setLayingModal(false)} title="Update Laying Status">
        <form onSubmit={submitLaying} className="space-y-3">
          <Field label="Flock" required>
            <select className={inputCls} value={layingForm.flock_id} onChange={(e) => setLayingForm({ ...layingForm, flock_id: e.target.value })} required>
              <option value="">Select flock...</option>
              {flocks.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.live_birds} live)</option>)}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Effective Date" required>
              <input type="date" className={inputCls} value={layingForm.effective_date} onChange={(e) => setLayingForm({ ...layingForm, effective_date: e.target.value })} required />
            </Field>
            <Field label="Status">
              <select className={inputCls} value={layingForm.status} onChange={(e) => setLayingForm({ ...layingForm, status: e.target.value })}>
                <option value="not_laying">Not Laying</option>
                <option value="starting">Starting</option>
                <option value="laying">Laying</option>
                <option value="molting">Molting</option>
                <option value="retired">Retired</option>
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Eligible Hens" required>
              <input type="number" min={0} className={inputCls} value={layingForm.eligible_hens} onChange={(e) => setLayingForm({ ...layingForm, eligible_hens: e.target.value })} required />
            </Field>
            <Field label="Active Laying Hens" required>
              <input type="number" min={0} className={inputCls} value={layingForm.laying_hens} onChange={(e) => setLayingForm({ ...layingForm, laying_hens: e.target.value })} required />
            </Field>
          </div>
          <Field label="Notes">
            <input className={inputCls} value={layingForm.notes} onChange={(e) => setLayingForm({ ...layingForm, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setLayingModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Status</Button>
          </div>
        </form>
      </Modal>

      <Modal open={ledgerModal} onClose={() => setLedgerModal(false)} title="Record Population Ledger Event">
        <form onSubmit={submitLedger} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Date" required>
              <input type="date" className={inputCls} value={ledgerForm.event_date} onChange={(e) => setLedgerForm({ ...ledgerForm, event_date: e.target.value })} required />
            </Field>
            <Field label="Event Type" required>
              <select className={inputCls} value={ledgerForm.event_type} onChange={(e) => setLedgerForm({ ...ledgerForm, event_type: e.target.value })}>
                <option value="purchase">Purchase (+)</option>
                <option value="hatch">Hatch (+)</option>
                <option value="opening">Opening Balance (+)</option>
                <option value="death">Death (-)</option>
                <option value="sale">Sale (-)</option>
                {isAdminOrManager && <option value="adjustment_in">Adjustment In (+)</option>}
                {isAdminOrManager && <option value="adjustment_out">Adjustment Out (-)</option>}
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Flock" required>
              <select className={inputCls} value={ledgerForm.flock_id} onChange={(e) => setLedgerForm({ ...ledgerForm, flock_id: e.target.value })} required>
                <option value="">Select flock...</option>
                {flocks.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.live_birds})</option>)}
              </select>
            </Field>
            <Field label="Shed" required>
              <select className={inputCls} value={ledgerForm.shed_id} onChange={(e) => setLedgerForm({ ...ledgerForm, shed_id: e.target.value })} required>
                <option value="">Select shed...</option>
                {sheds.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Quantity" required>
            <input type="number" min={1} className={inputCls} value={ledgerForm.quantity} onChange={(e) => setLedgerForm({ ...ledgerForm, quantity: e.target.value })} required />
          </Field>
          <Field label="Notes">
            <input className={inputCls} value={ledgerForm.notes} onChange={(e) => setLedgerForm({ ...ledgerForm, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setLedgerModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Post Event</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
