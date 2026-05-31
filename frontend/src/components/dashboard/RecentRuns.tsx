import { memo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { RunRecord } from '../../types/dashboard'

interface RecentRunsProps {
  runs: RunRecord[]
  loading?: boolean
}

function RecentRuns({ runs, loading }: RecentRunsProps) {
  const navigate = useNavigate()
  const [expanded, setExpanded] = useState(true)

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'completed':
        return { icon: '✅', label: '已完成', color: '#059669' }
      case 'partial':
        return { icon: '⚠️', label: '部分完成', color: '#d97706' }
      case 'failed':
        return { icon: '❌', label: '失败', color: '#dc2626' }
      default:
        return { icon: '⏳', label: '进行中', color: '#6b8a7a' }
    }
  }

  const formatTime = (timeStr: string) => {
    if (!timeStr) return '-'
    const date = new Date(timeStr)
    const now = new Date()
    const diffMs = now.getTime() - date.getTime()
    const diffMins = Math.floor(diffMs / 60000)
    const diffHours = Math.floor(diffMs / 3600000)

    if (diffMins < 60) return `${diffMins} 分钟前`
    if (diffHours < 24) return `${diffHours} 小时前`
    return date.toLocaleDateString('zh-CN')
  }

  if (loading) {
    return (
      <div style={{
        background: '#fff',
        border: '1px solid #e5e7eb',
        borderRadius: 12,
        padding: 20,
      }}>
        <div style={{ height: 20, background: '#f0f0f0', borderRadius: 4, width: 100 }} />
        {[1, 2, 3].map(i => (
          <div key={i} style={{ height: 60, background: '#f5f5f5', borderRadius: 8, marginTop: 12 }} />
        ))}
      </div>
    )
  }

  return (
    <div style={{
      background: '#fff',
      border: '1px solid #e5e7eb',
      borderRadius: 12,
      overflow: 'hidden',
    }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          padding: '12px 16px',
          borderBottom: expanded ? '1px solid #e5e7eb' : 'none',
          cursor: 'pointer',
        }}
        onClick={() => setExpanded(!expanded)}
      >
        <span style={{ fontWeight: 600, fontSize: 14, color: '#374151' }}>
           最近运行
        </span>
        <button
          onClick={(e) => {
            e.stopPropagation()
            navigate('/data-center', { state: { tab: 'history' } })
          }}
          style={{
            fontSize: 12,
            color: '#2563eb',
            background: 'none',
            border: 'none',
            cursor: 'pointer',
          }}
        >
          查看全部 →
        </button>
      </div>

      {expanded && (
        <div style={{ padding: '8px 12px' }}>
          {runs.length === 0 ? (
            <div style={{ padding: 24, textAlign: 'center', color: '#9ca3af', fontSize: 13 }}>
              暂无运行记录
            </div>
          ) : (
            runs.slice(0, 5).map((run, index) => {
              const status = getStatusBadge(run.status)
              return (
                <div
                  key={run.run_id || index}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '10px 12px',
                    borderRadius: 8,
                    marginBottom: 4,
                    background: index % 2 === 0 ? '#fafafa' : 'transparent',
                  }}
                >
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: 13, fontWeight: 500, color: '#374151' }}>
                      {run.workflow_name || run.workflow_id}
                    </div>
                    <div style={{ fontSize: 11, color: '#9ca3af', marginTop: 2 }}>
                      {formatTime(run.finished_at || run.started_at)}
                    </div>
                  </div>
                  <div style={{ textAlign: 'center', minWidth: 80 }}>
                    <div style={{ fontSize: 12, color: '#6b8a7a' }}>
                      任务: {run.total_tasks ?? 0}
                    </div>
                    <div style={{ fontSize: 11, color: '#9ca3af' }}>
                      闭环: {run.close_rate ?? 0}%
                    </div>
                  </div>
                  <div style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                    padding: '4px 8px',
                    borderRadius: 6,
                    background: `${status.color}10`,
                  }}>
                    <span style={{ fontSize: 12 }}>{status.icon}</span>
                    <span style={{ fontSize: 11, color: status.color, fontWeight: 500 }}>
                      {status.label}
                    </span>
                  </div>
                </div>
              )
            })
          )}
        </div>
      )}
    </div>
  )
}

export default memo(RecentRuns)
