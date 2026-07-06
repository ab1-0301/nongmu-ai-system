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


// ── 管道视图渲染器 ──


function createPresetNodes(preset: QuickPreset) {
  return preset.nodes.map((node, index) => ({
    id: `preset_${index}`,
    type: node.type,
    label: node.label,
    x: 0,
    y: 0,
    config: { ...(DEFAULT_NODE_CONFIG[node.type] || {}), ...(node.config || {}) },
  }))
}

const PipelineNode = ({
  node, index, nodes, edges, isSelected, isAffected,
  onSelect, onDelete, onReorder,
}: {
  node: WorkflowNode; index: number; nodes: WorkflowNode[]; edges: WorkflowEdge[];
  isSelected: boolean; isAffected: boolean;
  onSelect: () => void; onDelete: () => void;
  onReorder: (dragIdx: number, dropIdx: number) => void;
}) => {
  const meta = getNodeMeta(node.type)
  const [dragOver, setDragOver] = useState(false)

  // 找到以当前节点为起点的边
  const outgoingEdges = edges.filter(e => e.from === node.id)
  const mainEdge = outgoingEdges.find(e => !e.condition)
  const branchEdges = outgoingEdges.filter(e => e.condition)

  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 0 }}>
      {/* 节点卡片 */}
      <div
        draggable
        onDragStart={e => { e.dataTransfer.setData('text/plain', String(index)); e.dataTransfer.effectAllowed = 'move' }}
        onDragOver={e => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={e => {
          e.preventDefault(); setDragOver(false)
          const fromIdx = parseInt(e.dataTransfer.getData('text/plain'))
          if (!isNaN(fromIdx) && fromIdx !== index) onReorder(fromIdx, index)
        }}
        onClick={onSelect}
        style={{
          width: 120, padding: '10px 8px', borderRadius: 10, cursor: 'pointer', textAlign: 'center',
          background: isSelected ? meta.bg : isAffected ? '#fffbe6' : '#fff',
          border: isSelected ? `2px solid ${meta.color}` : isAffected ? '2px solid #dd6b20' : '1.5px solid #dde5e1',
          boxShadow: isSelected ? `0 0 0 3px ${meta.color}22` : dragOver ? '0 0 0 3px rgba(107,70,193,0.25)' : '0 1px 3px rgba(0,0,0,0.06)',
          transition: 'all 0.2s', position: 'relative', flexShrink: 0,
        }}
      >
        <div style={{ fontSize: 20 }}>{meta.icon}</div>
        <div style={{ fontWeight: 700, color: meta.color, fontSize: 12, marginTop: 2 }}>{node.label}</div>
        <div style={{ fontSize: 9, color: '#6b8a7a', marginTop: 2 }}>{meta.label}</div>
        {isAffected && <div style={{ fontSize: 8, color: '#dd6b20', fontWeight: 600 }}>需调整</div>}
        <button
          onClick={e => { e.stopPropagation(); onDelete() }}
          style={{ position: 'absolute', top: -6, right: -6, width: 18, height: 18, borderRadius: 9,
            border: '1px solid #e53e3e', background: '#fff5f5', color: '#e53e3e', fontSize: 10, cursor: 'pointer', lineHeight: '14px', padding: 0 }}
        ></button>
      </div>

      {/* 箭头连接器（仅对非最后节点，且有出边时显示） */}
      {(mainEdge || branchEdges.length > 0) && (
        <PipelineConnector nodeId={node.id} edges={edges} nodes={nodes} />
      )}
    </div>
  )
}

