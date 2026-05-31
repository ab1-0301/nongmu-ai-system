import { useState, lazy, Suspense, useEffect } from 'react'
import { api } from '../api'

const RunHistory = lazy(() => import('./RunHistory'))
const Reports = lazy(() => import('./Reports'))

type Tab = 'desensitized' | 'history' | 'reports'

const tabs = [
  { key: 'desensitized' as Tab, label: '脱敏数据', icon: ' ', desc: '查看和下载脱敏数据' },
  { key: 'history' as Tab, label: '运行历史', icon: ' ', desc: '工作流运行记录' },
  { key: 'reports' as Tab, label: '分析报告', icon: ' ', desc: '查看生成的报告' },
]

export default function DataCenter() {
  const [tab, setTab] = useState<Tab>('desensitized')
  const [desensitized, setDesensitized] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('')

  useEffect(() => {
    loadDesensitized()
  }, [])

  const loadDesensitized = async () => {
    try {
      const list = await api.data.desensitizedList()
      setDesensitized(list)
    } catch {
      setDesensitized([])
    }
  }

  const handleDesensitize = async () => {
    setLoading(true)
    setStatus('⏳ 脱敏处理中...')
    try {
      await api.data.desensitize()
      await loadDesensitized()
      setStatus(' 脱敏完成')
    } catch (e: any) {
      setStatus('❌ 脱敏失败: ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="animate-fade-in">
      <div className="page-header">
        <div>
          <h2>📊 数据中心</h2>
          <div className="subtitle">脱敏数据、运行历史、分析报告一站式查看</div>
        </div>
      </div>

      {/* Tab 切换按钮 */}
      <div style={{
        display: 'flex',
        gap: 0,
        marginBottom: 20,
        borderBottom: '2px solid #dde5e1',
      }}>
        {tabs.map(({ key, label, icon, desc }) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            style={{
              flex: 1,
              padding: '12px 20px',
              fontSize: 14,
              fontWeight: 600,
              border: 'none',
              background: tab === key
                ? 'linear-gradient(180deg, #f7faf8 0%, #fff 100%)'
                : 'transparent',
              cursor: 'pointer',
              color: tab === key ? '#1a6b5b' : '#6b8a7a',
              borderBottom: tab === key
                ? '3px solid #1a6b5b'
                : '3px solid transparent',
              transition: 'all .2s',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: 2,
            }}
          >
            <span>{icon} {label}</span>
            <span style={{
              fontSize: 10,
              color: tab === key ? '#1a6b5b' : '#b0bdb5',
              fontWeight: 400,
            }}>
              {desc}
            </span>
          </button>
        ))}
      </div>

      {/* 内容区域 */}
      <Suspense fallback={
        <div className="card" style={{ textAlign: 'center', padding: 48, color: '#6b8a7a' }}>
          加载中...
        </div>
      }>
        {tab === 'desensitized' && (
          <div>
            {/* 脱敏操作 */}
            <div className="card" style={{ marginBottom: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: 14 }}>数据脱敏</h3>
                  <div style={{ fontSize: 12, color: '#6b8a7a', marginTop: 4 }}>
                    对已上传的数据进行脱敏处理，保护隐私信息
                  </div>
                </div>
                <button
                  className="btn btn-primary"
                  onClick={handleDesensitize}
                  disabled={loading}
                  style={{ background: loading ? '#94a3b8' : '#2563eb' }}
                >
                  {loading ? '⏳ 处理中' : ' 执行脱敏'}
                </button>
              </div>
              {status && (
                <div style={{
                  marginTop: 12,
                  padding: '6px 10px',
                  background: status.startsWith(' ') ? '#f0fdf4' : '#fef2f2',
                  border: `1px solid ${status.startsWith(' ') ? '#86efac' : '#fca5a5'}`,
                  borderRadius: 6,
                  fontSize: 12,
                  color: status.startsWith(' ') ? '#065f46' : '#991b1b',
                }}>
                  {status}
                </div>
              )}
            </div>

            {/* 已脱敏数据列表 */}
            <div className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <h3 style={{ margin: 0, fontSize: 14 }}>  已脱敏数据</h3>
                <span className="badge badge-ghost">{desensitized.length} 个文件</span>
              </div>

              {desensitized.length === 0 ? (
                <div style={{ padding: 24, textAlign: 'center', color: '#9ca3af', fontSize: 13 }}>
                  暂无脱敏数据，请先上传数据并执行脱敏
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {desensitized.map((item: any, i: number) => (
                    <div
                      key={i}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '10px 12px',
                        background: i % 2 === 0 ? '#fafafa' : '#fff',
                        borderRadius: 8,
                      }}
                    >
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 500 }}>{item.filename || item.name}</div>
                        <div style={{ fontSize: 11, color: '#9ca3af' }}>
                          {item.rows || '-'} 行 · {item.size_kb || '-'} KB
                        </div>
                      </div>
                      <button className="btn btn-sm btn-secondary">下载</button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
        {tab === 'history' && <RunHistory />}
        {tab === 'reports' && <Reports />}
      </Suspense>
    </div>
  )
}
