export function formatBallBadge(ball) {
  if (!ball) return { label: '-', variant: 'neutral' }
  if (ball.wicket) return { label: 'W', variant: 'wicket' }
  if (ball.extra_type === 'wide') return { label: ball.extras > 1 ? `${ball.extras}Wd` : 'Wd', variant: 'extra' }
  if (ball.extra_type === 'no_ball') {
    return { label: ball.batter_runs > 0 ? `${ball.batter_runs}+Nb` : 'Nb', variant: 'extra' }
  }
  if (ball.extra_type === 'bye') return { label: `${ball.extras}B`, variant: 'extra' }
  if (ball.extra_type === 'leg_bye') return { label: `${ball.extras}Lb`, variant: 'extra' }
  if (ball.batter_runs === 6) return { label: '6', variant: 'six' }
  if (ball.batter_runs === 4) return { label: '4', variant: 'four' }
  if (ball.batter_runs === 0) return { label: '•', variant: 'dot' }
  return { label: String(ball.batter_runs), variant: 'run' }
}

export function formatOverBall(ball) {
  if (!ball) return '0.0'
  return `${ball.over_number - 1}.${ball.ball_number}`
}

export function formatTime(isoString) {
  if (!isoString) return ''
  try {
    const d = new Date(isoString)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return ''
  }
}

export function formatDateTime(isoString) {
  if (!isoString) return ''
  try {
    const d = new Date(isoString)
    return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

export function getTeamInitials(name = '') {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w[0].toUpperCase())
    .slice(0, 3)
    .join('')
}

export function extractErrorMessage(err, fallback = 'Something went wrong. Please try again.') {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  return err?.message || fallback
}

