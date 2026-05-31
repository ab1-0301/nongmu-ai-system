import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { WorkflowEdge, WorkflowInfo, WorkflowNode, WorkflowTemplate, CompareData, DriftChange } from '../types'

type NodeTypeMeta = {
 type: string
 label: string
 icon: string
 color: string
 bg: string
 hint: string
}

type FieldSchema = {
 path: string
 label: string
 kind: 'text' | 'textarea' | 'number' | 'select'
 placeholder?: string
 options?: { value: string; label: string }[]
 valueType?: 'string' | 'number' | 'boolean'
}

type QuickPreset = {
 id: string
 name: string
 description: string
 livestock: string
 nodes: Array<{ type: string; label: string; config?: Record<string, any> }>
 edges?: WorkflowEdge[]
}

const NODE_TYPES: NodeTypeMeta[] = [
 { type: 'trigger', label: '触发器', icon: '', color: '#1a6b5b', bg: '#e6f4f1', hint: '从环境或饲喂数据里找出触发条件' },
 { type: 'condition', label: '条件判断', icon: '', color: '#2874a6', bg: '#eaf6fa', hint: '把高风险和一般风险分开' },
 { type: 'ai', label: 'AI 分析', icon: '', color: '#6b46c1', bg: '#f4eefb', hint: '给出解释和处置建议' },
 { type: 'notification', label: '通知', icon: '', color: '#b7791f', bg: '#fff8e1', hint: '把告警发给指定渠道' },
 { type: 'approval', label: '审批', icon: '', color: '#2f855a', bg: '#e6fffa', hint: '需要人工确认时使用' },
 { type: 'task', label: '任务节点', icon: '', color: '#7b4ea3', bg: '#f3edf8', hint: '生成待办任务给执行人' },
 { type: 'writeback', label: '回写', icon: '', color: '#c05621', bg: '#fef4ec', hint: '把闭环结果写回数据' },
 { type: 'report', label: '报告', icon: '', color: '#c53030', bg: '#fef0f0', hint: '生成报表或看板摘要' },
]

const DEFAULT_NODE_CONFIG: Record<string, Record<string, any>> = {
 trigger: {
 source: 'environment_readings',
 field: 'ammonia_ppm',
 comparison: 'gte',
 threshold: 12,
 output_context_key: 'alerts',
 },
 condition: {
 field: 'ammonia_ppm',
 branches: {
 HIGH: { comparison: 'gte', value: 18 },
 MEDIUM: { default: true },
 },
 },
 ai: {
 provider: 'deepseek',
 mode: 'ammonia',
 output_context_key: 'ai_advice',
 },
 notification: {
 channel: 'console',
 message_template: '请处理 {barn_id} 告警，当前值 {value}',
 },
 approval: {
 approver: '值班主管',
 },
 task: {
 assignee: '值班人员',
 title_template: '告警处置任务',
 suggestion: '请检查现场并处置',
 output_context_key: 'tasks',
 },
 writeback: {
 close_rate: 0.9,
 output_context_key: 'feedback',
 },
 report: {
 format: 'dashboard',
 title: '工作流运行报告',
 output_dir: 'output/reports/',
 },
}

const NODE_FIELD_SCHEMAS: Record<string, FieldSchema[]> = {
 trigger: [
 {
 path: 'source',
 label: '数据来源',
 kind: 'select',
 options: [
 { value: 'environment_readings', label: '环境数据' },
 { value: 'feeding_records', label: '饲喂数据' },
 ],
 },
 { path: 'field', label: '监测字段', kind: 'text', placeholder: '例如 ammonia_ppm / feed_kg' },
 {
 path: 'comparison',
 label: '触发条件',
 kind: 'select',
 options: [
 { value: 'gte', label: '大于等于' },
 { value: 'gt', label: '大于' },
 { value: 'lte', label: '小于等于' },
 { value: 'lt', label: '小于' },
 { value: 'eq', label: '等于' },
 ],
 },
 { path: 'threshold', label: '阈值', kind: 'number', valueType: 'number' },
 { path: 'output_context_key', label: '输出变量名', kind: 'text', placeholder: 'alerts' },
 ],
 condition: [
 { path: 'field', label: '判断字段', kind: 'text', placeholder: '例如 ammonia_ppm' },
 {
 path: 'branches.HIGH.comparison',
 label: '高风险条件',
 kind: 'select',
 options: [
 { value: 'gte', label: '大于等于' },
 { value: 'gt', label: '大于' },
 { value: 'lte', label: '小于等于' },
 { value: 'lt', label: '小于' },
 ],
 },
 { path: 'branches.HIGH.value', label: '高风险阈值', kind: 'number', valueType: 'number' },
 {
 path: 'branches.MEDIUM.default',
 label: '保底分支',
 kind: 'select',
 valueType: 'boolean',
 options: [
 { value: 'true', label: '是' },
 { value: 'false', label: '否' },
 ],
 },
 ],
 ai: [
 { path: 'provider', label: 'AI 提供方', kind: 'text', placeholder: 'deepseek' },
 { path: 'mode', label: '分析模式', kind: 'text', placeholder: 'ammonia / feeding / poultry' },
 { path: 'output_context_key', label: '输出变量名', kind: 'text', placeholder: 'ai_advice' },
 ],
 notification: [
 {
 path: 'channel',
 label: '通知渠道',
 kind: 'select',
 options: [
 { value: 'console', label: '控制台' },
 { value: 'dashboard', label: '看板' },
 { value: 'sms', label: '短信' },
 { value: 'wechat', label: '企业微信' },
 ],
 },
 { path: 'message_template', label: '通知内容', kind: 'textarea', placeholder: '请处理 {barn_id} 告警，当前值 {value}' },
 ],
 approval: [
 { path: 'approver', label: '审批人', kind: 'text', placeholder: '值班主管' },
 ],
 task: [
 { path: 'assignee', label: '执行人', kind: 'text', placeholder: '值班人员' },
 { path: 'title_template', label: '任务标题', kind: 'text', placeholder: '告警处置任务' },
 { path: 'suggestion', label: '处理建议', kind: 'textarea', placeholder: '请检查现场并处置' },
 { path: 'output_context_key', label: '输出变量名', kind: 'text', placeholder: 'tasks' },
 ],
 writeback: [
 { path: 'close_rate', label: '预计闭环率', kind: 'number', valueType: 'number' },
 { path: 'output_context_key', label: '输出变量名', kind: 'text', placeholder: 'feedback' },
 ],
 report: [
 {
 path: 'format',
 label: '报告形式',
 kind: 'select',
 options: [
 { value: 'dashboard', label: '看板' },
 { value: 'html', label: 'HTML' },
 { value: 'json', label: 'JSON' },
 ],
 },
 { path: 'title', label: '报告标题', kind: 'text', placeholder: '工作流运行报告' },
 { path: 'output_dir', label: '输出目录', kind: 'text', placeholder: 'output/reports/' },
 ],
}

