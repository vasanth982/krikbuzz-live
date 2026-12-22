import { AlertTriangle, CheckCircle2, Info, X, Flame } from 'lucide-react'
import { useToast } from '../context/ToastContext'

const STYLE_MAP = {
  success: {
    icon: CheckCircle2,
    cls: 'border-pitch/40 bg-navy-900/95 text-pitch',
  },
  error: {
    icon: AlertTriangle,
    cls: 'border-red-500/45 bg-navy-900/95 text-red-400',
  },
  wicket: {
    icon: Flame,
    cls: 'border-red-500 bg-red-950/95 text-red-200 shadow-wicket',
  },
  warning: {
    icon: AlertTriangle,
    cls: 'border-amber-400/45 bg-navy-900/95 text-amber-300',
  },
  info: {
    icon: Info,
    cls: 'border-sky-400/40 bg-navy-900/95 text-sky-300',
  },
}

export default function ToastContainer() {
  const { toasts, removeToast } = useToast()
  if (toasts.length === 0) return null

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-[calc(100%-2rem)]">
      {toasts.map((toast) => {
        const meta = STYLE_MAP[toast.type] || STYLE_MAP.info
        const Icon = meta.icon
        return (
          <div
            key={toast.id}
            role="alert"
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm shadow-broadcast backdrop-blur-md animate-pop-in ${meta.cls}`}
          >
            <Icon className="h-4 w-4 mt-0.5 shrink-0" />
            <span className="flex-1 text-slate-100 leading-snug">{toast.message}</span>
            <button
              type="button"
              onClick={() => removeToast(toast.id)}
              className="text-slate-400 hover:text-white transition"
              aria-label="Dismiss notification"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )
      })}
    </div>
  )
}

