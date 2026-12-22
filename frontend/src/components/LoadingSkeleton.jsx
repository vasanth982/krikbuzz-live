export default function LoadingSkeleton({ rows = 4 }) {
  return (
    <div className="broadcast-card p-6 animate-pulse space-y-4">
      <div className="flex items-center justify-between">
        <div className="h-5 w-48 rounded-lg bg-navy-700" />
        <div className="h-6 w-20 rounded-full bg-navy-700" />
      </div>
      <div className="h-12 w-64 rounded-xl bg-navy-700/80" />
      <div className="space-y-2.5 pt-2">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-10 w-full rounded-xl bg-navy-800" />
        ))}
      </div>
    </div>
  )
}

