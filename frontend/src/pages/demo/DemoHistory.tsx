import { useEffect, useState } from 'react'
import { api } from '../../api'

interface HistoryEntry {
  run_id: string
  workflow_name?: string
  started_at?: string
  status: string
  total_tasks: number
  closed: number
  close_rate: number
}

const STATUS_CONFIG: Record<string, { icon: string; color: string; label: string }> = {
  completed: { icon: '✅', color: '#16a34a', label: '已完成' },
  partial:   { icon: ' ', color: '#d97706', label: '部分完成' },
  failed:    { icon: '❌', color: '#dc2626', label: '失败' },
}

function formatTime(ts?: string) {
  if (!ts) return '-'
  try {
    const d = new Date(ts)
    return d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
  } catch { return ts }
}

export default function DemoHistory() {
  const [runs, setRuns] = useState<HistoryEntry[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.dashboard.runHistory(30)
      .then(data => {
        const list = Array.isArray(data) ? data : []
        setRuns(list.map((r: any) => ({
          ...r,
          status: (r.status || 'completed').toLowerCase(),
        })))
      })
      .catch(() => setRuns([]))
      .finally(() => setLoading(false))
  }, [])

  const totalRuns = runs.length
  const totalTasks = runs.reduce((s, r) => s + (r.total_tasks || 0), 0)
  const totalClosed = runs.reduce((s, r) => s + (r.closed || 0), 0)
  const avgRate = totalTasks > 0 ? Math.round(totalClosed / totalTasks * 100) : 0

  if (loading) {
    return (
      <div style={{ padding: 32, textAlign: 'center', color: '#6b8a7a' }}>
        <div style={{ fontSize: 28, marginBottom: 12 }}>⏳</div>
        加载中...
      </div>
    )
  }

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', padding: '24px 16px' }}>
      <div style={{ marginBottom: 24 }}>
        <h2 style={{ margin: 0, fontSize: 22, color: '#1f2937' }}>
           执行记录
        </h2>
        <div style={{ fontSize: 13, color: '#6b8a7a', marginTop: 4 }}>
          最近的系统运行记录
        </div>
      </div>

      {/* 统计卡片 */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 24 }}>
        {[
          { label: '总执行次数', value: totalRuns, color: '#2563eb' },
          { label: '总任务数', value: totalTasks, color: '#1f2937' },
          { label: '已闭环', value: totalClosed, color: '#16a34a' },
          { label: '闭环率', value: avgRate + '%', color: avgRate >= 80 ? '#16a34a' : '#d97706' },
        ].map(s => (
          <div key={s.label} style={{
            flex: 1, background: '#fff', border: '1px solid #e5e7eb',
            borderRadius: 12, padding: '12px 16px', textAlign: 'center',
          }}>
            <div style={{ fontSize: 22, fontWeight: 700, color: s.color }}>{s.value}</div>
            <div style={{ fontSize: 11, color: '#9ca3af', marginTop: 2 }}>{s.label}</div>
          </div>
        ))}
      </div>

      {/* 时间轴 */}
      {runs.length === 0 ? (
        <div style={{
          textAlign: 'center', padding: 60, background: '#f9fafb',
          borderRadius: 16, border: '1px solid #e5e7eb',
        }}>
          <div style={{ fontSize: 48, marginBottom: 12 }}> </div>
          <div style={{ fontSize: 16, color: '#6b7280' }}>暂无执行记录</div>
        </div>
      ) : (
        <div style={{ position: 'relative', paddingLeft: 24 }}>
          <div style={{
            position: 'absolute', left: 8, top: 0, bottom: 0,
            width: 2, background: '#e5e7eb',
          }} />

          {runs.map((run, idx) => {
            const sConfig = STATUS_CONFIG[run.status] || STATUS_CONFIG.completed
            return (
              <div key={run.run_id || idx} style={{
                position: 'relative', marginBottom: 16, paddingLeft: 20,
              }}>
                <div style={{
                  position: 'absolute', left: -20, top: 14,
                  width: 12, height: 12, borderRadius: '50%',
                  background: sConfig.color, border: '2px solid #fff',
                  boxShadow: '0 0 0 2px ' + sConfig.color + '20',
                }} />

                <div style={{
                  background: '#fff', border: '1px solid #e5e7eb',
                  borderRadius: 12, padding: '12px 16px',
                }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div style={{ fontSize: 14, fontWeight: 500, color: '#1f2937' }}>
                      {run.workflow_name || '工作流运行'}
                    </div>
                    <span style={{
                      fontSize: 11, color: sConfig.color, fontWeight: 500,
                    }}>{sConfig.icon} {sConfig.label}</span>
                  </div>
                  <div style={{ display: 'flex', gap: 16, marginTop: 8, fontSize: 12, color: '#6b7280' }}>
                    <span> {formatTime(run.started_at)}</span>
                    <span> 任务 {run.closed}/{run.total_tasks}</span>
                    <span> 闭环率 {run.close_rate}%</span>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
