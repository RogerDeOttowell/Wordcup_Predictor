import { useState, useEffect } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'
import { api } from '../api'
import { useAuth } from '../hooks/useAuth'

const GROUPS = [
  { name: 'A', teams: ['United States', 'Morocco', 'Scotland', 'Burkina Faso'] },
  { name: 'B', teams: ['Argentina', 'Australia', 'Denmark', 'New Zealand'] },
  { name: 'C', teams: ['Mexico', 'Ecuador', 'Venezuela', 'Honduras'] },
  { name: 'D', teams: ['France', 'Colombia', 'Paraguay', 'New Caledonia'] },
  { name: 'E', teams: ['Brazil', 'Netherlands', 'Palestine', 'Costa Rica'] },
  { name: 'F', teams: ['Spain', 'Croatia', 'Bolivia', 'El Salvador'] },
  { name: 'G', teams: ['Portugal', 'Egypt', 'Iran', 'Uruguay'] },
  { name: 'H', teams: ['Germany', 'Curacao', 'Ivory Coast', 'Japan'] },
  { name: 'I', teams: ['Italy', 'Norway', 'Ghana', 'Haiti'] },
  { name: 'J', teams: ['England', 'Peru', 'Albania', 'Tunisia'] },
  { name: 'K', teams: ['Belgium', 'South Korea', 'Cameroon', 'Guatemala'] },
  { name: 'L', teams: ['Chile', 'Canada', 'Switzerland', 'Qatar'] },
]

const MATCH_PAIRS = [[0, 1], [2, 3], [0, 2], [1, 3], [0, 3], [1, 2]]
const COLORS = ['#3b82f6', '#60a5fa', '#93c5fd', '#22c55e', '#eab308', '#f97316', '#ef4444', '#a855f7', '#ec4899', '#14b8a6', '#6366f1', '#84cc16']

