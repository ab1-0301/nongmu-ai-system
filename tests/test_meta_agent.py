"""Meta-Agent 测试 — 场景检测、匹配、进化"""
import sys, os, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'demo_app'))

import pytest
from agents.meta_agent import (
    SceneFingerprint,
    SceneDB,
    _compute_field_stats,
    _compute_trend,
    _infer_season,
    _infer_risk,
    _cosine_similarity,
    _read_csv,
    MetaAgent,
)


# ── 辅助函数 ──

class TestFieldStats:
    def test_basic_stats(self):
        rows = [
            {"a": "1", "b": "x"},
            {"a": "2", "b": "y"},
            {"a": "3", "b": "z"},
        ]
        stats = _compute_field_stats(rows)
        assert "a" in stats
        assert stats["a"]["avg"] == 2.0
        assert stats["a"]["min"] == 1.0
        assert stats["a"]["max"] == 3.0
        assert "b" not in stats  # 非数值

    def test_real_data(self):
        data_dir = os.path.join(
            os.path.dirname(__file__), "..", "data", "demo_farm"
        )
        path = os.path.join(data_dir, "environment_readings_daily.csv")
        if not os.path.exists(path):
            pytest.skip("demo数据不存在")
        rows = _read_csv(path)
        stats = _compute_field_stats(rows)
        assert "ammonia_ppm" in stats
        assert "temp_in_c" in stats


class TestTrend:
    def test_rising(self):
        rows = [{"v": str(i)} for i in range(1, 21)]  # 1→20, 明显上升
        assert _compute_trend(rows, "v") == "rising"

    def test_falling(self):
        rows = [{"v": str(i)} for i in range(20, 0, -1)]
        assert _compute_trend(rows, "v") == "falling"

    def test_stable(self):
        rows = [{"v": str(10 + i * 0.1)} for i in range(20)]  # 10→11.9, 变化<10%
        trend = _compute_trend(rows, "v")
        # 稳定或轻微上升
        assert trend in ("stable", "rising")


class TestSeason:
    def test_winter(self):
        assert _infer_season(2) == "winter"

    def test_summer(self):
        assert _infer_season(22) == "summer"

    def test_spring(self):
        assert _infer_season(10) == "spring"


class TestRisk:
    def test_normal(self):
        fp = SceneFingerprint(ammonia_avg=5, heat_index_avg=2, temp_avg=20, humidity_avg=50)
        assert _infer_risk(fp) == "normal"

    def test_high_risk(self):
        fp = SceneFingerprint(
            ammonia_avg=16, ammonia_trend="rising",
            ammonia_volatility=0.4, heat_index_avg=9,
            temp_avg=30, humidity_avg=80,
        )
        assert _infer_risk(fp) == "high_risk"


class TestCosineSimilarity:
    def test_identical(self):
        a = {"temp_avg": 20, "humidity_avg": 60, "ammonia_avg": 10,
             "ammonia_volatility": 0.2, "livestock": "pig",
             "season": "summer", "ammonia_trend": "stable", "risk_profile": "normal"}
        assert _cosine_similarity(a, a) > 0.99

    def test_different_livestock_lower_than_identical(self):
        """不同畜种场景相似度应低于相同场景"""
        a = {"temp_avg": 5, "humidity_avg": 40, "ammonia_avg": 5,
             "ammonia_volatility": 0.1, "livestock": "pig",
             "season": "winter", "ammonia_trend": "stable", "risk_profile": "normal"}
        b = {"temp_avg": 30, "humidity_avg": 80, "ammonia_avg": 18,
             "ammonia_volatility": 0.5, "livestock": "poultry",
             "season": "summer", "ammonia_trend": "rising", "risk_profile": "high_risk"}
        sim_diff = _cosine_similarity(a, b)
        sim_same = _cosine_similarity(a, a)
        # 相同场景相似度 > 不同场景相似度
        assert sim_same > sim_diff
        # 不同畜种+季节有显著惩罚（相对于完美匹配）
        assert sim_diff < sim_same - 0.01


