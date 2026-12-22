import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Award, Mail, MessageSquare, Shield, Target, Trophy, User } from 'lucide-react'
import api from '../api/client'
import { useAuth } from '../context/AuthContext'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { formatDateTime } from '../utils/format'

export default function ProfilePage() {
  const { user, logout } = useAuth()
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    api
      .get('/api/auth/me')
      .then((res) => {
        if (active) setProfile(res.data)
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        <LoadingSkeleton rows={4} />
      </div>
    )
  }

  const p = profile || user

  return (
    <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 space-y-6">
      <div className="broadcast-card p-6 sm:p-8 flex flex-wrap items-center justify-between gap-5">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-lime-electric/15 border border-lime-electric/40 text-lime-electric">
            {p?.role === 'admin' ? <Shield className="h-8 w-8" /> : <User className="h-8 w-8" />}
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="font-display text-2xl font-bold text-white">{p?.name}</h1>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                  p?.role === 'admin'
                    ? 'border-amber-400/40 bg-amber-500/15 text-amber-300'
                    : 'border-lime-electric/35 bg-lime-electric/10 text-lime-electric'
                }`}
              >
                {p?.role}
              </span>
            </div>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-400">
              <Mail className="h-3.5 w-3.5" />
              {p?.email}
            </p>
            {profile?.created_at && (
              <p className="mt-0.5 text-xs text-slate-500">
                Joined {formatDateTime(profile.created_at)}
              </p>
            )}
          </div>
        </div>

        <button type="button" onClick={logout} className="btn-secondary text-red-300 border-red-500/30">
          Log out
        </button>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <div className="broadcast-card p-5">
          <Trophy className="h-5 w-5 text-lime-electric" />
          <p className="mt-3 text-xs text-slate-400">Total Prediction Points</p>
          <p className="mt-1 font-display text-3xl font-extrabold text-lime-electric tabular-nums">
            {profile?.total_points ?? 0}
          </p>
        </div>

        <div className="broadcast-card p-5">
          <Target className="h-5 w-5 text-sky-400" />
          <p className="mt-3 text-xs text-slate-400">Predictions Made</p>
          <p className="mt-1 font-display text-3xl font-extrabold text-white tabular-nums">
            {profile?.total_predictions ?? 0}
          </p>
          <p className="text-[11px] text-slate-500 mt-1 tabular-nums">
            {profile?.exact_predictions ?? 0} exact • {profile?.adjacent_predictions ?? 0} adjacent
          </p>
        </div>

        <div className="broadcast-card p-5">
          <Award className="h-5 w-5 text-pitch" />
          <p className="mt-3 text-xs text-slate-400">Accuracy</p>
          <p className="mt-1 font-display text-3xl font-extrabold text-pitch tabular-nums">
            {Number(profile?.accuracy ?? 0).toFixed(1)}%
          </p>
        </div>

        <div className="broadcast-card p-5">
          <MessageSquare className="h-5 w-5 text-purple-300" />
          <p className="mt-3 text-xs text-slate-400">Chat Messages Sent</p>
          <p className="mt-1 font-display text-2xl font-bold text-white tabular-nums">
            {profile?.messages_sent ?? 0}
          </p>
        </div>

        <div className="broadcast-card p-5 sm:col-span-2 flex items-center justify-between gap-4">
          <div>
            <p className="text-xs text-slate-400">Matches Participated</p>
            <p className="mt-1 font-display text-2xl font-bold text-white tabular-nums">
              {profile?.matches_participated ?? 0}
            </p>
            <p className="text-xs text-slate-500 mt-1">Jump back into the live match centre</p>
          </div>
          <Link to="/predictions" className="btn-primary shrink-0">
            Predict Now
          </Link>
        </div>
      </div>
    </div>
  )
}

