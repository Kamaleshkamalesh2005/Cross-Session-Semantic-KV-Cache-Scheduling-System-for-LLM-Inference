import { useEffect, useState } from 'react';
import { GitBranch, Info, Search, SlidersHorizontal, Sparkles } from 'lucide-react';
import { Card } from './Card';

export function SemanticMatchingPanel({
  semanticAnalysis,
  threshold,
  isUpdatingThreshold,
  onUpdateThreshold,
  onQuickSearch,
}) {
  const [draftThreshold, setDraftThreshold] = useState(threshold ?? 0.7);
  const [searchInput, setSearchInput] = useState('');
  const [isSearching, setIsSearching] = useState(false);

  useEffect(() => {
    if (typeof threshold === 'number') {
      setDraftThreshold(threshold);
    }
  }, [threshold]);

  const matches = semanticAnalysis?.top_matches || semanticAnalysis?.matches || [];
  const incomingPrompt = semanticAnalysis?.incoming_prompt || null;
  const clusterId = semanticAnalysis?.cluster_id || null;

  const handleThresholdCommit = async () => {
    if (!onUpdateThreshold) return;
    await onUpdateThreshold(Number(draftThreshold));
  };

  const handleManualSearch = async (e) => {
    e.preventDefault();
    const trimmed = searchInput.trim();
    if (!trimmed || !onQuickSearch || isSearching) return;
    setIsSearching(true);
    try {
      await onQuickSearch(trimmed, Number(draftThreshold));
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <Card
      title="Semantic Matching"
      subtitle="all-MiniLM-L6-v2 · Top 5 Cross-Session"
      icon={Sparkles}
      action={
        clusterId ? (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-mono bg-purple-500/15 text-purple-300 border border-purple-500/35">
            <GitBranch className="h-3 w-3" />
            {clusterId}
          </span>
        ) : null
      }
      bodyClassName="p-3.5 space-y-3"
    >
      {/* Configurable Threshold */}
      <div className="rounded-xl bg-[#11192e] border border-slate-800/80 p-2.5 space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="inline-flex items-center gap-1.5 text-slate-300 font-medium">
            <SlidersHorizontal className="h-3.5 w-3.5 text-indigo-400" />
            Similarity Threshold
          </span>
          <span className="font-mono text-indigo-300 font-semibold">
            {Math.round(draftThreshold * 100)}% ({Number(draftThreshold).toFixed(2)})
          </span>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="range"
            min="0.30"
            max="0.95"
            step="0.01"
            value={draftThreshold}
            onChange={(e) => setDraftThreshold(parseFloat(e.target.value))}
            className="flex-1 accent-indigo-500 cursor-pointer"
          />
          <button
            type="button"
            onClick={handleThresholdCommit}
            disabled={isUpdatingThreshold || Math.abs(draftThreshold - threshold) < 0.001}
            className="px-2.5 py-1 rounded-md text-[11px] font-medium bg-indigo-600/25 hover:bg-indigo-600/40 text-indigo-200 border border-indigo-500/35 disabled:opacity-40 transition-colors"
          >
            {isUpdatingThreshold ? 'Saving...' : 'Apply'}
          </button>
        </div>
      </div>

      {/* Optional live semantic search input */}
      {onQuickSearch && (
        <form onSubmit={handleManualSearch} className="flex items-center gap-1.5">
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Compare prompt without sending..."
            className="flex-1 min-w-0 rounded-lg bg-[#11192e] border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500/60"
          />
          <button
            type="submit"
            disabled={isSearching || !searchInput.trim()}
            className="p-1.5 rounded-lg bg-indigo-600/25 hover:bg-indigo-600/40 text-indigo-200 border border-indigo-500/35 disabled:opacity-40"
            title="Search similar prompts"
          >
            <Search className="h-3.5 w-3.5" />
          </button>
        </form>
      )}

      {/* Incoming Prompt Summary */}
      {incomingPrompt && (
        <div className="rounded-xl bg-[#131c36] border border-indigo-500/25 p-2.5 space-y-1">
          <div className="flex items-center justify-between text-[11px] text-slate-400">
            <span>Incoming Prompt</span>
            {clusterId && (
              <span className="font-mono text-purple-300">Cluster: {clusterId}</span>
            )}
          </div>
          <p className="text-xs text-slate-100 line-clamp-2 font-medium">
            &ldquo;{incomingPrompt}&rdquo;
          </p>
        </div>
      )}

      {/* Top 5 Similar Previous Prompts */}
      <div className="space-y-2">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Similar Previous Prompts (Top {matches.length || 5})
        </p>

        {!incomingPrompt ? (
          <div className="rounded-xl border border-dashed border-slate-800 p-3 text-center text-xs text-slate-400">
            Send a prompt or run a search to inspect cross-session similarity matches.
          </div>
        ) : matches.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-800 p-3 text-center text-xs text-slate-400">
            No previous prompts stored yet to compare against.
          </div>
        ) : (
          <ul className="space-y-2 max-h-[260px] overflow-y-auto pr-0.5">
            {matches.map((match) => (
              <li
                key={match.prompt_id}
                className={`rounded-xl p-2.5 border space-y-1.5 ${
                  match.meets_threshold
                    ? 'bg-purple-950/25 border-purple-500/35'
                    : 'bg-[#11192e]/80 border-slate-800/80'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs text-slate-100 line-clamp-2 leading-snug">
                    {match.prompt}
                  </p>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-bold tabular-nums shrink-0 ${
                      match.meets_threshold
                        ? 'bg-purple-500/20 text-purple-200 border border-purple-500/40'
                        : 'bg-slate-800 text-slate-300 border border-slate-700'
                    }`}
                  >
                    {match.similarity_percentage.toFixed(1)}%
                  </span>
                </div>

                <div className="h-1 rounded-full bg-slate-800 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      match.meets_threshold
                        ? 'bg-gradient-to-r from-indigo-500 to-purple-500'
                        : 'bg-slate-600'
                    }`}
                    style={{ width: `${Math.min(100, Math.max(2, match.similarity_percentage))}%` }}
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-1.5 text-[10px] text-slate-400">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span
                      className="font-mono text-blue-300"
                      title={match.session_id || 'Standalone'}
                    >
                      Session: {match.session_id ? match.session_id.slice(0, 8) : 'none'}
                    </span>
                    {match.is_cross_session && (
                      <span className="px-1.5 py-0.2 rounded bg-blue-500/15 text-blue-300 border border-blue-500/30">
                        Cross-Session
                      </span>
                    )}
                    <span className="font-mono text-purple-300">
                      {match.cluster_id || 'unclustered'}
                    </span>
                  </div>

                  <span
                    className={
                      match.meets_threshold
                        ? 'text-purple-300 font-medium'
                        : 'text-slate-500'
                    }
                  >
                    {match.meets_threshold ? 'Candidate' : 'Below threshold'}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Mandatory Compatibility Disclaimer */}
      <div className="rounded-xl bg-amber-500/10 border border-amber-500/25 p-2.5 flex items-start gap-2">
        <Info className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
        <p className="text-[11px] text-amber-200/90 leading-snug">
          Semantic similarity identifies possible cache candidates only. KV-cache compatibility is not automatically declared.
        </p>
      </div>
    </Card>
  );
}
