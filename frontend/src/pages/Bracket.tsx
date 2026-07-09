import { useState, useEffect } from 'react'
import { api } from '../api'

const GROUP_COLORS = [
  '#3b82f6', '#60a5fa', '#22c55e', '#14b8a6', '#eab308', '#f97316',
  '#ef4444', '#a855f7', '#ec4899', '#6366f1', '#84cc16', '#f59e0b',
]

export default function Bracket() {
  const [bracket, setBracket] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState<'groups' | 'knockout'>('groups')

  useEffect(() => {
    loadBracket()
  }, [])

  async function loadBracket() {
    setLoading(true)
    setError('')
    try {
      const res = await api.bracket()
      setBracket(res.data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) return <div className="page"><div className="loading">加载对阵图数据...</div></div>
  if (error) return <div className="page"><div className="error">{error}</div></div>

  const groups = bracket?.groups || []
  const knockout = bracket?.knockout || {}

  return (
    <div className="page">
      <h2 className="page-title">赛程对阵图</h2>

      <div className="card" style={{ marginBottom: 16 }}>
        <p style={{ color: 'var(--text-dim)', fontSize: 14, margin: 0 }}>
          {bracket?.format || '2026 世界杯赛制'}
        </p>
      </div>

      <div className="toolbar">
        <button className={`btn ${activeTab === 'groups' ? 'btn-primary' : ''}`} onClick={() => setActiveTab('groups')}>
          小组赛对阵
        </button>
        <button className={`btn ${activeTab === 'knockout' ? 'btn-primary' : ''}`} onClick={() => setActiveTab('knockout')}>
          淘汰赛晋级树
        </button>
      </div>

      {activeTab === 'groups' && (
        <div className="groups-grid">
          {groups.map((g: any, idx: number) => {
            const teams: string[] = Array.isArray(g.teams) ? g.teams : JSON.parse(g.teams || '[]')
            const matches: any[] = Array.isArray(g.matches) ? g.matches : JSON.parse(g.matches || '[]')
            const rounds = [1, 2, 3]
            return (
              <div key={g.group_name} className="group-card" style={{ borderColor: GROUP_COLORS[idx % 12] }}>
                <div className="group-header" style={{ background: GROUP_COLORS[idx % 12] }}>
                  {g.group_name} 组
                </div>
                <div className="group-teams">
                  {teams.map((t: string) => (
                    <span key={t} className="group-team">{t}</span>
                  ))}
                </div>
                <div className="group-matches">
                  {rounds.map(r => (
                    <div key={r} className="group-round">
                      <div className="round-label">第 {r} 轮</div>
                      {matches.filter((m: any) => m.round === r).map((m: any) => (
                        <div key={m.match_number} className="match-row">
                          <span className="match-team">{m.team_a}</span>
                          <span className="match-vs">vs</span>
                          <span className="match-team">{m.team_b}</span>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      )}

      {activeTab === 'knockout' && (
        <div className="knockout-container">
          {/* 32 强 */}
          <div className="knockout-round">
            <h3 className="knockout-title">32 强 (1/16 决赛)</h3>
            <div className="knockout-matches">
              {knockout.round_of_32?.map((m: any) => (
                <div key={m.slot} className="knockout-match">
                  <div className="km-team">{m.label.split(' vs ')[0]}</div>
                  <div className="km-vs">vs</div>
                  <div className="km-team">{m.label.split(' vs ')[1]}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="knockout-divider" />

          {/* 16 强 */}
          <div className="knockout-round">
            <h3 className="knockout-title">16 强 (1/8 决赛)</h3>
            <div className="knockout-matches">
              {knockout.round_of_16?.map((m: any) => (
                <div key={m.slot} className="knockout-match">
                  <div className="km-team">{m.label.split(' vs ')[0]}</div>
                  <div className="km-vs">vs</div>
                  <div className="km-team">{m.label.split(' vs ')[1]}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="knockout-divider" />

          {/* 1/4 决赛 */}
          <div className="knockout-round">
            <h3 className="knockout-title">1/4 决赛</h3>
            <div className="knockout-matches">
              {knockout.quarter_finals?.map((m: any) => (
                <div key={m.slot} className="knockout-match">
                  <div className="km-team">{m.label.split(' vs ')[0]}</div>
                  <div className="km-vs">vs</div>
                  <div className="km-team">{m.label.split(' vs ')[1]}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="knockout-divider" />

          {/* 半决赛 */}
          <div className="knockout-round">
            <h3 className="knockout-title">半决赛</h3>
            <div className="knockout-matches">
              {knockout.semi_finals?.map((m: any) => (
                <div key={m.slot} className="knockout-match">
                  <div className="km-team">{m.label.split(' vs ')[0]}</div>
                  <div className="km-vs">vs</div>
                  <div className="km-team">{m.label.split(' vs ')[1]}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="knockout-divider" />

          {/* 决赛 */}
          <div className="knockout-round">
            <h3 className="knockout-title knockout-final-title">决赛</h3>
            <div className="knockout-matches">
              <div className="knockout-match knockout-final">
                <div className="km-team">{knockout.final?.label?.split(' vs ')[0]}</div>
                <div className="km-vs">vs</div>
                <div className="km-team">{knockout.final?.label?.split(' vs ')[1]}</div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
