#!/usr/bin/env python3
"""农牧AI — 统一数据接入层 (Data Ingestion Gateway)

支持三种数据源统一接入:
1. CSV 文件导入 (批量)
2. 传感器模拟推送 (逐条/批量, JSON/MQTT 风格)
3. 人工记录录入 (Web/CLI)

所有数据统一标准化为 EnvironmentReading / FeedingRecord / AlertRecord,
写入标准化的 data/ 目录。
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

# ── 路径 ──
U300 = "/Users/sudai/Projects/农牧AI系统"
STAGING = os.path.join(U300, "data", "staging")


def _now_iso():
    return dt.datetime.now().isoformat(timespec="seconds")


def _safe_mkdir(p):
    os.makedirs(p, exist_ok=True)


# ── 标准化数据模型 ──
@dataclass
class EnvironmentReading:
    """统一环境读数模型"""
    ingestion_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    source_type: str = "unknown"  # csv / sensor / manual
    source_id: str = ""
    ingested_at: str = field(default_factory=_now_iso)

    date: str = ""
    farm_id: str = ""
    barn_id: str = ""
    livestock: str = "pig"

    # 通用环境字段
    temp_out_c: float = 0.0
    rh_out_pct: float = 0.0
    wind_out_m_s: float = 0.0
    rain_mm: float = 0.0
    temp_in_c: float = 0.0
    rh_in_pct: float = 0.0
    ammonia_ppm: float = 0.0
    heat_index_proxy: float = 0.0

    # 家禽特有字段
    co2_ppm: Optional[float] = None
    light_hours: Optional[float] = None

    def to_flat_dict(self) -> dict:
        d = asdict(self)
        return {k: v for k, v in d.items() if k != "__pydantic_initialised__"}


@dataclass
class FeedingRecord:
    """统一饲喂记录模型"""
    ingestion_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    source_type: str = "unknown"
    source_id: str = ""
    ingested_at: str = field(default_factory=_now_iso)

    date: str = ""
    farm_id: str = ""
    barn_id: str = ""
    livestock: str = "pig"

    feed_kg: float = 0.0
    water_l: float = 0.0

    # 家禽特有
    mortality_count: Optional[float] = None
    egg_production: Optional[int] = None
    avg_egg_weight_g: Optional[float] = None
    feed_conversion_g_per_egg: Optional[float] = None

    def to_flat_dict(self) -> dict:
        d = asdict(self)
        return {k: v for k, v in d.items()}


class DataGateway:
    """统一数据接入网关"""

    def __init__(self):
        _safe_mkdir(STAGING)

    # ── 安全类型转换 ──
    @staticmethod
    def _safe_float(value, default=0.0):
        """安全转换为float，空字符串或None返回默认值"""
        if value is None or value == '':
            return default
        try:
            return float(value)
        except (ValueError, TypeError):
            return default

    @staticmethod
    def _safe_int(value, default=None):
        """安全转换为int，空字符串或None返回默认值"""
        if value is None or value == '':
            return default
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return default

    # ── CSV 文件导入 ──
    def import_csv(self, csv_path: str, record_type: str,
                   farm_id: str = "", barn_id: str = "",
                   livestock: str = "pig") -> list:
        """从 CSV 导入并标准化。

        Args:
            csv_path: CSV 文件路径
            record_type: "environment" | "feeding" | "alerts"
            farm_id: 覆盖 farm_id（CSV 中无此字段时使用）
            barn_id: 覆盖 barn_id
            livestock: 畜种
        """
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"CSV not found: {csv_path}")

        records = []
        with open(csv_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if record_type == "environment":
                    rec = EnvironmentReading(
                        source_type="csv", source_id=os.path.basename(csv_path),
                        date=row.get("date", ""),
                        farm_id=row.get("farm_id", farm_id),
                        barn_id=row.get("barn_id", barn_id),
                        livestock=livestock,
                        temp_out_c=self._safe_float(row.get("temp_out_c")),
                        rh_out_pct=self._safe_float(row.get("rh_out_pct")),
                        wind_out_m_s=self._safe_float(row.get("wind_out_m_s")),
                        rain_mm=self._safe_float(row.get("rain_mm")),
                        temp_in_c=self._safe_float(row.get("temp_in_c")),
                        rh_in_pct=self._safe_float(row.get("rh_in_pct")),
                        ammonia_ppm=self._safe_float(row.get("ammonia_ppm")),
                        heat_index_proxy=self._safe_float(row.get("heat_index_proxy", row.get("thvi"))),
                        co2_ppm=self._safe_float(row.get("co2_ppm")) if row.get("co2_ppm") else None,
                        light_hours=self._safe_float(row.get("light_hours")) if row.get("light_hours") else None,
                    )
                elif record_type == "feeding":
                    rec = FeedingRecord(
                        source_type="csv", source_id=os.path.basename(csv_path),
                        date=row.get("date", ""),
                        farm_id=row.get("farm_id", farm_id),
                        barn_id=row.get("barn_id", barn_id),
                        livestock=livestock,
                        feed_kg=self._safe_float(row.get("feed_kg")),
                        water_l=self._safe_float(row.get("water_l")),
                        mortality_count=self._safe_float(row.get("mortality_count")) if row.get("mortality_count") else None,
                        egg_production=self._safe_int(row.get("egg_production")) if row.get("egg_production") else None,
                        avg_egg_weight_g=self._safe_float(row.get("avg_egg_weight_g")) if row.get("avg_egg_weight_g") else None,
                    )
                else:
                    continue
                records.append(rec)

        self._save_staging(records, record_type)
        print(f"[CSV导入] {record_type}: {len(records)} 条 → {STAGING}")
        return records

    # ── 传感器模拟推送 ──
    def push_sensor(self, data: dict, livestock: str = "pig") -> EnvironmentReading:
        """模拟传感器实时推送一条环境读数。

        data 格式: {date, farm_id, barn_id, temp_in_c, rh_in_pct, ammonia_ppm, [co2_ppm], [light_hours]}
        """
        rec = EnvironmentReading(
            source_type="sensor", source_id=f"sensor-{data.get('barn_id', 'unknown')}",
            date=data.get("date", dt.date.today().isoformat()),
            farm_id=data.get("farm_id", ""), barn_id=data.get("barn_id", ""),
            livestock=livestock,
            temp_in_c=float(data.get("temp_in_c", 0)),
            rh_in_pct=float(data.get("rh_in_pct", 0)),
            ammonia_ppm=float(data.get("ammonia_ppm", 0)),
            co2_ppm=float(data["co2_ppm"]) if data.get("co2_ppm") not in (None, "") else None,
            light_hours=float(data["light_hours"]) if data.get("light_hours") not in (None, "") else None,
        )
        self._save_staging([rec], "environment")
        return rec

    def push_sensor_batch(self, records: list[dict], livestock: str = "pig") -> list[EnvironmentReading]:
        """批量推送传感器读数"""
        return [self.push_sensor(r, livestock) for r in records]

    # ── 人工记录录入 ──
    def manual_entry(self, record_type: str, data: dict, livestock: str = "pig") -> Any:
        """人工录入一条记录。

        record_type: "environment" | "feeding" | "alert"
        """
        data["source_type"] = "manual"
        data["source_id"] = f"manual-{_now_iso()}"
        data["livestock"] = livestock

        if record_type == "environment":
            rec = EnvironmentReading(**{k: v for k, v in data.items()
                                         if k in EnvironmentReading.__dataclass_fields__})
        elif record_type == "feeding":
            rec = FeedingRecord(**{k: v for k, v in data.items()
                                    if k in FeedingRecord.__dataclass_fields__})
        else:
            raise ValueError(f"Unknown type: {record_type}")

        self._save_staging([rec], record_type)
        print(f"[人工录入] {record_type}: 1 条 → {STAGING}")
        return rec

    # ── 标准化输出 ──
    def standardize(self, records: list, target_dir: str,
                    filename: str = "standardized.csv") -> str:
        """将标准化记录输出为 CSV (合并到已有文件)。"""
        os.makedirs(target_dir, exist_ok=True)
        out_path = os.path.join(target_dir, filename)

        existing = []
        if os.path.exists(out_path):
            with open(out_path, newline="", encoding="utf-8") as f:
                existing = list(csv.DictReader(f))

        # 合并: 基于 (date, farm_id, barn_id, source_type) 去重
        seen = {(r.get("date"), r.get("farm_id"), r.get("barn_id"), r.get("source_type"))
                for r in existing}
        new_rows = []
        for rec in records:
            d = rec.to_flat_dict()
            key = (d.get("date"), d.get("farm_id"), d.get("barn_id"), d.get("source_type"))
            if key not in seen:
                new_rows.append(d)
                seen.add(key)

        all_rows = existing + new_rows
        if all_rows:
            headers = list(all_rows[0].keys())
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=headers)
                w.writeheader()
                for r in all_rows:
                    w.writerow(r)

        print(f"[标准化] {len(new_rows)} 新记录 → {out_path} (总 {len(all_rows)})")
        return out_path

    def _save_staging(self, records: list, record_type: str):
        """保存到暂存区"""
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(STAGING, f"{record_type}_{stamp}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump([r.to_flat_dict() for r in records], f, ensure_ascii=False, indent=2)


# ── Demo ──
if __name__ == "__main__":
    gw = DataGateway()

    # 1. CSV 导入
    print("=== CSV 导入 ===")
    pig_csv = os.path.join(U300, "data", "demo_farm", "environment_readings_daily.csv")
    env_recs = gw.import_csv(pig_csv, "environment", livestock="pig")
    print(f"  生猪环境: {len(env_recs)} 条")

    poultry_csv = os.path.join(U300, "data", "demo_poultry", "feeding_daily.csv")
    feed_recs = gw.import_csv(poultry_csv, "feeding",
                               farm_id="FARM-POULTRY-001", barn_id="BARN-P001",
                               livestock="poultry")
    print(f"  家禽饲喂: {len(feed_recs)} 条")

    # 2. 传感器模拟
    print("\n=== 传感器推送 ===")
    sensor = gw.push_sensor({
        "date": "2024-02-01", "farm_id": "FARM-001", "barn_id": "BARN-001",
        "temp_in_c": 22.5, "rh_in_pct": 68, "ammonia_ppm": 18.2
    }, livestock="pig")
    print(f"  推送: {sensor.ingestion_id} {sensor.date} NH3={sensor.ammonia_ppm}")

    # 3. 人工录入
    print("\n=== 人工录入 ===")
    manual = gw.manual_entry("feeding", {
        "date": "2024-02-01", "farm_id": "FARM-001", "barn_id": "BARN-001",
        "feed_kg": 1150.0, "water_l": 2800.0
    }, livestock="pig")
    print(f"  录入: {manual.ingestion_id} feed={manual.feed_kg}kg")

    print("\n✅ 统一数据接入层就绪")
