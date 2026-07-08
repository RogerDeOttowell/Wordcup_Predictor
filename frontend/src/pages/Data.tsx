import { useState, useEffect } from 'react'
import { api } from '../api'
import { useAuth } from '../hooks/useAuth'

export default function Data() {
  const { isAdmin } = useAuth()
  const [collectorStatus, setCollectorStatus] = useState<any>(null)
  const [schedulerStatus, setSchedulerStatus] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState('')
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [interval, setInterval_] = useState(300)

  useEffect(() => { loadAll() }, [])

  async function loadAll() {
    setLoading(true)
    try {
      const [cs, ss] = await Promise.all([api.collectorStatus(), api.schedulerStatus()])
      setCollectorStatus(cs)
      setSchedulerStatus(ss.data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function runAllCollectors() {
    setActionLoading('runAll')
    setMsg('')
    try {
      const res = await api.runAll()
      setMsg(`采集完成: ${Object.entries(res.summary).map(([k, v]: [string, any]) => `${k}=${v.count}`).join(', ')}`)
      await loadAll()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setActionLoading('')
    }
  }

  async function runOne(name: string) {
    setActionLoading(name)
    setMsg('')
    try {
      const res = await api.runCollector(name)
      setMsg(`${name}: ${res.success ? '成功' : '失败'} - ${res.count || 0} 条`)
      await loadAll()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setActionLoading('')
    }
  }

  async function startScheduler() {
    setActionLoading('startScheduler')
    try {
      const res = await api.schedulerStart(interval)
      setMsg(res.message)
      await refreshScheduler()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setActionLoading('')
    }
  }

  async function stopScheduler() {
    setActionLoading('stopScheduler')
    try {
      const res = await api.schedulerStop()
      setMsg(res.message)
      await refreshScheduler()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setActionLoading('')
    }
  }

  async function refreshNow() {
    setActionLoading('refreshNow')
    try {
      await api.schedulerRefresh()
      setMsg('手动刷新完成')
      await loadAll()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setActionLoading('')
    }
  }

  async function refreshScheduler() {
    try {
      const res = await api.schedulerStatus()
      setSchedulerStatus(res.data)
    } catch { /* ignore */ }
  }

  if (loading) return <div className="page"><div className="loading">加载中...</div></div>

  const dbStats = collectorStatus?.database_stats || {}
  const collectors = collectorStatus?.available_collectors || []

  return (
    <div className="page">
      <h2 className="page-title">数据管理</h2>

      {error && <div className="error">{error}</div>}
      {msg && <div className="card" style={{ borderColor: 'var(--green)', background: 'rgba(34,197,94,0.1)', padding: '12px 16px' }}>{msg}</div>}

      {/* 数据库统计 */}
      <div className="grid grid-4" style={{ marginBottom: 24 }}>
        {Object.entries(dbStats).map(([key, val]) => (
          <div className="stat-box" key={key}>
            <div className="stat-value">{val as number}</div>
            <div className="stat-label">{key}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-2">
        {/* 数据采集 */}
        <div className="card">
          <div className="card-title">数据采集</div>
          <p style={{ color: 'var(--text-dim)', fontSize: 13, marginBottom: 16 }}>
            从 openfootball 等数据源采集历史世界杯数据
          </p>

          {!isAdmin ? (
            <div className="auth-required">
              <span className="auth-required-icon">🔐</span>
              请登录后使用采集功能
            </div>
          ) : (
            <>
              <div style={{ marginBottom: 12 }}>
                <button className="btn btn-primary" onClick={runAllCollectors} disabled={!!actionLoading}>
                  {actionLoading === 'runAll' ? '采集中...' : '运行全部采集器'}
                </button>
              </div>

              <table>
                <thead>
                  <tr>
                    <th>采集器</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {collectors.map((name: string) => (
                    <tr key={name}>
                      <td style={{ fontWeight: 500 }}>{name}</td>
                      <td>
                        <button
                          className="btn btn-sm"
                          onClick={() => runOne(name)}
                          disabled={!!actionLoading}
                        >
                          {actionLoading === name ? '运行中...' : '运行'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>

        {/* 定时刷新调度器 */}
        <div className="card">
          <div className="card-title">定时刷新调度器</div>

          <div style={{ marginBottom: 16 }}>
            <span className={`badge ${schedulerStatus?.is_running ? 'badge-green' : 'badge-red'}`}>
              {schedulerStatus?.is_running ? '运行中' : '已停止'}
            </span>
            {schedulerStatus?.is_running && (
              <span style={{ color: 'var(--text-dim)', fontSize: 13, marginLeft: 12 }}>
                间隔: {schedulerStatus?.interval_seconds}s
              </span>
            )}
          </div>

          {schedulerStatus?.last_refresh && (
            <p style={{ color: 'var(--text-dim)', fontSize: 13, marginBottom: 12 }}>
              上次刷新: {new Date(schedulerStatus.last_refresh).toLocaleString()}
            </p>
          )}

          {!isAdmin ? (
            <div className="auth-required">
              <span className="auth-required-icon">🔐</span>
              请登录后使用调度功能
            </div>
          ) : (
            <>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 12 }}>
                <label style={{ fontSize: 13 }}>间隔(秒):</label>
                <input
                  className="input"
                  type="number"
                  value={interval}
                  onChange={e => setInterval_(Number(e.target.value))}
                  style={{ width: 80 }}
                  min={30}
                  max={86400}
                />
              </div>

              <div style={{ display: 'flex', gap: 8 }}>
                {!schedulerStatus?.is_running ? (
                  <button className="btn btn-primary" onClick={startScheduler} disabled={actionLoading === 'startScheduler'}>
                    {actionLoading === 'startScheduler' ? '...' : '启动'}
                  </button>
                ) : (
                  <button className="btn btn-danger" onClick={stopScheduler} disabled={actionLoading === 'stopScheduler'}>
                    {actionLoading === 'stopScheduler' ? '...' : '停止'}
                  </button>
                )}
                <button className="btn" onClick={refreshNow} disabled={!!actionLoading}>
                  {actionLoading === 'refreshNow' ? '刷新中...' : '立即刷新'}
                </button>
              </div>
            </>
          )}

          {schedulerStatus?.refresh_count !== undefined && (
            <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 12 }}>
              累计刷新次数: {schedulerStatus.refresh_count}
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
