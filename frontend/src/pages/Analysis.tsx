import { useState, useEffect } from 'react'
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, ResponsiveContainer, Tooltip } from 'recharts'
import { api } from '../api'

export default function Analysis() {
  const [ranking, setRanking] = useState<any[]>([])
  const [yearFilter, setYearFilter] = useState<number | ''>('')
  const [topN, setTopN] = useState(20)
  const [loading, setLoading] = useState(true)

  // Comparison
  const [teamA, setTeamA] = useState('')
  const [teamB, setTeamB] = useState('')
  const [compareResult, setCompareResult] = useState<any>(null)
  const [compareLoading, setCompareLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { loadRanking() }, [])

  async function loadRanking() {
    setLoading(true)
    try {
      const res = await api.teamRanking(yearFilter || undefined, 1, topN)
      setRanking(res.data || [])
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleCompare() {
    if (!teamA || !teamB) return
    setCompareLoading(true)
    setError('')
    try {
      const res = await api.teamCompare(teamA, teamB)
      setCompareResult(res.data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setCompareLoading(false)
    }
  }

  // Build radar chart data
  function getRadarData() {
    if (!compareResult) return []
    const a = compareResult.team_a.overall
    const b = compareResult.team_b.overall
    const maxGF = Math.max(a.avg_goals_for, b.avg_goals_for, 1)
    const maxGA = Math.max(a.avg_goals_against, b.avg_goals_against, 1)
    return [
      { metric: 'Win Rate', a: a.win_rate, b: b.win_rate, fullMark: 100 },
      { metric: 'Avg Goals', a: (a.avg_goals_for / maxGF) * 100, b: (b.avg_goals_for / maxGF) * 100, fullMark: 100 },
      { metric: 'Defense', a: ((1 - a.avg_goals_against / (maxGA + 1)) * 100), b: ((1 - b.avg_goals_against / (maxGA + 1)) * 100), fullMark: 100 },
      { metric: 'Total Wins', a: Math.min(a.wins / 30 * 100, 100), b: Math.min(b.wins / 30 * 100, 100), fullMark: 100 },
      { metric: 'Goal Diff', a: Math.min((a.goal_diff + 30) / 60 * 100, 100), b: Math.min((b.goal_diff + 30) / 60 * 100, 100), fullMark: 100 },
      { metric: 'Matches', a: Math.min(a.played / 40 * 100, 100), b: Math.min(b.played / 40 * 100, 100), fullMark: 100 },
    ]
  }

  return (
    <div className="page">
      <h2 className="page-title">球队分析</h2>

      {/* 筛选工具栏 */}
      <div className="toolbar">
        <label>年份:</label>
        <select className="select" value={yearFilter} onChange={e => setYearFilter(e.target.value ? Number(e.target.value) : '')}>
          <option value="">全部</option>
          {[2022, 2018, 2014, 2010, 2006, 2002, 1998, 1994, 1990].map(y => (
            <option key={y} value={y}>{y}</option>
          ))}
        </select>
        <label>显示:</label>
        <select className="select" value={topN} onChange={e => setTopN(Number(e.target.value))}>
          <option value={10}>Top 10</option>
          <option value={20}>Top 20</option>
          <option value={30}>Top 30</option>
          <option value={50}>Top 50</option>
        </select>
        <button className="btn btn-primary" onClick={loadRanking}>筛选</button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="grid grid-2">
        {/* 胜率排行榜 */}
        <div className="card">
          <div className="card-title">胜率排行榜 {yearFilter && `(${yearFilter})`}</div>
          {loading ? <div className="loading">加载中...</div> : (
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>球队</th>
                  <th>场次</th>
                  <th>胜</th>
                  <th>平</th>
                  <th>负</th>
                  <th>胜率</th>
                  <th>进/失</th>
                  <th>净胜球</th>
                </tr>
              </thead>
              <tbody>
                {ranking.map((t: any, i: number) => (
                  <tr key={t.team}>
                    <td style={{ fontWeight: 600, color: i < 3 ? '#eab308' : 'var(--text-dim)' }}>{i + 1}</td>
                    <td style={{ fontWeight: 500 }}>{t.team}</td>
                    <td>{t.played}</td>
                    <td style={{ color: 'var(--green)' }}>{t.wins}</td>
                    <td>{t.draws}</td>
                    <td style={{ color: 'var(--red)' }}>{t.losses}</td>
                    <td><span className="badge badge-green">{t.win_rate}%</span></td>
                    <td>{t.goals_for}/{t.goals_against}</td>
                    <td style={{ color: t.goal_diff > 0 ? 'var(--green)' : t.goal_diff < 0 ? 'var(--red)' : 'var(--text-dim)' }}>
                      {t.goal_diff > 0 ? '+' : ''}{t.goal_diff}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* 球队对比 */}
        <div className="card">
          <div className="card-title">球队对比分析</div>
          <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
            <input className="input" placeholder="球队A (如 Argentina)" value={teamA} onChange={e => setTeamA(e.target.value)} style={{ flex: 1 }} />
            <span style={{ color: 'var(--text-dim)', alignSelf: 'center' }}>vs</span>
            <input className="input" placeholder="球队B (如 France)" value={teamB} onChange={e => setTeamB(e.target.value)} style={{ flex: 1 }} />
            <button className="btn btn-primary" onClick={handleCompare} disabled={compareLoading || !teamA || !teamB}>
              {compareLoading ? '...' : '对比'}
            </button>
          </div>

          {compareResult && (
            <>
              {/* Radar chart */}
              <ResponsiveContainer width="100%" height={280}>
                <RadarChart data={getRadarData()}>
                  <PolarGrid stroke="#2a2e3a" />
                  <PolarAngleAxis dataKey="metric" tick={{ fill: '#8b91a5', fontSize: 12 }} />
                  <PolarRadiusAxis tick={false} axisLine={false} domain={[0, 100]} />
                  <Radar name={compareResult.team_a.name} dataKey="a" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.3} />
                  <Radar name={compareResult.team_b.name} dataKey="b" stroke="#ef4444" fill="#ef4444" fillOpacity={0.3} />
                  <Tooltip contentStyle={{ background: '#1a1d27', border: '1px solid #2a2e3a', borderRadius: 8 }} />
                </RadarChart>
              </ResponsiveContainer>

              {/* Stats comparison table */}
              <table>
                <thead>
                  <tr>
                    <th>指标</th>
                    <th style={{ color: '#3b82f6' }}>{compareResult.team_a.name}</th>
                    <th style={{ color: '#ef4444' }}>{compareResult.team_b.name}</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    ['场次', compareResult.team_a.overall.played, compareResult.team_b.overall.played],
                    ['胜率', `${compareResult.team_a.overall.win_rate}%`, `${compareResult.team_b.overall.win_rate}%`],
                    ['进球/失球', `${compareResult.team_a.overall.goals_for}/${compareResult.team_a.overall.goals_against}`, `${compareResult.team_b.overall.goals_for}/${compareResult.team_b.overall.goals_against}`],
                    ['净胜球', compareResult.team_a.overall.goal_diff, compareResult.team_b.overall.goal_diff],
                    ['场均进球', compareResult.team_a.overall.avg_goals_for, compareResult.team_b.overall.avg_goals_for],
                  ].map(([label, a, b], i) => (
                    <tr key={i}>
                      <td style={{ color: 'var(--text-dim)' }}>{label}</td>
                      <td style={{ fontWeight: 500 }}>{a}</td>
                      <td style={{ fontWeight: 500 }}>{b}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {/* Head to head */}
              {compareResult.head_to_head.matches > 0 && (
                <div style={{ marginTop: 16 }}>
                  <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>历史交锋 ({compareResult.head_to_head.matches} 场)</div>
                  <div style={{ display: 'flex', gap: 12, fontSize: 13 }}>
                    <span className="badge badge-blue">{compareResult.team_a.name}: {compareResult.head_to_head[`${compareResult.team_a.name}_wins`]} 胜</span>
                    <span className="badge badge-yellow">平局: {compareResult.head_to_head.draws}</span>
                    <span className="badge badge-red">{compareResult.team_b.name}: {compareResult.head_to_head[`${compareResult.team_b.name}_wins`]} 胜</span>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
