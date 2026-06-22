"""blivedm web/frontend adapter.

The plugin speaks to the rest of the app through DanmukuHandler. This module is
the only place that knows about blivedm's concrete frontend classes and message
objects, which keeps installer/API differences isolated.
"""

from __future__ import annotations

import asyncio
import http.cookies
import logging
import threading
from typing import Any

from plugins.bilibili_live._vendor import ensure_vendor_path
from plugins.bilibili_live.handler import DanmukuHandler

logger = logging.getLogger(__name__)


class BilibiliFrontendDependencyError(RuntimeError):
    """Raised when the bilibili frontend dependencies are not installed."""


def _load_frontend_dependencies() -> tuple[Any, Any]:
    ensure_vendor_path()
    try:
        import aiohttp
        import blivedm
    except ModuleNotFoundError as exc:
        missing = exc.name or "required package"
        raise BilibiliFrontendDependencyError(
            f"缺少依赖 {missing}。请重新安装插件依赖；requirements.txt 已改为 "
            "GitHub zip 源码安装方式，不再需要本机安装 git。"
        ) from exc
    return aiohttp, blivedm


async def run_bilibili_frontend(
    room_id: int,
    sessdata: str,
    handler: DanmukuHandler,
    stop_event: threading.Event,
) -> None:
    aiohttp, blivedm = _load_frontend_dependencies()

    cookies = http.cookies.SimpleCookie()
    cookies["SESSDATA"] = sessdata or ""
    cookies["SESSDATA"]["domain"] = "bilibili.com"

    class BlivedmWebHandler(blivedm.BaseHandler):  # type: ignore[misc, valid-type]
        def _on_danmaku(self, client: Any, message: Any) -> None:
            handler.on_danmaku(str(message.uname), str(message.msg))

        def _on_gift(self, client: Any, message: Any) -> None:
            handler.on_gift(
                str(message.uname),
                str(message.gift_name),
                int(message.num),
            )

        def _on_super_chat(self, client: Any, message: Any) -> None:
            handler.on_super_chat(
                str(message.uname),
                message.price,
                str(message.message),
            )

    async with aiohttp.ClientSession() as session:
        session.cookie_jar.update_cookies(cookies)  # type: ignore[attr-defined]
        client = blivedm.BLiveClient(room_id, session=session)
        client.set_handler(BlivedmWebHandler())
        client.start()

        logger.info("Bilibili frontend started (room=%d)", room_id)
        try:
            while not stop_event.is_set():
                await asyncio.sleep(0.5)
        finally:
            await client.stop_and_close()
            logger.info("Bilibili frontend stopped")
