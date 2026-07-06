import { useEffect, useState } from 'react'
import { api } from '../../api'

interface AlertItem {
  alert_type: string
  severity: string
  count: number
}

const SEVERITY_MAP: Record<string, { icon: string; color: string; bg: string; border: string; label: string }> = {
  HIGH:   { icon: '\u{1F534}', color: '#dc2626', bg: '#fef2f2', border: '#fca5a5', label: '紧急' },
  MEDIUM: { icon: '\u{26A0}\u{FE0F}',  color: '#d97706', bg: '#fffbeb', border: '#fcd34d', label: '注意' },
  LOW:    { icon: '\u{1F7E2}', color: '#16a34a', bg: '#f0fdf4', border: '#86efac', label: '正常' },
}

const TYPE_LABELS: Record<string, string> = {
  'AMMONIA_HIGH':     '氨气浓度超标',
  'POULTRY_ENV_RISK': '禽舍环境风险',
  'HEAT_STRESS':      '热应激预警',
  'DEATH_RATE':       '死亡率异常',
  'VENTILATION':      '通风异常',
}

const ADVICE_MAP: Record<string, string> = {
  'AMMONIA_HIGH':     '鸡舍氨气偏高，建议开风机通风30分钟。不处理的话鸡容易生病，预计损失200元以上。',
  'POULTRY_ENV_RISK': '禽舍环境指标异常，建议检查温控设备和通风系统，必要时调整饲养密度。',
  'HEAT_STRESS':      '今天温度偏高，鸡容易热应激。建议开启湿帘降温，或增加饮水量。',
  'DEATH_RATE':       '今日死亡率偏高，建议检查饲料和饮水是否正常，必要时联系兽医。',
}

function getAdvice(type: string) {
  return ADVICE_MAP[type] || '该指标出现异常，建议尽快排查原因。'
}

export default function DemoAlerts() {
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [loading, setLoading] = useState(true)
  const [handled, setHandled] = useState<Set<string>>(new Set())

  useEffect(() => {
    api.dashboard.alertsSummary()
      .then(data => setAlerts(Array.isArray(data) ? data : []))
      .catch(() => setAlerts([]))
      .finally(() => setLoading(false))
  }, [])

  const handleConfirm = (key: string) => {
    setHandled(prev => new Set(prev).add(key))
  }

  const totalUnhandled = alerts
    .filter((_, i) => !handled.has(String(i)))
    .reduce((s, a) => s + (a.count || 0), 0)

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
           今日异常
        </h2>
        <div style={{ fontSize: 13, color: '#6b8a7a', marginTop: 4 }}>
          {totalUnhandled > 0
            ? `有 ${totalUnhandled} 个异常需要关注`
            : '✅ 一切正常，没有异常'}
        </div>
      </div>

      {alerts.length === 0 ? (
        <div style={{
          textAlign: 'center', padding: 60, background: '#f0fdf4',
          borderRadius: 16, border: '1px solid #bbf7d0',
        }}>
          <div style={{ fontSize: 48, marginBottom: 12 }}> </div>
          <div style={{ fontSize: 16, color: '#166534' }}>今天没有异常，一切正常！</div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {alerts.map((alert, idx) => {
            const key = String(idx)
            const sev = alert.severity?.toUpperCase() || 'LOW'
            const config = SEVERITY_MAP[sev] || SEVERITY_MAP.LOW
            const isHandled = handled.has(key)
            const title = TYPE_LABELS[alert.alert_type] || alert.alert_type

            return (
              <div key={key} style={{
                background: isHandled ? '#f9fafb' : config.bg,
                border: `1px solid ${isHandled ? '#e5e7eb' : config.border}`,
                borderRadius: 14,
                padding: 16,
                opacity: isHandled ? 0.6 : 1,
                transition: 'all 0.2s',
              }}>
                {/* 第一行：状态 + 标题 + 数量 */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                  <span style={{ fontSize: 18 }}>{config.icon}</span>
                  <span style={{
                    fontSize: 11, fontWeight: 600, color: config.color,
                    background: config.bg, border: `1px solid ${config.border}`,
                    padding: '1px 8px', borderRadius: 8,
                  }}>{config.label}</span>
                  <span style={{ fontSize: 15, fontWeight: 600, color: '#1f2937', flex: 1 }}>
                    {title}
                  </span>
                  <span style={{ fontSize: 20, fontWeight: 700, color: config.color }}>
                    {alert.count}
                  </span>
                  <span style={{ fontSize: 11, color: '#9ca3af' }}>条</span>
                </div>

                {/* AI建议 */}
                <div style={{
                  background: '#fff', borderRadius: 8, padding: '8px 12px',
                  fontSize: 13, color: '#374151', lineHeight: 1.6,
                  borderLeft: `3px solid ${config.color}`, marginLeft: 26,
                }}>
                  <span style={{ fontSize: 11, color: '#9ca3af', marginRight: 6 }}> </span>
                  {getAdvice(alert.alert_type)}
                </div>

                {/* 操作按钮 */}
                {!isHandled ? (
                  <div style={{ display: 'flex', gap: 8, marginTop: 10, paddingLeft: 26 }}>
                    <button
                      onClick={() => handleConfirm(key)}
                      style={{
                        padding: '6px 16px', borderRadius: 8, border: 'none',
                        background: '#16a34a', color: '#fff', fontSize: 13,
                        fontWeight: 500, cursor: 'pointer',
                      }}
                    >✅ 已处理</button>
                    <button style={{
                      padding: '6px 16px', borderRadius: 8,
                      border: '1px solid #d1d5db', background: '#fff',
                      color: '#374151', fontSize: 13, cursor: 'pointer',
                    }}> 转任务</button>
                  </div>
                ) : (
                  <div style={{ paddingLeft: 26, marginTop: 8, fontSize: 12, color: '#16a34a' }}>
                    ✅ 已处理
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
