import { useCallback, useEffect, useState } from 'react'
import { Award, Medal, RefreshCw, Trophy } from 'lucide-react'
import api from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useMatch } from '../context/MatchContext'
import LoadingSkeleton from '../components/LoadingSkeleton'

export default function LeaderboardPage() {
  const { matchId, leaderboardVersion } = useMatch()
  const { user } = useAuth()
  const [entries, setEntries] = useState([])
  const [tieBreakRule, setTieBreakRule] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchLeaderboard = useCallback(async () => {
    try {
      setError('')
      const res = await api.get(`/api/matches/${matchId}/leaderboard`)
      setEntries(res.data.leaderboard || [])
      setTieBreakRule(res.data.tie_break_rule || '')
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load leaderboard.')
    } finally {
      setLoading(false)
    }
  }, [matchId])

  useEffect(() => {
    fetchLeaderboard()
  }, [fetchLeaderboard, leaderboardVersion])

  return (
    <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-amber-300">
            <Trophy className="h-3.5 w-3.5" />
            Live Rankings
          </span>
          <h1 className="mt-1 font-display text-2xl sm:text-3xl font-bold text-white">
            Prediction Leaderboard
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Updates automatically whenever an over is completed and scored.
          </p>
        </div>

        <button type="button" onClick={fetchLeaderboard} className="btn-secondary text-xs">
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : error ? (
        <div className="broadcast-card p-8 text-center text-red-300">{error}</div>
      ) : entries.length === 0 ? (
        <div className="broadcast-card p-10 text-center">
          <Award className="mx-auto h-10 w-10 text-slate-500" />
          <h2 className="mt-3 font-display text-lg font-bold text-white">No predictions scored yet</h2>
          <p className="mt-1 text-sm text-slate-400">
            Be the first fan to submit a prediction for the upcoming over and claim #1!
          </p>
        </div>
      ) : (
        <div className="broadcast-card overflow-x-auto p-2 sm:p-4">
          <table className="w-full min-w-[540px] text-left text-sm">
            <thead>
              <tr className="border-b border-navy-700 text-[11px] uppercase tracking-wider text-slate-400">
                <th className="px-3 py-3">Rank</th>
                <th className="px-3 py-3">Fan</th>
                <th className="px-3 py-3 text-right">Points</th>
                <th className="px-3 py-3 text-right">Exact</th>
                <th className="px-3 py-3 text-right">Total</th>
                <th className="px-3 py-3 text-right">Accuracy</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800/80 tabular-nums">
              {entries.map((row) => {
                const isMe = user && user.id === row.user_id
                return (
                  <tr
                    key={row.user_id}
                    className={`transition ${
                      isMe ? 'bg-lime-electric/10' : 'hover:bg-navy-800/50'
                    }`}
                  >
                    <td className="px-3 py-3.5">
                      <span
                        className={`inline-flex h-8 w-8 items-center justify-center rounded-xl font-display font-bold text-xs ${
                          row.rank === 1
                            ? 'bg-amber-400/20 text-amber-300 border border-amber-400/40'
                            : row.rank === 2
                              ? 'bg-slate-300/20 text-slate-200 border border-slate-300/40'
                              : row.rank === 3
                                ? 'bg-orange-400/20 text-orange-300 border border-orange-400/40'
                                : 'bg-navy-800 text-slate-400 border border-navy-700'
                        }`}
                      >
                        {row.rank <= 3 ? <Medal className="h-4 w-4" /> : row.rank}
                      </span>
                    </td>
                    <td className="px-3 py-3.5 font-semibold text-white">
                      {row.username}
                      {isMe && (
                        <span className="ml-2 rounded-full bg-lime-electric/20 px-2 py-0.5 text-[10px] font-bold text-lime-electric">
                          YOU
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-3.5 text-right font-display text-lg font-extrabold text-lime-electric">
                      {row.total_points}
                    </td>
                    <td className="px-3 py-3.5 text-right text-pitch font-semibold">
                      {row.exact_predictions}
                    </td>
                    <td className="px-3 py-3.5 text-right text-slate-300">{row.total_predictions}</td>
                    <td className="px-3 py-3.5 text-right">
                      <div className="inline-flex items-center justify-end gap-2">
                        <div className="hidden sm:block h-1.5 w-16 rounded-full bg-navy-800 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-lime-electric"
                            style={{ width: `${Math.min(100, row.accuracy)}%` }}
                          />
                        </div>
                        <span className="text-slate-200 w-12 text-right">
                          {Number(row.accuracy).toFixed(1)}%
                        </span>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {tieBreakRule && (
        <p className="text-xs text-slate-500 text-center">
          Tie-break rule: {tieBreakRule}
        </p>
      )}
    </div>
  )
}

