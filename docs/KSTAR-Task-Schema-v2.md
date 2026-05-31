# KSTAR Task Schema — 通用开发任务契约模板

> 版本: 2.0 | 适用于: 系统开发 / 大模型平台 / Agent 架构设计
> 核心理念: 子Agent看到模板不需反问。人拆结构，Agent填参数。


## 一、KSTAR 输入契约（通用）

```json
{
  "task_id": "唯一追踪ID",
  "task_type": "一级分类.二级分类",
  "situation": "只写执行者不知道的关键背景",
  "task": "一句话，一个动词",
  "constraints": ["不可违反的硬约束"],
  "expected_result": {
    "字段名": "类型+验收标准",
    "confidence": "质量要求"
  }
}
```

### 字段填写规则

| 字段 | 正确写法 | 错误写法 |
|------|---------|---------|
| `situation` | "上游模块输出格式为JSON，需要转成CSV" | "这是一个后端项目" |
| `situation` | "数据库已建表users/orders，索引在user_id上" | "项目包含数据库" |
| `task` | "生成create_order接口的单元测试" | "写测试" |
| `task` | "把MySQL查询时间从3s降到300ms" | "优化性能" |
| `constraints` | "不新增依赖包，只用现有pandas+sqlite" | "尽量快一点" |
| `expected_result` | `{"coverage": ">85%", "cases": "≥20"}` | `"测试覆盖率要高"` |

---

## 二、KSTAR 输出契约（通用）

```json
{
  "task_id": "与输入一致",
  "action_taken": "实际做了什么（方便追责）",
  "actual_result": {
    "与expected_result字段一一对应，不增加不删减"
  },
  "confidence": 0.0-1.0,
  "status": "completed | failed | partial"
}
```

**铁律**：返回的字段集合 = expected_result 的字段集合。多了说明没按要求做，少了说明没做完。

---

## 三、任务路由规则（通用）

### 三层判断

```
用户输入
    │
    ▼
第一层: 是Agent任务还是工程任务？
    │
    ├── 工程任务（规则可判断）→ 不配Agent，直接执行
    │   • 数据格式转换
    │   • 增删改查CRUD
    │   • 部署/编译/安装
    │   • 定时调度
    │
    └── Agent任务（需要推理判断）→ 进入第二层
        │
        ▼
第二层: 选哪个模型？
    │
    ├── 视觉/多模态 → MiMo
    ├── 推理/编程/分析 → DeepSeek
    └── 普通聊天/FAQ → MiMo
        │
        ▼
第三层: 用几个Agent？
    │
    ├── 单一维度 → 1个Agent
    ├── 多维度可独立并行 → N个Agent并发
    └── 多维度但强依赖 → 1个Agent逐个处理，Master拼context
```

---

## 四、开发任务模板矩阵

### 模板A: 代码生成

```json
{
  "task_id": "code-gen-{模块}-{序号}",
  "task_type": "code.generate",
  
  "situation": "{语言}项目，{框架}版本{v}，文件结构:{tree}，已有模块:{deps}",
  
  "task": "生成{模块名}的{功能}，输入{input_spec}，输出{output_spec}",
  
  "constraints": [
    "只使用已有依赖，不新增package",
    "遵循项目现有{命名规范}",
    "必须包含错误处理，不能静默失败",
    "{项目特定约束}"
  ],
  
  "expected_result": {
    "file_path": "string (完整路径)",
    "code": "string (完整代码，不是片段)",
    "public_api": ["方法签名列表"],
    "edge_cases_handled": ["已处理的边界情况"],
    "confidence": ">0.8"
  }
}
```

### 模板B: 代码审查

```json
{
  "task_id": "review-{模块}-{序号}",
  "task_type": "code.review",
  
  "situation": "审查文件:{file_path}，行数:{lines}，上次审查:{date}，已知问题:{issues}",
  
  "task": "逐行审查代码，标记{安全漏洞|性能问题|逻辑错误|风格问题}",
  
  "constraints": [
    "只审查本次变更的部分（不审查已有代码）",
    "每条问题必须标注行号和严重级别",
    "不给'建议优化'这类模糊意见——要么是错误，要么不是"
  ],
  
  "expected_result": {
    "issues": [
      {"line": "int", "severity": "critical|major|minor", "type": "type", "description": "str", "suggestion": "str"}
    ],
    "overall_grade": "A|B|C|D",
    "blocking": "bool (是否有阻塞合并的问题)",
    "summary": "一句话"
  }
}
```

### 模板C: 架构设计

