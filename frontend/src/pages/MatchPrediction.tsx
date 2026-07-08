import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'
import { api } from '../api'

const COLORS = ['#3b82f6', '#60a5fa', '#93c5fd', '#22c55e', '#eab308']

export default function MatchPrediction() {
  const [teamA, setTeamA] = useState('')
  const [teamB, setTeamB] = useState('')
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function predict() {
    if (!teamA.trim() || !teamB.trim()) {
      setError('请输入两支球队名称')
      return
    }
    if (teamA.trim().toLowerCase() === teamB.trim().toLowerCase()) {
      setError('两支球队不能相同')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await api.matchPredict(teamA.trim(), teamB.trim())
      setResult(res.data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const winProbData = result ? [
    { name: result.team_a.name, value: result.win_prob.team_a, color: '#3b82f6' },
    { name: '平局', value: result.win_prob.draw, color: '#94a3b8' },
    { name: result.team_b.name, value: result.win_prob.team_b, color: '#ef4444' },
  ] : []

  const scoreData = result?.top_scorelines?.map((s: any) => ({
    score: s.score,
    prob: s.probability,
  })) || []

  return (
    <div className="page">
      <h2 className="page-title">比分预测</h2>

      <div className="card">
        <div className="card-title">选择对阵双方</div>
        <div className="predict-form">
          <div className="predict-inputs">
            <input
              className="input"
              placeholder="主队名称 (如 Brazil)"
              value={teamA}
              onChange={e => setTeamA(e.target.value)}
            />
            <span className="predict-vs">VS</span>
            <input
              className="input"
              placeholder="客队名称 (如 Argentina)"
              value={teamB}
              onChange={e => setTeamB(e.target.value)}
            />
          </div>
          <button className="btn btn-primary" onClick={predict} disabled={loading}>
            {loading ? '预测中...' : '开始预测'}
          </button>
          <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 8 }}>
            输入球队英文名，如: Brazil, Argentina, France, Germany, Spain
          </p>
        </div>
      </div>

      {error && <div className="error">{error}</div>}
      {loading && <div className="loading">正在运行比分预测模拟...</div>}

      {result && !loading && (
        <>
          {/* 核心预测比分 */}
          <div className="card predict-score-card">
            <div className="predict-score-header">
              <div className="predict-team-side">
                <div className="predict-team-name">{result.team_a.name}</div>
                <div className="predict-elo">Elo {result.team_a.elo}</div>
              </div>
              <div className="predict-score-center">
                <div className="predict-big-score">{result.predicted_score}</div>
                <div className="predict-label">预测比分</div>
              </div>
              <div className="predict-team-side">
                <div className="predict-team-name">{result.team_b.name}</div>
                <div className="predict-elo">Elo {result.team_b.elo}</div>
              </div>
            </div>
          </div>

          {/* 胜负概率 */}
          <div className="grid grid-2">
            <div className="card">
              <div className="card-title">胜负概率</div>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={winProbData} layout="vertical" margin={{ left: 80, right: 20 }}>
                  <XAxis type="number" tick={{ fill: '#8b91a5', fontSize: 12 }} unit="%" domain={[0, 100]} />
                  <YAxis type="category" dataKey="name" tick={{ fill: '#e4e7ef', fontSize: 13 }} width={75} />
                  <Tooltip
                    contentStyle={{ background: '#1a1d27', border: '1px solid #2a2e3a', borderRadius: 8 }}
                    formatter={(v: any) => [`${v}%`, '概率']}
                  />
                  <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                    {winProbData.map((d, i) => (
                      <Cell key={i} fill={d.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
              <div className="win-prob-detail">
                <span className="wpd-item wpd-a">{result.team_a.name} 胜 {result.win_prob.team_a}%</span>
                <span className="wpd-item wpd-d">平局 {result.win_prob.draw}%</span>
                <span className="wpd-item wpd-b">{result.team_b.name} 胜 {result.win_prob.team_b}%</span>
              </div>
            </div>

            {/* 期望进球 */}
            <div className="card">
              <div className="card-title">期望进球数</div>
              <div className="expected-goals">
                <div className="eg-side">
                  <div className="eg-team">{result.team_a.name}</div>
                  <div className="eg-value">{result.expected_goals.team_a}</div>
                  <div className="eg-label">期望进球</div>
                </div>
                <div className="eg-divider" />
                <div className="eg-side">
                  <div className="eg-team">{result.team_b.name}</div>
                  <div className="eg-value">{result.expected_goals.team_b}</div>
                  <div className="eg-label">期望进球</div>
                </div>
              </div>
              <div style={{ marginTop: 24 }}>
                <div className="card-title" style={{ fontSize: 14, marginBottom: 8 }}>最可能比分 Top 5</div>
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={scoreData}>
                    <XAxis dataKey="score" tick={{ fill: '#8b91a5', fontSize: 12 }} />
                    <YAxis tick={{ fill: '#8b91a5', fontSize: 12 }} unit="%" />
                    <Tooltip
                      contentStyle={{ background: '#1a1d27', border: '1px solid #2a2e3a', borderRadius: 8 }}
                      formatter={(v: any) => [`${v}%`, '概率']}
                    />
                    <Bar dataKey="prob" radius={[4, 4, 0, 0]}>
                      {scoreData.map((_d: any, i: number) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* 模型参数 */}
          <div className="card">
            <div className="card-title">模型参数</div>
            <div className="grid grid-3">
              <div className="stat-box">
                <div className="stat-value">{result.n_simulations.toLocaleString()}</div>
                <div className="stat-label">模拟次数</div>
              </div>
              <div className="stat-box">
                <div className="stat-value">{result.team_a.elo} / {result.team_b.elo}</div>
                <div className="stat-label">Elo 评分</div>
              </div>
              <div className="stat-box">
                <div className="stat-value">
                  {result.top_scorelines?.[0]?.score || '-'}
                </div>
                <div className="stat-label">最可能比分 ({result.top_scorelines?.[0]?.probability}%)</div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
