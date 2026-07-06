import { Suspense, lazy, useEffect, useState } from 'react'
import { Routes, Route, NavLink, Navigate } from 'react-router-dom'
import { api } from './api'
import type { AuthUser } from './types'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Workbench = lazy(() => import('./pages/Workbench'))
const Delivery = lazy(() => import('./pages/Delivery'))
const Profile = lazy(() => import('./pages/Profile'))
const Login = lazy(() => import('./pages/Login'))
const DemoAlerts = lazy(() => import('./pages/demo/DemoAlerts'))
const DemoTasks = lazy(() => import('./pages/demo/DemoTasks'))
const DemoHistory = lazy(() => import('./pages/demo/DemoHistory'))
const RealtimeMonitor = lazy(() => import('./pages/RealtimeMonitor'))
const SmartCenter = lazy(() => import('./pages/SmartCenter'))
const Reports = lazy(() => import('./pages/Reports'))

const navItems = [
 { to: '/', label: '首页总览', icon: '🏠', end: true },
]

const monitorNavItems = [
 { to: '/realtime', label: '实时监控', icon: '⚡' },
]

const dataNavItems = [
  { to: '/workbench', label: '工作台', icon: '🔧' },
  { to: '/reports', label: '分析报告', icon: ' ' },
]

const smartNavItems = [
  { to: '/intelligence', label: '智能中心', icon: ' ' },
]

const manageNavItems = [
  { to: '/demo/tasks', label: '待办任务', icon: ' ' },
  { to: '/delivery', label: '交付说明', icon: ' ' },
  { to: '/profile', label: '个人中心', icon: '👤' },
]

export default function App() {
 const [user, setUser] = useState<AuthUser | null>(null)

 useEffect(() => {
 const syncUser = () => {
 if (!api.auth.hasToken()) {
 setUser(null)
 return
 }
 api.auth.me().then(setUser).catch(() => {
 api.auth.clearToken()
 setUser(null)
 })
 }
 syncUser()
 return api.auth.onChange(syncUser)
 }, [])

 return (
 <div className="app">
 <header className="topbar">
 <div className="logo">
 <div className="logo-icon"></div>
 AI · 
 </div>
        <nav className="nav">
          {/* 首页 */}
          {navItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}
            >
              {item.icon} {item.label}
            </NavLink>
          ))}

          <span style={{ borderLeft: '1px solid #e5e7eb', margin: '0 4px', height: 20, alignSelf: 'center' }} />

          {/* 监控域 */}
          <span style={{ fontSize: 10, color: '#9ca3af', alignSelf: 'center', marginRight: 2, fontWeight: 600 }}>监控</span>
          {monitorNavItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}
            >
              {item.icon} {item.label}
            </NavLink>
          ))}

          <span style={{ borderLeft: '1px solid #e5e7eb', margin: '0 4px', height: 20, alignSelf: 'center' }} />

          {/* 数据域 */}
          <span style={{ fontSize: 10, color: '#9ca3af', alignSelf: 'center', marginRight: 2, fontWeight: 600 }}>数据</span>
          {dataNavItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}
            >
              {item.icon} {item.label}
            </NavLink>
          ))}

          <span style={{ borderLeft: '1px solid #e5e7eb', margin: '0 4px', height: 20, alignSelf: 'center' }} />

          {/* 智能域 */}
          <span style={{ fontSize: 10, color: '#9ca3af', alignSelf: 'center', marginRight: 2, fontWeight: 600 }}>智能</span>
          {smartNavItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}
            >
              {item.icon} {item.label}
            </NavLink>
          ))}

          <span style={{ borderLeft: '1px solid #e5e7eb', margin: '0 4px', height: 20, alignSelf: 'center' }} />

          {/* 管理域 */}
          <span style={{ fontSize: 10, color: '#9ca3af', alignSelf: 'center', marginRight: 2, fontWeight: 600 }}>管理</span>
          {manageNavItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}
            >
              {item.icon} {item.label}
            </NavLink>
          ))}
        </nav>
 <div className="auth-panel">
 {user ? (
 <div className="auth-user">
 <span className="badge badge-success">{user.role_label}</span>
 <span>{user.name}</span>
 </div>
 ) : (
 <a className="btn btn-secondary btn-sm" href="/login"></a>
 )}
 </div>
 </header>
 <main className="main">
 <Suspense fallback={
 <div className="card" style={{ textAlign: 'center', padding: 48 }}>
 <div style={{ fontSize: 28, marginBottom: 12 }}>⏳</div>
 <div style={{ color: '#6b8a7a' }}>...</div>
 </div>
 }>
 <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/workbench" element={<Workbench />} />
            <Route path="/login" element={<Login />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/demo/alerts" element={<DemoAlerts />} />
            <Route path="/demo/tasks" element={<DemoTasks />} />
            <Route path="/demo/history" element={<DemoHistory />} />
            <Route path="/realtime" element={<RealtimeMonitor />} />
            <Route path="/intelligence" element={<SmartCenter />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/agent-evolution" element={<Navigate to="/intelligence" replace />} />
            <Route path="/delivery" element={<Delivery />} />
 </Routes>
 </Suspense>
 </main>
 </div>
 )
}
