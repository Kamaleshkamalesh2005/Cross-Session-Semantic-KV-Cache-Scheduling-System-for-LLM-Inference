import { useCallback, useEffect, useState } from 'react';
import {
  Beaker,
  Download,
  FlaskConical,
  Info,
  Play,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import {
  clearBenchmarkResults,
  fetchBenchmarkResults,
  getBenchmarkCsvExportUrl,
  runBenchmark,
} from '../api/benchmarkApi';
import { BenchmarkCharts } from '../components/BenchmarkCharts';
import { Card } from '../components/Card';
import { ErrorBanner } from '../components/ErrorBanner';

const SCENARIO_OPTIONS = [
  { value: 'repeated_identical', label: '1. Repeated identical prompts' },
  { value: 'semantically_similar', label: '2. Semantically similar prompts across sessions' },
  { value: 'unrelated_prompts', label: '3. Unrelated prompts' },
  { value: 'varying_lengths', label: '4. Different prompt lengths' },
  { value: 'constrained_capacities', label: '5. Different cache capacities (constrained)' },
  { value: 'skewed_frequencies', label: '6. Different access frequencies' },
];

const EXPERIMENT_BADGES = {
  simulated_scheduling: {
    label: 'Simulated Scheduling Experiment',
    classes: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/35',
  },
  actual_inference: {
    label: 'Actual Inference (Ollama)',
    classes: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  },
};

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}

