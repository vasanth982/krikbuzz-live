import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Lock, MessageSquare, Send, ShieldCheck } from 'lucide-react'
import api from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useMatch } from '../context/MatchContext'
import { useToast } from '../context/ToastContext'
import { extractErrorMessage, formatTime } from '../utils/format'

export default function ChatPage() {
  const { user, isAuthenticated } = useAuth()
  const { match, matchId, chatMessages, wsStatus, appendLocalChatMessage } = useMatch()
  const { addToast } = useToast()

  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [feedback, setFeedback] = useState(null) // { type: 'error' | 'warning', message: string }
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatMessages.length])

  const handleSend = async (e) => {
    e.preventDefault()
    const trimmed = text.trim()
    if (!trimmed) return
    setSending(true)
    setFeedback(null)

    try {
      const res = await api.post(`/api/matches/${matchId}/chat`, { text: trimmed })
      appendLocalChatMessage(res.data)
      setText('')
    } catch (err) {
      const status = err?.response?.status
      const msg = extractErrorMessage(err, 'Message could not be sent.')
      if (status === 422) {
        setFeedback({ type: 'error', message: `Moderation Feedback: ${msg}` })
        addToast(msg, 'error')
      } else if (status === 429) {
        setFeedback({ type: 'warning', message: `Slow down: ${msg}` })
        addToast(msg, 'warning')
      } else {
        setFeedback({ type: 'error', message: msg })
      }
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
      <div className="broadcast-card flex h-[calc(100vh-11rem)] min-h-[500px] flex-col overflow-hidden">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-navy-700 bg-navy-900/90 px-5 py-4">
          <div>
            <div className="flex items-center gap-2">
              <MessageSquare className="h-5 w-5 text-lime-electric" />
              <h1 className="font-display text-lg font-bold text-white">Live Fan Chat</h1>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                  wsStatus === 'connected'
                    ? 'bg-pitch/20 text-pitch'
                    : 'bg-amber-500/20 text-amber-300'
                }`}
              >
                {wsStatus}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-slate-400">
              {match
                ? `${match.batting_team} ${match.total_runs}/${match.wickets} (${match.overs} ov)`
                : 'Demo Match'}{' '}
              • Max 5 msgs / 10s
            </p>
          </div>

          <div className="inline-flex items-center gap-1.5 rounded-lg border border-navy-700 bg-navy-850 px-2.5 py-1 text-[11px] text-slate-300">
            <ShieldCheck className="h-3.5 w-3.5 text-pitch" />
            AI Moderated
          </div>
        </div>

        {/* Message List */}
        <div className="flex-1 overflow-y-auto px-4 py-4 sm:px-6 space-y-3">
          {chatMessages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
              <MessageSquare className="h-9 w-9 mb-2 opacity-40" />
              <p className="text-sm font-medium text-slate-400">No messages yet</p>
              <p className="text-xs mt-1">Kick off the match discussion below!</p>
            </div>
          ) : (
            chatMessages.map((msg) => {
              const mine = user && msg.user_id === user.id
              return (
                <div
                  key={msg.id}
                  className={`flex flex-col animate-pop-in ${mine ? 'items-end' : 'items-start'}`}
                >
                  <div className="mb-1 flex items-center gap-2 text-[11px] text-slate-400">
                    <span className={`font-semibold ${mine ? 'text-lime-electric' : 'text-slate-200'}`}>
                      {msg.username}
                      {mine ? ' (you)' : ''}
                    </span>
                    <span className="text-slate-500">{formatTime(msg.created_at)}</span>
                  </div>
                  <div
                    className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed break-words ${
                      mine
                        ? 'bg-lime-electric text-navy-950 font-medium rounded-tr-sm'
                        : 'bg-navy-800 text-slate-100 border border-navy-700 rounded-tl-sm'
                    }`}
                  >
                    {msg.text}
                  </div>
                </div>
              )
            })
          )}
          <div ref={bottomRef} />
        </div>

        {/* Moderation / Rate limit feedback */}
        {feedback && (
          <div
            role="alert"
            className={`mx-4 mb-2 flex items-start gap-2 rounded-xl border px-3.5 py-2.5 text-xs sm:mx-6 ${
              feedback.type === 'warning'
                ? 'border-amber-400/40 bg-amber-500/15 text-amber-200'
                : 'border-red-500/45 bg-red-500/15 text-red-200'
            }`}
          >
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{feedback.message}</span>
          </div>
        )}

        {/* Composer */}
        <div className="border-t border-navy-700 bg-navy-900/90 p-3 sm:p-4">
          {isAuthenticated ? (
            <form onSubmit={handleSend} className="flex items-center gap-2.5">
              <input
                type="text"
                maxLength={500}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Share your reaction to the match..."
                className="broadcast-input flex-1"
                disabled={sending}
              />
              <button
                type="submit"
                disabled={sending || !text.trim()}
                className="btn-primary shrink-0 px-4 py-2.5"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">{sending ? 'Sending...' : 'Send'}</span>
              </button>
            </form>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3 px-2 py-1">
              <div className="flex items-center gap-2 text-sm text-slate-400">
                <Lock className="h-4 w-4" />
                Log in to join the live match conversation.
              </div>
              <div className="flex gap-2">
                <Link to="/login" className="btn-secondary py-1.5 text-xs">Log in</Link>
                <Link to="/signup" className="btn-primary py-1.5 text-xs">Sign up</Link>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

