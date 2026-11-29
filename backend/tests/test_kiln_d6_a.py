"""kiln-06 甲（窑火假绿）：色差超阈扫描必须自动入旁路匣并改态，超阈泥坯不得继续亮合格。"""
from __future__ import annotations

import pytest

from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 旁路 as 旁路服
from app.services import 统计 as 统计服
from app.services import 色差扫描 as 色差扫描服
from app.services import 贯验 as 贯验服


def _装一窑() -> None:
    确保种子()
    坯批服.新建(
        {"编号": "BP-D6A", "釉系": "钧红", "泥料": "紫金土", "件数": 6}
    )
    工艺服.新建(
        {
            "编号": "CRV-D6A",
            "名称": "d6a钧峰",
            "峰值温度": 1280,
            "保温分钟": 30,
            "升温斜率": 3.0,
            "最低硬度": 6.8,
        }
    )
    入窑服.装载(
        {
            "编号": "IN-D6A",
            "坯批编号": "BP-D6A",
            "工艺编号": "CRV-D6A",
            "窑位": "窑位-d6a",
            "实测峰值": 1281,
        }
    )


def test_超阈扫描自动入匣并改态():
    _装一窑()
    果 = 色差扫描服.扫描({"入窑编号": "IN-D6A", "色差": 3.2})
    assert 果["判定"] == "色差超阈"
    # 旁路匣：同一入窑编号恰好一行，原因可读出「色差超阈」
    匣s = 旁路服.列匣("IN-D6A")
    assert len(匣s) == 1
    assert "色差超阈" in 匣s[0]["原因"]
    # 入窑簿与坯批改态，不再悬挂在合格窗口
    assert 入窑服.详情("IN-D6A")["状态"] == "旁路"
    assert 坯批服.详情("BP-D6A")["状态"] == "旁路"
    # 窑火快照表露出首扫入匣集（方案甲读面）
    首扫 = 色差扫描服.首扫入匣集()
    assert any(r["入窑编号"] == "IN-D6A" for r in 首扫)
    snap = 色差扫描服.快照详情("IN-D6A")
    assert snap is not None
    assert snap["色差"] == pytest.approx(3.2)


def test_超阈泥坯不得再亮合格():
    _装一窑()
    色差扫描服.扫描({"入窑编号": "IN-D6A", "色差": 3.2})
    # 即便递一份好看的硬度/色差，也禁止再走出窑贯验合格
    with pytest.raises(ValueError):
        贯验服.提交(
            {"编号": "CK-D6A", "入窑编号": "IN-D6A", "硬度": 7.5, "色差": 1.0}
        )
    assert 贯验服.详情("CK-D6A") is None


def test_超阈入匣点亮齐套灯琥珀():
    _装一窑()
    assert 统计服.水位()["齐套灯"] == "绿"
    色差扫描服.扫描({"入窑编号": "IN-D6A", "色差": 3.2})
    w = 统计服.水位()
    assert w["齐套灯"] == "琥珀"
    assert w["色差超阈入匣"] >= 1


def test_未超阈扫描不入匣合格窗口保留():
    _装一窑()
    果 = 色差扫描服.扫描({"入窑编号": "IN-D6A", "色差": 1.2})
    assert 果["判定"] == "未超阈"
    assert 旁路服.列匣("IN-D6A") == []
    assert 入窑服.详情("IN-D6A")["状态"] == "在窑"
    检 = 贯验服.提交(
        {"编号": "CK-D6A2", "入窑编号": "IN-D6A", "硬度": 7.2, "色差": 1.2}
    )
    assert 检["结论"] == "合格"