export function AnalyticsPage() {
  const [results, setResults] = useState([]);
  const [selectedGroupId, setSelectedGroupId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  // Benchmark Configuration Form
  const [numPrompts, setNumPrompts] = useState(12);
  const [numSessions, setNumSessions] = useState(3);
  const [cacheCapacityMb, setCacheCapacityMb] = useState(1.2);
  const [algorithm, setAlgorithm] = useState('ALL');
  const [scenario, setScenario] = useState('semantically_similar');
  const [experimentType, setExperimentType] = useState('simulated_scheduling');
  const [seed, setSeed] = useState(42);

  const loadResults = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchBenchmarkResults();
      const list = data.results || [];
      setResults(list);
      if (list.length > 0) {
        setSelectedGroupId((prev) =>
          prev && list.some((r) => r.experiment_group_id === prev)
            ? prev
            : list[0].experiment_group_id
        );
      } else {
        setSelectedGroupId(null);
      }
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadResults();
  }, [loadResults]);

  const handleRunBenchmark = async (e) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const batch = await runBenchmark({
        num_prompts: Number(numPrompts),
        num_sessions: Number(numSessions),
        cache_capacity_mb: Number(cacheCapacityMb),
        algorithm,
        scenario,
        experiment_type: experimentType,
        seed: Number(seed),
      });
      setSelectedGroupId(batch.experiment_group_id);
      await loadResults();
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  };

  const handleClearResults = async () => {
    setError(null);
    try {
      await clearBenchmarkResults();
      setResults([]);
      setSelectedGroupId(null);
    } catch (err) {
      setError(err);
    }
  };

  const activeGroupResults = selectedGroupId
    ? results.filter((r) => r.experiment_group_id === selectedGroupId)
    : [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">
            Evaluation &amp; Benchmark Analytics
          </h2>
          <p className="text-xs sm:text-sm text-slate-400 mt-0.5">
            Reproducible comparison of LRU, LFU, and Proposed Utility-Based Scheduler saved in SQLite
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <a
            href={getBenchmarkCsvExportUrl()}
            download="kv_cache_benchmarks.csv"
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
              results.length === 0
                ? 'pointer-events-none opacity-40 bg-slate-900 text-slate-400 border-slate-800'
                : 'bg-emerald-600/20 hover:bg-emerald-600/35 text-emerald-200 border-emerald-500/35'
            }`}
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export CSV</span>
          </a>

          <button
            type="button"
            onClick={handleClearResults}
            disabled={results.length === 0 || running}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-rose-600/15 hover:bg-rose-600/30 text-rose-200 text-xs font-semibold border border-rose-500/30 disabled:opacity-40 transition-colors"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Clear Results</span>
          </button>

          <button
            type="button"
            onClick={loadResults}
            disabled={loading || running}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-blue-600/20 hover:bg-blue-600/35 text-blue-200 text-xs font-semibold border border-blue-500/35 transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Experiment Type Distinction Banner */}
      <div className="rounded-2xl border border-indigo-500/30 bg-[#0f1629] p-4 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/25 p-3 space-y-1">
          <p className="font-semibold text-indigo-300">1. Simulated Scheduling Experiments</p>
          <p className="text-slate-300 leading-relaxed">
            Runs deterministic traces with real <span className="font-mono">all-MiniLM-L6-v2</span> embeddings,
            6-rule compatibility validation, real retrieval CPU overhead, and modeled prefill/tier latency.
          </p>
        </div>
        <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/25 p-3 space-y-1">
          <p className="font-semibold text-emerald-300">2. Actual Inference Experiments</p>
          <p className="text-slate-300 leading-relaxed">
            Dispatches benchmark prompts to local Ollama (<span className="font-mono">llama3.2:1b</span>)
            to record real LLM latency &amp; throughput alongside simulated KV scheduling.
          </p>
        </div>
        <div className="rounded-xl bg-amber-500/10 border border-amber-500/25 p-3 space-y-1">
          <p className="font-semibold text-amber-300">3. Real KV-Cache Reuse Experiments</p>
          <p className="text-slate-300 leading-relaxed">
            Requires an in-process tensor backend exposing <span className="font-mono">past_key_values</span>.
            Unavailable over Ollama HTTP API (<span className="font-mono">real_kv_reuse_executed=false</span>).
          </p>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadResults} />

      {/* Benchmark Configuration Panel */}
      <Card
        title="Benchmark Configuration"
        subtitle="Configure workload parameters and run reproducible head-to-head experiments"
        icon={FlaskConical}
      >
        <form onSubmit={handleRunBenchmark} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Test Scenario
              </label>
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              >
                {SCENARIO_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Scheduling Algorithm
              </label>
              <select
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              >
                <option value="ALL">Compare All (LRU vs LFU vs Proposed)</option>
                <option value="LRU">LRU Only</option>
                <option value="LFU">LFU Only</option>
                <option value="PROPOSED">Proposed Utility Scheduler Only</option>
              </select>
            </div>

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Experiment Mode
              </label>
              <select
                value={experimentType}
                onChange={(e) => setExperimentType(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              >
                <option value="simulated_scheduling">Simulated Scheduling Experiment</option>
                <option value="actual_inference">Actual Inference Experiment (Ollama)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Random Seed (Reproducibility)
              </label>
              <input
                type="number"
                min={0}
                max={999999}
                value={seed}
                onChange={(e) => setSeed(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Number of Prompts (3–100)
              </label>
              <input
                type="number"
                min={3}
                max={100}
                value={numPrompts}
                onChange={(e) => setNumPrompts(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Number of Sessions (1–20)
              </label>
              <input
                type="number"
                min={1}
                max={20}
                value={numSessions}
                onChange={(e) => setNumSessions(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Cache Capacity (MB)
              </label>
              <input
                type="number"
                min={0.2}
                max={128}
                step={0.1}
                value={cacheCapacityMb}
                onChange={(e) => setCacheCapacityMb(e.target.value)}
                className="w-full rounded-xl bg-[#11192e] border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div className="flex items-end">
              <button
                type="submit"
                disabled={running}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 text-white text-xs font-semibold shadow-lg shadow-blue-950/50 transition-all"
              >
                <Play className="h-4 w-4" />
                <span>{running ? 'Running Benchmark...' : 'Run Benchmark'}</span>
              </button>
            </div>
          </div>

          {experimentType === 'actual_inference' && (
            <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/25 px-3 py-2 flex items-center gap-2 text-xs text-emerald-200">
              <Info className="h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                Actual Inference mode queries Ollama (<span className="font-mono">llama3.2:1b</span>) once per prompt;
                use smaller prompt counts (e.g. 4–10) for faster completion.
              </span>
            </div>
          )}
        </form>
      </Card>

      {/* Empty State vs Charts + Reproducible Results */}
      {results.length === 0 ? (
        <Card bodyClassName="p-10 text-center">
          <div className="h-14 w-14 rounded-2xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center mx-auto mb-4">
            <Beaker className="h-7 w-7 text-indigo-400" />
          </div>
          <h3 className="text-base font-semibold text-white">
            No Benchmarks Executed Yet
          </h3>
          <p className="text-xs sm:text-sm text-slate-400 max-w-lg mx-auto mt-1.5 leading-relaxed">
            Configure a test scenario, prompt count, capacity, and random seed above, then click{' '}
            <strong className="text-indigo-300">Run Benchmark</strong> to evaluate LRU, LFU, and the
            Proposed Utility-Based Scheduler with real SQLite persistence.
          </p>
        </Card>
      ) : (
        <>
          {/* Selected Experiment Configuration Summary */}
          {activeGroupResults.length > 0 && (
            <div className="rounded-2xl border border-slate-800 bg-[#0f1629] px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-slate-400">Active Comparison Group:</span>
                <span className="font-mono text-indigo-300 font-semibold">
                  {selectedGroupId}
                </span>
                <span
                  className={`px-2 py-0.5 rounded-full border text-[11px] ${
                    EXPERIMENT_BADGES[activeGroupResults[0].experiment_type]?.classes || ''
                  }`}
                >
                  {EXPERIMENT_BADGES[activeGroupResults[0].experiment_type]?.label ||
                    activeGroupResults[0].experiment_type}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-slate-300">
                <span>Scenario: {activeGroupResults[0].scenario}</span>
                <span>Prompts: {activeGroupResults[0].num_prompts}</span>
                <span>Sessions: {activeGroupResults[0].num_sessions}</span>
                <span>Capacity: {activeGroupResults[0].cache_capacity_mb} MB</span>
                <span>Seed: {activeGroupResults[0].seed}</span>
              </div>
            </div>
          )}

          {/* 5 Comparison Charts */}
          <BenchmarkCharts comparisonResults={activeGroupResults} />

          {/* Saved Reproducible Results Table */}
          <Card
            title="Saved Experiment Runs & Reproducible Configurations"
            subtitle="Click any row to load its experiment group into the 5 comparison charts above"
            icon={Beaker}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2.5 pr-3 font-medium">Experiment Type</th>
                    <th className="py-2.5 pr-3 font-medium">Algorithm</th>
                    <th className="py-2.5 pr-3 font-medium">Configuration</th>
                    <th className="py-2.5 pr-3 font-medium">Hit Rate</th>
                    <th className="py-2.5 pr-3 font-medium">Avg Latency</th>
                    <th className="py-2.5 pr-3 font-medium">Retrieval Overhead</th>
                    <th className="py-2.5 pr-3 font-medium">Throughput</th>
                    <th className="py-2.5 pr-3 font-medium">Memory</th>
                    <th className="py-2.5 pr-3 font-medium">Evictions</th>
                    <th className="py-2.5 font-medium">Recomputations</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {results.map((r) => {
                    const badge = EXPERIMENT_BADGES[r.experiment_type];
                    const isSelectedGroup = r.experiment_group_id === selectedGroupId;
                    return (
                      <tr
                        key={r.run_id}
                        onClick={() => setSelectedGroupId(r.experiment_group_id)}
                        className={`cursor-pointer transition-colors ${
                          isSelectedGroup ? 'bg-indigo-950/35' : 'hover:bg-slate-900/50'
                        }`}
                      >
                        <td className="py-2.5 pr-3 whitespace-nowrap">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] border ${
                              badge?.classes || 'bg-slate-800 text-slate-300 border-slate-700'
                            }`}
                          >
                            {r.experiment_type === 'actual_inference' ? 'Actual Inference' : 'Simulated'}
                          </span>
                        </td>
                        <td className="py-2.5 pr-3 font-mono font-semibold text-white whitespace-nowrap">
                          {r.algorithm}
                        </td>
                        <td className="py-2.5 pr-3 text-[11px] text-slate-300 whitespace-nowrap font-mono">
                          {r.scenario} · P={r.num_prompts} · S={r.num_sessions} · {r.cache_capacity_mb}MB · seed={r.seed}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-emerald-300 whitespace-nowrap">
                          {r.cache_hit_rate_pct.toFixed(1)}%
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-200 whitespace-nowrap">
                          {r.avg_inference_latency_ms.toFixed(2)} ms
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-amber-300 whitespace-nowrap">
                          {r.cache_retrieval_overhead_ms.toFixed(3)} ms
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-blue-300 whitespace-nowrap">
                          {r.throughput_rps.toFixed(2)} rps
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-purple-300 whitespace-nowrap">
                          {formatBytes(r.memory_consumption_bytes)}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-rose-300 whitespace-nowrap">
                          {r.eviction_count}
                        </td>
                        <td className="py-2.5 font-mono text-slate-200 whitespace-nowrap">
                          {r.recomputation_count}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
