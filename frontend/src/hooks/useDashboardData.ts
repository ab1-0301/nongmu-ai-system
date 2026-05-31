import { useState, useEffect, useCallback } from 'react'
import { api } from '../api'
import type { DashboardData, SystemStats, RunRecord, Alert, AgentStatus } from '../types/dashboard'

const CACHE_KEY = 'dashboard_cache'
const CACHE_DURATION = 5 * 60 * 1000 // 5分钟缓存

interface CacheData {
  data: DashboardData
  timestamp: number
}

export function useDashboardData() {
  const [data, setData] = useState<DashboardData | null>(() => {
    // 尝试从缓存加载
    const cached = localStorage.getItem(CACHE_KEY)
    if (cached) {
      try {
        const parsed: CacheData = JSON.parse(cached)
        if (Date.now() - parsed.timestamp < CACHE_DURATION) {
          return parsed.data
        }
      } catch {
        // 缓存无效，忽略
      }
    }
    return null
  })
  const [loading, setLoading] = useState(!data)
  const [error, setError] = useState<string | null>(null)

  const fetchData = useCallback(async (force = false) => {
    // 检查缓存
    if (!force && data) {
      const cached = localStorage.getItem(CACHE_KEY)
      if (cached) {
        try {
          const parsed: CacheData = JSON.parse(cached)
          if (Date.now() - parsed.timestamp < CACHE_DURATION) {
            return
          }
        } catch {
          // 继续请求
        }
      }
    }

    setLoading(true)
    setError(null)

    try {
      const [statsRes, runsRes, alertsRes, agentRes] = await Promise.allSettled([
        api.dashboard.stats(),
        api.dashboard.runHistory(5),
        api.dashboard.alertsSummary(),
        api.agents.status(),
      ])

      const newData: DashboardData = {
        stats: statsRes.status === 'fulfilled' ? statsRes.value : null,
        runs: runsRes.status === 'fulfilled' ? runsRes.value : [],
        alerts: alertsRes.status === 'fulfilled' ? alertsRes.value : [],
        agentStatus: agentRes.status === 'fulfilled' ? agentRes.value : null,
        scenes: [],
        workflows: [],
        dataSources: [],
      }

      setData(newData)

      // 写入缓存
      const cacheData: CacheData = {
        data: newData,
        timestamp: Date.now(),
      }
      localStorage.setItem(CACHE_KEY, JSON.stringify(cacheData))
    } catch (e: any) {
      setError(e.message || '加载失败')
    } finally {
      setLoading(false)
    }
  }, [data])

  useEffect(() => {
    fetchData()
  }, [])

  const refetch = useCallback(() => {
    fetchData(true)
  }, [fetchData])

  return { data, loading, error, refetch }
}
