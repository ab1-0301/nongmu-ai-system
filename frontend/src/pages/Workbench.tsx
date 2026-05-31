import { useState, useCallback, useEffect, useRef, lazy, Suspense } from 'react'
import { api } from '../api'

type SharedWorkflow = { workflowId?: string; workflowName?: string } | null

export default function Workbench() {
  const [tab, setTab] = useState<'data' | 'evolution' | 'workflow'>('data')
  const [sharedWf, setSharedWf] = useState<SharedWorkflow>(null)
  const [firstVisit, setFirstVisit] = useState(true)

  useEffect(() => {
    const visited = localStorage.getItem('workbench_visited')
    if (visited) setFirstVisit(false)
  }, [])

  const dismissGuide = () => {
    localStorage.setItem('workbench_visited', '1')
    setFirstVisit(false)
  }

  const loadToEditor = useCallback((id: string, name: string) => {
    setSharedWf({ workflowId: id, workflowName: name })
    setTab('workflow')
  }, [])

  const clearShared = useCallback(() => setSharedWf(null), [])

  const tabs = [
    { key: 'data' as const, label: '数据源', desc: '底层: 上传原料', color: '#2874a6', bg: '#eaf6fa' },
    { key: 'evolution' as const, label: '场景进化', desc: '中层: 分析匹配', color: '#6b46c1', bg: '#f4eefb' },
    { key: 'workflow' as const, label: '流程设计', desc: '顶层: 执行落地', color: '#1a6b5b', bg: '#e6f4f1' },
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
          <span>工作台采用三层架构：先上传数据，再 AI 分析场景，最后编排工作流。建议从左到右依次操作。</span>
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
            }}>{{ data: '底层', evolution: '中层', workflow: '顶层' }[key]}</span>
            <span style={{ fontWeight: 700, fontSize: 14, color: tab === key ? color : '#b0bdb5' }}>{label}</span>
            {i < 2 && <span className="level-arrow active" style={{ color: tabs.findIndex(t => t.key === tab) > i ? color : '#b0bdb5' }}>&rarr;</span>}
          </span>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 11, color: '#6b8a7a' }}>
          {tab === 'data' ? '上传数据，为分析提供原料' : tab === 'evolution' ? 'AI 分析场景，匹配工作流' : '编排执行，让方案落地'}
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
        {tab === 'data' && <DataSlot onUploadDone={() => setTab('evolution')} />}
        {tab === 'evolution' && <EvoSlot onLoadToEditor={loadToEditor} />}
        {tab === 'workflow' && <FlowSlot sharedWf={sharedWf} onClear={clearShared} />}
      </Suspense>
    </div>
  )
}

const Loading = () => <div className="card" style={{ textAlign: 'center', padding: 48, color: '#6b8a7a' }}>加载中...</div>

// 底层：数据源（完整上传功能）
const DataManagerLazy = lazy(() => import('./DataManager'))
function DataSlot({ onUploadDone }: { onUploadDone: () => void }) {
  return (
    <div>
      <div className="status-msg info" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span>数据源: 上传原始数据，系统自动识别字段并转换为标准 CSV。</span>
        <button className="btn btn-sm btn-primary" onClick={onUploadDone}>
          上传完成，去场景分析 →
        </button>
      </div>
      <Suspense fallback={<Loading />}><DataManagerLazy /></Suspense>
    </div>
  )
}

