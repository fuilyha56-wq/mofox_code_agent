"""MoFox Code Agent 私有文件工具。"""
from __future__ import annotations

from typing import Annotated, cast

from src.app.plugin_system.api import send_api
from src.app.plugin_system.base import BaseTool
from src.core.models.message import MessageType

from ..config import MoFoxCodeAgentConfig
from ..utils import get_send_path, human_size, resolve_allowed_path


class GetAllowedRootsTool(BaseTool):
    """查看允许访问的根目录。"""

    tool_name = "get_allowed_roots"
    tool_description = "查看当前允许访问的根目录列表。任务中路径不明确时，先调用此工具确认可用目录。"

    async def execute(self) -> tuple[bool, str]:
        """返回 allowed_roots。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        roots = config.workspace.allowed_roots
        return True, "\n".join(f"- {root}" for root in roots) or "未配置 allowed_roots"


class ListDirectoryTool(BaseTool):
    """列出允许目录内的文件。"""

    tool_name = "list_directory"
    tool_description = "列出白名单目录内的文件和子目录。路径不明确时使用第一个 allowed_root。"

    async def execute(
        self,
        path: Annotated[str, "要列出的目录绝对路径，必须位于 allowed_roots 内"],
    ) -> tuple[bool, str]:
        """列出目录内容。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        target = resolve_allowed_path(config, path)
        if not target.exists():
            return False, f"路径不存在: {path}"
        if not target.is_dir():
            return False, f"不是目录: {path}"
        lines: list[str] = []
        for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            label = "[DIR]" if item.is_dir() else "[FILE]"
            size = f" ({human_size(item.stat().st_size)})" if item.is_file() else ""
            lines.append(f"{label} {item.name}{size}")
        return True, "\n".join(lines) or "（空目录）"


class ReadFileTool(BaseTool):
    """读取允许目录内的文本文件。"""

    tool_name = "read_file"
    tool_description = "读取白名单目录内的文本文件内容。"

    async def execute(
        self,
        path: Annotated[str, "要读取的文件绝对路径，必须位于 allowed_roots 内"],
    ) -> tuple[bool, str]:
        """读取文本文件。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        target = resolve_allowed_path(config, path)
        if not target.exists():
            return False, f"文件不存在: {path}"
        if not target.is_file():
            return False, f"不是文件: {path}"
        size = target.stat().st_size
        if size > config.workspace.max_read_bytes:
            return False, f"文件过大，超过读取限制: {human_size(size)}"
        return True, target.read_text(encoding="utf-8", errors="replace")


class WriteFileTool(BaseTool):
    """写入允许目录内的文本文件。"""

    tool_name = "write_file"
    tool_description = "创建或覆盖白名单目录内的文本文件。"

    async def execute(
        self,
        path: Annotated[str, "要写入的文件绝对路径，必须位于 allowed_roots 内"],
        content: Annotated[str, "要写入文件的完整文本内容"],
    ) -> tuple[bool, str]:
        """写入文本文件。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        target = resolve_allowed_path(config, path)
        data = content.encode("utf-8")
        if len(data) > config.workspace.max_write_bytes:
            return False, "写入内容过大"
        if target.exists() and not config.workspace.allow_overwrite_file:
            return False, "当前配置不允许覆盖已有文件"
        if not target.exists() and not config.workspace.allow_create_file:
            return False, "当前配置不允许创建新文件"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return True, f"已写入: {path}"


class AppendFileTool(BaseTool):
    """追加允许目录内的文本文件。"""

    tool_name = "append_file"
    tool_description = "向白名单目录内的文本文件追加内容。"

    async def execute(
        self,
        path: Annotated[str, "要追加的文件绝对路径，必须位于 allowed_roots 内"],
        content: Annotated[str, "要追加到文件末尾的文本内容"],
    ) -> tuple[bool, str]:
        """追加文本文件。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        target = resolve_allowed_path(config, path)
        data = content.encode("utf-8")
        if len(data) > config.workspace.max_write_bytes:
            return False, "追加内容过大"
        if not target.exists() and not config.workspace.allow_create_file:
            return False, "当前配置不允许创建新文件"
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as f:
            f.write(content)
        return True, f"已追加: {path}"


class RenamePathTool(BaseTool):
    """重命名允许目录内的文件或文件夹。"""

    tool_name = "rename_path"
    tool_description = "重命名白名单目录内的文件或文件夹。只改名称，不移动到其他目录。目标已存在时会失败。"

    async def execute(
        self,
        path: Annotated[str, "要重命名的文件或文件夹绝对路径，必须位于 allowed_roots 内"],
        new_name: Annotated[str, "新名称，只能是名称，不能包含路径分隔符"],
    ) -> tuple[bool, str]:
        """重命名文件或文件夹。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        source = resolve_allowed_path(config, path)
        if not source.exists():
            return False, f"路径不存在: {path}"
        if "/" in new_name or "\\" in new_name or not new_name.strip():
            return False, "new_name 只能是文件/文件夹名称，不能包含路径分隔符"
        target = resolve_allowed_path(config, str(source.parent / new_name.strip()))
        if target.exists():
            return False, f"目标已存在: {target}"
        source.rename(target)
        return True, f"已重命名: {source} -> {target}"


class SendFileTool(BaseTool):
    """发送允许目录内的文件到当前聊天。"""

    tool_name = "send_file"
    tool_description = "把白名单目录内的本地文件发送到当前 QQ 聊天。仅用于发送真实文件，不用于发送普通文本。"

    async def execute(
        self,
        path: Annotated[str, "要发送的文件绝对路径，必须位于 allowed_roots 内"],
        stream_id: Annotated[str, "当前聊天流 ID；通常由 Agent 自动注入"] = "",
    ) -> tuple[bool, str]:
        """发送文件。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        target = resolve_allowed_path(config, path)
        if not target.exists() or not target.is_file():
            return False, f"文件不存在: {path}"
        size = target.stat().st_size
        if size > config.workspace.max_send_file_bytes:
            return False, f"文件过大，超过发送限制: {human_size(size)}"
        if not stream_id:
            return False, "缺少 stream_id，无法确定发送目标"
        send_path = get_send_path(config, target)
        success = await send_api.send_custom(send_path, MessageType.FILE, stream_id, "qq")
        if not success:
            return False, f"文件发送失败: {send_path}"
        return True, f"已发送文件: {path}"
