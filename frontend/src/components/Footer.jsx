import { Link } from 'react-router-dom'
import Logo from './Logo'

export default function Footer() {
  return (
    <footer className="mt-12 border-t border-navy-800 bg-navy-950/80 py-8">
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <Logo compact={false} />
        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400">
          <Link to="/" className="hover:text-lime-electric transition">Live Match</Link>
          <Link to="/predictions" className="hover:text-lime-electric transition">Predictions</Link>
          <Link to="/leaderboard" className="hover:text-lime-electric transition">Leaderboard</Link>
          <Link to="/chat" className="hover:text-lime-electric transition">Fan Chat</Link>
          <Link to="/ask" className="hover:text-lime-electric transition">Ask AI</Link>
        </div>
        <p className="text-xs text-slate-500">
          Automated Demo Match (<code className="text-slate-400">demo</code>) • FastAPI + WebSockets + Gemini
        </p>
      </div>
    </footer>
  )
}