// 中层：场景进化（集成一键分析）
const AgentCenterLazy = lazy(() => import('./AgentCenter'))
function EvoSlot({ onLoadToEditor }: { onLoadToEditor: (id: string, name: string) => void }) {
  const [dataset, setDataset] = useState('pig')
  const [analyzing, setAnalyzing] = useState(false)
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const h = (e: Event) => {
      const d = (e as CustomEvent).detail
      if (d?.workflowId) onLoadToEditor(d.workflowId, d.workflowName || d.workflowId)
    }
    window.addEventListener('agent-load-to-editor', h)
    return () => window.removeEventListener('agent-load-to-editor', h)
  }, [onLoadToEditor])

  const handleAnalyze = async () => {
    setAnalyzing(true)
    setResult(null)
    setError('')
    try {
      const res = await api.agents.analyze(dataset)
      setResult(res)
      if (!res.success) setError(res.message || '分析失败')
    } catch (e: any) {
      setError(e.message || '请求失败')
    } finally {
      setAnalyzing(false)
    }
  }

  return (
    <div>
      {/* 一键场景分析区域 */}
      <div style={{
        background: 'linear-gradient(135deg, #f5f3ff 0%, #ede9fe 100%)',
        border: '1px solid #c4b5fd',
        borderRadius: 12,
        padding: 20,
        marginBottom: 16,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap', marginBottom: 12 }}>
          <div>
            <div style={{ fontWeight: 600, fontSize: 14, color: '#5b21b6' }}>  一键场景分析</div>
            <div style={{ fontSize: 11, color: '#7c3aed' }}>提取场景指纹 → 匹配工作流 → 执行分析 → 生成报告</div>
          </div>
          <select
            value={dataset}
            onChange={e => setDataset(e.target.value)}
            style={{ padding: '6px 12px', borderRadius: 6, border: '1px solid #c4b5fd', fontSize: 13 }}
          >
            <option value="pig">生猪养殖</option>
            <option value="poultry">家禽养殖</option>
            <option value="pig_multi">多猪场</option>
          </select>
          <button
            className="btn btn-primary"
            onClick={handleAnalyze}
            disabled={analyzing}
            style={{
              background: analyzing ? '#94a3b8' : 'linear-gradient(135deg, #7c3aed, #8b5cf6)',
              border: 'none',
              padding: '8px 20px',
              borderRadius: 8,
              fontWeight: 600,
            }}
          >
            {analyzing ? '⏳ 分析中...' : '▶ 开始分析'}
          </button>
        </div>

        {/* 分析结果 */}
        {result && (
          <div style={{ marginTop: 12 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
              <div style={{ background: '#fff', border: '1px solid #ddd6fe', borderRadius: 8, padding: 12 }}>
                <div style={{ fontSize: 11, color: '#7c3aed', marginBottom: 4, fontWeight: 600 }}>  场景识别</div>
                <div style={{ fontSize: 12, lineHeight: 1.8 }}>
                  <div>畜种: <strong>{result.extract?.livestock || '-'}</strong></div>
                  <div>季节: <strong>{result.extract?.season || '-'}</strong></div>
                  <div>风险: <strong style={{ color: result.extract?.risk_profile === 'high_risk' ? '#dc2626' : '#059669' }}>
                    {result.extract?.risk_profile || '-'}
                  </strong></div>
                </div>
              </div>
              <div style={{ background: '#fff', border: '1px solid #ddd6fe', borderRadius: 8, padding: 12 }}>
                <div style={{ fontSize: 11, color: '#7c3aed', marginBottom: 4, fontWeight: 600 }}>  场景匹配</div>
                <div style={{ fontSize: 12, lineHeight: 1.8 }}>
                  <div>类型: <strong>{result.match?.match_type === 'exact' ? '✅ 精确' : '  邻近'}</strong></div>
                  <div>相似度: <strong>{(result.match?.similarity * 100)?.toFixed(0) || '-'}%</strong></div>
                  <div>工作流: <strong>{result.match?.workflow_id || '-'}</strong></div>
                </div>
              </div>
              <div style={{ background: '#fff', border: '1px solid #ddd6fe', borderRadius: 8, padding: 12 }}>
                <div style={{ fontSize: 11, color: '#7c3aed', marginBottom: 4, fontWeight: 600 }}>  执行结果</div>
                <div style={{ fontSize: 12, lineHeight: 1.8 }}>
                  <div>任务: <strong>{result.run?.total_tasks ?? 0}</strong></div>
                  <div>已关闭: <strong>{result.run?.closed ?? 0}</strong></div>
                  <div>闭环率: <strong>{result.run?.close_rate ?? 0}%</strong></div>
                </div>
              </div>
            </div>
            <div style={{
              marginTop: 8,
              padding: '6px 10px',
              background: result.success ? '#f0fdf4' : '#fef2f2',
              border: `1px solid ${result.success ? '#86efac' : '#fca5a5'}`,
              borderRadius: 6,
              fontSize: 12,
              color: result.success ? '#065f46' : '#991b1b',
            }}>
              {result.message}
            </div>
          </div>
        )}
        {error && (
          <div style={{ marginTop: 8, padding: '6px 10px', background: '#fef2f2', border: '1px solid #fca5a5', borderRadius: 6, fontSize: 12, color: '#991b1b' }}>
            ❌ {error}
          </div>
        )}
      </div>

      {/* Meta-Agent 场景进化组件 */}
      <div className="status-msg info">场景进化: AI 分析场景指纹，自动生成优化方案。以下为 Meta-Agent 管理的场景库和进化历史。</div>
      <Suspense fallback={<Loading />}><AgentCenterLazy /></Suspense>
    </div>
  )
}

// 顶层
const WorkflowEditorLazy = lazy(() => import('./WorkflowEditor'))
function FlowSlot({ sharedWf, onClear }: { sharedWf: SharedWorkflow; onClear: () => void }) {
  const loaded = useRef(false)
  useEffect(() => {
    if (sharedWf?.workflowId && !loaded.current) {
      loaded.current = true
      import('../api').then(({ api }) => {
        api.workflows.get(sharedWf!.workflowId!)
          .then(t => window.dispatchEvent(new CustomEvent('workbench-load-wf', { detail: { template: t } })))
          .catch(() => loaded.current = false)
          .finally(() => onClear())
      })
    }
  }, [sharedWf?.workflowId])

  return (
    <div>
      <div className="status-msg info" style={{ display: 'flex', justifyContent: 'space-between' }}>
        <span>流程设计: 接收中层优化方案，编排工作流，让策略落地执行。</span>
        {sharedWf && <span className="badge badge-warning">进化方案已载入</span>}
      </div>
      <Suspense fallback={<Loading />}><WorkflowEditorLazy /></Suspense>
    </div>
  )
}
