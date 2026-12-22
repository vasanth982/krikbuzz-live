import axios from 'axios'

const DEFAULT_PROD_API_BASE = 'https://krikbuzz-live-api-tx2m.onrender.com'
const DEFAULT_PROD_WS_BASE = 'wss://krikbuzz-live-api-tx2m.onrender.com'

const RAW_API_BASE =
  import.meta.env.VITE_API_BASE_URL || (import.meta.env.PROD ? DEFAULT_PROD_API_BASE : '')
export const API_BASE_URL = RAW_API_BASE.replace(/\/+$/, '')

export function buildWsUrl(matchId = 'demo', since = 0) {
  const configured = (
    import.meta.env.VITE_WS_BASE_URL || (import.meta.env.PROD ? DEFAULT_PROD_WS_BASE : '')
  ).replace(/\/+$/, '')
  if (configured) {
    return `${configured}/ws?matchId=${encodeURIComponent(matchId)}&since=${encodeURIComponent(since)}`
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws?matchId=${encodeURIComponent(matchId)}&since=${encodeURIComponent(since)}`
}

const api = axios.create({
  baseURL: API_BASE_URL || '',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('krikbuzz_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export default api

