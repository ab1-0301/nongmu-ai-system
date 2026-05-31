# 农牧AI Task Schema — 任务契约模板

> 版本: 1.0 | 适用: Hermes Agent delegate_task | 核心理念: 子Agent看到模板不需反问


## 一、KSTAR 输入契约

```json
{
  "task_id": "唯一ID，如 scene-analyze-20260531-001",
  "task_type": "scene_analyze | template_generate | evaluate",
  "situation": "一句话背景——只写子Agent不知道的部分",
  "task": "一句话任务——只一个动词",
  "constraints": ["硬约束1", "硬约束2"],
  "expected_result": {
    "字段名": "类型或枚举值",
    "置信度": ">0.7"
  }
}
```

## 二、KSTAR 输出契约

```json
{
  "task_id": "与输入一致",
  "action_taken": "Agent实际做了什么",
  "actual_result": {
    "与expected_result字段一一对应"
  },
  "confidence": 0.0-1.0,
  "status": "completed | failed"
}
```

---

## 三、模板1: 场景分析

**触发条件**: TaskRouter 匹配到 `分析|环境|趋势|风险` 关键词

```json
{
  "task_id": "scene-analyze-{timestamp}",
  "task_type": "scene_analyze",
  
  "situation": "{livestock}养殖场，{records}条环境数据，当前{season}季",
  
  "task": "提取温度、氨气、湿度的统计特征并判断风险等级",
  
  "constraints": [
    "氨气安全上限25ppm，警戒上限15ppm",
    "{livestock=='pig'?'猪只温度低于10°C即为低温应激风险':'家禽温度高于35°C即为热应激风险'}",
    "只分析环境数据，不涉及饲喂和疾病"
  ],
  
  "expected_result": {
    "ammonia_avg": "float (ppm)",
    "ammonia_max": "float (ppm)",
    "ammonia_trend": "rising | falling | stable",
    "ammonia_volatility": "float (变异系数)",
    "temp_avg": "float (°C)",
    "temp_min": "float (°C)",
    "temp_max": "float (°C)",
    "humidity_avg": "float (%)",
    "season": "winter | spring | summer | autumn",
    "risk_profile": "normal | attention | high_risk",
    "risk_reason": "一句话说明风险原因",
    "evidence": ["关键数据点1", "关键数据点2"],
    "confidence": "float (>0.7)"
  }
}
```

**填充示例**:
```json
{
  "task_id": "scene-analyze-20260531-001",
  "task_type": "scene_analyze",
  "situation": "猪养殖场，31条环境数据，当前冬季",
  "task": "提取温度、氨气、湿度的统计特征并判断风险等级",
  "constraints": [
    "氨气安全上限25ppm，警戒上限15ppm",
    "猪只温度低于10°C即为低温应激风险",
    "只分析环境数据，不涉及饲喂和疾病"
  ],
  "expected_result": {
    "ammonia_avg": "float (ppm)",
    "ammonia_max": "float (ppm)",
    "ammonia_trend": "rising | falling | stable",
    "temp_avg": "float (°C)",
    "temp_min": "float (°C)",
    "temp_max": "float (°C)",
    "humidity_avg": "float (%)",
    "season": "winter",
    "risk_profile": "normal | attention | high_risk",
    "risk_reason": "一句话",
    "evidence": ["string"],
    "confidence": ">0.7"
  }
}
```

---

## 四、模板2: 模板生成

**触发条件**: 场景分析完成 + `生成|模板|工作流|方案` 关键词

```json
{
  "task_id": "template-gen-{timestamp}",
  "task_type": "template_generate",
  
  "situation": "场景分析完成：氨气{ammonia_avg}ppm，趋势{ammonia_trend}，温度{temp_avg}°C，风险{risk_profile}",
  
  "task": "生成适配当前场景的工作流JSON模板",
  
  "constraints": [
    "氨气触发阈值 = 氨气均值 × 1.2（向上取整）",
    "必须包含5节点结构: trigger → condition → ai → task → report",
    "{season=='winter'?'冬季方案不可将增加通风作为首选':'夏季方案必须包含降温措施'}",
    "工作流ID格式: {alert_type}-{season}-{livestock}-v{version}"
  ],
  
  "expected_result": {
    "workflow_id": "string (如 ammonia-winter-pig-v2)",
    "version": "string (如 2.0.0)",
    "nodes": [
      {"id": "t1", "type": "trigger", "label": "氨气触发", "config": {"threshold": "float"}},
      {"id": "c1", "type": "condition", "label": "严重度分级", "config": {}},
      {"id": "a1", "type": "ai", "label": "AI分析", "config": {}},
      {"id": "t2", "type": "task", "label": "创建任务", "config": {}},
      {"id": "r1", "type": "report", "label": "生成报告", "config": {}}
    ],
    "edges": [
      {"from": "t1", "to": "c1"},
      {"from": "c1", "to": "a1"},
      {"from": "a1", "to": "t2"},
      {"from": "t2", "to": "r1"}
    ],
    "threshold": "float (触发阈值)"
  }
}
```

