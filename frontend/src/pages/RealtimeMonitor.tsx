import { useEffect, useState, useRef, useCallback } from 'react'
import { RealtimeChart, AlertTrendChart } from '../components/RealtimeChart'

// ============================================================
// 类型定义
// ============================================================
interface SensorData {
  timestamp: string
  farm_id: string
  barn_id: string
  metrics: {
    temp_in_c: number
    rh_in_pct: number
    ammonia_ppm: number
    heat_index_proxy: number
  }
  _received_at?: string
}

interface AlertData {
  timestamp: string
  farm_id: string
  barn_id: string
  metric: string
  value: number
  threshold: number
  severity: string
  message: string
  scene?: string
  description?: string
}

interface WSMessage {
  type: 'sensor' | 'alert' | 'scene_alert' | 'pong'
  data: any
}

// ============================================================
// 主组件
// ============================================================
export default function RealtimeMonitor() {
  const [sensors, setSensors] = useState<SensorData[]>([])
  const [alerts, setAlerts] = useState<AlertData[]>([])
  const [sceneAlerts, setSceneAlerts] = useState<any[]>([])
  const [connected, setConnected] = useState(false)
  const [stats, setStats] = useState<any>(null)
  const [sceneStats, setSceneStats] = useState<any>(null)
  const [selectedFarm, setSelectedFarm] = useState<string>('all')
  const [alertTab, setAlertTab] = useState<'realtime' | 'history'>('realtime')
  const [historicalAlerts, setHistoricalAlerts] = useState<any[]>([])
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<number | null>(null)

  // ============================================================
  // WebSocket连接
  // ============================================================
  const connectWS = useCallback(() => {
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${wsProtocol}//${window.location.host}/api/realtime/ws`
    const ws = new WebSocket(wsUrl)

    ws.onopen = () => {
      setConnected(true)
      console.log('WebSocket已连接')
      const heartbeat = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send('ping')
        }
      }, 30000)
      ws.addEventListener('close', () => clearInterval(heartbeat))
    }

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data)
        if (msg.type === 'sensor') {
          const data = msg.data as SensorData
          setSensors(prev => [data, ...prev].slice(0, 100))
        } else if (msg.type === 'alert') {
          const data = msg.data as AlertData
          setAlerts(prev => [data, ...prev].slice(0, 50))
        } else if (msg.type === 'scene_alert') {
          const data = msg.data
          setSceneAlerts(prev => [data, ...prev].slice(0, 50))
        }
      } catch (e) {
        console.error('解析WebSocket消息失败:', e)
      }
    }

    ws.onclose = () => {
      setConnected(false)
      console.log('WebSocket断开，3秒后重连...')
      reconnectTimer.current = window.setTimeout(connectWS, 3000)
    }

    ws.onerror = (err) => {
      console.error('WebSocket错误:', err)
      ws.close()
    }

    wsRef.current = ws
  }, [])

  useEffect(() => {
    connectWS()
    fetchStats()
    fetchSceneStats()
    return () => {
      if (wsRef.current) wsRef.current.close()
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
    }
  }, [connectWS])

  // ============================================================
  // REST API
  // ============================================================
  const fetchStats = async () => {
    try {
      const res = await fetch('/api/realtime/status')
      const data = await res.json()
      setStats(data)
    } catch (e) {
      console.error('获取状态失败:', e)
    }
  }

  const fetchSceneStats = async () => {
    try {
      const res = await fetch('/api/realtime/scene/status')
      const data = await res.json()
      setSceneStats(data)
    } catch (e) {
      console.error('获取场景状态失败:', e)
    }
  }

  const fetchHistoricalAlerts = async () => {
    try {
      const res = await fetch('/api/realtime/alerts?source=db&limit=50')
      const data = await res.json()
      setHistoricalAlerts(data.data || [])
    } catch (e) {
      console.error('获取历史告警失败:', e)
    }
  }

  // 切换到历史告警时加载数据
  useEffect(() => {
    if (alertTab === 'history') {
      fetchHistoricalAlerts()
    }
  }, [alertTab])

  // ============================================================
  // 数据处理
  // ============================================================
  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'CRITICAL': return '#ef4444'
      case 'HIGH': return '#f97316'
      case 'MEDIUM': return '#eab308'
      case 'LOW': return '#22c55e'
      default: return '#6b7280'
    }
  }

  const getMetricColor = (metric: string) => {
    const colors: Record<string, string> = {
      temp_in_c: '#ef4444',
      rh_in_pct: '#3b82f6',
      ammonia_ppm: '#f97316',
      heat_index_proxy: '#8b5cf6'
    }
    return colors[metric] || '#6b7280'
  }

  // 按farm+barn分组，取每个圈舍最新数据
  const latestByBarn = new Map<string, SensorData>()
  sensors.forEach(s => {
    const key = `${s.farm_id}-${s.barn_id}`
    if (!latestByBarn.has(key)) {
      latestByBarn.set(key, s)
    }
  })

  // 过滤选中的养殖场
  const filteredSensors = selectedFarm === 'all'
    ? sensors
    : sensors.filter(s => s.farm_id === selectedFarm)

  // 获取所有养殖场ID
  const farmIds = Array.from(new Set(sensors.map(s => s.farm_id))).sort()

  // 合并告警
  const allAlerts = [...sceneAlerts, ...alerts].sort(
    (a, b) => new Date(b.timestamp || b.detected_at).getTime() - new Date(a.timestamp || a.detected_at).getTime()
  )

  return (
    <div style={{ padding: 24, maxWidth: 1600, margin: '0 auto', background: '#f8fafc', minHeight: '100vh' }}>
      {/* 顶部标题栏 */}
      <div style={{
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        marginBottom: 24, padding: '16px 24px', background: '#fff',
        borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
      }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 700, margin: 0, color: '#1e293b' }}>
            ⚡ 实时监控中心
          </h1>
          <p style={{ margin: '4px 0 0', fontSize: 13, color: '#94a3b8' }}>
            传感器数据实时采集 · 场景智能分析 · 异常告警
          </p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {/* 养殖场选择 */}
          <select
            value={selectedFarm}
            onChange={e => setSelectedFarm(e.target.value)}
            style={{
              padding: '6px 12px', borderRadius: 8, border: '1px solid #e2e8f0',
              background: '#fff', fontSize: 13, color: '#475569', cursor: 'pointer'
            }}
          >
            <option value="all">全部养殖场</option>
            {farmIds.map(id => (
              <option key={id} value={id}>{id}</option>
            ))}
          </select>

          {/* 连接状态 */}
          <span style={{
            display: 'inline-flex', alignItems: 'center', gap: 6,
            padding: '6px 14px', borderRadius: 20,
            background: connected ? '#dcfce7' : '#fee2e2',
            color: connected ? '#166534' : '#991b1b',
            fontSize: 13, fontWeight: 500
          }}>
            <span style={{
              width: 8, height: 8, borderRadius: '50%',
              background: connected ? '#22c55e' : '#ef4444',
              animation: connected ? 'pulse 2s infinite' : 'none'
            }} />
            {connected ? '实时连接中' : '连接断开'}
          </span>

          <button onClick={() => { fetchStats(); fetchSceneStats() }} style={{
            padding: '6px 16px', borderRadius: 8, border: '1px solid #e2e8f0',
            background: '#fff', cursor: 'pointer', fontSize: 13, color: '#475569'
          }}>
            ↻ 刷新
          </button>
        </div>
      </div>

      {/* 统计卡片 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 16, marginBottom: 24 }}>
        <StatCard
          title="实时缓冲"
          value={stats?.mqtt?.realtime_buffer_size || 0}
          subtitle="条数据"
          icon=" "
          color="#3b82f6"
        />
        <StatCard
          title="活跃告警"
          value={allAlerts.length}
          subtitle="条"
          icon=" "
          color="#ef4444"
        />
        <StatCard
          title="数据库记录"
          value={stats?.database?.total_readings || 0}
          subtitle="条"
          icon=" ️"
          color="#22c55e"
        />
        <StatCard
          title="活跃传感器"
          value={stats?.database?.active_sensors || 0}
          subtitle="个"
          icon=" "
          color="#8b5cf6"
        />
        <StatCard
          title="场景规则"
          value={sceneStats?.engine?.patterns_registered || 0}
          subtitle="条"
          icon=" "
          color="#f97316"
        />
      </div>

      {/* 主内容区 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 24 }}>
        {/* 左侧：数据展示 */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
          {/* 圈舍数据卡片 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 16, fontWeight: 600, marginBottom: 16, color: '#1e293b' }}>
               各圈舍实时数据
            </h2>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 12 }}>
              {Array.from(latestByBarn.entries()).map(([key, data]) => (
                <SensorCard key={key} data={data} />
              ))}
              {latestByBarn.size === 0 && (
                <div style={{
                  gridColumn: '1 / -1', padding: 48, textAlign: 'center',
                  color: '#94a3b8', background: '#f8fafc', borderRadius: 12
                }}>
                  <div style={{ fontSize: 32, marginBottom: 8 }}> </div>
                  <div>等待传感器数据...</div>
                  <div style={{ fontSize: 12, marginTop: 8 }}>
                    运行 <code style={{ background: '#f1f5f9', padding: '2px 6px', borderRadius: 4 }}>
                      python scripts/sensor_simulator.py
                    </code> 开始推送
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* 实时趋势图 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <RealtimeChart data={filteredSensors} title={` 实时趋势${selectedFarm !== 'all' ? ` (${selectedFarm})` : ''}`} />
          </div>

          {/* 实时数据流 */}
          <div style={{
            background: '#1e293b', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 16, fontWeight: 600, marginBottom: 16, color: '#e2e8f0' }}>
               实时数据流
            </h2>
            <div style={{
              maxHeight: 280, overflowY: 'auto', fontFamily: 'JetBrains Mono, monospace', fontSize: 12,
              scrollbarWidth: 'thin', scrollbarColor: '#475569 transparent'
            }}>
              {filteredSensors.slice(0, 30).map((s, i) => (
                <div key={i} style={{
                  color: '#94a3b8', marginBottom: 6, padding: '4px 8px',
                  borderRadius: 4, background: i % 2 === 0 ? 'rgba(255,255,255,0.02)' : 'transparent'
                }}>
                  <span style={{ color: '#64748b' }}>
                    {new Date(s.timestamp).toLocaleTimeString()}
                  </span>
                  {' '}
                  <span style={{ color: '#60a5fa' }}>{s.farm_id}/{s.barn_id}</span>
                  {' '}
                  <span style={{ color: '#fbbf24' }}>T:{s.metrics.temp_in_c}°C</span>
                  {' '}
                  <span style={{ color: '#34d399' }}>H:{s.metrics.rh_in_pct}%</span>
                  {' '}
                  <span style={{ color: '#f87171' }}>NH3:{s.metrics.ammonia_ppm}ppm</span>
                  {' '}
                  <span style={{ color: '#c084fc' }}>HI:{s.metrics.heat_index_proxy}</span>
                </div>
              ))}
              {filteredSensors.length === 0 && (
                <div style={{ color: '#64748b', textAlign: 'center', padding: 32 }}>
                  等待数据...
                </div>
              )}
            </div>
          </div>
        </div>

        {/* 右侧：告警面板 */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
          {/* 场景引擎状态 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 16, fontWeight: 600, marginBottom: 16, color: '#1e293b' }}>
               场景引擎
            </h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              <div style={{ padding: 12, background: '#f0fdf4', borderRadius: 8 }}>
                <div style={{ fontSize: 11, color: '#166534' }}>缓冲区</div>
                <div style={{ fontSize: 20, fontWeight: 700, color: '#166534' }}>
                  {sceneStats?.engine?.total_readings || 0}
                </div>
              </div>
              <div style={{ padding: 12, background: '#fef3c7', borderRadius: 8 }}>
                <div style={{ fontSize: 11, color: '#92400e' }}>冷却中</div>
                <div style={{ fontSize: 20, fontWeight: 700, color: '#92400e' }}>
                  {sceneStats?.engine?.active_cooldowns || 0}
                </div>
              </div>
            </div>
          </div>

          {/* 告警面板 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)', flex: 1
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <h2 style={{ fontSize: 16, fontWeight: 600, margin: 0, color: '#1e293b' }}>
                 告警中心
              </h2>
              <div style={{ display: 'flex', gap: 4 }}>
                <button
                  onClick={() => setAlertTab('realtime')}
                  style={{
                    padding: '4px 12px', borderRadius: 6, fontSize: 12,
                    background: alertTab === 'realtime' ? '#3b82f6' : '#f1f5f9',
                    color: alertTab === 'realtime' ? '#fff' : '#475569',
                    border: 'none', cursor: 'pointer'
                  }}
                >
                  实时
                </button>
                <button
                  onClick={() => setAlertTab('history')}
                  style={{
                    padding: '4px 12px', borderRadius: 6, fontSize: 12,
                    background: alertTab === 'history' ? '#3b82f6' : '#f1f5f9',
                    color: alertTab === 'history' ? '#fff' : '#475569',
                    border: 'none', cursor: 'pointer'
                  }}
                >
                  历史
                </button>
              </div>
            </div>

            {/* 实时告警 */}
            {alertTab === 'realtime' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 400, overflowY: 'auto' }}>
                {allAlerts.map((alert, i) => (
                  <div key={i} style={{
                    padding: 12, borderRadius: 10,
                    border: `1px solid ${getSeverityColor(alert.severity)}30`,
                    background: `${getSeverityColor(alert.severity)}08`,
                    transition: 'all 0.2s'
                  }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                      <span style={{
                        padding: '2px 8px', borderRadius: 4, fontSize: 11, fontWeight: 600,
                        background: getSeverityColor(alert.severity),
                        color: '#fff'
                      }}>
                        {alert.severity}
                      </span>
                      <span style={{ fontSize: 11, color: '#94a3b8' }}>
                        {new Date(alert.timestamp || alert.detected_at).toLocaleTimeString()}
                      </span>
                    </div>
                    <div style={{ fontSize: 13, fontWeight: 600, color: '#1e293b' }}>
                      {alert.farm_id}/{alert.barn_id}
                    </div>
                    <div style={{ fontSize: 12, color: '#64748b', marginTop: 4 }}>
                      {alert.message || alert.description}
                    </div>
                    {alert.scene && (
                      <div style={{
                        marginTop: 6, padding: '4px 8px', borderRadius: 4,
                        background: '#f1f5f9', fontSize: 11, color: '#475569',
                        display: 'inline-block'
                      }}>
                        {alert.scene}
                      </div>
                    )}
                  </div>
                ))}
                {allAlerts.length === 0 && (
                  <div style={{
                    padding: 48, textAlign: 'center',
                    color: '#94a3b8', background: '#f8fafc', borderRadius: 12
                  }}>
                    <div style={{ fontSize: 32, marginBottom: 8 }}>✅</div>
                    <div>暂无告警</div>
                    <div style={{ fontSize: 12, marginTop: 4 }}>系统运行正常</div>
                  </div>
                )}
              </div>
            )}

            {/* 历史告警 */}
            {alertTab === 'history' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 400, overflowY: 'auto' }}>
                {historicalAlerts.map((alert, i) => (
                  <div key={i} style={{
                    padding: 12, borderRadius: 10,
                    border: `1px solid ${getSeverityColor(alert.severity)}30`,
                    background: `${getSeverityColor(alert.severity)}08`
                  }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                      <span style={{
                        padding: '2px 8px', borderRadius: 4, fontSize: 11, fontWeight: 600,
                        background: getSeverityColor(alert.severity),
                        color: '#fff'
                      }}>
                        {alert.severity}
                      </span>
                      <span style={{ fontSize: 11, color: '#94a3b8' }}>
                        {new Date(alert.timestamp).toLocaleString()}
                      </span>
                    </div>
                    <div style={{ fontSize: 13, fontWeight: 600, color: '#1e293b' }}>
                      {alert.farm_id}/{alert.barn_id}
                    </div>
                    <div style={{ fontSize: 12, color: '#64748b', marginTop: 4 }}>
                      {alert.message}
                    </div>
                    <div style={{ marginTop: 6, fontSize: 11, color: '#94a3b8' }}>
                      {alert.metric}: {alert.value} (阈值: {alert.threshold})
                    </div>
                  </div>
                ))}
                {historicalAlerts.length === 0 && (
                  <div style={{
                    padding: 48, textAlign: 'center',
                    color: '#94a3b8', background: '#f8fafc', borderRadius: 12
                  }}>
                    <div style={{ fontSize: 32, marginBottom: 8 }}> </div>
                    <div>暂无历史告警</div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 告警趋势图 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <AlertTrendChart alerts={allAlerts} />
          </div>
        </div>
      </div>

      {/* 底部状态栏 */}
      <div style={{
        marginTop: 24, padding: '12px 24px', background: '#fff',
        borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,0.08)',
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        fontSize: 12, color: '#94a3b8'
      }}>
        <div>
          MQTT Broker: localhost:1883 | 数据库: {stats?.database?.db_path?.split('/').pop() || 'realtime.db'}
        </div>
        <div>
          更新时间: {new Date().toLocaleTimeString()} | 缓冲: {stats?.mqtt?.realtime_buffer_size || 0} 条
        </div>
      </div>
    </div>
  )
}