```json
{
  "task_id": "arch-{domain}-{序号}",
  "task_type": "design.architecture",
  
  "situation": "业务需求:{requirement}，现有架构:{current_arch}，约束:{limits}",
  
  "task": "设计{模块}的架构方案，输出模块划分、数据流和接口定义",
  
  "constraints": [
    "不引入新的基础设施（如新数据库、新消息队列）",
    "必须兼容现有{接口}的调用方",
    "方案必须包含失败降级路径"
  ],
  
  "expected_result": {
    "modules": [{"name": "str", "responsibility": "str", "depends_on": ["str"]}],
    "data_flow": "Mermaid图语法",
    "interfaces": [{"name": "str", "method": "str", "input": "str", "output": "str"}],
    "failure_modes": [{"scenario": "str", "degradation": "str"}],
    "tradeoff_analysis": "str (为什么选这个方案而不选其他)"
  }
}
```

### 模板D: 性能优化

```json
{
  "task_id": "perf-{模块}-{序号}",
  "task_type": "optimize.performance",
  
  "situation": "当前指标:{metric}，目标:{target}，资源限制:{cpu/mem/io}，热点路径:{hotpath}",
  
  "task": "将{操作}的{average|p99}延迟从{current}降到{target}",
  
  "constraints": [
    "不改变现有API签名",
    "不能牺牲数据一致性",
    "优化后必须保持现有测试通过"
  ],
  
  "expected_result": {
    "optimization": "str (改了什么)",
    "principle": "str (基于什么原理，如'用索引代替全表扫描')",
    "before": {"metric": "float", "unit": "str"},
    "after_estimated": {"metric": "float", "unit": "str"},
    "side_effect": "str (可能的副作用)",
    "confidence": "float"
  }
}
```

### 模板E: 故障排查

```json
{
  "task_id": "debug-{incident}",
  "task_type": "debug.root_cause",
  
  "situation": "现象:{symptom}，发生时间:{time}，影响范围:{scope}，最近变更:{commits}",
  
  "task": "推断根因并按概率排序",
  
  "constraints": [
    "不猜测——每条推断必须有日志/监控/代码证据",
    "按概率从高到低排序",
    "区分'确认的根因'和'需要进一步验证的假设'"
  ],
  
  "expected_result": {
    "hypotheses": [
      {"rank": "int", "cause": "str", "probability": "float", "evidence": ["str"], "verify_method": "str"}
    ],
    "confirmed": "str|null (如果有确认的根因)",
    "immediate_action": "str (现在能做什么)"
  }
}
```

### 模板F: 方案对比

```json
{
  "task_id": "compare-{topic}",
  "task_type": "analyze.comparison",
  
  "situation": "备选方案:{A} vs {B}，评判标准:{criteria}，权重:{weights}",
  
  "task": "对比两个方案在{维度}上的优劣，给出数据驱动的选择建议",
  
  "constraints": [
    "每个结论必须有数据或逻辑支撑",
    "不回避'两者都不行'的结论",
    "如果信息不足以判断，明确指出缺什么"
  ],
  
  "expected_result": {
    "dimensions": [
      {"name": "str", "A_score": "float", "B_score": "float", "reason": "str"}
    ],
    "weighted_total": {"A": "float", "B": "float"},
    "recommendation": "A | B | neither | need_more_info",
    "missing_info": ["str (如果选need_more_info，缺什么)"],
    "confidence": "float"
  }
}
```

---

## 五、定新模板的规则

当你遇到新类型的任务，不需要重新发明模板——按这三个原则改：

| # | 原则 | 做法 |
|---|------|------|
| ① | `task_type` 用两级分类 | `{domain}.{action}`，如 `api.generate` `db.optimize` |
| ② | `situation` 写关键差异 | 不写"这是一个后端项目"，写"这个接口现在300ms，目标100ms" |
| ③ | `constraints` 可验证 | 不写"性能要好"，写"p99<100ms"。验收必须有标准 |

---

## 六、TaskRouter 通用规则

```python
def task_router(user_input, attachments, project_context):
    """
    返回: {"model": "mimo|deepseek", "agent_count": 1-3, "task_type": "str"}
    """
    
    # 规则1: 多模态 → MiMo
    if attachments and any(f.type.startswith("image") for f in attachments):
        return {"model": "mimo", "agent_count": 1, "task_type": "vision"}
    
    # 规则2: 工程任务 → 不配Agent，直接执行
    engineering_patterns = ["安装", "部署", "编译", "打包", "格式转换", "CRUD", "增删改查"]
    if any(p in user_input for p in engineering_patterns):
        return {"model": "none", "agent_count": 0, "task_type": "engineering"}
    
    # 规则3: 深度推理 → DeepSeek
    deep_patterns = ["分析", "推理", "设计", "优化", "排查", "对比", "方案", "架构", "审查", "代码生成"]
    if any(p in user_input for p in deep_patterns):
        return {"model": "deepseek", "agent_count": _estimate_complexity(user_input), "task_type": "reasoning"}
    
    # 默认: 简单对话 → MiMo
    return {"model": "mimo", "agent_count": 1, "task_type": "chat"}
```

---

## 七、version

| 版本 | 日期 | 变更 |
|------|------|------|
| 1.0 | 2026-05-31 | 农牧系统专用版 |
| 2.0 | 2026-05-31 | 通用版，六大开发模板 + 路由规则 |
