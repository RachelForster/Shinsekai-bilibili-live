"""Bilibili 弹幕消息处理器：缓冲 + 防抖 + 批量推送。"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Callable

logger = logging.getLogger(__name__)

# 模块级状态，供 LLM 工具读取
_live_state: dict = {
    "room_id": 0,
    "online": False,
    "buffer_size": 0,
    "recent_messages": [],  # 最近 20 条
    "total_messages": 0,
}


class DanmukuHandler:
    """缓冲弹幕/礼物/醒目留言，按防抖+硬上限策略批量推送到 AI 输入队列。"""

    def __init__(
        self,
        emit_text: Callable[[str], None],
        loop: asyncio.AbstractEventLoop,
        debounce_interval: float = 5.0,
        max_wait_interval: float = 15.0,
        room_id: int = 0,
    ) -> None:
        self._emit_text = emit_text
        self._loop = loop
        self.debounce_interval = debounce_interval
        self.max_wait_interval = max_wait_interval
        self._room_id = room_id

        self._msg_buffer: list[str] = []
        self._timer_handle = None
        self._first_msg_time: float | None = None

        # 同步到全局状态
        _live_state["room_id"] = room_id
        _live_state["online"] = True
        _live_state["buffer_size"] = 0
        _live_state["total_messages"] = 0

    # -- Bilibili event callbacks -------------------------------------------

    def on_danmaku(self, uname: str, message: str) -> None:
        self._enqueue(f"[弹幕] {uname}：{message}")

    def on_gift(self, uname: str, gift_name: str, num: int) -> None:
        self._enqueue(f"[礼物] {uname} 赠送 {gift_name} ×{num}")

    def on_super_chat(self, uname: str, price: int | float, message: str) -> None:
        self._enqueue(f"[醒目留言 ¥{price}] {uname}：{message}")

    # -- Buffer / debounce --------------------------------------------------

    def _enqueue(self, text: str) -> None:
        now = time.time()
        self._msg_buffer.append(text)
        _live_state["recent_messages"].append(text)
        if len(_live_state["recent_messages"]) > 20:
            _live_state["recent_messages"] = _live_state["recent_messages"][-20:]
        _live_state["buffer_size"] = len(self._msg_buffer)
        _live_state["total_messages"] += 1
        logger.info("Danmuku: %s", text)

        if self._first_msg_time is None:
            self._first_msg_time = now

        if now - self._first_msg_time >= self.max_wait_interval:
            self._flush()
            return

        if self._timer_handle is not None:
            self._timer_handle.cancel()
        self._timer_handle = self._loop.call_later(
            self.debounce_interval, self._flush
        )

    def _flush(self) -> None:
        if not self._msg_buffer:
            return
        if self._timer_handle is not None:
            self._timer_handle.cancel()
            self._timer_handle = None

        unique = list(dict.fromkeys(self._msg_buffer))
        combined = "【弹幕汇总】\n" + "\n".join(unique)
        logger.info("Pushing %d danmuku messages to AI queue", len(unique))
        self._emit_text(combined)

        self._msg_buffer = []
        self._first_msg_time = None
        _live_state["buffer_size"] = 0

    def shutdown(self) -> None:
        """清理状态。"""
        if self._timer_handle is not None:
            self._timer_handle.cancel()
        _live_state["online"] = False
        _live_state["buffer_size"] = 0
