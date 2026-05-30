"""Bilibili 弹幕插件设置页 — 挂载到 Tools 标签页。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from plugins.bilibili_live.config_model import (
    BilibiliLiveConfig,
    default_config_path,
    load_config,
    save_config,
)


def _parse_int(text: str) -> int:
    try:
        return int(text.strip())
    except (ValueError, TypeError):
        return 0


class BilibiliLiveSettingsTab(QWidget):
    def __init__(self, plugin_root: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._root = plugin_root
        self._cfg_path = default_config_path(plugin_root)

        lay = QVBoxLayout(self)

        # --- 直播间设置 ---
        room_box = QGroupBox("直播间连接")
        room_form = QFormLayout(room_box)

        cfg = load_config(self._cfg_path)

        self._room_id_edit = QLineEdit()
        self._room_id_edit.setText(str(cfg.room_id) if cfg.room_id else "")
        self._room_id_edit.setPlaceholderText("直播间 ID，从 URL 中获取（如 1884227382）")
        self._room_id_edit.textChanged.connect(self._on_save)
        room_form.addRow("直播间 ID", self._room_id_edit)

        self._sessdata_edit = QLineEdit()
        self._sessdata_edit.setText(cfg.sessdata)
        self._sessdata_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._sessdata_edit.setPlaceholderText("选填，留空则弹幕用户名会被打码")
        self._sessdata_edit.textChanged.connect(self._on_save)
        room_form.addRow("SESSDATA Cookie", self._sessdata_edit)

        room_hint = QLabel(
            "SESSDATA 从浏览器登录 B 站后获取（Chrome 开发者工具 → Application → Cookies）。"
            "留空也可连接，但用户名会显示为星号。"
        )
        room_hint.setWordWrap(True)
        room_hint.setStyleSheet("color: palette(mid);")
        room_form.addRow(room_hint)

        lay.addWidget(room_box)

        # --- 批处理策略 ---
        batch_box = QGroupBox("弹幕批处理策略")
        batch_form = QFormLayout(batch_box)

        self._debounce_spin = QDoubleSpinBox()
        self._debounce_spin.setRange(1.0, 120.0)
        self._debounce_spin.setSuffix(" 秒")
        self._debounce_spin.setDecimals(1)
        self._debounce_spin.setValue(cfg.debounce_interval)
        self._debounce_spin.setToolTip("最后一条弹幕后等待多久触发推送")
        self._debounce_spin.valueChanged.connect(self._on_save)
        batch_form.addRow("防抖间隔", self._debounce_spin)

        self._max_wait_spin = QDoubleSpinBox()
        self._max_wait_spin.setRange(3.0, 300.0)
        self._max_wait_spin.setSuffix(" 秒")
        self._max_wait_spin.setDecimals(1)
        self._max_wait_spin.setValue(cfg.max_wait_interval)
        self._max_wait_spin.setToolTip("缓冲区最长等待时间，超时强制推送")
        self._max_wait_spin.valueChanged.connect(self._on_save)
        batch_form.addRow("硬上限间隔", self._max_wait_spin)

        batch_hint = QLabel(
            "弹幕先进入缓冲区，满足以下任一条件时批量推送：\n"
            "  1) 防抖间隔内没有新弹幕 → 静默触发\n"
            "  2) 从第一条弹幕起超过硬上限 → 强制触发\n"
            "批量推送时会自动去重，防止复读机干扰 AI。"
        )
        batch_hint.setWordWrap(True)
        batch_hint.setStyleSheet("color: palette(mid);")
        batch_form.addRow(batch_hint)

        lay.addWidget(batch_box)

        # --- 状态栏 ---
        status_row = QHBoxLayout()
        self._status_label = QLabel("配置修改即时保存，无需手动确认")
        self._status_label.setStyleSheet("color: palette(mid);")
        status_row.addWidget(self._status_label)
        status_row.addStretch(1)
        lay.addLayout(status_row)

        lay.addStretch(1)

        # --- 信号防抖：用一个 flag 防止 save 死循环 ---
        self._saving = False

    def _on_save(self) -> None:
        if self._saving:
            return
        self._saving = True
        try:
            cfg = BilibiliLiveConfig(
                room_id=_parse_int(self._room_id_edit.text()),
                debounce_interval=self._debounce_spin.value(),
                max_wait_interval=self._max_wait_spin.value(),
                sessdata=self._sessdata_edit.text().strip(),
            )
            save_config(self._cfg_path, cfg)
        finally:
            self._saving = False
