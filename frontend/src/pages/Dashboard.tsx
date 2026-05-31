import { useDashboardData } from '../hooks/useDashboardData'
import { useRoleConfig } from '../hooks/useRoleConfig'
import QuickActions from '../components/dashboard/QuickActions'
import SystemStatus from '../components/dashboard/SystemStatus'
import RecentRuns from '../components/dashboard/RecentRuns'
import AlertCenter from '../components/dashboard/AlertCenter'
import QuickStart from '../components/dashboard/QuickStart'
import DashboardSkeleton from '../components/dashboard/DashboardSkeleton'

export default function Dashboard() {
  const { data, loading, error, refetch } = useDashboardData()
  const { role, setRole, isModuleVisible } = useRoleConfig()

  const hasData = (data?.stats?.total_records ?? 0) > 0
  const hasAlerts = (data?.alerts?.length ?? 0) > 0
  const totalAlertCount = data?.alerts?.reduce((sum, a) => sum + (a.count || 0), 0) ?? 0

  return (
    <div className="animate-fade-in dashboard-container">
      {/* 欢迎横幅 */}
      <div className="dashboard-welcome">
        <div className="dashboard-welcome-content">
          <div>
            <h2 className="dashboard-welcome-title">
              欢迎回来 
            </h2>
            <div className="dashboard-welcome-subtitle">
              {hasAlerts
                ? `今日系统运行正常，有 ${totalAlertCount} 个待处理告警`
                : hasData
                  ? '系统运行正常，一切就绪'
                  : '欢迎使用农牧AI系统，请上传数据开始分析'}
            </div>
          </div>
          <div className="dashboard-welcome-actions">
            <select
              value={role}
              onChange={e => setRole(e.target.value as any)}
              className="dashboard-role-select"
            >
              <option value="admin">管理员</option>
              <option value="operator">运营人员</option>
              <option value="viewer">查看者</option>
              <option value="newbie">新用户</option>
            </select>
            <button onClick={refetch} className="dashboard-refresh-btn">
              刷新数据
            </button>
          </div>
        </div>
      </div>

      {loading && !data ? (
        <DashboardSkeleton />
      ) : (
        <div className="dashboard-grid">
          {/* 快速开始（新用户） */}
          {isModuleVisible('quickStart') && <QuickStart hasData={hasData} />}

          {/* 快捷操作 */}
          {isModuleVisible('quickActions') && (
            <div>
              <div className="dashboard-section-title">快捷操作</div>
              <QuickActions
                workflows={data?.stats?.total_workflows}
                alerts={totalAlertCount}
                reports={data?.stats?.total_runs}
              />
            </div>
          )}

          {/* 状态卡片区域 */}
          <div className="dashboard-cards">
            {isModuleVisible('systemStatus') && (
              <SystemStatus
                stats={data?.stats ?? null}
                agentStatus={data?.agentStatus ?? null}
                loading={loading}
              />
            )}
            {isModuleVisible('recentRuns') && (
              <RecentRuns
                runs={data?.runs ?? []}
                loading={loading}
              />
            )}
            {isModuleVisible('alertCenter') && (
              <AlertCenter
                alerts={data?.alerts ?? []}
                loading={loading}
              />
            )}

            {/* 数据质量卡片 */}
            {isModuleVisible('dataQuality') && (
              <div className="dashboard-card">
                <div className="dashboard-card-header">
                   数据质量
                </div>
                <div className="dashboard-card-body">
                  <div className="dashboard-stat-row">
                    <span className="dashboard-stat-label">总记录数</span>
                    <span className="dashboard-stat-value">{(data?.stats?.total_records ?? 0).toLocaleString()}</span>
                  </div>
                  <div className="dashboard-stat-row">
                    <span className="dashboard-stat-label">总任务数</span>
                    <span className="dashboard-stat-value">{data?.stats?.total_tasks ?? 0}</span>
                  </div>
                  <div className="dashboard-stat-row">
                    <span className="dashboard-stat-label">已完成</span>
                    <span className="dashboard-stat-value success">{data?.stats?.closed ?? 0}</span>
                  </div>
                  <div className="dashboard-stat-row">
                    <span className="dashboard-stat-label">闭环率</span>
                    <span className="dashboard-stat-value success">{data?.stats?.avg_close_rate ?? data?.stats?.close_rate ?? 0}%</span>
                  </div>
                  <div className="dashboard-stat-row">
                    <span className="dashboard-stat-label">待处理</span>
                    <span className="dashboard-stat-value" style={{ color: (data?.stats?.open_tasks ?? 0) > 0 ? '#d97706' : '#059669' }}>
                      {data?.stats?.open_tasks ?? 0}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 错误提示 */}
      {error && (
        <div className="dashboard-error">
          ❌ 加载失败: {error}
          <button onClick={refetch} className="dashboard-error-retry">
            重试
          </button>
        </div>
      )}
    </div>
  )
}
