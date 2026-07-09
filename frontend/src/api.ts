const BASE = import.meta.env.DEV ? '/api' : ''
const STORAGE_KEY = 'wc_admin_api_key'

function getAuthHeaders(): HeadersInit {
  const apiKey = localStorage.getItem(STORAGE_KEY)
  return apiKey ? { 'X-API-Key': apiKey } : {}
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers = { ...getAuthHeaders(), ...options?.headers }
  const res = await fetch(`${BASE}${path}`, { ...options, headers })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

export const api = {
  // 系统
  health: () => request<any>('/health'),

  // 数据采集
  collectorStatus: () => request<any>('/collector/status'),
  runAll: () => request<any>('/collector/run-all', { method: 'POST' }),
  runCollector: (name: string) => request<any>(`/collector/run/${name}`, { method: 'POST' }),

  // 调度器
  schedulerStatus: () => request<any>('/collector/scheduler/status'),
  schedulerStart: (interval = 300) => request<any>(`/collector/scheduler/start?interval=${interval}`, { method: 'POST' }),
  schedulerStop: () => request<any>('/collector/scheduler/stop', { method: 'POST' }),
  schedulerRefresh: () => request<any>('/collector/scheduler/refresh-now', { method: 'POST' }),

  // 分析
  teamStats: (year?: number, minMatches = 1, top?: number) => {
    const params = new URLSearchParams()
    if (year) params.set('year', String(year))
    params.set('min_matches', String(minMatches))
    if (top) params.set('top', String(top))
    return request<any>(`/analysis/team-stats?${params}`)
  },
  teamRanking: (year?: number, minMatches = 3, top = 20) => {
    const params = new URLSearchParams()
    if (year) params.set('year', String(year))
    params.set('min_matches', String(minMatches))
    params.set('top', String(top))
    return request<any>(`/analysis/team-stats/ranking?${params}`)
  },
  teamDetail: (team: string) => request<any>(`/analysis/team-stats/${encodeURIComponent(team)}`),
  teamCompare: (a: string, b: string) =>
    request<any>(`/analysis/team-stats/comparison?team_a=${encodeURIComponent(a)}&team_b=${encodeURIComponent(b)}`),

  // 预测
  predictionStatus: () => request<any>('/prediction/status'),
  simulate: (n = 10000) => request<any>(`/prediction/simulate?n=${n}`, { method: 'POST' }),
  topN: (n = 10, sims = 10000) => request<any>(`/prediction/top/${n}?n_simulations=${sims}`),
  teamProb: (team: string, n = 5000) =>
    request<any>(`/prediction/probability/${encodeURIComponent(team)}?n=${n}`),
  backtest: (years?: string, n = 2000) => {
    const params = new URLSearchParams()
    if (years) params.set('years', years)
    params.set('n_simulations', String(n))
    return request<any>(`/prediction/backtest?${params}`, { method: 'POST' })
  },

  // 赛程
  groups: () => request<any>('/groups/'),
  bracket: () => request<any>('/prediction/bracket'),
  matchPredict: (teamA: string, teamB: string, n = 5000) =>
    request<any>(`/prediction/match-predict/${encodeURIComponent(teamA)}/${encodeURIComponent(teamB)}?n=${n}`),

  // AI 对话
  chatSend: (message: string, history?: { role: string; content: string }[]) =>
    request<any>('/chat/send', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history }),
    }),
  chatStatus: () => request<any>('/chat/status'),
  chatSuggestions: () => request<any>('/chat/suggestions'),

  // 赛中动态更新
  liveResults: (date?: string) => request<any>(`/live/results${date ? `?date=${date}` : ''}`),
  liveSaveResult: (data: {
    group_name: string; stage: string; home_team: string; away_team: string;
    home_score: number; away_score: number; home_pen?: number; away_pen?: number;
    match_number?: number; played_at?: string;
  }) => request<any>('/live/result', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }),
  liveDeleteResult: (id: string) => request<any>(`/live/result/${id}`, { method: 'DELETE' }),
  liveStandings: (date?: string) => request<any>(`/live/standings${date ? `?date=${date}` : ''}`),
  liveStatus: (date?: string) => request<any>(`/live/status${date ? `?date=${date}` : ''}`),
  livePredict: (n = 5000, date?: string) => request<any>(`/live/predict?n=${n}${date ? `&date=${date}` : ''}`, { method: 'POST' }),
}
