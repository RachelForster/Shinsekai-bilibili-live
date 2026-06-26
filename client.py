"""Bilibili 直播弹幕异步客户端，在 daemon 线程中运行。"""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Callable

from plugins.bilibili_live.frontend_adapter import run_bilibili_frontend
from plugins.bilibili_live.handler import DanmukuHandler

logger = logging.getLogger(__name__)


def run_client(
    room_id: int,
    sessdata: str,
    emit_text: Callable[[str], None],
    debounce_interval: float,
    max_wait_interval: float,
    stop_event: threading.Event,
) -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(
            _async_client(
                room_id,
                sessdata,
                emit_text,
                debounce_interval,
                max_wait_interval,
                stop_event,
            )
        )
    except Exception:
        logger.exception("Bilibili async loop crashed")
    finally:
        loop.close()


async def _async_client(
    room_id: int,
    sessdata: str,
    emit_text: Callable[[str], None],
    debounce_interval: float,
    max_wait_interval: float,
    stop_event: threading.Event,
) -> None:
    handler = DanmukuHandler(
        emit_text,
        asyncio.get_running_loop(),
        debounce_interval=debounce_interval,
        max_wait_interval=max_wait_interval,
        room_id=room_id,
    )
    try:
        await run_bilibili_frontend(room_id, sessdata, handler, stop_event)
    finally:
        handler.shutdown()
