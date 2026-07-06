import { useEffect, useState } from 'react'
import { api } from '../../api'

interface TaskItem {
  task_id: string
  title: string
  suggestion?: string
  severity?: string
  status: string
  farm_id?: string
  barn_id?: string
  assignee?: string
  created_at?: string
}

const SEVERITY_CONFIG: Record<string, { label: string; color: string; bg: string }> = {
  HIGH:   { label: '紧急', color: '#dc2626', bg: '#fef2f2' },
  MEDIUM: { label: '普通', color: '#d97706', bg: '#fffbeb' },
  LOW:    { label: '低',   color: '#6b7280', bg: '#f9fafb' },
}

export default function DemoTasks() {
  const [tasks, setTasks] = useState<TaskItem[]>([])
  const [loading, setLoading] = useState(true)
  const [done, setDone] = useState<Set<string>>(new Set())
  const [note, setNote] = useState<Record<string, string>>({})

  useEffect(() => {
    api.dashboard.latestTasks(50)
      .then(data => {
        const list = Array.isArray(data) ? data : (data as any).tasks || []
        // 只显示未关闭的任务
        setTasks(list.filter((t: any) => t.status !== 'CLOSED'))
      })
      .catch(() => setTasks([]))
      .finally(() => setLoading(false))
  }, [])

  const handleDone = (id: string) => {
    setDone(prev => new Set(prev).add(id))
  }

  const pending = tasks.filter(t => !done.has(t.task_id))

  if (loading) {
    return (
      <div style={{ padding: 32, textAlign: 'center', color: '#6b8a7a' }}>
        <div style={{ fontSize: 28, marginBottom: 12 }}>⏳</div>
        加载中...
      </div>
    )
  }

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', padding: '24px 16px' }}>
      <div style={{ marginBottom: 24 }}>
        <h2 style={{ margin: 0, fontSize: 22, color: '#1f2937' }}>
           待办任务
        </h2>
        <div style={{ fontSize: 13, color: '#6b8a7a', marginTop: 4 }}>
          {pending.length > 0
            ? `还有 ${pending.length} 项任务待完成`
            : '✅ 所有任务已完成！'}
        </div>
      </div>

      {tasks.length === 0 ? (
        <div style={{
          textAlign: 'center', padding: 60, background: '#f0fdf4',
          borderRadius: 16, border: '1px solid #bbf7d0',
        }}>
          <div style={{ fontSize: 48, marginBottom: 12 }}> </div>
          <div style={{ fontSize: 16, color: '#166534' }}>暂无待办任务</div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {tasks.map((task) => {
            const sev = task.severity?.toUpperCase() || 'LOW'
            const pConfig = SEVERITY_CONFIG[sev] || SEVERITY_CONFIG.LOW
            const isDone = done.has(task.task_id)
            return (
              <div key={task.task_id} style={{
                display: 'flex', alignItems: 'center', gap: 12,
                background: isDone ? '#f9fafb' : '#fff',
                border: '1px solid #e5e7eb', borderRadius: 12,
                padding: '12px 16px',
                opacity: isDone ? 0.5 : 1,
                textDecoration: isDone ? 'line-through' : 'none',
              }}>
                {/* 完成按钮 */}
                {!isDone ? (
                  <button
                    onClick={() => handleDone(task.task_id)}
                    style={{
                      width: 28, height: 28, borderRadius: 8,
                      border: '2px solid #d1d5db', background: '#fff',
                      cursor: 'pointer', fontSize: 14, flexShrink: 0,
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                    }}
                  />
                ) : (
                  <div style={{
                    width: 28, height: 28, borderRadius: 8,
                    background: '#16a34a', color: '#fff', flexShrink: 0,
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontSize: 14,
                  }}>✓</div>
                )}

                {/* 任务内容 */}
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 14, fontWeight: 500, color: '#1f2937' }}>
                    {task.title}
                  </div>
                  {task.suggestion && (
                    <div style={{ fontSize: 12, color: '#6b7280', marginTop: 2 }}>
                      {task.suggestion}
                    </div>
                  )}
                  <div style={{ fontSize: 11, color: '#9ca3af', marginTop: 2 }}>
                    {[task.farm_id, task.barn_id, task.assignee].filter(Boolean).join(' · ')}
                  </div>
                </div>

                {/* 优先级标签 */}
                <span style={{
                  fontSize: 11, fontWeight: 600, color: pConfig.color,
                  background: pConfig.bg, padding: '2px 8px', borderRadius: 6,
                }}>{pConfig.label}</span>

                {/* 备注 */}
                {!isDone && (
                  <input
                    placeholder="备注..."
                    value={note[task.task_id] || ''}
                    onChange={e => setNote(prev => ({ ...prev, [task.task_id]: e.target.value }))}
                    style={{
                      width: 80, padding: '4px 8px', borderRadius: 6,
                      border: '1px solid #e5e7eb', fontSize: 12,
                    }}
                  />
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
