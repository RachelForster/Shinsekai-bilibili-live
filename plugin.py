"""Bilibili 直播弹幕插件。

将 B 站直播间弹幕/礼物/醒目留言接入 AI 对话流，支持防抖批处理。
配置通过 Settings → Tools → Bilibili 弹幕 修改，即时生效（需重启应用以重连直播间）。
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from sdk.plugin import PluginBase
from sdk.plugin_host_context import PluginHostContext
from sdk.register import PluginCapabilityRegistry
from sdk.types import FrontendConfigContribution, ToolsTabContribution

from plugins.bilibili_live.config_model import (
    BilibiliLiveConfig,
    default_config_path,
    load_config,
    save_config,
)
from plugins.bilibili_live.client import run_client

# 注册 LLM 工具（sdk.tool_registry）
from plugins.bilibili_live import llm_tool as _bilibili_llm_tool  # noqa: F401

logger = logging.getLogger(__name__)


class BilibiliLivePlugin(PluginBase):
    """将 B 站直播弹幕实时接入 AI 对话流。"""

    def __init__(self) -> None:
        super().__init__()
        self._stop_event: threading.Event | None = None
        self._thread: threading.Thread | None = None

    @property
    def plugin_id(self) -> str:
        return "com.shinsekai.bilibili_live"

    @property
    def plugin_version(self) -> str:
        return "0.2.0"

    def initialize(
        self,
        register: PluginCapabilityRegistry,
        plugin_root: Path,
        host: PluginHostContext,
    ) -> None:
        cfg = load_config(default_config_path(plugin_root))
        cfg_path = default_config_path(plugin_root)

        # --- Settings UI ---
        def _build_settings(plg):
            from plugins.bilibili_live.settings_tab import BilibiliLiveSettingsTab

            return BilibiliLiveSettingsTab(plugin_root)

        register.register_tools_tab(
            ToolsTabContribution(
                tab_id="bilibili_live",
                title="Bilibili 弹幕",
                build=_build_settings,
                order=50.0,
            )
        )
        self._register_frontend_config(register, cfg_path)

        # --- User input trigger ---
        room_id = cfg.room_id
        if room_id <= 0:
            logger.warning("Bilibili plugin: room_id not configured, skipping service")
            return

        self._stop_event = threading.Event()

        def trigger(emit_text: Callable[[str], None]) -> None:
            self._thread = threading.Thread(
                target=run_client,
                args=(
                    room_id,
                    cfg.sessdata,
                    emit_text,
                    cfg.debounce_interval,
                    cfg.max_wait_interval,
                    self._stop_event,
                ),
                daemon=True,
            )
            self._thread.start()

        register.register_user_input_trigger(trigger)

    def shutdown(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5.0)

    def _register_frontend_config(
        self,
        register: PluginCapabilityRegistry,
        cfg_path: Path,
    ) -> None:
        def load_values() -> Mapping[str, Any]:
            return asdict(load_config(cfg_path))

        def save_values(values: Mapping[str, Any]) -> None:
            save_config(
                cfg_path,
                BilibiliLiveConfig(
                    room_id=_int_value(values.get("room_id"), 0),
                    sessdata=str(values.get("sessdata") or "").strip(),
                    debounce_interval=_float_value(
                        values.get("debounce_interval"), 5.0
                    ),
                    max_wait_interval=_float_value(
                        values.get("max_wait_interval"), 15.0
                    ),
                ),
            )

        register.register_frontend_config_page(
            FrontendConfigContribution(
                page_id="bilibili_live.tools",
                title="Bilibili 弹幕",
                kind="tools",
                description="连接 B 站直播间，将弹幕、礼物和醒目留言批量推送到 AI 输入。",
                restart_hint="修改直播间或 Cookie 后，请重启应用以重新连接直播间。",
                schema=[
                    {
                        "id": "connection",
                        "title": "直播间连接",
                        "description": "SESSDATA 可选；留空也可连接，但用户名可能被 B 站打码。",
                        "fields": [
                            {
                                "key": "room_id",
                                "label": "直播间 ID",
                                "type": "integer",
                                "defaultValue": 0,
                                "placeholder": "例如 1884227382",
                                "description": "从直播间 URL 中获取。填 0 或留空时不会启动弹幕服务。",
                                "min": 0,
                                "step": 1,
                            },
                            {
                                "key": "sessdata",
                                "label": "SESSDATA Cookie",
                                "type": "password",
                                "defaultValue": "",
                                "placeholder": "选填",
                                "description": "登录 B 站后从浏览器 Cookie 中复制 SESSDATA。",
                            },
                        ],
                    },
                    {
                        "id": "batching",
                        "title": "批处理策略",
                        "description": "弹幕先进入缓冲区，满足防抖或硬上限条件后批量推送。",
                        "fields": [
                            {
                                "key": "debounce_interval",
                                "label": "防抖间隔（秒）",
                                "type": "number",
                                "defaultValue": 5.0,
                                "description": "最后一条弹幕后等待多久触发推送。",
                                "min": 1.0,
                                "max": 120.0,
                                "step": 0.5,
                            },
                            {
                                "key": "max_wait_interval",
                                "label": "硬上限间隔（秒）",
                                "type": "number",
                                "defaultValue": 15.0,
                                "description": "从第一条弹幕开始最多等待多久强制推送。",
                                "min": 3.0,
                                "max": 300.0,
                                "step": 0.5,
                            },
                        ],
                    },
                ],
                i18n={
                    "en": {
                        "title": "Bilibili Danmaku",
                        "description": (
                            "Connect a Bilibili live room and batch danmaku, gifts, "
                            "and Super Chat messages into AI input."
                        ),
                        "restartHint": (
                            "Restart the app after changing the room or cookie to "
                            "reconnect the live room."
                        ),
                        "groups": {
                            "connection": {
                                "title": "Live room",
                                "description": (
                                    "SESSDATA is optional. Without it, Bilibili may "
                                    "mask usernames."
                                ),
                                "fields": {
                                    "room_id": {
                                        "label": "Room ID",
                                        "placeholder": "For example 1884227382",
                                        "description": (
                                            "Read it from the live room URL. Use 0 "
                                            "or leave empty to disable the service."
                                        ),
                                    },
                                    "sessdata": {
                                        "label": "SESSDATA Cookie",
                                        "placeholder": "Optional",
                                        "description": (
                                            "Copy SESSDATA from browser cookies after "
                                            "signing in to Bilibili."
                                        ),
                                    },
                                },
                            },
                            "batching": {
                                "title": "Batching",
                                "description": (
                                    "Messages are buffered and pushed when debounce "
                                    "or max-wait rules fire."
                                ),
                                "fields": {
                                    "debounce_interval": {
                                        "label": "Debounce interval (seconds)",
                                        "description": (
                                            "How long to wait after the latest danmaku "
                                            "before pushing."
                                        ),
                                    },
                                    "max_wait_interval": {
                                        "label": "Max wait interval (seconds)",
                                        "description": (
                                            "Force a push after this many seconds from "
                                            "the first buffered message."
                                        ),
                                    },
                                },
                            },
                        },
                    },
                    "zh_CN": {
                        "title": "Bilibili 弹幕",
                    },
                },
                load_values=load_values,
                save_values=save_values,
                order=50.0,
            )
        )


def _int_value(value: Any, default: int) -> int:
    try:
        if value in (None, ""):
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _float_value(value: Any, default: float) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default
