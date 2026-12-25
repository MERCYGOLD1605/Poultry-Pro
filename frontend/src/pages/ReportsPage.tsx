import React, { useEffect, useRef, useState } from 'react';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { api, downloadFile } from '../lib/api';
import { humanize, monthStartISO, todayISO } from '../lib/format';
import type { ReportData } from '../types';
import { AlertBanner, Badge, Button, Card, Field, PageHeader, Spinner, TableWrap, inputCls } from '../components/ui';

const REPORT_TYPES = [
  { key: 'summary', label: 'Executive Summary' },
  { key: 'population', label: 'Population Ledger & Reconciliation' },
  { key: 'eggs', label: 'Egg Collection & Inventory' },
  { key: 'weights', label: 'Weight Tracking' },
  { key: 'feed', label: 'Feed Stock Ledger' },
  { key: 'health', label: 'Health, Vaccination & Mortality' },
  { key: 'sales', label: 'Sales & Payments' },
  { key: 'financial', label: 'Financial (Revenue vs Profit vs Cash)' },
];

export const ReportsPage: React.FC = () => {
  const [reportType, setReportType] = useState('summary');
  const [summaryPeriod, setSummaryPeriod] = useState<'week' | 'month' | 'year'>('month');
  const [startDate, setStartDate] = useState(monthStartISO());
  const [endDate, setEndDate] = useState(todayISO());
  const [report, setReport] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);
  const loadSequence = useRef(0);

  const load = async () => {
    const sequence = ++loadSequence.current;
    setLoading(true);
    setMsg(null);
    try {
      const periodQuery = reportType === 'summary' ? `&period=${summaryPeriod}` : '';
      const data = await api.get<ReportData>(
        `/reports/${reportType}?start_date=${startDate}&end_date=${endDate}${periodQuery}`
      );
      if (sequence === loadSequence.current) setReport(data);
    } catch (err) {
      if (sequence === loadSequence.current) {
        setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Failed to generate report' });
      }
    } finally {
      if (sequence === loadSequence.current) setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [reportType, summaryPeriod, startDate, endDate]);

  const handleExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt);
    setMsg(null);
    try {
      const periodQuery = reportType === 'summary' ? `&period=${summaryPeriod}` : '';
      await downloadFile(
        `/reports/${reportType}/export?format=${fmt}&start_date=${startDate}&end_date=${endDate}${periodQuery}`,
        `poultrypro_${reportType}${reportType === 'summary' ? `_${summaryPeriod}` : ''}.${fmt}`
      );
      setMsg({ type: 'success', text: `Exported ${fmt.toUpperCase()} report successfully.` });
    } catch (err) {
      setMsg({ type: 'error', text: err instanceof Error ? err.message : 'Export failed' });
    } finally {
      setExporting(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Reports & Exports"
        subtitle="View operational and financial reports by date range, group summaries by week, month, or year, and export them."
        actions={
          <>
            <Button size="sm" variant="secondary" onClick={() => handleExport('csv')} loading={exporting === 'csv'}>
              <Download className="w-3.5 h-3.5" /> CSV
            </Button>
            <Button size="sm" variant="secondary" onClick={() => handleExport('xlsx')} loading={exporting === 'xlsx'}>
              <FileSpreadsheet className="w-3.5 h-3.5" /> Excel
            </Button>
            <Button size="sm" onClick={() => handleExport('pdf')} loading={exporting === 'pdf'}>
              <FileText className="w-3.5 h-3.5" /> PDF
            </Button>
          </>
        }
      />

      {msg && <AlertBanner type={msg.type} message={msg.text} onClose={() => setMsg(null)} />}

      <Card className="p-4 mb-5">
        <div className={`grid grid-cols-1 gap-3 ${reportType === 'summary' ? 'md:grid-cols-4' : 'md:grid-cols-3'}`}>
          <Field label="Report Type">
            <select className={inputCls} value={reportType} onChange={(e) => setReportType(e.target.value)}>
              {REPORT_TYPES.map((r) => (
                <option key={r.key} value={r.key}>{r.label}</option>
              ))}
            </select>
          </Field>
          {reportType === 'summary' && (
            <Field label="Summary Grouping">
              <select
                className={inputCls}
                value={summaryPeriod}
                onChange={(e) => setSummaryPeriod(e.target.value as 'week' | 'month' | 'year')}
              >
                <option value="week">Week-wise</option>
                <option value="month">Month-wise</option>
                <option value="year">Year-wise</option>
              </select>
            </Field>
          )}
          <Field label="Start Date">
            <input type="date" className={inputCls} value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </Field>
          <Field label="End Date">
            <input type="date" className={inputCls} value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </Field>
        </div>
      </Card>

      {loading && <Spinner label="Generating report..." />}

      {report && !loading && (
        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">{report.title}</h2>
                <p className="text-xs text-slate-500">
                  Period: {report.start_date} to {report.end_date} · Currency: {report.currency}
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(report.reconciliation).map(([k, v]) => (
                  <Badge key={k} color={v === false ? 'red' : 'green'}>
                    {humanize(k)}: {String(v)}
                  </Badge>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {Object.entries(report.summary).map(([k, v]) => (
                <div key={k} className="bg-slate-50 border border-slate-200/80 rounded-lg p-3">
                  <div className="text-[11px] text-slate-500 uppercase tracking-wide">{humanize(k)}</div>
                  <div className="text-base font-bold text-slate-900 mt-0.5 tabular-nums truncate">
                    {v === null ? 'N/A' : String(v)}
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <TableWrap>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    {report.columns.map((c) => (
                      <th key={c} className="px-4 py-3 whitespace-nowrap">{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.rows.length === 0 ? (
                    <tr>
                      <td colSpan={report.columns.length} className="px-4 py-8 text-center text-xs text-slate-500">
                        No transactions found for the selected date range.
                      </td>
                    </tr>
                  ) : (
                    report.rows.map((row, i) => (
                      <tr key={i} className="hover:bg-slate-50/60">
                        {report.columns.map((c) => (
                          <td key={c} className="px-4 py-2.5 whitespace-nowrap">
                            {row[c] === null || row[c] === undefined ? 'N/A' : String(row[c])}
                          </td>
                        ))}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </TableWrap>
          </Card>
        </div>
      )}
    </div>
  );
};
