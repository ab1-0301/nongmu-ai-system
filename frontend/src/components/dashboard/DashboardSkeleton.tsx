import { memo } from 'react'

const skeletonPulse: React.CSSProperties = {
  background: 'linear-gradient(90deg, #f0f0f0 25%, #e8e8e8 37%, #f0f0f0 63%)',
  backgroundSize: '400% 100%',
  animation: 'skeletonPulse 1.4s ease infinite',
  borderRadius: 8,
}

function DashboardSkeleton() {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* 欢迎横幅骨架 */}
      <div style={{
        ...skeletonPulse,
        height: 80,
        borderRadius: 12,
      }} />

      {/* 快捷操作骨架 */}
      <div>
        <div style={{
          ...skeletonPulse,
          width: 80,
          height: 16,
          marginBottom: 8,
        }} />
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
          gap: 12,
        }}>
          {[1, 2, 3, 4].map(i => (
            <div
              key={i}
              style={{
                ...skeletonPulse,
                height: 120,
                borderRadius: 12,
              }}
            />
          ))}
        </div>
      </div>

      {/* 卡片骨架 */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))',
        gap: 16,
      }}>
        {[1, 2, 3].map(i => (
          <div
            key={i}
            style={{
              background: '#fff',
              border: '1px solid #e5e7eb',
              borderRadius: 12,
              overflow: 'hidden',
            }}
          >
            {/* 卡片头部 */}
            <div style={{
              padding: '12px 16px',
              borderBottom: '1px solid #e5e7eb',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}>
              <div style={{ ...skeletonPulse, width: 100, height: 16 }} />
              <div style={{ ...skeletonPulse, width: 50, height: 12 }} />
            </div>
            {/* 卡片内容 */}
            <div style={{ padding: 16 }}>
              {i === 1 ? (
                // 状态卡片
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(3, 1fr)',
                  gap: 12,
                }}>
                  {[1, 2, 3].map(j => (
                    <div key={j} style={{
                      ...skeletonPulse,
                      height: 80,
                      borderRadius: 8,
                    }} />
                  ))}
                </div>
              ) : (
                // 列表卡片
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {[1, 2, 3].map(j => (
                    <div key={j} style={{
                      ...skeletonPulse,
                      height: 48,
                      borderRadius: 8,
                    }} />
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export default memo(DashboardSkeleton)