const QUICK_PRESETS: QuickPreset[] = [
 {
 id: 'ammonia-close-loop',
 name: '氨气告警闭环',
 description: '常见的告警识别、分析、通知、任务、回写完整链路。',
 livestock: 'pig',
 nodes: [
 { type: 'trigger', label: '氨气触发' },
 { type: 'condition', label: '风险分级' },
 { type: 'ai', label: 'AI 建议' },
 { type: 'notification', label: '发送通知' },
 { type: 'task', label: '生成任务' },
 { type: 'writeback', label: '闭环回写' },
 { type: 'report', label: '输出报告' },
 ],
 edges: [
 { from: 'preset_0', to: 'preset_1' },
 { from: 'preset_1', to: 'preset_2', condition: 'HIGH' },
 { from: 'preset_1', to: 'preset_3', condition: 'MEDIUM' },
 { from: 'preset_2', to: 'preset_3' },
 { from: 'preset_3', to: 'preset_4' },
 { from: 'preset_4', to: 'preset_5' },
 { from: 'preset_5', to: 'preset_6' },
 ],
 },
 {
 id: 'feeding-watch',
 name: '饲喂异常处理',
 description: '适合饲料、饮水、产蛋等异常监测，偏简单线性流程。',
 livestock: 'poultry',
 nodes: [
 {
 type: 'trigger',
 label: '饲喂触发',
 config: {
 source: 'feeding_records',
 field: 'feed_kg',
 comparison: 'lte',
 threshold: 280,
 output_context_key: 'alerts',
 },
 },
 { type: 'ai', label: '异常分析', config: { provider: 'deepseek', mode: 'feeding', output_context_key: 'ai_advice' } },
 { type: 'notification', label: '提醒值班' },
 { type: 'task', label: '派发任务', config: { assignee: '饲养员', title_template: '饲喂异常排查', suggestion: '核对料线和饮水系统', output_context_key: 'tasks' } },
 { type: 'report', label: '日报输出' },
 ],
 },
 {
 id: 'quick-report',
 name: '快速巡检报告',
 description: '只要把数据触发后直接产出报告，适合入门。',
 livestock: 'pig',
 nodes: [
 { type: 'trigger', label: '数据触发' },
 { type: 'report', label: '生成报告', config: { format: 'dashboard', title: '巡检报告', output_dir: 'output/reports/' } },
 ],
 },
]

function getNodeMeta(type: string) {
 return NODE_TYPES.find(item => item.type === type) || NODE_TYPES[0]
}

function cloneDefaultConfig(type: string) {
 return structuredClone(DEFAULT_NODE_CONFIG[type] ?? {})
}

function normalizeNodes(input: WorkflowNode[]) {
 return input.map((node, index) => ({
 ...node,
 x: typeof node.x === 'number' ? node.x : 40 + (index % 4) * 170,
 y: typeof node.y === 'number' ? node.y : 90 + Math.floor(index / 4) * 130,
 config: node.config ?? {},
 }))
}

function layoutNodes(input: WorkflowNode[]) {
 return input.map((node, index) => ({
 ...node,
 x: 40 + (index % 4) * 170,
 y: 90 + Math.floor(index / 4) * 130,
 }))
}

function buildLinearEdges(nodes: WorkflowNode[]): WorkflowEdge[] {
 return nodes.slice(1).map((node, index) => ({
 from: nodes[index].id,
 to: node.id,
 }))
}

function getNestedValue(obj: Record<string, any>, path: string) {
 return path.split('.').reduce<any>((acc, key) => (acc == null ? undefined : acc[key]), obj)
}

function setNestedValue(obj: Record<string, any>, path: string, value: any) {
 const next = structuredClone(obj)
 const keys = path.split('.')
 let cursor: Record<string, any> = next
 keys.forEach((key, index) => {
 if (index === keys.length - 1) {
 cursor[key] = value
 return
 }
 if (typeof cursor[key] !== 'object' || cursor[key] == null || Array.isArray(cursor[key])) {
 cursor[key] = {}
 }
 cursor = cursor[key]
 })
 return next
}

function parseFieldValue(schema: FieldSchema, raw: string) {
 if (schema.valueType === 'number') {
 return raw === '' ? '' : Number(raw)
 }
 if (schema.valueType === 'boolean') {
 return raw === 'true'
 }
 return raw
}

function createPresetNodes(preset: QuickPreset) {
 const nodes = preset.nodes.map((node, index) => ({
 id: `preset_${index}`,
 type: node.type,
 label: node.label,
 config: {
 ...cloneDefaultConfig(node.type),
 ...(node.config ?? {}),
 },
 }))
 return layoutNodes(nodes)
}

