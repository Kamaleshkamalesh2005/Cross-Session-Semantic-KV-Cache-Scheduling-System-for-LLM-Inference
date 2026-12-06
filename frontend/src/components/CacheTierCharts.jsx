import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Cell,
} from 'recharts';
import { BarChart3, Layers } from 'lucide-react';
import { Card } from './Card';

const TIER_COLORS = {
  GPU: '#10b981',
  RAM: '#3b82f6',
  SSD: '#a855f7',
};

export function CacheTierCharts({ tiers = [], entries = [] }) {
  const tierChartData = tiers.map((t) => ({
    tier: t.tier,
    usedKB: Number((t.used_bytes / 1024).toFixed(2)),
    entries: t.entry_count,
  }));

  const activeEntries = entries
    .filter((e) => e.storage_tier !== 'EVICTED')
    .slice(0, 8)
    .map((e) => ({
      id: e.cache_id.replace('kv-', ''),
      utility: Number((e.last_utility_score * 100).toFixed(1)),
      costMs: Math.round(e.recomputation_cost_ms),
    }));

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <Card
        title="Memory Tier Utilization (KB)"
        subtitle="Live occupied memory across GPU (Hot), RAM (Warm), and SSD (Cold)"
        icon={Layers}
      >
        <div className="h-60 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={tierChartData} margin={{ top: 10, right: 12, left: -8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="tier" stroke="#64748b" tick={{ fontSize: 12, fill: '#cbd5e1' }} />
              <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} unit=" KB" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '0.5rem',
                  fontSize: '12px',
                  color: '#f1f5f9',
                }}
              />
              <Bar dataKey="usedKB" name="Used Memory (KB)" radius={[6, 6, 0, 0]}>
                {tierChartData.map((item) => (
                  <Cell key={item.tier} fill={TIER_COLORS[item.tier] || '#6366f1'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card
        title="Entry Utility Score (%) vs Recomputation Cost (ms)"
        subtitle="Real scheduler priority scores and prefill costs for active entries"
        icon={BarChart3}
      >
        {activeEntries.length === 0 ? (
          <div className="h-60 flex items-center justify-center text-sm text-slate-400 border border-dashed border-slate-800 rounded-xl">
            No active cache entries yet. Send prompts in the Chat tab to populate chart data.
          </div>
        ) : (
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activeEntries} margin={{ top: 10, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="id" stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '0.5rem',
                    fontSize: '12px',
                    color: '#f1f5f9',
                  }}
                />
                <Bar dataKey="utility" name="Utility Score (%)" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="costMs" name="Recomputation Cost (ms)" fill="#a855f7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>
    </div>
  );
}
