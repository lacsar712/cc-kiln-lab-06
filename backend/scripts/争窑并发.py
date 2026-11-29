#!/usr/bin/env python3
"""kiln-06 争窑压测：双席同入窑编号并发色差扫描。

断言：后到者败绩、旁路匣行唯一、色差快照唯一、争用痕留一条。
用独立临时库，不碰工作库；请以 `python3 -I scripts/争窑并发.py` 运行。
"""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import threading

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app.db as db  # noqa: E402
from app.services import 入窑 as 入窑服  # noqa: E402
from app.services import 坯批 as 坯批服  # noqa: E402
from app.services import 工艺 as 工艺服  # noqa: E402
from app.services import 色差扫描 as 色差扫描服  # noqa: E402
from app.services import 旁路 as 旁路服  # noqa: E402

入窑编号 = "IN-RACE-01"


def 备库() -> None:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="kiln-race-")) / "data"
    tmp.mkdir()
    os.environ["数据目录"] = str(tmp)
    db.数据目录 = tmp
    db.库路径 = tmp / "窑火.db"
    db.初始化库()
    坯批服.新建({"编号": "BP-RACE", "釉系": "钧红", "泥料": "紫金土", "件数": 6})
    工艺服.新建(
        {
            "编号": "CRV-RACE",
            "名称": "争窑峰",
            "峰值温度": 1280,
            "保温分钟": 30,
            "升温斜率": 3.0,
            "最低硬度": 6.8,
        }
    )
    入窑服.装载(
        {
            "编号": 入窑编号,
            "坯批编号": "BP-RACE",
            "工艺编号": "CRV-RACE",
            "窑位": "窑位-争窑",
            "实测峰值": 1281,
        }
    )


def main() -> int:
    备库()
    成: list[dict] = []
    败: list[str] = []
    屏障 = threading.Barrier(2)

    def 扫() -> None:
        屏障.wait()
        try:
            成.append(色差扫描服.扫描({"入窑编号": 入窑编号, "色差": 3.3}))
        except ValueError as exc:
            败.append(str(exc))

    ts = [threading.Thread(target=扫), threading.Thread(target=扫)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    断言 = [
        ("恰一席扫描成功", len(成) == 1),
        ("后到者败绩一条", len(败) == 1),
        ("旁路匣行唯一", len(旁路服.列匣(入窑编号)) == 1),
        ("色差快照唯一", len(色差扫描服.首扫入匣集()) == 1),
        ("入窑改态旁路", 入窑服.详情(入窑编号)["状态"] == "旁路"),
    ]
    conn = db.连接()
    try:
        痕 = conn.execute(
            "SELECT COUNT(*) FROM 操作痕 WHERE 动作='色差复扫拒' AND 对象=?",
            (入窑编号,),
        ).fetchone()[0]
    finally:
        conn.close()
    断言.append(("争用痕留一条", 痕 == 1))

    ok = True
    for 名, 过 in 断言:
        print(f"[{'PASS' if 过 else 'FAIL'}] {名}")
        ok = ok and 过
    if 败:
        print("后到败绩信息：", 败[0])
    print("争窑结果：", "全断言通过" if ok else "存在失败断言")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
