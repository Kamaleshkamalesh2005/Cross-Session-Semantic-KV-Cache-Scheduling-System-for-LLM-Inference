export function Card({ title, subtitle, icon: Icon, action, children, className = '', bodyClassName = 'p-4' }) {
  return (
    <section
      className={`rounded-2xl border border-slate-800/90 bg-[#0f1629]/90 shadow-lg shadow-black/25 overflow-hidden ${className}`}
    >
      {(title || action) && (
        <div className="px-4 py-3.5 border-b border-slate-800/80 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            {Icon && (
              <div className="p-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 shrink-0">
                <Icon className="h-4 w-4" />
              </div>
            )}
            <div className="min-w-0">
              {title && (
                <h2 className="text-sm font-semibold text-slate-100 truncate">
                  {title}
                </h2>
              )}
              {subtitle && (
                <p className="text-xs text-slate-400 truncate mt-0.5">{subtitle}</p>
              )}
            </div>
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}
      <div className={bodyClassName}>{children}</div>
    </section>
  );
}
