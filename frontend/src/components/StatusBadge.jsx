import { CheckCircle2, AlertTriangle, XCircle, Loader2 } from 'lucide-react';

const STATUS_STYLES = {
  healthy: {
    classes: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Icon: CheckCircle2,
  },
  connected: {
    classes: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Icon: CheckCircle2,
  },
  reachable: {
    classes: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Icon: CheckCircle2,
  },
  degraded: {
    classes: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    Icon: AlertTriangle,
  },
  unreachable: {
    classes: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    Icon: AlertTriangle,
  },
  unhealthy: {
    classes: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    Icon: XCircle,
  },
  error: {
    classes: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    Icon: XCircle,
  },
  loading: {
    classes: 'bg-slate-800 text-slate-300 border-slate-700',
    Icon: Loader2,
  },
};

export function StatusBadge({ status, label }) {
  const normalized = (status || 'loading').toLowerCase();
  const config = STATUS_STYLES[normalized] || STATUS_STYLES.loading;
  const Icon = config.Icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${config.classes}`}
    >
      <Icon
        className={`h-3.5 w-3.5 ${normalized === 'loading' ? 'animate-spin' : ''}`}
      />
      <span className="capitalize">{label || normalized}</span>
    </span>
  );
}
