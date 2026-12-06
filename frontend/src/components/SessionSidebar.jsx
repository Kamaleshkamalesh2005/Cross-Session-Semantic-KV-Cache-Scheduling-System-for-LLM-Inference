import { useState } from 'react';
import {
  Plus,
  Pencil,
  Trash2,
  Check,
  X,
  MessageSquare,
  Layers,
} from 'lucide-react';
import { Card } from './Card';

export function SessionSidebar({
  sessions,
  activeSessionId,
  cacheOverview,
  onSelectSession,
  onCreateSession,
  onRenameSession,
  onDeleteSession,
  isCreating,
}) {
  const [editingId, setEditingId] = useState(null);
  const [draftName, setDraftName] = useState('');

  const startRename = (session, e) => {
    e.stopPropagation();
    setEditingId(session.id);
    setDraftName(session.name);
  };

  const cancelRename = (e) => {
    e?.stopPropagation();
    setEditingId(null);
    setDraftName('');
  };

  const commitRename = async (sessionId, e) => {
    e?.stopPropagation();
    const trimmed = draftName.trim();
    if (!trimmed) return;
    await onRenameSession(sessionId, trimmed);
    setEditingId(null);
    setDraftName('');
  };

  const tiers = cacheOverview?.tiers || [
    { tier: 'GPU', used_bytes: 0, capacity_bytes: 64 * 1024 * 1024, utilization_pct: 0, entry_count: 0 },
    { tier: 'RAM', used_bytes: 0, capacity_bytes: 256 * 1024 * 1024, utilization_pct: 0, entry_count: 0 },
    { tier: 'SSD', used_bytes: 0, capacity_bytes: 1024 * 1024 * 1024, utilization_pct: 0, entry_count: 0 },
  ];

  const formatBytes = (bytes) => {
    if (!bytes) return '0 KB';
    if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    return `${(bytes / 1024).toFixed(1)} KB`;
  };

  const tierMeta = {
    GPU: { name: 'GPU Cache', tag: '(Hot)', tagColor: 'text-emerald-400', barColor: 'from-emerald-500 to-teal-400' },
    RAM: { name: 'RAM Cache', tag: '(Warm)', tagColor: 'text-blue-400', barColor: 'from-blue-500 to-indigo-400' },
    SSD: { name: 'SSD Cache', tag: '(Cold)', tagColor: 'text-purple-400', barColor: 'from-purple-500 to-indigo-400' },
  };

  return (
    <aside className="flex flex-col gap-4 w-full">
      <Card
        title="Active Sessions"
        action={
          <button
            type="button"
            onClick={onCreateSession}
            disabled={isCreating}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-blue-600/20 hover:bg-blue-600/35 text-blue-300 border border-blue-500/35 transition-colors disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>New</span>
          </button>
        }
        bodyClassName="p-2.5"
      >
        {sessions.length === 0 ? (
          <div className="p-4 text-center text-xs text-slate-400">
            No sessions yet. Click <span className="text-blue-300">+ New</span> to start.
          </div>
        ) : (
          <ul className="space-y-1.5 max-h-[300px] overflow-y-auto pr-0.5">
            {sessions.map((session) => {
              const isSelected = session.id === activeSessionId;
              const isEditing = editingId === session.id;

              return (
                <li
                  key={session.id}
                  onClick={() => !isEditing && onSelectSession(session.id)}
                  className={`group rounded-xl px-3 py-2.5 cursor-pointer transition-all border ${
                    isSelected
                      ? 'bg-[#17213f] border-blue-500/45 shadow-sm shadow-blue-950/40'
                      : 'bg-[#11192e]/60 border-slate-800/70 hover:bg-[#151e37] hover:border-slate-700'
                  }`}
                >
                  {isEditing ? (
                    <div
                      className="flex items-center gap-1.5"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <input
                        type="text"
                        value={draftName}
                        onChange={(e) => setDraftName(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') commitRename(session.id, e);
                          if (e.key === 'Escape') cancelRename(e);
                        }}
                        autoFocus
                        maxLength={80}
                        className="flex-1 min-w-0 bg-slate-950/90 border border-blue-500/50 rounded-md px-2 py-1 text-xs text-white focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={(e) => commitRename(session.id, e)}
                        className="p-1 rounded text-emerald-400 hover:bg-emerald-500/15"
                        title="Save name"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={cancelRename}
                        className="p-1 rounded text-slate-400 hover:bg-slate-800"
                        title="Cancel"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span
                          className="h-2.5 w-2.5 rounded-full shrink-0"
                          style={{ backgroundColor: session.color || '#3b82f6' }}
                        />
                        <div className="min-w-0">
                          <p className="text-xs sm:text-sm font-medium text-slate-100 truncate">
                            {session.name}
                          </p>
                          <p className="text-[11px] text-slate-400 flex items-center gap-1">
                            <MessageSquare className="h-3 w-3" />
                            <span>{session.message_count} msgs</span>
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-1 shrink-0">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 capitalize">
                          {session.status}
                        </span>
                        <button
                          type="button"
                          onClick={(e) => startRename(session, e)}
                          className="p-1 rounded text-slate-400 hover:text-blue-300 hover:bg-slate-800/80 opacity-80 group-hover:opacity-100 transition-opacity"
                          title="Rename session"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onDeleteSession(session.id);
                          }}
                          className="p-1 rounded text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 opacity-80 group-hover:opacity-100 transition-opacity"
                          title="Delete session"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <Card
        title="Cache Overview"
        icon={Layers}
        action={
          <span className="text-[10px] font-mono text-amber-300">
            Simulated
          </span>
        }
        bodyClassName="p-3.5 space-y-3"
      >
        {tiers.map((t) => {
          const meta = tierMeta[t.tier] || tierMeta.GPU;
          return (
            <div
              key={t.tier}
              className="rounded-xl bg-[#11192e] border border-slate-800/80 p-3 space-y-2"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-200 font-medium">
                  {meta.name}{' '}
                  <span className={meta.tagColor}>{meta.tag}</span>
                </span>
                <span className="text-[11px] font-mono text-slate-400">
                  {t.entry_count} {t.entry_count === 1 ? 'entry' : 'entries'}
                </span>
              </div>
              <p className="text-sm font-bold text-white tabular-nums">
                {formatBytes(t.used_bytes)}
              </p>
              <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                <div
                  className={`h-full rounded-full bg-gradient-to-r ${meta.barColor} transition-all`}
                  style={{
                    width: `${Math.min(100, Math.max(t.entry_count > 0 ? 6 : 0, t.utilization_pct))}%`,
                  }}
                />
              </div>
            </div>
          );
        })}
      </Card>
    </aside>
  );
}
