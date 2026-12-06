import { useCallback, useEffect, useState } from 'react';
import {
  RefreshCw,
  Database,
  Server,
  Bot,
  Clock,
  Sparkles,
} from 'lucide-react';
import { fetchHealthStatus } from '../api/healthApi';
import { API_BASE_URL } from '../api/client';
import { Card } from '../components/Card';
import { StatusBadge } from '../components/StatusBadge';
import { ErrorBanner } from '../components/ErrorBanner';
import { LatencyChart } from '../components/LatencyChart';

const PROJECT_TITLE =
  import.meta.env.VITE_APP_TITLE ||
  'Cross-Session Semantic KV-Cache Scheduling System for LLM Inference';

export function HomePage() {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [samples, setSamples] = useState([]);

  const loadHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data, roundTripMs } = await fetchHealthStatus();
      setHealth(data);
      const timeLabel = new Date().toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
      setSamples((prev) => [
        ...prev.slice(-14),
        {
          time: timeLabel,
          roundTripMs,
          sqliteMs: data?.database?.latency_ms ?? 0,
        },
      ]);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHealth();
  }, [loadHealth]);

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950/40 p-6 sm:p-8">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-2 max-w-3xl">
            <div className="inline-flex items-center gap-2 text-xs font-medium text-indigo-300 bg-indigo-500/10 border border-indigo-500/25 px-3 py-1 rounded-full">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Foundational System Integration</span>
            </div>
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-white">
              {PROJECT_TITLE}
            </h2>
            <p className="text-sm text-slate-300 leading-relaxed">
              Base full-stack workspace verifying React, Axios, FastAPI, SQLite,
              and local Ollama connectivity prior to implementing semantic KV-cache
              indexing and cross-session scheduling modules.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <StatusBadge status={loading && !health ? 'loading' : health?.status || (error ? 'error' : 'loading')} />
            <button
              type="button"
              onClick={loadHealth}
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-medium transition-colors"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              <span>{loading ? 'Checking...' : 'Check Health'}</span>
            </button>
          </div>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadHealth} />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card
          title="FastAPI Backend"
          subtitle={API_BASE_URL}
          icon={Server}
          action={
            <StatusBadge
              status={
                loading && !health
                  ? 'loading'
                  : error
                  ? 'error'
                  : health?.status || 'loading'
              }
            />
          }
        >
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Environment</dt>
              <dd className="font-mono text-slate-200">
                {health?.environment || '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">API Version</dt>
              <dd className="font-mono text-slate-200">
                {health?.version || '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Embedding Model</dt>
              <dd className="font-mono text-slate-200 truncate">
                {health?.embedding_model || '—'}
              </dd>
            </div>
          </dl>
        </Card>

        <Card
          title="SQLite Database"
          subtitle="WAL-enabled relational store"
          icon={Database}
          action={
            <StatusBadge
              status={
                loading && !health
                  ? 'loading'
                  : health?.database?.status || (error ? 'error' : 'loading')
              }
            />
          }
        >
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Query Latency</dt>
              <dd className="font-mono text-slate-200">
                {health?.database?.latency_ms != null
                  ? `${health.database.latency_ms} ms`
                  : '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Schema Version</dt>
              <dd className="font-mono text-slate-200">
                {health?.database?.schema_version || '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">DB Path</dt>
              <dd
                className="font-mono text-xs text-slate-300 truncate max-w-[180px]"
                title={health?.database?.database_path}
              >
                {health?.database?.database_path || '—'}
              </dd>
            </div>
          </dl>
        </Card>

        <Card
          title="Ollama LLM Runtime"
          subtitle={health?.ollama?.base_url || 'Local inference endpoint'}
          icon={Bot}
          action={
            <StatusBadge
              status={
                loading && !health
                  ? 'loading'
                  : health?.ollama?.status || (error ? 'error' : 'loading')
              }
            />
          }
        >
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Target Model</dt>
              <dd className="font-mono text-slate-200">
                {health?.ollama?.configured_model || 'llama3.2:1b'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Model Pulled</dt>
              <dd className="font-mono text-slate-200">
                {health?.ollama?.model_available === true
                  ? 'Yes'
                  : health?.ollama?.model_available === false
                  ? 'No'
                  : 'Unknown'}
              </dd>
            </div>
            <div className="flex justify-between gap-2 items-center">
              <dt className="text-slate-400 flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                Last Checked
              </dt>
              <dd className="font-mono text-xs text-slate-300">
                {health?.timestamp
                  ? new Date(health.timestamp).toLocaleTimeString()
                  : '—'}
              </dd>
            </div>
          </dl>
        </Card>
      </div>

      <LatencyChart samples={samples} />
    </div>
  );
}
