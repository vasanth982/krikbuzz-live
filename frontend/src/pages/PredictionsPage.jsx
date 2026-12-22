import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, Clock, Lock, Target, Trophy, AlertCircle } from 'lucide-react'
import api from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useMatch } from '../context/MatchContext'
import { useToast } from '../context/ToastContext'
import { extractErrorMessage, formatDateTime } from '../utils/format'

const BUCKETS = [
  { id: '0-5', label: '0–5 runs', desc: 'Quiet / wicket over' },
  { id: '6-10', label: '6–10 runs', desc: 'Steady T20 over' },
  { id: '11+', label: '11+ runs', desc: 'Big hitting over' },
]

export default function PredictionsPage() {
  const { isAuthenticated } = useAuth()
  const { match, matchId, leaderboardVersion } = useMatch()
  const { addToast } = useToast()

  const [data, setData] = useState(null)
  const [selectedOver, setSelectedOver] = useState(null)
  const [selectedBucket, setSelectedBucket] = useState('6-10')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const openFrom = match?.open_over_for_prediction || data?.open_from_over || 1
  const currentCycle = match?.match_cycle || data?.current_cycle || 1
  const currentInnings = match?.current_innings || data?.current_innings || 1
  const oversLimit = match?.overs_limit || 20
  const currentOver = match ? Math.min(oversLimit, Math.floor((match.legal_balls || 0) / 6) + 1) : 1

  const loadPredictions = useCallback(async () => {
    if (!isAuthenticated) return
    setLoading(true)
    try {
      const res = await api.get(`/api/matches/${matchId}/predictions`)
      setData(res.data)
    } catch {
      // Handled gracefully
    } finally {
      setLoading(false)
    }
  }, [isAuthenticated, matchId])

  useEffect(() => {
    loadPredictions()
  }, [loadPredictions, leaderboardVersion, match?.current_innings, match?.match_cycle])

  useEffect(() => {
    if (selectedOver === null || selectedOver < openFrom) {
      setSelectedOver(Math.min(oversLimit, openFrom))
    }
  }, [openFrom, oversLimit, selectedOver, currentCycle])

  const targetOver = Math.min(oversLimit, Math.max(openFrom, selectedOver || openFrom))
  const existingForTarget = (data?.predictions || []).find(
    (p) =>
      (p.match_cycle ?? 1) === currentCycle &&
      p.innings === currentInnings &&
      p.over_number === targetOver
  )
  const availableOvers = []
  for (let ov = openFrom; ov <= Math.min(oversLimit, openFrom + 5); ov++) {
    availableOvers.push(ov)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await api.post(`/api/matches/${matchId}/predictions`, {
        innings: currentInnings,
        over: targetOver,
        bucket: selectedBucket,
      })
      addToast(`Prediction locked: Innings ${currentInnings}, Over ${targetOver} → ${selectedBucket} runs`, 'success')
      await loadPredictions()
    } catch (err) {
      const msg = extractErrorMessage(err, 'Failed to submit prediction.')
      setError(msg)
      addToast(msg, 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-lime-electric">
            <Target className="h-3.5 w-3.5" />
            Over-by-Over Predictions
          </span>
          <h1 className="mt-1 font-display text-2xl sm:text-3xl font-bold text-white">
            Call the Next Over
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Exact bucket: <strong className="text-lime-electric">10 pts</strong> • Adjacent:{' '}
            <strong className="text-amber-300">3 pts</strong> • Miss: 0 pts
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-navy-700 bg-navy-900 px-4 py-2.5 text-xs">
          <div>
            <span className="text-slate-400">Cycle</span>
            <p className="font-display text-base font-bold text-lime-electric tabular-nums">#{currentCycle}</p>
          </div>
          <div className="h-7 w-px bg-navy-700" />
          <div>
            <span className="text-slate-400">Innings</span>
            <p className="font-display text-base font-bold text-white tabular-nums">{currentInnings}</p>
          </div>
          <div className="h-7 w-px bg-navy-700" />
          <div>
            <span className="text-slate-400">Live Score</span>
            <p className="font-display text-base font-bold text-lime-electric tabular-nums">
              {match ? `${match.total_runs}/${match.wickets} (${match.overs})` : '—'}
            </p>
          </div>
          <div className="h-7 w-px bg-navy-700" />
          <div>
            <span className="text-slate-400">Current Over</span>
            <p className="font-display text-base font-bold text-white tabular-nums">Over {currentOver}</p>
          </div>
        </div>
      </div>

      {/* Stats Strip */}
      {isAuthenticated && data && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="broadcast-card p-4">
            <p className="text-xs text-slate-400">Total Points</p>
            <p className="mt-1 font-display text-2xl font-extrabold text-lime-electric tabular-nums">
              {data.total_points}
            </p>
          </div>
          <div className="broadcast-card p-4">
            <p className="text-xs text-slate-400">Exact Hits</p>
            <p className="mt-1 font-display text-2xl font-extrabold text-pitch tabular-nums">
              {data.exact_predictions}
            </p>
          </div>
          <div className="broadcast-card p-4">
            <p className="text-xs text-slate-400">Total Calls</p>
            <p className="mt-1 font-display text-2xl font-extrabold text-white tabular-nums">
              {data.total_predictions}
            </p>
          </div>
          <div className="broadcast-card p-4">
            <p className="text-xs text-slate-400">Accuracy</p>
            <p className="mt-1 font-display text-2xl font-extrabold text-sky-300 tabular-nums">
              {Number(data.accuracy || 0).toFixed(1)}%
            </p>
          </div>
        </div>
      )}

      {/* Prediction Form Card */}
      <div className="broadcast-card p-6">
        {!isAuthenticated ? (
          <div className="py-6 text-center">
            <Lock className="mx-auto h-9 w-9 text-slate-500" />
            <h2 className="mt-3 font-display text-lg font-bold text-white">Sign in to make predictions</h2>
            <p className="mt-1 text-sm text-slate-400">
              Create a free fan account to predict overs and compete on the live leaderboard.
            </p>
            <div className="mt-5 flex justify-center gap-3">
              <Link to="/login" className="btn-secondary">Log in</Link>
              <Link to="/signup" className="btn-primary">Sign up</Link>
            </div>
          </div>
        ) : availableOvers.length === 0 ? (
          <div className="py-6 text-center">
            <Clock className="mx-auto h-9 w-9 text-amber-400" />
            <h2 className="mt-3 font-display text-lg font-bold text-white">No upcoming overs open</h2>
            <p className="mt-1 text-sm text-slate-400">
              Wait for the next innings or match cycle to begin.
            </p>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
                1. Choose an upcoming over (locks as soon as the over starts)
              </p>
              <div className="flex flex-wrap gap-2">
                {availableOvers.map((ov) => {
                  const already = (data?.predictions || []).some(
                    (p) =>
                      (p.match_cycle ?? 1) === currentCycle &&
                      p.innings === currentInnings &&
                      p.over_number === ov
                  )
                  const active = ov === targetOver
                  return (
                    <button
                      key={ov}
                      type="button"
                      onClick={() => setSelectedOver(ov)}
                      className={`inline-flex items-center gap-1.5 rounded-xl border px-4 py-2 text-sm font-semibold tabular-nums transition ${
                        active
                          ? 'bg-lime-electric text-navy-950 border-lime-glow shadow-lime'
                          : already
                            ? 'bg-pitch/10 text-pitch border-pitch/35'
                            : 'bg-navy-900 text-slate-200 border-navy-700 hover:border-lime-electric/40'
                      }`}
                    >
                      Over {ov}
                      {already && <CheckCircle2 className="h-3.5 w-3.5" />}
                    </button>
                  )
                })}
              </div>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
                2. Predict total runs scored in Innings {currentInnings}, Over {targetOver}
              </p>
              <div className="grid gap-3 sm:grid-cols-3">
                {BUCKETS.map((b) => {
                  const active = selectedBucket === b.id
                  return (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => setSelectedBucket(b.id)}
                      className={`rounded-2xl border p-4 text-left transition ${
                        active
                          ? 'border-lime-electric bg-lime-electric/15 shadow-lime'
                          : 'border-navy-700 bg-navy-900 hover:border-navy-600'
                      }`}
                    >
                      <p className={`font-display text-xl font-extrabold ${active ? 'text-lime-electric' : 'text-white'}`}>
                        {b.label}
                      </p>
                      <p className="mt-1 text-xs text-slate-400">{b.desc}</p>
                    </button>
                  )
                })}
              </div>
            </div>

            {error && (
              <div className="flex items-start gap-2 rounded-xl border border-red-500/40 bg-red-500/10 px-3.5 py-2.5 text-sm text-red-200">
                <AlertCircle className="h-4 w-4 mt-0.5 shrink-0 text-red-400" />
                <span>{error}</span>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              {existingForTarget ? (
                <div className="inline-flex items-center gap-2 rounded-xl border border-pitch/35 bg-pitch/10 px-4 py-2 text-sm text-pitch">
                  <CheckCircle2 className="h-4 w-4" />
                  Already predicted <strong>{existingForTarget.bucket} runs</strong> for Over {targetOver}.
                </div>
              ) : (
                <p className="text-xs text-slate-400">
                  One prediction allowed per user per innings, over, and match cycle (#{currentCycle}).
                </p>
              )}
              <button
                type="submit"
                disabled={submitting || Boolean(existingForTarget)}
                className="btn-primary px-6 py-2.5"
              >
                {submitting ? 'Submitting...' : `Lock Prediction (Over ${targetOver})`}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Prediction History */}
      {isAuthenticated && (
        <div className="broadcast-card p-5 overflow-x-auto">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-base font-bold text-white">Your Prediction History</h2>
            <Link to="/leaderboard" className="inline-flex items-center gap-1 text-xs font-semibold text-lime-electric hover:text-lime-glow">
              <Trophy className="h-3.5 w-3.5" />
              View Leaderboard
            </Link>
          </div>

          {loading && !data ? (
            <p className="text-sm text-slate-400 py-6 text-center">Loading predictions...</p>
          ) : !data?.predictions?.length ? (
            <p className="text-sm text-slate-400 py-8 text-center">
              You have not made any predictions yet. Pick an upcoming over above!
            </p>
          ) : (
            <table className="w-full min-w-[540px] text-left text-sm">
              <thead>
                <tr className="border-b border-navy-700 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="pb-2.5">Innings / Over</th>
                  <th className="pb-2.5">Your Pick</th>
                  <th className="pb-2.5">Actual Runs</th>
                  <th className="pb-2.5">Status</th>
                  <th className="pb-2.5 text-right">Points</th>
                  <th className="pb-2.5 text-right">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-800/80 tabular-nums">
                {data.predictions.map((p) => (
                  <tr key={p.id}>
                    <td className="py-3 font-medium text-white">
                      Cycle #{p.match_cycle ?? 1} • Inn {p.innings} • Over {p.over_number}
                    </td>
                    <td className="py-3">
                      <span className="rounded-lg bg-navy-800 border border-navy-700 px-2.5 py-1 text-xs font-semibold text-slate-200">
                        {p.bucket} runs
                      </span>
                    </td>
                    <td className="py-3 text-slate-300">
                      {p.actual_runs !== null && p.actual_runs !== undefined ? `${p.actual_runs} runs` : '—'}
                    </td>
                    <td className="py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          p.status === 'scored'
                            ? 'bg-pitch/15 text-pitch border border-pitch/30'
                            : 'bg-amber-500/15 text-amber-300 border border-amber-400/30'
                        }`}
                      >
                        {p.status === 'scored' ? 'Scored' : 'Pending'}
                      </span>
                    </td>
                    <td className="py-3 text-right font-display font-bold">
                      {p.points === null || p.points === undefined ? (
                        <span className="text-slate-500">—</span>
                      ) : p.points === 10 ? (
                        <span className="text-lime-electric">+10</span>
                      ) : p.points === 3 ? (
                        <span className="text-amber-300">+3</span>
                      ) : (
                        <span className="text-slate-400">0</span>
                      )}
                    </td>
                    <td className="py-3 text-right text-xs text-slate-500">
                      {formatDateTime(p.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  )
}

