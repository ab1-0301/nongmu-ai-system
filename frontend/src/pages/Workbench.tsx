import { useState, useCallback, useEffect, useRef, lazy, Suspense } from 'react'
import { api } from '../api'

type UploadInfo = {
  filename: string
  record_type: string
  livestock: string
  rows: number
  fields: string[]
  uploaded_at: string
} | null

export default function Workbench() {
  const [tab, setTab] = useState<'data' | 'analyze'>('data')
  const [uploadInfo, setUploadInfo] = useState<UploadInfo>(null)
  const [firstVisit, setFirstVisit] = useState(true)

  useEffect(() => {
    const visited = localStorage.getItem('workbench_visited')
    if (visited) setFirstVisit(false)
  }, [])


  const handleUploadDone = useCallback((info: UploadInfo) => {
    setUploadInfo(info)
    setTab('analyze')
  }, [])
  const dismissGuide = () => {
    localStorage.setItem('workbench_visited', '1')
    setFirstVisit(false)
  }


  const tabs = [
    { key: 'data' as const, label: '数据源', desc: '上传原料', color: '#2874a6', bg: '#eaf6fa' },
    { key: 'analyze' as const, label: '分析 & 编排', desc: '场景分析 + 流程编辑', color: '#6b46c1', bg: '#f4eefb' },
  ]

  return (
    <div className="animate-fade-in">
      <div className="page-header">
        <div>
          <h2>工作台</h2>
          <div className="subtitle">上传数据 → 分析场景 → 匹配工作流 → 执行落地</div>
        </div>
      </div>

      {/* 首次访问引导 */}
      {firstVisit && (
        <div className="status-msg info" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>先上传数据，然后在右侧面板中一边分析场景指纹一边编排工作流。</span>
          <button onClick={dismissGuide} className="btn btn-sm btn-secondary" style={{ flexShrink: 0 }}>知道了</button>
        </div>
      )}

      {/* 层级指示器 */}
      <div className="level-indicator">
        {tabs.map(({ key, label, color, bg }, i) => (
          <span key={key} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span className="level-dot active" style={{
              background: color,
              opacity: tab === key || tabs.findIndex(t => t.key === tab) > i ? 1 : .3,
            }} />
            <span className="level-label" style={{
              background: tab === key ? color : bg,
              color: tab === key ? '#fff' : color,
              opacity: tab === key || tabs.findIndex(t => t.key === tab) > i ? 1 : .4,
            }}>{{ data: '数据', analyze: '分析 & 编排' }[key]}</span>
            <span style={{ fontWeight: 700, fontSize: 14, color: tab === key ? color : '#b0bdb5' }}>{label}</span>
            {i < 1 && <span className="level-arrow active" style={{ color: tabs.findIndex(t => t.key === tab) > i ? color : '#b0bdb5' }}>&rarr;</span>}
          </span>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 11, color: '#6b8a7a' }}>
          {tab === 'data' ? '上传数据，为分析提供原料' : 'AI 分析 + 流程编排，一站式完成'}
        </span>
      </div>

      {/* Tab 切换按钮 */}
      <div style={{ display: 'flex', gap: 0, marginBottom: 20, borderBottom: '2px solid #dde5e1' }}>
        {tabs.map(({ key, label, desc, color }) => (
          <button key={key} onClick={() => setTab(key)}
            style={{
              flex: 1, padding: '12px 20px', fontSize: 14, fontWeight: 600,
              border: 'none', background: tab === key ? 'linear-gradient(180deg, #f7faf8 0%, #fff 100%)' : 'transparent',
              cursor: 'pointer', color: tab === key ? color : '#6b8a7a',
              borderBottom: tab === key ? `3px solid ${color}` : '3px solid transparent',
              transition: 'all .2s',
              display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 2,
            }}>
            <span>{label}</span>
            <span style={{ fontSize: 10, color: tab === key ? color : '#b0bdb5', fontWeight: 400 }}>{desc}</span>
          </button>
        ))}
      </div>

      {/* 内容 */}
      <Suspense fallback={<Loading />}>
        {tab === 'data' && <DataSlot onUploadDone={handleUploadDone} />}
        {tab === 'analyze' && <AnalyzeFlowPanel uploadInfo={uploadInfo} />}
      </Suspense>
    </div>
  )
}

const Loading = () => <div className="card" style={{ textAlign: 'center', padding: 48, color: '#6b8a7a' }}>加载中...</div>


// 底层：数据源
const DataManagerLazy = lazy(() => import('./DataManager'))
function DataSlot({ onUploadDone }: { onUploadDone: (info: UploadInfo) => void }) {

  return (
    <div>
      <div className="status-msg info" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span>数据源: 上传原始数据，系统自动识别字段并转换为标准 CSV。</span>
        <button className="btn btn-sm btn-primary" onClick={() => onUploadDone(null)}>
          上传完成，去分析 \去分析 &amp; 编排 &rarr; 编排 →
        </button>
      </div>
      <Suspense fallback={<Loading />}><DataManagerLazy onUploadDone={onUploadDone} /></Suspense>

    </div>
  )
}

// 分析 & 编排（合并面板）
const AgentCenterLazy = lazy(() => import('./AgentCenter'))
const WorkflowEditorLazy = lazy(() => import('./WorkflowEditor'))

type FileItem = { path: string; name: string; record_type: string }

function AnalyzeFlowPanel({ uploadInfo }: { uploadInfo: UploadInfo }) {
  const [dataset, setDataset] = useState('pig')
  const [analyzing, setAnalyzing] = useState(false)
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState('')
  const [uploadFiles, setUploadFiles] = useState<FileItem[]>([])
  const [selectedFile, setSelectedFile] = useState("")
  const [workflowId, setWorkflowId] = useState("")
  const [loadingFiles, setLoadingFiles] = useState(true)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (uploadInfo?.livestock) {
      setDataset(uploadInfo.livestock === 'pig' ? 'pig' : 'poultry')
    }
  }, [uploadInfo])

  // 加载上传文件历史列表
  const loadFiles = useCallback(() => {
    setLoadingFiles(true)
    api.data.sources().then((srcs: any) => {
      const files: FileItem[] = []
      for (const ds of srcs || []) {
        for (const f of ds.files_list || []) {
          const fullPath = `data/${ds.name}/${f}`
          const recordType = f.toLowerCase().includes('feeding') ? 'feeding' : 'environment'
          files.push({ path: fullPath, name: f, record_type: recordType })
        }
      }
      // 按文件名倒序（最新的在前）
      files.sort((a, b) => b.name.localeCompare(a.name))
      setUploadFiles(files)
      if (files.length > 0 && !selectedFile) {
        setSelectedFile(files[0].path)
        // 自动推断畜种
        const fname = files[0].name.toLowerCase()
        if (fname.includes("poultry") || fname.includes("家禽") || fname.includes("鸡") || fname.includes("鸭")) {
          setDataset("poultry")
        } else {
          setDataset("pig")
        }
      }
    }).catch(() => {}).finally(() => setLoadingFiles(false))
  }, [selectedFile])

  useEffect(() => {
    loadFiles()
  }, [])

  // 监听 AgentCenter 的加载事件
  useEffect(() => {
    const h = (e: Event) => {
      const d = (e as CustomEvent).detail
      if (d?.workflowId) loadWorkflowIntoEditor(d.workflowId, d.workflowName || d.workflowId)
    }
    window.addEventListener('agent-load-to-editor', h)
    return () => window.removeEventListener('agent-load-to-editor', h)
  }, [])

  const loadWorkflowIntoEditor = (wfId: string, wfName: string) => {
    setWorkflowId(wfId)
    setReloadKey(k => k + 1)
    import('../api').then(({ api }) => {
      api.workflows.get(wfId)
        .then(t => window.dispatchEvent(new CustomEvent('workbench-load-wf', { detail: { template: t, name: wfName } })))
        .catch(() => {})
    })
  }

  const handleAnalyze = async () => {
    setAnalyzing(true)
    setResult(null)
    setError('')
    try {
      const filePath = selectedFile || undefined
      const res = await api.agents.analyze(dataset, filePath)
      setResult(res)
      if (!res.success) {
        setError(res.message || '分析失败')
      } else if (res.match?.workflow_id) {
        loadWorkflowIntoEditor(res.match.workflow_id, res.match.workflow_name || res.match.workflow_id)
      }
    } catch (e: any) {
      setError(e.message || '请求失败')
    } finally {
      setAnalyzing(false)
    }
  }

  return (
    <div style={{ display: 'flex', gap: 16, minHeight: 'calc(100vh - 220px)' }}>
      {/* 左侧面板：场景分析 */}
      <div style={{ width: 420, flexShrink: 0, overflowY: 'auto', maxHeight: 'calc(100vh - 180px)' }}>
        
        {/* 数据来源提示 */}
        {uploadInfo && (
          <div style={{
            background: '#f0fdf4', border: '1px solid #86efac', borderRadius: 10,
            padding: '10px 16px', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 12,
          }}>
            <span style={{ fontSize: 20 }}>✅</span>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: '#065f46' }}>
                已加载上传数据：{uploadInfo.filename}
              </div>
              <div style={{ fontSize: 11, color: '#6b8a7a' }}>
                {uploadInfo.rows} 行 · {uploadInfo.record_type === 'feeding' ? '🍽️ 饲喂记录' : '🌡️ 环境数据'}
              </div>
            </div>
            <span style={{ padding: '3px 8px', background: '#059669', color: '#fff', borderRadius: 6, fontSize: 11, fontWeight: 600 }}>
              {uploadInfo.livestock === 'poultry' ? '🐔 家禽' : '🐷 生猪'}
            </span>
          </div>
        )}

        {/* 分析控制区 */}
        <div style={{
          background: 'linear-gradient(135deg, #f5f3ff 0%, #ede9fe 100%)',
          border: '1px solid #c4b5fd', borderRadius: 12, padding: 16, marginBottom: 12,
        }}>
          <div>
            <div style={{ fontWeight: 600, fontSize: 14, color: '#5b21b6', marginBottom: 2 }}>🔍 场景分析</div>
            <div style={{ fontSize: 11, color: '#7c3aed', marginBottom: 10 }}>
              提取场景指纹 → 匹配工作流 → 执行分析
            </div>
          </div>

          {/* 数据源选择 */}
          <div style={{ marginBottom: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <label style={{ fontSize: 11, color: '#5b21b6', fontWeight: 600 }}>📁 选择数据源</label>
              <button
                onClick={loadFiles}
                disabled={loadingFiles}
                style={{
                  padding: '2px 8px', fontSize: 10, borderRadius: 4, border: '1px solid #c4b5fd',
                  background: loadingFiles ? '#e9d5ff' : '#fff', color: '#7c3aed', 
                  cursor: loadingFiles ? 'not-allowed' : 'pointer', fontWeight: 600,
                }}
              >
                {loadingFiles ? '⏳ 加载中' : '🔄 刷新'}
              </button>
            </div>
            {loadingFiles ? (
              <div style={{ fontSize: 12, color: '#7c3aed', padding: '12px', background: '#f5f3ff', borderRadius: 6, textAlign: 'center' }}>
                ⏳ 加载数据源列表...
              </div>
            ) : uploadFiles.length > 0 ? (
              <div style={{ maxHeight: 200, overflowY: 'auto', border: '2px solid #7c3aed', borderRadius: 8, background: '#fff' }}>
                {uploadFiles.map(f => (
                  <div
                    key={f.path}
                    onClick={() => {
                      setSelectedFile(f.path)
                      // 自动推断畜种
                      const fname = f.name.toLowerCase()
                      if (fname.includes('poultry') || fname.includes('家禽') || fname.includes('鸡') || fname.includes('鸭')) {
                        setDataset('poultry')
                      } else {
                        setDataset('pig')
                      }
                    }}
                    style={{
                      padding: '10px 12px', cursor: 'pointer',
                      background: selectedFile === f.path ? '#f5f3ff' : 'transparent',
                      borderBottom: '1px solid #e9d5ff',
                      display: 'flex', alignItems: 'center', gap: 10,
                      transition: 'background .15s',
                    }}
                    onMouseEnter={e => { if (selectedFile !== f.path) e.currentTarget.style.background = '#faf5ff' }}
                    onMouseLeave={e => { if (selectedFile !== f.path) e.currentTarget.style.background = 'transparent' }}
                  >
                    <input
                      type="radio"
                      checked={selectedFile === f.path}
                      onChange={() => {}}
                      style={{ flexShrink: 0, cursor: 'pointer' }}
                    />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ 
                        fontSize: 12, 
                        fontWeight: selectedFile === f.path ? 600 : 400, 
                        color: '#3730a3', 
                        overflow: 'hidden', 
                        textOverflow: 'ellipsis', 
                        whiteSpace: 'nowrap' 
                      }}>
                        {f.name}
                      </div>
                      <div style={{ fontSize: 10, color: '#7c3aed', marginTop: 2 }}>
                        {f.record_type === 'feeding' ? '🍽️ 饲喂记录' : '🌡️ 环境数据'}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ fontSize: 12, color: '#dc2626', padding: '10px', background: '#fef2f2', borderRadius: 6, border: '1px solid #fecaca' }}>
                ⚠️ 暂无数据文件，请先上传
              </div>
            )}
          </div>

          {/* 畜种选择：按钮组 */}
          <div style={{ marginBottom: 12 }}>
            <label style={{ fontSize: 11, color: '#5b21b6', fontWeight: 600, display: 'block', marginBottom: 6 }}>🐾 畜种</label>
            <div style={{ display: 'flex', gap: 8 }}>
              {[
                { value: 'pig', label: '🐷 生猪', color: '#c2410c', bg: '#fed7aa' },
                { value: 'poultry', label: '🐔 家禽', color: '#ea580c', bg: '#fef3c7' },
              ].map(({ value, label, color, bg }) => (
                <button
                  key={value}
                  onClick={() => setDataset(value)}
                  style={{
                    flex: 1, padding: '10px', fontSize: 13, fontWeight: 600, borderRadius: 8,
                    border: dataset === value ? `2px solid ${color}` : '2px solid #e9d5ff',
                    background: dataset === value ? color : '#fff',
                    color: dataset === value ? '#fff' : color,
                    cursor: 'pointer', transition: 'all .2s',
                    boxShadow: dataset === value ? '0 2px 4px rgba(0,0,0,.1)' : 'none',
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <button
            className="btn btn-primary"
            onClick={handleAnalyze}
            disabled={analyzing || uploadFiles.length === 0}
            style={{
              width: '100%', 
              background: analyzing || uploadFiles.length === 0 ? '#94a3b8' : 'linear-gradient(135deg, #7c3aed, #8b5cf6)',
              border: 'none', padding: '12px 0', borderRadius: 8, fontWeight: 600, 
              cursor: analyzing || uploadFiles.length === 0 ? 'not-allowed' : 'pointer',
              fontSize: 14,
            }}
          >
            {analyzing ? '⏳ 分析中...' : '🚀 开始分析'}
          </button>
        </div>

        {/* 分析结果 */}
        {result && result.success && (
          <div style={{
            background: '#fff', borderRadius: 10, padding: 12, marginBottom: 12,
            boxShadow: '0 1px 3px rgba(0,0,0,.06)', borderLeft: '4px solid #38a169',
          }}>
            <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 8, color: '#1a6b5b' }}>✅ 分析结果</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              <MiniMetric label="畜种" value={result.extract?.livestock || '-'} />
              <MiniMetric label="季节" value={result.extract?.season || '-'} />
              <MiniMetric label="氨气均值" value={(result.extract?.ammonia_avg ?? '-') + ' ppm'} 
                color={result.extract?.ammonia_avg > 25 ? '#dc2626' : result.extract?.ammonia_avg > 15 ? '#e67e22' : undefined} />
              <MiniMetric label="风险等级" value={result.extract?.risk_profile || '-'} 
                color={result.extract?.risk_profile === 'high_risk' ? '#dc2626' : result.extract?.risk_profile === 'attention' ? '#e67e22' : '#38a169'} />
            </div>
            <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid #f0f0f0', fontSize: 12, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              <div>匹配: <strong style={{ color: '#6b46c1' }}>{result.match?.match_type === 'exact' ? '✅ 精确' : '🔍 邻近'}</strong></div>
              <div>闭环率: <strong>{result.run?.close_rate ?? 0}%</strong></div>
              <div style={{ gridColumn: '1 / -1' }}>
                工作流: <code style={{ fontSize: 10, background: '#f5f3ff', padding: '1px 4px', borderRadius: 3 }}>{result.match?.workflow_id || '-'}</code>
              </div>
            </div>
          </div>
        )}

        {error && (
          <div style={{ background: '#fef2f2', border: '1px solid #fca5a5', borderRadius: 8, padding: 10, marginBottom: 12, fontSize: 12, color: '#991b1b' }}>
            ⚠️ {error}
          </div>
        )}

        {/* Meta-Agent AgentCenter */}
        <details style={{ background: '#f7faf8', borderRadius: 10, padding: 12 }}>
          <summary style={{ cursor: 'pointer', fontSize: 13, fontWeight: 600, color: '#5b21b6' }}>
            ⚙️ 高级进化: 场景库 & 进化历史
          </summary>
          <div style={{ marginTop: 8 }}>
            <Suspense fallback={<Loading />}><AgentCenterLazy /></Suspense>
          </div>
        </details>
      </div>

      {/* 右侧面板：流程编辑器 */}
      <div style={{
        flex: 1, minWidth: 0, background: '#fff', borderRadius: 12,
        boxShadow: '0 1px 3px rgba(0,0,0,.06)', overflow: 'hidden',
        display: 'flex', flexDirection: 'column',
      }}>
        <div style={{
          padding: '10px 16px', borderBottom: '1px solid #e2e8f0',
          display: 'flex', alignItems: 'center', gap: 8, background: '#f7faf8',
        }}>
          <span style={{ fontSize: 14, fontWeight: 600, color: '#1a6b5b' }}>⚙️ 流程编辑器</span>
          {workflowId && (
            <span style={{ fontSize: 11, padding: '2px 8px', borderRadius: 4, background: '#e6f4f1', color: '#1a6b5b' }}>
              {workflowId}
            </span>
          )}
        </div>
        <div style={{ flex: 1, overflow: 'auto' }} key={reloadKey}>
          <Suspense fallback={<Loading />}><WorkflowEditorLazy /></Suspense>
        </div>
      </div>
    </div>
  )
}
function MiniMetric({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div style={{ background: '#f7fafc', borderRadius: 6, padding: '6px 8px' }}>
      <div style={{ fontSize: 10, color: '#718096' }}>{label}</div>
      <div style={{ fontSize: 13, fontWeight: 600, color: color || '#2d3748' }}>{value}</div>
    </div>
  )
}
