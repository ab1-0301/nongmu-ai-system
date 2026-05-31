import { useState, useEffect } from 'react'
import { api } from '../api'
import type { RunHistoryEntry } from '../types'

function getReportUrl(runId?: string) {
 return runId ? `/api/reports/dashboard_${runId}.html` : ''
}

export default function RunHistory() {
 const [history, setHistory] = useState<RunHistoryEntry[]>([])
 const [loading, setLoading] = useState(true)

 useEffect(() => {
 api.dashboard.runHistory(30)
 .then(data => { setHistory(data.filter(r => r.total_tasks)); setLoading(false) })
 .catch(() => setLoading(false))
 }, [])

 const totalTasks = history.reduce((sum, r) => sum + (r.total_tasks || 0), 0)
 const totalClosed = history.reduce((sum, r) => sum + (r.closed || 0), 0)
 const avgRate = history.length > 0
 ? Math.round(history.reduce((sum, r) => sum + (r.close_rate || 0), 0) / history.length)
 : 0

 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> 运行历史</h2>
 <div className="subtitle">工作流运行记录与统计概览</div>
 </div>
 </div>

 {/* 统计概览 */}
 {!loading && history.length > 0 && (
 <div className="kpi-grid"style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
 <div className="kpi info">
 <div className="kpi-icon"></div>
 <div className="val">{history.length}</div>
 <div className="label">运行记录</div>
 </div>
 <div className="kpi">
 <div className="kpi-icon"></div>
 <div className="val">{totalTasks}</div>
 <div className="label">累计任务</div>
 </div>
 <div className="kpi success">
 <div className="kpi-icon"></div>
 <div className="val">{totalClosed}</div>
 <div className="label">已关闭</div>
 </div>
 <div className="kpi warning">
 <div className="kpi-icon"></div>
 <div className="val">{avgRate}%</div>
 <div className="label">平均闭环率</div>
 </div>
 </div>
 )}

 {loading && <div className="loading">⏳ 加载运行记录...</div>}

 {!loading && history.length === 0 && (
 <div className="card"style={{ textAlign: 'center', padding: 48 }}>
 <div style={{ fontSize: 32, marginBottom: 12 }}></div>
 <p style={{ color: '#6b8a7a', fontSize: 14 }}>暂无运行记录，请先在首页运行工作流</p>
 </div>
 )}

 {!loading && history.length > 0 && (
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 运行明细</h3>
 <span className="badge badge-ghost">最近 {history.length} 条</span>
 </div>
 <div style={{ overflow: 'auto', maxHeight: 600 }}>
 <table>
 <thead>
 <tr>
 <th>运行ID</th>
 <th>工作流</th>
 <th>版本</th>
 <th>开始时间</th>
 <th>总任务</th>
 <th>已关闭</th>
 <th>闭环率</th>
 <th>流转次数</th>
 <th>状态</th>
 <th>报告</th>
 </tr>
 </thead>
 <tbody>
 {history.map((r, i) => (
 <tr key={r.run_id || i} className={`status-${r.close_rate >= 80 ? 'success' : r.close_rate >= 50 ? 'warning' : 'danger'}`}>
 <td><code style={{ fontSize: 11, color: '#6b8a7a', background: '#f5f7f6', padding: '2px 6px', borderRadius: 4 }}>{r.run_id}</code></td>
 <td style={{ fontWeight: 500 }}>{r.workflow_name || r.workflow_id}</td>
 <td><span className="badge badge-ghost">{r.version || '-'}</span></td>
 <td>{r.started_at ? new Date(r.started_at).toLocaleString('zh-CN') : '-'}</td>
 <td>{r.total_tasks}</td>
 <td>{r.closed}</td>
 <td>
 <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
 <div className="progress-bar"style={{ width: 60, flexShrink: 0 }}>
 <div className="progress-bar-fill"style={{
 width: `${r.close_rate}%`,
 background: r.close_rate >= 80 ? '#2d8a4e' : r.close_rate >= 50 ? '#c78a1a' : '#c0392b'
 }} />
 </div>
 <span className={`badge ${r.close_rate >= 80 ? 'badge-success' : r.close_rate >= 50 ? 'badge-warning' : 'badge-danger'}`}>
 {r.close_rate}%
 </span>
 </div>
 </td>
 <td>{r.state_transitions}</td>
 <td>
 <span className={`badge ${r.status === 'completed' ? 'badge-success' : 'badge-danger'}`}>
 {r.status === 'completed' ? ' 完成' : ' 失败'}
 </span>
 </td>
 <td>
 {r.run_id ? (
 <a
 href={getReportUrl(r.run_id)}
 target="_blank"
 rel="noreferrer"
 className="btn btn-secondary btn-sm"
 style={{ whiteSpace: 'nowrap' }}
 >
 查看报告
 </a>
 ) : (
 '-'
 )}
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 )}
 </div>
 )
}
