"""Bilibili 直播弹幕 LLM 工具。

将直播间连接状态与弹幕缓冲信息暴露给 LLM function-calling。
模块被 ``plugin`` 导入时登记到 :mod:`sdk.tool_registry`。
"""

from __future__ import annotations

import logging
from typing import Any

from sdk.tool_registry import tool

logger = logging.getLogger(__name__)


@tool(
    name="bilibili_live_status",
    description=(
        "Check the Bilibili live danmaku connection status and recent messages. "
        "Use this to confirm whether the live room is connected and if there are pending danmaku. "
        "Returns: room_id, online status, buffered message count, and recent messages."
    ),
)
def bilibili_live_status() -> dict[str, Any]:
    """返回 B站直播间连接状态与最近弹幕。"""
    try:
        from plugins.bilibili_live.handler import _live_state
    except ImportError:
        return {"error": "Bilibili 直播插件未加载"}

    return dict(_live_state)