// ============================================================
// 子组件
// ============================================================

function StatCard({ title, value, subtitle, icon, color }: {
  title: string; value: number; subtitle: string; icon: string; color: string
}) {
  return (
    <div style={{
      padding: 20, borderRadius: 12, background: '#fff',
      boxShadow: '0 1px 3px rgba(0,0,0,0.08)',
      borderLeft: `4px solid ${color}`
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ fontSize: 12, color: '#94a3b8', marginBottom: 8 }}>{title}</div>
          <div style={{ fontSize: 28, fontWeight: 700, color }}>{value}</div>
          <div style={{ fontSize: 11, color: '#94a3b8' }}>{subtitle}</div>
        </div>
        <div style={{ fontSize: 24 }}>{icon}</div>
      </div>
    </div>
  )
}

function SensorCard({ data }: { data: SensorData }) {
  const m = data.metrics
  const getHeatLevel = (hi: number) => {
    if (hi >= 9) return { label: '危险', color: '#ef4444' }
    if (hi >= 7) return { label: '警告', color: '#f97316' }
    if (hi >= 5) return { label: '注意', color: '#eab308' }
    return { label: '正常', color: '#22c55e' }
  }
  const heatLevel = getHeatLevel(m.heat_index_proxy)

  return (
    <div style={{
      padding: 16, borderRadius: 12, background: '#fff',
      border: '1px solid #e2e8f0', transition: 'all 0.2s',
      cursor: 'default'
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ fontWeight: 600, fontSize: 13, color: '#1e293b' }}>
          {data.farm_id} / {data.barn_id}
        </span>
        <span style={{
          padding: '2px 8px', borderRadius: 4, fontSize: 10, fontWeight: 600,
          background: `${heatLevel.color}15`, color: heatLevel.color
        }}>
          {heatLevel.label}
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
        <MetricItem label="温度" value={m.temp_in_c} unit="°C" color="#ef4444" icon=" ️" />
        <MetricItem label="湿度" value={m.rh_in_pct} unit="%" color="#3b82f6" icon=" " />
        <MetricItem label="氨气" value={m.ammonia_ppm} unit="ppm" color="#f97316" icon="☁️" />
        <MetricItem label="热应激" value={m.heat_index_proxy} unit="" color="#8b5cf6" icon=" " />
      </div>
      <div style={{ marginTop: 8, fontSize: 10, color: '#94a3b8', textAlign: 'right' }}>
        {new Date(data.timestamp).toLocaleTimeString()}
      </div>
    </div>
  )
}

function MetricItem({ label, value, unit, color, icon }: {
  label: string; value: number; unit: string; color: string; icon: string
}) {
  return (
    <div style={{
      padding: '8px 10px', borderRadius: 8,
      background: `${color}08`, border: `1px solid ${color}20`
    }}>
      <div style={{ fontSize: 10, color: '#94a3b8', marginBottom: 2 }}>{icon} {label}</div>
      <div style={{ fontSize: 16, fontWeight: 700, color }}>
        {value}{unit}
      </div>
    </div>
  )
}
