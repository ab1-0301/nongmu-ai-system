import { useEffect, useState, useRef } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'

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
}

interface ChartDataPoint {
  time: string
  temp: number
  humidity: number
  ammonia: number
  heatIndex: number
}

export function RealtimeChart({ data, title }: { data: SensorData[]; title: string }) {
  // 将传感器数据转换为图表数据
  const chartData: ChartDataPoint[] = data
    .slice(-30)  // 最近30条
    .reverse()
    .map(d => ({
      time: new Date(d.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
      temp: d.metrics.temp_in_c,
      humidity: d.metrics.rh_in_pct,
      ammonia: d.metrics.ammonia_ppm,
      heatIndex: d.metrics.heat_index_proxy,
    }))

  return (
    <div style={{
      background: '#fff',
      borderRadius: 12,
      padding: 20,
      border: '1px solid #e5e7eb',
      boxShadow: '0 1px 3px rgba(0,0,0,0.05)'
    }}>
      <h3 style={{ fontSize: 16, fontWeight: 600, marginBottom: 16, color: '#1f2937' }}>
        {title}
      </h3>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis
            dataKey="time"
            tick={{ fontSize: 11, fill: '#6b7280' }}
            interval="preserveStartEnd"
          />
          <YAxis tick={{ fontSize: 11, fill: '#6b7280' }} />
          <Tooltip
            contentStyle={{
              background: '#fff',
              border: '1px solid #e5e7eb',
              borderRadius: 8,
              fontSize: 12
            }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line
            type="monotone"
            dataKey="temp"
            name="温度(°C)"
            stroke="#ef4444"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <Line
            type="monotone"
            dataKey="humidity"
            name="湿度(%)"
            stroke="#3b82f6"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <Line
            type="monotone"
            dataKey="ammonia"
            name="氨气(ppm)"
            stroke="#f97316"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

export function AlertTrendChart({ alerts }: { alerts: any[] }) {
  // 按时间聚合告警
  const alertCounts = new Map<string, { CRITICAL: number; HIGH: number; MEDIUM: number }>()

  alerts.forEach(a => {
    const time = new Date(a.timestamp || a.detected_at).toLocaleTimeString('zh-CN', {
      hour: '2-digit',
      minute: '2-digit'
    })
    if (!alertCounts.has(time)) {
      alertCounts.set(time, { CRITICAL: 0, HIGH: 0, MEDIUM: 0 })
    }
    const severity = a.severity || 'MEDIUM'
    const counts = alertCounts.get(time)!
    if (severity in counts) {
      counts[severity as keyof typeof counts]++
    }
  })

  const chartData = Array.from(alertCounts.entries())
    .slice(-20)
    .map(([time, counts]) => ({
      time,
      ...counts,
    }))

  return (
    <div style={{
      background: '#fff',
      borderRadius: 12,
      padding: 20,
      border: '1px solid #e5e7eb',
      boxShadow: '0 1px 3px rgba(0,0,0,0.05)'
    }}>
      <h3 style={{ fontSize: 16, fontWeight: 600, marginBottom: 16, color: '#1f2937' }}>
         告警趋势
      </h3>
      <ResponsiveContainer width="100%" height={250}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis dataKey="time" tick={{ fontSize: 11, fill: '#6b7280' }} />
          <YAxis tick={{ fontSize: 11, fill: '#6b7280' }} />
          <Tooltip contentStyle={{ background: '#fff', border: '1px solid #e5e7eb', borderRadius: 8, fontSize: 12 }} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line type="monotone" dataKey="CRITICAL" name="危险" stroke="#ef4444" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="HIGH" name="警告" stroke="#f97316" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="MEDIUM" name="注意" stroke="#eab308" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
