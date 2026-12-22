import { Sparkles } from 'lucide-react'

export default function InningsHighlights({ summaries = [] }) {
  if (!summaries || summaries.length === 0) return null

  return (
    <div className="broadcast-card p-5">
      <div className="flex items-center gap-2 mb-3">
        <Sparkles className="h-4 w-4 text-lime-electric" />
        <h3 className="font-display text-base font-bold text-white">Innings Highlights</h3>
      </div>
      <div className="space-y-4">
        {summaries.map((s) => (
          <div
            key={`${s.match_cycle}-${s.innings}`}
            className="rounded-xl border border-navy-700 bg-navy-900/75 p-3.5"
          >
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-lime-electric">
                Innings {s.innings} Summary
              </span>
              <span className="rounded-full bg-navy-800 px-2 py-0.5 text-[10px] text-slate-400 border border-navy-700">
                {s.provider === 'gemini' ? 'Gemini AI' : 'Grounded Stats'}
              </span>
            </div>
            <ul className="space-y-1.5 text-sm text-slate-200">
              {(s.highlights || []).map((line, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-lime-electric" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </div>
  )
}

