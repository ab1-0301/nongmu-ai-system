import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { DataPreview, DataSource, IngestResult, UploadResult, AutoAnalysis } from '../types'

const FORMAT_OPTIONS = [
 { id: 'smart', label: '智能识别', accept: '.csv,.tsv,.txt,.json,.xlsx', desc: '自动识别表格格式并转成标准 CSV' },
 { id: 'csv', label: 'CSV', accept: '.csv', desc: '标准表格文件' },
 { id: 'excel', label: 'Excel', accept: '.xlsx', desc: '自动读取第一个工作表' },
 { id: 'json', label: 'JSON', accept: '.json', desc: '支持数组或 rows/data/items' },
 { id: 'text', label: '文本', accept: '.tsv,.txt', desc: '支持制表符或分隔符文本' },
]

const FILE_FILTERS = [
 { id: 'all', label: '全部文件' },
 { id: 'csv', label: 'CSV' },
 { id: 'json', label: 'JSON' },
 { id: 'xlsx', label: 'Excel' },
 { id: 'text', label: '文本' },
]

const SUPPORTED_EXTENSIONS = ['.csv', '.tsv', '.txt', '.json', '.xlsx']

function getExt(name: string) {
 const idx = name.lastIndexOf('.')
 return idx >= 0 ? name.slice(idx).toLowerCase() : ''
}

function matchFilter(name: string, filterId: string) {
 const ext = getExt(name)
 if (filterId === 'all') return true
 if (filterId === 'text') return ext === '.txt' || ext === '.tsv'
 return ext === `.${filterId}`
}

