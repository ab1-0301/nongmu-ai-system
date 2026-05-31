import { useState, useEffect } from 'react'
import { api } from '../api'

type SceneInfo = {
 scene_id: string
 dataset: string
 livestock: string
 season: string
 risk_profile: string
 workflow_id: string
 generation_method: string
 score: number
 created_at: string
}

type EvoItem = {
 dataset: string
 alert_type: string
 method: string
 workflow_id: string
 score: number
 timestamp: string
}

type OptItem = {
 opt_id: string
 dataset: string
 drift_summary: string
 estimated_effect: string
 status: string
 created_at: string
}

type StatusInfo = {
 name: string
 tools: string[]
 scenes_count: number
 evolution_count: number
}

const LIVESTOCK: Record<string, string> = { pig: ' 猪', poultry: ' 家禽', cattle: ' 牛', sheep: ' 羊' }
const RISK: Record<string, { label: string; cls: string }> = {
 high_risk: { label: '高风险', cls: 'badge-danger' },
 attention: { label: '需关注', cls: 'badge-warning' },
 normal: { label: '正常', cls: 'badge-success' },
}
const METHOD: Record<string, string> = {
 exact_match: '精确匹配', nearby_mutate: '邻近变异', zero_shot: '零样本生成', manual: '手动',
}

