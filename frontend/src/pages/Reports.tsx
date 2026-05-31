import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { ReportEntry } from '../types'

function formatTime(value?: string) {
 if (!value) return '-'
 const dt = new Date(value)
 return Number.isNaN(dt.getTime()) ? value : dt.toLocaleString('zh-CN')
}

export default function Reports() {
 const [reports, setReports] = useState<ReportEntry[]>([])
 const [latest, setLatest] = useState<ReportEntry | null>(null)
 const [loading, setLoading] = useState(true)
 const [error, setError] = useState('')
 const [search, setSearch] = useState('')

 useEffect(() => {
 const load = async () => {
 setLoading(true)
 setError('')
 try {
 const [latestReport, reportList] = await Promise.all([
 api.dashboard.latestReport().catch(() => null),
 api.dashboard.reports(),
 ])
 setLatest(latestReport)
 setReports(reportList)
 } catch (e: any) {
 setError(e.message || '加载失败')
 }
 setLoading(false)
 }
 load()
 }, [])

 const filteredReports = useMemo(() => {
 const q = search.trim().toLowerCase()
 if (!q) return reports
 return reports.filter(report =>
 (report.workflow_name || '').toLowerCase().includes(q) ||
 (report.workflow_id || '').toLowerCase().includes(q) ||
 report.run_id.toLowerCase().includes(q),
 )
 }, [reports, search])

 const primaryReport = latest || reports[0] || null

 const overview = useMemo(() => {
 if (reports.length === 0) {
 return {
 reportCount: 0,
 totalTasks: 0,
 averageCloseRate: 0,
 }
 }

 const totalTasks = reports.reduce((sum, item) => sum + (item.total_tasks || 0), 0)
 const closeRateSum = reports.reduce((sum, item) => sum + (item.close_rate || 0), 0)
 return {
 reportCount: reports.length,
 totalTasks,
 averageCloseRate: Math.round((closeRateSum / reports.length) * 10) / 10,
 }
 }, [reports])

 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> 分析报告</h2>
 <div className="subtitle">先看最新结论，再按工作流和运行批次回看历史报告</div>
 </div>
 </div>

 {error && <div className="status-msg error mb-16">{error}</div>}

 <div className="kpi-grid">
 <div className="kpi success">
 <div className="kpi-icon"></div>
 <div className="val">{primaryReport ? `${primaryReport.close_rate}%` : '-'}</div>
 <div className="label">最新报告闭环率</div>
 </div>
 <div className="kpi info">
 <div className="kpi-icon"></div>
 <div className="val">{overview.reportCount}</div>
 <div className="label">可查看报告数</div>
 </div>
 <div className="kpi warning">
 <div className="kpi-icon"></div>
 <div className="val">{overview.totalTasks}</div>
 <div className="label">累计任务数</div>
 </div>
 <div className="kpi">
 <div className="kpi-icon"></div>
 <div className="val">{overview.averageCloseRate}%</div>
 <div className="label">历史平均闭环率</div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>一眼先看这里</h3>
 <span className="badge badge-info">推荐入口</span>
 </div>
 <div style={{ color: '#3d5248', lineHeight: 1.9, fontSize: 14 }}>
 {primaryReport ? (
 <>
 当前最新报告来自 <strong>{primaryReport.workflow_name || primaryReport.workflow_id}</strong>，
 运行批次 <code>{primaryReport.run_id}</code>，开始于 {formatTime(primaryReport.started_at)}。
 <br />
 任务总数 {primaryReport.total_tasks}，已关闭 {primaryReport.closed}，闭环率 {primaryReport.close_rate}%。
 </>
 ) : (
 '当前还没有可打开的分析报告。'
 )}
 </div>
 <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap' }}>
 <a className="btn btn-primary"href={primaryReport?.report_url || '/api/reports/latest'}>
 打开最新报告
 </a>
 <a className="btn btn-secondary btn-sm"href="/api/reports/latest">直达最新地址</a>
 </div>
 </div>

 <div className="card card-flat">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>使用步骤</h3>
 <span className="badge badge-ghost">更易上手</span>
 </div>
 <div style={{ display: 'grid', gap: 10, color: '#3d5248', fontSize: 14 }}>
 <div>1. 先点“打开最新报告”，直接看本次流程分析结论。</div>
 <div>2. 若要对比历史结果，在下方搜索工作流名、ID 或运行批次。</div>
 <div>3. 找到目标批次后点“查看报告”，即可打开对应 HTML 分析页。</div>
 </div>
 </div>
 </div>

 {primaryReport && (
 <div className="card"style={{ marginBottom: 16 }}>
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 最新报告</h3>
 <span className="badge badge-success">{primaryReport.close_rate}% 闭环率</span>
 </div>
 <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16 }}>
 <div>
 <div style={{ fontSize: 20, fontWeight: 700, color: '#1c2520', marginBottom: 8 }}>
 {primaryReport.workflow_name || primaryReport.workflow_id}
 </div>
 <div style={{ color: '#6b8a7a', fontSize: 13, lineHeight: 1.8 }}>
 运行批次：<code>{primaryReport.run_id}</code><br />
 开始时间：{formatTime(primaryReport.started_at)}<br />
 任务总数：{primaryReport.total_tasks}，已关闭：{primaryReport.closed}，流转次数：{primaryReport.state_transitions ?? 0}
 </div>
 <div style={{ marginTop: 14 }}>
 <div className="progress-bar">
 <div
 className="progress-bar-fill"
 style={{
 width: `${Math.max(0, Math.min(primaryReport.close_rate || 0, 100))}%`,
 background: primaryReport.close_rate >= 80 ? '#2d8a4e' : primaryReport.close_rate >= 50 ? '#c78a1a' : '#c0392b',
 }}
 />
 </div>
 </div>
 <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap' }}>
 <a className="btn btn-primary"href={primaryReport.report_url}>打开最新报告</a>
 <a className="btn btn-secondary btn-sm"href="/api/reports/latest">最新报告直达</a>
 </div>
 </div>
 <div style={{
 background: '#f7faf8',
 border: '1px solid #e2e8e4',
 borderRadius: 12,
 padding: 16,
 }}>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginBottom: 8 }}>文件信息</div>
 <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 8 }}>{primaryReport.report_file}</div>
 <div style={{ fontSize: 13, color: '#6b8a7a', lineHeight: 1.8 }}>
 版本：{primaryReport.version || '-'}<br />
 文件大小：{primaryReport.size_kb} KB<br />
 状态：{primaryReport.status || '-'}
 </div>
 </div>
 </div>
 </div>
 )}

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 历史报告</h3>
 <span className="badge badge-ghost">{filteredReports.length} 份</span>
 </div>

 <div style={{ display: 'flex', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
 <input
 value={search}
 onChange={e => setSearch(e.target.value)}
 placeholder="搜索工作流名称、ID 或运行批次"
 style={{ flex: 1, minWidth: 220 }}
 />
 <a className="btn btn-secondary btn-sm"href="/api/reports/latest">打开最新</a>
 </div>

 {loading && <div className="loading">⏳ 加载报告中...</div>}

 {!loading && filteredReports.length === 0 && (
 <div style={{ textAlign: 'center', color: '#6b8a7a', padding: 40 }}>
 暂无可查看的报告。
 </div>
 )}

 {!loading && filteredReports.length > 0 && (
 <div style={{ overflow: 'auto' }}>
 <table>
 <thead>
 <tr>
 <th>工作流</th>
 <th>运行批次</th>
 <th>开始时间</th>
 <th>任务数</th>
 <th>闭环率</th>
 <th>操作</th>
 </tr>
 </thead>
 <tbody>
 {filteredReports.map(report => (
 <tr key={report.run_id}>
 <td style={{ fontWeight: 600 }}>{report.workflow_name || report.workflow_id}</td>
 <td><code>{report.run_id}</code></td>
 <td>{formatTime(report.started_at)}</td>
 <td>{report.total_tasks}</td>
 <td>
 <span className={`badge ${report.close_rate >= 80 ? 'badge-success' : report.close_rate >= 50 ? 'badge-warning' : 'badge-danger'}`}>
 {report.close_rate}%
 </span>
 </td>
 <td>
 <a className="btn btn-secondary btn-sm"href={report.report_url}>查看报告</a>
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 </div>
 )
}
