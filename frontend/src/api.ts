const BASE = '/api'
const TOKEN_KEY = 'agri_ai_access_token'
const AUTH_EVENT = 'agri-ai-auth-changed'

function getToken(): string {
  return window.localStorage.getItem(TOKEN_KEY) || ''
}

function getAuthHeaders(): Record<string, string> {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(BASE + path, { headers: getAuthHeaders() })
  if (!res.ok) throw new Error(res.statusText)
  return res.json()
}

async function post<T>(path: string, body?: any): Promise<T> {
  const res = await fetch(BASE + path, {
    method: 'POST',
    headers: body instanceof FormData ? getAuthHeaders() : { 'Content-Type': 'application/json', ...getAuthHeaders() },
    body: body instanceof FormData ? body : JSON.stringify(body),
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

async function del(path: string): Promise<any> {
  const res = await fetch(BASE + path, { method: 'DELETE', headers: getAuthHeaders() })
  if (!res.ok) throw new Error(res.statusText)
  return res.json()
}

export const api = {
  health: () => get<{ status: string }>('/health'),

  auth: {
    login: (username: string, password: string) => post<import('./types').LoginResult>('/auth/login', { username, password }),
    me: () => get<import('./types').AuthUser>('/auth/me'),
    demoUsers: () => get<Array<{ username: string; password: string; role: string; name: string }>>('/auth/demo-users'),
    setToken: (token: string) => {
      window.localStorage.setItem(TOKEN_KEY, token)
      window.dispatchEvent(new CustomEvent(AUTH_EVENT))
    },
    clearToken: () => {
      window.localStorage.removeItem(TOKEN_KEY)
      window.dispatchEvent(new CustomEvent(AUTH_EVENT))
    },
    hasToken: () => Boolean(getToken()),
    onChange: (callback: () => void) => {
      window.addEventListener(AUTH_EVENT, callback)
      return () => window.removeEventListener(AUTH_EVENT, callback)
    },
  },

  workflows: {
    list: () => get<import('./types').WorkflowInfo[]>('/workflows/'),
    get: (id: string) => get<import('./types').WorkflowTemplate>(`/workflows/${id}`),
    run: (id: string, params?: any) => post<import('./types').RunResult>(`/workflows/${id}/run`, { workflow_id: id, params }),
    runAll: () => post<import('./types').RunAllResult>('/workflows/run-all'),
    upload: (file: File) => {
      const fd = new FormData()
      fd.append('file', file)
      return post('/workflows/', fd)
    },
    create: (data: any) => post<any>('/workflows/create', data),
    update: (id: string, data: any) => fetch(BASE + `/workflows/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify(data),
    }).then(async res => {
      if (!res.ok) throw new Error(await res.text())
      return res.json()
    }),
    delete: (id: string) => del(`/workflows/${id}`),
    refreshRegistry: () => post('/workflows/registry/refresh'),
    getRegistry: () => get<any>('/workflows/registry'),
  },

  dashboard: {
    reports: () => get<import('./types').ReportEntry[]>('/dashboard/reports'),
    latestReport: () => get<import('./types').ReportEntry>('/dashboard/reports/latest'),
    latestTasks: (limit = 50) => get<any>(`/dashboard/tasks/latest?limit=${limit}`),
    runHistory: (limit = 20) => get<import('./types').RunHistoryEntry[]>(`/dashboard/run-history?limit=${limit}`),
    stats: () => get<any>('/dashboard/stats'),
    tasksByStatus: () => get<any[]>('/dashboard/tasks/by-status'),
    tasksByFarm: () => get<any[]>('/dashboard/tasks/by-farm'),
    alertsSummary: () => get<any[]>('/dashboard/alerts/summary'),
  },

  data: {
    sources: () => get<import('./types').DataSource[]>('/data/sources'),
    preview: (dataset: string, file: string, rows = 20) =>
      get<import('./types').DataPreview>(`/data/preview/${dataset}/${file}?rows=${rows}`),
    upload: (file: File, dataset: string, livestock: string) => {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('dataset', dataset)
      fd.append('livestock', livestock)
      return post<import('./types').UploadResult>('/data/upload', fd)
    },
    pushSensor: (payload: any) => post<import('./types').IngestResult>('/data/sensor', payload),
    manualEntry: (payload: any) => post<import('./types').IngestResult>('/data/manual-entry', payload),
    desensitize: () => post('/data/desensitize'),
    desensitizedList: () => get<any[]>('/data/desensitized/list'),
  },

  agents: {
    status: () => get<import('./types').AgentStatus>('/agents/status'),
    extractScene: (dataset: string) => post<import('./types').SceneFingerprint>('/agents/scene/extract', { dataset }),
    matchScene: (dataset: string) => post<import('./types').MatchResult>('/agents/scene/match', { dataset }),
    listScenes: () => get<import('./types').SceneList>('/agents/scenes'),
    generate: (dataset: string, alertType = 'ammonia') =>
      post<import('./types').GenerationResult>('/agents/generate', { dataset, alert_type: alertType }),
    mutate: (dataset: string, baseWorkflowId: string) =>
      post<import('./types').GenerationResult>('/agents/mutate', { dataset, base_workflow_id: baseWorkflowId }),
    evaluate: (workflowId: string, dataset = 'pig') =>
      post<import('./types').EvalResult>('/agents/evaluate', { workflow_id: workflowId, dataset }),
    evolve: (dataset: string, alertType = 'ammonia') =>
      post<import('./types').EvolutionResult>('/agents/evolve', { dataset, alert_type: alertType }),
    driftCheck: (dataset: string) => post<import('./types').DriftResult>('/agents/drift-check', { dataset }),
    analyze: (dataset: string, filePath?: string) => post<any>('/agents/analyze', { dataset, file_path: filePath || '' }),
    pendingOpts: () => get<import('./types').PendingOptimizations>('/agents/optimizations/pending'),
    optHistory: (limit = 50) => get<import('./types').OptimizationHistoryResp>('/agents/optimizations/history?limit=' + limit),
    approveOpt: (optId: string) => post<any>('/agents/optimizations/' + optId + '/approve'),
    rejectOpt: (optId: string) => post<any>('/agents/optimizations/' + optId + '/reject'),
    compare: (optId: string) => get<import('./types').CompareData>('/agents/optimizations/' + optId + '/compare'),
    history: (limit = 10) => get<import('./types').EvolutionHistory>('/agents/history?limit=' + limit),
  },
}
