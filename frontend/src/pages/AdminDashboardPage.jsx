import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Cpu,
  Database,
  FastForward,
  MessageSquare,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Shield,
  Users,
  Wifi,
} from 'lucide-react'
import api from '../api/client'
import { useToast } from '../context/ToastContext'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { extractErrorMessage, formatDateTime } from '../utils/format'

export default function AdminDashboardPage() {
  const { addToast } = useToast()
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [acting, setActing] = useState('')

  const loadOverview = useCallback(async () => {
    try {
      const res = await api.get('/api/admin/overview')
      setOverview(res.data)
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load admin overview.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast])

  useEffect(() => {
    loadOverview()
    const timer = window.setInterval(loadOverview, 5000)
    return () => clearInterval(timer)
  }, [loadOverview])

  const runAction = async (action, count = 1) => {
    setActing(action)
    try {
      await api.post('/api/matches/demo/simulate', { action, count })
      addToast(`Simulator action '${action}' executed.`, 'success')
      await loadOverview()
    } catch (err) {
      addToast(extractErrorMessage(err, `Action '${action}' failed.`), 'error')
    } finally {
      setActing('')
    }
  }

  if (loading && !overview) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-8">
        <LoadingSkeleton rows={6} />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-amber-300">
            <Shield className="h-3.5 w-3.5" />
            Admin Operations
          </span>
          <h1 className="mt-1 font-display text-2xl sm:text-3xl font-bold text-white">
            Match Centre Control Room
          </h1>
        </div>
        <button type="button" onClick={loadOverview} className="btn-secondary text-xs">
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Metrics
        </button>
      </div>

      {/* KPI Grid */}
      {overview && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="broadcast-card p-5">
              <div className="flex items-center justify-between text-slate-400">
                <span className="text-xs">Demo Score</span>
                <Activity className="h-4 w-4 text-lime-electric" />
              </div>
              <p className="mt-2 font-display text-2xl font-extrabold text-white tabular-nums">
                {overview.current_score}{' '}
                <span className="text-sm font-normal text-slate-400">({overview.overs})</span>
              </p>
              <p className="mt-1 text-[11px] text-lime-electric uppercase font-semibold">
                {overview.match_status} • Cycle #{overview.match_cycle}
              </p>
            </div>

            <div className="broadcast-card p-5">
              <div className="flex items-center justify-between text-slate-400">
                <span className="text-xs">WS Clients</span>
                <Wifi className="h-4 w-4 text-pitch" />
              </div>
              <p className="mt-2 font-display text-2xl font-extrabold text-pitch tabular-nums">
                {overview.connected_ws_clients}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                Redis: {overview.redis_connected ? 'Connected' : 'Local fallback'}
              </p>
            </div>

            <div className="broadcast-card p-5">
              <div className="flex items-center justify-between text-slate-400">
                <span className="text-xs">Registered Users</span>
                <Users className="h-4 w-4 text-sky-400" />
              </div>
              <p className="mt-2 font-display text-2xl font-extrabold text-white tabular-nums">
                {overview.total_users}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                {overview.total_predictions} predictions ({overview.scored_predictions} scored)
              </p>
            </div>

            <div className="broadcast-card p-5">
              <div className="flex items-center justify-between text-slate-400">
                <span className="text-xs">Deliveries & Chat</span>
                <Database className="h-4 w-4 text-amber-300" />
              </div>
              <p className="mt-2 font-display text-2xl font-extrabold text-white tabular-nums">
                {overview.total_deliveries}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                Chat: {overview.chat_approved_count} ok / {overview.chat_rejected_count} blocked
              </p>
            </div>
          </div>

          {/* Simulator Controls */}
          <div className="broadcast-card p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="font-display text-base font-bold text-white flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-lime-electric" />
                  Simulator Controls
                </h2>
                <p className="mt-1 text-xs text-slate-400">
                  Status:{' '}
                  <strong className={overview.simulator_running && !overview.simulator_paused ? 'text-pitch' : 'text-amber-300'}>
                    {!overview.simulator_running
                      ? 'Stopped'
                      : overview.simulator_paused
                        ? 'Paused'
                        : `Running (every ${overview.simulator_interval_seconds}s)`}
                  </strong>{' '}
                  • Gemini AI:{' '}
                  <strong className={overview.gemini_configured ? 'text-lime-electric' : 'text-slate-300'}>
                    {overview.gemini_configured ? 'Configured' : 'Fallback mode'}
                  </strong>
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={Boolean(acting)}
                  onClick={() => runAction('step', 1)}
                  className="btn-primary text-xs"
                >
                  <FastForward className="h-3.5 w-3.5" />
                  Bowl 1 Ball
                </button>
                <button
                  type="button"
                  disabled={Boolean(acting)}
                  onClick={() => runAction('step', 6)}
                  className="btn-secondary text-xs"
                >
                  <FastForward className="h-3.5 w-3.5" />
                  Bowl 6 Balls
                </button>
                {overview.simulator_running && !overview.simulator_paused ? (
                  <button
                    type="button"
                    disabled={Boolean(acting)}
                    onClick={() => runAction('pause')}
                    className="btn-secondary text-xs text-amber-300 border-amber-400/30"
                  >
                    <Pause className="h-3.5 w-3.5" />
                    Pause
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={Boolean(acting)}
                    onClick={() => runAction('resume')}
                    className="btn-secondary text-xs text-pitch border-pitch/30"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Resume
                  </button>
                )}
                <button
                  type="button"
                  disabled={Boolean(acting)}
                  onClick={() => runAction('reset')}
                  className="btn-secondary text-xs text-red-300 border-red-500/30"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  New Cycle
                </button>
              </div>
            </div>
          </div>

          {/* Tables */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="broadcast-card p-5 overflow-x-auto">
              <h3 className="font-display text-base font-bold text-white mb-3 flex items-center gap-2">
                <Users className="h-4 w-4 text-sky-400" />
                Recent Users
              </h3>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-navy-700 text-slate-400 uppercase">
                    <th className="pb-2">Name</th>
                    <th className="pb-2">Email</th>
                    <th className="pb-2">Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-800/80">
                  {overview.recent_users.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2.5 font-medium text-white">{u.name}</td>
                      <td className="py-2.5 text-slate-400">{u.email}</td>
                      <td className="py-2.5">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                            u.role === 'admin'
                              ? 'bg-amber-500/20 text-amber-300'
                              : 'bg-navy-800 text-slate-300'
                          }`}
                        >
                          {u.role}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="broadcast-card p-5 overflow-x-auto">
              <h3 className="font-display text-base font-bold text-white mb-3 flex items-center gap-2">
                <MessageSquare className="h-4 w-4 text-purple-300" />
                Chat Moderation Log
              </h3>
              {overview.recent_chat.length === 0 ? (
                <p className="text-xs text-slate-500 py-6 text-center">No chat messages yet.</p>
              ) : (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                  {overview.recent_chat.map((m) => (
                    <div
                      key={m.id}
                      className={`rounded-xl border p-2.5 text-xs ${
                        m.moderation_status === 'rejected'
                          ? 'border-red-500/40 bg-red-500/10'
                          : 'border-navy-700 bg-navy-900/70'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-semibold text-white">{m.username}</span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                            m.moderation_status === 'rejected'
                              ? 'bg-red-500/25 text-red-300'
                              : 'bg-pitch/20 text-pitch'
                          }`}
                        >
                          {m.moderation_status}
                        </span>
                      </div>
                      <p className="text-slate-200">{m.text}</p>
                      <p className="mt-1 text-[10px] text-slate-500">{formatDateTime(m.created_at)}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