export default function AgentCenter() {
 const [status, setStatus] = useState<StatusInfo | null>(null)
 const [scenes, setScenes] = useState<SceneInfo[]>([])
 const [history, setHistory] = useState<EvoItem[]>([])
 const [pendings, setPendings] = useState<OptItem[]>([])
 const [dataset, setDataset] = useState('pig')
 const [alertType, setAlertType] = useState('ammonia')
 const [loading, setLoading] = useState(false)
 const [msg, setMsg] = useState('')
 const [tab, setTab] = useState<'scenes' | 'evolve' | 'pending'>('scenes')

 const load = async () => {
 try {
 const [st, sc, hi, pe] = await Promise.all([
 fetch('/api/agents/status').then(r => r.json()),
 fetch('/api/agents/scenes').then(r => r.json()).then(d => d.scenes || d),
 fetch('/api/agents/history').then(r => r.json()).then(d => d.history || d),
 fetch('/api/agents/optimizations/pending').then(r => r.json()).then(d => d.items || d),
 ])
 setStatus(st)
 setScenes(sc || [])
 setHistory(hi?.history || [])
 setPendings(pe?.items || [])
 } catch (e: any) {
 setMsg('加载失败: ' + e.message)
 }
 }

 useEffect(() => { load() }, [])

 const doAction = async (endpoint: string, body: any, label: string) => {
 setLoading(true)
 setMsg('')
 try {
 const res = await fetch(endpoint, {
 method: 'POST',
 headers: { 'Content-Type': 'application/json' },
 body: JSON.stringify(body),
 })
 const data = await res.json()
 if (!res.ok) throw new Error(data.detail || res.statusText)
 setMsg(` ${label}完成: ${data.status || data.workflow_id || data.scene_id || 'OK'}`)
 // 通知 Workbench 可以载入结果
 if (data.workflow_id) {
 window.dispatchEvent(new CustomEvent('agent-load-to-editor', {
 detail: { workflowId: data.workflow_id, workflowName: data.workflow_name || data.workflow_id }
 }))
 }
 await load()
 } catch (e: any) {
 setMsg(` ${label}失败: ${e.message}`)
 }
 setLoading(false)
 }

 const doApprove = async (optId: string) => {
 setLoading(true)
 setMsg('')
 try {
 const res = await fetch(`/api/agents/optimizations/${optId}/approve`, { method: 'POST' })
 const data = await res.json()
 setMsg(` 已批准: ${data.status}`)
 if (data.workflow_id) {
 window.dispatchEvent(new CustomEvent('agent-load-to-editor', {
 detail: { workflowId: data.workflow_id, workflowName: data.workflow_id }
 }))
 }
 await load()
 } catch (e: any) {
 setMsg(' 批准失败: ' + e.message)
 }
 setLoading(false)
 }

 const doReject = async (optId: string) => {
 setLoading(true)
 setMsg('')
 try {
 const res = await fetch(`/api/agents/optimizations/${optId}/reject`, { method: 'POST' })
 const data = await res.json()
 setMsg(` 已拒绝: ${data.status}`)
 await load()
 } catch (e: any) {
 setMsg(' 拒绝失败: ' + e.message)
 }
 setLoading(false)
 }

 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> Meta-Agent 进化中心</h2>
 <div className="subtitle">场景自适应 · 工作流自动匹配/生成/变异 · 漂移检测与优化提案</div>
 </div>
 </div>

 {msg && <div className={`status-msg ${msg.startsWith('') ? 'success' : 'error'} mb-16`}>{msg}</div>}

 {/* KPI */}
 <div className="kpi-grid">
 <div className="kpi info"><div className="kpi-icon"></div><div className="val">{status?.name || '-'}</div><div className="label">Agent 名称</div></div>
 <div className="kpi success"><div className="kpi-icon"></div><div className="val">{status?.scenes_count ?? 0}</div><div className="label">场景库</div></div>
 <div className="kpi warning"><div className="kpi-icon"></div><div className="val">{status?.evolution_count ?? 0}</div><div className="label">进化记录</div></div>
 <div className="kpi"><div className="kpi-icon">⏳</div><div className="val">{pendings.length}</div><div className="label">待审批</div></div>
 </div>

 {/* Tabs */}
 <div className="flex-row"style={{ gap: 0, marginBottom: 16 }}>
 {['scenes', 'evolve', 'pending'].map(t => (
 <button
 key={t}
 onClick={() => setTab(t as any)}
 className={`btn btn-sm ${tab === t ? 'btn-primary' : 'btn-secondary'}`}
 style={{ borderRadius: '8px 8px 0 0' }}
 >
 {{ scenes: ' 场景库', evolve: ' 进化操作', pending: `⏳ 待审批 (${pendings.length})` }[t]}
 </button>
 ))}
 </div>

 {/* Tab: 场景库 */}
 {tab === 'scenes' && (
 <div className="card">
 <div className="card-header">
 <h3 style={{ margin: 0 }}>场景指纹库</h3>
 <span className="badge badge-ghost">{scenes.length} 条</span>
 </div>
 <div style={{ overflow: 'auto', maxHeight: 500 }}>
 <table>
 <thead><tr>
 <th>场景ID</th><th>数据集</th><th>养殖</th><th>季节</th><th>风险</th>
 <th>工作流</th><th>生成方式</th><th>评分</th>
 </tr></thead>
 <tbody>
 {scenes.map((s: any) => (
 <tr key={s.scene_id}>
 <td><code style={{ fontSize: 11 }}>{s.scene_id}</code></td>
 <td>{s.dataset}</td>
 <td>{LIVESTOCK[s.livestock] || s.livestock}</td>
 <td>{s.season ==="winter"?"冬": s.season ==="spring"?"春": s.season ==="summer"?"夏": s.season ==="autumn"?"秋": s.season}</td>
 <td><span className={`badge ${RISK[s.risk_profile]?.cls || ''}`}>{RISK[s.risk_profile]?.label || s.risk_profile}</span></td>
 <td><code>{s.workflow_id}</code></td>
 <td>{METHOD[s.generation_method] || s.generation_method}</td>
 <td>{s.score?.toFixed?.(1) ?? s.score}{typeof s.score === 'number' ? '%' : ''}</td>
 </tr>
 ))}
 {scenes.length === 0 && <tr><td colSpan={8} style={{ textAlign: 'center', color: '#6b8a7a', padding: 32 }}>暂无场景记录</td></tr>}
 </tbody>
 </table>
 </div>
 </div>
 )}

 {/* Tab: 进化操作 */}
 {tab === 'evolve' && (
 <div style={{ display: 'grid', gap: 16 }}>
 {/* Controls */}
 <div className="card">
 <div className="card-header">
 <h3 style={{ margin: 0 }}>进化参数</h3>
 </div>
 <div className="grid2">
 <div className="form-group">
 <label>数据集</label>
 <select value={dataset} onChange={e => setDataset(e.target.value)}>
 <option value="pig"> 猪场 (demo_farm)</option>
 <option value="pig_multi"> 多猪场 (demo_farm_multi)</option>
 <option value="poultry"> 家禽 (demo_poultry)</option>
 </select>
 </div>
 <div className="form-group">
 <label>告警类型</label>
 <select value={alertType} onChange={e => setAlertType(e.target.value)}>
 <option value="ammonia">氨气过高</option>
 <option value="heat_stress">热应激</option>
 <option value="feeding">饲喂异常</option>
 <option value="mortality">死亡率异常</option>
 </select>
 </div>
 </div>
 <div className="flex-row"style={{ marginTop: 12, flexWrap: 'wrap' }}>
 <button className="btn btn-info"onClick={() => doAction('/api/agents/scene/extract', { dataset, alert_type: alertType }, '场景提取')} disabled={loading}> 提取场景</button>
 <button className="btn btn-info"onClick={() => doAction('/api/agents/scene/match', { dataset, alert_type: alertType }, '场景匹配')} disabled={loading}> 匹配</button>
 <button className="btn btn-primary"onClick={() => doAction('/api/agents/generate', { dataset, alert_type: alertType }, '生成')} disabled={loading}> 零样本生成</button>
 <button className="btn btn-warning"onClick={() => doAction('/api/agents/evolve', { dataset, alert_type: alertType }, '一键进化')} disabled={loading}> 一键进化</button>
 <button className="btn btn-secondary btn-sm"onClick={() => doAction('/api/agents/drift-check', { dataset, alert_type: alertType }, '漂移检测')} disabled={loading}> 漂移检测</button>
 </div>
 </div>

 {/* History */}
 <div className="card">
 <div className="card-header">
 <h3 style={{ margin: 0 }}>进化历史</h3>
 <span className="badge badge-ghost">{history.length} 条</span>
 </div>
 <div style={{ overflow: 'auto', maxHeight: 400 }}>
 <table>
 <thead><tr><th>数据集</th><th>类型</th><th>方法</th><th>工作流ID</th><th>评分</th><th>时间</th></tr></thead>
 <tbody>
 {history.map((h: any, i: number) => (
 <tr key={i}>
 <td>{h.dataset}</td><td>{h.alert_type}</td>
 <td>{METHOD[h.method] || h.method}</td>
 <td><code>{h.workflow_id || '-'}</code></td>
 <td>{h.score?.toFixed?.(1) ?? '-'}{typeof h.score === 'number' ? '%' : ''}</td>
 <td style={{ fontSize: 12, color: '#6b8a7a' }}>{h.timestamp}</td>
 </tr>
 ))}
 {history.length === 0 && <tr><td colSpan={6} style={{ textAlign: 'center', color: '#6b8a7a', padding: 32 }}>暂无进化记录</td></tr>}
 </tbody>
 </table>
 </div>
 </div>
 </div>
 )}

 {/* Tab: 待审批 */}
 {tab === 'pending' && (
 <div className="card">
 <div className="card-header">
 <h3 style={{ margin: 0 }}>⏳ 待审批优化提案</h3>
 <span className="badge badge-warning">{pendings.length} 项</span>
 </div>
 <div style={{ display: 'grid', gap: 8 }}>
 {pendings.map((opt: any) => (
 <div key={opt.opt_id} style={{ background: '#fffdf5', border: '1px solid #f5d28c', borderRadius: 12, padding: 16 }}>
 <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 8 }}>
 <div>
 <div style={{ fontWeight: 700, color: '#7c4a00' }}>{opt.opt_id}</div>
 <div style={{ fontSize: 13, color: '#3d5248', marginTop: 4 }}>{opt.drift_summary}</div>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginTop: 4 }}>
 数据集: {opt.dataset} · 预计影响: {opt.estimated_effect} · {opt.created_at}
 </div>
 </div>
 <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
 <button className="btn btn-success btn-sm"onClick={() => doApprove(opt.opt_id)} disabled={loading}> 接受</button>
 <button className="btn btn-danger btn-sm"onClick={() => doReject(opt.opt_id)} disabled={loading}> 拒绝</button>
 </div>
 </div>
 </div>
 ))}
 {pendings.length === 0 && <div style={{ textAlign: 'center', color: '#6b8a7a', padding: 32 }}>暂无待审批提案</div>}
 </div>
 </div>
 )}

 {/* Tools */}
 {status?.tools && (
 <div className="card mt-16">
 <div className="card-header">
 <h3 style={{ margin: 0 }}> 已注册工具</h3>
 <span className="badge badge-ghost">{status.tools.length} 个</span>
 </div>
 <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
 {status.tools.map((t: string) => (
 <span key={t} className="pill">{t}</span>
 ))}
 </div>
 </div>
 )}
 </div>
 )
}
