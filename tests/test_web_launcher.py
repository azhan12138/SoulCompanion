from __future__ import annotations

from pathlib import Path
import unittest

from soulcompanion.avatar_assets import AvatarAsset
from soulcompanion.web_launcher import render_launcher_page, render_success_page


class WebLauncherRenderTest(unittest.TestCase):
    def test_launcher_page_escapes_names_and_hides_paths(self) -> None:
        asset = AvatarAsset(
            id="abc123",
            category="线条<小狗>",
            name="小白&朋友",
            path=Path("C:/Users/15002/Desktop/图片库/线条小狗/小白.gif"),
            media_type="image/gif",
        )

        page = render_launcher_page([asset], "token")

        self.assertIn("线条&lt;小狗&gt;", page)
        self.assertIn("小白&amp;朋友", page)
        self.assertIn("/asset/abc123?token=token", page)
        self.assertNotIn("C:/Users", page)
        self.assertNotIn("Desktop", page)

    def test_success_page_escapes_selected_asset(self) -> None:
        asset = AvatarAsset(
            id="abc123",
            category="哪吒",
            name="哪吒<script>",
            path=Path("avatar.gif"),
            media_type="image/gif",
        )

        page = render_success_page(asset)

        self.assertIn("哪吒&lt;script&gt;", page)
        self.assertNotIn("<script>", page)


if __name__ == "__main__":
    unittest.main()
