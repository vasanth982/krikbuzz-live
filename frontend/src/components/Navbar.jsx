import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  MessageSquare,
  Radio,
  Shield,
  Sparkles,
  Target,
  Trophy,
  User,
  LogOut,
  Menu,
  X,
} from 'lucide-react'
import Logo from './Logo'
import { useAuth } from '../context/AuthContext'
import { useMatch } from '../context/MatchContext'

const NAV_ITEMS = [
  { to: '/', label: 'Live', icon: Radio, end: true },
  { to: '/predictions', label: 'Predictions', icon: Target },
  { to: '/leaderboard', label: 'Leaderboard', icon: Trophy },
  { to: '/chat', label: 'Fan Chat', icon: MessageSquare },
  { to: '/ask', label: 'Ask AI', icon: Sparkles },
]

export default function Navbar() {
  const { user, isAuthenticated, isAdmin, logout } = useAuth()
  const { wsStatus } = useMatch()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  const handleLogout = () => {
    logout()
    setMobileOpen(false)
    navigate('/')
  }

  const statusMeta = {
    connected: { color: 'bg-pitch', label: 'LIVE' },
    connecting: { color: 'bg-amber-400', label: 'SYNCING' },
    reconnecting: { color: 'bg-amber-400', label: 'RECONNECTING' },
    offline: { color: 'bg-red-500', label: 'OFFLINE' },
  }[wsStatus] || { color: 'bg-slate-400', label: 'IDLE' }

  return (
    <header className="sticky top-0 z-40 border-b border-navy-700/80 bg-navy-950/90 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex items-center gap-4">
          <Link to="/" className="shrink-0" onClick={() => setMobileOpen(false)}>
            <Logo />
          </Link>
          <div className="hidden sm:flex items-center gap-1.5 rounded-full border border-navy-700 bg-navy-900 px-2.5 py-1 text-[10px] font-bold tracking-wider text-slate-200">
            <span className={`h-2 w-2 rounded-full ${statusMeta.color} ${wsStatus === 'connected' ? 'animate-pulse-live' : ''}`} />
            {statusMeta.label}
          </div>
        </div>

        {/* Desktop nav */}
        <nav className="hidden lg:flex items-center gap-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-medium transition ${
                  isActive
                    ? 'bg-lime-electric/15 text-lime-electric border border-lime-electric/30'
                    : 'text-slate-300 hover:bg-navy-800 hover:text-white border border-transparent'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
          {isAdmin && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-medium transition ${
                  isActive
                    ? 'bg-amber-500/20 text-amber-300 border border-amber-400/40'
                    : 'text-amber-300/90 hover:bg-navy-800 border border-transparent'
                }`
              }
            >
              <LayoutDashboard className="h-4 w-4" />
              Admin
            </NavLink>
          )}
        </nav>

        {/* Auth controls */}
        <div className="hidden md:flex items-center gap-2.5">
          {isAuthenticated ? (
            <>
              <Link
                to="/profile"
                className="inline-flex items-center gap-2 rounded-xl border border-navy-700 bg-navy-900 px-3 py-1.5 text-sm font-medium text-slate-100 hover:border-lime-electric/40 transition"
              >
                <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-lime-electric/20 text-lime-electric">
                  {isAdmin ? <Shield className="h-3.5 w-3.5" /> : <User className="h-3.5 w-3.5" />}
                </span>
                <span className="max-w-[120px] truncate">{user?.name}</span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-navy-700 bg-navy-900 px-3 py-1.5 text-sm text-slate-300 hover:border-red-500/40 hover:text-red-300 transition"
                title="Logout"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn-secondary py-2 px-3.5 text-xs sm:text-sm">
                Log in
              </Link>
              <Link to="/signup" className="btn-primary py-2 px-3.5 text-xs sm:text-sm">
                Sign up
              </Link>
            </>
          )}
        </div>

        {/* Mobile menu toggle */}
        <button
          type="button"
          onClick={() => setMobileOpen((v) => !v)}
          className="inline-flex lg:hidden items-center justify-center rounded-xl border border-navy-700 bg-navy-900 p-2 text-slate-200 hover:bg-navy-800"
          aria-label="Toggle navigation menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="lg:hidden border-t border-navy-700 bg-navy-950/98 px-4 pb-4 pt-3 animate-slide-down">
          <div className="mb-3 flex items-center gap-2 text-xs text-slate-400">
            <span className={`h-2 w-2 rounded-full ${statusMeta.color}`} />
            Stream status: <span className="font-semibold text-slate-200">{statusMeta.label}</span>
          </div>
          <nav className="grid gap-1">
            {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium ${
                    isActive
                      ? 'bg-lime-electric/15 text-lime-electric border border-lime-electric/30'
                      : 'text-slate-300 hover:bg-navy-800'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
            {isAdmin && (
              <NavLink
                to="/admin"
                onClick={() => setMobileOpen(false)}
                className="flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium text-amber-300 hover:bg-navy-800"
              >
                <LayoutDashboard className="h-4 w-4" />
                Admin Dashboard
              </NavLink>
            )}
          </nav>

          <div className="mt-3 border-t border-navy-700 pt-3 flex flex-col gap-2">
            {isAuthenticated ? (
              <>
                <Link
                  to="/profile"
                  onClick={() => setMobileOpen(false)}
                  className="btn-secondary w-full justify-start"
                >
                  <User className="h-4 w-4" />
                  {user?.name} ({user?.role})
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="btn-secondary w-full justify-start text-red-300 border-red-500/30"
                >
                  <LogOut className="h-4 w-4" />
                  Log out
                </button>
              </>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <Link to="/login" onClick={() => setMobileOpen(false)} className="btn-secondary w-full">
                  Log in
                </Link>
                <Link to="/signup" onClick={() => setMobileOpen(false)} className="btn-primary w-full">
                  Sign up
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  )
}