**填充示例**:
```json
{
  "task_id": "template-gen-20260531-001",
  "task_type": "template_generate",
  "situation": "场景分析完成：氨气10.0ppm，趋势stable，温度-0.4°C，风险normal",
  "task": "生成适配当前场景的工作流JSON模板",
  "constraints": [
    "氨气触发阈值 = 10.0 × 1.2 = 12ppm",
    "必须包含5节点结构: trigger → condition → ai → task → report",
    "冬季方案不可将增加通风作为首选"
  ],
  "expected_result": {
    "workflow_id": "string",
    "version": "string",
    "nodes": "[5个节点]",
    "edges": "[4条边]",
    "threshold": "float"
  }
}
```

---

## 五、模板3: 效果评估

**触发条件**: 新模板生成完成 + `评估|对比|检测|验证` 关键词

```json
{
  "task_id": "eval-{timestamp}",
  "task_type": "evaluate",
  
  "situation": "新模板{new_wf_id}已生成，旧模板{old_wf_id}为当前使用版本",
  
  "task": "用同一份数据集跑新旧两个模板，对比检出率和误报率",
  
  "constraints": [
    "必须使用同一份数据: {dataset}",
    "评分权重: 检出率0.6，误报率0.4",
    "如果新旧差距<5%，优先保留旧版本（稳定性优先）"
  ],
  
  "expected_result": {
    "old_workflow_id": "string",
    "new_workflow_id": "string",
    "old_score": "float (检出率×0.6 + 误报率×0.4)",
    "new_score": "float",
    "old_detection_rate": "float (%)",
    "new_detection_rate": "float (%)",
    "old_false_positive": "float (%)",
    "new_false_positive": "float (%)",
    "winner": "old | new | tie",
    "verdict": "adopt | keep | retry",
    "reason": "一句话理由",
    "confidence": "float (>0.7)"
  }
}
```

**填充示例**:
```json
{
  "task_id": "eval-20260531-001",
  "task_type": "evaluate",
  "situation": "新模板ammonia-winter-pig-v2已生成，旧模板ammonia-winter-pig-v1为当前使用版本",
  "task": "用同一份数据集跑新旧两个模板，对比检出率和误报率",
  "constraints": [
    "必须使用同一份数据: demo_farm",
    "评分权重: 检出率0.6，误报率0.4",
    "如果新旧差距<5%，优先保留旧版本"
  ],
  "expected_result": {
    "old_workflow_id": "string",
    "new_workflow_id": "string",
    "old_score": "float",
    "new_score": "float",
    "old_detection_rate": "float (%)",
    "new_detection_rate": "float (%)",
    "old_false_positive": "float (%)",
    "new_false_positive": "float (%)",
    "winner": "old | new | tie",
    "verdict": "adopt | keep | retry",
    "reason": "string",
    "confidence": ">0.7"
  }
}
```

---

## 六、TaskRouter 规则

```python
# 10行，0 Token，只做分发

ROUTES = {
    "scene_analyze": {
        "keywords": ["分析", "环境", "趋势", "风险", "温度", "氨气", "湿度"],
        "provider": "custom:deepseek",
        "agent_count": 1
    },
    "template_generate": {
        "keywords": ["生成", "模板", "工作流", "方案", "创建"],
        "provider": "custom:deepseek",
        "agent_count": 1
    },
    "evaluate": {
        "keywords": ["评估", "对比", "检测", "验证", "跑一下"],
        "provider": "custom:deepseek",
        "agent_count": 1
    },
    "complex": {
        "keywords": ["全面分析", "完整方案", "全套"],
        "provider": "custom:deepseek",
        "agent_count": 3  # 三模板并发
    }
}

DEFAULT_PROVIDER = "mimo"  # 没命中路由 → MiMo处理
```

**TaskRouter 职责边界**:
- ✅ 判断走 MiMo 还是 DeepSeek
- ✅ 判断用几个 Agent（1或3）
- ❌ 不执行任务
- ❌ 不生成提示词
- ❌ 不综合结果

---

## 七、delegate_task 调用模式

```python
def execute(task_type: str, context: dict):
    """统一入口，所有Agent调用走这里"""
    
    template = TEMPLATES[task_type]  # 从上面三个模板选
    task = fill_template(template, context)  # 填充{situation}等变量
    
    return delegate_task(
        goal=f"[{task_type}] {task['task']}",    # Agent看到的任务
        context=json.dumps(task, ensure_ascii=False),  # KSTAR契约
        provider="custom:deepseek",
        role="leaf"                              # 锁死单级
    )
```

---

## 八、版本记录

| 版本 | 日期 | 变更 |
|------|------|------|
| 1.0 | 2026-05-31 | 初始模板，三大场景 + TaskRouter |
