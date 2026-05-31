import { memo, useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'

interface QuickStartProps {
  hasData?: boolean
}

function QuickStart({ hasData = false }: QuickStartProps) {
  const navigate = useNavigate()
  const [dismissed, setDismissed] = useState(() => {
    return localStorage.getItem('quickstart_dismissed') === 'true'
  })
  const [visible, setVisible] = useState(!dismissed && !hasData)

  useEffect(() => {
    if (hasData) {
      setVisible(false)
    }
  }, [hasData])

  const handleDismiss = () => {
    localStorage.setItem('quickstart_dismissed', 'true')
    setDismissed(true)
    setVisible(false)
  }

  if (!visible) return null

  const steps = [
    {
      step: 1,
      title: '上传数据',
      description: '支持 CSV、Excel、JSON 格式',
      icon: ' ',
    },
    {
      step: 2,
      title: '自动分析',
      description: '系统自动识别场景并匹配工作流',
      icon: ' ',
    },
    {
      step: 3,
      title: '查看结果',
      description: '获取分析报告和处置建议',
      icon: ' ',
    },
  ]

  return (
    <div style={{
      background: 'linear-gradient(135deg, #eff6ff 0%, #f0fdf4 100%)',
      border: '1px solid #bfdbfe',
      borderRadius: 12,
      padding: 20,
      position: 'relative',
    }}>
      <button
        onClick={handleDismiss}
        style={{
          position: 'absolute',
          top: 12,
          right: 12,
          background: 'none',
          border: 'none',
          fontSize: 11,
          color: '#9ca3af',
          cursor: 'pointer',
        }}
      >
        不再显示
      </button>

      <div style={{ marginBottom: 16 }}>
        <div style={{ fontSize: 16, fontWeight: 600, color: '#1e40af', marginBottom: 4 }}>
           快速开始
        </div>
        <div style={{ fontSize: 13, color: '#6b8a7a' }}>
          还没有数据？上传你的第一份数据开始分析
        </div>
      </div>

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
        gap: 12,
        marginBottom: 16,
      }}>
        {steps.map(step => (
          <div
            key={step.step}
            style={{
              background: '#fff',
              borderRadius: 10,
              padding: 16,
              textAlign: 'center',
              border: '1px solid #e5e7eb',
            }}
          >
            <div style={{ fontSize: 28, marginBottom: 8 }}>{step.icon}</div>
            <div style={{ fontSize: 13, fontWeight: 600, color: '#374151', marginBottom: 4 }}>
              步骤 {step.step}: {step.title}
            </div>
            <div style={{ fontSize: 11, color: '#6b8a7a' }}>
              {step.description}
            </div>
          </div>
        ))}
      </div>

      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
        <button
          onClick={() => navigate('/data-center')}
          style={{
            padding: '10px 20px',
            background: '#2563eb',
            color: '#fff',
            border: 'none',
            borderRadius: 8,
            fontSize: 13,
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          上传数据
        </button>
        <button
          onClick={() => navigate('/data-center', { state: { tab: 'data' } })}
          style={{
            padding: '10px 20px',
            background: '#fff',
            color: '#374151',
            border: '1px solid #d1d5db',
            borderRadius: 8,
            fontSize: 13,
            cursor: 'pointer',
          }}
        >
          查看示例数据
        </button>
        <button
          onClick={() => window.open('/manual', '_blank')}
          style={{
            padding: '10px 20px',
            background: '#fff',
            color: '#374151',
            border: '1px solid #d1d5db',
            borderRadius: 8,
            fontSize: 13,
            cursor: 'pointer',
          }}
        >
          使用手册
        </button>
      </div>
    </div>
  )
}

export default memo(QuickStart)
