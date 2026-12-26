"""Evidence-based matching between Telegram videos and cloud files."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Literal

from .library import identity_from_name
from .naming import sanitize_component


MatchKind = Literal["confirmed", "suspected", "missing", "unverified"]


class CloudIndex:
    """Preserve the first identity/name match in inventory order."""

    def __init__(self, files: list[dict]):
        self.by_path = {}
        self.by_identity = {}
        self.by_name = {}
        for position, file in enumerate(files):
            remote = str(file["remote_path"])
            self.by_path[remote] = file
            path = PurePosixPath(remote)
            identity = identity_from_name(path.name)
            if identity:
                self.by_identity.setdefault(identity, file)
            if len(path.parts) >= 5:
                name = (path.parts[-4].casefold(), path.stem.casefold())
                self.by_name.setdefault(name, (position, remote))


def classify_cloud_video(
    video: dict,
    upload: dict | None,
    files: list[dict] | CloudIndex,
    *,
    verified: bool,
) -> tuple[MatchKind, str]:
    """A filename-only hit never becomes a confirmed backup."""
    if not verified:
        return "unverified", ""
    key = (int(video["chat_id"]), int(video["message_id"]))
    index = files if isinstance(files, CloudIndex) else CloudIndex(files)
    if upload and upload.get("status") == "completed" and upload.get("remote_path"):
        remote_path = str(upload["remote_path"])
        cloud_file = index.by_path.get(remote_path)
        if cloud_file and (
            int(upload.get("remote_size") or 0) > 0
            and int(cloud_file["size"]) == int(upload["remote_size"])
        ):
            return "confirmed", remote_path
    file = index.by_identity.get(key)
    if file:
        path = str(file["remote_path"])
        if upload and upload.get("status") != "completed":
            return "suspected", path
        if upload and int(upload.get("remote_size") or 0) != int(file["size"]):
            return "suspected", path
        if int(file["size"]) <= 0:
            return "suspected", path
        return "confirmed", path
    chat_name = sanitize_component(str(video.get("chat_title") or "未命名")).casefold()
    stem = sanitize_component(PurePosixPath(str(video.get("name") or "")).stem).casefold()
    matches = [index.by_name.get((chat_name, name)) for name in (stem, f"{stem}_tg_{key[1]}")]
    first = min((match for match in matches if match), default=None)
    return ("suspected", first[1]) if first else ("missing", "")
