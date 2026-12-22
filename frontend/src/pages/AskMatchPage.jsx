import { useRef, useState } from 'react'
import { Bot, Send, ShieldCheck, Sparkles, User } from 'lucide-react'
import api from '../api/client'
import { useMatch } from '../context/MatchContext'
import { extractErrorMessage } from '../utils/format'

const SUGGESTED_QUESTIONS = [
  'Who is the top scorer?',
  'How many runs has the current batter scored?',
  'What is the current run rate?',
  'How many wickets have fallen?',
  'What happened in the previous over?',
  'How many runs are required to win?',
  'Which team is batting?',
]

export default function AskMatchPage() {
  const { match, matchId } = useMatch()
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      text: 'Ask me anything about the live match! Every answer is strictly grounded in stored ball-by-ball database facts — I never invent statistics.',
      provider: 'system',
      grounded: true,
    },
  ])
  const endRef = useRef(null)

  const submitQuestion = async (qText) => {
    const clean = qText.trim()
    if (!clean || asking) return
    setQuestion('')
    setAsking(true)

    const userMsg = { id: `u-${Date.now()}`, role: 'user', text: clean }
    setMessages((prev) => [...prev, userMsg])

    try {
      const res = await api.post(`/api/matches/${matchId}/ask`, { question: clean })
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.data.answer,
          provider: res.data.provider,
          grounded: res.data.grounded,
        },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          text: extractErrorMessage(err, 'Unable to answer right now. Please try again.'),
          provider: 'error',
          grounded: false,
        },
      ])
    } finally {
      setAsking(false)
      window.setTimeout(() => endRef.current?.scrollIntoView({ behavior: 'smooth' }), 60)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-purple-300">
            <Sparkles className="h-3.5 w-3.5" />
            Grounded Match Assistant
          </span>
          <h1 className="mt-1 font-display text-2xl sm:text-3xl font-bold text-white">
            Ask the Match AI
          </h1>
        </div>
        {match && (
          <div className="rounded-xl border border-navy-700 bg-navy-900 px-3.5 py-2 text-xs text-slate-300">
            Live context:{' '}
            <strong className="text-lime-electric tabular-nums">
              {match.batting_team} {match.total_runs}/{match.wickets} ({match.overs})
            </strong>
          </div>
        )}
      </div>

      {/* Quick chips */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={asking}
            onClick={() => submitQuestion(q)}
            className="rounded-full border border-navy-700 bg-navy-900/90 px-3 py-1.5 text-xs text-slate-300 hover:border-lime-electric/45 hover:text-lime-electric transition disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Chat container */}
      <div className="broadcast-card flex h-[calc(100vh-19rem)] min-h-[420px] flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex items-start gap-3 animate-pop-in ${m.role === 'user' ? 'flex-row-reverse' : ''}`}
            >
              <div
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border ${
                  m.role === 'user'
                    ? 'bg-lime-electric/20 border-lime-electric/40 text-lime-electric'
                    : 'bg-purple-500/20 border-purple-400/40 text-purple-300'
                }`}
              >
                {m.role === 'user' ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
              </div>

              <div className={`max-w-[82%] space-y-1.5 ${m.role === 'user' ? 'items-end' : ''}`}>
                <div
                  className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-lime-electric text-navy-950 font-medium rounded-tr-sm'
                      : 'bg-navy-800/95 border border-navy-700 text-slate-100 rounded-tl-sm'
                  }`}
                >
                  {m.text}
                </div>
                {m.role === 'assistant' && m.provider && m.provider !== 'system' && (
                  <div className="flex items-center gap-2 text-[10px] text-slate-400 px-1">
                    <span className="inline-flex items-center gap-1">
                      <ShieldCheck className={`h-3 w-3 ${m.grounded ? 'text-pitch' : 'text-amber-400'}`} />
                      {m.grounded ? 'Verified from live DB' : 'Insufficient data / out of scope'}
                    </span>
                    <span className="text-navy-600">•</span>
                    <span>{m.provider === 'gemini' ? 'Gemini AI' : 'Grounded Local Engine'}</span>
                  </div>
                )}
              </div>
            </div>
          ))}
          {asking && (
            <div className="flex items-center gap-3 text-xs text-slate-400">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-purple-500/15 border border-purple-400/30 text-purple-300">
                <Bot className="h-4 w-4 animate-pulse" />
              </div>
              <span>Checking stored match facts...</span>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            submitQuestion(question)
          }}
          className="flex items-center gap-2.5 border-t border-navy-700 bg-navy-900/90 p-3 sm:p-4"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about batters, run rate, wickets, overs, or target..."
            className="broadcast-input flex-1"
            disabled={asking}
          />
          <button type="submit" disabled={asking || !question.trim()} className="btn-primary px-4">
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Ask</span>
          </button>
        </form>
      </div>
    </div>
  )
}

