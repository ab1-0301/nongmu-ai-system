import { useEffect, useState } from 'react'

interface KnowledgeStats {
  fingerprints: number
  clusters: number
  rules: number
  entries: number
}

interface TrustStats {
  total_predictions: number
  correct_predictions: number
  accuracy_rate: number
  avg_error_margin: number
  confidence_distribution: Record<string, number>
  status_distribution: Record<string, number>
}

export default function IntelligenceCenter() {
  const [knowledgeStats, setKnowledgeStats] = useState<KnowledgeStats | null>(null)
  const [trustStats, setTrustStats] = useState<TrustStats | null>(null)
  const [clusters, setClusters] = useState<any[]>([])
  const [rules, setRules] = useState<any[]>([])
  const [suggestions, setSuggestions] = useState<any[]>([])
  const [validationResults, setValidationResults] = useState<any>(null)
  const [feedbackStats, setFeedbackStats] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [validating, setValidating] = useState(false)

  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    setLoading(true)
    try {
      const [kbRes, trustRes, clusterRes, ruleRes, sugRes, valRes, fbRes] = await Promise.all([
        fetch('/api/knowledge/status').then(r => r.json()),
        fetch('/api/trust/status').then(r => r.json()),
        fetch('/api/knowledge/clusters').then(r => r.json()),
        fetch('/api/knowledge/rules').then(r => r.json()),
        fetch('/api/trust/suggestions?limit=20').then(r => r.json()),
        fetch('/api/validation/status').then(r => r.json()),
        fetch('/api/validation/feedback/stats').then(r => r.json()),
      ])

      setKnowledgeStats(kbRes.stats)
      setTrustStats(trustRes.overall)
      setClusters(clusterRes.data || [])
      setRules(ruleRes.data || [])
      setSuggestions(sugRes.data || [])
      setValidationResults(valRes.stats)
      setFeedbackStats(fbRes)
    } catch (e) {
      console.error('获取数据失败:', e)
    }
    setLoading(false)
  }

  const getConfidenceColor = (level: string) => {
    switch (level) {
      case 'HIGH': return '#22c55e'
      case 'MEDIUM': return '#f97316'
      case 'LOW': return '#ef4444'
      default: return '#6b7280'
    }
  }

  if (loading) {
    return (
      <div style={{ padding: 48, textAlign: 'center', color: '#94a3b8' }}>
        <div style={{ fontSize: 32, marginBottom: 16 }}>⏳</div>
        <div>加载中...</div>
      </div>
    )
  }

  return (
    <div style={{ padding: 24, maxWidth: 1400, margin: '0 auto' }}>
      <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 24, color: '#1e293b' }}>
         智能中心 — 知识库 & 信任建设
      </h1>

      {/* 统计卡片 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 24 }}>
        <StatCard
          title="场景指纹"
          value={knowledgeStats?.fingerprints || 0}
          subtitle="条"
          color="#3b82f6"
          icon=" "
        />
        <StatCard
          title="聚类场景"
          value={knowledgeStats?.clusters || 0}
          subtitle="个"
          color="#8b5cf6"
          icon=" "
        />
        <StatCard
          title="自动生成规则"
          value={knowledgeStats?.rules || 0}
          subtitle="条"
          color="#f97316"
          icon=" "
        />
        <StatCard
          title="预测准确率"
          value={Math.round((trustStats?.accuracy_rate || 0) * 100)}
          subtitle="%"
          color="#22c55e"
          icon="✅"
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
        {/* 左侧：知识库 */}
        <div>
          {/* 聚类场景 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20, marginBottom: 24,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 16 }}>
               场景聚类
            </h2>
            {clusters.length > 0 ? (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 12 }}>
                {clusters.map(c => (
                  <div key={c.cluster_id} style={{
                    padding: 16, borderRadius: 10, background: '#f8fafc',
                    border: '1px solid #e2e8f0'
                  }}>
                    <div style={{ fontWeight: 600, marginBottom: 8 }}>{c.label || `场景${c.cluster_id}`}</div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>
                      <div>温度: {c.temp_mean}°C</div>
                      <div>湿度: {c.rh_mean}%</div>
                      <div>氨气: {c.ammonia_mean}ppm</div>
                    </div>
                    <div style={{ marginTop: 8, fontSize: 11, color: '#94a3b8' }}>
                      {c.count} 条数据
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ padding: 32, textAlign: 'center', color: '#94a3b8' }}>
                暂无聚类数据，请先运行聚类算法
              </div>
            )}
            <button
              onClick={async () => {
                await fetch('/api/knowledge/clusters/run', { method: 'POST' })
                fetchData()
              }}
              style={{
                marginTop: 16, padding: '8px 16px', borderRadius: 8,
                background: '#3b82f6', color: '#fff', border: 'none',
                cursor: 'pointer', fontSize: 13
              }}
            >
              运行聚类
            </button>
          </div>

          {/* 自动生成规则 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 16 }}>
               自动生成规则
            </h2>
            {rules.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {rules.map(r => (
                  <div key={r.id} style={{
                    padding: 12, borderRadius: 8, background: '#f8fafc',
                    border: '1px solid #e2e8f0', display: 'flex', justifyContent: 'space-between', alignItems: 'center'
                  }}>
                    <div>
                      <div style={{ fontWeight: 500 }}>{r.description}</div>
                      <div style={{ fontSize: 12, color: '#64748b', marginTop: 4 }}>
                        {r.metric} {r.operator} {r.threshold}
                      </div>
                    </div>
                    <div style={{
                      padding: '4px 8px', borderRadius: 4,
                      background: '#dcfce7', color: '#166534', fontSize: 11, fontWeight: 600
                    }}>
                      {Math.round(r.confidence * 100)}% 置信度
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ padding: 32, textAlign: 'center', color: '#94a3b8' }}>
                暂无规则，请先生成规则
              </div>
            )}
            <button
              onClick={async () => {
                await fetch('/api/knowledge/rules/generate', { method: 'POST' })
                fetchData()
              }}
              style={{
                marginTop: 16, padding: '8px 16px', borderRadius: 8,
                background: '#f97316', color: '#fff', border: 'none',
                cursor: 'pointer', fontSize: 13
              }}
            >
              生成规则
            </button>
          </div>
        </div>

        {/* 右侧：信任建设 */}
        <div>
          {/* 准确率统计 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20, marginBottom: 24,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 16 }}>
               准确率统计
            </h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
              <div style={{ padding: 16, background: '#f0fdf4', borderRadius: 8, textAlign: 'center' }}>
                <div style={{ fontSize: 32, fontWeight: 700, color: '#166534' }}>
                  {Math.round((trustStats?.accuracy_rate || 0) * 100)}%
                </div>
                <div style={{ fontSize: 12, color: '#166534' }}>准确率</div>
              </div>
              <div style={{ padding: 16, background: '#eff6ff', borderRadius: 8, textAlign: 'center' }}>
                <div style={{ fontSize: 32, fontWeight: 700, color: '#1e40af' }}>
                  {trustStats?.total_predictions || 0}
                </div>
                <div style={{ fontSize: 12, color: '#1e40af' }}>总预测数</div>
              </div>
            </div>

            {/* 置信度分布 */}
            <h3 style={{ fontSize: 14, fontWeight: 600, marginTop: 20, marginBottom: 12 }}>置信度分布</h3>
            <div style={{ display: 'flex', gap: 8 }}>
              {['HIGH', 'MEDIUM', 'LOW'].map(level => (
                <div key={level} style={{
                  flex: 1, padding: 12, borderRadius: 8, textAlign: 'center',
                  background: `${getConfidenceColor(level)}10`,
                  border: `1px solid ${getConfidenceColor(level)}30`
                }}>
                  <div style={{ fontSize: 20, fontWeight: 700, color: getConfidenceColor(level) }}>
                    {trustStats?.confidence_distribution?.[level] || 0}
                  </div>
                  <div style={{ fontSize: 11, color: getConfidenceColor(level) }}>
                    {level === 'HIGH' ? '高' : level === 'MEDIUM' ? '中' : '低'}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* AI建议列表 */}
          <div style={{
            background: '#fff', borderRadius: 12, padding: 20,
            boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
          }}>
            <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 16 }}>
               AI建议
            </h2>
            {suggestions.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 400, overflowY: 'auto' }}>
                {suggestions.map(s => (
                  <div key={s.id} style={{
                    padding: 12, borderRadius: 8,
                    border: `1px solid ${getConfidenceColor(s.confidence_level)}30`,
                    background: `${getConfidenceColor(s.confidence_level)}08`
                  }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                      <span style={{ fontWeight: 600 }}>{s.title}</span>
                      <span style={{
                        padding: '2px 8px', borderRadius: 4, fontSize: 11,
                        background: getConfidenceColor(s.confidence_level),
                        color: '#fff'
                      }}>
                        {s.confidence_level}
                      </span>
                    </div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>{s.description}</div>
                    <div style={{ marginTop: 8, fontSize: 11, color: '#94a3b8' }}>
                      {s.reasoning}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ padding: 32, textAlign: 'center', color: '#94a3b8' }}>
                暂无AI建议
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 验证和反馈区域 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginTop: 24 }}>
        {/* 知识库验证 */}
        <div style={{
          background: '#fff', borderRadius: 12, padding: 20,
          boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h2 style={{ fontSize: 18, fontWeight: 600, margin: 0 }}>
               知识库验证
            </h2>
            <button
              onClick={async () => {
                setValidating(true)
                await fetch('/api/validation/run', { method: 'POST' })
                fetchData()
                setValidating(false)
              }}
              disabled={validating}
              style={{
                padding: '6px 16px', borderRadius: 8,
                background: validating ? '#94a3b8' : '#22c55e',
                color: '#fff', border: 'none', cursor: 'pointer', fontSize: 13
              }}
            >
              {validating ? '验证中...' : '运行验证'}
            </button>
          </div>

          {validationResults ? (
            <div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
                <div style={{ padding: 12, background: '#f0fdf4', borderRadius: 8, textAlign: 'center' }}>
                  <div style={{ fontSize: 24, fontWeight: 700, color: '#166534' }}>
                    {validationResults.validation_count || 0}
                  </div>
                  <div style={{ fontSize: 11, color: '#166534' }}>验证次数</div>
                </div>
                <div style={{ padding: 12, background: '#eff6ff', borderRadius: 8, textAlign: 'center' }}>
                  <div style={{ fontSize: 24, fontWeight: 700, color: '#1e40af' }}>
                    {validationResults.avg_rating || 0}
                  </div>
                  <div style={{ fontSize: 11, color: '#1e40af' }}>平均评分</div>
                </div>
              </div>
              <div style={{ fontSize: 12, color: '#64748b' }}>
                偏差分析: {validationResults.deviation_count || 0} 次
              </div>
            </div>
          ) : (
            <div style={{ padding: 32, textAlign: 'center', color: '#94a3b8' }}>
              点击"运行验证"开始知识库验证
            </div>
          )}
        </div>

        {/* 用户反馈 */}
        <div style={{
          background: '#fff', borderRadius: 12, padding: 20,
          boxShadow: '0 1px 3px rgba(0,0,0,0.08)'
        }}>
          <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 16 }}>
             用户反馈
          </h2>

          {feedbackStats ? (
            <div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
                <div style={{ padding: 12, background: '#fef3c7', borderRadius: 8, textAlign: 'center' }}>
                  <div style={{ fontSize: 24, fontWeight: 700, color: '#92400e' }}>
                    {feedbackStats.overall?.total_feedbacks || 0}
                  </div>
                  <div style={{ fontSize: 11, color: '#92400e' }}>总反馈数</div>
                </div>
                <div style={{ padding: 12, background: '#fce7f3', borderRadius: 8, textAlign: 'center' }}>
                  <div style={{ fontSize: 24, fontWeight: 700, color: '#9d174d' }}>
                    {feedbackStats.overall?.unique_users || 0}
                  </div>
                  <div style={{ fontSize: 11, color: '#9d174d' }}>参与用户</div>
                </div>
              </div>

              {/* 评分分布 */}
              <h3 style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>评分分布</h3>
              <div style={{ display: 'flex', gap: 8 }}>
                {[1, 2, 3, 4, 5].map(rating => (
                  <div key={rating} style={{
                    flex: 1, padding: 8, borderRadius: 6, textAlign: 'center',
                    background: '#f8fafc', border: '1px solid #e2e8f0'
                  }}>
                    <div style={{ fontSize: 16, fontWeight: 700, color: '#475569' }}>
                      {feedbackStats.rating_distribution?.[rating] || 0}
                    </div>
                    <div style={{ fontSize: 10, color: '#94a3b8' }}>{rating}星</div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div style={{ padding: 32, textAlign: 'center', color: '#94a3b8' }}>
              暂无反馈数据
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function StatCard({ title, value, subtitle, color, icon }: {
  title: string; value: number; subtitle: string; color: string; icon: string
}) {
  return (
    <div style={{
      padding: 20, borderRadius: 12, background: '#fff',
      boxShadow: '0 1px 3px rgba(0,0,0,0.08)',
      borderLeft: `4px solid ${color}`
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div style={{ fontSize: 12, color: '#94a3b8', marginBottom: 8 }}>{title}</div>
          <div style={{ fontSize: 28, fontWeight: 700, color }}>{value}</div>
          <div style={{ fontSize: 11, color: '#94a3b8' }}>{subtitle}</div>
        </div>
        <div style={{ fontSize: 24 }}>{icon}</div>
      </div>
    </div>
  )
}
