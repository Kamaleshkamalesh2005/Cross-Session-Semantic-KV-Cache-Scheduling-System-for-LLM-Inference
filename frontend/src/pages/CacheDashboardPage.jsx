import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  ArrowRightLeft,
  Cpu,
  Database,
  HardDrive,
  Info,
  Layers,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Target,
  Trash2,
  Zap,
} from 'lucide-react';
import {
  evictCacheEntries,
  fetchCacheEntries,
  fetchCacheOverview,
  fetchSchedulerConfig,
  migrateCacheEntry,
  runCompatibilityCheck,
  updateSchedulerConfig,
} from '../api/cacheApi';
import { fetchInferenceMetrics } from '../api/chatApi';
import { Card } from '../components/Card';
import { CacheTierCharts } from '../components/CacheTierCharts';
import { ErrorBanner } from '../components/ErrorBanner';

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}

const TIER_BADGE = {
  GPU: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  RAM: 'bg-blue-500/15 text-blue-300 border-blue-500/35',
  SSD: 'bg-purple-500/15 text-purple-300 border-purple-500/35',
  EVICTED: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
};

export function CacheDashboardPage({ healthError, onRefreshStatus }) {
  const [overview, setOverview] = useState(null);
  const [entries, setEntries] = useState([]);
  const [schedulerCfg, setSchedulerCfg] = useState(null);
  const [chatMetrics, setChatMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [error, setError] = useState(null);

  // Scheduler migrate/evict controls
  const [selectedCacheId, setSelectedCacheId] = useState('');
  const [migrateTargetTier, setMigrateTargetTier] = useState('RAM');

  // Compatibility validator state
  const [incomingPrompt, setIncomingPrompt] = useState('What is machine learning?');
  const [overrideModelRev, setOverrideModelRev] = useState('');
  const [overridePosition, setOverridePosition] = useState(0);
  const [compatResult, setCompatResult] = useState(null);

  const loadDashboard = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      setError(null);
      try {
        await onRefreshStatus?.();
        const [ov, ent, sched, metrics] = await Promise.all([
          fetchCacheOverview(),
          fetchCacheEntries({ includeEvicted: true }),
          fetchSchedulerConfig(),
          fetchInferenceMetrics(),
        ]);
        setOverview(ov);
        setEntries(ent);
        setSchedulerCfg(sched);
        setChatMetrics(metrics);

        const firstActive = ent.find((e) => e.storage_tier !== 'EVICTED');
        setSelectedCacheId((prev) => {
          if (prev && ent.some((e) => e.cache_id === prev && e.storage_tier !== 'EVICTED')) {
            return prev;
          }
          return firstActive ? firstActive.cache_id : '';
        });
      } catch (err) {
        setError(err);
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [onRefreshStatus]
  );

  useEffect(() => {
    loadDashboard(false);
  }, [loadDashboard]);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const id = setInterval(() => {
      loadDashboard(true);
    }, 10000);
    return () => clearInterval(id);
  }, [autoRefresh, loadDashboard]);

  const handleAlgorithmSwitch = async (algorithm) => {
    setBusyAction(true);
    setError(null);
    try {
      await updateSchedulerConfig({ algorithm, rebalanceNow: true });
      await loadDashboard();
    } catch (err) {
      setError(err);
    } finally {
      setBusyAction(false);
    }
  };

  const handleMigrateSelected = async () => {
    setBusyAction(true);
    setError(null);
    try {
      if (selectedCacheId) {
        await migrateCacheEntry({
          cacheId: selectedCacheId,
          targetTier: migrateTargetTier,
        });
      } else {
        await migrateCacheEntry({ rebalanceAll: true });
      }
      await loadDashboard();
    } catch (err) {
      setError(err);
    } finally {
      setBusyAction(false);
    }
  };

  const handleEvictSelected = async (cacheId = null, tier = null) => {
    setBusyAction(true);
    setError(null);
    try {
      await evictCacheEntries({
        cacheId: cacheId || selectedCacheId || null,
        tier,
        count: 1,
      });
      await loadDashboard();
    } catch (err) {
      setError(err);
    } finally {
      setBusyAction(false);
    }
  };

  const handleCompatibilityTest = async (e) => {
    e.preventDefault();
    if (!selectedCacheId || !incomingPrompt.trim()) return;
    setBusyAction(true);
    setError(null);
    try {
      const res = await runCompatibilityCheck({
        cacheId: selectedCacheId,
        incomingPrompt: incomingPrompt.trim(),
        modelRevision: overrideModelRev.trim() || null,
        positionOffset: Number(overridePosition) || 0,
      });
      setCompatResult(res);
      await loadDashboard();
    } catch (err) {
      setError(err);
    } finally {
      setBusyAction(false);
    }
  };

  const activeError = error || healthError;
  const activeEntries = entries.filter((e) => e.storage_tier !== 'EVICTED');

  return (
    <div className="space-y-6">
      {/* Header & Real-Time Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">
            KV-Cache Monitoring &amp; Scheduling Dashboard
          </h2>
          <p className="text-xs sm:text-sm text-slate-400 mt-0.5">
            Live tier capacity tracking, utility-based scheduling, compatibility checks, and inference telemetry
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            type="button"
            onClick={() => setAutoRefresh((v) => !v)}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border transition-colors ${
              autoRefresh
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35'
                : 'bg-slate-900 text-slate-400 border-slate-800'
            }`}
          >
            <Activity className="h-3.5 w-3.5" />
            <span>Auto-Refresh: {autoRefresh ? 'ON (10s)' : 'OFF'}</span>
          </button>

          <button
            type="button"
            onClick={() => loadDashboard(false)}
            disabled={loading || busyAction}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600/20 hover:bg-blue-600/35 text-blue-200 text-xs font-semibold border border-blue-500/35 transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Mode & Hardware Availability Notices */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <div className="lg:col-span-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 flex items-start gap-3">
          <Info className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
          <p className="text-xs text-amber-200/95 leading-relaxed">
            {overview?.mode_notice ||
              'Simulated KV-Cache Management Mode: Ollama HTTP API does not expose raw KV tensors. Entries track tokenized prefixes, computed tensor footprints, strict compatibility checks, and SQLite/SSD tier placement.'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0f1629] px-4 py-3 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-4 w-4 text-slate-400 shrink-0" />
            <div>
              <p className="text-[11px] text-slate-400">Host Hardware Telemetry</p>
              <p className="text-xs font-semibold text-slate-200">
                {overview?.hardware_metrics_available
                  ? overview.hardware_status_message
                  : 'Hardware metrics unavailable'}
              </p>
            </div>
          </div>
          <span
            className={`px-2 py-0.5 rounded-full text-[10px] font-mono border ${
              overview?.hardware_metrics_available
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35'
                : 'bg-slate-800 text-slate-400 border-slate-700'
            }`}
          >
            {overview?.hardware_metrics_available ? 'LIVE' : 'N/A'}
          </span>
        </div>
      </div>

      <ErrorBanner error={activeError} onRetry={() => loadDashboard(false)} />

      {/* TOP SUMMARY CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card bodyClassName="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Total Cache Entries</span>
            <div className="p-1.5 rounded-lg bg-blue-500/15 text-blue-400">
              <Layers className="h-4 w-4" />
            </div>
          </div>
          <p className="text-2xl font-bold text-white mt-2 tabular-nums">
            {overview?.total_active_entries ?? '—'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            Evicted: {overview?.total_evicted_entries ?? 0}
          </p>
        </Card>

        <Card bodyClassName="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Cache Hit Rate</span>
            <div className="p-1.5 rounded-lg bg-purple-500/15 text-purple-400">
              <Target className="h-4 w-4" />
            </div>
          </div>
          <p className="text-2xl font-bold text-white mt-2 tabular-nums">
            {overview?.simulated_hit_rate_pct != null
              ? `${overview.simulated_hit_rate_pct.toFixed(1)}%`
              : '—'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            Simulated KV ({overview?.compatibility_checks_passed ?? 0} passed /{' '}
            {(overview?.compatibility_checks_passed ?? 0) +
              (overview?.compatibility_checks_rejected ?? 0)}{' '}
            checks)
          </p>
        </Card>

        <Card bodyClassName="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Average Inference Latency</span>
            <div className="p-1.5 rounded-lg bg-amber-500/15 text-amber-400">
              <Zap className="h-4 w-4" />
            </div>
          </div>
          <p className="text-2xl font-bold text-white mt-2 tabular-nums">
            {chatMetrics?.avg_latency_ms != null
              ? `${Math.round(chatMetrics.avg_latency_ms)} ms`
              : '—'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            Across {chatMetrics?.assistant_turns ?? 0} Ollama turn(s)
          </p>
        </Card>

        <Card bodyClassName="p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Active Sessions</span>
            <div className="p-1.5 rounded-lg bg-emerald-500/15 text-emerald-400">
              <MessageSquare className="h-4 w-4" />
            </div>
          </div>
          <p className="text-2xl font-bold text-white mt-2 tabular-nums">
            {chatMetrics?.total_sessions ?? '—'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            {chatMetrics?.total_messages ?? 0} total stored messages
          </p>
        </Card>
      </div>

      {/* MEMORY TIER CARDS: GPU / RAM / SSD */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {(overview?.tiers || []).map((tier) => {
          const Icon =
            tier.tier === 'GPU' ? Cpu : tier.tier === 'RAM' ? Database : HardDrive;
          const barColor =
            tier.tier === 'GPU'
              ? 'from-emerald-500 to-teal-400'
              : tier.tier === 'RAM'
              ? 'from-blue-500 to-indigo-400'
              : 'from-purple-500 to-indigo-400';
          const memNoun = tier.tier === 'SSD' ? 'Storage' : 'Memory';

          return (
            <Card
              key={tier.tier}
              title={tier.tier === 'GPU' ? 'GPU CACHE' : tier.tier === 'RAM' ? 'RAM CACHE' : 'SSD CACHE'}
              subtitle={tier.tier_status}
              icon={Icon}
              action={
                <span
                  className={`px-2.5 py-0.5 rounded-full text-xs font-mono border ${TIER_BADGE[tier.tier]}`}
                >
                  {tier.entry_count} entries
                </span>
              }
            >
              <dl className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <dt className="text-slate-400">Used {memNoun}</dt>
                  <dd className="font-mono font-semibold text-white">
                    {formatBytes(tier.used_bytes)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Total Available {memNoun}</dt>
                  <dd className="font-mono text-slate-300">
                    {formatBytes(tier.free_bytes)} / {formatBytes(tier.capacity_bytes)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Usage Percentage</dt>
                  <dd className="font-mono text-indigo-300">{tier.utilization_pct}%</dd>
                </div>
              </dl>

              <div className="h-2 rounded-full bg-slate-800 overflow-hidden mt-3">
                <div
                  className={`h-full rounded-full bg-gradient-to-r ${barColor} transition-all`}
                  style={{
                    width: `${Math.min(100, Math.max(tier.entry_count > 0 ? 5 : 0, tier.utilization_pct))}%`,
                  }}
                />
              </div>

              <div className="flex items-center justify-between mt-3 pt-2.5 border-t border-slate-800/70">
                <span className="text-[11px] font-medium text-slate-300">
                  {tier.tier_status}
                </span>
                <button
                  type="button"
                  disabled={busyAction || tier.entry_count === 0}
                  onClick={() => handleEvictSelected(null, tier.tier)}
                  className="text-[11px] text-rose-300 hover:text-rose-200 disabled:opacity-40"
                >
                  Evict ({overview?.algorithm})
                </button>
              </div>
            </Card>
          );
        })}
      </div>

      {/* RECHARTS VISUALIZATIONS */}
      <CacheTierCharts tiers={overview?.tiers || []} entries={entries} />

      {/* SCHEDULER PANEL & COMPATIBILITY CHECKER */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card
          title="Scheduler Panel"
          subtitle="Select scheduling policy, inspect utility formula, and trigger Refresh / Evict / Migrate"
          icon={Sliders}
        >
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-2">
              {[
                { key: 'LRU', label: 'LRU' },
                { key: 'LFU', label: 'LFU' },
                { key: 'PROPOSED', label: 'Proposed Utility' },
              ].map((alg) => {
                const isSelected = schedulerCfg?.algorithm === alg.key;
                return (
                  <button
                    key={alg.key}
                    type="button"
                    disabled={busyAction}
                    onClick={() => handleAlgorithmSwitch(alg.key)}
                    className={`px-3 py-2.5 rounded-xl text-xs font-semibold border transition-all ${
                      isSelected
                        ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white border-blue-400/50 shadow-md'
                        : 'bg-[#11192e] text-slate-300 border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    {alg.label}
                  </button>
                );
              })}
            </div>

            {/* Entry Migrate / Evict Controls */}
            <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-3 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Target Cache Entry
                  </label>
                  <select
                    value={selectedCacheId}
                    onChange={(e) => setSelectedCacheId(e.target.value)}
                    className="w-full rounded-lg bg-slate-950/80 border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
                  >
                    <option value="">All Active Entries (Rebalance)</option>
                    {activeEntries.map((entry) => (
                      <option key={entry.cache_id} value={entry.cache_id}>
                        {entry.cache_id} ({entry.storage_tier}) · {entry.prompt_preview.slice(0, 30)}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Destination Tier (Migrate)
                  </label>
                  <select
                    value={migrateTargetTier}
                    onChange={(e) => setMigrateTargetTier(e.target.value)}
                    disabled={!selectedCacheId}
                    className="w-full rounded-lg bg-slate-950/80 border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 disabled:opacity-45 focus:outline-none focus:border-blue-500"
                  >
                    <option value="GPU">GPU (Hot Cache)</option>
                    <option value="RAM">RAM (Warm Cache)</option>
                    <option value="SSD">SSD (Cold Cache)</option>
                  </select>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={loading || busyAction}
                  onClick={() => loadDashboard(false)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                  Refresh
                </button>
                <button
                  type="button"
                  disabled={busyAction || activeEntries.length === 0}
                  onClick={handleMigrateSelected}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600/25 hover:bg-indigo-600/40 text-indigo-200 border border-indigo-500/35 disabled:opacity-40"
                >
                  <ArrowRightLeft className="h-3.5 w-3.5" />
                  Migrate
                </button>
                <button
                  type="button"
                  disabled={busyAction || activeEntries.length === 0}
                  onClick={() => handleEvictSelected(selectedCacheId || null, null)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-rose-600/20 hover:bg-rose-600/35 text-rose-200 border border-rose-500/35 disabled:opacity-40"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Evict
                </button>
              </div>
            </div>

            {schedulerCfg && (
              <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-3 space-y-2">
                <p className="text-xs font-semibold text-indigo-300 font-mono">
                  {schedulerCfg.formula_markdown}
                </p>
                <ul className="space-y-1 text-[11px] text-slate-400">
                  {schedulerCfg.normalization_notes.map((note) => (
                    <li key={note}>• {note}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </Card>

        {/* Interactive 6-Rule Compatibility Validator */}
        <Card
          title="KV-Cache Compatibility Validator"
          subtitle="Validates model, tokenizer, exact prefix, RoPE position, tensor config, and state"
          icon={ShieldCheck}
        >
          <form onSubmit={handleCompatibilityTest} className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Cached Entry (cache_id)
                </label>
                <select
                  value={selectedCacheId}
                  onChange={(e) => setSelectedCacheId(e.target.value)}
                  className="w-full rounded-lg bg-[#11192e] border border-slate-800 px-2.5 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
                >
                  <option value="">Select a cached entry...</option>
                  {activeEntries.map((entry) => (
                    <option key={entry.cache_id} value={entry.cache_id}>
                      {entry.cache_id} · {entry.prompt_preview.slice(0, 35)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Incoming Prompt
                </label>
                <input
                  type="text"
                  value={incomingPrompt}
                  onChange={(e) => setIncomingPrompt(e.target.value)}
                  placeholder="Enter prompt to validate..."
                  className="w-full rounded-lg bg-[#11192e] border border-slate-800 px-2.5 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Model Revision Override (optional)
                </label>
                <input
                  type="text"
                  value={overrideModelRev}
                  onChange={(e) => setOverrideModelRev(e.target.value)}
                  placeholder="Default: ollama-llama3.2-1b-q4_k_m"
                  className="w-full rounded-lg bg-[#11192e] border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Position Offset
                </label>
                <input
                  type="number"
                  value={overridePosition}
                  onChange={(e) => setOverridePosition(e.target.value)}
                  min={0}
                  className="w-full rounded-lg bg-[#11192e] border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={busyAction || !selectedCacheId || !incomingPrompt.trim()}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-45 text-white text-xs font-semibold transition-colors"
            >
              <ShieldCheck className="h-4 w-4" />
              <span>Validate Compatibility</span>
            </button>
          </form>

          {compatResult && (
            <div className="mt-4 rounded-xl bg-[#11192e] border border-slate-800/90 p-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {compatResult.is_compatible ? (
                    <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <ShieldAlert className="h-4 w-4 text-rose-400" />
                  )}
                  <span
                    className={`text-xs font-semibold ${
                      compatResult.is_compatible ? 'text-emerald-300' : 'text-rose-300'
                    }`}
                  >
                    {compatResult.is_compatible
                      ? 'Compatible (Simulated KV Mode)'
                      : 'Incompatible for KV Reuse'}
                  </span>
                </div>
                <span className="text-[11px] font-mono text-slate-400">
                  Prefix: {compatResult.matched_prefix_tokens}/{compatResult.incoming_token_count}
                </span>
              </div>

              <ul className="space-y-1">
                {compatResult.checks.map((chk) => (
                  <li
                    key={chk.name}
                    className="text-[11px] rounded-lg bg-slate-950/60 border border-slate-800/70 px-2.5 py-1 flex items-center justify-between gap-2"
                  >
                    <span className="text-slate-300 truncate">
                      <strong className="text-slate-100">{chk.name}:</strong> {chk.detail}
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded font-mono text-[10px] shrink-0 ${
                        chk.passed
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-rose-500/15 text-rose-300'
                      }`}
                    >
                      {chk.passed ? 'PASS' : 'FAIL'}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>
      </div>

      {/* CACHE TABLE WITH EXACT REQUIRED COLUMNS */}
      <Card
        title="KV-Cache Entries Table"
        subtitle="Real-time SQLite metadata across GPU, RAM, SSD, and Evicted entries"
        icon={Layers}
      >
        {entries.length === 0 ? (
          <p className="text-sm text-slate-400 py-4 text-center">
            No cache entries stored yet. Send prompts in the Chat tab to populate the cache table.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-3 font-medium">Cache ID</th>
                  <th className="py-2.5 pr-3 font-medium">Session</th>
                  <th className="py-2.5 pr-3 font-medium">Prompt</th>
                  <th className="py-2.5 pr-3 font-medium">Access Frequency</th>
                  <th className="py-2.5 pr-3 font-medium">Last Accessed</th>
                  <th className="py-2.5 pr-3 font-medium">Recomputation Cost</th>
                  <th className="py-2.5 pr-3 font-medium">Memory Tier</th>
                  <th className="py-2.5 font-medium">Compatibility</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {entries.map((entry) => (
                  <tr
                    key={entry.cache_id}
                    onClick={() =>
                      entry.storage_tier !== 'EVICTED' && setSelectedCacheId(entry.cache_id)
                    }
                    className={`cursor-pointer transition-colors ${
                      selectedCacheId === entry.cache_id
                        ? 'bg-indigo-950/35'
                        : 'hover:bg-slate-900/50'
                    }`}
                  >
                    <td className="py-2.5 pr-3 font-mono text-indigo-300 whitespace-nowrap">
                      {entry.cache_id}
                    </td>
                    <td className="py-2.5 pr-3 text-blue-300 whitespace-nowrap">
                      {entry.session_name}
                    </td>
                    <td className="py-2.5 pr-3 max-w-[240px]">
                      <p className="truncate text-slate-100" title={entry.prompt_preview}>
                        {entry.prompt_preview}
                      </p>
                      <p className="text-[10px] text-slate-400 font-mono">
                        {entry.token_count} tok · {formatBytes(entry.cache_size_bytes)}
                      </p>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-200 whitespace-nowrap">
                      {entry.access_frequency}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-400 whitespace-nowrap">
                      {new Date(entry.last_accessed_at).toLocaleTimeString()}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-200 whitespace-nowrap">
                      {entry.recomputation_cost_ms.toFixed(1)} ms
                    </td>
                    <td className="py-2.5 pr-3 whitespace-nowrap">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-mono border ${
                          TIER_BADGE[entry.storage_tier] || TIER_BADGE.GPU
                        }`}
                      >
                        {entry.storage_tier}
                      </span>
                    </td>
                    <td className="py-2.5 whitespace-nowrap">
                      <span className="px-2 py-0.5 rounded-full text-[11px] bg-amber-500/10 text-amber-200 border border-amber-500/25 font-mono">
                        {entry.compatibility_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
