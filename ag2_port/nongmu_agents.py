#!/usr/bin/env python3
"""农牧AI · AG2 多Agent 场景自适应进化系统

基于 AG2 GroupChat 架构:
  - SceneDetector: 场景指纹提取 + 漂移检测
  - EvolutionAgent: 工作流生成/变异 + 优化提案
  - Evaluator: 运行评估 + 评分

用法:
  python3 ag2_port/nongmu_agents.py          # 交互式
  python3 ag2_port/nongmu_agents.py --demo   # 演示进化
"""
from __future__ import annotations

import csv, json, math, os, re, sys, time, sqlite3
import datetime as dt
from copy import deepcopy
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

# ── 路径 ──
U300 = os.environ.get("NONGMU_ROOT", "/Users/sudai/projects/农牧AI系统")
sys.path.insert(0, U300)
sys.path.insert(0, os.path.join(U300, "demo_app"))

DATA_ROOT = os.path.join(U300, "data")
TEMPLATE_DIR = os.path.join(U300, "workflow_templates")
SCENE_DB_PATH = os.path.join(U300, "data", "scene_db.sqlite")
DEMO_APP = os.path.join(U300, "demo_app")

DATA_SOURCES = {
    "pig": os.path.join(DATA_ROOT, "demo_farm"),
    "pig_multi": os.path.join(DATA_ROOT, "demo_farm_multi"),
    "poultry": os.path.join(DATA_ROOT, "demo_poultry"),
}

# ── DeepSeek 配置 ──
def _load_ds_config():
    config_path = os.path.expanduser("~/.hermes/config.yaml")
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    model = "deepseek-chat"
    base_url = "https://api.deepseek.com"
    if os.path.exists(config_path):
        with open(config_path) as f:
            content = f.read()
        m = re.search(r'base_url:\s*https://api\.deepseek\.com\s*\n\s*api_key:\s*(\S+)', content)
        if m: api_key = m.group(1)
        mm = re.search(r'base_url:\s*https://api\.deepseek\.com[\s\S]*?model:\s*(\S+)', content)
        if mm: model = mm.group(1)
    return {"model": model, "api_key": api_key, "base_url": base_url}

DS = _load_ds_config()
# 用非reasoning模型避免兼容性问题
DS["model"] = "deepseek-chat"
LLM_CONFIG = {"config_list": [DS], "temperature": 0.3}


# ═══════════════════════════════════════════════
# 业务逻辑 (复用我们的核心代码)
# ═══════════════════════════════════════════════

def _read_csv(path: str) -> list[dict]:
    if not os.path.exists(path): return []
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def _compute_stats(rows: list[dict]) -> dict:
    numeric_fields = set()
    for r in rows[:1]:
        for k, v in r.items():
            try: float(v); numeric_fields.add(k)
            except: pass
    stats = {}
    for field in numeric_fields:
        vals = [float(r[field]) for r in rows if r.get(field)]
        if vals:
            n = len(vals); avg = sum(vals)/n
            stats[field] = {"avg": round(avg,2), "max": round(max(vals),2),
                           "min": round(min(vals),2), "std": round(math.sqrt(sum((x-avg)**2 for x in vals)/n),2)}
    return stats

def _compute_trend(rows: list[dict], field: str) -> str:
    vals = [float(r[field]) for r in rows if r.get(field)]
    if len(vals) < 7: return "stable"
    mid = len(vals)//2
    a, b = sum(vals[:mid])/mid, sum(vals[mid:])/(len(vals)-mid)
    if a == 0: return "stable"
    pct = (b-a)/a*100
    return "rising" if pct > 10 else "falling" if pct < -10 else "stable"

def _infer_season(t: float) -> str:
    if t < 5: return "winter"
    if t < 15: return "spring"
    if t < 28: return "summer"
    return "autumn"

def _infer_risk(am_avg, am_trend, am_vol, hi_avg, temp, hum) -> str:
    score = 0
    if am_avg > 14: score += 3
    elif am_avg > 10: score += 1
    if am_trend == "rising": score += 2
    if am_vol > 0.3: score += 1
    if hi_avg > 8: score += 2
    if temp > 28 and hum > 75: score += 2
    return "high_risk" if score >= 5 else "attention" if score >= 2 else "normal"


