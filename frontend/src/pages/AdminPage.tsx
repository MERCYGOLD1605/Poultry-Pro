import React, { useEffect, useState } from 'react';
import { UserPlus, DatabaseBackup, Download, RotateCcw, Save } from 'lucide-react';
import { api, downloadFile } from '../lib/api';
import { fmtBytes, humanize } from '../lib/format';
import type { AuditLog, BackupInfo, FarmSettings, User } from '../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  Field,
  Modal,
  PageHeader,
  Spinner,
  TableWrap,
  Tabs,
  inputCls,
} from '../components/ui';

export const AdminPage: React.FC = () => {
  const [tab, setTab] = useState('settings');
  const [settings, setSettings] = useState<FarmSettings | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [userLogs, setUserLogs] = useState<AuditLog[]>([]);
  const [backups, setBackups] = useState<BackupInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const [userOpen, setUserOpen] = useState(false);

  const [uForm, setUForm] = useState({
    username: '',
    email: '',
    full_name: '',
    role: 'worker' as 'admin' | 'manager' | 'worker',
    password: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [s, u, l, ul, b] = await Promise.all([
        api.get<FarmSettings>('/admin/settings'),
        api.get<User[]>('/admin/users'),
        api.get<AuditLog[]>('/admin/audit-logs?limit=150'),
        api.get<AuditLog[]>('/admin/audit-logs?limit=500&entity_type=user'),
        api.get<BackupInfo[]>('/admin/backups'),
      ]);
      setSettings(s);
      setUsers(u);
      setLogs(l);
      setUserLogs(ul);
      setBackups(b);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load admin data' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setMsg(null);
    try {
      const updated = await api.put<FarmSettings>('/admin/settings', {
        farm_name: settings.farm_name,
        location: settings.location,
        currency: settings.currency,
        timezone: settings.timezone,
        chick_max_days: Number(settings.chick_max_days),
        grower_max_days: Number(settings.grower_max_days),
        vaccine_alert_days: Number(settings.vaccine_alert_days),
        mortality_alert_pct: Number(settings.mortality_alert_pct),
        mortality_alert_count: Number(settings.mortality_alert_count),
        egg_decline_alert_pct: Number(settings.egg_decline_alert_pct),
        poor_growth_decline_pct: Number(settings.poor_growth_decline_pct),
        phone: settings.phone,
        notes: settings.notes,
      });
      setSettings(updated);
      setMsg({ type: 'success', text: 'Farm settings saved.' });
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to save settings' });
    } finally {
      setSaving(false);
    }
  };

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.post('/admin/users', uForm);
      setUserOpen(false);
      setUForm({ username: '', email: '', full_name: '', role: 'worker', password: '' });
      setMsg({ type: 'success', text: 'User account created.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to create user' });
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (u: User) => {
    try {
      await api.put(`/admin/users/${u.id}`, { is_active: !u.is_active });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Update failed' });
    }
  };

  const createBackup = async () => {
    setSaving(true);
    setMsg(null);
    try {
      const b = await api.post<BackupInfo>('/admin/backups');
      setMsg({ type: 'success', text: `Backup created: ${b.filename}` });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Backup failed' });
    } finally {
      setSaving(false);
    }
  };

  const restoreBackup = async (filename: string) => {
    if (!window.confirm(`Restore database from ${filename}? A safety snapshot of the current DB will be saved first.`)) return;
    setSaving(true);
    setMsg(null);
    try {
      const res = await api.post<{ message: string }>(`/admin/backups/${encodeURIComponent(filename)}/restore`);
      setMsg({ type: 'success', text: res.message });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Restore failed' });
    } finally {
      setSaving(false);
    }
  };

  if (loading && !settings) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Administration"
        subtitle="Farm profile, age-class & alert thresholds, user management, audit trail, and SQLite backup/restore."
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { key: 'settings', label: 'Farm Settings' },
          { key: 'users', label: `Users (${users.length})` },
          { key: 'user-logs', label: `User Logs (${userLogs.length})` },
          { key: 'audit', label: `Audit Logs (${logs.length})` },
          { key: 'backups', label: `Backups (${backups.length})` },
        ]}
      />

      {tab === 'settings' && settings && (
        <Card className="p-6 max-w-3xl masked-reveal">
          <form onSubmit={saveSettings} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Field label="Farm Name" required>
                <input className={inputCls} value={settings.farm_name} onChange={(e) => setSettings({ ...settings, farm_name: e.target.value })} required />
              </Field>
              <Field label="Location">
                <input className={inputCls} value={settings.location} onChange={(e) => setSettings({ ...settings, location: e.target.value })} />
              </Field>
              <Field label="Currency">
                <input className={inputCls} value={settings.currency} onChange={(e) => setSettings({ ...settings, currency: e.target.value.toUpperCase() })} maxLength={10} />
              </Field>
              <Field label="Phone">
                <input className={inputCls} value={settings.phone} onChange={(e) => setSettings({ ...settings, phone: e.target.value })} />
              </Field>
            </div>

            <div className="border-t border-slate-100 pt-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-3">
                Age Class Thresholds (days from hatch)
              </h3>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Chick Max Days" hint="0 to N days = Chick">
                  <input type="number" min={1} className={inputCls} value={settings.chick_max_days} onChange={(e) => setSettings({ ...settings, chick_max_days: Number(e.target.value) })} />
                </Field>
                <Field label="Grower Max Days" hint="Above chick_max_days up to N = Grower; above N = Adult">
                  <input type="number" min={2} className={inputCls} value={settings.grower_max_days} onChange={(e) => setSettings({ ...settings, grower_max_days: Number(e.target.value) })} />
                </Field>
              </div>
            </div>

            <div className="border-t border-slate-100 pt-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-3">
                Alert Thresholds (FR-15)
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                <Field label="Vaccine Alert Days">
                  <input type="number" min={0} className={inputCls} value={settings.vaccine_alert_days} onChange={(e) => setSettings({ ...settings, vaccine_alert_days: Number(e.target.value) })} />
                </Field>
                <Field label="Mortality Alert (%)">
                  <input type="number" step="0.1" min={0} className={inputCls} value={settings.mortality_alert_pct} onChange={(e) => setSettings({ ...settings, mortality_alert_pct: Number(e.target.value) })} />
                </Field>
                <Field label="Mortality Alert Count">
                  <input type="number" min={1} className={inputCls} value={settings.mortality_alert_count} onChange={(e) => setSettings({ ...settings, mortality_alert_count: Number(e.target.value) })} />
                </Field>
                <Field label="Egg Decline Alert (%)">
                  <input type="number" step="0.1" min={0} className={inputCls} value={settings.egg_decline_alert_pct} onChange={(e) => setSettings({ ...settings, egg_decline_alert_pct: Number(e.target.value) })} />
                </Field>
                <Field label="Weight Decline Alert (%)">
                  <input type="number" step="0.1" min={0} className={inputCls} value={settings.poor_growth_decline_pct} onChange={(e) => setSettings({ ...settings, poor_growth_decline_pct: Number(e.target.value) })} />
                </Field>
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <Button type="submit" loading={saving}>
                <Save className="w-4 h-4" /> Save Settings
              </Button>
            </div>
          </form>
        </Card>
      )}

      {tab === 'users' && (
        <Card className="masked-reveal">
          <div className="p-4 border-b border-slate-100 flex justify-end">
            <Button size="sm" onClick={() => setUserOpen(true)}>
              <UserPlus className="w-4 h-4" /> Add User
            </Button>
          </div>
          <TableWrap>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold">{u.full_name}</div>
                      <div className="text-xs text-slate-500">@{u.username}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{u.email}</td>
                    <td className="px-4 py-3"><Badge color={u.role === 'admin' ? 'blue' : u.role === 'manager' ? 'amber' : 'slate'}>{humanize(u.role)}</Badge></td>
                    <td className="px-4 py-3"><Badge color={u.is_active ? 'green' : 'red'}>{u.is_active ? 'Active' : 'Disabled'}</Badge></td>
                    <td className="px-4 py-3 text-right">
                      <Button size="sm" variant="ghost" onClick={() => toggleActive(u)}>
                        {u.is_active ? 'Disable' : 'Enable'}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        </Card>
      )}

      {tab === 'audit' && (
        <Card className="masked-reveal">
          <TableWrap>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Entity</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="px-4 py-2.5 text-xs tabular-nums text-slate-600 whitespace-nowrap">{l.timestamp.slice(0, 19).replace('T', ' ')}</td>
                    <td className="px-4 py-2.5 font-medium">{l.username}</td>
                    <td className="px-4 py-2.5"><Badge color="slate">{l.action}</Badge></td>
                    <td className="px-4 py-2.5 text-xs text-slate-600">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ''}</td>
                    <td className="px-4 py-2.5 text-[11px] font-mono text-slate-500 max-w-xs truncate">{l.details_json || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        </Card>
      )}

      {tab === 'user-logs' && (
        <Card className="masked-reveal">
          {userLogs.length === 0 ? (
            <div className="p-6 text-center text-sm text-slate-500">No user activity recorded yet.</div>
          ) : (
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Timestamp</th>
                    <th className="px-4 py-3">User</th>
                    <th className="px-4 py-3">Activity</th>
                    <th className="px-4 py-3">IP Address</th>
                    <th className="px-4 py-3">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {userLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="px-4 py-2.5 text-xs tabular-nums text-slate-600 whitespace-nowrap">
                        {log.timestamp.slice(0, 19).replace('T', ' ')}
                      </td>
                      <td className="px-4 py-2.5 font-medium">{log.username}</td>
                      <td className="px-4 py-2.5"><Badge color="slate">{log.action}</Badge></td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">{log.ip_address || '—'}</td>
                      <td className="px-4 py-2.5 text-[11px] font-mono text-slate-500 max-w-xs truncate">
                        {log.details_json || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === 'backups' && (
        <Card className="masked-reveal">
          <div className="p-4 border-b border-slate-100 flex items-center justify-between gap-2">
            <p className="text-xs text-slate-600">
              Creates consistent SQLite snapshots using the online backup API. Restoring validates integrity and takes a pre-restore safety snapshot.
            </p>
            <Button size="sm" onClick={createBackup} loading={saving}>
              <DatabaseBackup className="w-4 h-4" /> Create Backup
            </Button>
          </div>
          <TableWrap>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Filename</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3 text-right">Size</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {backups.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-xs text-slate-500">
                      No backups created yet. Click Create Backup to save a snapshot.
                    </td>
                  </tr>
                ) : (
                  backups.map((b) => (
                    <tr key={b.filename}>
                      <td className="px-4 py-3 font-mono text-xs">{b.filename}</td>
                      <td className="px-4 py-3 text-xs tabular-nums">{b.created_at.slice(0, 19).replace('T', ' ')}</td>
                      <td className="px-4 py-3 text-right tabular-nums text-xs">{fmtBytes(b.size_bytes)}</td>
                      <td className="px-4 py-3 text-right space-x-1">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => downloadFile(`/admin/backups/${encodeURIComponent(b.filename)}`, b.filename)}
                        >
                          <Download className="w-3.5 h-3.5" /> Download
                        </Button>
                        <Button size="sm" variant="danger" onClick={() => restoreBackup(b.filename)}>
                          <RotateCcw className="w-3.5 h-3.5" /> Restore
                        </Button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </TableWrap>
        </Card>
      )}

      <Modal open={userOpen} onClose={() => setUserOpen(false)} title="Create User Account">
        <form onSubmit={createUser} className="space-y-3">
          <Field label="Full Name" required><input className={inputCls} value={uForm.full_name} onChange={(e) => setUForm({ ...uForm, full_name: e.target.value })} required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Username" required><input className={inputCls} value={uForm.username} onChange={(e) => setUForm({ ...uForm, username: e.target.value })} required minLength={3} /></Field>
            <Field label="Role" required>
              <select className={inputCls} value={uForm.role} onChange={(e) => setUForm({ ...uForm, role: e.target.value as 'admin' | 'manager' | 'worker' })}>
                <option value="worker">Worker</option>
                <option value="manager">Manager</option>
                <option value="admin">Admin</option>
              </select>
            </Field>
          </div>
          <Field label="Email" required><input type="email" className={inputCls} value={uForm.email} onChange={(e) => setUForm({ ...uForm, email: e.target.value })} required /></Field>
          <Field label="Password (min 8 chars)" required><input type="password" className={inputCls} value={uForm.password} onChange={(e) => setUForm({ ...uForm, password: e.target.value })} required minLength={8} /></Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setUserOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Create User</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
