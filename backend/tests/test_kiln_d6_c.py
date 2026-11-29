"""kiln-06 丙（争用假绿）：双扫描争窑，后到者败绩留痕，匣行与快照唯一。"""
from __future__ import annotations

import threading

from app.db import 连接
from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 色差扫描 as 色差扫描服
from app.services import 旁路 as 旁路服


def _装一窑() -> None:
    确保种子()
    坯批服.新建(
        {"编号": "BP-D6C", "釉系": "钧红", "泥料": "紫金土", "件数": 6}
    )
    工艺服.新建(
        {
            "编号": "CRV-D6C",
            "名称": "d6c钧峰",
            "峰值温度": 1280,
            "保温分钟": 30,
            "升温斜率": 3.0,
            "最低硬度": 6.8,
        }
    )
    入窑服.装载(
        {
            "编号": "IN-D6C",
            "坯批编号": "BP-D6C",
            "工艺编号": "CRV-D6C",
            "窑位": "窑位-d6c",
            "实测峰值": 1281,
        }
    )


def test_同入窑编号双扫后到败绩匣行唯一():
    _装一窑()
    成: list[dict] = []
    败: list[str] = []
    屏障 = threading.Barrier(2)

    def 扫() -> None:
        屏障.wait()
        try:
            成.append(色差扫描服.扫描({"入窑编号": "IN-D6C", "色差": 3.3}))
        except ValueError as exc:
            败.append(str(exc))

    t1 = threading.Thread(target=扫)
    t2 = threading.Thread(target=扫)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert len(成) == 1
    assert len(败) == 1
    # 匣枚举：同键只许一行（粉饰双行在此被钉死）
    匣s = 旁路服.列匣("IN-D6C")
    assert len(匣s) == 1
    conn = 连接()
    try:
        快照数 = conn.execute(
            "SELECT COUNT(*) FROM 色差扫描 WHERE 入窑编号=?", ("IN-D6C",)
        ).fetchone()[0]
        assert 快照数 == 1
        争痕 = conn.execute(
            "SELECT COUNT(*) FROM 操作痕 WHERE 动作='色差复扫拒' AND 对象=?",
            ("IN-D6C",),
        ).fetchone()[0]
        assert 争痕 == 1
    finally:
        conn.close()
    assert 入窑服.详情("IN-D6C")["状态"] == "旁路"
