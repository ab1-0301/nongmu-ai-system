#!/usr/bin/env python3
"""
农牧AI系统 — Demo演示脚本

演示流程：
1. 系统概览（首页）
2. 数据上传与管理（工作台）
3. 场景智能分析（一键分析）
4. 工作流执行与报告（分析报告）
5. Agent进化面板（渐进式验证）

使用方式：
    python3 demo_script.py
"""

import requests
import json
import time
import sys
from datetime import datetime

# 配置
BASE_URL = "http://127.0.0.1:8081"
DEMO_USER = "admin"
DEMO_PASS = "admin123"

class DemoRunner:
    def __init__(self):
        self.base = BASE_URL
        self.token = None
        self.headers = None
        
    def log(self, step, msg, status="info"):
        icons = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌", "step": "🔹"}
        print(f"{icons.get(status, '  ')} [{step}] {msg}")
    
    def login(self):
        """Step 0: 登录"""
        self.log("准备", "正在登录系统...")
        try:
            r = requests.post(f"{self.base}/api/auth/login", 
                            json={"username": DEMO_USER, "password": DEMO_PASS},
                            timeout=5)
            if r.status_code == 200:
                self.token = r.json()["access_token"]
                self.headers = {"Authorization": f"Bearer {self.token}"}
                self.log("准备", f"登录成功，用户：{DEMO_USER}", "success")
                return True
            else:
                self.log("准备", f"登录失败：{r.text}", "error")
                return False
        except Exception as e:
            self.log("准备", f"连接失败：{e}", "error")
            return False
    
    def step1_overview(self):
        """Step 1: 系统概览"""
        self.log("1/5", "系统概览 — 获取系统状态")
        
        # 健康检查
        r = requests.get(f"{self.base}/api/health", timeout=5)
        health = r.json()
        self.log("1/5", f"系统版本：{health['version']}, 状态：{health['status']}", "success")
        
        # 数据统计
        r = requests.get(f"{self.base}/api/dashboard/stats", headers=self.headers, timeout=5)
        stats = r.json()
        self.log("1/5", f"数据量：{stats.get('total_records', 0)} 条记录", "info")
        self.log("1/5", f"工作流：{stats.get('total_workflows', 0)} 个模板", "info")
        self.log("1/5", f"运行次数：{stats.get('total_runs', 0)} 次", "info")
        
        print()
        input("按 Enter 继续下一步...")
        print()
    
    def step2_data_management(self):
        """Step 2: 数据管理"""
        self.log("2/5", "数据管理 — 查看数据源")
        
        r = requests.get(f"{self.base}/api/data/sources", headers=self.headers, timeout=5)
        sources = r.json()
        
        self.log("2/5", f"共 {len(sources)} 个数据集：", "info")
        for s in sources[:5]:
            self.log("2/5", f"  • {s['name']}: {s['files']} 个文件", "info")
        
        print()
        input("按 Enter 继续下一步...")
        print()
    
    def step3_analysis(self):
        """Step 3: 场景分析"""
        self.log("3/5", "场景智能分析 — 开始分析")
        
        self.log("3/5", "正在提取场景指纹...", "step")
        self.log("3/5", "正在匹配工作流...", "step")
        self.log("3/5", "正在执行分析...", "step")
        
        try:
            r = requests.post(f"{self.base}/api/agents/analyze", 
                            headers=self.headers, 
                            json={"dataset": "pig"},
                            timeout=120)
            
            if r.status_code == 200:
                result = r.json()
                if result.get("success"):
                    self.log("3/5", "分析完成！", "success")
                    self.log("3/5", f"  匹配场景：{result.get('match', {}).get('scene_id', 'N/A')}", "info")
                    self.log("3/5", f"  匹配工作流：{result.get('match', {}).get('workflow_id', 'N/A')}", "info")
                    self.log("3/5", f"  任务数：{result.get('run', {}).get('total_tasks', 0)}", "info")
                    self.log("3/5", f"  运行ID：{result.get('run', {}).get('run_id', 'N/A')}", "info")
                else:
                    self.log("3/5", f"分析失败：{result.get('message', '未知错误')}", "warning")
            else:
                self.log("3/5", f"请求失败：{r.status_code}", "error")
        except Exception as e:
            self.log("3/5", f"分析异常：{e}", "error")
        
        print()
        input("按 Enter 继续下一步...")
        print()
    
    def step4_reports(self):
        """Step 4: 查看报告"""
        self.log("4/5", "分析报告 — 查看运行记录")
        
        r = requests.get(f"{self.base}/api/dashboard/run-history?limit=5", 
                        headers=self.headers, timeout=5)
        history = r.json()
        
        self.log("4/5", f"最近 {len(history)} 条运行记录：", "info")
        for h in history[:3]:
            self.log("4/5", f"  • {h.get('workflow_name', '?')} - 闭环率: {h.get('close_rate', 0)}%", "info")
        
        # 获取最新报告
        r = requests.get(f"{self.base}/api/dashboard/reports/latest", 
                        headers=self.headers, timeout=5)
        if r.status_code == 200:
            report = r.json()
            self.log("4/5", f"最新报告：{report.get('workflow_name', 'N/A')}", "success")
            self.log("4/5", f"  闭环率：{report.get('close_rate', 0)}%", "info")
            self.log("4/5", f"  报告文件：{report.get('report_file', 'N/A')}", "info")
        
        print()
        input("按 Enter 继续下一步...")
        print()
    
    def step5_agent_evolution(self):
        """Step 5: Agent进化"""
        self.log("5/5", "Agent进化 — 查看进化状态")
        
        # Agent状态
        r = requests.get(f"{self.base}/api/agents/status", headers=self.headers, timeout=5)
        if r.status_code == 200:
            status = r.json()
            self.log("5/5", f"工具数量：{len(status.get('tools', []))}", "info")
            self.log("5/5", f"场景库：{status.get('scenes_count', 0)} 个", "info")
            self.log("5/5", f"进化次数：{status.get('evolution_count', 0)}", "info")
        
        # 场景库
        r = requests.get(f"{self.base}/api/agents/scenes", headers=self.headers, timeout=5)
        if r.status_code == 200:
            scenes = r.json()
            self.log("5/5", f"已注册场景：{scenes.get('total', 0)} 个", "info")
            for s in scenes.get('scenes', [])[:3]:
                self.log("5/5", f"  • {s.get('livestock', '?')} · {s.get('season', '?')}: 评分 {s.get('score', 0)}", "info")
        
        print()
        self.log("完成", "Demo演示完成！", "success")
        print()
    
    def run(self):
        """运行完整Demo"""
        print("=" * 60)
        print("  农牧AI智能分析与流程编排系统 — Demo演示")
        print("=" * 60)
        print()
        
        # 登录
        if not self.login():
            print("\n❌ 登录失败，请检查后端服务是否运行")
            return False
        
        print()
        print("演示流程：")
        print("  1. 系统概览（首页）")
        print("  2. 数据管理（工作台）")
        print("  3. 场景分析（一键分析）")
        print("  4. 分析报告（运行记录）")
        print("  5. Agent进化（进化面板）")
        print()
        input("按 Enter 开始演示...")
        print()
        
        # 执行演示步骤
        self.step1_overview()
        self.step2_data_management()
        self.step3_analysis()
        self.step4_reports()
        self.step5_agent_evolution()
        
        print("=" * 60)
        print("  演示完成！")
        print("=" * 60)
        print()
        print("系统访问地址：http://127.0.0.1:8081")
        print()
        
        return True


if __name__ == "__main__":
    demo = DemoRunner()
    success = demo.run()
    sys.exit(0 if success else 1)
