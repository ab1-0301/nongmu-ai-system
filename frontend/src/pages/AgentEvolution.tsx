import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import type {
 AgentStatus, SceneList, EvolutionResult, DriftResult,
 PendingOptimizations, OptimizationItem, DriftChange, EvalResult,
} from '../types'

const DATASETS = ['pig', 'pig_multi', 'poultry'] as const
const ALERT_TYPES = ['ammonia', 'heat_stress', 'feeding'] as const

export default function AgentEvolution() {
 const navigate = useNavigate()
 const [status, setStatus] = useState<AgentStatus | null>(null)
 const [scenes, setScenes] = useState<SceneList | null>(null)
 const [dataset, setDataset] = useState<string>('pig')
 const [alertType, setAlertType] = useState<string>('ammonia')
 const [evolving, setEvolving] = useState(false)
 const [evolutionResult, setEvolutionResult] = useState<EvolutionResult | null>(null)
 const [driftResult, setDriftResult] = useState<DriftResult | null>(null)
 const [pendingOpts, setPendingOpts] = useState<PendingOptimizations | null>(null)
 const [optHistory, setOptHistory] = useState<OptimizationItem[]>([])
 const [loading, setLoading] = useState(false)
 const [error, setError] = useState('')
 const [log, setLog] = useState<string[]>([])

 const addLog = (msg: string) => setLog(prev => [...prev.slice(-50), `${new Date().toLocaleTimeString()} ${msg}`])

 const refreshAll = useCallback(async () => {
 try {
 const [s, sc] = await Promise.all([
 api.agents.status().catch(() => null),
 api.agents.listScenes().catch(() => null),
 ])
 setStatus(s)
 setScenes(sc)
 } catch {}
 }, [])

 const refreshOpts = useCallback(async () => {
 try {
 const [p, h] = await Promise.all([
 api.agents.pendingOpts(),
 api.agents.optHistory(30),
 ])
 setPendingOpts(p)
 setOptHistory(h.items || [])
 } catch {}
 }, [])

 useEffect(() => { refreshAll(); refreshOpts() }, [refreshAll, refreshOpts])

 const handleEvolve = async () => {
 setEvolving(true)
 setEvolutionResult(null)
 setError('')
 setLog([])
 addLog(`开始进化: ${dataset} / ${alertType}`)
 try {
 const result = await api.agents.evolve(dataset, alertType)
 setEvolutionResult(result)
 result.log?.forEach((l: string) => addLog(l))
 addLog(' 进化完成')
 refreshAll()
 } catch (e: any) {
 setError(e.message)
 addLog(` 失败: ${e.message}`)
 } finally {
 setEvolving(false)
 }
 }

 const handleDriftCheck = async () => {
 setLoading(true)
 setDriftResult(null)
 setError('')
 addLog(`漂移检测: ${dataset}`)
 try {
 const result = await api.agents.driftCheck(dataset)
 setDriftResult(result)
 if (result.status === 'drift_detected') {
 addLog(` 检测到漂移! 漂移评分: ${result.drift_score}`)
 refreshOpts()
 } else {
 addLog(` ${result.message || '场景稳定'}`)
 }
 } catch (e: any) {
 setError(e.message)
 } finally {
 setLoading(false)
 }
 }

 const handleApprove = async (optId: string) => {
 try {
 await api.agents.approveOpt(optId)
 addLog(` 已批准优化: ${optId}`)
 refreshOpts()
 refreshAll()
 } catch (e: any) {
 setError(e.message)
 }
 }

 const handleReject = async (optId: string) => {
 try {
 await api.agents.rejectOpt(optId)
 addLog(` 已拒绝优化: ${optId}`)
 refreshOpts()
 } catch (e: any) {
 setError(e.message)
 }
 }

 const handleViewInEditor = (optId: string) => {
 navigate(`/workbench?compare=${optId}`)
 }

 const riskColor = (risk: string) =>
 risk === 'high_risk' ? '#e53e3e' : risk === 'attention' ? '#dd6b20' : '#38a169'

 const gradeColor = (g: string) =>
 g === 'A' ? '#38a169' : g === 'B' ? '#2b6cb0' : g === 'C' ? '#dd6b20' : '#e53e3e'

 return (
 <div style={{ maxWidth: 1100, margin: '0 auto' }}>
 {/* Header */}
 <div style={{
 background: 'linear-gradient(135deg,#1a365d,#2b6cb0)', color: '#fff',
 padding: 24, borderRadius: 12, marginBottom: 20,
 }}>
 <h1 style={{ margin: 0, fontSize: 24 }}> Agent 进化面板</h1>
 <div style={{ fontSize: 13, opacity: .8, marginTop: 6 }}>
 {status ? `工具: ${status.tools.length}个 | 场景库: ${status.scenes_count}个 | 进化次数: ${status.evolution_count}` : '加载中...'}
 </div>
 </div>

 {/* Controls */}
 <div style={{
 background: '#fff', borderRadius: 12, padding: 20, marginBottom: 20,
 boxShadow: '0 1px 3px rgba(0,0,0,.06)',
 display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap',
 }}>
 <select value={dataset} onChange={e => setDataset(e.target.value)}
 style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #e2e8f0', fontSize: 14 }}>
 {DATASETS.map(d => <option key={d} value={d}>{d}</option>)}
 </select>
 <select value={alertType} onChange={e => setAlertType(e.target.value)}
 style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #e2e8f0', fontSize: 14 }}>
 {ALERT_TYPES.map(a => <option key={a} value={a}>{a}</option>)}
 </select>
 <button onClick={handleEvolve} disabled={evolving}
 style={{
 padding: '10px 24px', borderRadius: 8, border: 'none',
 background: evolving ? '#a0aec0' : '#2b6cb0', color: '#fff',
 fontSize: 15, fontWeight: 600, cursor: evolving ? 'not-allowed' : 'pointer',
 }}>
 {evolving ? '⏳ 进化中...' : ' 一键进化'}
 </button>
 <button onClick={handleDriftCheck} disabled={loading}
 style={{
 padding: '10px 24px', borderRadius: 8, border: '1px solid #dd6b20',
 background: '#fff', color: '#dd6b20', fontSize: 15, cursor: 'pointer',
 }}>
 漂移检测
 </button>
 </div>

 {error && (
 <div style={{ background: '#fff5f5', color: '#c53030', padding: 12, borderRadius: 8, marginBottom: 16 }}>
 {error} <button onClick={() => setError('')} style={{ marginLeft: 12, cursor: 'pointer', border: 'none', background: 'none', color: '#c53030' }}></button>
 </div>
 )}

 {/* Drift Result */}
 {driftResult && driftResult.status === 'drift_detected' && (
 <div style={{
 background: '#fffff0', borderRadius: 12, padding: 20, marginBottom: 20,
 boxShadow: '0 1px 3px rgba(0,0,0,.06)', borderLeft: '4px solid #dd6b20',
 }}>
 <h3 style={{ margin: '0 0 12px', color: '#dd6b20' }}> 场景漂移检测</h3>
 <p style={{ margin: '0 0 8px', fontSize: 14, color: '#555' }}>
 漂移评分: <strong>{driftResult.drift_score}</strong> | {driftResult.summary}
 </p>
 <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
 <thead>
 <tr style={{ background: '#f7fafc' }}>
 <th style={{ padding: 8, textAlign: 'left' }}>指标</th>
 <th style={{ padding: 8, textAlign: 'left' }}>之前</th>
 <th style={{ padding: 8, textAlign: 'left' }}>现在</th>
 <th style={{ padding: 8, textAlign: 'left' }}>变化</th>
 </tr>
 </thead>
 <tbody>
 {driftResult.changes?.map((c: DriftChange, i: number) => (
 <tr key={i} style={{ borderBottom: '1px solid #f0f0f0' }}>
 <td style={{ padding: 8 }}>{c.field}</td>
 <td style={{ padding: 8 }}>{c.old}</td>
 <td style={{ padding: 8, fontWeight: 600 }}>{c.new}</td>
 <td style={{ padding: 8, color: c.direction.includes('↑') || c.direction.includes('') ? '#e53e3e' : '#38a169' }}>
 {c.direction} {c.change_pct}%
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 <p style={{ marginTop: 12, fontSize: 13, color: '#718096' }}>
 预估效果: {driftResult.estimated_effect} | 请在下方审批
 </p>
 {driftResult.opt_id && (
 <button onClick={() => handleViewInEditor(driftResult.opt_id!)}
 style={{
 marginTop: 8, padding: '8px 20px', borderRadius: 6,
 border: '1px solid #2b6cb0', background: '#ebf8ff',
 color: '#2b6cb0', fontSize: 14, cursor: 'pointer',
 }}>
 在流程编辑器中查看详情
 </button>
 )}
 </div>
 )}

 {/* Pending Optimizations */}
 {pendingOpts && pendingOpts.total > 0 && (
 <div style={{
 background: '#fff', borderRadius: 12, padding: 20, marginBottom: 20,
 boxShadow: '0 1px 3px rgba(0,0,0,.06)',
 }}>
 <h3 style={{ margin: '0 0 16px' }}>
 待审批优化 ({pendingOpts.total})
 </h3>
 {pendingOpts.items.map((opt: OptimizationItem) => {
 const changes: DriftChange[] = (() => {
 try { return JSON.parse(opt.changes) } catch { return [] }
 })()
 return (
 <div key={opt.opt_id} style={{
 border: '1px solid #e2e8f0', borderRadius: 8, padding: 16, marginBottom: 12,
 }}>
 <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
 <div>
 <strong style={{ fontSize: 14 }}>{opt.opt_id}</strong>
 <span style={{ marginLeft: 12, fontSize: 12, color: '#718096' }}>{opt.dataset} | {opt.created_at?.slice(0, 16)}</span>
 </div>
 <div style={{ display: 'flex', gap: 8 }}>
 <button onClick={() => handleViewInEditor(opt.opt_id)}
 style={{
 padding: '6px 16px', borderRadius: 6, border: '1px solid #2b6cb0',
 background: '#ebf8ff', color: '#2b6cb0', fontSize: 13, cursor: 'pointer',
 }}>
 在编辑器中查看
 </button>
 <button onClick={() => handleApprove(opt.opt_id)}
 style={{
 padding: '6px 20px', borderRadius: 6, border: 'none',
 background: '#38a169', color: '#fff', fontSize: 13, cursor: 'pointer',
 }}>
 接受
 </button>
 <button onClick={() => handleReject(opt.opt_id)}
 style={{
 padding: '6px 20px', borderRadius: 6, border: '1px solid #e53e3e',
 background: '#fff', color: '#e53e3e', fontSize: 13, cursor: 'pointer',
 }}>
 拒绝
 </button>
 </div>
 </div>
 <p style={{ margin: '0 0 8px', fontSize: 13, color: '#555' }}>{opt.drift_summary}</p>
 <div style={{ display: 'flex', gap: 16, fontSize: 12, color: '#718096' }}>
 <span>当前: {opt.old_workflow_id || '无'}</span>
 <span>→ 建议: {opt.suggested_workflow_id || '待生成'}</span>
 </div>
 {changes.length > 0 && (
 <div style={{ marginTop: 8 }}>
 {changes.map((c: DriftChange, i: number) => (
 <span key={i} style={{
 display: 'inline-block', margin: '2px 4px', padding: '2px 8px',
 borderRadius: 4, fontSize: 11, background: '#f7fafc',
 }}>
 {c.field}: {c.old} {c.direction} {c.new}
 </span>
 ))}
 </div>
 )}
 </div>
 )
 })}
 </div>
 )}

 {/* Evolution Result */}
 {evolutionResult && (
 <div style={{
 background: '#fff', borderRadius: 12, padding: 20, marginBottom: 20,
 boxShadow: '0 1px 3px rgba(0,0,0,.06)', borderLeft: '4px solid #38a169',
 }}>
 <h3 style={{ margin: '0 0 12px' }}> 进化结果</h3>
 <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12, marginBottom: 16 }}>
 <Metric label="数据集"value={evolutionResult.dataset} />
 <Metric label="方法"value={evolutionResult.method} />
 <Metric label="工作流"value={evolutionResult.workflow_id} />
 <Metric label="耗时"value={`${evolutionResult.duration_seconds}s`} />
 </div>
 {evolutionResult.evaluation && <EvalCard eval={evolutionResult.evaluation} />}
 </div>
 )}

 {/* Scene Library */}
 {scenes && scenes.scenes.length > 0 && (
 <div style={{
 background: '#fff', borderRadius: 12, padding: 20, marginBottom: 20,
 boxShadow: '0 1px 3px rgba(0,0,0,.06)',
 }}>
 <h3 style={{ margin: '0 0 12px' }}> 场景库 ({scenes.total}个)</h3>
 <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 10 }}>
 {scenes.scenes.map(s => (
 <div key={s.scene_id} style={{
 border: '1px solid #e2e8f0', borderRadius: 8, padding: 12,
 }}>
 <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 4 }}>
 {s.livestock} · {s.season}
 </div>
 <div style={{ fontSize: 12, color: '#718096', marginBottom: 6 }}>
 → {s.workflow_id}
 </div>
 <div style={{ display: 'flex', gap: 12, fontSize: 12 }}>
 <span>⭐ {s.score}</span>
 <span> {s.times_used}次</span>
 </div>
 </div>
 ))}
 </div>
 </div>
 )}

 {/* Optimization History */}
 {optHistory.length > 0 && (
 <div style={{
 background: '#fff', borderRadius: 12, padding: 20, marginBottom: 20,
 boxShadow: '0 1px 3px rgba(0,0,0,.06)',
 }}>
 <h3 style={{ margin: '0 0 12px' }}> 优化历史 ({optHistory.length}条)</h3>
 {optHistory.slice(0, 20).map((opt: OptimizationItem) => (
 <div key={opt.opt_id} style={{
 display: 'flex', alignItems: 'center', justifyContent: 'space-between',
 padding: '8px 0', borderBottom: '1px solid #f7fafc', fontSize: 13,
 }}>
 <div>
 <span style={{
 display: 'inline-block', width: 8, height: 8, borderRadius: '50%', marginRight: 8,
 background: opt.status === 'approved' ? '#38a169' : opt.status === 'rejected' ? '#e53e3e' : '#ecc94b',
 }} />
 {opt.opt_id} — {opt.drift_summary.slice(0, 60)}
 </div>
 <div style={{ color: '#718096', fontSize: 12 }}>
 {opt.decided_at ? `${opt.user_decision} · ${opt.decided_at?.slice(0, 16)}` : '待审批'}
 {opt.result_score != null && <span style={{ marginLeft: 8 }}>⭐{opt.result_score}</span>}
 </div>
 </div>
 ))}
 </div>
 )}

 {/* Log */}
 {log.length > 0 && (
 <details style={{
 background: '#1a202c', color: '#a0ffa0', borderRadius: 12, padding: 16,
 fontFamily: 'monospace', fontSize: 12
 }}>
 <summary style={{ cursor: 'pointer', marginBottom: 8, color: '#fff' }}> 运行日志</summary>
 {log.map((l, i) => <div key={i}>{l}</div>)}
 </details>
 )}
 </div>
 )
}