# ── SceneDB (保持不变) ──
class SceneDB:
    def __init__(self, db_path=SCENE_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        with sqlite3.connect(db_path) as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS scenes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, scene_id TEXT UNIQUE,
                    dataset TEXT, livestock TEXT, season TEXT, risk_profile TEXT,
                    fingerprint TEXT, workflow_id TEXT, generation_method TEXT,
                    score REAL DEFAULT 0, close_rate REAL DEFAULT 0,
                    times_used INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS optimization_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, opt_id TEXT UNIQUE,
                    dataset TEXT, scene_id TEXT, status TEXT DEFAULT 'pending',
                    drift_summary TEXT, changes TEXT, suggested_workflow_id TEXT,
                    old_workflow_id TEXT, estimated_effect TEXT,
                    user_decision TEXT, decided_at TEXT, result_score REAL,
                    created_at TEXT DEFAULT (datetime('now'))
                );
            """)

    def register(self, scene_id, fingerprint, workflow_id, method="manual"):
        now = dt.datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as c:
            c.execute("""INSERT OR REPLACE INTO scenes
                (scene_id,dataset,livestock,season,risk_profile,fingerprint,
                 workflow_id,generation_method,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (scene_id, fingerprint.get("dataset",""), fingerprint.get("livestock",""),
                 fingerprint.get("season",""), fingerprint.get("risk_profile",""),
                 json.dumps(fingerprint,ensure_ascii=False), workflow_id, method, now, now))

    def find_exact(self, fp):
        with sqlite3.connect(self.db_path) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute("SELECT * FROM scenes WHERE dataset=? AND livestock=? AND season=? ORDER BY score DESC LIMIT 3",
                           (fp.get("dataset",""), fp.get("livestock",""), fp.get("season",""))).fetchall()
        if not rows: return None
        best, best_sim = None, 0
        for r in rows:
            stored = json.loads(r["fingerprint"])
            sim = _cosine(fp, stored)
            if sim > best_sim: best_sim = sim; best = dict(r)
        return best if best and best_sim > 0.85 else None

    def find_nearest(self, fp, thresh=0.5):
        with sqlite3.connect(self.db_path) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute("SELECT * FROM scenes WHERE livestock=? ORDER BY score DESC LIMIT 10",
                           (fp.get("livestock",""),)).fetchall()
        best, best_sim = None, 0
        for r in rows:
            stored = json.loads(r["fingerprint"])
            sim = _cosine(fp, stored)
            if sim > best_sim: best_sim = sim; best = dict(r)
        return best if best and best_sim > thresh else None

    def list_all(self, limit=50):
        with sqlite3.connect(self.db_path) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute("SELECT scene_id,livestock,season,workflow_id,score,times_used FROM scenes ORDER BY score DESC LIMIT ?",(limit,)).fetchall()
        return [dict(r) for r in rows]

    def record_opt(self, opt_id, dataset, scene_id, summary, changes, old_wf="", est=""):
        with sqlite3.connect(self.db_path) as c:
            c.execute("""INSERT OR REPLACE INTO optimization_history
                (opt_id,dataset,scene_id,status,drift_summary,changes,old_workflow_id,estimated_effect)
                VALUES(?,?,?,'pending',?,?,?,?)""",
                (opt_id, dataset, scene_id, summary, json.dumps(changes,ensure_ascii=False), old_wf, est))

    def decide_opt(self, opt_id, decision):
        now = dt.datetime.now().isoformat()
        status = "approved" if decision == "accept" else "rejected"
        with sqlite3.connect(self.db_path) as c:
            c.execute("UPDATE optimization_history SET status=?,user_decision=?,decided_at=? WHERE opt_id=?",
                     (status, decision, now, opt_id))
            c.row_factory = sqlite3.Row
            row = c.execute("SELECT * FROM optimization_history WHERE opt_id=?",(opt_id,)).fetchone()
        return dict(row) if row else None

    def pending_opts(self, limit=20):
        with sqlite3.connect(self.db_path) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute("SELECT * FROM optimization_history WHERE status='pending' ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
        return [dict(r) for r in rows]

    def opt_history(self, limit=50):
        with sqlite3.connect(self.db_path) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute("SELECT * FROM optimization_history ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
        return [dict(r) for r in rows]


def _cosine(a, b):
    num_k = ["temp_avg","humidity_avg","ammonia_avg","ammonia_volatility"]
    cat_k = ["livestock","season","ammonia_trend","risk_profile"]
    dot = sum(float(a.get(k,0))*float(b.get(k,0)) for k in num_k)
    na = sum(float(a.get(k,0))**2 for k in num_k)
    nb = sum(float(b.get(k,0))**2 for k in num_k)
    for k in cat_k:
        m = 1.0 if a.get(k)==b.get(k) else 0.0
        dot += m; na += 1; nb += 1
    return dot/(math.sqrt(na)*math.sqrt(nb)) if na and nb else 0


# ═══════════════════════════════════════════════
# AG2 多Agent 系统
# ═══════════════════════════════════════════════

from autogen import ConversableAgent, GroupChat, GroupChatManager

# 全局 SceneDB
scene_db = SceneDB()


def extract_scene_fingerprint(dataset: str = "pig") -> dict:
    """从数据集提取场景指纹"""
    data_dir = DATA_SOURCES.get(dataset)
    if not data_dir: return {"error": f"数据集不存在: {dataset}"}
    env_path = os.path.join(data_dir, "environment_readings_daily.csv")
    if not os.path.exists(env_path): return {"error": "环境数据文件不存在"}
    
    rows = _read_csv(env_path)
    if not rows: return {"error": "数据为空"}
    
    headers = list(rows[0].keys())
    livestock = "poultry" if "co2_ppm" in headers else "pig"
    stats = _compute_stats(rows)
    
    am = stats.get("ammonia_ppm",{})
    temp = stats.get("temp_in_c",{})
    hum = stats.get("rh_in_pct",{})
    hi_field = "thvi" if livestock=="poultry" else "heat_index_proxy"
    hi = stats.get(hi_field,{})
    
    am_avg = am.get("avg",0); am_std = am.get("std",0)
    trend = _compute_trend(rows, "ammonia_ppm")
    season = _infer_season(temp.get("avg",0))
    
    return {
        "dataset": dataset, "livestock": livestock, "season": season,
        "num_records": len(rows),
        "temp_avg": temp.get("avg",0), "temp_max": temp.get("max",0), "temp_min": temp.get("min",0),
        "humidity_avg": hum.get("avg",0),
        "ammonia_avg": round(am_avg,1), "ammonia_max": am.get("max",0),
        "ammonia_trend": trend,
        "ammonia_volatility": round(am_std/max(am_avg,0.01),3),
        "heat_index_avg": hi.get("avg",0), "heat_index_max": hi.get("max",0),
        "risk_profile": _infer_risk(am_avg, trend, am_std/max(am_avg,0.01), hi.get("avg",0), temp.get("avg",0), hum.get("avg",0)),
        "extracted_at": dt.datetime.now().isoformat(),
    }


def detect_scene_drift(dataset: str = "pig") -> dict:
    """检测场景漂移 + 生成优化提案"""
    fp = extract_scene_fingerprint(dataset)
    if "error" in fp: return fp
    
    existing = scene_db.find_exact(fp)
    if not existing: existing = scene_db.find_nearest(fp, 0.4)
    if not existing: return {"status": "no_baseline", "message": "场景库中无匹配场景"}
    
    stored_fp = json.loads(existing["fingerprint"])
    changes = []; drift_score = 0
    
    comparisons = [
        ("氨气均值(ppm)", "ammonia_avg", 3, 15), ("氨气最大(ppm)", "ammonia_max", 5, 20),
        ("温度均值(°C)", "temp_avg", 3, 10), ("湿度均值(%)", "humidity_avg", 5, 10),
        ("热应激指数", "heat_index_avg", 2, 10),
    ]
    for label, field, thr, w in comparisons:
        old_v = stored_fp.get(field, 0); new_v = fp.get(field, 0)
        if old_v==0 and new_v==0: continue
        if old_v==0: old_v=new_v
        pct = abs(new_v-old_v)/max(abs(old_v),0.01)*100
        if pct > thr:
            changes.append({"field":label, "old":round(old_v,1), "new":round(new_v,1),
                          "change_pct":round(pct,1), "direction":"↑" if new_v>old_v else "↓"})
            drift_score += w
    
    if stored_fp.get("ammonia_trend") != fp.get("ammonia_trend"):
        changes.append({"field":"氨气趋势","old":stored_fp.get("ammonia_trend","?"),
                       "new":fp.get("ammonia_trend"),"change_pct":100,"direction":"⚠️"})
        drift_score += 15
    if stored_fp.get("risk_profile") != fp.get("risk_profile"):
        changes.append({"field":"风险等级","old":stored_fp.get("risk_profile","?"),
                       "new":fp.get("risk_profile"),"change_pct":100,"direction":"⚠️"})
        drift_score += 20
    
    if drift_score < 10:
        return {"status": "stable", "drift_score": drift_score, "message": "场景稳定，无需优化"}
    
    opt_id = f"opt-{int(time.time())}"
    summary = f"{len(changes)}项指标显著变化,漂移评分{drift_score}"
    scene_db.record_opt(opt_id, dataset, existing["scene_id"], summary, changes,
                       old_wf=existing.get("workflow_id",""),
                       est=f"预估检出率提升~{min(drift_score,30)}%")
    
    return {"status": "drift_detected", "opt_id": opt_id, "drift_score": drift_score,
            "dataset": dataset, "changes": changes, "summary": summary,
            "current_workflow": existing.get("workflow_id",""),
            "message": f"优化提案已生成: {opt_id}, 待审批"}


def list_scenes() -> dict:
    scenes = scene_db.list_all(50)
    return {"total": len(scenes), "scenes": scenes}


def get_optimizations() -> dict:
    pending = scene_db.pending_opts(20)
    return {"pending": len(pending), "items": pending}


# ═══════════════════════════════════════════════
# 构建 AG2 Agents
# ═══════════════════════════════════════════════

def build_agents(interactive=False):
    """构建 AG2 GroupChat 多Agent系统
    Args:
        interactive: True=需要人类输入, False=完全自动
    """
    
    # Agent 1: SceneDetector — 场景检测 + 漂移分析
    scene_detector = ConversableAgent(
        name="SceneDetector",
        system_message="""你是农牧AI场景检测专家。你可以:
1. 调用 extract_scene_fingerprint(dataset) 提取场景指纹
2. 调用 detect_scene_drift(dataset) 检测场景漂移
3. 调用 list_scenes() 查看已知场景库
4. 调用 get_optimizations() 查看优化提案

当用户要求分析数据时，先用 extract_scene_fingerprint 提取指纹，
再用 detect_scene_drift 对比历史。给出清晰的报告。
用中文回复，简洁专业。""",
        llm_config=LLM_CONFIG,
        human_input_mode="NEVER",
        function_map={
            "extract_scene_fingerprint": extract_scene_fingerprint,
            "detect_scene_drift": detect_scene_drift,
            "list_scenes": list_scenes,
            "get_optimizations": get_optimizations,
        },
    )
    
    # 注册工具 schema 给 LLM 看
    scene_detector.register_for_llm(name="extract_scene_fingerprint",
                                     description="从指定数据集提取场景指纹（温度/氨气/趋势/风险等）")(
        extract_scene_fingerprint)
    scene_detector.register_for_llm(name="detect_scene_drift",
                                     description="检测当前数据与历史场景的漂移，生成优化提案")(
        detect_scene_drift)
    scene_detector.register_for_llm(name="list_scenes",
                                     description="查看所有已注册的场景库")(
        list_scenes)
    scene_detector.register_for_llm(name="get_optimizations",
                                     description="查看待审批和历史的优化提案")(
        get_optimizations)
    
    # Agent 2: EvolutionAgent — 工作流生成 + 进化
    evolution_agent = ConversableAgent(
        name="EvolutionAgent",
        system_message="""你是农牧AI进化专家。当SceneDetector发现场景漂移后，你负责:
1. 判断是否需要生成新工作流模板
2. 建议优化参数（阈值调整、新增节点等）
3. 评估优化效果预估

你可以调用 analyze_evolution_needs(changes_json, current_workflow) 来分析进化需求。
用中文回复，给出具体可执行的优化建议。""",
        llm_config=LLM_CONFIG,
        human_input_mode="NEVER",
    )
    
    def analyze_evolution(changes_json: str, current_workflow: str = "") -> dict:
        """分析进化需求并给出建议"""
        try: changes = json.loads(changes_json)
        except: changes = []
        return {
            "action": "mutate" if changes else "keep",
            "suggestions": [
                f"调整{c['field']}阈值: {c['old']}→{c['new']}" for c in changes
            ][:5],
            "estimated_improvement": f"检出率预计提升{min(len(changes)*8, 30)}%",
            "current_workflow": current_workflow,
        }
    
    evolution_agent.register_for_llm(name="analyze_evolution_needs",
                                      description="分析漂移变化，给出进化建议")(
        analyze_evolution)
    evolution_agent._function_map = {"analyze_evolution_needs": analyze_evolution}
    
    # Agent 3: Evaluator — 运行验证
    evaluator = ConversableAgent(
        name="Evaluator",
        system_message="""你是农牧AI验证专家。当新的工作流模板生成后，你负责:
1. 运行模板并收集效果数据
2. 对比新旧模板的检出率/误报率
3. 给出是否采纳的建议

你可以调用 run_workflow_evaluation(workflow_id, dataset) 来运行验证。
用中文回复，给出数据驱动的决策建议。""",
        llm_config=LLM_CONFIG,
        human_input_mode="NEVER",
    )
    
    def run_evaluation(workflow_id: str, dataset: str = "pig") -> dict:
        """运行工作流评估"""
        from workflow_engine import WorkflowEngine
        engine = WorkflowEngine()
        try:
            engine.load_by_id(workflow_id)
            result = engine.run()
        except Exception as e:
            return {"error": str(e)}
        
        total = result.get("total_tasks", 0)
        closed = result.get("closed", 0)
        close_rate = result.get("close_rate", 0)
        score = round(close_rate * 0.5 + min(total/10, 1)*30 + 20, 1)
        
        return {
            "workflow_id": workflow_id, "total_tasks": total, "closed": closed,
            "close_rate": close_rate, "score": score,
            "grade": "A" if score>80 else "B" if score>60 else "C" if score>40 else "D",
        }
    
    evaluator.register_for_llm(name="run_workflow_evaluation",
                                description="运行工作流模板并评估效果")(
        run_evaluation)
    evaluator._function_map = {"run_workflow_evaluation": run_evaluation}
    
    # 用户代理
    human_mode = "ALWAYS" if interactive else "NEVER"
    user_proxy = ConversableAgent(
        name="User",
        system_message="你代表用户，提出分析需求和审批决策。",
        llm_config=False,
        human_input_mode=human_mode,
        code_execution_config=False,
        default_auto_reply="继续。请给出最终结论。" if not interactive else "",
    )
    
    # GroupChat
    groupchat = GroupChat(
        agents=[user_proxy, scene_detector, evolution_agent, evaluator],
        messages=[],
        max_round=12,
        speaker_selection_method="auto",
    )
    
    manager = GroupChatManager(groupchat=groupchat, llm_config=LLM_CONFIG)
    
    return user_proxy, manager, scene_detector, evolution_agent, evaluator


# ═══════════════════════════════════════════════
# 演示
# ═══════════════════════════════════════════════

def demo():
    """运行 AG2 多Agent 场景进化演示"""
    print("=" * 60)
    print("🐄 农牧AI · AG2 多Agent 场景自适应进化系统")
    print("=" * 60)
    
    # 1. 直接调用工具展示
    print("\n📊 Step 1: 场景提取")
    fp = extract_scene_fingerprint("pig")
    print(f"  畜种: {fp['livestock']}, 季节: {fp['season']}")
    print(f"  温度: {fp['temp_avg']}°C, 氨气: {fp['ammonia_avg']}ppm")
    print(f"  趋势: {fp['ammonia_trend']}, 风险: {fp['risk_profile']}")
    
    print("\n🔍 Step 2: 漂移检测")
    drift = detect_scene_drift("pig")
    print(f"  状态: {drift['status']}")
    if drift['status'] == 'drift_detected':
        print(f"  漂移评分: {drift['drift_score']}")
        for c in drift.get('changes', []):
            print(f"    {c['field']}: {c['old']} {c['direction']} {c['new']} ({c['change_pct']}%)")
    else:
        print(f"  {drift.get('message', '无变化')}")
    
    print("\n📚 Step 3: 场景库")
    scenes = list_scenes()
    for s in scenes['scenes'][:5]:
        print(f"  {s['scene_id'][:30]} → {s['workflow_id']} (⭐{s['score']})")
    
    print("\n📋 Step 4: 优化提案")
    opts = get_optimizations()
    print(f"  待审批: {opts['pending']} 个")
    for o in opts['items'][:3]:
        print(f"  {o['opt_id']}: {o['drift_summary'][:60]} [{o['status']}]")
    
    print("\n" + "=" * 60)
    print("✅ AG2 多Agent系统就绪!")
    print("=" * 60)
    print("\n💡 启动交互式 GroupChat:")
    print("  python3 ag2_port/nongmu_agents.py --chat")
    print("  然后输入: 分析 pig 数据集的氨气情况")


def chat_demo():
    """交互式 GroupChat 演示"""
    user_proxy, manager, *_ = build_agents()
    
    print("=" * 60)
    print("🐄 农牧AI · AG2 GroupChat 多Agent对话")
    print("  输入消息让Agent协作分析")
    print("  输入 'quit' 退出")
    print("=" * 60)
    
    message = input("\n你: ").strip()
    while message != "quit":
        if message:
            user_proxy.initiate_chat(
                manager,
                message=message,
                clear_history=False,
            )
        message = input("\n你: ").strip()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--chat":
        chat_demo()
    else:
        demo()
