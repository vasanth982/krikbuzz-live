import { Sparkles, MessageCircle } from 'lucide-react'
import BallBadge from './BallBadge'
import { formatOverBall, formatTime } from '../utils/format'

export default function CommentaryFeed({ balls = [] }) {
  return (
    <div className="broadcast-card p-5">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <MessageCircle className="h-4 w-4 text-lime-electric" />
          <h2 className="font-display text-base font-bold text-white">Ball-by-Ball Commentary</h2>
        </div>
        <span className="text-xs text-slate-400 tabular-nums">{balls.length} deliveries</span>
      </div>

      {balls.length === 0 ? (
        <div className="rounded-xl border border-dashed border-navy-700 bg-navy-900/50 py-10 text-center">
          <p className="text-sm text-slate-400">Waiting for the next delivery from the simulator...</p>
          <p className="mt-1 text-xs text-slate-500">Updates stream automatically over WebSockets.</p>
        </div>
      ) : (
        <div className="max-h-[540px] space-y-2.5 overflow-y-auto pr-1">
          {balls.map((ball, idx) => (
            <div
              key={ball.seq}
              className={`flex items-start gap-3 rounded-xl border p-3 transition ${
                ball.wicket
                  ? 'border-red-500/40 bg-red-500/10'
                  : ball.batter_runs >= 4
                    ? 'border-lime-electric/25 bg-lime-electric/5'
                    : 'border-navy-700/70 bg-navy-900/65'
              } ${idx === 0 ? 'animate-pop-in' : ''}`}
            >
              <div className="flex flex-col items-center gap-1 shrink-0 w-12">
                <span className="font-display text-xs font-bold text-slate-300 tabular-nums">
                  {formatOverBall(ball)}
                </span>
                <BallBadge ball={ball} size="sm" />
              </div>

              <div className="min-w-0 flex-1">
                <p className="text-sm leading-relaxed text-slate-100">{ball.commentary}</p>
                <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                  <span>
                    {ball.bowler} to {ball.batter}
                  </span>
                  <span className="text-navy-600">•</span>
                  <span className="tabular-nums">Seq #{ball.seq}</span>
                  <span className="text-navy-600">•</span>
                  <span>{formatTime(ball.created_at)}</span>
                  {ball.commentary_source === 'gemini' && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-purple-500/15 border border-purple-400/30 px-2 py-0.5 text-[10px] font-semibold text-purple-300">
                      <Sparkles className="h-2.5 w-2.5" />
                      AI
                    </span>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

