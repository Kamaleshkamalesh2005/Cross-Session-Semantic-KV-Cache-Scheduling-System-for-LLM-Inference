import { Cpu, Lightbulb, ShieldAlert, ShieldCheck } from 'lucide-react';
import { Card } from './Card';

const TIER_STYLES = {
  GPU: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  RAM: 'bg-blue-500/15 text-blue-300 border-blue-500/35',
  SSD: 'bg-purple-500/15 text-purple-300 border-purple-500/35',
  EVICTED: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
};

const TIER_FULL_NAMES = {
  GPU: 'GPU Cache (Hot)',
  RAM: 'Host RAM (Warm)',
  SSD: 'SSD Cache (Cold)',
  EVICTED: 'Evicted',
};

export function SchedulingDecisionCard({ decision, activeAlgorithm = 'PROPOSED' }) {
  const tier = decision?.selected_tier || 'GPU';
  const tierStyle = TIER_STYLES[tier] || TIER_STYLES.GPU;
  const algorithm = decision?.selected_algorithm || activeAlgorithm;

  return (
    <Card
      title="Cache Scheduling Decision"
      icon={Lightbulb}
      action={
        <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-amber-500/15 text-amber-300 border border-amber-500/30">
          Simulated KV Mode
        </span>
      }
      bodyClassName="p-3.5 space-y-3"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-2 min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap text-xs">
            <span className="text-slate-400">Algorithm:</span>
            <span className="px-2 py-0.5 rounded-md font-mono font-semibold bg-indigo-500/20 text-indigo-200 border border-indigo-500/35">
              {algorithm}
            </span>
          </div>

          <div className="flex items-center gap-2 flex-wrap text-xs">
            <span className="text-slate-400">Selected Tier:</span>
            <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${tierStyle}`}>
              {TIER_FULL_NAMES[tier] || tier}
            </span>
          </div>
        </div>

        <div className="h-16 w-16 rounded-xl bg-gradient-to-br from-blue-600/20 to-purple-600/20 border border-blue-500/35 flex flex-col items-center justify-center shrink-0 shadow-[0_0_20px_rgba(59,130,246,0.18)]">
          <Cpu className="h-6 w-6 text-blue-400" />
          <span className="text-[10px] font-mono text-indigo-200 mt-0.5">
            {tier}
          </span>
        </div>
      </div>

      {!decision ? (
        <p className="text-xs text-slate-400 border border-dashed border-slate-800 rounded-xl p-2.5">
          Send a prompt to inspect the selected scheduling algorithm, KV compatibility result, tier placement, and utility reason.
        </p>
      ) : (
        <div className="space-y-2 text-xs">
          <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-2.5 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-400">Cache Candidate</span>
              <span className="font-mono text-blue-300 truncate max-w-[170px]" title={decision.cache_candidate_id || 'None'}>
                {decision.cache_candidate_id || 'None (Fresh)'}
              </span>
            </div>
            {decision.cache_candidate_prompt && (
              <p className="text-[11px] text-slate-300 truncate">
                &ldquo;{decision.cache_candidate_prompt}&rdquo;
                {decision.semantic_similarity != null
                  ? ` (${(decision.semantic_similarity * 100).toFixed(1)}%)`
                  : ''}
              </p>
            )}
          </div>

          <div
            className={`rounded-xl border p-2.5 flex items-start gap-2 ${
              decision.is_kv_compatible
                ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                : 'bg-slate-900/90 border-slate-700/80 text-slate-200'
            }`}
          >
            {decision.is_kv_compatible ? (
              <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
            ) : (
              <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
            )}
            <div className="min-w-0">
              <p className="font-semibold text-[11px]">Compatibility Result</p>
              <p className="text-[11px] text-slate-300 leading-snug">
                {decision.compatibility_result}
              </p>
            </div>
          </div>

          <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-2.5 space-y-1">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-400 font-medium">Scheduling Reason</span>
              <span className="font-mono text-indigo-300">
                Score: {decision.utility_score.toFixed(3)}
              </span>
            </div>
            <p className="text-[11px] text-slate-200 leading-relaxed">
              {decision.scheduling_reason}
            </p>
          </div>
        </div>
      )}
    </Card>
  );
}
