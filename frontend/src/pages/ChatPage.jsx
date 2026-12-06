import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, TrendingUp } from 'lucide-react';
import {
  clearSessionHistory,
  createSession,
  deleteSession,
  fetchSessionHistory,
  fetchSessions,
  renameSession,
  sendChatMessage,
} from '../api/chatApi';
import { fetchCacheOverview } from '../api/cacheApi';
import {
  fetchSemanticConfig,
  searchSemanticMatches,
  updateSemanticThreshold,
} from '../api/semanticApi';
import { SessionSidebar } from '../components/SessionSidebar';
import { ChatArea } from '../components/ChatArea';
import { TelemetryPanel } from '../components/TelemetryPanel';

export function ChatPage({ modelStatus, configuredModel, onRefreshStatus }) {
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [processingSteps, setProcessingSteps] = useState([]);
  const [semanticAnalysis, setSemanticAnalysis] = useState(null);
  const [schedulingDecision, setSchedulingDecision] = useState(null);
  const [cacheOverview, setCacheOverview] = useState(null);
  const [similarityThreshold, setSimilarityThreshold] = useState(0.7);
  const [isUpdatingThreshold, setIsUpdatingThreshold] = useState(false);
  const [isLoadingHistory, setIsLoadingHistory] = useState(true);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState(null);
  const [completionBanner, setCompletionBanner] = useState(null);

  const refreshCacheOverview = useCallback(async () => {
    try {
      const overview = await fetchCacheOverview();
      setCacheOverview(overview);
    } catch {
      // Non-fatal on initial load; primary health handles backend availability
    }
  }, []);

  const loadHistory = useCallback(async (sessionId) => {
    if (!sessionId) {
      setMessages([]);
      setIsLoadingHistory(false);
      return;
    }
    setIsLoadingHistory(true);
    try {
      const history = await fetchSessionHistory(sessionId);
      setMessages(history.messages || []);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setIsLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    async function initWorkspace() {
      setIsLoadingHistory(true);
      try {
        const [existingSessions, semanticCfg, overview] = await Promise.all([
          fetchSessions(),
          fetchSemanticConfig().catch(() => null),
          fetchCacheOverview().catch(() => null),
        ]);

        if (mounted && semanticCfg?.similarity_threshold != null) {
          setSimilarityThreshold(semanticCfg.similarity_threshold);
        }
        if (mounted && overview) {
          setCacheOverview(overview);
        }

        let sessionList = existingSessions;
        if (sessionList.length === 0) {
          const initial = await createSession({ name: 'Session A' });
          sessionList = [initial];
        }
        if (!mounted) return;
        setSessions(sessionList);
        setActiveSessionId(sessionList[0].id);
        await loadHistory(sessionList[0].id);
      } catch (err) {
        if (mounted) setError(err);
      } finally {
        if (mounted) setIsLoadingHistory(false);
      }
    }
    initWorkspace();
    return () => {
      mounted = false;
    };
  }, [loadHistory]);

  const handleSelectSession = async (sessionId) => {
    if (sessionId === activeSessionId) return;
    setActiveSessionId(sessionId);
    setProcessingSteps([]);
    setCompletionBanner(null);
    await loadHistory(sessionId);
  };

  const handleCreateSession = async () => {
    setIsCreatingSession(true);
    setError(null);
    try {
      const created = await createSession();
      setSessions((prev) => [created, ...prev]);
      setActiveSessionId(created.id);
      setMessages([]);
      setProcessingSteps([]);
      setCompletionBanner(null);
    } catch (err) {
      setError(err);
    } finally {
      setIsCreatingSession(false);
    }
  };

  const handleRenameSession = async (sessionId, newName) => {
    setError(null);
    try {
      const updated = await renameSession(sessionId, newName);
      setSessions((prev) =>
        prev.map((s) => (s.id === sessionId ? updated : s))
      );
    } catch (err) {
      setError(err);
    }
  };

  const handleDeleteSession = async (sessionId) => {
    setError(null);
    try {
      await deleteSession(sessionId);
      const remaining = sessions.filter((s) => s.id !== sessionId);
      setSessions(remaining);

      if (sessionId === activeSessionId) {
        if (remaining.length > 0) {
          setActiveSessionId(remaining[0].id);
          await loadHistory(remaining[0].id);
        } else {
          setActiveSessionId(null);
          setMessages([]);
        }
        setProcessingSteps([]);
        setSemanticAnalysis(null);
        setSchedulingDecision(null);
        setCompletionBanner(null);
      }
      refreshCacheOverview();
    } catch (err) {
      setError(err);
    }
  };

  const handleClearConversation = async () => {
    if (!activeSessionId) return;
    setError(null);
    try {
      await clearSessionHistory(activeSessionId);
      setMessages([]);
      setProcessingSteps([]);
      setSemanticAnalysis(null);
      setCompletionBanner(null);
      setSessions((prev) =>
        prev.map((s) =>
          s.id === activeSessionId ? { ...s, message_count: 0 } : s
        )
      );
      refreshCacheOverview();
    } catch (err) {
      setError(err);
    }
  };

  const handleUpdateThreshold = async (newThreshold) => {
    setIsUpdatingThreshold(true);
    setError(null);
    try {
      const updated = await updateSemanticThreshold(newThreshold);
      setSimilarityThreshold(updated.similarity_threshold);
      if (semanticAnalysis?.incoming_prompt) {
        const refreshed = await searchSemanticMatches({
          prompt: semanticAnalysis.incoming_prompt,
          sessionId: activeSessionId,
          similarityThreshold: updated.similarity_threshold,
        });
        setSemanticAnalysis((prev) =>
          prev
            ? {
                ...prev,
                similarity_threshold: refreshed.similarity_threshold,
                has_cache_candidate: refreshed.has_cache_candidate,
                top_matches: refreshed.matches,
              }
            : refreshed
        );
      }
    } catch (err) {
      setError(err);
    } finally {
      setIsUpdatingThreshold(false);
    }
  };

  const handleQuickSearch = async (promptText, thresholdOverride) => {
    setError(null);
    try {
      const result = await searchSemanticMatches({
        prompt: promptText,
        sessionId: activeSessionId,
        topK: 5,
        similarityThreshold: thresholdOverride,
      });
      setSemanticAnalysis(result);
    } catch (err) {
      setError(err);
    }
  };

  const handleSendMessage = async (prompt) => {
    setIsSending(true);
    setError(null);
    setCompletionBanner(null);

    try {
      const result = await sendChatMessage(activeSessionId, prompt);
      const returnedSession = result.session;
      const assistantWithSemantic = {
        ...result.assistant_message,
        semanticAnalysis: result.semantic_analysis || null,
      };

      setSessions((prev) => {
        const exists = prev.some((s) => s.id === returnedSession.id);
        return exists
          ? prev.map((s) => (s.id === returnedSession.id ? returnedSession : s))
          : [returnedSession, ...prev];
      });
      setActiveSessionId(returnedSession.id);
      setMessages((prev) => [...prev, result.user_message, assistantWithSemantic]);
      setProcessingSteps(result.processing_steps || []);
      if (result.semantic_analysis) {
        setSemanticAnalysis(result.semantic_analysis);
      }
      if (result.scheduling_decision) {
        setSchedulingDecision(result.scheduling_decision);
      }
      setCompletionBanner({
        model: result.assistant_message.model || configuredModel,
        latencyMs: Math.round(result.assistant_message.latency_ms || 0),
        sessionName: returnedSession.name,
        tier: result.scheduling_decision?.selected_tier,
        algorithm: result.scheduling_decision?.selected_algorithm,
      });
      refreshCacheOverview();
      onRefreshStatus?.();
      return true;
    } catch (err) {
      setError(err);
      onRefreshStatus?.();
      return false;
    } finally {
      setIsSending(false);
    }
  };

  const activeSession =
    sessions.find((s) => s.id === activeSessionId) || null;
  const lastAssistantMessage =
    [...messages].reverse().find((m) => m.role === 'assistant') || null;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-[250px_minmax(0,1fr)_370px] gap-4 items-start">
        <SessionSidebar
          sessions={sessions}
          activeSessionId={activeSessionId}
          cacheOverview={cacheOverview}
          onSelectSession={handleSelectSession}
          onCreateSession={handleCreateSession}
          onRenameSession={handleRenameSession}
          onDeleteSession={handleDeleteSession}
          isCreating={isCreatingSession}
        />

        <ChatArea
          activeSession={activeSession}
          messages={messages}
          isLoadingHistory={isLoadingHistory}
          isSending={isSending}
          error={error}
          onSendMessage={handleSendMessage}
          onClearConversation={handleClearConversation}
          onDismissError={() => setError(null)}
        />

        <TelemetryPanel
          isSending={isSending}
          processingSteps={processingSteps}
          lastAssistantMessage={lastAssistantMessage}
          activeSession={activeSession}
          configuredModel={configuredModel}
          modelStatus={modelStatus}
          semanticAnalysis={semanticAnalysis}
          schedulingDecision={schedulingDecision}
          activeAlgorithm={cacheOverview?.algorithm || 'PROPOSED'}
          similarityThreshold={similarityThreshold}
          isUpdatingThreshold={isUpdatingThreshold}
          onUpdateThreshold={handleUpdateThreshold}
          onQuickSearch={handleQuickSearch}
        />
      </div>

      {completionBanner && (
        <div className="rounded-xl border border-emerald-500/35 bg-gradient-to-r from-emerald-950/60 via-emerald-900/30 to-teal-950/50 px-4 py-3 flex items-center justify-between gap-4 shadow-lg">
          <div className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-full bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center shrink-0">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            </div>
            <div>
              <p className="text-sm font-semibold text-emerald-200">
                Inference Completed &amp; Simulated KV Metadata Scheduled
              </p>
              <p className="text-xs text-emerald-300/80">
                Generated by <span className="font-mono">{completionBanner.model}</span> in{' '}
                {completionBanner.latencyMs} ms in &ldquo;{completionBanner.sessionName}&rdquo;
                {completionBanner.tier
                  ? ` · Placed in ${completionBanner.tier} Tier (${completionBanner.algorithm})`
                  : ''}
                .
              </p>
            </div>
          </div>
          <TrendingUp className="h-5 w-5 text-emerald-400 shrink-0 hidden sm:block" />
        </div>
      )}
    </div>
  );
}
