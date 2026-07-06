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
      return { reportCount: 0, totalTasks: 0, totalClosed: 0, averageCloseRate: 0 }
    }
    const totalTasks = reports.reduce((sum, item) => sum + (item.total_tasks || 0), 0)
    const totalClosed = reports.reduce((sum, item) => sum + (item.closed || 0), 0)
    const closeRateSum = reports.reduce((sum, item) => sum + (item.close_rate || 0), 0)
    return {
      reportCount: reports.length,
      totalTasks,
      totalClosed,
      averageCloseRate: Math.round((closeRateSum / reports.length) * 10) / 10,
    }
  }, [reports])

  return (
    <div className="animate-fade-in">
      <div className="page-header">
        <div>
          <h2> 分析报告</h2>
          <div className="subtitle">工作流运行记录与分析报告</div>
        </div>
      </div>

      {error && <div className="status-msg error mb-16">{error}</div>}

      {/* 统计概览 */}
      <div className="kpi-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
        <div className="kpi info">
          <div className="kpi-icon"></div>
          <div className="val">{overview.reportCount}</div>
          <div className="label">运行记录</div>
        </div>
        <div className="kpi">
          <div className="kpi-icon"></div>
          <div className="val">{overview.totalTasks}</div>
          <div className="label">累计任务</div>
        </div>
        <div className="kpi success">
          <div className="kpi-icon"></div>
          <div className="val">{overview.totalClosed}</div>
          <div className="label">已关闭</div>
        </div>
        <div className="kpi warning">
          <div className="kpi-icon"></div>
          <div className="val">{overview.averageCloseRate}%</div>
          <div className="label">平均闭环率</div>
        </div>
      </div>

      {/* 最新报告速览 */}
      {primaryReport && (
        <div className="card" style={{ marginBottom: 16 }}>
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
          <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap' }}>
            <a className="btn btn-primary" href={primaryReport.report_url}>打开最新报告</a>
            <a className="btn btn-secondary btn-sm" href="/api/reports/latest">最新报告直达</a>
          </div>
        </div>
      )}

      {/* 运行明细表格 */}
      <div className="card">
        <div className="card-header">
          <h3 style={{ marginBottom: 0 }}> 运行明细</h3>
          <span className="badge badge-ghost">{filteredReports.length} 条记录</span>
        </div>

        <div style={{ display: 'flex', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="搜索工作流名称、ID 或运行批次"
            style={{ flex: 1, minWidth: 220 }}
          />
        </div>

        {loading && <div className="loading">⏳ 加载中...</div>}

        {!loading && filteredReports.length === 0 && (
          <div style={{ textAlign: 'center', color: '#6b8a7a', padding: 40 }}>
            暂无运行记录，请先在工作台运行工作流。
          </div>
        )}

        {!loading && filteredReports.length > 0 && (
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
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.map((r, i) => (
                  <tr key={r.run_id || i} className={`status-${r.close_rate >= 80 ? 'success' : r.close_rate >= 50 ? 'warning' : 'danger'}`}>
                    <td><code style={{ fontSize: 11, color: '#6b8a7a', background: '#f5f7f6', padding: '2px 6px', borderRadius: 4 }}>{r.run_id}</code></td>
                    <td style={{ fontWeight: 500 }}>{r.workflow_name || r.workflow_id}</td>
                    <td><span className="badge badge-ghost">{r.version || '-'}</span></td>
                    <td>{formatTime(r.started_at)}</td>
                    <td>{r.total_tasks}</td>
                    <td>{r.closed}</td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <div className="progress-bar" style={{ width: 60, flexShrink: 0 }}>
                          <div className="progress-bar-fill" style={{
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
                      <a
                        href={r.report_url}
                        target="_blank"
                        rel="noreferrer"
                        className="btn btn-secondary btn-sm"
                        style={{ whiteSpace: 'nowrap' }}
                      >
                        查看报告
                      </a>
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
