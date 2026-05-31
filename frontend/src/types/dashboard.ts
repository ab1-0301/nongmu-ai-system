// 系统统计
export interface SystemStats {
  total_tasks: number
  total_runs: number
  total_scenes: number
  total_workflows: number
  total_records: number
  avg_close_rate: number
  agent_status: string
  last_check: string
}

// 运行记录
export interface RunRecord {
  run_id: string
  workflow_id: string
  workflow_name: string
  started_at: string
  finished_at: string
  status: 'completed' | 'partial' | 'failed'
  total_tasks: number
  closed: number
  close_rate: number
}

// 告警
export interface Alert {
  id: string
  type: string
  severity: 'high' | 'medium' | 'low'
  title: string
  count: number
  affected: string[]
  latest_time: string
  latest_value: string
}

// Agent 状态
export interface AgentStatus {
  name: string
  status: string
  tools: string[]
  scenes_count: number
  evolution_count: number
}

// 场景信息
export interface SceneInfo {
  scene_id: string
  livestock: string
  season: string
  risk_profile: string
  workflow_id: string
  score: number
}

// 工作流信息
export interface WorkflowInfo {
  workflow_id: string
  name: string
  category: string
  published: boolean
  livestock: string
}

// 数据源
export interface DataSource {
  name: string
  type: string
  count: number
  last_updated: string
}

// Dashboard 聚合数据
export interface DashboardData {
  stats: SystemStats | null
  runs: RunRecord[]
  alerts: Alert[]
  agentStatus: AgentStatus | null
  scenes: SceneInfo[]
  workflows: WorkflowInfo[]
  dataSources: DataSource[]
}

// 角色配置
export type UserRole = 'admin' | 'operator' | 'viewer' | 'newbie'

export interface RoleConfig {
  modules: string[]
  defaultExpanded: string[]
  quickActions: string[]
}

// 用户偏好
export interface DashboardPreferences {
  collapsedModules: string[]
  quickActionsOrder: string[]
  recentRunsLimit: number
  alertSeverityFilter: string[]
  dismissedQuickStart: boolean
}
