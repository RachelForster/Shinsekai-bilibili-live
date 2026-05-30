"""Bilibili 直播弹幕异步客户端，在 daemon 线程中运行。"""

from __future__ import annotations

import asyncio
import http.cookies
import logging
import threading
from typing import Callable

import aiohttp
import blivedm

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
    cookies = http.cookies.SimpleCookie()
    cookies["SESSDATA"] = sessdata or ""
    cookies["SESSDATA"]["domain"] = "bilibili.com"

    async with aiohttp.ClientSession() as session:
        session.cookie_jar.update_cookies(cookies)  # type: ignore[attr-defined]
        client = blivedm.BLiveClient(room_id, session=session)
        handler = DanmukuHandler(
            emit_text,
            asyncio.get_running_loop(),
            debounce_interval=debounce_interval,
            max_wait_interval=max_wait_interval,
        )
        client.set_handler(handler)
        client.start()

        logger.info("Bilibili danmuku service started (room=%d)", room_id)

        while not stop_event.is_set():
            await asyncio.sleep(0.5)

        await client.stop_and_close()
        logger.info("Bilibili danmuku service stopped")
