import { Flame } from 'lucide-react'
import { useMatch } from '../context/MatchContext'

export default function WicketBanner() {
  const { wicketAlert } = useMatch()
  if (!wicketAlert) return null

  return (
    <div className="fixed left-1/2 top-20 z-50 w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 animate-slide-down">
      <div className="flex items-center gap-3 rounded-2xl border border-red-400 bg-gradient-to-r from-red-950/95 via-red-900/95 to-navy-900/95 px-5 py-3.5 shadow-wicket backdrop-blur-md">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-500 text-white font-display font-extrabold">
          <Flame className="h-5 w-5" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="font-display text-sm font-extrabold tracking-wider text-red-200 uppercase">
            Wicket Fallen! • {wicketAlert.score} ({wicketAlert.overs})
          </p>
          <p className="truncate text-sm text-white">
            <strong>{wicketAlert.ball?.batter}</strong> ({wicketAlert.ball?.wicket_type || 'out'}) b{' '}
            {wicketAlert.ball?.bowler}
          </p>
        </div>
      </div>
    </div>
  )
}

