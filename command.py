"""MoFox Code Agent 命令组件。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.app.plugin_system.base import BaseCommand, cmd_route
from src.app.plugin_system.api import llm_api, send_api
from src.core.components.types import ChatType, PermissionLevel
from src.core.models.message import MessageType
from src.kernel.logger import get_logger

from .config import MoFoxCodeAgentConfig
from .tools import DeletePathTool, ScreenshotDesktopTool, ZipFolderTool
from .utils import get_send_path, human_size, is_allowed_group, is_master_user, resolve_allowed_path

logger = get_logger("mofox_code_command")


class MoFoxCodeCommand(BaseCommand):
    """MoFox Code Agent 命令入口。"""

    command_name: str = "code"
    command_description: str = "MoFox 智能代码助手"
    permission_level = PermissionLevel.USER
    chat_type = ChatType.ALL
    command_prefix = "/"

    def _config(self) -> MoFoxCodeAgentConfig:
        return self.plugin.config  # type: ignore[return-value]

    def _check_access(self) -> tuple[bool, str | None]:
        config = self._config()
        if not is_master_user(config, getattr(self, "message", None) and getattr(self.message, "sender_id", "") or ""):
            return False, None
        return True, None

    def _stream_context(self) -> tuple[str, str | None, str | None]:
        message = getattr(self, "_message", None) or getattr(self, "message", None)
        if message is None:
            return self.stream_id, None, None
        stream_id = getattr(message, "stream_id", self.stream_id)
        chat_type = getattr(message, "chat_type", None)
        sender_id = getattr(message, "sender_id", None)
        group_id = getattr(message, "group_id", None)
        if chat_type == "group" and not group_id:
            group_id = getattr(message, "target_group_id", None)
        return stream_id, sender_id, group_id

    def _ensure_master(self) -> tuple[bool, str]:
        config = self._config()
        _, sender_id, group_id = self._stream_context()
        if sender_id is None or not is_master_user(config, sender_id):
            if config.permission.deny_non_master_silently:
                return False, ""
            return False, "仅 master 账号可使用此插件"
        if group_id is not None and not is_allowed_group(config, group_id):
            return False, "当前群未授权使用此插件"
        return True, ""

    @cmd_route()
    async def root(self) -> tuple[bool, str]:
        """显示帮助。"""
        return True, (
            "可用命令:\n"
            "/code help\n"
            "/code roots\n"
            "/code ls <path>\n"
            "/code read <path>\n"
            "/code write <path> <content>\n"
            "/code append <path> <content>\n"
            "/code send <path>\n"
            "/code zip <source_dir> <output_zip>\n"
            "/code delete <path>\n"
            "/code screenshot [output_path]\n"
        )

    @cmd_route("help")
    async def help(self) -> tuple[bool, str]:
        """显示帮助。"""
        return await self.root()

    @cmd_route("roots")
    async def roots(self) -> tuple[bool, str]:
        """显示允许目录。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        roots = self._config().workspace.allowed_roots
        return True, "\n".join(f"- {root}" for root in roots)

    @cmd_route("ls")
    async def ls(self, path: str) -> tuple[bool, str]:
        """列出目录内容。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        target = resolve_allowed_path(self._config(), path)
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

    @cmd_route("read")
    async def read(self, path: str) -> tuple[bool, str]:
        """读取文件。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        config = self._config()
        target = resolve_allowed_path(config, path)
        if not target.exists():
            return False, f"文件不存在: {path}"
        if not target.is_file():
            return False, f"不是文件: {path}"
        if target.stat().st_size > config.workspace.max_read_bytes:
            return False, f"文件过大，超过读取限制: {human_size(target.stat().st_size)}"
        return True, target.read_text(encoding="utf-8", errors="replace")

    @cmd_route("write")
    async def write(self, path: str, content: str) -> tuple[bool, str]:
        """写入文件。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        config = self._config()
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

    @cmd_route("append")
    async def append(self, path: str, content: str) -> tuple[bool, str]:
        """追加文件内容。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        config = self._config()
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

    @cmd_route("send")
    async def send(self, path: str) -> tuple[bool, str]:
        """发送文件。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        config = self._config()
        target = resolve_allowed_path(config, path)
        if not target.exists() or not target.is_file():
            return False, f"文件不存在: {path}"
        if target.stat().st_size > config.workspace.max_send_file_bytes:
            return False, f"文件过大，超过发送限制: {human_size(target.stat().st_size)}"
        stream_id, _, _ = self._stream_context()
        send_path = get_send_path(config, target)
        success = await send_api.send_custom(send_path, MessageType.FILE, stream_id, "qq")
        if not success:
            return False, f"文件发送失败: {send_path}"
        return True, f"已发送: {path}"

    @cmd_route("zip")
    async def zip_folder(self, source_dir: str, output_zip: str) -> tuple[bool, str]:
        """压缩文件夹。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        return await ZipFolderTool(self.plugin).execute(source_dir, output_zip)

    @cmd_route("delete")
    async def delete(self, path: str) -> tuple[bool, str]:
        """删除允许删除的文件或文件夹。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        return await DeletePathTool(self.plugin).execute(path)

    @cmd_route("screenshot")
    async def screenshot(self, output_path: str = "") -> tuple[bool, str]:
        """截取桌面截图。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        success, result = await ScreenshotDesktopTool(self.plugin).execute(output_path)
        if not success:
            return False, result
        # 截图命令只保存文件，不自动发送；需要发送可继续 /code send <path>
        return True, result

    @cmd_route("model")
    async def model(self) -> tuple[bool, str]:
        """显示当前插件模型设置。"""
        ok, msg = self._ensure_master()
        if not ok:
            return False, msg
        model_cfg = self._config().model
        effective = model_cfg.model_name or "actor"
        return True, (
            f"插件模型: {model_cfg.model_name or '(继承 actor)'}\n"
            f"生效模型: {effective}\n"
            f"temperature: {model_cfg.temperature}\n"
            f"max_tokens: {model_cfg.max_tokens}"
        )

    async def execute(self, message_text: str) -> tuple[bool, str]:
        """处理子路由命令并主动发送回复。"""
        ok, msg = self._ensure_master()
        if not ok:
            if msg:
                await send_api.send_text(msg, self.stream_id, reply_to=self.message_id or None)
            return False, msg

        success, result = await super().execute(message_text)
        if result:
            await send_api.send_text(result, self.stream_id, reply_to=self.message_id or None)
        return success, result

    async def resolve_model_set(self):
        """解析插件模型集。"""
        model_cfg = self._config().model
        if model_cfg.model_name:
            return llm_api.get_model_set_by_name(
                model_cfg.model_name,
                temperature=model_cfg.temperature,
                max_tokens=model_cfg.max_tokens,
            )
        return llm_api.get_model_set_by_task("actor")
