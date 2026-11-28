import os
import sqlite3
from pathlib import Path

夹具目录 = Path(os.environ.get("夹具目录", Path(__file__).resolve().parent.parent.parent / "fixtures"))


def _库路径() -> Path:
    # 每次连接都解析数据目录：测试会用独立临时目录隔离各用例库，不能在导入时固化
    目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
    return 目录 / "投递台.db"


def 连接() -> sqlite3.Connection:
    库路径 = _库路径()
    库路径.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(库路径, timeout=5.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    # 双会话并发写时排队等锁，而不是立刻抛 locked；争用下也不允许互相覆盖
    c.execute("PRAGMA busy_timeout = 5000")
    return c
