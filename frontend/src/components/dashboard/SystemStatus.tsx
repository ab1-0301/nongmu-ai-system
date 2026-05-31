import { memo, useState } from 'react'
import type { SystemStats, AgentStatus } from '../../types/dashboard'

interface SystemStatusProps {
  stats: SystemStats | null
  agentStatus: AgentStatus | null
  loading?: boolean
}

function SystemStatus({ stats, agentStatus, loading }: SystemStatusProps) {
  const [expanded, setExpanded] = useState(true)

  if (loading) {
    return (
      <div style={{
        background: '#fff',
        border: '1px solid #e5e7eb',
        borderRadius: 12,
        padding: 20,
      }}>
        <div style={{ height: 20, background: '#f0f0f0', borderRadius: 4, width: 120 }} />
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginTop: 16 }}>
          {[1, 2, 3].map(i => (
            <div key={i} style={{ height: 80, background: '#f5f5f5', borderRadius: 8 }} />
          ))}
        </div>
      </div>
    )
  }

  const statusCards = [
    {
      label: '场景库',
      value: stats?.total_scenes ?? 0,
      sub: '已匹配场景',
      color: '#2874a6',
    },
    {
      label: '工作流',
      value: stats?.total_workflows ?? 0,
      sub: '已发布模板',
      color: '#6b46c1',
    },
    {
      label: '数据量',
      value: stats?.total_records ?? 0,
      sub: '条记录',
      color: '#059669',
    },
    {
      label: 'Agent',
      value: agentStatus?.status === 'running' ? '正常' : (agentStatus?.status || '未知'),
      sub: agentStatus?.name || 'Meta-Agent',
      color: '#b7791f',
    },
    {
      label: '运行次数',
      value: stats?.total_runs ?? 0,
      sub: '累计运行',
      extra: `闭环率: ${stats?.avg_close_rate ?? stats?.close_rate ?? 0}%`,
      color: '#c05621',
    },
  ]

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
          ️ 系统状态概览
        </span>
        <span style={{ fontSize: 12, color: '#9ca3af' }}>
          {expanded ? '▼ 收起' : '▶ 展开'}
        </span>
      </div>

      {expanded && (
        <div style={{ padding: 16 }}>
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
            gap: 12,
          }}>
            {statusCards.map((card, index) => (
              <div
                key={index}
                style={{
                  background: `${card.color}08`,
                  border: `1px solid ${card.color}20`,
                  borderRadius: 10,
                  padding: 12,
                  textAlign: 'center',
                }}
              >
                <div style={{ fontSize: 12, color: '#6b8a7a', marginBottom: 4 }}>
                  {card.label}
                </div>
                <div style={{ fontSize: 24, fontWeight: 700, color: card.color }}>
                  {card.value}
                </div>
                <div style={{ fontSize: 11, color: '#9ca3af', marginTop: 2 }}>
                  {card.sub}
                </div>
                {card.extra && (
                  <div style={{ fontSize: 10, color: '#6b8a7a', marginTop: 4 }}>
                    {card.extra}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default memo(SystemStatus)
