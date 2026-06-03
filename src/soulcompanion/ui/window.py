"""PySide6 desktop pet window."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from soulcompanion.avatar_assets import resolve_default_avatar
from soulcompanion.config import Settings
from soulcompanion.errors import DependencyError
from soulcompanion.llm_gateway.config_store import LLMConfig, save_llm_config
from soulcompanion.llm_gateway.presets import PROVIDER_PRESETS, get_provider_preset


def launch_desktop_window(
    on_send: Callable[[str], str],
    on_settings_saved: Callable[[Settings], None] | None = None,
    avatar_path: Path | str | None = None,
    on_export_summary: Callable[[], str] | None = None,
    on_new_conversation: Callable[[], str] | None = None,
) -> None:
    """Launch transparent always-on-top desktop pet window."""
    try:
        from PySide6.QtCore import QObject, Qt, QThread, QSize, Signal, Slot
        from PySide6.QtGui import QMovie, QPixmap
        from PySide6.QtWidgets import (
            QApplication,
            QFrame,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QPushButton,
            QComboBox,
            QDialog,
            QDialogButtonBox,
            QDoubleSpinBox,
            QFormLayout,
            QMessageBox,
            QTextEdit,
            QVBoxLayout,
            QWidget,
        )
    except ModuleNotFoundError as exc:  # pragma: no cover - runtime dependency
        raise DependencyError("PySide6 is required for desktop mode.") from exc

    class SendWorker(QObject):
        finished = Signal(str)
        failed = Signal(str)

        def __init__(self, text: str) -> None:
            super().__init__()
            self._text = text

        @Slot()
        def run(self) -> None:
            try:
                self.finished.emit(on_send(self._text))
            except Exception as exc:  # pragma: no cover - UI boundary
                self.failed.emit(str(exc))

    class DraggableWindow(QWidget):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._drag_pos = None
            self._thread: QThread | None = None
            self._worker: SendWorker | None = None

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton:
                self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
                event.accept()
            super().mousePressEvent(event)

        def mouseMoveEvent(self, event):
            if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
                self.move(event.globalPos() - self._drag_pos)
                event.accept()
            super().mouseMoveEvent(event)

        def mouseReleaseEvent(self, event):
            self._drag_pos = None
            super().mouseReleaseEvent(event)

    app = QApplication([])
    window = DraggableWindow()
    window.setWindowTitle("SoulCompanion")
    window.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    window.setAttribute(Qt.WA_TranslucentBackground, True)
    window.setAttribute(Qt.WA_InputMethodEnabled, True)

    main_layout = QVBoxLayout()
    main_layout.setContentsMargins(12, 12, 12, 12)
    main_layout.setSpacing(6)

    header_layout = QHBoxLayout()
    header_layout.addStretch()
    button_style = (
        "QPushButton{background: rgba(44,48,64,168); color:#fffaf7; border: 1px solid rgba(255,255,255,42); border-radius: 10px;} "
        "QPushButton:hover{background: rgba(66,72,94,210); border: 1px solid rgba(255,255,255,72);}"
    )
    close_button_style = (
        "QPushButton{background: rgba(44,48,64,132); color:#fffaf7; border: 1px solid rgba(255,255,255,36); border-radius: 10px; font-weight:bold;} "
        "QPushButton:hover{background: rgba(106,52,72,220); color:#fff; border: 1px solid rgba(255,160,180,120);}"
    )
    new_chat_button = QPushButton("新对话")
    new_chat_button.setFixedSize(60, 28)
    new_chat_button.setFlat(True)
    summary_button = QPushButton("总结")
    summary_button.setFixedSize(52, 28)
    summary_button.setFlat(True)
    settings_button = QPushButton("模型")
    settings_button.setFixedSize(52, 28)
    settings_button.setFlat(True)
    standby_button = QPushButton("待机")
    standby_button.setFixedSize(52, 28)
    standby_button.setFlat(True)
    close_button = QPushButton("✕")
    close_button.setFixedSize(28, 28)
    close_button.setFlat(True)
    for button in (new_chat_button, summary_button, settings_button, standby_button):
        button.setStyleSheet(button_style)
    close_button.setStyleSheet(close_button_style)
    header_layout.addWidget(new_chat_button)
    header_layout.addWidget(summary_button)
    header_layout.addWidget(settings_button)
    header_layout.addWidget(standby_button)
    header_layout.addWidget(close_button)
    main_layout.addLayout(header_layout)

    shell = QFrame()
    shell.setObjectName("petShell")
    chat_shell_style = (
        "#petShell{background-color: rgba(58, 58, 72, 212); border: 1px solid rgba(83, 85, 102, 210); border-radius: 22px;}"
    )
    standby_shell_style = "#petShell{background: transparent; border: none;}"
    shell.setStyleSheet(chat_shell_style)
    shell_layout = QHBoxLayout()
    shell_layout.setContentsMargins(14, 14, 14, 14)
    shell_layout.setSpacing(12)

    pet_layout = QVBoxLayout()
    pet_layout.setSpacing(6)
    pet_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    avatar_label = QLabel()
    avatar_label.setFixedSize(112, 112)
    avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    avatar_label.setStyleSheet("background: transparent; color: #fff; font-size: 16px;")
    status_label = QLabel("温暖待机")
    status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    status_label.setStyleSheet(
        "QLabel{background-color: rgba(255,255,255,52); color: #fff8d6; border: 1px solid rgba(255,255,255,42); border-radius: 10px; padding: 4px 8px;}"
    )
    pet_layout.addWidget(avatar_label)
    pet_layout.addWidget(status_label)
    shell_layout.addLayout(pet_layout)
    shell_layout.setAlignment(pet_layout, Qt.AlignmentFlag.AlignCenter)

    chat_layout = QVBoxLayout()
    chat_layout.setSpacing(8)
    chat_box = QTextEdit()
    chat_box.setReadOnly(True)
    chat_box.setMinimumWidth(300)
    chat_box.setStyleSheet(
        "QTextEdit{background-color: rgba(255,255,255,18); color: #f7f3ff; border: 1px solid rgba(255,255,255,34); border-radius: 16px; padding: 10px;}"
    )
    chat_box.setPlaceholderText("SoulCompanion 会在这里陪你聊天。")

    input_row = QHBoxLayout()
    input_box = QLineEdit()
    input_box.setPlaceholderText("和我说说今天发生了什么...")
    input_box.setAttribute(Qt.WA_InputMethodEnabled, True)
    input_box.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    input_box.setStyleSheet(
        "QLineEdit{background-color: rgba(255,255,255,242); color:#252535; border: 1px solid rgba(130,134,152,120); border-radius: 14px; padding: 8px 12px;}"
    )
    send_button = QPushButton("发送")
    send_button.setStyleSheet(
        "QPushButton{background-color:#ffd166; color:#342a1a; border:none; border-radius: 14px; padding: 8px 14px; font-weight:bold;} QPushButton:hover{background-color:#ffe08a;} QPushButton:disabled{background-color:#8b8290; color:#ddd;}"
    )
    input_row.addWidget(input_box)
    input_row.addWidget(send_button)

    chat_layout.addWidget(chat_box)
    chat_layout.addLayout(input_row)
    shell_layout.addLayout(chat_layout)
    shell.setLayout(shell_layout)
    main_layout.addWidget(shell)

    window.setLayout(main_layout)
    window.resize(560, 280)
    chat_size = QSize(560, 280)
    standby_size = QSize(176, 188)
    is_standby = False

    avatar_path = resolve_default_avatar(avatar_path)

    if avatar_path:
        if avatar_path.suffix.lower() == ".gif":
            movie = QMovie(str(avatar_path))
            movie.setScaledSize(QSize(112, 112))
            avatar_label.setMovie(movie)
            movie.start()
        else:
            pixmap = QPixmap(str(avatar_path))
            if not pixmap.isNull():
                avatar_label.setPixmap(
                    pixmap.scaled(112, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            else:
                avatar_label.setText("Soul")
    else:
        avatar_label.setText("Soul")

    def set_status(text: str) -> None:
        status_label.setText(text)

    def close_app() -> None:
        QApplication.quit()

    def start_new_conversation() -> None:
        if on_new_conversation is None:
            append_bubble("SoulCompanion", "我这边还没接上新对话功能。")
            set_status("有点慌张")
            return
        try:
            message = on_new_conversation()
        except Exception as exc:  # pragma: no cover - UI boundary
            fail_request(str(exc))
            return
        chat_box.clear()
        append_bubble("SoulCompanion", message)
        set_status("新的小页打开了")
        input_box.setFocus()

    def toggle_standby() -> None:
        nonlocal is_standby
        is_standby = not is_standby
        if is_standby:
            chat_box.hide()
            input_box.hide()
            send_button.hide()
            summary_button.hide()
            settings_button.hide()
            new_chat_button.hide()
            shell_layout.setDirection(QVBoxLayout.Direction.TopToBottom)
            shell_layout.setSpacing(6)
            shell_layout.setContentsMargins(8, 8, 8, 8)
            main_layout.setContentsMargins(6, 6, 6, 6)
            status_label.setMaximumWidth(128)
            status_label.setMinimumWidth(96)
            shell.setStyleSheet(standby_shell_style)
            standby_button.setText("展开")
            status_label.setText("待机中")
            window.resize(standby_size)
            return
        chat_box.show()
        input_box.show()
        send_button.show()
        summary_button.show()
        settings_button.show()
        new_chat_button.show()
        shell_layout.setDirection(QHBoxLayout.Direction.LeftToRight)
        shell_layout.setSpacing(12)
        shell_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setContentsMargins(12, 12, 12, 12)
        status_label.setMaximumWidth(16777215)
        status_label.setMinimumWidth(0)
        shell.setStyleSheet(chat_shell_style)
        standby_button.setText("待机")
        window.resize(chat_size)

    def restore_from_standby() -> None:
        nonlocal is_standby
        if not is_standby:
            return
        is_standby = False
        chat_box.show()
        input_box.show()
        send_button.show()
        summary_button.show()
        settings_button.show()
        new_chat_button.show()
        shell_layout.setDirection(QHBoxLayout.Direction.LeftToRight)
        shell_layout.setSpacing(12)
        shell_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setContentsMargins(12, 12, 12, 12)
        status_label.setMaximumWidth(16777215)
        status_label.setMinimumWidth(0)
        shell.setStyleSheet(chat_shell_style)
        standby_button.setText("待机")
        status_label.setText("陪着你")
        window.resize(chat_size)

    def show_summary() -> None:
        if is_standby:
            restore_from_standby()
        menu = QMessageBox(window)
        menu.setWindowTitle("总结")
        menu.setText("想怎么整理今天的内容？")
        direct_button = menu.addButton("直接总结", QMessageBox.ButtonRole.AcceptRole)
        export_action_button = menu.addButton("导出总结", QMessageBox.ButtonRole.ActionRole)
        menu.addButton(QMessageBox.StandardButton.Cancel)
        menu.exec()

        clicked = menu.clickedButton()
        if clicked is None or clicked == menu.button(QMessageBox.StandardButton.Cancel):
            return
        if clicked == direct_button:
            append_bubble("你", "今日陪伴总结")
            set_status("翻看今天的小记事")
            finish_request(on_send("今日总结"))
            return
        if clicked == export_action_button:
            if on_export_summary is None:
                append_bubble("SoulCompanion", "我这边还没接上导出能力。")
                set_status("有点慌张")
                return
            try:
                message = on_export_summary()
            except Exception as exc:  # pragma: no cover - UI boundary
                fail_request(str(exc))
                return
            append_bubble("SoulCompanion", message)
            if "已导出" in message:
                set_status("帮你收进日志啦")
            else:
                set_status("先陪你聊聊")

    def open_settings_dialog() -> None:
        current = Settings.from_env()
        dialog = QDialog(window)
        dialog.setWindowTitle("模型设置")
        layout = QFormLayout(dialog)

        provider_box = QComboBox()
        for preset in PROVIDER_PRESETS:
            provider_box.addItem(preset.label, preset.provider)
        provider_index = provider_box.findData(current.provider)
        provider_box.setCurrentIndex(provider_index if provider_index >= 0 else 0)

        model_box = QComboBox()
        model_box.setEditable(True)
        base_url_input = QLineEdit(current.base_url or "")
        api_key_input = QLineEdit(current.openai_api_key or "")
        api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        temperature_input = QDoubleSpinBox()
        temperature_input.setRange(0.0, 2.0)
        temperature_input.setSingleStep(0.1)
        temperature_input.setDecimals(2)
        temperature_input.setValue(current.temperature)
        status = QLabel("")

        def apply_provider_defaults(keep_model: str | None = None) -> None:
            provider = provider_box.currentData()
            preset = get_provider_preset(provider)
            model_text = keep_model or model_box.currentText().strip()
            model_box.clear()
            if preset:
                model_box.addItems(list(preset.models))
                if preset.base_url is not None:
                    base_url_input.setText(preset.base_url)
                api_key_input.setEnabled(preset.requires_api_key)
                base_url_input.setEnabled(preset.requires_api_key)
            if model_text:
                index = model_box.findText(model_text)
                if index >= 0:
                    model_box.setCurrentIndex(index)
                else:
                    model_box.setEditText(model_text)

        apply_provider_defaults(current.model_name)
        provider_box.currentIndexChanged.connect(lambda _: apply_provider_defaults(None))

        layout.addRow("API", provider_box)
        layout.addRow("模型", model_box)
        layout.addRow("Base URL", base_url_input)
        layout.addRow("API Key", api_key_input)
        layout.addRow("Temperature", temperature_input)
        layout.addRow(status)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        layout.addRow(buttons)

        def save_settings() -> None:
            provider = str(provider_box.currentData()).strip().lower()
            preset = get_provider_preset(provider)
            model_name = model_box.currentText().strip() or (preset.models[0] if preset else "gpt-4o-mini")
            base_url = base_url_input.text().strip() or None
            api_key = api_key_input.text().strip() or None
            if preset and not preset.requires_api_key:
                base_url = None
                api_key = None
            config = LLMConfig(
                provider=provider,
                model_name=model_name,
                base_url=base_url,
                openai_api_key=api_key,
                temperature=float(temperature_input.value()),
            )
            save_llm_config(config)
            settings = Settings.from_env()
            if on_settings_saved is not None:
                on_settings_saved(settings)
            status.setText("已保存，当前会话已切换模型配置。")
            set_status("模型已切换")
            dialog.accept()

        buttons.accepted.connect(save_settings)
        buttons.rejected.connect(dialog.reject)
        dialog.exec()

    def append_bubble(sender: str, text: str) -> None:
        chat_box.append(f"<b>{sender}</b>：{text}")

    def finish_request(response: str) -> None:
        append_bubble("SoulCompanion", response)
        if any(token in response for token in ("担心", "辛苦", "抱抱", "休息")):
            set_status("轻声陪伴")
        elif any(token in response for token in ("开心", "真好", "喜欢", "期待")):
            set_status("开心摇尾巴")
        else:
            set_status("陪着你")
        input_box.setEnabled(True)
        send_button.setEnabled(True)
        input_box.setFocus()

    def fail_request(error: str) -> None:
        append_bubble("SoulCompanion", f"我刚刚有点卡住了：{error}")
        set_status("有点慌张")
        input_box.setEnabled(True)
        send_button.setEnabled(True)
        input_box.setFocus()

    def cleanup_request() -> None:
        window._thread = None
        window._worker = None

    def submit() -> None:
        if is_standby:
            restore_from_standby()
        text = input_box.text().strip()
        if not text or window._thread is not None:
            return
        append_bubble("你", text)
        input_box.clear()
        input_box.setEnabled(False)
        send_button.setEnabled(False)
        set_status("认真听你说")

        thread = QThread()
        worker = SendWorker(text)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(finish_request)
        worker.failed.connect(fail_request)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(cleanup_request)
        thread.finished.connect(thread.deleteLater)
        window._thread = thread
        window._worker = worker
        thread.start()

    close_button.clicked.connect(close_app)
    new_chat_button.clicked.connect(start_new_conversation)
    summary_button.clicked.connect(show_summary)
    settings_button.clicked.connect(open_settings_dialog)
    standby_button.clicked.connect(toggle_standby)
    send_button.clicked.connect(submit)
    input_box.returnPressed.connect(submit)

    def on_key(event):
        if event.key() == Qt.Key.Key_Escape:
            close_app()

    def on_avatar_click(event):
        restore_from_standby()
        QLabel.mousePressEvent(avatar_label, event)

    avatar_label.mousePressEvent = on_avatar_click
    window.keyPressEvent = on_key
    input_box.setFocus()
    window.show()
    app.exec()