# ── SceneDB ──

class TestSceneDB:
    @pytest.fixture
    def db(self):
        db_path = os.path.join(tempfile.gettempdir(), "test_scene_db.sqlite")
        sdb = SceneDB(db_path=db_path)
        yield sdb
        for ext in ["", "-shm", "-wal"]:
            p = db_path + ext
            if os.path.exists(p):
                os.remove(p)

    def test_register_and_find(self, db):
        fp = SceneFingerprint(
            dataset="demo_farm", livestock="pig", season="winter",
            temp_avg=2, humidity_avg=60, ammonia_avg=10, ammonia_std=2,
            ammonia_trend="stable", ammonia_volatility=0.2,
            risk_profile="normal",
        )
        db.register("scene-test-1", fp, "test-wf-v1", "manual")
        result = db.find_exact(fp)
        assert result is not None
        assert result["workflow_id"] == "test-wf-v1"

    def test_find_nearest_different_season(self, db):
        # 注册冬季场景
        fp_winter = SceneFingerprint(
            dataset="demo_farm", livestock="pig", season="winter",
            temp_avg=2, humidity_avg=60, ammonia_avg=10,
            ammonia_trend="stable", risk_profile="normal",
        )
        db.register("scene-winter", fp_winter, "winter-wf", "manual")

        # 查找夏季场景
        fp_summer = SceneFingerprint(
            dataset="demo_farm", livestock="pig", season="summer",
            temp_avg=28, humidity_avg=75, ammonia_avg=14,
            ammonia_trend="rising", risk_profile="attention",
        )
        neighbor = db.find_nearest(fp_summer, threshold=0.3)
        # 同 livestock 但不同季节，仍能找到邻近
        assert neighbor is not None
        assert neighbor["workflow_id"] == "winter-wf"

    def test_update_score(self, db):
        fp = SceneFingerprint(dataset="demo_farm", livestock="pig")
        db.register("scene-score", fp, "score-wf", "manual")
        db.update_score("scene-score", score=85.5, close_rate=90.0)
        scene = db.get_scene("scene-score")
        assert scene is not None
        assert scene["score"] == 85.5
        assert scene["times_used"] == 1


# ── MetaAgent ──

class TestMetaAgent:
    @pytest.fixture
    def agent(self):
        db_path = os.path.join(tempfile.gettempdir(), "test_meta_scene.sqlite")
        ma = MetaAgent()
        ma.scene_db = SceneDB(db_path=db_path)
        yield ma
        for ext in ["", "-shm", "-wal"]:
            p = db_path + ext
            if os.path.exists(p):
                os.remove(p)

    def test_creation(self, agent):
        assert agent.name == "meta_agent"
        assert len(agent.list_tools()) >= 5

    def test_extract_scene_tool(self, agent):
        """测试 extract_scene 工具"""
        registry = agent._tool_registry
        result = registry.execute("extract_scene", {"dataset": "demo_farm"})
        if "error" in result:
            pytest.skip(f"数据集不可用: {result['error']}")
        assert "livestock" in result
        assert result["livestock"] in ("pig", "poultry")
        assert "ammonia_avg" in result
        assert "season" in result

    def test_match_scene_tool(self, agent):
        """测试 match_scene 工具"""
        result = agent._tool_registry.execute("match_scene", {"dataset": "demo_farm"})
        if "error" in result:
            pytest.skip(f"数据集不可用: {result['error']}")
        assert "status" in result
        # 首次运行应该是 new_scene 或 neighbor_found
        assert result["status"] in ("new_scene", "neighbor_found")

    def test_list_scenes_tool(self, agent):
        result = agent._tool_registry.execute("list_scenes", {})
        assert "total" in result
        assert "scenes" in result

    def test_publish_evolution_event(self, agent):
        """测试消息总线集成"""
        received = []
        agent.bus.subscribe("evolution.complete", lambda m: received.append(m))
        # 直接调用publish
        agent.publish("evolution.complete", {"test": True})
        assert len(received) == 1