export default function WorkflowEditor() {
 const [wfList, setWfList] = useState<WorkflowInfo[]>([])
 const [selectedId, setSelectedId] = useState('')
 const [template, setTemplate] = useState<WorkflowTemplate | null>(null)
 const [nodes, setNodes] = useState<WorkflowNode[]>([])
 const [edges, setEdges] = useState<WorkflowEdge[]>([])
 const [selectedNodeId, setSelectedNodeId] = useState('')
 const [status, setStatus] = useState('')
 const [showCreate, setShowCreate] = useState(false)
 const [newName, setNewName] = useState('')
 const [newDesc, setNewDesc] = useState('')
 const [newLivestock, setNewLivestock] = useState('pig')
 const [newType, setNewType] = useState('trigger')
 const [newLabel, setNewLabel] = useState('')
 const [editLabel, setEditLabel] = useState('')
 const [draftConfig, setDraftConfig] = useState<Record<string, any>>({})
 const [advancedConfigText, setAdvancedConfigText] = useState('{}')
 const [showAdvancedConfig, setShowAdvancedConfig] = useState(false)
 const [edgeFrom, setEdgeFrom] = useState('')
 const [edgeTo, setEdgeTo] = useState('')
 const [edgeCondition, setEdgeCondition] = useState('')
 const [importing, setImporting] = useState(false)
 const [running, setRunning] = useState(false)
 const [runResult, setRunResult] = useState<any>(null)
 const [autoConnect, setAutoConnect] = useState(true)
 const uploadRef = useRef<HTMLInputElement | null>(null)

 // ── 对比视图 ──
 const [searchParams] = useSearchParams()
 const compareOptId = searchParams.get('compare') || ''
 const [compareData, setCompareData] = useState<CompareData | null>(null)
 const [compareLoading, setCompareLoading] = useState(false)
 const [compareError, setCompareError] = useState('')
 const [compareApproving, setCompareApproving] = useState(false)

 const selectedNode = nodes.find(node => node.id === selectedNodeId) || null
 const selectedMeta = selectedNode ? getNodeMeta(selectedNode.type) : null
 const selectedFields = useMemo(
 () => (selectedNode ? NODE_FIELD_SCHEMAS[selectedNode.type] ?? [] : []),
 [selectedNode],
 )

 useEffect(() => {
 refreshList()
 }, [])

 // 监听来自 Workbench 的外部工作流载入请求
 useEffect(() => {
 const handler = (e: Event) => {
 const detail = (e as CustomEvent).detail
 if (detail?.template) {
 const t = detail.template
 setTemplate(t)
 setNodes(normalizeNodes(t.nodes || []))
 setEdges(t.edges || [])
 setSelectedId(t.workflow_id || '')
 setSelectedNodeId('')
 setStatus(` 已载入进化结果: ${t.name || t.workflow_id}`)
 }
 }
 window.addEventListener('workbench-load-wf', handler)
 return () => window.removeEventListener('workbench-load-wf', handler)
 }, [])

 // 加载对比数据
 useEffect(() => {
 if (!compareOptId) {
 setCompareData(null)
 return
 }
 setCompareLoading(true)
 setCompareError('')
 api.agents.compare(compareOptId).then(data => {
 setCompareData(data)
 // 如果有当前工作流，自动加载到编辑器中
 if (data.current_workflow?.workflow_id) {
 setSelectedId(data.current_workflow.workflow_id)
 setTemplate(data.current_workflow)
 setNodes(normalizeNodes(data.current_workflow.nodes || []))
 setEdges(data.current_workflow.edges || [])
 setStatus(` 对比模式: ${data.optimization.drift_summary}`)
 }
 }).catch(err => {
 setCompareError(err.message)
 }).finally(() => {
 setCompareLoading(false)
 })
 }, [compareOptId])

 // 处理对比面板中的操作
 const handleCompareApprove = async () => {
 if (!compareData) return
 setCompareApproving(true)
 try {
 await api.agents.approveOpt(compareData.optimization.opt_id)
 setStatus(' 已批准优化，AI 正在生成新工作流...')
 setCompareData(null)
 await refreshList()
 setStatus(' 优化已应用，请刷新列表查看新工作流')
 } catch (e: any) {
 setCompareError(e.message)
 } finally {
 setCompareApproving(false)
 }
 }

 const handleCompareReject = async () => {
 if (!compareData) return
 try {
 await api.agents.rejectOpt(compareData.optimization.opt_id)
 setStatus(' 已拒绝优化提案')
 setCompareData(null)
 } catch (e: any) {
 setCompareError(e.message)
 }
 }

 const closeCompare = () => {
 setCompareData(null)
 // 清除 URL 参数
 const newParams = new URLSearchParams(searchParams)
 newParams.delete('compare')
 const newUrl = newParams.toString()
 ? `${window.location.pathname}?${newParams}`
 : window.location.pathname
 window.history.replaceState({}, '', newUrl)
 }

 useEffect(() => {
 if (!selectedNode) return
 const nextConfig = structuredClone(selectedNode.config ?? {})
 setEditLabel(selectedNode.label || '')
 setDraftConfig(nextConfig)
 setAdvancedConfigText(JSON.stringify(nextConfig, null, 2))
 }, [selectedNode])

 const refreshList = async () => {
 try {
 setWfList(await api.workflows.list())
 } catch {
 setWfList([])
 }
 }

 const loadWF = async (wfId: string) => {
 setSelectedId(wfId)
 try {
 const loaded = await api.workflows.get(wfId)
 setTemplate(loaded)
 setNodes(normalizeNodes(loaded.nodes || []))
 setEdges(loaded.edges || [])
 setSelectedNodeId('')
 setStatus(` 已加载: ${loaded.name}`)
 } catch (e: any) {
 setStatus(' 加载失败: ' + e.message)
 }
 }

 const createWorkflow = async () => {
 if (!newName.trim()) {
 setStatus(' 请输入名称')
 return
 }
 try {
 const created = await api.workflows.create({
 name: newName,
 description: newDesc,
 livestock: newLivestock,
 nodes,
 edges,
 })
 setStatus(` 已创建: ${created.name}`)
 setShowCreate(false)
 setNewName('')
 setNewDesc('')
 await refreshList()
 await loadWF(created.workflow_id)
 } catch (e: any) {
 setStatus(' 创建失败: ' + e.message)
 }
 }

 const applyPreset = (preset: QuickPreset) => {
 const presetNodes = createPresetNodes(preset)
 const presetEdges = (preset.edges ?? buildLinearEdges(presetNodes)).map(edge => ({ ...edge }))
 setNodes(presetNodes)
 setEdges(presetEdges)
 setSelectedNodeId(presetNodes[0]?.id || '')
 setNewLivestock(preset.livestock)
 setStatus(` 已套用模板: ${preset.name}`)
 }

 const addNode = () => {
 const meta = getNodeMeta(newType)
 const id = `node_${Date.now()}`
 const label = newLabel.trim() || meta.label
 const newNode: WorkflowNode = {
 id,
 type: newType,
 label,
 x: 40 + (nodes.length % 4) * 170,
 y: 90 + Math.floor(nodes.length / 4) * 130,
 config: cloneDefaultConfig(newType),
 }

 const nextNodes = [...nodes, newNode]
 const parentId = selectedNodeId || nodes[nodes.length - 1]?.id
 const shouldAddEdge = autoConnect && parentId && parentId !== id && !edges.find(edge => edge.from === parentId && edge.to === id)
 const nextEdges = shouldAddEdge ? [...edges, { from: parentId, to: id }] : edges

 setNodes(nextNodes)
 setEdges(nextEdges)
 setSelectedNodeId(id)
 setStatus(` 已添加节点: ${label}${shouldAddEdge ? '，并自动连线' : ''}`)
 setNewLabel('')
 }

 const updateNode = () => {
 if (!selectedNode) return

 let nextConfig = draftConfig
 if (showAdvancedConfig) {
 try {
 nextConfig = advancedConfigText.trim() ? JSON.parse(advancedConfigText) : {}
 } catch (e: any) {
 setStatus(' 节点配置 JSON 无效: ' + e.message)
 return
 }
 }

 setNodes(nodes.map(node => (
 node.id === selectedNode.id
 ? { ...node, label: editLabel.trim() || node.label, config: nextConfig }
 : node
 )))
 setStatus(' 节点已更新')
 }

 const resetNodeConfig = () => {
 if (!selectedNode) return
 const nextConfig = cloneDefaultConfig(selectedNode.type)
 setDraftConfig(nextConfig)
 setAdvancedConfigText(JSON.stringify(nextConfig, null, 2))
 setStatus(' 已恢复默认配置')
 }

 const deleteNode = (nodeId: string) => {
 setNodes(nodes.filter(node => node.id !== nodeId))
 setEdges(edges.filter(edge => edge.from !== nodeId && edge.to !== nodeId))
 if (selectedNodeId === nodeId) setSelectedNodeId('')
 setStatus(' 节点已删除')
 }

 const autoLayout = () => {
 setNodes(layoutNodes(nodes))
 setStatus(' 节点已自动排版')
 }

 const autoBuildEdges = () => {
 const sorted = [...nodes].sort((a, b) => {
 const ay = a.y ?? 0
 const by = b.y ?? 0
 if (ay !== by) return ay - by
 return (a.x ?? 0) - (b.x ?? 0)
 })
 setEdges(buildLinearEdges(sorted))
 setStatus(' 已按节点顺序自动连线')
 }

 const addEdge = () => {
 if (!edgeFrom || !edgeTo) {
 setStatus(' 请选择起点和终点')
 return
 }
 if (edgeFrom === edgeTo) {
 setStatus(' 不能连接同一个节点')
 return
 }
 if (edges.find(edge => edge.from === edgeFrom && edge.to === edgeTo && (edge.condition || '') === edgeCondition.trim())) {
 setStatus(' 连线已存在')
 return
 }
 setEdges([...edges, { from: edgeFrom, to: edgeTo, condition: edgeCondition.trim() || undefined }])
 setStatus(' 已添加连线')
 setEdgeCondition('')
 }

 const deleteEdge = (from: string, to: string, condition?: string) => {
 setEdges(edges.filter(edge => !(edge.from === from && edge.to === to && (edge.condition || '') === (condition || ''))))
 setStatus(' 连线已删除')
 }

 const clearCanvas = () => {
 setNodes([])
 setEdges([])
 setSelectedNodeId('')
 setStatus(' 画布已清空')
 }

 const saveWF = async () => {
 if (!selectedId || !template) {
 setShowCreate(true)
 setStatus(' 当前是未命名流程，请先填写名称后创建')
 return
 }
 try {
 await api.workflows.update(selectedId, { ...template, nodes, edges })
 setStatus(' 已保存')
 await refreshList()
 } catch (e: any) {
 setStatus(' 保存失败: ' + e.message)
 }
 }

 const exportWF = () => {
 const payload = {
 ...(template ?? {
 workflow_id: selectedId || `wf_${Date.now()}`,
 version: '1.0.0',
 name: newName || '未命名工作流',
 }),
 nodes,
 edges,
 }
 const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
 const url = URL.createObjectURL(blob)
 const a = document.createElement('a')
 a.href = url
 a.download = `workflow_${selectedId || 'new'}.json`
 a.click()
 URL.revokeObjectURL(url)
 setStatus(' 已导出')
 }


 const runWF = async () => {
   if (!selectedId) {
     setStatus('⚠️ 请先选择或保存一个工作流')
     return
   }
   setRunning(true)
   setRunResult(null)
   setStatus('⏳ 正在运行工作流...')
   try {
     const result = await api.workflows.run(selectedId)
     setRunResult(result)
     const total = result.total_tasks ?? 0
     const closed = result.closed ?? 0
     const rate = result.close_rate ?? 0
     setStatus(`✅ 运行完成！任务: ${total}，已关闭: ${closed}，闭环率: ${rate}%`)
   } catch (e: any) {
     setStatus('❌ 运行失败: ' + (e.message || '未知错误'))
   } finally {
     setRunning(false)
   }
 }

 const triggerImport = () => {
 uploadRef.current?.click()
 }

 const importWorkflow = async (e: React.ChangeEvent<HTMLInputElement>) => {
 const file = e.target.files?.[0]
 e.target.value = ''
 if (!file) return

 setImporting(true)
 setStatus('⏳ 正在导入模板...')
 try {
 const created = await api.workflows.upload(file) as { workflow_id: string }
 await refreshList()
 await loadWF(created.workflow_id)
 setStatus(` 模板已导入: ${created.workflow_id}`)
 } catch (err: any) {
 setStatus(' 模板导入失败: ' + err.message)
 } finally {
 setImporting(false)
 }
 }

 const handleFieldChange = (schema: FieldSchema, raw: string) => {
 const nextConfig = setNestedValue(draftConfig, schema.path, parseFieldValue(schema, raw))
 setDraftConfig(nextConfig)
 setAdvancedConfigText(JSON.stringify(nextConfig, null, 2))
 }

 return (
 <div className="page">
 <div className="page-header">
 <h2> 流程编辑器</h2>
 <p>先套用快捷模板，再按表单调整节点；需要时再切到 JSON 高级模式。</p>
 </div>

 {/* ── 对比视图面板 ── */}
 {compareLoading && (
 <div className="card"style={{ marginBottom: 14, padding: 20, textAlign: 'center' }}>
 <p style={{ color: '#718096' }}>⏳ 加载对比数据...</p>
 </div>
 )}
 {compareError && (
 <div className="card"style={{ marginBottom: 14, padding: 16, background: '#fff5f5', borderLeft: '4px solid #e53e3e' }}>
 <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
 <span style={{ color: '#c53030', fontSize: 14 }}> {compareError}</span>
 <button onClick={closeCompare} style={{ border: 'none', background: 'none', cursor: 'pointer', fontSize: 16 }}></button>
 </div>
 </div>
 )}
 {compareData && (
 <div className="card"style={{
 marginBottom: 14, padding: 20,
 borderLeft: '4px solid #dd6b20',
 background: 'linear-gradient(135deg, #fffff0, #fff8e1)',
 }}>
 <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
 <div>
 <h3 style={{ margin: '0 0 4px', display: 'flex', alignItems: 'center', gap: 8 }}>
 <span style={{
 display: 'inline-block', width: 10, height: 10, borderRadius: '50%',
 background: '#dd6b20', animation: 'pulse 1.5s infinite',
 }} />
 AI 优化建议
 </h3>
 <p style={{ margin: 0, fontSize: 13, color: '#555' }}>
 {compareData.optimization.opt_id} | {compareData.optimization.dataset} | {compareData.optimization.created_at?.slice(0, 16)}
 </p>
 </div>
 <button onClick={closeCompare} style={{
 border: 'none', background: 'none', cursor: 'pointer', fontSize: 18, color: '#718096',
 }}></button>
 </div>

 <div style={{ fontSize: 14, color: '#3d5248', marginBottom: 12, fontWeight: 500 }}>
 {compareData.optimization.drift_summary}
 </div>

 {/* 变化指标表格 */}
 {compareData.optimization.changes.length > 0 && (
 <div style={{ marginBottom: 16 }}>
 <div style={{ fontSize: 13, fontWeight: 600, color: '#3d5248', marginBottom: 8 }}> 数据漂移详情</div>
 <table style={{
 width: '100%', borderCollapse: 'collapse', fontSize: 13,
 background: '#fff', borderRadius: 8, overflow: 'hidden',
 }}>
 <thead>
 <tr style={{ background: '#f7fafc' }}>
 <th style={{ padding: '8px 12px', textAlign: 'left' }}>指标</th>
 <th style={{ padding: '8px 12px', textAlign: 'left' }}>当前值</th>
 <th style={{ padding: '8px 12px', textAlign: 'left' }}>新值</th>
 <th style={{ padding: '8px 12px', textAlign: 'left' }}>变化</th>
 </tr>
 </thead>
 <tbody>
 {compareData.optimization.changes.map((c: DriftChange, i: number) => (
 <tr key={i} style={{ borderBottom: '1px solid #f0f0f0' }}>
 <td style={{ padding: '8px 12px', fontWeight: 500 }}>{c.field}</td>
 <td style={{ padding: '8px 12px', color: '#718096' }}>{c.old}</td>
 <td style={{ padding: '8px 12px', fontWeight: 600, color: '#dd6b20' }}>{c.new}</td>
 <td style={{
 padding: '8px 12px',
 color: c.direction.includes('↑') || c.direction.includes('') ? '#e53e3e' : '#38a169',
 }}>
 {c.direction} {c.change_pct}%
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 )}

 {/* 受影响的节点 */}
 <div style={{ marginBottom: 16 }}>
 <div style={{ fontSize: 13, fontWeight: 600, color: '#3d5248', marginBottom: 8 }}> 受影响的流程节点</div>
 <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
 {compareData.affected_node_types.map(nodeType => {
 const meta = getNodeMeta(nodeType)
 return (
 <span key={nodeType} style={{
 display: 'inline-flex', alignItems: 'center', gap: 4,
 padding: '4px 12px', borderRadius: 6, fontSize: 12,
 background: '#fff', border: `2px solid ${meta.color}`,
 color: meta.color, fontWeight: 600,
 }}>
 {meta.icon} {meta.label}
 </span>
 )
 })}
 </div>
 <div style={{ fontSize: 11, color: '#718096', marginTop: 6 }}>
 画布中已标黄的节点即为受影响节点，建议调整其阈值参数。
 </div>
 </div>

 {/* 预估效果 + 操作 */}
 <div style={{ fontSize: 13, color: '#718096', marginBottom: 12 }}>
 预估效果: {compareData.optimization.estimated_effect}
 </div>

 <div style={{ display: 'flex', gap: 10 }}>
 <button onClick={handleCompareApprove} disabled={compareApproving}
 style={{
 padding: '10px 28px', borderRadius: 8, border: 'none',
 background: compareApproving ? '#a0aec0' : '#38a169', color: '#fff',
 fontSize: 14, fontWeight: 600, cursor: compareApproving ? 'not-allowed' : 'pointer',
 }}>
 {compareApproving ? '⏳ 生成中...' : ' 接受优化'}
 </button>
 <button onClick={handleCompareReject}
 style={{
 padding: '10px 28px', borderRadius: 8, border: '1px solid #e53e3e',
 background: '#fff', color: '#e53e3e', fontSize: 14, fontWeight: 600, cursor: 'pointer',
 }}>
 拒绝
 </button>
 </div>
 </div>
 )}

 <div className="card"style={{ marginBottom: 14 }}>
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 快速开始</h3>
 <span className="badge badge-ghost">新手优先</span>
 </div>
 <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
 {QUICK_PRESETS.map(preset => (
 <button
 key={preset.id}
 onClick={() => applyPreset(preset)}
 style={{
 textAlign: 'left',
 borderRadius: 14,
 border: '1px solid #dde5e1',
 background: '#fff',
 padding: '14px 16px',
 cursor: 'pointer',
 }}
 >
 <div style={{ fontSize: 14, fontWeight: 700, color: '#1c2520', marginBottom: 6 }}>{preset.name}</div>
 <div style={{ fontSize: 12, color: '#6b8a7a', lineHeight: 1.6 }}>{preset.description}</div>
 </button>
 ))}
 </div>
 </div>

 <div className="grid2"style={{ gap: 14 }}>
 <div style={{ maxWidth: 280 }}>
 <div className="card"style={{ padding: 14 }}>
 <h4 style={{ marginTop: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
 <span>工作流列表</span>
 <div style={{ display: 'flex', gap: 6 }}>
 <button className="btn btn-secondary btn-sm"onClick={triggerImport} disabled={importing}>
 {importing ? '⏳ 导入中' : ' 导入'}
 </button>
 <button className="btn btn-primary btn-sm"onClick={() => setShowCreate(true)}> 新建</button>
 </div>
 </h4>
 <input
 ref={uploadRef}
 type="file"
 accept=".json,application/json"
 hidden
 onChange={importWorkflow}
 />

 <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 420, overflowY: 'auto' }}>
 {wfList.map(wf => (
 <button
 key={wf.workflow_id}
 onClick={() => loadWF(wf.workflow_id)}
 style={{
 textAlign: 'left',
 padding: '10px 12px',
 borderRadius: 10,
 cursor: 'pointer',
 border: `1px solid ${selectedId === wf.workflow_id ? '#1a6b5b' : '#e3e8e5'}`,
 background: selectedId === wf.workflow_id ? '#e6f4f1' : '#f7faf8',
 color: selectedId === wf.workflow_id ? '#1a6b5b' : '#3d5248',
 }}
 >
 <div style={{ fontWeight: 700, fontSize: 13 }}>{wf.published ? '' : ''} {wf.name}</div>
 <div style={{ fontSize: 11, opacity: 0.8 }}>{wf.description || '未填写描述'}</div>
 </button>
 ))}
 </div>
 </div>
 </div>

 <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 12 }}>
 <div className="card"style={{ padding: '12px 14px' }}>
 <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap' }}>
 <div style={{ minWidth: 160 }}>
 <label style={toolbarLabelStyle}>节点类型</label>
 <select value={newType} onChange={e => { setNewType(e.target.value); setNewLabel(getNodeMeta(e.target.value).label) }}>
 {NODE_TYPES.map(item => (
 <option key={item.type} value={item.type}>{item.icon} {item.label}</option>
 ))}
 </select>
 </div>
 <div style={{ minWidth: 160, flex: 1 }}>
 <label style={toolbarLabelStyle}>节点名称</label>
 <input value={newLabel} onChange={e => setNewLabel(e.target.value)} placeholder="例如：发送告警"/>
 </div>
 <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: '#3d5248' }}>
 <input type="checkbox"checked={autoConnect} onChange={e => setAutoConnect(e.target.checked)} />
 添加节点时自动连线
 </label>
 <button className="btn btn-primary btn-sm"onClick={addNode}> 添加节点</button>
 <button className="btn btn-secondary btn-sm"onClick={autoLayout}> 自动排版</button>
 <button className="btn btn-secondary btn-sm"onClick={autoBuildEdges}> 自动连线</button>
 <button className="btn btn-primary btn-sm"onClick={saveWF}> 保存</button>
 <button className="btn btn-primary btn-sm"onClick={runWF} disabled={running || !selectedId} style={{ background: running ? '#94a3b8' : '#2563eb' }}>{running ? '⏳ 运行中' : '▶ 运行'}</button>
 <button className="btn btn-sm"onClick={exportWF}> 导出</button>
 <button className="btn btn-sm btn-danger"onClick={clearCanvas}> 清空</button>
 </div>
 <div style={{ marginTop: 10, fontSize: 12, color: '#6b8a7a' }}>
 {getNodeMeta(newType).hint}。当前建议：先用快捷模板，再删改节点，比从零搭建更容易上手。
 </div>
 <div style={{ marginTop: 8, fontSize: 12, color: '#6b8a7a' }}>
 {status || ' 选择节点类型后直接添加，右侧用表单修改配置。'}
 {runResult && (
 <div style={{ marginTop: 8, padding: '8px 12px', background: '#f0fdf4', border: '1px solid #86efac', borderRadius: 6, fontSize: 12 }}>
 <strong> 运行结果：</strong> 任务 {runResult.total_tasks ?? 0} 个 | ✅ 已关闭 {runResult.closed ?? 0} 个 |  闭环率 {runResult.close_rate ?? 0}%
 {runResult.report_path && <span style={{ marginLeft: 8 }}><a href="/api/dashboard/reports" style={{ color: '#2563eb' }}>查看报告 →</a></span>}
 </div>
 )}
 </div>
 </div>

 <div style={{ display: 'flex', gap: 12, flex: 1 }}>
 <div
 className="card"
 style={{
 flex: 1,
 minHeight: 430,
 background: '#fafdfb',
 backgroundImage: 'radial-gradient(circle, #e2e8e4 1px, transparent 1px)',
 backgroundSize: '20px 20px',
 position: 'relative',
 overflow: 'auto',
 padding: 14,
 }}
 >
 <h4 style={{ margin: '0 0 10px 0', fontSize: 14, color: '#6b8a7a' }}> 流程画布</h4>

 <svg style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
 {edges.map((edge, index) => {
 const fromNode = nodes.find(node => node.id === edge.from)
 const toNode = nodes.find(node => node.id === edge.to)
 if (!fromNode || !toNode) return null

 const x1 = (fromNode.x ?? 0) + 65
 const y1 = (fromNode.y ?? 0) + 25
 const x2 = (toNode.x ?? 0) + 65
 const y2 = (toNode.y ?? 0) + 25

 return (
 <g key={index}>
 <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#1a6b5b"strokeWidth={2} markerEnd="url(#arrowhead)"/>
 {edge.condition && (
 <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 6} fill="#1a6b5b"fontSize="11"textAnchor="middle">
 {edge.condition}
 </text>
 )}
 <line
 x1={x1}
 y1={y1}
 x2={x2}
 y2={y2}
 stroke="transparent"
 strokeWidth={14}
 style={{ pointerEvents: 'auto', cursor: 'pointer' }}
 onClick={() => deleteEdge(edge.from, edge.to, edge.condition)}
 />
 </g>
 )
 })}
 <defs>
 <marker id="arrowhead"markerWidth="10"markerHeight="7"refX="9"refY="3.5"orient="auto">
 <polygon points="0 0, 10 3.5, 0 7"fill="#1a6b5b"/>
 </marker>
 </defs>
 </svg>

 {nodes.map(node => {
 const meta = getNodeMeta(node.type)
 const isAffected = compareData?.affected_node_types.includes(node.type)
 return (
 <div
 key={node.id}
 onClick={() => setSelectedNodeId(node.id)}
 style={{
 position: 'absolute',
 left: node.x,
 top: node.y,
 width: 130,
 padding: '10px 12px',
 borderRadius: 12,
 cursor: 'pointer',
 background: selectedNodeId === node.id ? meta.bg : isAffected ? '#fffbe6' : '#fff',
 border: selectedNodeId === node.id
 ? `2px solid ${meta.color}`
 : isAffected
 ? '2px solid #dd6b20'
 : '1.5px solid #dde5e1',
 boxShadow: selectedNodeId === node.id
 ? `0 0 0 3px ${meta.color}22`
 : isAffected
 ? '0 0 0 3px rgba(221,107,32,0.15)'
 : '0 1px 3px rgba(0,0,0,0.06)',
 transition: 'all 0.2s',
 textAlign: 'center',
 }}
 >
 <div style={{ fontSize: 18 }}>{meta.icon}</div>
 <div style={{ fontWeight: 700, color: meta.color, fontSize: 13 }}>{node.label}</div>
 <div style={{ fontSize: 10, color: '#6b8a7a', marginTop: 4 }}>{meta.label}</div>
 {isAffected && (
 <div style={{
 fontSize: 9, color: '#dd6b20', marginTop: 2, fontWeight: 600,
 }}>
 需调整
 </div>
 )}
 <button
 onClick={e => { e.stopPropagation(); deleteNode(node.id) }}
 style={{
 position: 'absolute',
 top: -6,
 right: -6,
 width: 18,
 height: 18,
 borderRadius: 9,
 border: '1px solid #e53e3e',
 background: '#fff5f5',
 color: '#e53e3e',
 fontSize: 10,
 cursor: 'pointer',
 lineHeight: '16px',
 padding: 0,
 textAlign: 'center',
 }}
 >
 
 </button>
 </div>
 )
 })}

 {nodes.length === 0 && (
 <div style={{ textAlign: 'center', color: '#9aa7a0', paddingTop: 120 }}>
 先点击上方快捷模板，或者直接添加第一个节点。
 </div>
 )}
 </div>

 <div style={{ width: 320, display: 'flex', flexDirection: 'column', gap: 10 }}>
 {selectedNode && selectedMeta && (
 <div className="card"style={{ padding: 14 }}>
 <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
 <h4 style={{ margin: 0 }}>{selectedMeta.icon} 节点配置</h4>
 <button className="btn btn-sm"onClick={() => setShowAdvancedConfig(!showAdvancedConfig)}>
 {showAdvancedConfig ? '表单模式' : 'JSON 高级模式'}
 </button>
 </div>

 <label style={labelStyle}>节点名称</label>
 <input value={editLabel} onChange={e => setEditLabel(e.target.value)} placeholder="节点名称"style={inputStyle} />

 {!showAdvancedConfig && selectedFields.length > 0 && (
 <div style={{ marginTop: 8 }}>
 {selectedFields.map(field => {
 const rawValue = getNestedValue(draftConfig, field.path)
 const value = rawValue == null ? '' : String(rawValue)
 return (
 <div key={field.path}>
 <label style={labelStyle}>{field.label}</label>
 {field.kind === 'textarea' ? (
 <textarea
 value={value}
 onChange={e => handleFieldChange(field, e.target.value)}
 placeholder={field.placeholder}
 rows={4}
 style={{ ...inputStyle, minHeight: 92, resize: 'vertical' }}
 />
 ) : field.kind === 'select' ? (
 <select value={value} onChange={e => handleFieldChange(field, e.target.value)} style={inputStyle}>
 {(field.options ?? []).map(option => (
 <option key={option.value} value={option.value}>{option.label}</option>
 ))}
 </select>
 ) : (
 <input
 type={field.kind === 'number' ? 'number' : 'text'}
 value={value}
 onChange={e => handleFieldChange(field, e.target.value)}
 placeholder={field.placeholder}
 style={inputStyle}
 />
 )}
 </div>
 )
 })}
 </div>
 )}

 {showAdvancedConfig && (
 <div style={{ marginTop: 8 }}>
 <label style={labelStyle}>配置 JSON</label>
 <textarea
 value={advancedConfigText}
 onChange={e => setAdvancedConfigText(e.target.value)}
 rows={14}
 style={{ ...inputStyle, minHeight: 240, resize: 'vertical', fontFamily: 'monospace' }}
 />
 </div>
 )}

 <div style={{ display: 'flex', gap: 8, marginTop: 10 }}>
 <button className="btn btn-secondary btn-sm"onClick={resetNodeConfig} style={{ flex: 1 }}>恢复默认</button>
 <button className="btn btn-primary btn-sm"onClick={updateNode} style={{ flex: 1 }}>更新节点</button>
 </div>
 </div>
 )}

 <div className="card"style={{ padding: 14 }}>
 <h4 style={{ margin: '0 0 8px 0' }}> 连线设置</h4>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginBottom: 8 }}>
 新手可直接使用“自动连线”，需要分支时再手动指定条件。
 </div>
 <label style={labelStyle}>起始节点</label>
 <select value={edgeFrom} onChange={e => setEdgeFrom(e.target.value)} style={inputStyle}>
 <option value="">选择起始节点</option>
 {nodes.map(node => (
 <option key={node.id} value={node.id}>{node.label}</option>
 ))}
 </select>
 <label style={labelStyle}>目标节点</label>
 <select value={edgeTo} onChange={e => setEdgeTo(e.target.value)} style={inputStyle}>
 <option value="">选择目标节点</option>
 {nodes.map(node => (
 <option key={node.id} value={node.id}>{node.label}</option>
 ))}
 </select>
 <label style={labelStyle}>分支条件（可选）</label>
 <input value={edgeCondition} onChange={e => setEdgeCondition(e.target.value)} placeholder="例如 HIGH / MEDIUM"style={inputStyle} />
 <button className="btn btn-primary btn-sm"onClick={addEdge} style={{ width: '100%', marginTop: 8 }} disabled={!edgeFrom || !edgeTo}>
 添加连线
 </button>
 </div>

 {edges.length > 0 && (
 <div className="card"style={{ padding: 14 }}>
 <h4 style={{ margin: '0 0 8px 0' }}> 连线列表</h4>
 <div style={{ maxHeight: 160, overflowY: 'auto' }}>
 {edges.map((edge, index) => {
 const fromNode = nodes.find(node => node.id === edge.from)
 const toNode = nodes.find(node => node.id === edge.to)
 return (
 <div
 key={`${edge.from}-${edge.to}-${edge.condition || ''}-${index}`}
 style={{
 display: 'flex',
 justifyContent: 'space-between',
 alignItems: 'center',
 padding: '5px 0',
 borderBottom: '1px solid #f0f0f0',
 fontSize: 12,
 }}
 >
 <span>{fromNode?.label || edge.from} → {toNode?.label || edge.to}{edge.condition ? ` [${edge.condition}]` : ''}</span>
 <button onClick={() => deleteEdge(edge.from, edge.to, edge.condition)} style={iconButtonStyle}></button>
 </div>
 )
 })}
 </div>
 </div>
 )}

 {nodes.length > 0 && (
 <div className="card"style={{ padding: 14 }}>
 <h4 style={{ margin: '0 0 8px 0' }}> 当前步骤</h4>
 <div style={{ maxHeight: 180, overflowY: 'auto' }}>
 {nodes.map((node, index) => (
 <div
 key={node.id}
 onClick={() => setSelectedNodeId(node.id)}
 style={{
 cursor: 'pointer',
 padding: '6px 8px',
 borderRadius: 8,
 fontSize: 12,
 background: selectedNodeId === node.id ? '#e6f4f1' : 'transparent',
 marginBottom: 4,
 display: 'flex',
 justifyContent: 'space-between',
 borderLeft: selectedNodeId === node.id ? '3px solid #1a6b5b' : '3px solid transparent',
 }}
 >
 <span>{index + 1}. {getNodeMeta(node.type).icon} {node.label}</span>
 <button onClick={e => { e.stopPropagation(); deleteNode(node.id) }} style={iconButtonStyle}></button>
 </div>
 ))}
 </div>
 </div>
 )}
 </div>
 </div>
 </div>
 </div>

 {showCreate && (
 <div
 style={{
 position: 'fixed',
 top: 0,
 left: 0,
 right: 0,
 bottom: 0,
 background: 'rgba(0,0,0,0.4)',
 display: 'flex',
 alignItems: 'center',
 justifyContent: 'center',
 zIndex: 1000,
 }}
 onClick={() => setShowCreate(false)}
 >
 <div
 style={{
 background: '#fff',
 borderRadius: 14,
 padding: 24,
 width: 460,
 boxShadow: '0 8px 32px rgba(0,0,0,0.15)',
 }}
 onClick={e => e.stopPropagation()}
 >
 <h3 style={{ marginTop: 0 }}> 保存为新工作流</h3>
 <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13 }}>
 <div>
 <label style={{ fontWeight: 600, color: '#3d5248', marginBottom: 4, display: 'block' }}>名称 *</label>
 <input
 value={newName}
 onChange={e => setNewName(e.target.value)}
 placeholder="例如：新氨气监控流程"
 style={modalInputStyle}
 />
 </div>
 <div>
 <label style={{ fontWeight: 600, color: '#3d5248', marginBottom: 4, display: 'block' }}>描述</label>
 <input
 value={newDesc}
 onChange={e => setNewDesc(e.target.value)}
 placeholder="简要描述工作流用途"
 style={modalInputStyle}
 />
 </div>
 <div>
 <label style={{ fontWeight: 600, color: '#3d5248', marginBottom: 4, display: 'block' }}>养殖类型</label>
 <select value={newLivestock} onChange={e => setNewLivestock(e.target.value)} style={modalInputStyle}>
 <option value="pig"> 猪</option>
 <option value="poultry"> 家禽</option>
 <option value="cattle"> 牛</option>
 <option value="sheep"> 羊</option>
 </select>
 </div>
 </div>
 <div style={{ marginTop: 12, fontSize: 12, color: '#6b8a7a' }}>
 当前画布共有 {nodes.length} 个节点、{edges.length} 条连线。
 </div>
 <div style={{ display: 'flex', gap: 8, marginTop: 16, justifyContent: 'flex-end' }}>
 <button className="btn btn-sm"onClick={() => { setShowCreate(false); setNewName(''); setNewDesc('') }}>
 取消
 </button>
 <button className="btn btn-primary btn-sm"onClick={createWorkflow}>
 创建
 </button>
 </div>
 </div>
 </div>
 )}
 </div>
 )
}

const labelStyle: CSSProperties = {
 display: 'block',
 fontSize: 11,
 color: '#6b8a7a',
 marginTop: 6,
 marginBottom: 4,
 fontWeight: 600,
}

const inputStyle: CSSProperties = {
 width: '100%',
 padding: '7px 9px',
 fontSize: 12,
 borderRadius: 8,
 border: '1px solid #dde5e1',
 boxSizing: 'border-box',
}

const toolbarLabelStyle: CSSProperties = {
 display: 'block',
 fontSize: 11,
 color: '#6b8a7a',
 marginBottom: 4,
 fontWeight: 600,
}

const iconButtonStyle: CSSProperties = {
 background: 'none',
 border: 'none',
 color: '#e53e3e',
 cursor: 'pointer',
 fontSize: 12,
}

const modalInputStyle: CSSProperties = {
 width: '100%',
 padding: '8px 12px',
 borderRadius: 8,
 border: '1px solid #dde5e1',
 fontSize: 13,
}
