"""失败测乙（近本摆毕）：晋升对账把写反的影子标记误标成与耗时一致——旗红。

切流账册形态：超时结论物化、锁指纹、拒回刷；死信晋升改读与真实耗时一致的读集合。
对账要联查耗时与布尔，账实不能相反。
"""
import os
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("夹具目录", str(_ROOT / "fixtures"))

from app import seed
from app.db import 连接
from app.services import 入队, 投递, 死信
from app.services import tinv, tinv_cutover


@pytest.fixture(autouse=True)
def _独立库(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    seed.初始化库()


def test_晋升对账_影子反标记不得判为一致_旗红():
    """写反的影子标记（真值为超时，影子写 0）对账必须见红，不得误判一致。"""
    ev = 入队.建事件({"事件类型": "hook.slow.fail", "端点键": "ep-audit",
                      "载荷摘要": "gateway=超时", "优先级": "紧急"})
    r = 投递.投递一次(ev["事件号"], 强制失败=True)
    assert r["事件状态"] == "死信", "超时失败单应凭真值晋升死信"

    对账 = 死信.晋升对账(ev["事件号"])
    assert 对账["事件号"] == ev["事件号"]
    # 账实：物化标记与真实耗时口径一致
    assert 对账["标记与耗时一致"] is True, "正确修复后，物化集合自身必须账实一致"
    assert 对账["不符条数"] == 0

    # 注入一条写反的影子标记，对账必须把它揪出来，而不是误标成一致
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 投递元(键,值) VALUES (?,?)",
            (f"tinv_archive_shadow_{ev['事件号']}", "0"),
        )
        conn.commit()
    finally:
        conn.close()
    影子对账 = 死信.晋升对账(ev["事件号"])
    assert 影子对账["不符条数"] >= 1, "写反的影子标记被误标成与耗时一致：假绿"
    assert 影子对账["标记与耗时一致"] is False


def test_切流账册_锁指纹且拒反值回刷_旗红():
    """切流形态：读引用切到 cutover_book，指纹锁定后拒绝把反布尔回刷进读集合。"""
    rep = tinv_cutover.锁指纹(ref_id=7, note="超时标记拨正")
    assert rep["active_read"] == "cutover_book"
    fp = rep["cutover_fp"]
    assert fp and fp != "stale-fp", "切流指纹仍是占位 stale-fp"
    assert tinv.active_read_ref() == "cutover_book"
    assert tinv.reject_refresh() is True

    # 回刷反值必须被拒：读集合里的真值不允许被写反的布尔覆盖
    ok = tinv_cutover.拒回刷写({"超时标记": 0, "真实耗时": 9.0})
    assert ok is False
    snap = tinv.snapshot()
    assert snap["truth"] == "超时已亮", "反值回刷成功，旗又反了"
    assert snap["active_read"] == "cutover_book"
    assert tinv.cutover_fp() == fp, "指纹被回刷挪动"


def test_重试耗尽的按时失败单也能晋升():
    """死信晋升不能只认超时旗：按时但连续失败、重试耗尽同样要进死信（护主链）。"""
    ev = 入队.建事件({"事件类型": "x.fail", "端点键": "ep-billing",
                      "载荷摘要": "ontime-but-fail", "优先级": "普通"})
    eid = ev["事件号"]
    last = None
    for _ in range(5):
        last = 投递.投递一次(eid, 强制失败=True)
        if last.get("事件状态") == "死信":
            break
    assert last["事件状态"] == "死信"
    对账 = 死信.晋升对账(eid)
    assert 对账["不符条数"] == 0
