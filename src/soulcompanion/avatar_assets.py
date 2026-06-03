"""Avatar asset discovery and validation."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os

SUPPORTED_AVATAR_SUFFIXES = (".gif", ".png", ".webp", ".jpg", ".jpeg")


@dataclass(frozen=True)
class AvatarAsset:
    id: str
    category: str
    name: str
    path: Path
    media_type: str


def is_supported_avatar(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in SUPPORTED_AVATAR_SUFFIXES


def media_type_for_path(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".gif":
        return "image/gif"
    if suffix == ".png":
        return "image/png"
    if suffix == ".webp":
        return "image/webp"
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    return "application/octet-stream"


def default_avatar_directories() -> list[Path]:
    directories: list[Path] = []
    env_dir = os.getenv("SOULCOMPANION_ASSET_DIR")
    if env_dir:
        directories.append(Path(env_dir))
    directories.append(Path.cwd() / "assets")
    directories.append(Path.cwd() / "data" / "assets")
    directories.append(Path(__file__).resolve().parent / "assets")
    return directories


def first_avatar_in_directories(directories: list[Path]) -> Path | None:
    for directory in directories:
        if not directory.exists() or not directory.is_dir():
            continue
        for suffix in SUPPORTED_AVATAR_SUFFIXES:
            for path in sorted(directory.glob(f"*{suffix}"), key=lambda item: item.name.casefold()):
                if is_supported_avatar(path):
                    return path
    return None


def resolve_default_avatar(explicit_file: Path | str | None = None) -> Path | None:
    if explicit_file:
        path = Path(explicit_file)
        if is_supported_avatar(path):
            return path

    env_file = os.getenv("SOULCOMPANION_ASSET_FILE")
    if env_file:
        path = Path(env_file)
        if is_supported_avatar(path):
            return path

    return first_avatar_in_directories(default_avatar_directories())


def scan_avatar_library(root: Path) -> list[AvatarAsset]:
    root = root.resolve()
    if not root.exists() or not root.is_dir():
        return []

    assets: list[AvatarAsset] = []
    for category_dir in sorted(
        (path for path in root.iterdir() if path.is_dir()),
        key=lambda item: item.name.casefold(),
    ):
        for path in sorted(category_dir.iterdir(), key=lambda item: item.name.casefold()):
            if not is_supported_avatar(path):
                continue
            resolved = path.resolve()
            try:
                relative = resolved.relative_to(root)
            except ValueError:
                continue
            asset_id = sha256(relative.as_posix().encode("utf-8")).hexdigest()[:16]
            assets.append(
                AvatarAsset(
                    id=asset_id,
                    category=category_dir.name,
                    name=path.stem,
                    path=resolved,
                    media_type=media_type_for_path(path),
                )
            )
    return assets
