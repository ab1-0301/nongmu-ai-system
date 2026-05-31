export interface WorkflowInfo {
  workflow_id: string
  version: string
  name: string
  category?: string | null
  file: string
  published: boolean
  publish_status?: string
  description?: string
  livestock?: string
}

export interface WorkflowTemplate {
  workflow_id: string
  version: string
  name: string
  category?: string | null
  publish_status?: string
  published?: boolean
  description?: string
  livestock?: string
  parameters?: Record<string, any>
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
}

export interface WorkflowNode {
  id: string
  type: string
  label: string
  x?: number
  y?: number
  config?: Record<string, any>
}

export interface WorkflowEdge {
  from: string
  to: string
  condition?: string
  label?: string
}

export interface RunResult {
  run_id: string
  workflow_id: string
  total_tasks: number
  closed: number
  close_rate: number
  state_transitions: number
}

export interface RunHistoryEntry extends RunResult {
  workflow_name?: string
  version?: string
  status?: string
  started_at?: string
  finished_at?: string
}

export interface ReportEntry {
  run_id: string
  workflow_id?: string
  workflow_name?: string
  version?: string
  status?: string
  started_at?: string
  finished_at?: string
  total_tasks: number
  closed: number
  close_rate: number
  state_transitions?: number
  report_file: string
  report_url: string
  size_kb: number
}

export interface DataSource {
  name: string
  files: number
  files_list: string[]
}

export interface DataPreview {
  headers: string[]
  rows: Record<string, string>[]
  total_preview: number
}

export interface UploadResult {
  filename: string
  rows: number
  status: 'imported' | 'saved'
  record_type: 'environment' | 'feeding'
  note?: string
  source_format?: string
  normalized_file?: string
  detected_fields?: string[]
  auto_analysis?: AutoAnalysis
}

export interface AuthUser {
  username: string
  role: 'admin' | 'operator' | 'data_admin' | 'viewer'
  name: string
  role_label: string
}

export interface LoginResult {
  access_token: string
  token_type: string
  user: AuthUser
}

export interface IngestResult {
  status: string
  record_type: 'environment' | 'feeding'
  rows: number
  dataset: string
  saved_file: string
  note?: string
  auto_analysis?: AutoAnalysis
}

export interface RunAllResult {
  workflows: Record<string, RunResult & { name: string; error?: string }>
  summary: {
    total_workflows: number
    total_tasks: number
    total_closed: number
    close_rate: number
  }
}

// ── 自动分析结果（上传后 Agent 自动返回）──
export interface AutoAnalysis {
  status: string
  livestock?: string
  season?: string
  risk_profile?: string
  environment?: {
    temp_avg: number
    humidity_avg: number
    ammonia_avg: number
    ammonia_trend: string
  }
  match?: {
    method: string
    score: number
    workflow_id: string
  }
  drift?: {
    status: string
    score: number
    summary: string
    opt_id: string
    message?: string
    version?: number
    old_workflow?: string
    new_workflow?: string
  }
  advice?: {
    level: string
    summary: string
    recommendations: string[]
  }
  reason?: string
}

// Agent 进化相关类型
export interface AgentStatus {
  name: string
  tools: string[]
  scenes_count: number
  evolution_count: number
}

export interface SceneFingerprint {
  dataset: string
  livestock: string
  season: string
  temp_avg: number
  humidity_avg: number
  ammonia_avg: number
  ammonia_trend: string
  ammonia_volatility: number
  risk_profile: string
  num_records: number
  heat_index_avg: number
}

export interface MatchResult {
  status: string
  method: string
  similarity?: number
  workflow_id?: string
  hint?: string
}

export interface SceneItem {
  scene_id: string
  livestock: string
  season: string
  workflow_id: string
  score: number
  times_used: number
}

export interface SceneList {
  total: number
  scenes: SceneItem[]
}

export interface GenerationResult {
  status: string
  workflow_id: string
  file: string
  method: string
  scene_id?: string
}

export interface EvalResult {
  workflow_id: string
  total_tasks: number
  closed: number
  close_rate: number
  score: number
  grade: string
}

export interface DriftChange {
  field: string
  old: number | string
  new: number | string
  change_pct: number
  direction: string
}

export interface DriftResult {
  status: string
  opt_id?: string
  drift_score?: number
  dataset?: string
  changes?: DriftChange[]
  summary?: string
  estimated_effect?: string
  current_workflow?: string
  suggested_workflow?: string
  action_required?: string
  message?: string
}

export interface EvolutionResult {
  dataset: string
  workflow_id: string
  method: string
  log: string[]
  duration_seconds: number
  evaluation: EvalResult
}

export interface EvolutionHistory {
  total: number
  history: EvolutionResult[]
}

export interface OptimizationItem {
  opt_id: string
  dataset: string
  status: string
  drift_summary: string
  changes: string  // JSON
  suggested_workflow_id: string
  old_workflow_id: string
  estimated_effect: string
  user_decision: string | null
  decided_at: string | null
  result_score: number | null
  created_at: string
}

export interface PendingOptimizations {
  total: number
  items: OptimizationItem[]
}

export interface OptimizationHistoryResp {
  total: number
  items: OptimizationItem[]
}

// 流程编辑器对比视图类型
export interface CompareOptimization {
  opt_id: string
  dataset: string
  status: string
  drift_summary: string
  changes: DriftChange[]
  estimated_effect: string
  old_workflow_id: string
  suggested_workflow_id: string
  created_at: string
  user_decision: string | null
}

export interface CompareData {
  optimization: CompareOptimization
  current_workflow: WorkflowTemplate | null
  affected_node_types: string[]  // 受漂移影响的节点类型（如 ["trigger", "condition"]）
}
