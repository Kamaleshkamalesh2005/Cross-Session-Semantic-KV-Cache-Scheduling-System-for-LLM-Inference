import { AlertCircle, RefreshCw } from 'lucide-react';

export function ErrorBanner({ error, onRetry, retryLabel = 'Retry Request' }) {
  if (!error) return null;

  return (
    <div
      role="alert"
      className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <p className="text-sm font-semibold text-rose-200">
              Backend Communication Error
            </p>
            {error.code && (
              <span className="text-xs px-2 py-0.5 rounded bg-rose-950/80 text-rose-300 border border-rose-500/30 font-mono">
                {error.code}
              </span>
            )}
          </div>
          <p className="text-sm text-rose-200/90">{error.message}</p>
          {error.details && (
            <p className="text-xs text-rose-300/70 font-mono break-all">
              {typeof error.details === 'string'
                ? error.details
                : JSON.stringify(error.details)}
            </p>
          )}
        </div>
      </div>

      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-100 text-xs font-medium border border-rose-500/40 transition-colors shrink-0"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          {retryLabel}
        </button>
      )}
    </div>
  );
}
