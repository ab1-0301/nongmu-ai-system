import { useState, useEffect } from 'react'
import type { UserRole, RoleConfig } from '../types/dashboard'

const ROLE_CONFIGS: Record<UserRole, RoleConfig> = {
  admin: {
    modules: ['quickStart', 'quickActions', 'systemStatus', 'recentRuns', 'alertCenter', 'dataQuality'],
    defaultExpanded: ['systemStatus', 'alertCenter'],
    quickActions: ['upload', 'analyze', 'workflow', 'reports'],
  },
  operator: {
    modules: ['quickActions', 'recentRuns', 'alertCenter', 'dataQuality'],
    defaultExpanded: ['alertCenter'],
    quickActions: ['upload', 'analyze', 'reports'],
  },
  viewer: {
    modules: ['systemStatus', 'recentRuns', 'dataQuality'],
    defaultExpanded: ['recentRuns'],
    quickActions: ['reports'],
  },
  newbie: {
    modules: ['quickStart', 'quickActions'],
    defaultExpanded: ['quickStart'],
    quickActions: ['upload'],
  },
}

export function useRoleConfig() {
  const [role, setRole] = useState<UserRole>(() => {
    const saved = localStorage.getItem('user_role')
    if (saved && saved in ROLE_CONFIGS) {
      return saved as UserRole
    }
    return 'admin' // 默认管理员
  })

  const [config, setConfig] = useState<RoleConfig>(ROLE_CONFIGS[role])

  useEffect(() => {
    setConfig(ROLE_CONFIGS[role])
    localStorage.setItem('user_role', role)
  }, [role])

  const isModuleVisible = (moduleId: string) => {
    return config.modules.includes(moduleId)
  }

  const isModuleExpanded = (moduleId: string) => {
    return config.defaultExpanded.includes(moduleId)
  }

  const getQuickActions = () => {
    return config.quickActions
  }

  return {
    role,
    setRole,
    config,
    isModuleVisible,
    isModuleExpanded,
    getQuickActions,
  }
}