export default function LiveUpdate() {
  const { isAdmin } = useAuth()
  const [status, setStatus] = useState<any>(null)
  const [results, setResults] = useState<any[]>([])
  const [standings, setStandings] = useState<any[]>([])
  const [activeGroup, setActiveGroup] = useState('A')
  const [predictResult, setPredictResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [successMsg, setSuccessMsg] = useState('')

  // 录入表单
  const [formGroup, setFormGroup] = useState('A')
  const [formMatch, setFormMatch] = useState(0)
  const [formHomeScore, setFormHomeScore] = useState(0)
  const [formAwayScore, setFormAwayScore] = useState(0)
  const [formDate, setFormDate] = useState('')

  // 日期切片
  const [selectedDate, setSelectedDate] = useState('')

  useEffect(() => { loadData() }, [selectedDate])

  async function loadData() {
    try {
      const d = selectedDate || undefined
      const [st, rs, sd] = await Promise.all([
        api.liveStatus(d), api.liveResults(d), api.liveStandings(d),
      ])
      setStatus(st.data)
      setResults(rs.data || [])
      setStandings(sd.data || [])
    } catch (e: any) { setError(e.message) }
  }

  async function handleSubmit() {
    setError('')
    setSuccessMsg('')
    const group = GROUPS.find(g => g.name === formGroup)
    if (!group) return
    const [i, j] = MATCH_PAIRS[formMatch]
    const homeTeam = group.teams[i]
    const awayTeam = group.teams[j]

    try {
      await api.liveSaveResult({
        group_name: formGroup,
        stage: 'Group',
        home_team: homeTeam,
        away_team: awayTeam,
        home_score: formHomeScore,
        away_score: formAwayScore,
        played_at: formDate,
      })
      setSuccessMsg(`已录入: ${homeTeam} ${formHomeScore}-${formAwayScore} ${awayTeam}${formDate ? ` (${formDate})` : ''}`)
      setFormHomeScore(0)
      setFormAwayScore(0)
      await loadData()
    } catch (e: any) { setError(e.message) }
  }

  async function handleDelete(id: string) {
    try {
      await api.liveDeleteResult(id)
      setSuccessMsg('已删除')
      await loadData()
    } catch (e: any) { setError(e.message) }
  }

  async function runPrediction() {
    setLoading(true)
    setError('')
    try {
      const res = await api.livePredict(5000, selectedDate || undefined)
      setPredictResult(res.data)
    } catch (e: any) { setError(e.message) }
    finally { setLoading(false) }
  }

  const currentGroup = GROUPS.find(g => g.name === formGroup)
  const currentStandings = standings.find(s => s.group === activeGroup)?.rankings || []
  const top12 = predictResult?.teams?.slice(0, 12) || []
  const chartData = top12.map((t: any) => ({ name: t.team, value: t.probability }))
  const completed = status?.completed_matches || 0
  const total = status?.total_group_matches || 72
  const progressPct = total > 0 ? Math.round(completed / total * 100) : 0

  return (
    <div className="page">
      <h2 className="page-title">赛中动态更新</h2>

      {/* 日期切片选择器 */}
      <div className="card">
        <div className="card-title">📅 时间切片</div>
        <p style={{ fontSize: 13, color: '#94a3b8', marginBottom: 8 }}>
          选择某一天，查看截止该日期的积分榜和预测结果。清空则显示全部数据。
        </p>
        <div className="toolbar" style={{ flexWrap: 'wrap' }}>
          <label>截止日期:</label>
          <input className="input" type="date" value={selectedDate}
            onChange={e => setSelectedDate(e.target.value)}
            min="2026-06-11" max="2026-07-19" />
          {selectedDate && (
            <>
              <button className="btn btn-sm" onClick={() => setSelectedDate('')}>清除</button>
              <span className="badge badge-blue" style={{ alignSelf: 'center' }}>
                查看截止 {selectedDate} 的数据
              </span>
            </>
          )}
        </div>
      </div>

      {error && <div className="error">{error}</div>}
      {successMsg && <div className="success" style={{ background: '#065f46', color: '#6ee7b7', padding: '8px 16px', borderRadius: 8, marginBottom: 12 }}>{successMsg}</div>}

      {/* 进度条 */}
      <div className="card">
        <div className="card-title">赛事进度</div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{ flex: 1, height: 8, background: '#1e293b', borderRadius: 4, overflow: 'hidden' }}>
            <div style={{ width: `${progressPct}%`, height: '100%', background: '#3b82f6', borderRadius: 4, transition: 'width 0.3s' }} />
          </div>
          <span style={{ fontSize: 14, color: '#94a3b8' }}>{completed}/{total} 场小组赛 ({progressPct}%)</span>
        </div>
        {status?.live_elo_updated && (
          <span className="badge badge-green" style={{ marginTop: 8 }}>Elo 已根据实际结果更新</span>
        )}
      </div>

      {/* 管理员: 录入结果 */}
      {isAdmin && (
        <div className="card">
          <div className="card-title">录入比赛结果</div>
          <div className="toolbar" style={{ flexWrap: 'wrap' }}>
            <label>小组:</label>
            <select className="select" value={formGroup} onChange={e => { setFormGroup(e.target.value); setFormMatch(0) }}>
              {GROUPS.map(g => <option key={g.name} value={g.name}>{g.name} 组</option>)}
            </select>
            <label>对阵:</label>
            <select className="select" value={formMatch} onChange={e => setFormMatch(Number(e.target.value))}>
              {MATCH_PAIRS.map(([i, j], idx) => (
                <option key={idx} value={idx}>
                  {currentGroup?.teams[i]} vs {currentGroup?.teams[j]}
                </option>
              ))}
            </select>
            <label>比分:</label>
            <input className="input" type="number" min={0} style={{ width: 50 }} value={formHomeScore}
              onChange={e => setFormHomeScore(Number(e.target.value))} />
            <span>-</span>
            <input className="input" type="number" min={0} style={{ width: 50 }} value={formAwayScore}
              onChange={e => setFormAwayScore(Number(e.target.value))} />
            <label>日期:</label>
            <input className="input" type="date" value={formDate}
              onChange={e => setFormDate(e.target.value)} />
            <button className="btn btn-primary" onClick={handleSubmit}>录入</button>
          </div>
        </div>
      )}

      {/* 小组积分表 */}
      <div className="card">
        <div className="card-title">小组积分榜</div>
        <div className="toolbar" style={{ flexWrap: 'wrap', gap: 6 }}>
          {GROUPS.map(g => (
            <button key={g.name}
              className={`btn btn-sm ${activeGroup === g.name ? 'btn-primary' : ''}`}
              onClick={() => setActiveGroup(g.name)}>
              {g.name}
            </button>
          ))}
        </div>
        <table className="table" style={{ marginTop: 12 }}>
          <thead>
            <tr>
              <th>#</th><th>球队</th><th>场</th><th>胜</th><th>平</th><th>负</th><th>进</th><th>失</th><th>净</th><th>分</th>
            </tr>
          </thead>
          <tbody>
            {currentStandings.map((r: any, idx: number) => (
              <tr key={r.team} style={idx < 2 ? { background: 'rgba(34,197,94,0.1)' } : idx === 2 ? { background: 'rgba(234,179,8,0.08)' } : {}}>
                <td>{idx + 1}</td>
                <td style={{ fontWeight: 600 }}>{r.team}</td>
                <td>{r.played}</td><td>{r.w}</td><td>{r.d}</td><td>{r.l}</td>
                <td>{r.gf}</td><td>{r.ga}</td>
                <td style={{ color: r.gd > 0 ? '#22c55e' : r.gd < 0 ? '#ef4444' : '#94a3b8' }}>
                  {r.gd > 0 ? '+' : ''}{r.gd}
                </td>
                <td style={{ fontWeight: 700 }}>{r.points}</td>
              </tr>
            ))}
            {currentStandings.length === 0 && (
              <tr><td colSpan={10} style={{ textAlign: 'center', color: '#64748b' }}>暂无比赛数据</td></tr>
            )}
          </tbody>
        </table>
        <div style={{ display: 'flex', gap: 16, marginTop: 8, fontSize: 12, color: '#64748b' }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ width: 12, height: 12, borderRadius: 2, background: 'rgba(34,197,94,0.15)', display: 'inline-block' }} /> 直接晋级
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ width: 12, height: 12, borderRadius: 2, background: 'rgba(234,179,8,0.12)', display: 'inline-block' }} /> 最佳第3竞争
          </span>
        </div>
      </div>

      {/* 条件预测 */}
      <div className="card">
        <div className="card-title">条件预测</div>
        <p style={{ fontSize: 13, color: '#94a3b8', marginBottom: 8 }}>
          已完赛的比赛使用实际结果，未打的比赛用蒙特卡洛模拟。Elo 评分根据实际结果实时更新。
        </p>
        <button className="btn btn-primary" onClick={runPrediction} disabled={loading}>
          {loading ? '预测中...' : '运行条件预测'}
        </button>
        {predictResult?.live_progress && (
          <div style={{ display: 'flex', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
            <span className="badge badge-blue">
              {predictResult.live_progress.completed_matches} 场实际结果
            </span>
            {predictResult.live_progress.elo_updated && (
              <span className="badge badge-green">Elo 已更新</span>
            )}
            <span className="badge" style={{ background: '#6366f1' }}>
              v{predictResult.algorithm_version}
            </span>
            {predictResult.live_progress.as_of_date && (
              <span className="badge" style={{ background: '#f59e0b', color: '#000' }}>
                截止 {predictResult.live_progress.as_of_date}
              </span>
            )}
          </div>
        )}
      </div>

      {loading && <div className="loading">正在运行条件预测，请稍候...</div>}

      {/* 预测结果图表 */}
      {predictResult && !loading && chartData.length > 0 && (
        <div className="grid grid-2">
          <div className="card">
            <div className="card-title">夺冠概率 Top 12</div>
            <ResponsiveContainer width="100%" height={380}>
              <BarChart data={chartData} layout="vertical" margin={{ left: 80, right: 20 }}>
                <XAxis type="number" domain={[0, 'auto']} tick={{ fill: '#94a3b8', fontSize: 12 }} />
                <YAxis type="category" dataKey="name" tick={{ fill: '#e2e8f0', fontSize: 13 }} width={75} />
                <Tooltip
                  contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8 }}
                  formatter={(v: any) => [`${Number(v).toFixed(2)}%`, '概率']}
                />
                <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                  {chartData.map((_: any, i: number) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="card">
            <div className="card-title">详细数据</div>
            <table className="table">
              <thead>
                <tr><th>#</th><th>球队</th><th>概率</th><th>决赛</th><th>四强</th></tr>
              </thead>
              <tbody>
                {predictResult.teams.slice(0, 16).map((t: any, i: number) => (
                  <tr key={t.team}>
                    <td>{i + 1}</td>
                    <td style={{ fontWeight: 600 }}>{t.team}</td>
                    <td>{t.probability.toFixed(2)}%</td>
                    <td>{t.finals}</td>
                    <td>{t.semifinals}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 已录入结果 */}
      {results.length > 0 && (
        <div className="card">
          <div className="card-title">已录入结果 ({results.length} 场)</div>
          <table className="table">
            <thead>
              <tr><th>组</th><th>阶段</th><th>主队</th><th>比分</th><th>客队</th><th>日期</th>{isAdmin && <th>操作</th>}</tr>
            </thead>
            <tbody>
              {results.map((r: any) => (
                <tr key={r.id}>
                  <td>{r.group_name || '-'}</td>
                  <td><span className="badge badge-blue">{r.stage}</span></td>
                  <td style={{ fontWeight: 600 }}>{r.home_team}</td>
                  <td style={{ fontWeight: 700, textAlign: 'center' }}>
                    {r.home_score} - {r.away_score}
                    {r.home_pen != null && r.away_pen != null && (
                      <span style={{ fontSize: 11, color: '#94a3b8' }}> (点球 {r.home_pen}-{r.away_pen})</span>
                    )}
                  </td>
                  <td style={{ fontWeight: 600 }}>{r.away_team}</td>
                  <td style={{ fontSize: 12, color: '#94a3b8' }}>{r.played_at || '-'}</td>
                  {isAdmin && (
                    <td>
                      <button className="btn btn-sm btn-danger" onClick={() => handleDelete(r.id)}>删除</button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
