from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from soulcompanion.avatar_assets import (
    is_supported_avatar,
    media_type_for_path,
    resolve_default_avatar,
    scan_avatar_library,
)


class AvatarAssetsTest(unittest.TestCase):
    def test_scan_avatar_library_keeps_chinese_categories_and_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            category = root / "线条小狗"
            category.mkdir()
            first = category / "小鸡毛.gif"
            second = category / "小白.gif"
            ignored = category / "说明.txt"
            first.write_bytes(b"gif")
            second.write_bytes(b"gif")
            ignored.write_text("ignore", encoding="utf-8")

            assets = scan_avatar_library(root)

        self.assertEqual([asset.category for asset in assets], ["线条小狗", "线条小狗"])
        self.assertEqual([asset.name for asset in assets], ["小白", "小鸡毛"])
        self.assertEqual([asset.media_type for asset in assets], ["image/gif", "image/gif"])

    def test_scan_avatar_library_uses_opaque_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            category = root / "猪猪侠"
            category.mkdir()
            (category / "猪猪侠.gif").write_bytes(b"gif")

            asset = scan_avatar_library(root)[0]

        self.assertNotIn("猪猪侠", asset.id)
        self.assertNotIn(":", asset.id)
        self.assertNotIn("/", asset.id)
        self.assertNotIn("\\", asset.id)
        self.assertEqual(len(asset.id), 16)

    def test_supported_avatar_and_media_type(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gif = root / "a.gif"
            png = root / "b.png"
            txt = root / "c.txt"
            gif.write_bytes(b"gif")
            png.write_bytes(b"png")
            txt.write_bytes(b"txt")

            self.assertTrue(is_supported_avatar(gif))
            self.assertTrue(is_supported_avatar(png))
            self.assertFalse(is_supported_avatar(txt))
            self.assertEqual(media_type_for_path(gif), "image/gif")
            self.assertEqual(media_type_for_path(png), "image/png")
            self.assertEqual(media_type_for_path(root / "c.webp"), "image/webp")
            self.assertEqual(media_type_for_path(root / "d.jpg"), "image/jpeg")

    def test_resolve_default_avatar_prefers_explicit_then_env_then_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            explicit = root / "explicit.gif"
            env_file = root / "env.gif"
            directory = root / "assets"
            directory.mkdir()
            directory_file = directory / "directory.gif"
            explicit.write_bytes(b"gif")
            env_file.write_bytes(b"gif")
            directory_file.write_bytes(b"gif")

            with patch.dict(os.environ, {"SOULCOMPANION_ASSET_FILE": str(env_file)}, clear=True):
                self.assertEqual(resolve_default_avatar(explicit), explicit)

            with patch.dict(os.environ, {"SOULCOMPANION_ASSET_FILE": str(env_file)}, clear=True):
                self.assertEqual(resolve_default_avatar(), env_file)

            with patch.dict(os.environ, {"SOULCOMPANION_ASSET_DIR": str(directory)}, clear=True):
                self.assertEqual(resolve_default_avatar(), directory_file)


if __name__ == "__main__":
    unittest.main()
