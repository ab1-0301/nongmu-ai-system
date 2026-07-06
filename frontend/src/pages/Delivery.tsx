const deliverables = [
 { name: '需求表逐条对照', path: 'docs/01_需求表逐条对照清单.md', status: '已补齐' },
 { name: '场景需求说明书', path: 'docs/02_场景需求说明书.md', status: '已补齐' },
 { name: '数据标准与脱敏规则', path: 'docs/03_数据标准与脱敏规则.md', status: '已补齐' },
 { name: '系统技术方案', path: 'docs/04_系统技术方案.md', status: '已补齐' },
 { name: '用户操作手册', path: 'docs/05_用户操作手册.md', status: '已补齐' },
 { name: '测试与验收报告', path: 'docs/06_测试与验收报告.md', status: '已补齐' },
 { name: '公开展示与合规边界', path: 'docs/07_公开展示与合规边界.md', status: '已补齐' },
 { name: '验收打分表', path: 'docs/08_验收打分表.md', status: '已补齐' },
]

const scenarios = [
 '生猪氨气超标处置',
 '生猪热应激风险处置',
 '家禽氨气异常处置',
 '家禽死亡率异常处置',
 '家禽产蛋下降调查',
]

const roles = [
 { title: '生产管理人员', desc: '查看任务、推进闭环、跟踪高风险问题。' },
 { title: '技术人员', desc: '配置流程、调整阈值、查看 AI 建议。' },
 { title: '数据管理员', desc: '上传数据、校验字段、管理脱敏数据。' },
 { title: '企业负责人', desc: '查看看板结论、闭环率和场景价值。' },
]

export default function Delivery() {
 return (
 <div className="animate-fade-in">
 <div className="page-header">
 <div>
 <h2> 交付说明</h2>
 <div className="subtitle">把原来“部分完成”的项目项补成可交付的原型包</div>
 </div>
 </div>

 <div className="kpi-grid">
 <div className="kpi success">
 <div className="kpi-icon"></div>
 <div className="val">8</div>
 <div className="label">交付文档数</div>
 </div>
 <div className="kpi info">
 <div className="kpi-icon"></div>
 <div className="val">10</div>
 <div className="label">已发布工作流</div>
 </div>
 <div className="kpi warning">
 <div className="kpi-icon"></div>
 <div className="val">5</div>
 <div className="label">典型业务场景</div>
 </div>
 <div className="kpi">
 <div className="kpi-icon"></div>
 <div className="val">90</div>
 <div className="label">验收评分</div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>本次补齐内容</h3>
 <span className="badge badge-success">已完成</span>
 </div>
 <div style={{ display: 'grid', gap: 10, color: '#3d5248', fontSize: 14, lineHeight: 1.8 }}>
 <div>1. 需求表逐条对照清单</div>
 <div>2. 典型场景需求说明书</div>
 <div>3. 数据标准与脱敏规则</div>
 <div>4. 系统技术方案</div>
 <div>5. 用户操作手册</div>
 <div>6. 测试与验收报告</div>
 <div>7. 公开展示与合规边界</div>
 <div>8. 验收打分表</div>
 </div>
 </div>

 <div className="card card-flat">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>原型交付结论</h3>
 <span className="badge badge-info">可展示</span>
 </div>
 <div style={{ color: '#3d5248', fontSize: 14, lineHeight: 1.9 }}>
 当前项目已满足“方案报告 + 产品原型”的课题交付要求。
 <br />
 核心闭环已打通，文档交付已补齐，适合用于中期汇报、答辩和成果展示。
 <br />
 不在本次原型交付范围内的企业级能力，已在合规边界文档中明确说明。
 </div>
 <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap' }}>
 <a className="btn btn-primary"href="/data-center">查看报告</a>
 <a className="btn btn-secondary btn-sm"href="/workbench">查看数据管理</a>
 </div>
 </div>
 </div>

 <div className="grid2">
 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>目标用户</h3>
 <span className="badge badge-ghost">{roles.length} 类</span>
 </div>
 <div style={{ display: 'grid', gap: 12 }}>
 {roles.map(role => (
 <div key={role.title} style={{ padding: 14, borderRadius: 12, border: '1px solid #e4ebe7', background: '#f7faf8' }}>
 <div style={{ fontWeight: 700, marginBottom: 6 }}>{role.title}</div>
 <div style={{ color: '#6b8a7a', fontSize: 13 }}>{role.desc}</div>
 </div>
 ))}
 </div>
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>典型场景</h3>
 <span className="badge badge-ghost">{scenarios.length} 个</span>
 </div>
 <div style={{ display: 'grid', gap: 10 }}>
 {scenarios.map(item => (
 <div key={item} style={{ padding: 12, borderRadius: 10, background: '#f5f7f6', border: '1px solid #eaeeec' }}>
 {item}
 </div>
 ))}
 </div>
 </div>
 </div>

 <div className="card">
 <div className="card-header">
 <h3 style={{ marginBottom: 0 }}>交付文件</h3>
 <span className="badge badge-success">{deliverables.length} 份</span>
 </div>
 <div style={{ overflow: 'auto' }}>
 <table>
 <thead>
 <tr>
 <th>文件</th>
 <th>路径</th>
 <th>状态</th>
 </tr>
 </thead>
 <tbody>
 {deliverables.map(item => (
 <tr key={item.path}>
 <td style={{ fontWeight: 600 }}>{item.name}</td>
 <td><code>{item.path}</code></td>
 <td><span className="badge badge-success">{item.status}</span></td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>
 </div>
 )
}