const PipelineConnector = ({ nodeId, edges, nodes }: { nodeId: string; edges: WorkflowEdge[]; nodes: WorkflowNode[] }) => {
  const outgoingEdges = edges.filter(e => e.from === nodeId)
  if (outgoingEdges.length === 0) return null

  const mainEdge = outgoingEdges.find(e => !e.condition)
  const branchEdges = outgoingEdges.filter(e => e.condition)

  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      width: 50, flexShrink: 0, position: 'relative', flexDirection: 'column',
    }}>
      {/* 主线箭头 */}
      {mainEdge && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 0 }}>
          <div style={{ width: 32, height: 2, background: '#1a6b5b', borderRadius: 1 }} />
          <div style={{
            width: 0, height: 0, borderTop: '5px solid transparent',
            borderBottom: '5px solid transparent', borderLeft: '7px solid #1a6b5b',
          }} />
        </div>
      )}
      {/* 分支线 */}
      {branchEdges.map((e, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 2, marginTop: 4 }}>
          <span style={{
            fontSize: 8, color: '#1a6b5b', background: '#e6f4f1',
            padding: '0 4px', borderRadius: 3, fontWeight: 600,
          }}>{e.condition || ''}</span>
          <div style={{ width: 24, height: 1.5, background: '#b0bdb5' }} />
          <div style={{
            width: 0, height: 0, borderTop: '4px solid transparent',
            borderBottom: '4px solid transparent', borderLeft: '6px solid #b0bdb5',
          }} />
        </div>
      ))}
    </div>
  )
}

const PIPE_NODE_STYLE: CSSProperties = {
  background: '#f7fafc', border: '2px dashed #b0bdb5', borderRadius: 10,
  padding: '14px 12px', cursor: 'pointer', textAlign: 'center', color: '#6b8a7a',
  transition: 'all 0.2s', flexShrink: 0, width: 100,
}

