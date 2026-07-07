import { NavLink, Outlet } from 'react-router-dom'
import './Layout.css'

const navItems = [
  { to: '/dashboard', label: '总览', icon: '📊' },
  { to: '/prediction', label: '冠军预测', icon: '🏆' },
  { to: '/analysis', label: '球队分析', icon: '⚽' },
  { to: '/data', label: '数据管理', icon: '💾' },
]

export default function Layout() {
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
        </nav>
      </header>
      <main className="main">
        <Outlet />
      </main>
    </div>
  )
}
