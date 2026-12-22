import { WifiOff, RefreshCw } from 'lucide-react'
import { useMatch } from '../context/MatchContext'
import { formatTime } from '../utils/format'

export default function OfflineBanner() {
  const { isOffline, isStale, wsStatus, lastUpdatedAt, refreshMatch } = useMatch()
  if (!isOffline && !isStale && wsStatus !== 'reconnecting') return null

  return (
    <div className="border-b border-amber-500/40 bg-amber-500/15">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs text-amber-200 sm:px-6">
        <div className="flex items-center gap-2">
          <WifiOff className="h-4 w-4 text-amber-400 shrink-0" />
          <span>
            {isOffline
              ? 'You are offline — showing the last cached scorecard (STALE).'
              : 'Live connection interrupted — score may be stale while reconnecting.'}
            {lastUpdatedAt && (
              <span className="ml-1.5 text-amber-300/80">Last update: {formatTime(lastUpdatedAt)}</span>
            )}
          </span>
        </div>
        {!isOffline && (
          <button
            type="button"
            onClick={refreshMatch}
            className="inline-flex items-center gap-1 rounded-lg border border-amber-400/40 bg-amber-500/20 px-2.5 py-1 font-medium text-amber-100 hover:bg-amber-500/30 transition"
          >
            <RefreshCw className="h-3 w-3" />
            Refresh
          </button>
        )}
      </div>
    </div>
  )
}

