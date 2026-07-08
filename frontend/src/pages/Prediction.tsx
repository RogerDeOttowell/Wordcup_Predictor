import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
  PieChart, Pie, Legend,
} from 'recharts'
import { api } from '../api'

const COLORS = ['#3b82f6', '#60a5fa', '#93c5fd', '#22c55e', '#eab308', '#f97316', '#ef4444', '#a855f7', '#ec4899', '#14b8a6', '#6366f1', '#84cc16']

export default function Prediction() {
  const [simResult, setSimResult] = useState<any>(null)
  const [backtest, setBacktest] = useState<any>(null)
  const [nSims, setNSims] = useState(5000)
  const [loading, setLoading] = useState(false)
  const [loadingBT, setLoadingBT] = useState(false)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState<'sim' | 'backtest'>('sim')

  async function runSimulation() {
    setLoading(true)
    setError('')
    try {
      const res = await api.simulate(nSims)
      setSimResult(res.data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function runBacktest() {
    setLoadingBT(true)
    setError('')
    try {
      const res = await api.backtest('2022,2018,2014,2010,2006', 3000)
      setBacktest(res.data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoadingBT(false)
    }
  }

  const topChartData = simResult?.teams?.slice(0, 12).map((t: any) => ({
    name: t.team,
    value: t.probability,
    finals: t.finals,
    sf: t.semifinals,
  })) || []

  const top5 = simResult?.teams?.slice(0, 5) || []
  const restProb = simResult?.teams?.slice(5).reduce((s: number, t: any) => s + t.probability, 0) || 0

  const pieData = [
    ...top5.map((t: any) => ({ name: t.team, value: t.probability })),
    ...(restProb > 0 ? [{ name: 'Others', value: Math.round(restProb * 100) / 100 }] : []),
  ]

  return (
    <div className="page">
      <h2 className="page-title">冠军预测</h2>

      {/* Tab 切换 */}
      <div className="toolbar">
        <button className={`btn ${activeTab === 'sim' ? 'btn-primary' : ''}`} onClick={() => setActiveTab('sim')}>
          蒙特卡洛模拟
        </button>
        <button className={`btn ${activeTab === 'backtest' ? 'btn-primary' : ''}`} onClick={() => setActiveTab('backtest')}>
          回测验证
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      {/* ========== 模拟 Tab ========== */}
      {activeTab === 'sim' && (
        <>
          <div className="card">
            <div className="card-title">模拟参数</div>
            <div className="toolbar">
              <label>模拟次数:</label>
              <select className="select" value={nSims} onChange={e => setNSims(Number(e.target.value))}>
                <option value={1000}>1,000</option>
                <option value={5000}>5,000</option>
                <option value={10000}>10,000</option>
                <option value={20000}>20,000</option>
              </select>
              <button className="btn btn-primary" onClick={runSimulation} disabled={loading}>
                {loading ? '模拟中...' : '运行模拟'}
              </button>
              {simResult && (
                <span style={{ color: 'var(--text-dim)', fontSize: 13 }}>
                  v{simResult.algorithm_version} | {simResult.teams_count} 队参与 | {simResult.total_simulations.toLocaleString()} 次模拟
                </span>
              )}
            </div>
            {simResult?.features && (
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
                {simResult.features.map((f: string, i: number) => (
                  <span key={i} className="badge badge-blue">{f}</span>
                ))}
              </div>
            )}
          </div>

          {loading && <div className="loading">正在运行蒙特卡洛模拟，请稍候...</div>}

          {simResult && !loading && (
            <div className="grid grid-2">
              {/* 概率分布饼图 */}
              <div className="card">
                <div className="card-title">夺冠概率分布</div>
                <ResponsiveContainer width="100%" height={350}>
                  <PieChart>
                    <Pie
                      data={pieData}
                      cx="50%"
                      cy="50%"
                      outerRadius={130}
                      innerRadius={60}
                      dataKey="value"
                      label={({ name, value }) => `${name} ${value}%`}
                      labelLine={{ stroke: '#8b91a5' }}
                    >
                      {pieData.map((_, i) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ background: '#1a1d27', border: '1px solid #2a2e3a', borderRadius: 8 }}
                      formatter={(v: any) => [`${v}%`, '概率']}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              {/* 柱状图 Top 12 */}
              <div className="card">
                <div className="card-title">Top 12 夺冠概率</div>
                <ResponsiveContainer width="100%" height={350}>
                  <BarChart data={topChartData} layout="vertical" margin={{ left: 80, right: 20 }}>
                    <XAxis type="number" tick={{ fill: '#8b91a5', fontSize: 12 }} unit="%" />
                    <YAxis type="category" dataKey="name" tick={{ fill: '#e4e7ef', fontSize: 12 }} width={75} />
                    <Tooltip
                      contentStyle={{ background: '#1a1d27', border: '1px solid #2a2e3a', borderRadius: 8 }}
                      labelStyle={{ color: '#e4e7ef' }}
                      formatter={(v: any, name: any) => {
                        if (name === 'value') return [`${Number(v).toFixed(2)}%`, '夺冠概率']
                        return [v, name]
                      }}
                    />
                    <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                      {topChartData.map((_d: any, i: number) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* 完整排名表 */}
              <div className="card" style={{ gridColumn: '1 / -1' }}>
                <div className="card-title">完整模拟结果 ({simResult.teams_count} 支球队)</div>
                <table>
                  <thead>
                    <tr>
                      <th>排名</th>
                      <th>球队</th>
                      <th>夺冠概率</th>
                      <th>夺冠次数</th>
                      <th>进决赛</th>
                      <th>进四强</th>
                      <th>概率条</th>
                    </tr>
                  </thead>
                  <tbody>
                    {simResult.teams.map((t: any, i: number) => (
                      <tr key={t.team}>
                        <td style={{ fontWeight: 600, color: i < 3 ? '#eab308' : 'var(--text-dim)' }}>{i + 1}</td>
                        <td style={{ fontWeight: 500 }}>{t.team}</td>
                        <td><span className="badge badge-green">{t.probability}%</span></td>
                        <td>{t.championships}</td>
                        <td>{t.finals}</td>
                        <td>{t.semifinals}</td>
                        <td style={{ width: 200 }}>
                          <div className="progress-bar">
                            <div className="progress-fill" style={{ width: `${Math.min(t.probability * 4, 100)}%` }} />
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {/* ========== 回测 Tab ========== */}
      {activeTab === 'backtest' && (
        <>
          <div className="card">
            <div className="card-title">回测验证</div>
            <p style={{ color: 'var(--text-dim)', marginBottom: 16, fontSize: 14 }}>
              用历届世界杯数据验证预测算法准确度：对每届世界杯仅使用该年之前的数据建模，预测冠军并对比实际结果。
            </p>
            <button className="btn btn-primary" onClick={runBacktest} disabled={loadingBT}>
              {loadingBT ? '回测中...' : '运行回测 (2006-2022)'}
            </button>
          </div>

          {loadingBT && <div className="loading">正在运行回测验证...</div>}

          {backtest && !loadingBT && (
            <>
              <div className="grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)', marginBottom: 20 }}>
                <div className="stat-box">
                  <div className="stat-value">{backtest.hits}/{backtest.years_tested}</div>
                  <div className="stat-label">精确命中冠军</div>
                </div>
                <div className="stat-box">
                  <div className="stat-value">{backtest.top3_hits}/{backtest.years_tested}</div>
                  <div className="stat-label">Top-3 命中</div>
                </div>
                <div className="stat-box">
                  <div className="stat-value">{backtest.top5_hits}/{backtest.years_tested}</div>
                  <div className="stat-label">Top-5 命中</div>
                </div>
                <div className="stat-box">
                  <div className="stat-value">#{backtest.avg_actual_champion_rank}</div>
                  <div className="stat-label">实际冠军平均排名</div>
                </div>
              </div>

              <div className="card">
                <div className="card-title">各届详情</div>
                <table>
                  <thead>
                    <tr>
                      <th>年份</th>
                      <th>实际冠军</th>
                      <th>预测冠军</th>
                      <th>预测概率</th>
                      <th>实际冠军概率</th>
                      <th>实际冠军排名</th>
                      <th>评估</th>
                    </tr>
                  </thead>
                  <tbody>
                    {backtest.details.map((d: any) => (
                      <tr key={d.year}>
                        <td style={{ fontWeight: 600 }}>{d.year}</td>
                        <td>{d.actual_champion}</td>
                        <td>{d.predicted_champion}</td>
                        <td>{d.predicted_probability}%</td>
                        <td>{d.actual_champion_probability}%</td>
                        <td>#{d.actual_champion_rank > 0 ? d.actual_champion_rank : '-'}</td>
                        <td>
                          {d.hit ? (
                            <span className="badge badge-green">✓ 精确命中</span>
                          ) : d.top3_hit ? (
                            <span className="badge badge-blue">◇ Top-3</span>
                          ) : d.top5_hit ? (
                            <span className="badge" style={{ background: '#a855f7' }}>◇ Top-5</span>
                          ) : d.actual_champion_rank ? (
                            <span className="badge badge-red">✗ 未命中</span>
                          ) : (
                            <span className="badge" style={{ background: '#6b7280' }}>数据不足</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {backtest.note && (
                  <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 12 }}>{backtest.note}</p>
                )}
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}
