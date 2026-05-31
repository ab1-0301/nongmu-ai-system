import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { AuthUser } from '../types'

type DemoAccount = {
 username: string
 password: string
 role: string
 name: string
}

const roleLabels: Record<string, string> = {
 admin: '系统管理员',
 operator: '流程操作员',
 data_admin: '数据管理员',
 viewer: '只读访客',
}

export default function Login() {
 const navigate = useNavigate()
 const [searchParams] = useSearchParams()
 const [user, setUser] = useState<AuthUser | null>(null)
 const [demoUsers, setDemoUsers] = useState<DemoAccount[]>([])
 const [username, setUsername] = useState('admin')
 const [password, setPassword] = useState('admin123')
 const [loading, setLoading] = useState(true)
 const [authLoading, setAuthLoading] = useState(false)
 const [error, setError] = useState('')

 useEffect(() => {
 const presetUsername = searchParams.get('username')
 if (presetUsername) {
 setUsername(presetUsername)
 }
 }, [searchParams])

 useEffect(() => {
 const load = async () => {
 setLoading(true)
 setError('')
 try {
 const [accounts, currentUser] = await Promise.all([
 api.auth.demoUsers(),
 api.auth.hasToken() ? api.auth.me().catch(() => null) : Promise.resolve(null),
 ])
 setDemoUsers(accounts)
 setUser(currentUser)
 } catch (e: any) {
 setError(e.message || '加载登录页失败')
 } finally {
 setLoading(false)
 }
 }

 load()
 return api.auth.onChange(() => {
 if (!api.auth.hasToken()) {
 setUser(null)
 return
 }
 api.auth.me().then(setUser).catch(() => setUser(null))
 })
 }, [])

 const activeRole = useMemo(() => {
 if (!user) return '未登录'
 return user.role_label || roleLabels[user.role] || user.role
 }, [user])

 const login = async (nextUsername?: string, nextPassword?: string) => {
 setAuthLoading(true)
 setError('')
 try {
 const result = await api.auth.login(nextUsername || username, nextPassword || password)
 api.auth.setToken(result.access_token)
 setUser(result.user)
 navigate('/')
 } catch (e: any) {
 setError(e.message || '登录失败')
 } finally {
 setAuthLoading(false)
 }
 }

 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> 登录系统</h2>
 <div className="subtitle">统一从这里进入系统，顶部导航不再承载账号密码输入</div>
 </div>
 </div>

 {error && <div className="status-msg error mb-16">{error}</div>}

 <div className="grid3">
 <div className="card card-flat"style={summaryCardStyle}>
 <div style={summaryLabelStyle}>当前状态</div>
 <div style={summaryValueStyle}>{user ? '已登录' : '未登录'}</div>
 <div style={summaryTipStyle}>{user ? `当前身份：${activeRole}` : '登录后可进入完整的分析、数据和流程功能。'}</div>
 </div>
 <div className="card card-flat"style={summaryCardStyle}>
 <div style={summaryLabelStyle}>可用演示账号</div>
 <div style={summaryValueStyle}>{demoUsers.length || 0} 个</div>
 <div style={summaryTipStyle}>支持管理员、流程操作员、数据管理员和只读访客四种视角。</div>
 </div>
 <div className="card card-flat"style={summaryCardStyle}>
 <div style={summaryLabelStyle}>登录后入口</div>
 <div style={summaryValueStyle}>首页总览</div>
 <div style={summaryTipStyle}>登录成功后默认回到首页，再按角色进入数据、流程或报告模块。</div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>账号密码登录</h3>
 <span className="badge badge-info">独立登录页</span>
 </div>
 <div className="grid2">
 <div className="form-group">
 <label>账号</label>
 <input value={username} onChange={e => setUsername(e.target.value)} placeholder="admin"/>
 </div>
 <div className="form-group">
 <label>密码</label>
 <input type="password"value={password} onChange={e => setPassword(e.target.value)} placeholder="admin123"/>
 </div>
 </div>
 <div className="flex-row">
 <button className="btn btn-primary"onClick={() => login()} disabled={authLoading || loading}>
 {authLoading ? '登录中...' : '进入系统'}
 </button>
 <a className="btn btn-secondary btn-sm"href="/">先看首页</a>
 {user && <a className="btn btn-secondary btn-sm"href="/profile">查看个人中心</a>}
 </div>
 </div>

 <div className="card card-flat">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>登录说明</h3>
 <span className="badge badge-ghost">更清晰</span>
 </div>
 <div style={{ display: 'grid', gap: 10, color: '#3d5248', lineHeight: 1.8 }}>
 <div style={guideRowStyle}>1. 未登录时，顶部右侧只保留“登录系统”入口。</div>
 <div style={guideRowStyle}>2. 登录后，顶部只显示当前身份和姓名，不显示退出按钮。</div>
 <div style={guideRowStyle}>3. 退出登录统一放在个人中心，避免主导航过于复杂。</div>
 <div style={guideRowStyle}>4. 如果只是演示系统，可直接使用下方示例账号一键登录。</div>
 </div>
 </div>
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>示例账号快捷登录</h3>
 <span className="badge badge-ghost">{demoUsers.length} 个</span>
 </div>
 <div style={{ display: 'grid', gap: 12 }}>
 {demoUsers.map(account => (
 <div key={account.username} style={demoCardStyle}>
 <div>
 <div style={{ fontWeight: 700, color: '#1c2520' }}>{account.name}</div>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginTop: 4 }}>
 角色：{roleLabels[account.role] || account.role} / 账号：<code>{account.username}</code> / 密码：<code>{account.password}</code>
 </div>
 </div>
 <button
 className="btn btn-secondary btn-sm"
 onClick={() => {
 setUsername(account.username)
 setPassword(account.password)
 login(account.username, account.password)
 }}
 disabled={authLoading}
 >
 以此登录
 </button>
 </div>
 ))}
 {!loading && demoUsers.length === 0 && (
 <div style={{ color: '#6b8a7a', fontSize: 13 }}>当前没有加载到演示账号。</div>
 )}
 </div>
 </div>
 </div>
 )
}

const summaryCardStyle = {
 minHeight: 144,
}

const summaryLabelStyle = {
 fontSize: 12,
 color: '#6b8a7a',
 marginBottom: 10,
}

const summaryValueStyle = {
 fontSize: 20,
 fontWeight: 800,
 color: '#1c2520',
 lineHeight: 1.3,
}

const summaryTipStyle = {
 fontSize: 13,
 color: '#3d5248',
 marginTop: 10,
 lineHeight: 1.7,
}

const demoCardStyle = {
 display: 'flex',
 gap: 12,
 alignItems: 'center' as const,
 justifyContent: 'space-between' as const,
 padding: '14px 16px',
 borderRadius: 12,
 background: '#f7faf8',
 border: '1px solid #e4ebe7',
}

const guideRowStyle = {
 padding: '12px 14px',
 borderRadius: 10,
 background: '#f7faf8',
 border: '1px solid #e4ebe7',
}
