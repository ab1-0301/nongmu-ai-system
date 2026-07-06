import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { AuthUser } from '../types'

type DemoAccount = {
 username: string
 password: string
 role: string
 name: string
}

const rolePermissions: Record<string, string[]> = {
 admin: ['登录后可执行全部功能', '运行/维护工作流', '数据上传与脱敏', '传感器推送与人工录入'],
 operator: ['运行工作流', '新建/修改工作流', '查看报告与运行历史'],
 data_admin: ['上传数据', '传感器推送', '人工录入', '执行脱敏'],
 viewer: ['查看首页与分析报告', '只读查看数据目录和运行结果'],
}

const roleDestinations: Record<string, { label: string; href: string; tip: string }> = {
 admin: { label: '进入工作台', href: '/workbench', tip: '适合先检查数据接入、脱敏和上传结果。' },
 operator: { label: '进入工作台', href: '/workbench', tip: '适合继续配置节点、参数和流程连线。' },
 data_admin: { label: '进入工作台', href: '/workbench', tip: '适合继续上传数据、人工录入或传感器推送。' },
 viewer: { label: '查看数据中心', href: '/data-center', tip: '适合直接查看报告和任务闭环结果。' },
}

export default function Profile() {
 const [user, setUser] = useState<AuthUser | null>(null)
 const [demoUsers, setDemoUsers] = useState<DemoAccount[]>([])
 const [loading, setLoading] = useState(true)
 const [error, setError] = useState('')

 useEffect(() => {
 const load = async () => {
 setLoading(true)
 setError('')
 try {
 const [accounts] = await Promise.all([
 api.auth.demoUsers(),
 api.auth.hasToken() ? api.auth.me().then(setUser).catch(() => setUser(null)) : Promise.resolve(setUser(null)),
 ])
 setDemoUsers(accounts)
 } catch (e: any) {
 setError(e.message || '加载失败')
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

 const permissions = useMemo(() => {
 if (!user) return []
 return rolePermissions[user.role] || []
 }, [user])

 const nextAction = useMemo(() => {
 if (!user) return null
 return roleDestinations[user.role] || null
 }, [user])

 const logout = () => {
 api.auth.clearToken()
 setUser(null)
 }

 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> 个人中心</h2>
 <div className="subtitle">查看当前账号、角色权限，并在这里统一管理当前登录状态</div>
 </div>
 </div>

 {error && <div className="status-msg error mb-16">{error}</div>}

 <div className="grid3">
 <div className="card card-flat"style={summaryCardStyle}>
 <div style={summaryLabelStyle}>当前状态</div>
 <div style={summaryValueStyle}>{user ? '已登录' : '未登录'}</div>
 <div style={summaryTipStyle}>{user ? `当前身份：${user.role_label}` : '未登录时只能查看公开页面和演示入口。'}</div>
 </div>
 <div className="card card-flat"style={summaryCardStyle}>
 <div style={summaryLabelStyle}>默认工作入口</div>
 <div style={summaryValueStyle}>{nextAction ? nextAction.label : '先登录'}</div>
 <div style={summaryTipStyle}>{nextAction ? nextAction.tip : '登录后系统会按角色给出推荐入口。'}</div>
 </div>
 <div className="card card-flat"style={summaryCardStyle}>
 <div style={summaryLabelStyle}>账号模式</div>
 <div style={summaryValueStyle}>{demoUsers.length ? `${demoUsers.length} 个演示账号` : '加载中'}</div>
 <div style={summaryTipStyle}>当前是演示权限体系，适合现场展示、验收和流程联调。</div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>当前登录状态</h3>
 <span className={`badge ${user ? 'badge-success' : 'badge-warning'}`}>{user ? '已登录' : '未登录'}</span>
 </div>

 {loading ? (
 <div className="loading"style={{ padding: 24 }}>加载用户信息中...</div>
 ) : user ? (
 <div style={{ display: 'grid', gap: 12 }}>
 <div style={infoCardStyle}>
 <div style={infoLabelStyle}>姓名</div>
 <div style={infoValueStyle}>{user.name}</div>
 </div>
 <div style={infoCardStyle}>
 <div style={infoLabelStyle}>账号</div>
 <div style={infoValueStyle}><code>{user.username}</code></div>
 </div>
 <div style={infoCardStyle}>
 <div style={infoLabelStyle}>角色</div>
 <div style={infoValueStyle}>{user.role_label}</div>
 </div>
 {nextAction && (
 <div style={actionBannerStyle}>
 <div>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginBottom: 4 }}>现在最适合做的事</div>
 <div style={{ fontSize: 16, fontWeight: 700, color: '#1c2520' }}>{nextAction.label}</div>
 <div style={{ fontSize: 13, color: '#3d5248', marginTop: 4 }}>{nextAction.tip}</div>
 </div>
 <a className="btn btn-primary"href={nextAction.href}>{nextAction.label}</a>
 </div>
 )}
 <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 4 }}>
 <a className="btn btn-secondary btn-sm"href="/">返回首页</a>
 <a className="btn btn-secondary btn-sm"href="/data-center">查看运行历史</a>
 <a className="btn btn-secondary btn-sm"href="/data-center">查看报告</a>
 <button className="btn btn-secondary btn-sm"onClick={logout}>退出登录</button>
 </div>
 </div>
 ) : (
 <div style={{ color: '#3d5248', lineHeight: 1.8 }}>
 当前未登录。请先前往独立登录页进入系统，登录成功后再回到这里查看身份和权限。
 </div>
 )}
 </div>

 <div className="card card-flat">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>登录与切换</h3>
 <span className="badge badge-ghost">统一入口</span>
 </div>
 <div style={{ fontSize: 13, color: '#6b8a7a', marginBottom: 12 }}>
 顶部导航不再放账号密码。所有登录动作统一放到独立登录页，个人中心只负责展示身份、权限和退出。
 </div>
 <div style={{ display: 'grid', gap: 10 }}>
 <div style={guideRowStyle}>1. 未登录时，先进入 <code>/login</code> 完成账号登录。</div>
 <div style={guideRowStyle}>2. 登录后，本页会自动同步显示当前角色和推荐工作入口。</div>
 <div style={guideRowStyle}>3. 如需切换账号，可重新打开登录页，或在本页先退出再重新登录。</div>
 </div>
 <div className="flex-row mt-16">
 <a className="btn btn-primary"href="/login">前往登录页</a>
 {!user && <a className="btn btn-secondary btn-sm"href="/">先看首页</a>}
 </div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>角色权限</h3>
 <span className="badge badge-info">{user ? user.role_label : '未登录'}</span>
 </div>

 {!user && (
 <div style={{ color: '#6b8a7a', fontSize: 13 }}>
 登录后这里会显示当前账号可执行的操作范围。
 </div>
 )}

 {user && (
 <div style={{ display: 'grid', gap: 10 }}>
 {permissions.map(item => (
 <div key={item} style={permissionCardStyle}>{item}</div>
 ))}
 </div>
 )}
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>示例账号</h3>
 <span className="badge badge-ghost">{demoUsers.length} 个</span>
 </div>

 <div style={{ display: 'grid', gap: 10 }}>
 {demoUsers.map(account => (
 <div key={account.username} style={demoCardStyle}>
 <div>
 <div style={{ fontWeight: 700, color: '#1c2520' }}>{account.name}</div>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginTop: 4 }}>
 账号：<code>{account.username}</code> / 密码：<code>{account.password}</code>
 </div>
 </div>
 <a className="btn btn-secondary btn-sm"href={`/login?username=${encodeURIComponent(account.username)}`}>去登录页使用</a>
 </div>
 ))}
 </div>
 </div>
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>个人界面说明</h3>
 <span className="badge badge-info">一页看懂</span>
 </div>
 <div style={{ display: 'grid', gap: 10, color: '#3d5248', lineHeight: 1.8 }}>
 <div style={guideRowStyle}>1. 在本页确认当前账号、角色和可操作范围。</div>
 <div style={guideRowStyle}>2. 登录统一在独立登录页完成，本页不再承担账号密码输入。</div>
 <div style={guideRowStyle}>3. 登录后按“现在最适合做的事”进入对应页面，减少找功能的步骤。</div>
 <div style={guideRowStyle}>4. 看完报告或数据页面后，可通过顶部导航或本页快捷入口继续返回系统其他模块。</div>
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

const infoCardStyle = {
 background: '#f7faf8',
 border: '1px solid #e4ebe7',
 borderRadius: 12,
 padding: '14px 16px',
}

const infoLabelStyle = {
 fontSize: 12,
 color: '#6b8a7a',
 marginBottom: 6,
}

const infoValueStyle = {
 fontSize: 16,
 fontWeight: 700,
 color: '#1c2520',
}

const actionBannerStyle = {
 display: 'flex',
 gap: 16,
 alignItems: 'center' as const,
 justifyContent: 'space-between' as const,
 padding: '16px 18px',
 borderRadius: 14,
 background: 'linear-gradient(135deg, #f0f8f6 0%, #e6f4f1 100%)',
 border: '1px solid #cfe2db',
}

const permissionCardStyle = {
 padding: '12px 14px',
 borderRadius: 10,
 background: '#f5f7f6',
 border: '1px solid #eaeeec',
 color: '#3d5248',
 fontSize: 14,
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
