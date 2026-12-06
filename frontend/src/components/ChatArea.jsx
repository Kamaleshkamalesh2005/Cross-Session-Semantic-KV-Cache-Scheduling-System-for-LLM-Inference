import { useEffect, useRef, useState } from 'react';
import {
  Bot,
  CheckCircle2,
  Eraser,
  Paperclip,
  Send,
  Sparkles,
} from 'lucide-react';
import { ErrorBanner } from './ErrorBanner';

function formatTime(isoString) {
  if (!isoString) return '';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function getSessionInitial(name) {
  if (!name) return 'U';
  const match = name.trim().match(/Session\s+([A-Za-z0-9])/i);
  if (match) return match[1].toUpperCase();
  return name.trim()[0].toUpperCase();
}

export function ChatArea({
  activeSession,
  messages,
  isLoadingHistory,
  isSending,
  error,
  onSendMessage,
  onClearConversation,
  onDismissError,
}) {
  const [input, setInput] = useState('');
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isSending]);

  const handleSubmit = async (e) => {
    e?.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isSending) return;
    setInput('');
    const ok = await onSendMessage(trimmed);
    if (!ok) {
      // Restore prompt if send failed so the user does not lose their text
      setInput(trimmed);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const sessionInitial = getSessionInitial(activeSession?.name);
  const sessionColor = activeSession?.color || '#3b82f6';

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0c1224]/95 shadow-xl shadow-black/30 flex flex-col h-[640px] lg:h-[700px] overflow-hidden">
      {/* Top Chat Toolbar */}
      <div className="px-4 py-3 border-b border-slate-800/80 bg-[#0f1629]/80 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <span
            className="h-2.5 w-2.5 rounded-full shrink-0"
            style={{ backgroundColor: sessionColor }}
          />
          <span className="text-sm font-semibold text-white truncate">
            {activeSession ? activeSession.name : 'New Conversation'}
          </span>
          <span className="text-xs text-slate-400 hidden sm:inline">
            · {messages.length} message{messages.length === 1 ? '' : 's'}
          </span>
        </div>

        <button
          type="button"
          onClick={onClearConversation}
          disabled={!activeSession || messages.length === 0 || isSending}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-300 hover:text-white bg-slate-800/70 hover:bg-slate-800 border border-slate-700/70 transition-colors disabled:opacity-40 disabled:pointer-events-none"
        >
          <Eraser className="h-3.5 w-3.5" />
          <span>Clear Conversation</span>
        </button>
      </div>

      {/* Scrollable Conversation Thread */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        {isLoadingHistory ? (
          <div className="h-full flex flex-col items-center justify-center text-slate-400 gap-3">
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-blue-400 animate-bounce [animation-delay:-0.3s]" />
              <span className="h-2.5 w-2.5 rounded-full bg-indigo-400 animate-bounce [animation-delay:-0.15s]" />
              <span className="h-2.5 w-2.5 rounded-full bg-purple-400 animate-bounce" />
            </div>
            <p className="text-xs">Loading conversation history from SQLite...</p>
          </div>
        ) : messages.length === 0 && !isSending ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-6">
            <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-blue-500/20 to-purple-500/20 border border-indigo-500/30 flex items-center justify-center mb-4">
              <Sparkles className="h-7 w-7 text-indigo-400" />
            </div>
            <h3 className="text-base font-semibold text-white">
              {activeSession ? `Start chatting in ${activeSession.name}` : 'Start a new LLM session'}
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 max-w-md mt-1.5 leading-relaxed">
              Send a prompt below to query your local <span className="font-mono text-blue-300">llama3.2:1b</span> model
              via Ollama. Each session maintains an isolated conversation context in SQLite.
            </p>
          </div>
        ) : (
          <>
            {messages.map((msg) => {
              const isUser = msg.role === 'user';

              if (isUser) {
                return (
                  <div
                    key={msg.id}
                    className="rounded-2xl bg-[#131c34] border border-slate-800/90 p-4 flex items-start gap-3.5 shadow-sm"
                  >
                    <div
                      className="h-10 w-10 rounded-full flex items-center justify-center text-white font-bold text-sm shrink-0 shadow-inner"
                      style={{ backgroundColor: sessionColor }}
                    >
                      {sessionInitial}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <p className="text-xs font-semibold text-slate-200">
                          User{' '}
                          <span className="text-blue-400 font-medium">
                            ({activeSession?.name || 'Session'})
                          </span>
                        </p>
                        <span className="text-[11px] text-slate-400 tabular-nums shrink-0">
                          {formatTime(msg.created_at)}
                        </span>
                      </div>
                      <p className="text-sm text-slate-100 whitespace-pre-wrap break-words leading-relaxed">
                        {msg.content}
                      </p>
                    </div>
                  </div>
                );
              }

              return (
                <div
                  key={msg.id}
                  className="rounded-2xl bg-[#16203d] border border-indigo-500/25 p-4 flex items-start gap-3.5 shadow-md"
                >
                  <div className="h-10 w-10 rounded-xl bg-slate-100 flex items-center justify-center text-blue-600 shrink-0 shadow-sm">
                    <Bot className="h-6 w-6" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <p className="text-xs font-semibold text-indigo-200">
                        Assistant
                      </p>
                      <span className="text-[11px] text-slate-400 tabular-nums shrink-0">
                        {formatTime(msg.created_at)}
                      </span>
                    </div>
                    <div className="text-sm text-slate-100 whitespace-pre-wrap break-words leading-relaxed">
                      {msg.content}
                    </div>
                    <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
                      {msg.semanticAnalysis?.has_cache_candidate &&
                        msg.semanticAnalysis?.top_matches?.[0] && (
                          <span
                            title="Semantic similarity identifies a candidate only; KV-cache compatibility is not declared."
                            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-medium bg-purple-600/25 text-purple-200 border border-purple-500/40"
                          >
                            <Sparkles className="h-3.5 w-3.5 text-purple-300" />
                            <span>
                              Candidate Match (
                              {msg.semanticAnalysis.top_matches[0].similarity_percentage.toFixed(1)}
                              % · Unverified KV)
                            </span>
                          </span>
                        )}
                      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-medium bg-emerald-600/20 text-emerald-300 border border-emerald-500/35">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                        <span>
                          Generated via {msg.model || 'llama3.2:1b'}
                          {msg.latency_ms != null ? ` · ${Math.round(msg.latency_ms)} ms` : ''}
                        </span>
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}

            {isSending && (
              <div className="rounded-2xl bg-[#16203d]/80 border border-indigo-500/30 p-4 flex items-start gap-3.5 animate-pulse">
                <div className="h-10 w-10 rounded-xl bg-slate-100 flex items-center justify-center text-blue-600 shrink-0">
                  <Bot className="h-6 w-6" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-semibold text-indigo-200 mb-2">
                    Assistant
                  </p>
                  <div className="flex items-center gap-2 text-xs text-slate-300">
                    <span className="h-2 w-2 rounded-full bg-blue-400 animate-bounce [animation-delay:-0.3s]" />
                    <span className="h-2 w-2 rounded-full bg-indigo-400 animate-bounce [animation-delay:-0.15s]" />
                    <span className="h-2 w-2 rounded-full bg-purple-400 animate-bounce" />
                    <span className="ml-1 text-slate-400">
                      Generating response with Ollama (llama3.2:1b)...
                    </span>
                  </div>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </>
        )}
      </div>

      {/* Inline Error Banner */}
      {error && (
        <div className="px-4 pb-2">
          <ErrorBanner error={error} onRetry={onDismissError} retryLabel="Dismiss" />
        </div>
      )}

      {/* Bottom Prompt Input Bar */}
      <form
        onSubmit={handleSubmit}
        className="p-3.5 border-t border-slate-800/80 bg-[#0b1121]/95 flex items-end gap-2.5"
      >
        <div className="flex-1 flex items-center gap-2 rounded-xl bg-[#121a30] border border-slate-700/80 focus-within:border-blue-500/70 focus-within:ring-1 focus-within:ring-blue-500/30 px-3.5 py-2.5 transition-all">
          <Paperclip className="h-4 w-4 text-slate-500 shrink-0" />
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your question..."
            disabled={isSending}
            className="flex-1 bg-transparent text-sm text-slate-100 placeholder-slate-500 resize-none focus:outline-none max-h-32 leading-relaxed disabled:opacity-60"
          />
        </div>

        <button
          type="submit"
          disabled={isSending || !input.trim()}
          className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:opacity-45 disabled:pointer-events-none text-white text-sm font-semibold shadow-lg shadow-blue-950/50 transition-all shrink-0"
        >
          <Send className="h-4 w-4" />
          <span>{isSending ? 'Sending...' : 'Send'}</span>
        </button>
      </form>
    </section>
  );
}
