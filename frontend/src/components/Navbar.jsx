import { NavLink } from 'react-router-dom';
import { Cpu, Loader2, MessageSquare, Database, BarChart3 } from 'lucide-react';

export function Navbar({ modelStatus, configuredModel = 'llama3.2:1b', onRefreshStatus }) {
  const linkClass = ({ isActive }) =>
    `inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
      isActive
        ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-md shadow-blue-950/50'
        : 'text-slate-300 hover:text-white hover:bg-slate-800/70'
    }`;

  const renderStatusPill = () => {
    if (modelStatus === 'loading') {
      return (
        <button
          type="button"
          onClick={onRefreshStatus}
          title="Checking Ollama model status"
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium bg-slate-900/90 border border-slate-700/80 text-slate-300"
        >
          <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-400" />
          <span>Loading</span>
        </button>
      );
    }

    if (modelStatus === 'connected') {
      return (
        <button
          type="button"
          onClick={onRefreshStatus}
          title={`Connected to Ollama (${configuredModel})`}
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/15 transition-colors"
        >
          <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" />
          <span>Connected</span>
          <span className="text-emerald-400/70 font-mono hidden xl:inline">
            · {configuredModel}
          </span>
        </button>
      );
    }

    return (
      <button
        type="button"
        onClick={onRefreshStatus}
        title="Ollama or model disconnected. Click to recheck."
        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium bg-rose-500/10 border border-rose-500/30 text-rose-300 hover:bg-rose-500/15 transition-colors"
      >
        <span className="h-2 w-2 rounded-full bg-rose-400" />
        <span>Disconnected</span>
      </button>
    );
  };

  return (
    <header className="border-b border-slate-800/80 bg-[#0b1121]/90 backdrop-blur-md sticky top-0 z-30">
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="h-11 w-11 rounded-xl bg-gradient-to-br from-blue-600/25 via-indigo-600/20 to-purple-600/25 border border-blue-500/35 flex items-center justify-center shadow-[0_0_18px_rgba(59,130,246,0.2)] shrink-0">
            <Cpu className="h-6 w-6 text-blue-400" />
          </div>
          <div>
            <h1 className="text-base sm:text-lg font-bold tracking-tight text-white leading-tight">
              Cross-Session Semantic KV-Cache Scheduler
            </h1>
            <p className="text-xs sm:text-sm text-slate-400 font-medium">
              LLM Inference Assistant
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <nav
            aria-label="Primary Navigation"
            className="inline-flex items-center p-1 rounded-xl bg-[#0f1629] border border-slate-800/90"
          >
            <NavLink to="/" end className={linkClass}>
              <MessageSquare className="h-4 w-4" />
              <span>Chat</span>
            </NavLink>
            <NavLink to="/cache-dashboard" className={linkClass}>
              <Database className="h-4 w-4" />
              <span>Cache Dashboard</span>
            </NavLink>
            <NavLink to="/analytics" className={linkClass}>
              <BarChart3 className="h-4 w-4" />
              <span>Analytics</span>
            </NavLink>
          </nav>

          {renderStatusPill()}
        </div>
      </div>
    </header>
  );
}
