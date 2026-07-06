# AI Prompt 设计文档

> 版本：1.0.0  
> 更新日期：2026-06-14  
> 关联模块：`demo_app/deepseek_ai.py`、`prompts/*.yaml`

---

## 一、设计原则

1. **Prompt 外置**：所有 Prompt 模板存放在 `prompts/` 目录下的 YAML 文件中，不硬编码在 Python 代码里
2. **版本管理**：每个模板有唯一 `id` 和 `version`，支持独立迭代
3. **质量校验**：AI 输出自动校验（必需章节、最小长度、禁止模式）
4. **全链路日志**：每次 AI 调用记录完整日志（Prompt、输出、Token、耗时、质量评分）
5. **场景隔离**：每个养殖场景有独立的 Prompt 模板和输出校验规则

---

## 二、Prompt 模板结构

```yaml
id: ammonia_analysis              # 唯一标识
version: "1.0.0"                  # 版本号
name: 猪舍氨气异常分析              # 中文名称
scene: pig_ammonia                # 场景标识
model: deepseek-chat              # 使用模型
temperature: 0.2                  # 温度参数
max_tokens: 300                   # 最大输出 Token

system: |                         # 系统提示词
  你是农牧养殖AI助手...

user_template: |                  # 用户提示词模板
  分析以下猪舍氨气数据（最近{{window}}天）：
  - 平均值: {{avg}} ppm
  ...

output_schema:                    # 输出校验规则
  required_sections:
    - 氨气浓度评估
    - 可能原因
    - 处置建议
  min_length: 50
  forbidden_patterns:
    - "我不知道"
    - "无法判断"
```

---

## 三、5 个场景 Prompt 模板

### 3.1 猪舍氨气异常分析

| 字段 | 值 |
|------|-----|
| 文件 | `prompts/ammonia_analysis.yaml` |
| 场景 | `pig_ammonia` |
| 输入 | 14 天氨气数据 + 阈值 |
| 输出 | 评估 + 原因 + 处置建议 |
| 质量要求 | ≥50 字，包含 3 个必需章节 |

### 3.2 猪舍热应激分析

| 字段 | 值 |
|------|-----|
| 文件 | `prompts/heat_stress_analysis.yaml` |
| 场景 | `pig_heat_stress` |
| 输入 | 14 天热应激指数 + 阈值 |
| 输出 | 风险评估 + 降温措施 + 饲喂调整 |
| 质量要求 | ≥40 字，包含 3 个必需章节 |

### 3.3 家禽氨气异常分析

| 字段 | 值 |
|------|-----|
| 文件 | `prompts/poultry_ammonia_analysis.yaml` |
| 场景 | `poultry_ammonia` |
| 输入 | 氨气数据 + CO2 + 光照时长 |
| 输出 | 环境质量评估 + 原因 + 处置建议 |
| 质量要求 | ≥50 字，包含 3 个必需章节 |

### 3.4 家禽死亡率异常分析

| 字段 | 值 |
|------|-----|
| 文件 | `prompts/poultry_mortality_analysis.yaml` |
| 场景 | `poultry_mortality` |
| 输入 | 死亡数 + 采食量 + 饮水量 + 趋势 |
| 输出 | 风险评估 + 原因分析 + 应急处置 |
| 质量要求 | ≥50 字，包含 3 个必需章节 |

### 3.5 家禽产蛋下降分析

| 字段 | 值 |
|------|-----|
| 文件 | `prompts/poultry_egg_drop_analysis.yaml` |
| 场景 | `poultry_egg_drop` |
| 输入 | 产蛋量 + 蛋重 + 料蛋比 |
| 输出 | 性能评估 + 原因 + 改善建议 |
| 质量要求 | ≥50 字，包含 3 个必需章节 |

---

## 四、质量校验机制

### 4.1 校验规则

| 规则 | 说明 | 扣分 |
|------|------|------|
| 最小长度 | 输出低于 `min_length` 字符 | -0.3 |
| 必需章节 | 缺少 `required_sections` 中任一章节 | -0.2/章 |
| 禁止模式 | 包含 `forbidden_patterns` 中任一模式 | -0.3 |
| 空回复 | AI 返回为空 | 直接 0 分 |

### 4.2 质量评分

- **1.0**：完美通过所有校验
- **0.7-0.9**：有轻微问题（如缺少一个章节）
- **0.4-0.6**：有明显问题（如输出过短）
- **0.0-0.3**：严重问题（如空回复、包含禁止内容）

### 4.3 质量日志

每次 AI 调用自动写入 `ai_call_log` 表：

```sql
SELECT prompt_id, quality_score, latency_ms, tokens_in, tokens_out
FROM ai_call_log
ORDER BY id DESC LIMIT 10;
```

---

## 五、调用链路

```
用户上传数据
  → 工作流引擎触发场景
    → 加载 Prompt 模板（prompts/*.yaml）
    → 渲染模板变量（{{avg}}, {{max}}, ...）
    → 调用 DeepSeek API（带计时）
    → 质量校验（required_sections / min_length / forbidden_patterns）
    → 写入 ai_call_log（Prompt + 输出 + Token + 耗时 + 质量评分）
    → 返回分析结果
```

---

## 六、迭代指南

### 修改 Prompt

1. 编辑 `prompts/<场景>.yaml`
2. 更新 `version` 字段（如 1.0.0 → 1.1.0）
3. 重启后端生效（模板有缓存）

### 新增场景

1. 创建 `prompts/<新场景>.yaml`
2. 在 `deepseek_ai.py` 中添加 `analyze_<新场景>()` 函数
3. 在工作流模板中引用新场景

### 查看调用日志

```python
from demo_app.deepseek_ai import get_ai_log, get_ai_stats

# 查看最近 20 条日志
logs = get_ai_log(limit=20)

# 查看统计
stats = get_ai_stats()
# {"total_calls": 15, "avg_quality": 0.85, "avg_latency": 1200, ...}
```
