"""Bilibili 弹幕消息处理器：缓冲 + 防抖 + 批量推送。"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Callable

import blivedm
import blivedm.models.web as web_models

logger = logging.getLogger(__name__)


class DanmukuHandler(blivedm.BaseHandler):
    """缓冲弹幕/礼物/醒目留言，按防抖+硬上限策略批量推送到 AI 输入队列。"""

    def __init__(
        self,
        emit_text: Callable[[str], None],
        loop: asyncio.AbstractEventLoop,
        debounce_interval: float = 5.0,
        max_wait_interval: float = 15.0,
    ) -> None:
        self._emit_text = emit_text
        self._loop = loop
        self.debounce_interval = debounce_interval
        self.max_wait_interval = max_wait_interval

        self._msg_buffer: list[str] = []
        self._timer_handle = None
        self._first_msg_time: float | None = None

    # -- Bilibili event callbacks -------------------------------------------

    def _on_danmaku(
        self, client: blivedm.BLiveClient, message: web_models.DanmakuMessage
    ) -> None:
        self._enqueue(f"[弹幕] {message.uname}：{message.msg}")

    def _on_gift(
        self, client: blivedm.BLiveClient, message: web_models.GiftMessage
    ) -> None:
        self._enqueue(
            f"[礼物] {message.uname} 赠送 {message.gift_name} ×{message.num}"
        )

    def _on_super_chat(
        self, client: blivedm.BLiveClient, message: web_models.SuperChatMessage
    ) -> None:
        self._enqueue(f"[醒目留言 ¥{message.price}] {message.uname}：{message.message}")

    # -- Buffer / debounce --------------------------------------------------

    def _enqueue(self, text: str) -> None:
        now = time.time()
        self._msg_buffer.append(text)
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
