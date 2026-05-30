"""Bilibili 直播弹幕插件。

将 B 站直播间弹幕/礼物/醒目留言接入 AI 对话流，支持防抖批处理。
配置通过 Settings → Tools → Bilibili 弹幕 修改，即时生效（需重启应用以重连直播间）。
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable

from sdk.plugin import PluginBase
from sdk.plugin_host_context import PluginHostContext
from sdk.register import PluginCapabilityRegistry
from sdk.types import ToolsTabContribution

from plugins.bilibili_live.config_model import default_config_path, load_config
from plugins.bilibili_live.client import run_client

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
        return "0.1.0"

    def initialize(
        self,
        register: PluginCapabilityRegistry,
        plugin_root: Path,
        host: PluginHostContext,
    ) -> None:
        cfg = load_config(default_config_path(plugin_root))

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
