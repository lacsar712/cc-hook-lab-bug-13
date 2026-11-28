from __future__ import annotations
from app.db import 连接
from app.services.时间 import 此刻
from app.services import 投递


def 作废(事件号: str, 原因: str = "人工作废") -> dict:
    t = 此刻()
    conn = 连接()
    try:
        dl = conn.execute("SELECT * FROM 死信 WHERE 事件号=?", (事件号,)).fetchone()
        if not dl:
            raise ValueError("不在死信匣")
        if dl["状态"] != "待处置":
            raise ValueError("死信已处置")
        conn.execute("UPDATE 死信 SET 状态=? WHERE 事件号=?", ("已作废", 事件号))
        conn.execute("UPDATE 事件 SET 状态=?, 更新时=? WHERE 事件号=?", ("已作废", t, 事件号))
        conn.execute("INSERT INTO 操作留痕(时刻,操作,事件号,详情) VALUES (?,?,?,?)",
                     (t, "死信作废", 事件号, 原因))
        conn.commit()
        return dict(conn.execute("SELECT * FROM 死信 WHERE 事件号=?", (事件号,)).fetchone())
    finally:
        conn.close()


def 重投(事件号: str) -> dict:
    t = 此刻()
    conn = 连接()
    try:
        dl = conn.execute("SELECT * FROM 死信 WHERE 事件号=?", (事件号,)).fetchone()
        if not dl:
            raise ValueError("不在死信匣")
        if dl["状态"] != "待处置":
            raise ValueError("死信已处置")
        conn.execute("UPDATE 死信 SET 状态=? WHERE 事件号=?", ("已重投", 事件号))
        conn.execute("UPDATE 事件 SET 状态=?, 更新时=? WHERE 事件号=?", ("待投", t, 事件号))
        conn.execute("INSERT INTO 操作留痕(时刻,操作,事件号,详情) VALUES (?,?,?,?)",
                     (t, "死信重投", 事件号, "回待投"))
        conn.commit()
    finally:
        conn.close()
    return 投递.投递一次(事件号)


def 列表():
    from app.services import 签名目录
    return 签名目录.死信列表()


def 应晋升(超时标记: int, 失败次数: int = 0, 最大: int = 3) -> bool:
    """死信晋升口径：超时即晋升；未超时但重试耗尽同样晋升。

    入参超时标记必须来自与真实耗时同口径的物化判定，反旗影子值不得入此判定。
    """
    if int(超时标记) == 1:
        return True
    return int(失败次数) >= int(最大)


def 晋升对账(事件号: str) -> dict:
    """联查耗时与布尔：物化读集合自身必须账实一致；再揪出写反的影子归档标记。

    - 物化集合（超时判定表）：标记 == (耗时 > 限额)，不符即账实相反；
    - 影子集合（tinv_archive_* 只读归档里的反旗）：若与同事件真值相反，记为不符。
    """
    conn = 连接()
    try:
        物化行 = conn.execute(
            "SELECT * FROM 超时判定 WHERE 事件号=? ORDER BY 判定时 DESC", (事件号,)
        ).fetchall()
        不符 = []
        for r in 物化行:
            真值 = 1 if float(r["耗时秒"]) > float(r["限额秒"]) else 0
            if int(r["超时标记"]) != 真值:
                不符.append({
                    "尝试号": r["尝试号"], "来源": "物化判定",
                    "耗时秒": r["耗时秒"], "限额秒": r["限额秒"],
                    "标记": int(r["超时标记"]), "应为": 真值,
                })
        # 影子反旗：只认归档轨里的布尔影子键（archive_shadow_*）；
        # 说明文字、拒绝回刷留痕等非影子键不参与对账。
        影子 = conn.execute(
            "SELECT 键,值 FROM 投递元 WHERE 键 LIKE 'tinv_archive_shadow_%'"
        ).fetchall()
        最新真值 = int(物化行[0]["超时标记"]) if 物化行 else None
        for s in 影子:
            try:
                影子值 = int(str(s["值"]).strip())
            except ValueError:
                continue
            if 影子值 not in (0, 1) or 最新真值 is None:
                continue
            if 影子值 != 最新真值:
                不符.append({
                    "尝试号": None, "来源": "影子归档",
                    "键": s["键"], "标记": 影子值, "应为": 最新真值,
                })
        return {
            "事件号": 事件号,
            "物化条数": len(物化行),
            "不符条数": len(不符),
            "标记与耗时一致": len(不符) == 0,
            "不符明细": 不符,
        }
    finally:
        conn.close()
