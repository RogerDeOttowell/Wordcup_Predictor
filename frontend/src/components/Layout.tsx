import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import './Layout.css'

const navItems = [
  { to: '/dashboard', label: '总览', icon: '📊' },
  { to: '/prediction', label: '冠军预测', icon: '🏆' },
  { to: '/live', label: '赛中更新', icon: '🔴' },
  { to: '/bracket', label: '赛程对阵', icon: '🗓️' },
  { to: '/match', label: '比分预测', icon: '🎯' },
  { to: '/chat', label: 'AI 对话', icon: '💬' },
  { to: '/analysis', label: '球队分析', icon: '⚽' },
  { to: '/data', label: '数据管理', icon: '💾' },
]

export default function Layout() {
  const { isAdmin, login, logout } = useAuth()
  const [showModal, setShowModal] = useState(false)
  const [keyInput, setKeyInput] = useState('')

  function handleLogin() {
    if (keyInput.trim()) {
      login(keyInput.trim())
      setKeyInput('')
      setShowModal(false)
    }
  }

  return (
    <div className="layout">
      <header className="header">
        <div className="header-brand">
          <span className="header-logo">⚽</span>
          <h1>2026 世界杯预测系统</h1>
        </div>
        <nav className="header-nav">
          {navItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
          <div className="auth-section">
            {isAdmin ? (
              <>
                <span className="admin-badge">管理员</span>
                <button className="btn btn-sm btn-logout" onClick={logout}>退出</button>
              </>
            ) : (
              <button className="btn btn-sm btn-admin" onClick={() => setShowModal(true)}>
                🔐 管理员
              </button>
            )}
          </div>
        </nav>
      </header>
      <main className="main">
        <Outlet />
      </main>

      {/* API Key 登录弹窗 */}
      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-title">管理员登录</div>
            <p className="modal-desc">请输入 API Key 以访问管理功能</p>
            <input
              className="input modal-input"
              type="password"
              placeholder="API Key"
              value={keyInput}
              onChange={e => setKeyInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleLogin()}
              autoFocus
            />
            <div className="modal-actions">
              <button className="btn" onClick={() => setShowModal(false)}>取消</button>
              <button className="btn btn-primary" onClick={handleLogin} disabled={!keyInput.trim()}>
                登录
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
