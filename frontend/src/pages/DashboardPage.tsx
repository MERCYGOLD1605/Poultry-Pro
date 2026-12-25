import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bird,
  Egg,
  Scale,
  Wheat,
  HeartPulse,
  AlertTriangle,
  Wallet,
  TrendingUp,
  Banknote,
  ArrowRight,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtCurrency, fmtNumber, fmtPct, fmtWeightGrams } from '../lib/format';
import type { DashboardKPIs } from '../types';
import { AlertBanner, Badge, Button, Card, PageHeader, Spinner, StatCard } from '../components/ui';

export const DashboardPage: React.FC = () => {
  const { isAdminOrManager } = useAuth();
  const [data, setData] = useState<DashboardKPIs | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get<DashboardKPIs>('/dashboard');
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading && !data) return <Spinner label="Loading farm overview..." />;

  return (
    <div>
      <PageHeader
        title="Farm Dashboard"
        subtitle={data ? `Live operational snapshot as of ${data.as_of_date}` : 'Real-time KPIs & trends'}
        actions={
          <Button variant="secondary" size="sm" onClick={load} loading={loading}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </Button>
        }
      />

      {error && <AlertBanner type="error" message={error} onClose={() => setError('')} />}

      {data && (
        <>
          {data.open_alerts_count > 0 && (
            <Link
              to="/alerts"
              className={`flex items-center justify-between gap-3 mb-5 px-4 py-3 rounded-xl border transition ${
                data.critical_alerts_count > 0
                  ? 'bg-red-50 border-red-200 text-red-800 hover:bg-red-100'
                  : 'bg-amber-50 border-amber-200 text-amber-800 hover:bg-amber-100'
              }`}
            >
              <div className="flex items-center gap-2.5 text-sm font-medium">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>
                  {data.open_alerts_count} active alert(s)
                  {data.critical_alerts_count > 0 ? ` (${data.critical_alerts_count} critical)` : ''} require
                  attention.
                </span>
              </div>
              <span className="inline-flex items-center gap-1 text-xs font-semibold">
                View Alerts <ArrowRight className="w-3.5 h-3.5" />
              </span>
            </Link>
          )}

          {/* Primary Population & Egg KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-5">
            <StatCard
              label="Live Birds"
              value={fmtNumber(data.live_birds)}
              hint={`Chicks: ${data.chicks} · Growers: ${data.growers} · Adults: ${data.adults}`}
              icon={<Bird className="w-5 h-5" />}
              accent="green"
            />
            <StatCard
              label="Laying Hens (Active)"
              value={fmtNumber(data.laying_hens)}
              hint={`Eligible hens: ${data.eligible_hens} · Hen-day today: ${fmtPct(data.hen_day_production_pct_today)}`}
              icon={<Egg className="w-5 h-5" />}
              accent="amber"
            />
            <StatCard
              label="Eggs Today / Month"
              value={`${fmtNumber(data.eggs_today)} / ${fmtNumber(data.eggs_this_month)}`}
              hint={`Available usable stock: ${fmtNumber(data.egg_stock_available)} eggs`}
              icon={<Egg className="w-5 h-5" />}
              accent="blue"
            />
            <StatCard
              label="Avg Recorded Weight"
              value={fmtWeightGrams(data.avg_recorded_weight_g)}
              hint={data.weight_basis_note}
              icon={<Scale className="w-5 h-5" />}
              accent="slate"
            />
          </div>

          {/* Care, Feed & Mortality KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
            <StatCard
              label="Feed Stock On Hand"
              value={fmtNumber(data.feed_stock_total, 1)}
              hint={
                data.low_feed_products > 0
                  ? `${data.low_feed_products} product(s) at/below reorder level`
                  : 'All feed products above reorder threshold'
              }
              icon={<Wheat className="w-5 h-5" />}
              accent={data.low_feed_products > 0 ? 'amber' : 'green'}
            />
            <StatCard
              label="Active Sickness Cases"
              value={fmtNumber(data.active_sickness_events)}
              hint={`${fmtNumber(data.active_affected_birds)} bird(s) currently affected`}
              icon={<HeartPulse className="w-5 h-5" />}
              accent={data.active_sickness_events > 0 ? 'red' : 'green'}
            />
            <StatCard
              label="Deaths Today / Month"
              value={`${fmtNumber(data.deaths_today)} / ${fmtNumber(data.deaths_this_month)}`}
              hint="Reconciled directly with population ledger"
              icon={<AlertTriangle className="w-5 h-5" />}
              accent={data.deaths_today > 0 ? 'red' : 'slate'}
            />
            {isAdminOrManager ? (
              <StatCard
                label="Operating Profit (Month)"
                value={fmtCurrency(data.profit_this_month, data.currency)}
                hint={`Rev: ${fmtCurrency(data.revenue_this_month, data.currency)} · Exp: ${fmtCurrency(data.expenses_this_month, data.currency)}`}
                icon={<TrendingUp className="w-5 h-5" />}
                accent={data.profit_this_month >= 0 ? 'green' : 'red'}
              />
            ) : (
              <StatCard
                label="Open Alerts"
                value={fmtNumber(data.open_alerts_count)}
                hint={`${data.critical_alerts_count} critical alert(s)`}
                icon={<AlertTriangle className="w-5 h-5" />}
                accent={data.critical_alerts_count > 0 ? 'red' : 'slate'}
              />
            )}
          </div>

          {isAdminOrManager && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
              <StatCard
                label="Recognized Revenue (Month)"
                value={fmtCurrency(data.revenue_this_month, data.currency)}
                hint="Total net sales recorded this month"
                icon={<Wallet className="w-5 h-5" />}
                accent="blue"
              />
              <StatCard
                label="Cash Collected (Month)"
                value={fmtCurrency(data.cash_collected_this_month, data.currency)}
                hint="Reported separately from recognized revenue"
                icon={<Banknote className="w-5 h-5" />}
                accent="green"
              />
              <StatCard
                label="Accounts Receivable"
                value={fmtCurrency(data.receivables_total, data.currency)}
                hint="Outstanding customer balances across all sales"
                icon={<Wallet className="w-5 h-5" />}
                accent={data.receivables_total > 0 ? 'amber' : 'slate'}
              />
            </div>
          )}

          {/* Charts */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5 mb-6">
            <Card className="p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">14-Day Egg Production</h2>
                  <p className="text-xs text-slate-500">Total collected vs. usable eggs</p>
                </div>
                <Badge color="green">Eggs</Badge>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.egg_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tickFormatter={(v) => String(v).slice(5)} fontSize={11} />
                    <YAxis fontSize={11} allowDecimals={false} />
                    <Tooltip />
                    <Legend />
                    <Area
                      type="monotone"
                      dataKey="total"
                      name="Total Collected"
                      stroke="#0f5132"
                      fill="#d1fae5"
                      strokeWidth={2}
                    />
                    <Area
                      type="monotone"
                      dataKey="usable"
                      name="Usable Eggs"
                      stroke="#d97706"
                      fill="#fef3c7"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    {isAdminOrManager ? '6-Month Financial Overview' : 'Population by Shed'}
                  </h2>
                  <p className="text-xs text-slate-500">
                    {isAdminOrManager
                      ? 'Revenue, Expenses, Operating Profit & Cash Received'
                      : 'Current occupancy vs shed capacity'}
                  </p>
                </div>
                <Badge color="blue">{isAdminOrManager ? data.currency : 'Sheds'}</Badge>
              </div>
              <div className="h-64">
                {isAdminOrManager ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.finance_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" fontSize={11} />
                      <YAxis fontSize={11} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="revenue" name="Revenue" fill="#0f5132" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="expenses" name="Expenses" fill="#dc2626" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="cash" name="Cash Collected" fill="#0284c7" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.population_by_shed}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" fontSize={11} />
                      <YAxis fontSize={11} allowDecimals={false} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="occupancy" name="Occupancy" fill="#0f5132" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="capacity" name="Capacity" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </Card>
          </div>

          {/* Shed occupancy & Feed balances */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <Card className="p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-900">Shed Occupancy</h2>
                <Link to="/sheds" className="text-xs font-medium text-brand-700 hover:underline">
                  Manage Sheds
                </Link>
              </div>
              {data.population_by_shed.length === 0 ? (
                <p className="text-xs text-slate-500 py-6 text-center">
                  No sheds registered yet. Create a shed to begin onboarding flocks.
                </p>
              ) : (
                <div className="space-y-3">
                  {data.population_by_shed.map((s) => {
                    const pct = s.capacity > 0 ? Math.min(100, (s.occupancy / s.capacity) * 100) : 0;
                    return (
                      <div key={s.shed_id}>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="font-medium text-slate-800">{s.name}</span>
                          <span className="text-slate-500">
                            {s.occupancy} / {s.capacity} ({pct.toFixed(0)}%)
                          </span>
                        </div>
                        <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full transition-all ${
                              pct >= 95 ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-brand-600'
                            }`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-900">Feed Balances</h2>
                <Link to="/feed" className="text-xs font-medium text-brand-700 hover:underline">
                  Manage Feed
                </Link>
              </div>
              {data.feed_balances.length === 0 ? (
                <p className="text-xs text-slate-500 py-6 text-center">
                  No feed products registered yet.
                </p>
              ) : (
                <div className="divide-y divide-slate-100">
                  {data.feed_balances.map((f) => (
                    <div key={f.id} className="flex items-center justify-between py-2.5 text-sm">
                      <div>
                        <div className="font-medium text-slate-800">{f.name}</div>
                        <div className="text-xs text-slate-500">
                          Reorder at {f.reorder_threshold} {f.unit}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold tabular-nums">
                          {f.on_hand} {f.unit}
                        </span>
                        <Badge color={f.is_low ? 'amber' : 'green'}>{f.is_low ? 'Low' : 'OK'}</Badge>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
