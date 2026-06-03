"""Local web launcher for choosing a desktop pet avatar."""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import secrets
import threading
import webbrowser

from soulcompanion.app_service import SoulCompanionService
from soulcompanion.avatar_assets import AvatarAsset, scan_avatar_library
from soulcompanion.config import Settings
from soulcompanion.logging_utils import configure_logging
from soulcompanion.ui import launch_desktop_window


@dataclass
class LauncherState:
    assets_by_id: dict[str, AvatarAsset]
    token: str
    selected_avatar: AvatarAsset | None
    selected_event: threading.Event


def default_library_root() -> Path:
    return Path.home() / "Desktop" / "图片库"


def render_launcher_page(assets: list[AvatarAsset], token: str, message: str | None = None) -> str:
    grouped: dict[str, list[AvatarAsset]] = defaultdict(list)
    for asset in assets:
        grouped[asset.category].append(asset)

    sections: list[str] = []
    for category in sorted(grouped, key=lambda name: (-len(grouped[name]), name.casefold())):
        cards = []
        for asset in sorted(grouped[category], key=lambda item: item.name.casefold()):
            asset_id = html.escape(asset.id, quote=True)
            category_text = html.escape(asset.category)
            name_text = html.escape(asset.name)
            cards.append(
                f"""
                <label class="card">
                    <input type="radio" name="avatar_id" value="{asset_id}" required>
                    <span class="preview"><img src="/asset/{asset_id}?token={html.escape(token, quote=True)}" alt="{category_text} {name_text}"></span>
                    <span class="name">{name_text}</span>
                </label>
                """
            )
        sections.append(
            f"""
            <section class="category">
                <h2>{html.escape(category)}</h2>
                <div class="grid">{''.join(cards)}</div>
            </section>
            """
        )

    message_html = f'<p class="message">{html.escape(message)}</p>' if message else ""
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>选择你的 SoulCompanion 形象</title>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{
    margin: 0;
    min-height: 100vh;
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    background:
        radial-gradient(circle at top left, rgba(255, 209, 102, 0.18), transparent 34rem),
        radial-gradient(circle at bottom right, rgba(148, 120, 255, 0.18), transparent 36rem),
        #11111b;
    color: #f8f3ff;
}}
main {{ max-width: 1120px; margin: 0 auto; padding: 42px 24px 72px; }}
.hero {{
    padding: 28px;
    border: 1px solid rgba(255,255,255,.12);
    border-radius: 28px;
    background: rgba(255,255,255,.06);
    box-shadow: 0 24px 70px rgba(0,0,0,.28);
}}
h1 {{ margin: 0 0 10px; font-size: 34px; }}
p {{ margin: 0; color: #d8d0e8; line-height: 1.7; }}
.message {{ margin-top: 14px; color: #ffd166; }}
.category {{ margin-top: 34px; }}
h2 {{ margin: 0 0 16px; font-size: 22px; color: #fff1c7; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 18px; }}
.card {{
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    min-height: 190px;
    padding: 16px 14px;
    border: 2px solid rgba(255,255,255,.10);
    border-radius: 24px;
    background: rgba(255,255,255,.07);
    cursor: pointer;
    transition: transform .16s ease, border-color .16s ease, background .16s ease;
}}
.card:hover {{ transform: translateY(-3px); background: rgba(255,255,255,.11); }}
.card input {{ position: absolute; opacity: 0; pointer-events: none; }}
.card:has(input:checked) {{ border-color: #ffd166; box-shadow: 0 0 0 4px rgba(255,209,102,.18); }}
.preview {{
    width: 112px;
    height: 112px;
    display: grid;
    place-items: center;
    border-radius: 26px;
    background: rgba(0,0,0,.18);
    overflow: hidden;
}}
.preview img {{ max-width: 112px; max-height: 112px; object-fit: contain; }}
.name {{ text-align: center; font-weight: 700; color: #fff; }}
.actions {{
    position: sticky;
    bottom: 0;
    margin-top: 34px;
    padding: 20px 0 0;
    background: linear-gradient(transparent, #11111b 38%);
}}
button {{
    width: 100%;
    border: 0;
    border-radius: 20px;
    padding: 16px 22px;
    background: #ffd166;
    color: #332812;
    font-size: 18px;
    font-weight: 800;
    cursor: pointer;
}}
button:hover {{ background: #ffe08a; }}
.note {{ margin-top: 12px; text-align: center; font-size: 13px; color: #aaa1bb; }}
</style>
</head>
<body>
<main>
    <div class="hero">
        <h1>选择你的 SoulCompanion 形象</h1>
        <p>图片只在本机读取，不会上传。选择一个形象后，点击生成桌宠。</p>
        {message_html}
    </div>
    <form method="post" action="/launch">
        <input type="hidden" name="token" value="{html.escape(token, quote=True)}">
        {''.join(sections)}
        <div class="actions">
            <button type="submit">生成我的 SoulCompanion</button>
            <p class="note">启动后可以关闭这个浏览器页面。</p>
        </div>
    </form>
</main>
</body>
</html>"""


def render_success_page(asset: AvatarAsset) -> str:
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SoulCompanion 正在启动</title>
<style>
body {{ margin:0; min-height:100vh; display:grid; place-items:center; background:#11111b; color:#f8f3ff; font-family:"Microsoft YaHei", "Segoe UI", sans-serif; }}
.card {{ max-width:560px; padding:34px; border-radius:28px; background:rgba(255,255,255,.08); border:1px solid rgba(255,255,255,.14); text-align:center; }}
h1 {{ margin:0 0 14px; }}
p {{ margin:0; color:#d8d0e8; line-height:1.8; }}
strong {{ color:#ffd166; }}
</style>
</head>
<body><div class="card">
<h1>正在启动 SoulCompanion</h1>
<p>已选择：<strong>{html.escape(asset.category)} / {html.escape(asset.name)}</strong></p>
<p>桌宠窗口马上会出现，可以关闭这个页面。</p>
</div></body>
</html>"""


def make_handler(state: LauncherState):
    class LauncherHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            if parsed.path == "/":
                if query.get("token", [""])[0] != state.token:
                    self.send_error(403)
                    return
                self._send_html(render_launcher_page(list(state.assets_by_id.values()), state.token))
                return
            if parsed.path.startswith("/asset/"):
                token = query.get("token", [""])[0]
                if token != state.token:
                    self.send_error(403)
                    return
                asset_id = parsed.path.removeprefix("/asset/")
                asset = state.assets_by_id.get(asset_id)
                if asset is None or not asset.path.is_file():
                    self.send_error(404)
                    return
                data = asset.path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", asset.media_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/launch":
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            data = parse_qs(body)
            if data.get("token", [""])[0] != state.token:
                self.send_error(403)
                return
            asset_id = data.get("avatar_id", [""])[0]
            asset = state.assets_by_id.get(asset_id)
            if asset is None:
                self._send_html(
                    render_launcher_page(
                        list(state.assets_by_id.values()),
                        state.token,
                        message="请选择一个形象后再启动。",
                    ),
                    status=400,
                )
                return
            state.selected_avatar = asset
            state.selected_event.set()
            self._send_html(render_success_page(asset))
            threading.Thread(target=self.server.shutdown, daemon=True).start()

        def _send_html(self, content: str, status: int = 200) -> None:
            data = content.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return LauncherHandler


def run_launcher_server(assets: list[AvatarAsset], host: str, port: int, open_browser: bool) -> AvatarAsset | None:
    state = LauncherState(
        assets_by_id={asset.id: asset for asset in assets},
        token=secrets.token_urlsafe(24),
        selected_avatar=None,
        selected_event=threading.Event(),
    )
    server = ThreadingHTTPServer((host, port), make_handler(state))
    actual_host, actual_port = server.server_address
    url = f"http://{actual_host}:{actual_port}/?token={state.token}"
    print(f"SoulCompanion launcher: {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return state.selected_avatar


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SoulCompanion avatar web launcher")
    parser.add_argument("--asset-library", type=Path, default=default_library_root())
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    return parser.parse_args()


def main() -> None:
    configure_logging()
    args = parse_args()
    library_root = args.asset_library
    assets = scan_avatar_library(library_root)
    if not assets:
        print(f"未在 {library_root} 找到支持的头像文件。支持格式：.gif, .png, .webp, .jpg, .jpeg")
        return

    selected = run_launcher_server(
        assets=assets,
        host=args.host,
        port=args.port,
        open_browser=not args.no_browser,
    )
    if selected is None:
        return

    settings = Settings.from_env()
    service = SoulCompanionService(settings)
    launch_desktop_window(
        service.handle_user_text,
        service.update_settings,
        avatar_path=selected.path,
    )


if __name__ == "__main__":
    main()
