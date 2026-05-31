import { Suspense, lazy, useEffect, useState } from 'react'
import { Routes, Route, NavLink } from 'react-router-dom'
import { api } from './api'
import type { AuthUser } from './types'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Workbench = lazy(() => import('./pages/Workbench'))
const DataCenter = lazy(() => import('./pages/DataCenter'))
const Profile = lazy(() => import('./pages/Profile'))
const Login = lazy(() => import('./pages/Login'))

const navItems = [
 { to: '/', label: '首页总览', icon: '🏠', end: true },
 { to: '/workbench', label: '工作台', icon: '🔧' },
 { to: '/data-center', label: '数据中心', icon: '📊' },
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
 <Route path="/data-center" element={<DataCenter />} />
 <Route path="/login" element={<Login />} />
 <Route path="/profile" element={<Profile />} />
 </Routes>
 </Suspense>
 </main>
 </div>
 )
}
