import { Activity, Flame, ShieldAlert, TrendingUp } from 'lucide-react'
import BallBadge from './BallBadge'
import { getTeamInitials } from '../utils/format'

function TeamBadge({ name, isBatting }) {
  const initials = getTeamInitials(name)
  return (
    <div
      className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border font-display text-sm font-extrabold tracking-wide ${
        isBatting
          ? 'bg-lime-electric/15 border-lime-electric/50 text-lime-electric shadow-lime'
          : 'bg-navy-800 border-navy-700 text-slate-300'
      }`}
    >
      {initials}
    </div>
  )
}

export default function Scoreboard({ match, wicketFlash = false }) {
  if (!match) return null

  const statusPill = {
    live: { text: 'LIVE', cls: 'bg-pitch/20 text-pitch border-pitch/40' },
    innings_break: { text: 'INNINGS BREAK', cls: 'bg-amber-500/20 text-amber-300 border-amber-400/40' },
    completed: { text: 'COMPLETED', cls: 'bg-sky-500/20 text-sky-300 border-sky-400/40' },
    paused: { text: 'PAUSED', cls: 'bg-slate-500/20 text-slate-300 border-slate-500/40' },
  }[match.status] || { text: match.status?.toUpperCase(), cls: 'bg-navy-800 text-slate-300 border-navy-700' }

  const isChasing = match.current_innings === 2 && match.target !== null && match.target !== undefined

  return (
    <section
      className={`broadcast-card relative overflow-hidden p-5 sm:p-7 ${
        wicketFlash ? 'border-red-500/70 animate-wicket-flash' : ''
      }`}
    >
      {/* Subtle pitch highlight bar */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-pitch via-lime-electric to-sky-400" />

      {/* Header row */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-navy-700/80 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-bold tracking-wider ${statusPill.cls}`}
            >
              {match.status === 'live' && <span className="h-1.5 w-1.5 rounded-full bg-pitch animate-pulse-live" />}
              {statusPill.text}
            </span>
            <span className="text-xs font-medium text-slate-400">
              Innings {match.current_innings} • {match.overs_limit} Overs • Cycle #{match.match_cycle}
            </span>
          </div>
          <h1 className="mt-1.5 font-display text-lg sm:text-xl font-bold text-white">
            {match.match_name}
          </h1>
        </div>

        <div className="flex items-center gap-2 rounded-xl border border-navy-700 bg-navy-900/90 px-3 py-1.5 text-xs text-slate-300">
          <Activity className="h-3.5 w-3.5 text-lime-electric" />
          <span>Seq</span>
          <span className="font-display font-bold text-white tabular-nums">#{match.last_seq}</span>
        </div>
      </div>

      {/* Main Score Row */}
      <div className="mt-5 grid gap-6 lg:grid-cols-12 lg:items-center">
        <div className="lg:col-span-7">
          <div className="flex items-center gap-4">
            <TeamBadge name={match.batting_team} isBatting />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <p className="truncate font-display text-lg sm:text-2xl font-bold text-white">
                  {match.batting_team}
                </p>
                <span className="rounded-md bg-lime-electric/15 px-1.5 py-0.5 text-[10px] font-bold uppercase text-lime-electric">
                  Batting
                </span>
              </div>
              <p className="text-xs sm:text-sm text-slate-400">
                vs {match.bowling_team}
                {isChasing && match.first_innings_runs !== null && (
                  <span className="ml-2 text-slate-300">
                    (1st Inn: {match.first_innings_runs}/{match.first_innings_wickets} in {match.first_innings_overs})
                  </span>
                )}
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <div className="font-display text-5xl sm:text-6xl font-extrabold tracking-tight text-white tabular-nums">
              {match.total_runs}
              <span className="text-slate-500">/</span>
              <span className={match.wickets >= 7 ? 'text-red-400' : 'text-lime-electric'}>
                {match.wickets}
              </span>
            </div>
            <div className="font-display text-2xl sm:text-3xl font-semibold text-slate-300 tabular-nums">
              ({match.overs} <span className="text-base font-normal text-slate-400">ov</span>)
            </div>
          </div>

          {/* Result / Chase banner */}
          {match.result_text && (
            <div className="mt-3 inline-flex items-center gap-2 rounded-xl border border-lime-electric/40 bg-lime-electric/10 px-3.5 py-2 text-sm font-semibold text-lime-glow">
              <Flame className="h-4 w-4" />
              {match.result_text}
            </div>
          )}
          {!match.result_text && isChasing && (
            <div className="mt-3 inline-flex flex-wrap items-center gap-2 rounded-xl border border-amber-400/35 bg-amber-500/10 px-3.5 py-2 text-sm text-amber-200">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
              <span>
                Target <strong className="text-white tabular-nums">{match.target}</strong> — Need{' '}
                <strong className="text-white tabular-nums">{match.runs_required}</strong> runs from{' '}
                <strong className="text-white tabular-nums">{match.balls_remaining}</strong> balls
              </span>
            </div>
          )}
        </div>

        {/* Metrics & Last 6 Balls */}
        <div className="lg:col-span-5 flex flex-col gap-3">
          <div className={`grid gap-3 ${isChasing ? 'grid-cols-3' : 'grid-cols-2'}`}>
            <div className="rounded-xl border border-navy-700/80 bg-navy-900/90 p-3">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">CRR</p>
              <p className="mt-1 flex items-center gap-1 font-display text-xl font-bold text-lime-electric tabular-nums">
                <TrendingUp className="h-4 w-4" />
                {Number(match.run_rate || 0).toFixed(2)}
              </p>
            </div>
            {isChasing && (
              <div className="rounded-xl border border-navy-700/80 bg-navy-900/90 p-3">
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">RRR</p>
                <p className="mt-1 font-display text-xl font-bold text-amber-300 tabular-nums">
                  {match.required_run_rate !== null && match.required_run_rate !== undefined
                    ? Number(match.required_run_rate).toFixed(2)
                    : '—'}
                </p>
              </div>
            )}
            <div className="rounded-xl border border-navy-700/80 bg-navy-900/90 p-3">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">Extras</p>
              <p className="mt-1 font-display text-xl font-bold text-slate-100 tabular-nums">
                {match.extras_total ?? 0}
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-navy-700/80 bg-navy-900/90 p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Last 6 Deliveries
              </span>
              <span className="text-[11px] text-slate-500">Latest on right</span>
            </div>
            <div className="flex flex-wrap items-center gap-2 min-h-[2.25rem]">
              {match.last_six && match.last_six.length > 0 ? (
                match.last_six.map((b) => <BallBadge key={b.seq} ball={b} animate />)
              ) : (
                <span className="text-xs text-slate-500">Waiting for first delivery...</span>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Batter & Bowler Cards */}
      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-navy-700/80 bg-navy-900/75 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-3">
            Batters at the Crease
          </p>
          {match.current_batters && match.current_batters.length > 0 ? (
            <div className="space-y-2.5">
              {match.current_batters.map((bat) => (
                <div
                  key={bat.name}
                  className="flex items-center justify-between rounded-lg bg-navy-850/90 px-3 py-2 border border-navy-700/60"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-white">
                      {bat.name}
                      {bat.is_on_strike && (
                        <span className="ml-1.5 text-lime-electric" title="On strike">
                          *
                        </span>
                      )}
                    </p>
                    <p className="text-[11px] text-slate-400 tabular-nums">
                      {bat.fours}×4 • {bat.sixes}×6 • SR {Number(bat.strike_rate || 0).toFixed(1)}
                    </p>
                  </div>
                  <div className="text-right tabular-nums">
                    <span className="font-display text-lg font-bold text-white">{bat.runs}</span>
                    <span className="ml-1 text-xs text-slate-400">({bat.balls})</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">Innings starting shortly.</p>
          )}
        </div>

        <div className="rounded-xl border border-navy-700/80 bg-navy-900/75 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-3">
            Current Bowler
          </p>
          {match.current_bowler ? (
            <div className="flex items-center justify-between rounded-lg bg-navy-850/90 px-4 py-3 border border-navy-700/60">
              <div>
                <p className="text-sm font-semibold text-white">{match.current_bowler.name}</p>
                <p className="text-xs text-slate-400 mt-0.5 tabular-nums">
                  {match.current_bowler.overs} overs • Econ{' '}
                  {Number(match.current_bowler.economy || 0).toFixed(2)}
                </p>
              </div>
              <div className="text-right tabular-nums">
                <p className="font-display text-2xl font-bold text-lime-electric">
                  {match.current_bowler.wickets}
                  <span className="text-slate-500">-</span>
                  <span className="text-white">{match.current_bowler.runs_conceded}</span>
                </p>
                <p className="text-[10px] uppercase tracking-wider text-slate-500">W - R</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">No bowler active.</p>
          )}
        </div>
      </div>
    </section>
  )
}

