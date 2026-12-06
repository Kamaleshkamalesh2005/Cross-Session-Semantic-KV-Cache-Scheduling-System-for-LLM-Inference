import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { Activity } from 'lucide-react';
import { Card } from './Card';

export function LatencyChart({ samples }) {
  return (
    <Card
      title="Observed Health Probe Latency"
      subtitle="Live round-trip API and SQLite query timings recorded from GET /api/health"
      icon={Activity}
    >
      {samples.length === 0 ? (
        <div className="h-52 flex items-center justify-center text-sm text-slate-400 border border-dashed border-slate-800 rounded-lg">
          No live probe samples recorded yet.
        </div>
      ) : (
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={samples}
              margin={{ top: 10, right: 12, left: -12, bottom: 0 }}
            >
              <defs>
                <linearGradient id="roundTripGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0.0} />
                </linearGradient>
                <linearGradient id="sqliteGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                dataKey="time"
                stroke="#64748b"
                tick={{ fontSize: 11, fill: '#94a3b8' }}
              />
              <YAxis
                stroke="#64748b"
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                unit=" ms"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '0.5rem',
                  fontSize: '12px',
                  color: '#f1f5f9',
                }}
              />
              <Area
                type="monotone"
                dataKey="roundTripMs"
                name="API Round-Trip (ms)"
                stroke="#818cf8"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#roundTripGrad)"
              />
              <Area
                type="monotone"
                dataKey="sqliteMs"
                name="SQLite Query (ms)"
                stroke="#34d399"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#sqliteGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}
