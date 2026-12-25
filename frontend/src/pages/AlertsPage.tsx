import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle2, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { humanize } from '../lib/format';
import type { AlertItem } from '../types';
import { AlertBanner, Badge, Button, Card, EmptyState, PageHeader, Spinner } from '../components/ui';

export const AlertsPage: React.FC = () => {
  const { isAdminOrManager } = useAuth();
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const items = await api.get<AlertItem[]>('/alerts');
      setAlerts(items);
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load alerts' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const acknowledge = async (key: string) => {
    try {
      await api.post(`/alerts/${encodeURIComponent(key)}/acknowledge`, { note: 'Acknowledged via UI' });
      setMsg({ type: 'success', text: 'Alert acknowledged.' });
      await load();
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to acknowledge alert' });
    }
  };

  if (loading && alerts.length === 0) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Actionable Alerts"
        subtitle="Low feed, vaccination due, unusual mortality, poor growth, and egg production decline alerts based on your configured thresholds."
        actions={
          <Button variant="secondary" size="sm" onClick={load} loading={loading}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </Button>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      {alerts.length === 0 ? (
        <Card>
          <EmptyState
            title="All clear — no active alerts"
            description="No thresholds are currently triggered across feed, vaccinations, mortality, growth, or egg production."
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => (
            <Card key={a.alert_key} className={`p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${a.acknowledged ? 'opacity-60' : ''}`}>
              <div className="flex items-start gap-3">
                <div className={`p-2 rounded-lg shrink-0 ${a.severity === 'critical' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'}`}>
                  <Bell className="w-4 h-4" />
                </div>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-slate-900">{a.title}</h3>
                    <Badge color={a.severity === 'critical' ? 'red' : 'amber'}>{humanize(a.severity)}</Badge>
                    <Badge color="slate">{humanize(a.alert_type)}</Badge>
                    {a.acknowledged && <Badge color="green">Acknowledged</Badge>}
                  </div>
                  <p className="text-xs text-slate-600 mt-1">{a.message}</p>
                </div>
              </div>
              {isAdminOrManager && !a.acknowledged && (
                <Button size="sm" variant="secondary" onClick={() => acknowledge(a.alert_key)}>
                  <CheckCircle2 className="w-3.5 h-3.5" /> Acknowledge
                </Button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
