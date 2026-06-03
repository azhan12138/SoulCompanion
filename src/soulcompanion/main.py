"""CLI entrypoint."""

from __future__ import annotations

import argparse
from pathlib import Path

from soulcompanion.app_service import SoulCompanionService
from soulcompanion.config import Settings
from soulcompanion.logging_utils import configure_logging
from soulcompanion.ui import launch_desktop_window


def _run_headless(service: SoulCompanionService) -> None:
    print("SoulCompanion headless mode. Input 'exit' to quit.")
    while True:
        try:
            user_text = input("You> ").strip()
        except EOFError:
            print("\nSoulCompanion headless mode exited: no input stream available.")
            break
        if user_text.lower() in {"exit", "quit"}:
            break
        if not user_text:
            continue
        print(f"SoulCompanion> {service.handle_user_text(user_text)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="SoulCompanion desktop pet")
    parser.add_argument("--headless", action="store_true", help="Run in terminal mode.")
    parser.add_argument("--avatar-file", type=Path, help="Use a specific avatar image file.")
    args = parser.parse_args()

    configure_logging()
    settings = Settings.from_env()
    service = SoulCompanionService(settings)

    if args.headless:
        _run_headless(service)
        return

    def new_conversation_message() -> str:
        return service.start_new_conversation()

    def export_summary_message() -> str:
        export_path = service.export_daily_summary()
        if export_path is None:
            return "今天还没有可导出的总结。我们先聊一会儿，我再帮你收纳。"
        return f"今天的总结已经帮你收进日志啦：{export_path.as_posix()}"

    launch_desktop_window(
        service.handle_user_text,
        service.update_settings,
        avatar_path=args.avatar_file,
        on_export_summary=export_summary_message,
        on_new_conversation=new_conversation_message,
    )


if __name__ == "__main__":
    main()

