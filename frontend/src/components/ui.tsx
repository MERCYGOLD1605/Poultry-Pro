import React, { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Download, X, Loader2, Inbox } from 'lucide-react';
import { downloadFile } from '../lib/api';

export const Card: React.FC<{ children: React.ReactNode; className?: string }> = ({
  children,
  className = '',
}) => (
  <div className={`bg-white rounded-xl border border-slate-200/80 shadow-sm ${className}`}>
    {children}
  </div>
);

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="sticky top-[58px] lg:top-0 z-20 -mx-1 px-1 py-3 bg-slate-50/95 backdrop-blur border-b border-slate-200/70 mb-6 flex flex-row items-center justify-between gap-2 sm:gap-4">
    <div className="min-w-0 flex-1">
      <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{title}</h1>
      {subtitle && <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>}
    </div>
    <PageHeaderActions actions={actions} />
  </div>
);

const PageHeaderActions: React.FC<{ actions?: React.ReactNode }> = ({ actions }) => {
  const { pathname } = useLocation();
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState('');
  const section = pathname.replace(/^\/+|\/+$/g, '') || 'dashboard';

  const exportAll = async () => {
    setExporting(true);
    setError('');
    try {
      await downloadFile(`/exports/${section}`, `poultrypro_${section}.xlsx`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="min-w-0 max-w-[68%] shrink-0">
      <div className="page-header-actions">
        {actions}
        <Button size="sm" variant="secondary" onClick={exportAll} loading={exporting}>
          <Download className="h-3.5 w-3.5" /> Export All Data
        </Button>
      </div>
      {error && <p className="mt-1 text-xs text-red-700" role="alert">{error}</p>}
    </div>
  );
};

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
    size?: 'sm' | 'md';
    loading?: boolean;
  }
> = ({ variant = 'primary', size = 'md', loading = false, className = '', children, disabled, ...rest }) => {
  const variants = {
    primary: 'bg-brand-700 hover:bg-brand-800 text-white shadow-sm',
    secondary: 'bg-white hover:bg-slate-50 text-slate-700 border border-slate-300',
    danger: 'bg-red-600 hover:bg-red-700 text-white shadow-sm',
    ghost: 'bg-transparent hover:bg-slate-100 text-slate-600',
  };
  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
  };
  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex min-h-10 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg font-medium transition-[transform,background-color,color,box-shadow] duration-200 disabled:opacity-50 disabled:cursor-not-allowed active:scale-[0.96] ${variants[variant]} ${sizes[size]} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  );
};

export const Badge: React.FC<{
  color?: 'green' | 'amber' | 'red' | 'blue' | 'slate';
  children: React.ReactNode;
}> = ({ color = 'slate', children }) => {
  const styles = {
    green: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    amber: 'bg-amber-50 text-amber-700 ring-amber-200',
    red: 'bg-red-50 text-red-700 ring-red-200',
    blue: 'bg-sky-50 text-sky-700 ring-sky-200',
    slate: 'bg-slate-100 text-slate-700 ring-slate-200',
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ring-1 ring-inset ${styles[color]}`}>
      {children}
    </span>
  );
};

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
  accent?: 'green' | 'amber' | 'red' | 'blue' | 'slate';
}> = ({ label, value, hint, icon, accent = 'green' }) => {
  const accentBg = {
    green: 'bg-emerald-50 text-brand-700',
    amber: 'bg-amber-50 text-amber-600',
    red: 'bg-red-50 text-red-600',
    blue: 'bg-sky-50 text-sky-600',
    slate: 'bg-slate-100 text-slate-600',
  };
  return (
    <Card className="p-4 flex items-start justify-between gap-3">
      <div className="min-w-0">
        <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</p>
        <p className="text-2xl font-bold text-slate-900 mt-1 tabular-nums truncate">{value}</p>
        {hint && <p className="text-xs text-slate-500 mt-1 leading-snug">{hint}</p>}
      </div>
      {icon && <div className={`p-2.5 rounded-lg shrink-0 ${accentBg[accent]}`}>{icon}</div>}
    </Card>
  );
};

export const EmptyState: React.FC<{ title: string; description?: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
    <div className="p-3 rounded-full bg-slate-100 text-slate-400 mb-3">
      <Inbox className="w-6 h-6" />
    </div>
    <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
    {description && <p className="text-xs text-slate-500 mt-1 max-w-sm">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const AlertBanner: React.FC<{ type: 'error' | 'success' | 'info'; message: string; onClose?: () => void }> = ({
  type,
  message,
  onClose,
}) => {
  const styles = {
    error: 'bg-red-50 border-red-200 text-red-800',
    success: 'bg-emerald-50 border-emerald-200 text-emerald-800',
    info: 'bg-sky-50 border-sky-200 text-sky-800',
  };
  return (
    <div role="status" aria-live="polite" className={`flex items-start justify-between gap-2 px-4 py-3 rounded-lg border text-sm mb-4 ${styles[type]} ${type === 'success' ? 'confirmation-pulse' : ''}`}>
      <span>{message}</span>
      {onClose && (
        <button onClick={onClose} className="opacity-70 hover:opacity-100">
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
};

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  maxWidth?: string;
}> = ({ open, onClose, title, children, maxWidth = 'max-w-lg' }) => {
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const dialog = dialogRef.current;
    const focusableSelector = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== 'Tab' || !dialog) return;
      const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(focusableSelector));
      if (focusable.length === 0) {
        event.preventDefault();
        dialog.focus();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    closeRef.current?.focus();
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      previousFocus?.focus();
    };
  }, [open]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-[1px] p-4 overflow-y-auto">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} className={`masked-reveal bg-white rounded-2xl shadow-xl border border-slate-200 w-full ${maxWidth} max-h-[90vh] flex flex-col`}>
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <button
            ref={closeRef}
            onClick={onClose}
            className="min-h-10 min-w-10 p-1 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close modal"
            type="button"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
};

export const Field: React.FC<{ label: string; required?: boolean; children: React.ReactNode; hint?: string }> = ({
  label,
  required,
  children,
  hint,
}) => (
  <label className="block">
    <span className="block text-xs font-medium text-slate-700 mb-1">
      {label} {required && <span className="text-red-500">*</span>}
    </span>
    {children}
    {hint && <span className="block text-[11px] text-slate-400 mt-1">{hint}</span>}
  </label>
);

export const inputCls =
  'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20';

export const TableWrap: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="overflow-auto max-h-[65vh]">{children}</div>
);

export const Spinner: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => (
  <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
    <Loader2 className="w-5 h-5 animate-spin text-brand-700" />
    <span>{label}</span>
  </div>
);

export const Tabs: React.FC<{
  tabs: { key: string; label: string }[];
  active: string;
  onChange: (key: string) => void;
}> = ({ tabs, active, onChange }) => (
  <div className="flex flex-wrap gap-1 border-b border-slate-200 mb-5">
    {tabs.map((t) => (
      <button
        key={t.key}
        onClick={() => onChange(t.key)}
        className={`min-h-11 px-4 py-2.5 text-sm font-medium border-b-2 transition -mb-px ${
          active === t.key
            ? 'border-brand-700 text-brand-700'
            : 'border-transparent text-slate-500 hover:text-slate-800'
        }`}
      >
        {t.label}
      </button>
    ))}
  </div>
);
