"""kiln-06 色差扫描闸（方案甲）。

超阈首扫即坑进窑火快照表并写入旁路匣、改入窑/坯批状态，同一事务；
快照表以入窑编号为主键，拒回刷、拒复扫；复扫后到者败绩且留争用痕。
读面只露出首扫入匣集，与正式出窑检簿分册，禁同次联查。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from app.db import 连接, 初始化库
from app.services import 入窑 as 入窑服
from app.services import 旁路 as 旁路服
from app.services import 窑规 as 窑规服


def 色差判定(色差: float, 色差上限: float | None = None) -> dict:
    """色差判定单一出口：超阈/未超阈，旁注随判定产出，杜绝把超阈影标绿。"""
    初始化库()
    上限 = float(色差上限 if 色差上限 is not None else 窑规服.浮值("最高色差", 2.5))
    值 = float(色差)
    超 = 值 > 上限
    return {
        "色差": 值,
        "色差上限": 上限,
        "判定": "色差超阈" if 超 else "未超阈",
        "原因": (
            f"色差超阈入旁路匣：实测{值}＞窑规{上限}"
            if 超
            else f"色差未超阈：实测{值}≤窑规{上限}"
        ),
    }


def 扫描(payload: dict) -> dict:
    """色差扫描：未超阈放行（留合格窗口）；超阈首扫入匣+快照+改态，复扫拒。"""
    初始化库()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    色差 = float(payload.get("色差") or 0)
    if not 入窑编号:
        raise ValueError("入窑编号必填")
    判 = 色差判定(色差)
    if 判["判定"] == "未超阈":
        return {"入窑编号": 入窑编号, **判, "入匣": False}

    批 = 入窑服.详情(入窑编号)
    if not 批:
        raise ValueError("入窑批不存在")

    现 = datetime.now().isoformat(timespec="seconds")
    匣编号 = f"BX-CD-{入窑编号}"
    conn = 连接()
    try:
        if conn.execute(
            "SELECT 1 FROM 色差扫描 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone():
            conn.execute(
                "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
                ("色差复扫拒", 入窑编号, f"复扫色差{色差}，首扫已入匣", 现),
            )
            conn.commit()
            raise ValueError("该入窑批色差已首扫入匣，禁复扫回刷")
        try:
            conn.execute(
                "INSERT INTO 色差扫描(入窑编号,色差,色差上限,原因,匣编号,扫于) "
                "VALUES (?,?,?,?,?,?)",
                (入窑编号, 判["色差"], 判["色差上限"], 判["原因"], 匣编号, 现),
            )
            conn.execute(
                "INSERT INTO 旁路匣(编号,入窑编号,原因,入匣于,状态,备注) "
                "VALUES (?,?,?,?,?,?)",
                (匣编号, 入窑编号, 判["原因"], 现, "待处置", "色差扫描自动入匣"),
            )
        except sqlite3.IntegrityError:
            # 并发双扫：唯一索引/主键冲突，后到者败绩留痕
            conn.rollback()
            conn.execute(
                "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
                ("色差复扫拒", 入窑编号, f"并发复扫色差{色差}，争窑后到败绩", 现),
            )
            conn.commit()
            raise ValueError("该入窑批色差已首扫入匣，禁复扫回刷")
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("旁路", 入窑编号))
        conn.execute(
            "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("旁路", 批["坯批编号"])
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("色差扫描入匣", 入窑编号, 判["原因"], 现),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "入窑编号": 入窑编号,
        **判,
        "入匣": True,
        "匣编号": 匣编号,
        "快照": 快照详情(入窑编号),
    }


def 首扫入匣集() -> list[dict]:
    """方案甲读面：窑火快照只露出首扫入匣集。"""
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT * FROM 色差扫描 ORDER BY 扫于 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 快照详情(入窑编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT * FROM 色差扫描 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 已首扫(入窑编号: str) -> bool:
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 1 FROM 色差扫描 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        return bool(row)
    finally:
        conn.close()


def 列超阈入匣原因() -> list[dict]:
    """旁路面板用：色差超阈匣行原因，单独读快照簿，不联入窑簿。"""
    return 首扫入匣集()


def 断言未超阈入匣(入窑编号: str) -> None:
    """色差闸：已首扫入匣者禁止再走合格贯验。"""
    if 已首扫(入窑编号) or 旁路服.是否已旁路(入窑编号):
        raise ValueError("色差超阈已入旁路匣，禁止再贯验亮合格")
