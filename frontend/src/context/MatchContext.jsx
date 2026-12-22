import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import api, { buildWsUrl } from '../api/client'
import { useToast } from './ToastContext'

const MatchContext = createContext(null)

const DEMO_ID = 'demo'
const CACHE_KEY = 'krikbuzz_cached_match_demo'
const MAX_COMMENTARY_ITEMS = 120

export function MatchProvider({ children }) {
  const { addToast } = useToast()
  const [match, setMatch] = useState(() => {
    try {
      const cached = localStorage.getItem(CACHE_KEY)
      return cached ? JSON.parse(cached) : null
    } catch {
      return null
    }
  })
  const [balls, setBalls] = useState([])
  const [chatMessages, setChatMessages] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [wsStatus, setWsStatus] = useState('connecting') // connecting | connected | reconnecting | offline
  const [isOffline, setIsOffline] = useState(!navigator.onLine)
  const [isStale, setIsStale] = useState(false)
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [wicketAlert, setWicketAlert] = useState(null)
  const [leaderboardVersion, setLeaderboardVersion] = useState(0)
  const [lastSeq, setLastSeq] = useState(0)

  const lastSeqRef = useRef(0)
  const seenSeqsRef = useRef(new Set())
  const wsRef = useRef(null)
  const reconnectTimerRef = useRef(null)
  const retryCountRef = useRef(0)
  const wicketTimerRef = useRef(null)

  const saveCache = useCallback((matchObj) => {
    if (!matchObj) return
    try {
      localStorage.setItem(CACHE_KEY, JSON.stringify(matchObj))
    } catch {
      // Ignore quota errors
    }
  }, [])

  const fetchInitialData = useCallback(async () => {
    try {
      setError(null)
      const [matchRes, chatRes] = await Promise.all([
        api.get(`/api/matches/${DEMO_ID}`),
        api.get(`/api/matches/${DEMO_ID}/chat?limit=60`),
      ])
      const matchData = matchRes.data
      setMatch(matchData)
      saveCache(matchData)
      setIsStale(false)
      setLastUpdatedAt(new Date().toISOString())

      const initialSeq = Number(matchData.last_seq || 0)
      const replayFrom = Math.max(0, initialSeq - 40)
      const ballsRes = await api.get(`/api/matches/${DEMO_ID}/balls?since=${replayFrom}`)
      const loadedBalls = ballsRes.data.balls || []
      const seqSet = new Set()
      let maxSeq = initialSeq
      for (const b of loadedBalls) {
        seqSet.add(b.seq)
        if (b.seq > maxSeq) maxSeq = b.seq
      }
      seenSeqsRef.current = seqSet
      lastSeqRef.current = maxSeq
      setLastSeq(maxSeq)
      setBalls([...loadedBalls].reverse().slice(0, MAX_COMMENTARY_ITEMS))
      setChatMessages(chatRes.data.messages || [])
      return maxSeq
    } catch (err) {
      setError(err?.response?.data?.detail || 'Unable to reach match server.')
      if (match) setIsStale(true)
      return lastSeqRef.current
    } finally {
      setLoading(false)
    }
  }, [saveCache]) // eslint-disable-line react-hooks/exhaustive-deps

  const refreshMatch = useCallback(async () => {
    try {
      const res = await api.get(`/api/matches/${DEMO_ID}`)
      setMatch(res.data)
      saveCache(res.data)
      setIsStale(false)
      setLastUpdatedAt(new Date().toISOString())
    } catch {
      setIsStale(true)
    }
  }, [saveCache])

  const triggerWicketAlert = useCallback((evt) => {
    if (wicketTimerRef.current) clearTimeout(wicketTimerRef.current)
    setWicketAlert(evt)
    wicketTimerRef.current = window.setTimeout(() => {
      setWicketAlert(null)
    }, 5500)
  }, [])

  useEffect(() => {
    const onOnline = () => setIsOffline(false)
    const onOffline = () => {
      setIsOffline(true)
      setIsStale(true)
      setWsStatus('offline')
    }
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    return () => {
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
    }
  }, [])

  useEffect(() => {
    let unmounted = false
    let heartbeat = null

    function connectWebSocket(sinceSeq) {
      if (unmounted) return
      if (!navigator.onLine) {
        setWsStatus('offline')
        setIsStale(true)
        return
      }
      if (wsRef.current) {
        wsRef.current.onclose = null
        wsRef.current.close()
      }

      setWsStatus(retryCountRef.current > 0 ? 'reconnecting' : 'connecting')
      const url = buildWsUrl(DEMO_ID, sinceSeq)
      const socket = new WebSocket(url)
      wsRef.current = socket

      socket.onopen = () => {
        if (unmounted) return
        retryCountRef.current = 0
        setWsStatus('connected')
        setIsStale(false)
        setError(null)
        if (heartbeat) clearInterval(heartbeat)
        heartbeat = window.setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: 'ping' }))
          }
        }, 25000)
      }

      socket.onmessage = (event) => {
        if (unmounted) return
        try {
          const data = JSON.parse(event.data)
          if (data.type === 'ball' && data.ball) {
            const seq = Number(data.seq ?? data.ball.seq)
            if (seenSeqsRef.current.has(seq)) return
            seenSeqsRef.current.add(seq)
            if (seq > lastSeqRef.current) {
              lastSeqRef.current = seq
              setLastSeq(seq)
            }
            setBalls((prev) => [data.ball, ...prev].slice(0, MAX_COMMENTARY_ITEMS))
            setLastUpdatedAt(new Date().toISOString())
            setIsStale(false)
          } else if (data.type === 'match_state' && data.match) {
            setMatch(data.match)
            saveCache(data.match)
            setLastUpdatedAt(new Date().toISOString())
            setIsStale(false)
          } else if (data.type === 'commentary_update') {
            const targetSeq = Number(data.seq)
            setBalls((prev) =>
              prev.map((b) =>
                b.seq === targetSeq
                  ? { ...b, commentary: data.commentary, commentary_source: data.commentary_source || 'gemini' }
                  : b
              )
            )
          } else if (data.type === 'wicket') {
            triggerWicketAlert(data)
            addToast(
              `WICKET! ${data.ball?.batter || 'Batter'} out (${data.ball?.wicket_type || 'out'}) — ${data.score}`,
              'wicket',
              5000
            )
          } else if (data.type === 'chat' && data.message) {
            setChatMessages((prev) => {
              if (prev.some((m) => m.id === data.message.id)) return prev
              return [...prev, data.message].slice(-120)
            })
          } else if (data.type === 'leaderboard_update') {
            setLeaderboardVersion((v) => v + 1)
            addToast(
              `Over ${data.over} scored! ${data.scored_predictions} prediction(s) updated on the leaderboard.`,
              'success',
              4000
            )
          } else if (data.type === 'innings_summary') {
            addToast(`Innings ${data.innings} complete — highlights ready!`, 'info', 4500)
            refreshMatch()
          }
        } catch {
          // Ignore malformed WS frames
        }
      }

      socket.onerror = () => {
        if (unmounted) return
        setWsStatus('reconnecting')
      }

      socket.onclose = () => {
        if (heartbeat) clearInterval(heartbeat)
        if (unmounted) return
        setWsStatus(navigator.onLine ? 'reconnecting' : 'offline')
        setIsStale(true)
        const delay = Math.min(10000, 1000 * Math.pow(1.5, retryCountRef.current))
        retryCountRef.current += 1
        reconnectTimerRef.current = window.setTimeout(() => {
          connectWebSocket(lastSeqRef.current)
        }, delay)
      }
    }

    fetchInitialData().then((initialMaxSeq) => {
      if (!unmounted) {
        connectWebSocket(initialMaxSeq)
      }
    })

    return () => {
      unmounted = true
      if (heartbeat) clearInterval(heartbeat)
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current)
      if (wicketTimerRef.current) clearTimeout(wicketTimerRef.current)
      if (wsRef.current) {
        wsRef.current.onclose = null
        wsRef.current.close()
      }
    }
  }, [fetchInitialData, saveCache, triggerWicketAlert, addToast, refreshMatch])

  const appendLocalChatMessage = useCallback((msg) => {
    setChatMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev
      return [...prev, msg].slice(-120)
    })
  }, [])

  return (
    <MatchContext.Provider
      value={{
        matchId: DEMO_ID,
        match,
        balls,
        chatMessages,
        loading,
        error,
        wsStatus,
        isOffline,
        isStale,
        lastUpdatedAt,
        wicketAlert,
        leaderboardVersion,
        lastSeq,
        refreshMatch,
        appendLocalChatMessage,
      }}
    >
      {children}
    </MatchContext.Provider>
  )
}

export function useMatch() {
  const ctx = useContext(MatchContext)
  if (!ctx) throw new Error('useMatch must be used within MatchProvider')
  return ctx
}