export default function DataManager({ onUploadDone }: { onUploadDone?: (info: any) => void } = {}) {
 const [sources, setSources] = useState<DataSource[]>([])
 const [selectedDS, setSelectedDS] = useState('')
 const [selectedFile, setSelectedFile] = useState('')
 const [preview, setPreview] = useState<DataPreview | null>(null)
 const [uploading, setUploading] = useState(false)
 const [status, setStatus] = useState('')
 const [desensitized, setDesensitized] = useState<any[]>([])
 const [dragOver, setDragOver] = useState(false)
 const [livestock, setLivestock] = useState('pig')
 const [dataset, setDataset] = useState('uploads')
 const [uploadProgress, setUploadProgress] = useState('')
 const [uploadMode, setUploadMode] = useState('smart')
  const [autoAnalyze, setAutoAnalyze] = useState(true)
  const [sceneAnalyzing, setSceneAnalyzing] = useState(false)
  const [sceneResult, setSceneResult] = useState<any>(null)
 const [selectedLocalFile, setSelectedLocalFile] = useState<File | null>(null)
 const [sourceFilter, setSourceFilter] = useState('all')
 const [searchText, setSearchText] = useState('')
 const [agentAnalysis, setAgentAnalysis] = useState<AutoAnalysis | null>(null)
  const [wfRunning, setWfRunning] = useState(false)
  const [wfResult, setWfResult] = useState<any>(null)
  const [wfError, setWfError] = useState('')
 const [sensorForm, setSensorForm] = useState({
 dataset: 'uploads',
 livestock: 'pig',
 date: '',
 farm_id: 'FARM-001',
 barn_id: 'BARN-001',
 temp_in_c: '25',
 rh_in_pct: '68',
 ammonia_ppm: '12',
 })
 const [manualType, setManualType] = useState<'environment' | 'feeding'>('environment')
 const [manualForm, setManualForm] = useState({
 dataset: 'uploads',
 livestock: 'pig',
 date: '',
 farm_id: 'FARM-001',
 barn_id: 'BARN-001',
 temp_in_c: '24',
 rh_in_pct: '66',
 ammonia_ppm: '10',
 feed_kg: '1150',
 water_l: '2800',
 mortality_count: '0',
 egg_production: '0',
 })

 useEffect(() => {
 refreshSources()
 api.data.desensitizedList().then(setDesensitized).catch(() => {})
 }, [])

 const handleRunWorkflow = async () => {
    const wfId = agentAnalysis?.match?.workflow_id
    if (!wfId) return
    setWfRunning(true)
    setWfError('')
    setWfResult(null)
    try {
      const result = await api.workflows.run(wfId)
      setWfResult(result)
    } catch (e: any) {
      setWfError(e.message || '执行失败')
    } finally {
      setWfRunning(false)
    }
  }

  const currentFormat = FORMAT_OPTIONS.find(item => item.id === uploadMode) || FORMAT_OPTIONS[0]

 const filteredSources = useMemo(() => {
 const query = searchText.trim().toLowerCase()
 return sources
 .map(ds => {
 const files = ds.files_list.filter(file => {
 const extMatch = matchFilter(file, sourceFilter)
 const textMatch = !query || file.toLowerCase().includes(query) || ds.name.toLowerCase().includes(query)
 return extMatch && textMatch
 })
 return { ...ds, files_list: files, files: files.length }
 })
 .filter(ds => ds.files_list.length > 0)
 }, [searchText, sourceFilter, sources])

 const refreshSources = async () => {
 try {
 const srcs = await api.data.sources()
 setSources(srcs)
 } catch (e) {
 console.error(e)
 }
 }

 const loadPreview = async (ds: string, file: string) => {
 setSelectedDS(ds)
 setSelectedFile(file)
 try {
 const p = await api.data.preview(ds, file, 50)
 setPreview(p)
 } catch (e: any) {
 setStatus(' 预览失败: ' + e.message)
 }
 }

 const doUpload = async (file: File) => {
 const ext = getExt(file.name)
 if (!SUPPORTED_EXTENSIONS.includes(ext)) {
 setStatus(` 不支持 ${ext || '该'} 文件，请上传 CSV / TSV / TXT / JSON / XLSX`)
 return
 }

 setSelectedLocalFile(file)
 setUploading(true)
 setUploadProgress('上传并智能转换中...')
 setStatus('')

 try {
 const result: UploadResult = await api.data.upload(file, dataset, livestock)
 const modeLabel = result.record_type === 'feeding' ? '饲喂记录' : '环境读数'
 const convertedLabel = result.normalized_file ? `标准文件：${result.normalized_file}` : `保存文件：${result.filename}`
 const sourceLabel = result.source_format ? `来源格式：${result.source_format.toUpperCase()}` : ''
 const fieldLabel = result.detected_fields?.length ? `识别字段：${result.detected_fields.join(', ')}` : ''
 const summary = result.status === 'imported'
 ? `已识别为${modeLabel}，共导入 ${result.rows} 行`
 : '自动转换失败，已保留原文件'

 // ── 保存 Agent 自动分析结果 ──
 if (result.auto_analysis) {
 setAgentAnalysis(result.auto_analysis)
 }

 setStatus(` 上传完成：${summary}；${sourceLabel}；${convertedLabel}${fieldLabel ? `；${fieldLabel}` : ''}${result.note ? `；${result.note}` : ''}`)
 await refreshSources()
 } catch (err: any) {
 setStatus(' 上传失败: ' + err.message)
 }

 setUploading(false)
 setUploadProgress('')
 }

 const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
 const file = e.target.files?.[0]
 if (file) doUpload(file)
 }

 const handleDrop = (e: React.DragEvent) => {
 e.preventDefault()
 setDragOver(false)
 const file = e.dataTransfer.files?.[0]
 if (file) {
 doUpload(file)
 }
 }

 const handleDesensitize = async () => {
 setStatus('⏳ 脱敏处理中...')
 try {
 await api.data.desensitize()
 const list = await api.data.desensitizedList()
 setDesensitized(list)
 setStatus(' 脱敏完成')
 } catch (e: any) {
 setStatus(' 脱敏失败: ' + e.message)
 }
 }

 const handleSensorPush = async () => {
 setStatus('⏳ 传感器推送中...')
 try {
 const result: IngestResult = await api.data.pushSensor({
 dataset: sensorForm.dataset,
 livestock: sensorForm.livestock,
 date: sensorForm.date,
 farm_id: sensorForm.farm_id,
 barn_id: sensorForm.barn_id,
 temp_in_c: Number(sensorForm.temp_in_c || 0),
 rh_in_pct: Number(sensorForm.rh_in_pct || 0),
 ammonia_ppm: Number(sensorForm.ammonia_ppm || 0),
 })
 setStatus(` 传感器数据已写入：${result.saved_file}；${result.note || ''}`)
 if (result.auto_analysis) setAgentAnalysis(result.auto_analysis)
 await refreshSources()
 } catch (e: any) {
 setStatus(' 传感器推送失败: ' + e.message)
 }
 }

 const handleManualEntry = async () => {
 setStatus('⏳ 人工录入中...')
 try {
 const data = manualType === 'environment'
 ? {
 date: manualForm.date,
 farm_id: manualForm.farm_id,
 barn_id: manualForm.barn_id,
 temp_in_c: Number(manualForm.temp_in_c || 0),
 rh_in_pct: Number(manualForm.rh_in_pct || 0),
 ammonia_ppm: Number(manualForm.ammonia_ppm || 0),
 }
 : {
 date: manualForm.date,
 farm_id: manualForm.farm_id,
 barn_id: manualForm.barn_id,
 feed_kg: Number(manualForm.feed_kg || 0),
 water_l: Number(manualForm.water_l || 0),
 mortality_count: Number(manualForm.mortality_count || 0),
 egg_production: Number(manualForm.egg_production || 0),
 }

 const result: IngestResult = await api.data.manualEntry({
 dataset: manualForm.dataset,
 livestock: manualForm.livestock,
 record_type: manualType,
 data,
 })
 setStatus(` 人工录入已写入：${result.saved_file}；${result.note || ''}`)
 if (result.auto_analysis) setAgentAnalysis(result.auto_analysis)
 await refreshSources()
 } catch (e: any) {
 setStatus(' 人工录入失败: ' + e.message)
 }
 }

 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> 数据管理</h2>
 <div className="subtitle">上传时先筛选格式，系统再自动识别字段并转换为标准 CSV</div>
 </div>
 </div>

 {status && (
 <div className={`status-msg ${status.includes('') ? 'error' : 'success'}`}>
 {status}
 </div>
 )}

 {/* ── Agent 自动分析报告 ── */}
 {agentAnalysis && agentAnalysis.status === 'analyzed' && (
 <div className="card"style={{ borderColor: '#1a6b5b', background: 'linear-gradient(135deg, #f0faf6 0%, #e6f4f1 100%)' }}>
 <div className="card-header"style={{ borderBottom: '1px solid #c5ddd5' }}>
 <h3 style={{ marginBottom: 0, color: '#1a6b5b' }}>
 Agent 自动分析报告
 <span style={{ fontSize: 13, fontWeight: 400, marginLeft: 12, color: '#6b8a7a' }}>
 上传后自动分析 · 环境评估与行动建议
 </span>
 </h3>
 <span className={`badge ${
 agentAnalysis.risk_profile === 'high_risk' ? 'badge-danger' :
 agentAnalysis.risk_profile === 'attention' ? 'badge-warning' : 'badge-success'
 }`}>
 {agentAnalysis.risk_profile === 'high_risk' ? ' 高风险' :
 agentAnalysis.risk_profile === 'attention' ? ' 需关注' : ' 正常'}
 </span>
 </div>

 <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16, marginBottom: 20 }}>
 <div style={metricCardStyle}>
 <div style={metricLabelStyle}>畜种</div>
 <div style={metricValueStyle}>
 {agentAnalysis.livestock === 'pig' ? ' 生猪' : ' 家禽'}
 </div>
 </div>
 <div style={metricCardStyle}>
 <div style={metricLabelStyle}>季节</div>
 <div style={metricValueStyle}>
 {agentAnalysis.season === 'winter' ? ' 冬季' :
 agentAnalysis.season === 'summer' ? ' 夏季' :
 agentAnalysis.season === 'spring' ? ' 春季' :
 agentAnalysis.season === 'autumn' ? ' 秋季' : '—'}
 </div>
 </div>
 <div style={metricCardStyle}>
 <div style={metricLabelStyle}>温度均值</div>
 <div style={metricValueStyle}>{agentAnalysis.environment?.temp_avg?.toFixed(1) ?? '—'}°C</div>
 </div>
 <div style={metricCardStyle}>
 <div style={metricLabelStyle}>湿度均值</div>
 <div style={metricValueStyle}>{agentAnalysis.environment?.humidity_avg?.toFixed(1) ?? '—'}%</div>
 </div>
 <div style={metricCardStyle}>
 <div style={metricLabelStyle}>氨气均值</div>
 <div style={{ ...metricValueStyle, color: (agentAnalysis.environment?.ammonia_avg ?? 0) > 25 ? '#dc3545' : (agentAnalysis.environment?.ammonia_avg ?? 0) > 15 ? '#e67e22' : '#1a6b5b' }}>
 {agentAnalysis.environment?.ammonia_avg?.toFixed(1) ?? '—'} ppm
 </div>
 </div>
 <div style={metricCardStyle}>
 <div style={metricLabelStyle}>氨气趋势</div>
 <div style={metricValueStyle}>
 {agentAnalysis.environment?.ammonia_trend === 'rising' ? ' 上升' :
 agentAnalysis.environment?.ammonia_trend === 'falling' ? ' 下降' : ' 平稳'}
 </div>
 </div>
 </div>

 {agentAnalysis.drift && (
 <div style={{ padding: '12px 16px', borderRadius: 10, background: '#fff', marginBottom: 12, border: '1px solid #dde5e1' }}>
 <div style={{ fontWeight: 600, color: '#3d5248', marginBottom: 6 }}>
 场景漂移检测：
 <span style={{ color: agentAnalysis.drift.status === 'auto_evolved' ? '#e67e22' : agentAnalysis.drift.status === 'drift_detected' ? '#dc3545' : '#1a6b5b', marginLeft: 8 }}>
 {agentAnalysis.drift.status === 'auto_evolved' ? ' 自动进化完成' :
 agentAnalysis.drift.status === 'drift_detected' ? ' 检测到漂移' :
 agentAnalysis.drift.status === 'stable' ? ' 稳定无漂移' :
 agentAnalysis.drift.status === 'no_baseline' ? ' 首次分析' : agentAnalysis.drift.summary}
 </span>
 </div>
 {agentAnalysis.drift.status === 'auto_evolved' && (
 <div style={{ marginTop: 8, padding: '8px 12px', borderRadius: 8, background: '#fef9f0', fontSize: 13 }}>
 <div style={{ color: '#e67e22', fontWeight: 600, marginBottom: 4 }}>
 进化详情 (v{agentAnalysis.drift.version})
 </div>
 <div style={{ color: '#6b5a3a' }}>
 {agentAnalysis.drift.old_workflow || '无'} → <strong>{agentAnalysis.drift.new_workflow || '新模板'}</strong>
 </div>
 {agentAnalysis.drift.message && (
 <div style={{ color: '#8a7a5a', marginTop: 4 }}>{agentAnalysis.drift.message}</div>
 )}
 </div>
 )}
 {agentAnalysis.drift.opt_id && agentAnalysis.drift.status !== 'auto_evolved' && (
 <div style={{ fontSize: 13, color: '#6b8a7a' }}>
 优化提案: {agentAnalysis.drift.opt_id} → 去 <a href="/workbench"style={{ color: '#1a6b5b' }}> Agent进化</a> 审批
 </div>
 )}
 </div>
 )}

 {agentAnalysis.advice && (
 <div style={{ padding: '14px 18px', borderRadius: 10, background: '#fff' }}>
 <div style={{
 fontWeight: 600, fontSize: 15, marginBottom: 10, color: '#1a6b5b',
 display: 'flex', alignItems: 'center', gap: 8,
 }}>
 行动建议
 <span className={`badge ${
 agentAnalysis.advice.level === 'critical' ? 'badge-danger' :
 agentAnalysis.advice.level === 'warning' ? 'badge-warning' : 'badge-success'
 }`}>
 {agentAnalysis.advice.level === 'critical' ? '紧急' :
 agentAnalysis.advice.level === 'warning' ? '建议' : '正常'}
 </span>
 </div>
 <ul style={{ margin: 0, paddingLeft: 20 }}>
 {agentAnalysis.advice.recommendations.map((rec, i) => (
 <li key={i} style={{ marginBottom: 6, fontSize: 14, color: '#4a6355' }}>{rec}</li>
 ))}
 </ul>
 </div>
 )}
 </div>
 )}

    {/* ── 一键执行 + 查看报告 ── */}
    {agentAnalysis?.match?.workflow_id && (
      <div style={{ display: 'flex', gap: 12, marginTop: 16, flexWrap: 'wrap', alignItems: 'center' }}>
        <button
          className="btn btn-primary"
          onClick={handleRunWorkflow}
          disabled={wfRunning}
          style={{
            background: wfRunning ? '#94a3b8' : 'linear-gradient(135deg, #1a6b5b, #2d8a76)',
            border: 'none', padding: '10px 24px', borderRadius: 10, fontWeight: 700, fontSize: 14,
          }}
        >
          {wfRunning ? '⏳ 执行中...' : '⚡ 一键执行匹配工作流'}
        </button>
        <a
          href="/data-center"
          style={{
            padding: '10px 20px', borderRadius: 10, border: '1.5px solid #c5ddd5',
            background: '#fff', color: '#1a6b5b', fontWeight: 600, fontSize: 14,
            textDecoration: 'none', transition: 'all .2s',
          }}
        >
           查看报告和历史
        </a>
        <span style={{ fontSize: 12, color: '#6b8a7a' }}>
          匹配工作流: <code>{agentAnalysis?.match?.workflow_id}</code>
          {(agentAnalysis?.match?.score ?? 0) > 0 && ` (相似度 ${((agentAnalysis?.match?.score ?? 0) * 100).toFixed(0)}%)`}
        </span>
      </div>
    )}

    {/* 执行结果 */}
    {wfResult && (
      <div style={{
        marginTop: 12, padding: '14px 18px', borderRadius: 10,
        background: wfResult.success ? '#f0fdf4' : '#fef2f2',
        border: `1px solid ${wfResult.success ? '#86efac' : '#fca5a5'}`,
      }}>
        <div style={{ fontWeight: 600, fontSize: 14, color: wfResult.success ? '#065f46' : '#991b1b', marginBottom: 6 }}>
          {wfResult.success ? '✅ 工作流执行成功' : '⚠️ 执行完成（有异常）'}
        </div>
        <div style={{ fontSize: 13, color: '#4a6355', lineHeight: 1.8 }}>
          {wfResult.total_tasks !== undefined && <div>生成任务: <strong>{wfResult.total_tasks}</strong> 个</div>}
          {wfResult.closed !== undefined && <div>已闭环: <strong>{wfResult.closed}</strong> 个</div>}
          {wfResult.close_rate !== undefined && <div>闭环率: <strong>{wfResult.close_rate}%</strong></div>}
          {wfResult.message && <div style={{ marginTop: 4 }}>{wfResult.message}</div>}
        </div>
      </div>
    )}
    {wfError && (
      <div style={{
        marginTop: 12, padding: '10px 14px', borderRadius: 10,
        background: '#fef2f2', border: '1px solid #fca5a5', fontSize: 13, color: '#991b1b',
      }}>
        ❌ 执行失败: {wfError}
      </div>
    )}

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 智能上传</h3>
 <span className="badge badge-ghost">支持自动转换</span>
 </div>

 <div className="flex-row mb-16"style={{ gap: 16, alignItems: 'flex-end', flexWrap: 'wrap' }}>
 <div className="form-group"style={{ minWidth: 150, marginBottom: 0 }}>
 <label>畜种</label>
 <select value={livestock} onChange={e => setLivestock(e.target.value)}>
 <option value="pig"> 生猪</option>
 <option value="poultry"> 家禽</option>
 </select>
 </div>
 <div className="form-group"style={{ minWidth: 200, marginBottom: 0 }}>
 <label>目标数据集</label>
 <select value={dataset} onChange={e => setDataset(e.target.value)}>
 <option value="uploads">uploads（通用）</option>
 <option value="demo_farm">demo_farm（生猪）</option>
 <option value="demo_poultry">demo_poultry（家禽）</option>
 </select>
 </div>
 <div className="form-group"style={{ minWidth: 240, marginBottom: 0 }}>
 <label>先筛选要上传的格式</label>
 <select value={uploadMode} onChange={e => setUploadMode(e.target.value)}>
 {FORMAT_OPTIONS.map(item => (
 <option key={item.id} value={item.id}>{item.label}</option>
 ))}
 </select>
 <div style={{ fontSize: 12, color: '#6b8a7a', marginTop: 6 }}>{currentFormat.desc}</div>
 </div>
 </div>

 <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 18 }}>
 {FORMAT_OPTIONS.map(item => (
 <button
 key={item.id}
 className="btn btn-sm"
 onClick={() => setUploadMode(item.id)}
 style={{
 background: uploadMode === item.id ? '#e6f4f1' : '#fff',
 color: uploadMode === item.id ? '#1a6b5b' : '#3d5248',
 border: `1px solid ${uploadMode === item.id ? '#1a6b5b' : '#dde5e1'}`,
 }}
 >
 {item.label}
 </button>
 ))}
 </div>

 <div
 onDragOver={e => { e.preventDefault(); setDragOver(true) }}
 onDragLeave={() => setDragOver(false)}
 onDrop={handleDrop}
 className={dragOver ? 'dropzone dragover' : 'dropzone'}
 >
 {uploading ? (
 <div>
 <div style={{ fontSize: 28, marginBottom: 10 }}>⏳</div>
 <div style={{ fontSize: 15, fontWeight: 600, color: '#1a6b5b' }}>{uploadProgress}</div>
 <div style={{ fontSize: 13, color: '#6b8a7a', marginTop: 6 }}>自动识别字段并转换成系统标准格式...</div>
 <div className="progress-bar"style={{ width: 220, margin: '16px auto 0' }}>
 <div className="progress-bar-fill"style={{ width: '70%', background: '#1a6b5b', animation: 'pulse 1.5s infinite' }} />
 </div>
 </div>
 ) : (
 <label style={{ cursor: 'pointer', display: 'block' }}>
 <div style={{ fontSize: 36, marginBottom: 10 }}></div>
 <div style={{ fontSize: 15, fontWeight: 600, color: '#1a6b5b' }}>
 拖拽 {currentFormat.label === '智能识别' ? '表格文件' : currentFormat.label + ' 文件'} 到此处
 </div>
 <div style={{ fontSize: 13, color: '#6b8a7a', marginTop: 6 }}>
 支持 CSV / TSV / TXT / JSON / XLSX，系统会自动转标准 CSV
 </div>
 <input type="file"accept={currentFormat.accept} onChange={handleFileSelect} hidden />
 </label>
 )}
 </div>

 <div style={{ marginTop: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, color: '#3d5248', cursor: 'pointer' }}>
          <input type="checkbox" checked={autoAnalyze} onChange={e => setAutoAnalyze(e.target.checked)} />
           上传后自动场景分析
        </label>
        <span style={{ fontSize: 11, color: '#6b8a7a' }}>提取指纹 → 匹配工作流 → 执行分析</span>
      </div>

      <div style={{ marginTop: 16, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
 <div style={hintCardStyle}>
 <strong style={{ color: '#1a6b5b' }}>1. 先选格式</strong>
 <div style={hintTextStyle}>文件选择框会优先筛选你要上传的格式，减少误选。</div>
 </div>
 <div style={hintCardStyle}>
 <strong style={{ color: '#1a6b5b' }}>2. 自动提取字段</strong>
 <div style={hintTextStyle}>支持常见英文列名、中文列名和简写字段自动映射。</div>
 </div>
 <div style={hintCardStyle}>
 <strong style={{ color: '#1a6b5b' }}>3. 自动转标准 CSV</strong>
 <div style={hintTextStyle}>上传后会统一保存成系统可直接处理的标准 CSV 文件。</div>
 </div>
 </div>

 {selectedLocalFile && (
 <div style={{ marginTop: 16, padding: '10px 14px', borderRadius: 10, background: '#f5f7f6', color: '#3d5248', fontSize: 13 }}>
 当前选择：<strong>{selectedLocalFile.name}</strong>（{Math.max(1, Math.round(selectedLocalFile.size / 1024))} KB）
 </div>
 )}

 <div style={{ marginTop: 20, display: 'flex', gap: 12, flexWrap: 'wrap' }}>
 <div style={sampleCardStyle}>
 <strong style={{ color: '#1a6b5b' }}>环境数据标准列</strong><br />
 date, farm_id, barn_id, temp_out_c, rh_out_pct, wind_out_m_s, rain_mm, temp_in_c, rh_in_pct, ammonia_ppm, heat_index_proxy, co2_ppm, light_hours
 </div>
 <div style={sampleCardStyle}>
 <strong style={{ color: '#1a6b5b' }}>饲喂数据标准列</strong><br />
 date, farm_id, barn_id, feed_kg, water_l, mortality_count, egg_production, avg_egg_weight_g, feed_conversion_g_per_egg
 </div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 传感器推送</h3>
 <span className="badge badge-info">现已开放 API</span>
 </div>
 <div className="grid2">
 <div className="form-group">
 <label>目标数据集</label>
 <select value={sensorForm.dataset} onChange={e => setSensorForm(prev => ({ ...prev, dataset: e.target.value }))}>
 <option value="uploads">uploads</option>
 <option value="demo_farm">demo_farm</option>
 <option value="demo_poultry">demo_poultry</option>
 </select>
 </div>
 <div className="form-group">
 <label>畜种</label>
 <select value={sensorForm.livestock} onChange={e => setSensorForm(prev => ({ ...prev, livestock: e.target.value }))}>
 <option value="pig">生猪</option>
 <option value="poultry">家禽</option>
 </select>
 </div>
 <div className="form-group">
 <label>日期</label>
 <input value={sensorForm.date} onChange={e => setSensorForm(prev => ({ ...prev, date: e.target.value }))} placeholder="2026-05-23"/>
 </div>
 <div className="form-group">
 <label>农场</label>
 <input value={sensorForm.farm_id} onChange={e => setSensorForm(prev => ({ ...prev, farm_id: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>圈舍</label>
 <input value={sensorForm.barn_id} onChange={e => setSensorForm(prev => ({ ...prev, barn_id: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>温度</label>
 <input value={sensorForm.temp_in_c} onChange={e => setSensorForm(prev => ({ ...prev, temp_in_c: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>湿度</label>
 <input value={sensorForm.rh_in_pct} onChange={e => setSensorForm(prev => ({ ...prev, rh_in_pct: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>氨气</label>
 <input value={sensorForm.ammonia_ppm} onChange={e => setSensorForm(prev => ({ ...prev, ammonia_ppm: e.target.value }))} />
 </div>
 </div>
 <button className="btn btn-primary"onClick={handleSensorPush}>推送传感器数据</button>
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 人工录入</h3>
 <span className="badge badge-info">现已开放 API</span>
 </div>
 <div className="flex-row mb-16">
 <div className="form-group"style={{ minWidth: 160, marginBottom: 0 }}>
 <label>录入类型</label>
 <select value={manualType} onChange={e => setManualType(e.target.value as 'environment' | 'feeding')}>
 <option value="environment">环境数据</option>
 <option value="feeding">饲喂数据</option>
 </select>
 </div>
 <div className="form-group"style={{ minWidth: 160, marginBottom: 0 }}>
 <label>目标数据集</label>
 <select value={manualForm.dataset} onChange={e => setManualForm(prev => ({ ...prev, dataset: e.target.value }))}>
 <option value="uploads">uploads</option>
 <option value="demo_farm">demo_farm</option>
 <option value="demo_poultry">demo_poultry</option>
 </select>
 </div>
 <div className="form-group"style={{ minWidth: 160, marginBottom: 0 }}>
 <label>畜种</label>
 <select value={manualForm.livestock} onChange={e => setManualForm(prev => ({ ...prev, livestock: e.target.value }))}>
 <option value="pig">生猪</option>
 <option value="poultry">家禽</option>
 </select>
 </div>
 </div>
 <div className="grid2">
 <div className="form-group">
 <label>日期</label>
 <input value={manualForm.date} onChange={e => setManualForm(prev => ({ ...prev, date: e.target.value }))} placeholder="2026-05-23"/>
 </div>
 <div className="form-group">
 <label>农场</label>
 <input value={manualForm.farm_id} onChange={e => setManualForm(prev => ({ ...prev, farm_id: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>圈舍</label>
 <input value={manualForm.barn_id} onChange={e => setManualForm(prev => ({ ...prev, barn_id: e.target.value }))} />
 </div>
 {manualType === 'environment' ? (
 <>
 <div className="form-group">
 <label>温度</label>
 <input value={manualForm.temp_in_c} onChange={e => setManualForm(prev => ({ ...prev, temp_in_c: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>湿度</label>
 <input value={manualForm.rh_in_pct} onChange={e => setManualForm(prev => ({ ...prev, rh_in_pct: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>氨气</label>
 <input value={manualForm.ammonia_ppm} onChange={e => setManualForm(prev => ({ ...prev, ammonia_ppm: e.target.value }))} />
 </div>
 </>
 ) : (
 <>
 <div className="form-group">
 <label>饲料量</label>
 <input value={manualForm.feed_kg} onChange={e => setManualForm(prev => ({ ...prev, feed_kg: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>饮水量</label>
 <input value={manualForm.water_l} onChange={e => setManualForm(prev => ({ ...prev, water_l: e.target.value }))} />
 </div>
 <div className="form-group">
 <label>死亡数</label>
 <input value={manualForm.mortality_count} onChange={e => setManualForm(prev => ({ ...prev, mortality_count: e.target.value }))} />
 </div>
 </>
 )}
 </div>
 <button className="btn btn-primary"onClick={handleManualEntry}>提交人工录入</button>
 </div>
 </div>

 <div className="grid2">
 <div>
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 数据目录</h3>
 <span className="badge badge-ghost">{filteredSources.length} 个结果</span>
 </div>

 <div style={{ display: 'flex', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
 <input
 value={searchText}
 onChange={e => setSearchText(e.target.value)}
 placeholder="搜索数据集或文件名"
 style={{ flex: 1, minWidth: 180 }}
 />
 <select value={sourceFilter} onChange={e => setSourceFilter(e.target.value)} style={{ minWidth: 120 }}>
 {FILE_FILTERS.map(item => (
 <option key={item.id} value={item.id}>{item.label}</option>
 ))}
 </select>
 </div>

 {filteredSources.length === 0 && (
 <div style={{ color: '#6b8a7a', fontSize: 13 }}>当前筛选条件下没有文件。</div>
 )}

 {filteredSources.map(ds => (
 <div key={ds.name} style={{ marginBottom: 16, paddingBottom: 12, borderBottom: '1px solid #eaeeec' }}>
 <div style={{ fontWeight: 600, marginBottom: 8, fontSize: 14, color: '#1c2520' }}>
 {ds.name}
 <span style={{ color: '#6b8a7a', fontWeight: 400, fontSize: 12, marginLeft: 6 }}>({ds.files_list.length} 个文件)</span>
 </div>
 <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
 {ds.files_list.map((f: string) => (
 <button
 key={f}
 onClick={() => loadPreview(ds.name, f)}
 style={{
 padding: '5px 12px',
 borderRadius: 8,
 border: '1.5px solid #dde5e1',
 background: selectedDS === ds.name && selectedFile === f ? '#e6f4f1' : '#fff',
 color: selectedDS === ds.name && selectedFile === f ? '#1a6b5b' : '#3d5248',
 cursor: 'pointer',
 fontSize: 12,
 fontWeight: selectedDS === ds.name && selectedFile === f ? 600 : 500,
 transition: 'all .2s',
 boxShadow: selectedDS === ds.name && selectedFile === f ? '0 2px 6px rgba(26,107,91,.1)' : 'none',
 }}
 >
 {f}
 </button>
 ))}
 </div>
 </div>
 ))}
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 已脱敏数据</h3>
 <span className="badge badge-ghost">{desensitized.length} 个文件</span>
 </div>
 {desensitized.length === 0 && (
 <p style={{ color: '#6b8a7a', fontSize: 13, marginBottom: 16 }}>暂无脱敏数据，点击下方按钮生成</p>
 )}
 {desensitized.map((f: any) => (
 <div
 key={f.path}
 style={{
 padding: '8px 12px',
 fontSize: 13,
 borderBottom: '1px solid #eaeeec',
 background: '#f8faf9',
 borderRadius: 6,
 marginBottom: 6,
 display: 'flex',
 alignItems: 'center',
 gap: 8,
 }}
 >
 <span></span>
 <span style={{ flex: 1 }}>{f.path}</span>
 <span className="badge badge-ghost">{f.size_kb} KB</span>
 </div>
 ))}
 <button className="btn btn-secondary btn-sm mt-16"onClick={handleDesensitize}> 一键脱敏</button>
 </div>
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}> 数据预览</h3>
 {preview && <span className="badge badge-info">{preview.total_preview} 行</span>}
 </div>
 {!preview && (
 <div style={{ textAlign: 'center', padding: 48, color: '#6b8a7a' }}>
 <div style={{ fontSize: 32, marginBottom: 12 }}></div>
 <div>点击左侧文件名预览数据</div>
 </div>
 )}
 {preview && (
 <div style={{ overflow: 'auto', maxHeight: 520, borderRadius: 8, border: '1px solid #eaeeec' }}>
 <table>
 <thead>
 <tr>{preview.headers.map(h => <th key={h}>{h}</th>)}</tr>
 </thead>
 <tbody>
 {preview.rows.map((row, i) => (
 <tr key={i}>{preview.headers.map(h => <td key={h}>{row[h]}</td>)}</tr>
 ))}
 </tbody>
 </table>
 </div>
 )}
 </div>
 </div>
 </div>
 )
}

const hintCardStyle = {
 background: '#f7faf8',
 border: '1px solid #e4ebe7',
 borderRadius: 12,
 padding: '12px 14px',
}

const hintTextStyle = {
 fontSize: 12,
 color: '#6b8a7a',
 marginTop: 6,
}

const sampleCardStyle = {
 background: '#f5f7f6',
 padding: '12px 16px',
 borderRadius: 10,
 fontSize: 12,
 color: '#3d5248',
 flex: 1,
 minWidth: 220,
 border: '1px solid #eaeeec',
}

const metricCardStyle: React.CSSProperties = {
 background: '#fff',
 padding: '14px 16px',
 borderRadius: 10,
 border: '1px solid #dde5e1',
 textAlign: 'center',
}

const metricLabelStyle: React.CSSProperties = {
 fontSize: 12,
 color: '#6b8a7a',
 marginBottom: 6,
 fontWeight: 500,
}

const metricValueStyle: React.CSSProperties = {
 fontSize: 20,
 fontWeight: 700,
 color: '#1a6b5b',
 fontFamily: 'monospace',
}
