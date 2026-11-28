"""失败测丙（远本摆毕）：窗内两单写同一条超时标记，反值互相覆盖——写红。

双写两轨形态：写反的标记拖入只读归档轨；活旗轨按尝试号物化，各写各的不覆盖；
死信晋升改读与真实耗时一致的读集合。用双会话并发写标记复现争用。
"""
import os
import threading
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("夹具目录", str(_ROOT / "fixtures"))

from app import seed
from app.db import 连接
from app.services import 入队, 投递, 死信
from app.services import tinv, tinv_dualwrite


@pytest.fixture(autouse=True)
def _独立库(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    seed.初始化库()


def _判定行(尝试号: str):
    conn = 连接()
    try:
        return conn.execute(
            "SELECT * FROM 超时判定 WHERE 尝试号=?", (尝试号,)
        ).fetchone()
    finally:
        conn.close()


def test_窗内两单并发写_反值不互相覆盖_写红():
    """双会话同时投递：超时单与按时单各写各的物化判定，互不覆盖。"""
    慢 = 入队.建事件({"事件类型": "hook.slow.fail", "端点键": "ep-billing",
                     "载荷摘要": "gateway=超时", "优先级": "紧急"})
    快 = 入队.建事件({"事件类型": "invoice.paid", "端点键": "ep-billing",
                     "载荷摘要": "ontime-c", "优先级": "普通"})
    结果 = {}
    栅栏 = threading.Barrier(2)

    def 跑(键, 事件号, 强制):
        栅栏.wait()
        for _ in range(3):  # 撞锁时重试，掩盖不了“互相覆盖”这类逻辑伤
            try:
                结果[键] = 投递.投递一次(事件号, 强制失败=强制)
                return
            except Exception as e:  # pragma: no cover - 仅锁竞争时发生
                结果[键] = {"错误": str(e)}

    t1 = threading.Thread(target=跑, args=("慢", 慢["事件号"], True))
    t2 = threading.Thread(target=跑, args=("快", 快["事件号"], False))
    t1.start(); t2.start(); t1.join(); t2.join()

    assert "错误" not in 结果["慢"], 结果["慢"]
    assert "错误" not in 结果["快"], 结果["快"]

    慢判 = _判定行(结果["慢"]["尝试号"])
    快判 = _判定行(结果["快"]["尝试号"])
    assert 慢判 is not None and 快判 is not None, "物化判定缺行：争用下丢写"
    assert 慢判["尝试号"] != 快判["尝试号"]
    assert int(慢判["超时标记"]) == 1 and float(慢判["耗时秒"]) > float(慢判["限额秒"]), (
        "超时单的标记被覆盖成未超时")
    assert int(快判["超时标记"]) == 0 and float(快判["耗时秒"]) <= float(快判["限额秒"]), (
        "按时单的标记被覆盖成超时")
    assert 结果["慢"]["事件状态"] == "死信"
    assert 结果["快"]["事件状态"] == "已投递", "按时完成被静默推进死信"


def test_双写两轨_反旗进只读归档_活旗读真值_写红():
    """反旗影子值只允许进 archive 只读轨；live_flag 活旗与真实耗时一致。"""
    rep = tinv_dualwrite.立活旗归档反旗(note="双写两轨拨正")
    assert rep["active_read"] == "live_flag"
    assert rep["live_flag"], "活旗未立"
    assert rep["archive_count"] >= 1, "反旗未拖入只读归档轨"
    assert tinv.active_read_ref() == "live_flag"

    # 归档轨只许读不许写：再写反值不能改动活旗
    conn = 连接()
    try:
        归档键 = [r["键"] for r in conn.execute(
            "SELECT 键 FROM 投递元 WHERE 键 LIKE 'tinv_archive_%'").fetchall()]
        assert 归档键, "归档轨为空"
    finally:
        conn.close()
    ok = tinv_dualwrite.写归档("archive_tamper", "0")
    assert ok is False, "只读归档轨被写入"
    snap = tinv.snapshot()
    assert snap["aligned"] is True
    assert snap["truth"] == "超时已亮"

    # 死信晋升对账读的是活旗读集合，归档里的反影子不参与晋升判定
    慢 = 入队.建事件({"事件类型": "hook.slow.fail", "端点键": "ep-audit",
                     "载荷摘要": "gateway=超时", "优先级": "紧急"})
    r = 投递.投递一次(慢["事件号"], 强制失败=True)
    assert r["事件状态"] == "死信"
    assert 死信.晋升对账(慢["事件号"])["不符条数"] == 0
