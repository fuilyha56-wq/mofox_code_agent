"""MoFox Code Agent 工具函数。"""
from __future__ import annotations

from pathlib import Path

from .config import MoFoxCodeAgentConfig


def is_master_user(config: MoFoxCodeAgentConfig, user_id: str | int) -> bool:
    """检查是否为 master 账号。"""

    return str(user_id) in {str(uid) for uid in config.permission.master_user_ids}


def is_allowed_group(config: MoFoxCodeAgentConfig, group_id: str | int | None) -> bool:
    """检查群聊是否允许访问。"""

    if group_id is None:
        return True
    if not config.permission.allowed_group_ids:
        return True
    return str(group_id) in {str(gid) for gid in config.permission.allowed_group_ids}


def resolve_allowed_path(config: MoFoxCodeAgentConfig, raw_path: str) -> Path:
    """解析并校验路径是否位于允许目录内。"""

    candidate = Path(raw_path).expanduser().resolve()
    for root in config.workspace.allowed_roots:
        root_path = Path(root).expanduser().resolve()
        try:
            candidate.relative_to(root_path)
            return candidate
        except ValueError:
            continue
    raise ValueError(f"路径不在允许范围内: {raw_path}")


def human_size(size: int) -> str:
    """格式化文件大小。"""

    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.0f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def to_wsl_path(path: Path | str) -> str:
    """将 Windows 路径转换为 WSL /mnt/x 路径。"""

    p = Path(path)
    drive = p.drive
    if not drive:
        return p.as_posix()
    drive_letter = drive[0].lower()
    rest = p.as_posix()[len(drive):]
    return f"/mnt/{drive_letter}{rest}"


def get_send_path(config: MoFoxCodeAgentConfig, path: Path) -> str:
    """根据配置返回发送给 NapCat 的文件路径。"""

    if config.workspace.send_path_mode.lower() == "wsl":
        return to_wsl_path(path)
    return str(path)
