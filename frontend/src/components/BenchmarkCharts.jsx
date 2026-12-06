import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
} from 'recharts';
import {
  Activity,
  Cpu,
  Gauge,
  Layers,
  Target,
  Zap,
} from 'lucide-react';
import { Card } from './Card';

const ALG_COLORS = {
  LRU: '#60a5fa',
  LFU: '#a855f7',
  PROPOSED: '#10b981',
};

export function BenchmarkCharts({ comparisonResults = [] }) {
  if (comparisonResults.length === 0) return null;

  const data = comparisonResults.map((r) => ({
    algorithm: r.algorithm,
    hitRate: r.cache_hit_rate_pct,
    inferenceLatency: r.avg_inference_latency_ms,
    retrievalOverhead: r.cache_retrieval_overhead_ms,
    throughput: r.throughput_rps,
    memoryKB: Number((r.memory_consumption_bytes / 1024).toFixed(1)),
    GPU: r.tier_distribution?.GPU ?? 0,
    RAM: r.tier_distribution?.RAM ?? 0,
    SSD: r.tier_distribution?.SSD ?? 0,
    EVICTED: r.tier_distribution?.EVICTED ?? 0,
  }));

  const tooltipStyle = {
    backgroundColor: '#0f172a',
    borderColor: '#334155',
    borderRadius: '0.5rem',
    fontSize: '12px',
    color: '#f1f5f9',
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* 1. Cache Hit Rate Comparison */}
        <Card
          title="1. Cache Hit Rate Comparison (%)"
          subtitle="Percentage of compatible prefix hits across the workload"
          icon={Target}
        >
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="algorithm" stroke="#64748b" tick={{ fontSize: 12, fill: '#cbd5e1' }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} domain={[0, 100]} unit="%" />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="hitRate" name="Cache Hit Rate (%)" radius={[6, 6, 0, 0]}>
                  {data.map((d) => (
                    <Cell key={d.algorithm} fill={ALG_COLORS[d.algorithm] || '#6366f1'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        {/* 2. Latency Comparison */}
        <Card
          title="2. Latency Comparison (ms)"
          subtitle="Average inference latency vs cache retrieval overhead"
          icon={Zap}
        >
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="algorithm" stroke="#64748b" tick={{ fontSize: 12, fill: '#cbd5e1' }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} unit=" ms" />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="inferenceLatency" name="Avg Inference Latency (ms)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="retrievalOverhead" name="Retrieval Overhead (ms)" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        {/* 3. Throughput Comparison */}
        <Card
          title="3. Throughput Comparison (req/s)"
          subtitle="Workload request throughput across scheduling policies"
          icon={Gauge}
        >
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="algorithm" stroke="#64748b" tick={{ fontSize: 12, fill: '#cbd5e1' }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} unit=" rps" />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="throughput" name="Throughput (req/s)" radius={[6, 6, 0, 0]}>
                  {data.map((d) => (
                    <Cell key={d.algorithm} fill={ALG_COLORS[d.algorithm] || '#8b5cf6'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        {/* 4. Memory Usage Comparison */}
        <Card
          title="4. Memory Usage Comparison (KB)"
          subtitle="Peak simulated KV-cache memory footprint"
          icon={Cpu}
        >
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="algorithm" stroke="#64748b" tick={{ fontSize: 12, fill: '#cbd5e1' }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} unit=" KB" />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="memoryKB" name="Peak Memory (KB)" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* 5. Cache Tier Distribution */}
      <Card
        title="5. Cache Tier Distribution"
        subtitle="Final entry placement across GPU (Hot), RAM (Warm), SSD (Cold), and Evictions"
        icon={Layers}
      >
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="algorithm" stroke="#64748b" tick={{ fontSize: 12, fill: '#cbd5e1' }} />
              <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} allowDecimals={false} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend wrapperStyle={{ fontSize: '11px' }} />
              <Bar dataKey="GPU" stackId="tier" name="GPU (Hot)" fill="#10b981" />
              <Bar dataKey="RAM" stackId="tier" name="RAM (Warm)" fill="#3b82f6" />
              <Bar dataKey="SSD" stackId="tier" name="SSD (Cold)" fill="#a855f7" />
              <Bar dataKey="EVICTED" stackId="tier" name="Evicted" fill="#f43f5e" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}
