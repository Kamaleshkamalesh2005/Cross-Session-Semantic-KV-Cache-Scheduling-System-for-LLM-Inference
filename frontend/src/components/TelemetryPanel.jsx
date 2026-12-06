import {
  CheckCircle2,
  Loader2,
  Zap,
  Gauge,
  Target,
  Activity,
} from 'lucide-react';
import { Card } from './Card';
import { SemanticMatchingPanel } from './SemanticMatchingPanel';
import { SchedulingDecisionCard } from './SchedulingDecisionCard';

export function TelemetryPanel({
  isSending,
  processingSteps,
  lastAssistantMessage,
  activeSession,
  configuredModel,
  modelStatus,
  semanticAnalysis,
  schedulingDecision,
  activeAlgorithm,
  similarityThreshold,
  isUpdatingThreshold,
  onUpdateThreshold,
  onQuickSearch,
}) {
  const defaultSteps = [
    { label: 'Session Context Ready', status: activeSession ? 'completed' : 'idle' },
    { label: 'Embedding Engine (all-MiniLM-L6-v2)', status: 'completed' },
    { label: `Scheduler Ready (${activeAlgorithm})`, status: 'completed' },
    { label: 'Ollama Runtime Target', status: modelStatus === 'connected' ? 'completed' : 'idle' },
  ];

  const stepsToShow = isSending
    ? [
        { label: `Generating response (${configuredModel})...`, status: 'running' },
        { label: 'Embedding & Similarity Search queued', status: 'pending' },
        { label: 'KV Compatibility & Tier Scheduling queued', status: 'pending' },
      ]
    : processingSteps.length > 0
    ? processingSteps
    : defaultSteps;

  const latencyText =
    lastAssistantMessage?.latency_ms != null
      ? `${Math.round(lastAssistantMessage.latency_ms)} ms`
      : '—';
  const speedText =
    lastAssistantMessage?.tokens_per_sec != null
      ? `${lastAssistantMessage.tokens_per_sec} tok/s`
      : '—';
  const tokensText =
    lastAssistantMessage?.completion_tokens != null
      ? `${lastAssistantMessage.completion_tokens}`
      : '—';

  return (
    <aside className="flex flex-col gap-4 w-full">
      {/* 1. Real-Time Processing Flow */}
      <Card title="Real-Time Processing Flow" bodyClassName="p-3.5">
        <div className="flex items-start justify-between gap-3">
          <ul className="space-y-2 flex-1 min-w-0">
            {stepsToShow.map((step, idx) => (
              <li key={`${step.label}-${idx}`} className="flex items-start gap-2">
                {step.status === 'running' ? (
                  <Loader2 className="h-4 w-4 text-blue-400 animate-spin shrink-0 mt-0.5" />
                ) : step.status === 'completed' ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                ) : (
                  <span className="h-4 w-4 rounded-full border border-slate-600 shrink-0 mt-0.5" />
                )}
                <div className="min-w-0">
                  <p className="text-xs font-medium text-slate-200 leading-snug">
                    {step.label}
                  </p>
                  {step.detail && (
                    <p className="text-[11px] text-slate-400 truncate">
                      {step.detail}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ul>

          <div className="h-10 w-10 rounded-full bg-emerald-500/15 border border-emerald-500/35 flex items-center justify-center shrink-0">
            {isSending ? (
              <Loader2 className="h-5 w-5 text-blue-400 animate-spin" />
            ) : (
              <CheckCircle2 className="h-5 w-5 text-emerald-400" />
            )}
          </div>
        </div>
      </Card>

      {/* 2. Cache Scheduling Decision */}
      <SchedulingDecisionCard
        decision={schedulingDecision}
        activeAlgorithm={activeAlgorithm}
      />

      {/* 3. Semantic Matching Panel */}
      <SemanticMatchingPanel
        semanticAnalysis={semanticAnalysis}
        threshold={similarityThreshold}
        isUpdatingThreshold={isUpdatingThreshold}
        onUpdateThreshold={onUpdateThreshold}
        onQuickSearch={onQuickSearch}
      />

      {/* 4. Performance Metrics */}
      <Card title="Performance Metrics" icon={Activity} bodyClassName="p-3">
        <div className="grid grid-cols-3 gap-2">
          <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-2.5 text-center">
            <Zap className="h-3.5 w-3.5 text-amber-400 mx-auto mb-1" />
            <p className="text-xs font-bold text-white tabular-nums">
              {latencyText}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">Latency</p>
          </div>

          <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-2.5 text-center">
            <Gauge className="h-3.5 w-3.5 text-blue-400 mx-auto mb-1" />
            <p className="text-xs font-bold text-white tabular-nums">
              {speedText}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">Throughput</p>
          </div>

          <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-2.5 text-center">
            <Target className="h-3.5 w-3.5 text-purple-400 mx-auto mb-1" />
            <p className="text-xs font-bold text-white tabular-nums">
              {tokensText}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">Tokens</p>
          </div>
        </div>
      </Card>
    </aside>
  );
}
