import { memo } from 'react'
import { useNavigate } from 'react-router-dom'

interface QuickAction {
  id: string
  icon: string
  label: string
  description: string
  target: string
  badge?: number
  color: string
  bgColor: string
}

interface QuickActionsProps {
  workflows?: number
  alerts?: number
  reports?: number
}

function QuickActions({ workflows = 0, alerts = 0, reports = 0 }: QuickActionsProps) {
  const navigate = useNavigate()

  const actions: QuickAction[] = [
    {
      id: 'upload',
      icon: ' ',
      label: '上传数据',
      description: 'CSV / Excel / JSON',
      target: '/data-center',
      color: '#2874a6',
      bgColor: '#eaf6fa',
    },
    {
      id: 'analyze',
      icon: ' ',
      label: '一键分析',
      description: '场景识别 + 工作流执行',
      target: '/data-center',
      color: '#059669',
      bgColor: '#ecfdf5',
    },
    {
      id: 'workflow',
      icon: '✏️',
      label: '新建工作流',
      description: '可视化编排流程',
      target: '/workbench',
      badge: workflows > 0 ? workflows : undefined,
      color: '#6b46c1',
      bgColor: '#f4eefb',
    },
    {
      id: 'reports',
      icon: ' ',
      label: '查看报告',
      description: '分析结果和建议',
      target: '/data-center',
      badge: reports > 0 ? reports : undefined,
      color: '#b7791f',
      bgColor: '#fff8e1',
    },
  ]

  const handleClick = (action: QuickAction) => {
    if (action.id === 'analyze') {
      // 跳转到数据中心并触发分析
      navigate(action.target, { state: { tab: 'data', autoAnalyze: true } })
    } else if (action.id === 'reports') {
      navigate(action.target, { state: { tab: 'reports' } })
    } else {
      navigate(action.target)
    }
  }

  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
      gap: 12,
    }}>
      {actions.map(action => (
        <button
          key={action.id}
          onClick={() => handleClick(action)}
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 8,
            padding: '16px 12px',
            background: action.bgColor,
            border: `1px solid ${action.color}20`,
            borderRadius: 12,
            cursor: 'pointer',
            transition: 'all 0.2s',
            position: 'relative',
          }}
          onMouseEnter={e => {
            e.currentTarget.style.transform = 'translateY(-2px)'
            e.currentTarget.style.boxShadow = `0 4px 12px ${action.color}20`
          }}
          onMouseLeave={e => {
            e.currentTarget.style.transform = 'translateY(0)'
            e.currentTarget.style.boxShadow = 'none'
          }}
        >
          {action.badge && (
            <span style={{
              position: 'absolute',
              top: 8,
              right: 8,
              background: '#ef4444',
              color: '#fff',
              fontSize: 10,
              fontWeight: 600,
              padding: '2px 6px',
              borderRadius: 10,
              minWidth: 18,
              textAlign: 'center',
            }}>
              {action.badge}
            </span>
          )}
          <span style={{ fontSize: 28 }}>{action.icon}</span>
          <span style={{ fontWeight: 600, fontSize: 14, color: action.color }}>
            {action.label}
          </span>
          <span style={{ fontSize: 11, color: '#6b8a7a', textAlign: 'center' }}>
            {action.description}
          </span>
        </button>
      ))}
    </div>
  )
}

export default memo(QuickActions)
