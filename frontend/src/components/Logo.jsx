export default function Logo({ compact = false }) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-navy-800 border border-lime-electric/40 shadow-lime">
        <svg viewBox="0 0 32 32" className="h-6 w-6" fill="none" aria-hidden="true">
          <circle cx="15" cy="17" r="9.5" fill="#ef4444" />
          <path
            d="M8.5 11C12 14.5 12 19.5 8.5 23"
            stroke="#f8fafc"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeDasharray="2 2"
          />
          <path
            d="M21.5 11C18 14.5 18 19.5 21.5 23"
            stroke="#f8fafc"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeDasharray="2 2"
          />
          <circle cx="24" cy="8" r="3.5" fill="#a3e635" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-none">
          <div className="flex items-baseline gap-1 font-display text-lg font-extrabold tracking-tight">
            <span className="text-white">Krikbuzz</span>
            <span className="text-lime-electric">Live</span>
          </div>
          <p className="text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400">
            AI Match Centre
          </p>
        </div>
      )}
    </div>
  )
}

