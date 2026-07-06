import { useState } from 'react'
import IntelligenceCenter from './IntelligenceCenter'
import AgentEvolution from './AgentEvolution'

type Tab = 'knowledge' | 'agent'

export default function SmartCenter() {
  const [tab, setTab] = useState<Tab>('knowledge')

  const tabBtn = (t: Tab, label: string) => ({
    padding: '9px 22px',
    border: 'none',
    borderBottom: tab === t ? '2px solid #3b82f6' : '2px solid transparent',
    background: 'none',
    color: tab === t ? '#3b82f6' : '#64748b',
    fontWeight: tab === t ? 700 : 400,
    cursor: 'pointer',
    fontSize: 14,
    marginBottom: -2,
  } as React.CSSProperties)

  return (
    <div>
      <div style={{
        display: 'flex', gap: 4, borderBottom: '2px solid #e2e8f0',
        padding: '0 24px', background: '#fff', position: 'sticky', top: 0, zIndex: 10,
      }}>
        <button style={tabBtn('knowledge', '')} onClick={() => setTab('knowledge')}>知识库 & 信任</button>
        <button style={tabBtn('agent', '')} onClick={() => setTab('agent')}>Agent 进化</button>
      </div>
      {tab === 'knowledge' ? <IntelligenceCenter /> : <AgentEvolution />}
    </div>
  )
}