function Metric({ label, value }: { label: string; value: string }) {
 return (
 <div style={{ background: '#f7fafc', borderRadius: 8, padding: 12 }}>
 <div style={{ fontSize: 11, color: '#718096', marginBottom: 4 }}>{label}</div>
 <div style={{ fontSize: 15, fontWeight: 600, wordBreak: 'break-all' }}>{value}</div>
 </div>
 )
}

function EvalCard({ eval: e }: { eval: EvalResult }) {
 return (
 <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))', gap: 10 }}>
 <div style={{ background: '#f7fafc', borderRadius: 8, padding: 12, textAlign: 'center' }}>
 <div style={{ fontSize: 24, fontWeight: 700, color: '#38a169' }}>{e.score}</div>
 <div style={{ fontSize: 11, color: '#718096' }}>得分</div>
 </div>
 <div style={{ background: '#f7fafc', borderRadius: 8, padding: 12, textAlign: 'center' }}>
 <div style={{ fontSize: 24, fontWeight: 700 }}>{e.total_tasks}</div>
 <div style={{ fontSize: 11, color: '#718096' }}>任务数</div>
 </div>
 <div style={{ background: '#f7fafc', borderRadius: 8, padding: 12, textAlign: 'center' }}>
 <div style={{ fontSize: 24, fontWeight: 700 }}>{e.close_rate}%</div>
 <div style={{ fontSize: 11, color: '#718096' }}>闭环率</div>
 </div>
 <div style={{ background: '#f7fafc', borderRadius: 8, padding: 12, textAlign: 'center' }}>
 <div style={{
 fontSize: 24, fontWeight: 700,
 color: e.grade === 'A' ? '#38a169' : e.grade === 'B' ? '#2b6cb0' : e.grade === 'C' ? '#dd6b20' : '#e53e3e'
 }}>{e.grade}</div>
 <div style={{ fontSize: 11, color: '#718096' }}>评级</div>
 </div>
 </div>
 )
}