export default function WorkflowEditor() {
  const [searchParams] = useSearchParams()
  const compareOptId = searchParams.get('compare') || ''
  const outerWFId = searchParams.get('loadWF') || ''

  const [wfList, setWfList] = useState<WorkflowInfo[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [nodes, setNodes] = useState<WorkflowNode[]>([])
  const [edges, setEdges] = useState<WorkflowEdge[]>([])
  const [selectedNodeId, setSelectedNodeId] = useState('')
  const [status, setStatus] = useState('')
  const [running, setRunning] = useState(false)
  const [runResult, setRunResult] = useState<any>(null)
  const [newType, setNewType] = useState('trigger')
  const [newLabel, setNewLabel] = useState('')
  const [newLivestock, setNewLivestock] = useState('pig')
  const [showAdvancedConfig, setShowAdvancedConfig] = useState(false)
  const [advancedConfigText, setAdvancedConfigText] = useState('')
  const [importing, setImporting] = useState(false)
  const uploadRef = useRef<HTMLInputElement>(null)

  // compare view
  const [compareData, setCompareData] = useState<CompareData | null>(null)
  const [compareLoading, setCompareLoading] = useState(false)
  const [compareError, setCompareError] = useState('')
  const [compareApproving, setCompareApproving] = useState(false)

  const selectedNode = nodes.find(n => n.id === selectedNodeId)
  const selectedMeta = selectedNode ? getNodeMeta(selectedNode.type) : null
  const selectedFields = selectedNode ? (NODE_FIELD_SCHEMAS[selectedNode.type] ?? []) : []

  // 编辑用
  const [editLabel, setEditLabel] = useState('')
  const [draftConfig, setDraftConfig] = useState<Record<string, any>>({})

  useEffect(() => { fetchWfList() }, [])

  useEffect(() => {
    const h = (e: CustomEvent) => {
      const t = e.detail?.template
      if (t) setNodesAndEdges(t.nodes, t.edges, t)
    }
    window.addEventListener('workbench-load-wf', h as any)
    return () => window.removeEventListener('workbench-load-wf', h as any)
  }, [])

  // compare view logic
  useEffect(() => {
    if (!compareOptId) return
    setCompareLoading(true); setCompareError('')
    api.agents.compare(compareOptId)
      .then(d => { setCompareData(d); setCompareLoading(false) })
      .catch(e => { setCompareError(e.message || '加载失败'); setCompareLoading(false) })
  }, [compareOptId])

  // auto-load from URL
  useEffect(() => {
    if (!outerWFId) return
    loadWF(outerWFId)
  }, [outerWFId])

  // node selected → update draft config
  useEffect(() => {
    if (selectedNode) {
      setEditLabel(selectedNode.label)
      setDraftConfig({ ...selectedNode.config })
      setAdvancedConfigText(JSON.stringify(selectedNode.config, null, 2))
    }
  }, [selectedNodeId])

  const fetchWfList = async () => {
    try { const ws = await api.workflows.list(); setWfList(ws || []) } catch {}
  }

  const loadWF = async (id: string) => {
    try {
      const t = await api.workflows.get(id)
      setSelectedId(id)
      setNodesAndEdges(t.nodes || [], t.edges || [], t)
      setNewLivestock(t.livestock || 'pig')
    } catch (e: any) {
      setStatus(' 加载失败: ' + e.message)
    }
  }

  const setNodesAndEdges = (ns: WorkflowNode[], es: WorkflowEdge[], t?: any) => {
    setNodes(ns.map((n, i) => ({ ...n, x: n.x || 0, y: n.y || 0 })))
    setEdges(es.map(e => ({ ...e })))
    if (ns.length > 0) setSelectedNodeId(ns[0].id)
    if (t) setSelectedId(t.workflow_id || '')
  }

  const createDefaultNode = (): WorkflowNode => ({
    id: `node_${Date.now()}`, type: newType, label: newLabel.trim() || getNodeMeta(newType).label,
    x: 0, y: 0, config: cloneDefaultConfig(newType),
  })

  const cloneDefaultConfig = (type: string) => JSON.parse(JSON.stringify(DEFAULT_NODE_CONFIG[type] || {}))

  const applyPreset = (preset: QuickPreset) => {
    const presetNodes = createPresetNodes(preset)
    const presetEdges = (preset.edges ?? buildLinearEdges(presetNodes)).map(e => ({ ...e }))
    setNodes(presetNodes)
    setEdges(presetEdges)
    setSelectedNodeId(presetNodes[0]?.id || '')
    setNewLivestock(preset.livestock)
    setSelectedId(preset.id)
    setStatus(` 已套用模板: ${preset.name}`)
  }

  const addNode = () => {
    const node = createDefaultNode()
    const lastNode = nodes.length > 0 ? nodes[nodes.length - 1] : null
    setNodes(prev => [...prev, node])
    if (lastNode) {
      setEdges(prev => [...prev, { from: lastNode.id, to: node.id }])
    }
    setSelectedNodeId(node.id)
    setNewLabel('')
    setStatus(` 已添加: ${node.label}`)
  }

  const reorderNodes = (fromIdx: number, toIdx: number) => {
    const next = [...nodes]
    const [moved] = next.splice(fromIdx, 1)
    next.splice(toIdx, 0, moved)
    setNodes(next)
    // rebuild edges
    const newEdges: WorkflowEdge[] = []
    for (let i = 0; i < next.length - 1; i++) {
      const existing = edges.find(e => e.from === next[i].id && e.to === next[i+1].id && !e.condition)
      newEdges.push(existing || { from: next[i].id, to: next[i+1].id })
    }
    // keep branching edges
    for (const e of edges) {
      if (e.condition && !newEdges.find(ne => ne.from === e.from && ne.to === e.to && ne.condition === e.condition)) {
        newEdges.push({ ...e })
      }
    }
    setEdges(newEdges)
    setStatus(' 节点顺序已调整')
  }

  const deleteNode = (id: string) => {
    setNodes(prev => prev.filter(n => n.id !== id))
    setEdges(prev => prev.filter(e => e.from !== id && e.to !== id))
    if (selectedNodeId === id) setSelectedNodeId('')
  }

  const updateNode = () => {
    if (!selectedNode) return
    let nextConfig = draftConfig
    if (showAdvancedConfig) {
      try { nextConfig = JSON.parse(advancedConfigText) } catch { setStatus(' JSON 格式错误'); return }
    }
    setNodes(prev => prev.map(n => n.id === selectedNode.id ? { ...n, label: editLabel, config: nextConfig } : n))
    setStatus(' 节点已更新')
  }

  const resetNodeConfig = () => {
    if (!selectedNode) return
    const def = cloneDefaultConfig(selectedNode.type)
    setDraftConfig(def)
    setAdvancedConfigText(JSON.stringify(def, null, 2))
  }

  const buildSavePayload = (publish: boolean): WorkflowTemplate => ({
    workflow_id: selectedId || `wf_${Date.now()}`,
    version: '1.0.0',
    name: publish ? '已发布工作流' : '草稿工作流',
    description: '',
    livestock: newLivestock,
    category: 'custom',
    parameters: {},
    nodes,
    edges,
    publish_status: publish ? 'published' : 'draft',
    published: publish,
  })

  const saveWF = async () => {
    try {
      const payload = buildSavePayload(false)
      if (selectedId && wfList.some(w => w.workflow_id === selectedId)) {
        await api.workflows.update(selectedId, payload as any)
        setStatus(` 已更新: ${selectedId}`)
      } else {
        const res = await api.workflows.create(payload as any)
        setSelectedId(res.workflow_id || '')
        setStatus(` 已创建: ${res.workflow_id}`)
      }
      fetchWfList()
    } catch (e: any) { setStatus(' 保存失败: ' + e.message) }
  }

  const publishWF = async () => {
    const payload = buildSavePayload(true)
    try {
      if (selectedId && wfList.some(w => w.workflow_id === selectedId)) {
        await api.workflows.update(selectedId, payload as any)
      } else {
        const res = await api.workflows.create(payload as any)
        setSelectedId(res.workflow_id || '')
      }
      setStatus('  已发布')
      fetchWfList()
    } catch (e: any) { setStatus(' 发布失败: ' + e.message) }
  }

  const runWF = async () => {
    if (!selectedId) { setStatus(' 请先保存工作流'); return }
    setRunning(true)
    try {
      const result = await api.workflows.run(selectedId)
      setRunResult(result)
      setStatus(' 运行完成')
    } catch (e: any) { setStatus(' 运行失败: ' + e.message) }
    setRunning(false)
  }

  const exportWF = () => {
    const payload = buildSavePayload(false)
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = `${payload.workflow_id}.json`; a.click()
    URL.revokeObjectURL(url)
  }

  const importWorkflow = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]; if (!file) return
    setImporting(true)
    try {
      const upRes: any = await fetch("/api/workflows/", { method: "POST", body: (() => { const fd = new FormData(); fd.append("file", file); return fd })() }).then(r => r.json())
      setStatus(` 已导入: ${upRes.workflow_id || upRes.file}`)
      fetchWfList()
      if (upRes.workflow_id) loadWF(upRes.workflow_id)
    } catch (err: any) { setStatus(' 导入失败: ' + err.message) }
    setImporting(false)
  }

  const triggerImport = () => uploadRef.current?.click()

  const clearAll = () => { setNodes([]); setEdges([]); setSelectedId(''); setSelectedNodeId(''); setRunResult(null) }

  // compare view actions
  const closeCompare = () => { setCompareData(null); setCompareError('') }
  const handleCompareApprove = async () => {
    if (!compareData?.optimization?.opt_id) return
    setCompareApproving(true)
    try {
      const res = await api.agents.approveOpt(compareData.optimization.opt_id)
      if (res.workflow_id) {
        setStatus(`  优化已批准，新工作流: ${res.workflow_id}`)
        loadWF(res.workflow_id)
      }
      closeCompare()
    } catch (e: any) { setCompareError(e.message || '审批失败') }
    setCompareApproving(false)
  }
  const handleCompareReject = async () => {
    if (!compareData?.optimization?.opt_id) return
    try { await api.agents.rejectOpt(compareData.optimization.opt_id); closeCompare() }
    catch (e: any) { setCompareError(e.message || '操作失败') }
  }

  const handleFieldChange = (schema: FieldSchema, raw: string) => {
    const nextConfig = setNestedValue(draftConfig, schema.path, parseFieldValue(schema, raw))
    setDraftConfig(nextConfig)
    setAdvancedConfigText(JSON.stringify(nextConfig, null, 2))
  }

  // === RENDER ===
  return (
    <div>
      {/* compare view panel */}
      {compareLoading && <div className="card" style={{ marginBottom: 14, padding: 16, textAlign: 'center', color: '#718096' }}>⏳ 加载对比数据...</div>}
      {compareError && (
        <div className="card" style={{ marginBottom: 14, padding: 14, background: '#fff5f5', borderLeft: '4px solid #e53e3e', display: 'flex', justifyContent: 'space-between' }}>
          <span style={{ color: '#c53030' }}>{compareError}</span>
          <button onClick={closeCompare} style={{ border: 'none', background: 'none', cursor: 'pointer' }}></button>
        </div>
      )}
      {compareData && <ComparePanel data={compareData} onApprove={handleCompareApprove} onReject={handleCompareReject} approving={compareApproving} onClose={closeCompare} />}

      {/* Quick presets */}
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="card-header">
          <h3 style={{ marginBottom: 0 }}> 快速模板</h3>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 10 }}>
          {QUICK_PRESETS.map(preset => (
            <button key={preset.id} onClick={() => applyPreset(preset)}
              style={{ textAlign: 'left', borderRadius: 10, border: '1px solid #dde5e1', background: '#fff',
                padding: '12px 14px', cursor: 'pointer' }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: '#1c2520', marginBottom: 4 }}>{preset.name}</div>
              <div style={{ fontSize: 11, color: '#6b8a7a', lineHeight: 1.5 }}>{preset.description}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Main area: pipeline + config */}
      <div style={{ display: 'flex', gap: 14 }}>
        {/* Pipeline area */}
        <div style={{ flex: 1, minWidth: 0 }}>
          {/* Toolbar */}
          <div className="card" style={{ padding: '10px 14px', marginBottom: 10 }}>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
              <select value={newType} onChange={e => { setNewType(e.target.value); setNewLabel(getNodeMeta(e.target.value).label) }}
                style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #dde5e1', fontSize: 13 }}>
                {NODE_TYPES.map(item => <option key={item.type} value={item.type}>{item.icon} {item.label}</option>)}
              </select>
              <input value={newLabel} onChange={e => setNewLabel(e.target.value)} placeholder="节点名称"
                style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #dde5e1', fontSize: 13, width: 130 }} />
              <button className="btn btn-primary btn-sm" onClick={addNode}>+ 添加节点</button>
              <span style={{ flex: 1 }} />
              <button className="btn btn-primary btn-sm" onClick={saveWF}> 保存</button>
              <button className="btn btn-sm" onClick={publishWF} style={{ background: '#38a169', color: '#fff', border: 'none' }}> 发布</button>
              <button className="btn btn-sm" onClick={runWF} disabled={running || !selectedId} style={{ background: running ? '#94a3b8' : '#2563eb', color: '#fff', border: 'none' }}>
                {running ? '⏳' : '▶'} 运行
              </button>
              <button className="btn btn-sm btn-secondary" onClick={exportWF}> 导出</button>
              <button className="btn btn-sm btn-secondary" onClick={triggerImport} disabled={importing}>{importing ? '...' : ' 导入'}</button>
              <button className="btn btn-sm btn-secondary" onClick={clearAll}> 清空</button>
            </div>
            <input ref={uploadRef} type="file" accept=".json,application/json" hidden onChange={(e: any) => { if (e.target.files?.[0]) importWorkflow(e) }} />
            <div style={{ marginTop: 6, fontSize: 12, color: '#6b8a7a' }}>
              {status || ' 选择节点类型 → 点击添加，节点按顺序自动连线。拖拽可调整顺序。'}
            </div>
            {runResult && (
              <div style={{ marginTop: 6, padding: '6px 10px', background: '#f0fdf4', border: '1px solid #86efac', borderRadius: 6, fontSize: 12 }}>
                <strong> 运行结果：</strong>任务 {runResult.total_tasks ?? 0} | 已关闭 {runResult.closed ?? 0} | 闭环率 {runResult.close_rate ?? 0}%
              </div>
            )}
          </div>

          {/* Pipeline canvas */}
          <div className="card" style={{
            padding: 24, overflowX: 'auto', minHeight: 200,
            background: '#fafdfb', backgroundImage: 'radial-gradient(circle, #e2e8e4 1px, transparent 1px)', backgroundSize: '18px 18px',
          }}>
            {nodes.length > 0 ? (
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 0 }}>
                {nodes.map((node, idx) => (
                  <PipelineNode
                    key={node.id} node={node} index={idx} nodes={nodes} edges={edges}
                    isSelected={selectedNodeId === node.id}
                    isAffected={!!compareData?.affected_node_types?.includes(node.type)}
                    onSelect={() => setSelectedNodeId(node.id)}
                    onDelete={() => deleteNode(node.id)}
                    onReorder={reorderNodes}
                  />
                ))}
                {/* Add node button at end */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 0 }}>
                  <div style={{ width: 50, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    <div style={{ width: 32, height: 2, background: '#cbd5e0', borderRadius: 1 }} />
                  </div>
                  <button onClick={addNode} style={{
                    ...PIPE_NODE_STYLE, width: 80, border: '2px dashed #cbd5e0',
                    background: '#f7fafc', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4,
                  }}>
                    <span style={{ fontSize: 20 }}>+</span>
                    <span style={{ fontSize: 11 }}>添加节点</span>
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ textAlign: 'center', color: '#9aa7a0', paddingTop: 60, paddingBottom: 60 }}>
                <div style={{ fontSize: 40, marginBottom: 8 }}></div>
                <div style={{ fontSize: 14 }}>点击上方快捷模板快速开始，或选择节点类型手动添加</div>
                <div style={{ fontSize: 12, marginTop: 4 }}>节点添加后会自动按顺序连线，拖拽可调整顺序</div>
              </div>
            )}
          </div>

          {/* Workflow list */}
          <details style={{ marginTop: 10 }}>
            <summary style={{ cursor: 'pointer', fontSize: 13, fontWeight: 600, color: '#1a6b5b' }}> 工作流列表 ({wfList.length})</summary>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: 6, marginTop: 8 }}>
              {wfList.map(wf => (
                <button key={wf.workflow_id} onClick={() => wf.workflow_id && loadWF(wf.workflow_id)}
                  style={{ textAlign: 'left', padding: '8px 10px', borderRadius: 8, cursor: 'pointer',
                    border: `1px solid ${selectedId === wf.workflow_id ? '#1a6b5b' : '#e3e8e5'}`,
                    background: selectedId === wf.workflow_id ? '#e6f4f1' : '#f7faf8',
                    fontSize: 12 }}>
                  {wf.published ? '' : ''} {wf.name}
                </button>
              ))}
            </div>
          </details>
        </div>

        {/* Config panel */}
        {selectedNode && selectedMeta && (
          <div style={{ width: 280, flexShrink: 0 }}>
            <div className="card" style={{ padding: 14 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <h4 style={{ margin: 0, fontSize: 13 }}>{selectedMeta.icon} {selectedNode.type}</h4>
                <button className="btn btn-sm" onClick={() => setShowAdvancedConfig(!showAdvancedConfig)} style={{ fontSize: 11 }}>
                  {showAdvancedConfig ? '表单' : 'JSON'}
                </button>
              </div>
              <label style={labelStyle}>名称</label>
              <input value={editLabel} onChange={e => setEditLabel(e.target.value)} style={inputStyle} />

              {!showAdvancedConfig && selectedFields.length > 0 && (
                <div style={{ marginTop: 6 }}>
                  {selectedFields.map(field => {
                    const raw = getNestedValue(draftConfig, field.path)
                    const val = raw == null ? '' : String(raw)
                    return (
                      <div key={field.path}>
                        <label style={labelStyle}>{field.label}</label>
                        {field.kind === 'select' ? (
                          <select value={val} onChange={e => handleFieldChange(field, e.target.value)} style={inputStyle}>
                            {(field.options ?? []).map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                          </select>
                        ) : field.kind === 'textarea' ? (
                          <textarea value={val} onChange={e => handleFieldChange(field, e.target.value)} rows={3} style={{ ...inputStyle, minHeight: 60, resize: 'vertical' }} />
                        ) : (
                          <input type={field.kind === 'number' ? 'number' : 'text'} value={val}
                            onChange={e => handleFieldChange(field, e.target.value)} placeholder={field.placeholder} style={inputStyle} />
                        )}
                      </div>
                    )
                  })}
                </div>
              )}

              {showAdvancedConfig && (
                <div style={{ marginTop: 6 }}>
                  <textarea value={advancedConfigText} onChange={e => setAdvancedConfigText(e.target.value)}
                    rows={10} style={{ ...inputStyle, minHeight: 180, resize: 'vertical', fontFamily: 'monospace' }} />
                </div>
              )}

              <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
                <button className="btn btn-secondary btn-sm" onClick={resetNodeConfig} style={{ flex: 1 }}>重置</button>
                <button className="btn btn-primary btn-sm" onClick={updateNode} style={{ flex: 1 }}>更新</button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

// ── Compare Panel ──
function ComparePanel({ data, onApprove, onReject, approving, onClose }: any) {
  return (
    <div className="card" style={{ marginBottom: 14, padding: 16, borderLeft: '4px solid #dd6b20', background: 'linear-gradient(135deg, #fffff0, #fff8e1)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 10 }}>
        <div>
          <h3 style={{ margin: '0 0 4px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ width: 10, height: 10, borderRadius: '50%', background: '#dd6b20', animation: 'pulse 1.5s infinite' }} />
            AI 优化建议
          </h3>
          <p style={{ margin: 0, fontSize: 12, color: '#555' }}>{data.optimization.opt_id} | {data.optimization.dataset}</p>
        </div>
        <button onClick={onClose} style={{ border: 'none', background: 'none', cursor: 'pointer', fontSize: 18 }}></button>
      </div>
      <div style={{ fontSize: 14, color: '#3d5248', marginBottom: 10, fontWeight: 500 }}>{data.optimization.drift_summary}</div>
      {data.optimization.changes?.length > 0 && (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12, marginBottom: 10, background: '#fff', borderRadius: 6 }}>
          <thead><tr style={{ background: '#f7fafc' }}>
            <th style={{ padding: '6px 10px', textAlign: 'left' }}>指标</th>
            <th style={{ padding: '6px 10px', textAlign: 'left' }}>当前</th>
            <th style={{ padding: '6px 10px', textAlign: 'left' }}>新值</th>
            <th style={{ padding: '6px 10px', textAlign: 'left' }}>变化</th>
          </tr></thead>
          <tbody>
            {data.optimization.changes.map((c: DriftChange, i: number) => (
              <tr key={i} style={{ borderBottom: '1px solid #f0f0f0' }}>
                <td style={{ padding: '6px 10px' }}>{c.field}</td>
                <td style={{ padding: '6px 10px', color: '#718096' }}>{c.old}</td>
                <td style={{ padding: '6px 10px', fontWeight: 600, color: '#dd6b20' }}>{c.new}</td>
                <td style={{ padding: '6px 10px', color: c.direction?.includes('↑') || c.direction?.includes('') ? '#e53e3e' : '#38a169' }}>{c.direction} {c.change_pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div style={{ fontSize: 12, color: '#718096', marginBottom: 8 }}>预估效果: {data.optimization.estimated_effect}</div>
      <div style={{ display: 'flex', gap: 8 }}>
        <button onClick={onApprove} disabled={approving} style={{ padding: '8px 22px', borderRadius: 6, border: 'none', background: approving ? '#a0aec0' : '#38a169', color: '#fff', fontSize: 13, fontWeight: 600, cursor: approving ? 'not-allowed' : 'pointer' }}>
          {approving ? '...' : ' 接受优化'}
        </button>
        <button onClick={onReject} style={{ padding: '8px 22px', borderRadius: 6, border: '1px solid #e53e3e', background: '#fff', color: '#e53e3e', fontSize: 13, cursor: 'pointer' }}> 拒绝</button>
      </div>
    </div>
  )
}

const labelStyle: CSSProperties = { display: 'block', marginTop: 8, marginBottom: 3, fontSize: 11, color: '#718096', fontWeight: 600 }
const inputStyle: CSSProperties = { width: '100%', padding: '6px 8px', borderRadius: 6, border: '1px solid #dde5e1', fontSize: 12, boxSizing: 'border-box' }
