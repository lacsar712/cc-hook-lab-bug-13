"""失败测甲（近本）：超时却标未超时——投递把布尔写反。

复现夹具键：失败投递样例（载荷摘要含“超时”的慢单）。
骨签：超时标记必须与真实耗时一致。
本测只允许复现，不替代码改标签；先见红，再准拨旗。
"""
import os
import tempfile
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("夹具目录", str(_ROOT / "fixtures"))

from app import seed
from app.db import 连接
from app.services import 入队, 投递, 夹具, 签名目录


@pytest.fixture(autouse=True)
def _独立库(tmp_path, monkeypatch):
    # 每条用例钉住独立临时库，杜绝进程级 env 串库
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    seed.初始化库()


def _物化判定(尝试号: str):
    conn = 连接()
    try:
        return conn.execute(
            "SELECT * FROM 超时判定 WHERE 尝试号=?", (尝试号,)
        ).fetchone()
    finally:
        conn.close()


def test_夹具键_超时却标未超时_反红():
    """复现夹具键：失败投递样例里的超时单，标记必须是超时(1)，而非未超时(0)。"""
    体 = 夹具.读取("失败投递样例")
    慢单 = next(x for x in 体["事件"] if "超时" in str(x["载荷摘要"]))
    ev = 入队.建事件(慢单)
    r = 投递.投递一次(ev["事件号"], 强制失败=True)

    # 纯函数层面：真实耗时 9.0 秒，超过 3.0 秒限额 → 必须判超时
    assert 投递.写入超时标记(9.0) == 1
    assert 投递.写入超时标记(0.2) == 0

    # 物化层面：超时结论收成一行物化结果，且与真实耗时同口径
    行 = _物化判定(r["尝试号"])
    assert 行 is not None, "超时结论未物化：没有按尝试号落库的判定行"
    assert float(行["耗时秒"]) > float(行["限额秒"]), "真实耗时未超限额，夹具前提不成立"
    assert int(行["超时标记"]) == 1, "超时却标未超时：反旗仍在"

    # 展示层面：投递列表里的尝试说明必须写出真实耗时与标记，且口径一致
    流水 = [x for x in 签名目录.投递列表() if x["尝试号"] == r["尝试号"]][0]
    说明 = str(流水["说明"])
    assert "耗时9.0" in 说明, "详情未写出真实耗时"
    assert "超时" in 说明 and "未超时" not in 说明, "详情把超时写成了未超时"


def test_按时完成不被标超时_反红():
    """反向口径：耗时 0.2 秒的按时单，标记必须为未超时(0)，详情同口径。"""
    ev = 入队.建事件({"事件类型": "invoice.paid", "端点键": "ep-billing",
                      "载荷摘要": "ontime-a", "优先级": "普通"})
    r = 投递.投递一次(ev["事件号"])
    assert r["状态"] == "成功"
    行 = _物化判定(r["尝试号"])
    assert 行 is not None
    assert float(行["耗时秒"]) <= float(行["限额秒"])
    assert int(行["超时标记"]) == 0, "按时完成却被标超时：反值仍在"
    说明 = str([x for x in 签名目录.投递列表() if x["尝试号"] == r["尝试号"]][0]["说明"])
    assert "耗时0.2" in 说明 and "未超时" in 说明
