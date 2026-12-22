import { Link } from 'react-router-dom'
import { Flame, MessageSquare, Sparkles, Target, Trophy, Zap, AlertCircle, RefreshCw } from 'lucide-react'
import Scoreboard from '../components/Scoreboard'
import CommentaryFeed from '../components/CommentaryFeed'
import InningsHighlights from '../components/InningsHighlights'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { useMatch } from '../context/MatchContext'

export default function MatchCentrePage() {
  const { match, balls, loading, error, wicketAlert, refreshMatch } = useMatch()

  if (loading && !match) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-6">
        <LoadingSkeleton rows={4} />
        <LoadingSkeleton rows={5} />
      </div>
    )
  }

  if (error && !match) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div className="broadcast-card p-8 text-center">
          <AlertCircle className="mx-auto h-10 w-10 text-red-400" />
          <h2 className="mt-4 font-display text-xl font-bold text-white">Unable to Load Match</h2>
          <p className="mt-2 text-sm text-slate-400">{error}</p>
          <button type="button" onClick={refreshMatch} className="btn-primary mt-5">
            <RefreshCw className="h-4 w-4" />
            Retry Connection
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 space-y-6">
      {/* Live Scoreboard */}
      <Scoreboard match={match} wicketFlash={Boolean(wicketAlert)} />

      {/* Quick Action Strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Link
          to="/predictions"
          className="broadcast-card group flex items-center gap-3 p-4 hover:border-lime-electric/45 transition"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-lime-electric/15 text-lime-electric group-hover:scale-105 transition">
            <Target className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white truncate">Predict Over {match?.open_over_for_prediction || 1}</p>
            <p className="text-xs text-slate-400 truncate">Win up to 10 pts</p>
          </div>
        </Link>

        <Link
          to="/chat"
          className="broadcast-card group flex items-center gap-3 p-4 hover:border-sky-400/45 transition"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-400/15 text-sky-300 group-hover:scale-105 transition">
            <MessageSquare className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white truncate">Live Fan Chat</p>
            <p className="text-xs text-slate-400 truncate">AI-moderated room</p>
          </div>
        </Link>

        <Link
          to="/ask"
          className="broadcast-card group flex items-center gap-3 p-4 hover:border-purple-400/45 transition"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300 group-hover:scale-105 transition">
            <Sparkles className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white truncate">Ask the Match</p>
            <p className="text-xs text-slate-400 truncate">Grounded AI stats</p>
          </div>
        </Link>

        <Link
          to="/leaderboard"
          className="broadcast-card group flex items-center gap-3 p-4 hover:border-amber-400/45 transition"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-500/15 text-amber-300 group-hover:scale-105 transition">
            <Trophy className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white truncate">Leaderboard</p>
            <p className="text-xs text-slate-400 truncate">Live fan rankings</p>
          </div>
        </Link>
      </div>

      {/* Main Content Grid */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8 space-y-6">
          <CommentaryFeed balls={balls} />

          {/* Live Batting Scorecard */}
          {match?.batting_scorecard && match.batting_scorecard.length > 0 && (
            <div className="broadcast-card p-5 overflow-x-auto">
              <h3 className="font-display text-base font-bold text-white mb-4">
                {match.batting_team} — Batting Scorecard
              </h3>
              <table className="w-full min-w-[460px] text-left text-sm">
                <thead>
                  <tr className="border-b border-navy-700 text-[11px] uppercase tracking-wider text-slate-400">
                    <th className="pb-2.5">Batter</th>
                    <th className="pb-2.5 text-right">R</th>
                    <th className="pb-2.5 text-right">B</th>
                    <th className="pb-2.5 text-right">4s</th>
                    <th className="pb-2.5 text-right">6s</th>
                    <th className="pb-2.5 text-right">SR</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-800/80 tabular-nums">
                  {match.batting_scorecard.map((b) => (
                    <tr key={b.name} className={b.is_on_strike ? 'bg-lime-electric/5' : ''}>
                      <td className="py-2.5 pr-3">
                        <span className={`font-medium ${b.is_out ? 'text-slate-400' : 'text-white'}`}>
                          {b.name}
                        </span>
                        {b.is_on_strike && <span className="ml-1 text-lime-electric">*</span>}
                        {b.is_out && (
                          <span className="ml-2 text-[10px] uppercase text-red-400">out</span>
                        )}
                      </td>
                      <td className="py-2.5 text-right font-display font-bold text-white">{b.runs}</td>
                      <td className="py-2.5 text-right text-slate-400">{b.balls}</td>
                      <td className="py-2.5 text-right text-sky-300">{b.fours}</td>
                      <td className="py-2.5 text-right text-lime-electric">{b.sixes}</td>
                      <td className="py-2.5 text-right text-slate-300">{Number(b.strike_rate).toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right Sidebar */}
        <div className="lg:col-span-4 space-y-6">
          {/* Key Match Events */}
          <div className="broadcast-card p-5">
            <div className="flex items-center gap-2 mb-4">
              <Zap className="h-4 w-4 text-amber-400" />
              <h3 className="font-display text-base font-bold text-white">Recent Key Events</h3>
            </div>
            {match?.recent_events && match.recent_events.length > 0 ? (
              <div className="space-y-2.5">
                {match.recent_events.map((ev) => (
                  <div
                    key={ev.seq}
                    className={`flex items-center gap-3 rounded-xl border px-3 py-2.5 text-xs ${
                      ev.kind === 'wicket'
                        ? 'border-red-500/40 bg-red-500/10 text-red-200'
                        : ev.kind === 'six'
                          ? 'border-lime-electric/35 bg-lime-electric/10 text-lime-glow'
                          : 'border-sky-400/30 bg-sky-400/10 text-sky-200'
                    }`}
                  >
                    <span className="font-display font-bold tabular-nums shrink-0">{ev.over}</span>
                    <Flame className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate font-medium">{ev.label}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-4 text-center">
                Boundaries and wickets will appear here as the match unfolds.
              </p>
            )}
          </div>

          {/* Bowling Figures */}
          {match?.bowling_scorecard && match.bowling_scorecard.length > 0 && (
            <div className="broadcast-card p-5 overflow-x-auto">
              <h3 className="font-display text-base font-bold text-white mb-4">Bowling Figures</h3>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-navy-700 uppercase tracking-wider text-slate-400">
                    <th className="pb-2">Bowler</th>
                    <th className="pb-2 text-right">O</th>
                    <th className="pb-2 text-right">R</th>
                    <th className="pb-2 text-right">W</th>
                    <th className="pb-2 text-right">Econ</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-800/80 tabular-nums">
                  {match.bowling_scorecard.map((bw) => (
                    <tr key={bw.name} className={bw.is_current ? 'bg-lime-electric/5' : ''}>
                      <td className="py-2 pr-2 font-medium text-slate-100">
                        {bw.name}
                        {bw.is_current && <span className="ml-1 text-lime-electric">•</span>}
                      </td>
                      <td className="py-2 text-right text-slate-300">{bw.overs}</td>
                      <td className="py-2 text-right text-slate-300">{bw.runs_conceded}</td>
                      <td className="py-2 text-right font-bold text-lime-electric">{bw.wickets}</td>
                      <td className="py-2 text-right text-slate-400">{Number(bw.economy).toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Bonus Innings Summary Highlights */}
          <InningsHighlights summaries={match?.innings_summaries} />
        </div>
      </div>
    </div>
  )
}

