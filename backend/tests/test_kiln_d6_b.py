"""kiln-06 乙（色差旁注假绿）：判定与旁注不得把超阈影误标成未超阈绿。"""
from __future__ import annotations

from app.services import 色差扫描 as 色差扫描服
from app.services import 说明 as 说明服


def test_色差判定单一出口阈值正确():
    平 = 色差扫描服.色差判定(2.5)
    assert 平["判定"] == "未超阈"  # 等于阈值不算超
    超 = 色差扫描服.色差判定(2.51)
    assert 超["判定"] == "色差超阈"
    assert 超["色差"] == 2.51
    assert 超["色差上限"] == 2.5
    assert "旁路" in 超["原因"]


def test_说明旁注明示超阈走旁路不得亮合格():
    文 = 说明服.文案()
    旁注 = 文["色差旁注"]
    assert "色差" in 旁注
    assert "旁路" in 旁注
    # 必须明示超阈不得标合格，禁止把超阈影写成绿
    assert "合格" in 旁注
    assert "超阈即可合格" not in 旁注
    assert "超阈即合格" not in 旁注
