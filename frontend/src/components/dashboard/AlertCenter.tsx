import { memo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { Alert } from '../../types/dashboard'

interface AlertCenterProps {
  alerts: Alert[]
  loading?: boolean
}

function AlertCenter({ alerts, loading }: AlertCenterProps) {
  const navigate = useNavigate()
  const [expanded, setExpanded] = useState(true)

  const getSeverityConfig = (severity: string) => {
    switch (severity) {
      case 'high':
        return { icon: ' ', color: '#dc2626', bg: '#fef2f2', label: '高' }
      case 'medium':
        return { icon: '⚠️', color: '#d97706', bg: '#fffbeb', label: '中' }
      case 'low':
        return { icon: ' ', color: '#2563eb', bg: '#eff6ff', label: '低' }
      default:
        return { icon: ' ', color: '#6b8a7a', bg: '#f9fafb', label: '信息' }
    }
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
        {[1, 2].map(i => (
          <div key={i} style={{ height: 60, background: '#f5f5f5', borderRadius: 8, marginTop: 12 }} />
        ))}
      </div>
    )
  }

  const totalAlerts = alerts.reduce((sum, a) => sum + (a.count || 0), 0)

  return (
    <div style={{
      background: '#fff',
      border: `1px solid ${totalAlerts > 0 ? '#fecaca' : '#e5e7eb'}`,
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
          background: totalAlerts > 0 ? '#fef2f2' : 'transparent',
        }}
        onClick={() => setExpanded(!expanded)}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontWeight: 600, fontSize: 14, color: '#374151' }}>
             告警中心
          </span>
          {totalAlerts > 0 && (
            <span style={{
              background: '#dc2626',
              color: '#fff',
              fontSize: 11,
              fontWeight: 600,
              padding: '2px 8px',
              borderRadius: 10,
            }}>
              {totalAlerts}
            </span>
          )}
        </div>
        <button
          onClick={(e) => {
            e.stopPropagation()
            navigate('/data-center', { state: { tab: 'data' } })
          }}
          style={{
            fontSize: 12,
            color: '#dc2626',
            background: 'none',
            border: 'none',
            cursor: 'pointer',
          }}
        >
          处理告警 →
        </button>
      </div>

      {expanded && (
        <div style={{ padding: '8px 12px' }}>
          {alerts.length === 0 ? (
            <div style={{
              padding: 24,
              textAlign: 'center',
              color: '#9ca3af',
              fontSize: 13,
            }}>
              <div style={{ fontSize: 32, marginBottom: 8 }}> </div>
              暂无告警，系统运行正常
            </div>
          ) : (
            alerts.map((alert, index) => {
              const config = getSeverityConfig(alert.severity)
              return (
                <div
                  key={alert.id || index}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    padding: '10px 12px',
                    borderRadius: 8,
                    marginBottom: 4,
                    background: config.bg,
                    borderLeft: `3px solid ${config.color}`,
                  }}
                >
                  <span style={{ fontSize: 20, marginRight: 10 }}>{config.icon}</span>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: 13, fontWeight: 500, color: '#374151' }}>
                      {alert.title}
                    </div>
                    <div style={{ fontSize: 11, color: '#6b8a7a', marginTop: 2 }}>
                      影响: {alert.affected?.join('、') || '-'}
                    </div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: 16, fontWeight: 700, color: config.color }}>
                      {alert.count}
                    </div>
                    <div style={{ fontSize: 10, color: '#9ca3af' }}>
                      个待处理
                    </div>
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

export default memo(AlertCenter)
