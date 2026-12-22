import { formatBallBadge } from '../utils/format'

const VARIANT_CLASSES = {
  wicket: 'bg-red-500 text-white border-red-400 shadow-wicket',
  six: 'bg-lime-electric text-navy-950 border-lime-glow font-extrabold',
  four: 'bg-sky-400 text-navy-950 border-sky-300 font-extrabold',
  extra: 'bg-amber-400/20 text-amber-300 border-amber-400/50',
  dot: 'bg-navy-800 text-slate-400 border-navy-700',
  run: 'bg-navy-700 text-white border-navy-600',
  neutral: 'bg-navy-800 text-slate-500 border-navy-700',
}

export default function BallBadge({ ball, size = 'md', animate = false }) {
  const { label, variant } = formatBallBadge(ball)
  const sizeClass =
    size === 'sm'
      ? 'h-7 min-w-[1.75rem] px-1.5 text-[11px]'
      : size === 'lg'
        ? 'h-10 min-w-[2.5rem] px-2 text-sm'
        : 'h-9 min-w-[2.25rem] px-2 text-xs'

  return (
    <span
      title={ball?.commentary || label}
      className={`inline-flex items-center justify-center rounded-full border font-display font-bold tabular-nums transition-transform ${sizeClass} ${VARIANT_CLASSES[variant]} ${animate ? 'animate-pop-in' : ''}`}
    >
      {label}
    </span>
  )
}

