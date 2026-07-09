import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { api } from '../api'

const COLORS = ['#3b82f6', '#60a5fa', '#93c5fd', '#22c55e', '#eab308', '#f97316', '#ef4444', '#a855f7', '#ec4899', '#14b8a6']

export default function Dashboard() {
  const [stats, setStats] = useState<any>(null)
  const [topTeams, setTopTeams] = useState<any[]>([])
  const [ranking, setRanking] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    loadData()
  }, [])

  async function loadData() {
    setLoading(true)
    setError('')
    try {
      const [collectorRes, topRes, rankRes] = await Promise.all([
        api.collectorStatus(),
        api.topN(10, 5000),
        api.teamRanking(undefined, 3, 15),
      ])
      setStats(collectorRes.database_stats)
      setTopTeams(topRes.data?.ranking || [])
      setRanking(rankRes.data || [])
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) return <div className="page"><div className="loading">加载中...</div></div>
  if (error) return <div className="page"><div className="error">{error}</div></div>

  const chartData = topTeams.map((t: any) => ({
    name: t.team,
    probability: t.probability,
  }))

  return (
    <div className="page">
      <h2 className="page-title">总览面板</h2>

      {/* 数据统计卡片 */}
      <div className="grid grid-4" style={{ marginBottom: 24 }}>
        <div className="stat-box">
          <div className="stat-value">{stats?.historical_matches || 0}</div>
          <div className="stat-label">历史比赛</div>
        </div>
        <div className="stat-box">
          <div className="stat-value">{stats?.teams || 0}</div>
          <div className="stat-label">球队数量</div>
        </div>
        <div className="stat-box">
          <div className="stat-value">{stats?.players || 0}</div>
          <div className="stat-label">球员数据</div>
        </div>
        <div className="stat-box">
          <div className="stat-value">{stats?.world_cup_editions || 0}</div>
          <div className="stat-label">世界杯届数</div>
        </div>
      </div>

      <div className="grid grid-2">
        {/* 夺冠概率 Top 10 */}
        <div className="card">
          <div className="card-title">🏆 夺冠概率 Top 10 (蒙特卡洛模拟)</div>
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={chartData} layout="vertical" margin={{ left: 80, right: 20 }}>
              <XAxis type="number" tick={{ fill: '#8b91a5', fontSize: 12 }} unit="%" />
              <YAxis type="category" dataKey="name" tick={{ fill: '#e4e7ef', fontSize: 13 }} width={75} />
              <Tooltip
                contentStyle={{ background: '#1a1d27', border: '1px solid #2a2e3a', borderRadius: 8 }}
                labelStyle={{ color: '#e4e7ef' }}
                formatter={(v: any) => [`${Number(v).toFixed(2)}%`, '夺冠概率']}
              />
              <Bar dataKey="probability" radius={[0, 4, 4, 0]}>
                {chartData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* 历史胜率排行 */}
        <div className="card">
          <div className="card-title">⚽ 历史胜率 Top 15</div>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>球队</th>
                <th>场次</th>
                <th>胜率</th>
                <th>场均进球</th>
                <th>净胜球</th>
              </tr>
            </thead>
            <tbody>
              {ranking.map((t: any, i: number) => (
                <tr key={t.team}>
                  <td style={{ color: i < 3 ? '#eab308' : 'var(--text-dim)', fontWeight: 600 }}>{i + 1}</td>
                  <td style={{ fontWeight: 500 }}>{t.team}</td>
                  <td>{t.played}</td>
                  <td>
                    <span className="badge badge-green">{t.win_rate}%</span>
                  </td>
                  <td>{t.avg_goals_for}</td>
                  <td style={{ color: t.goal_diff > 0 ? 'var(--green)' : t.goal_diff < 0 ? 'var(--red)' : 'var(--text-dim)' }}>
                    {t.goal_diff > 0 ? '+' : ''}{t.goal_diff}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
