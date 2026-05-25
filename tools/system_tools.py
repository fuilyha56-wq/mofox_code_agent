"""MoFox Code Agent 私有系统工具。"""
from __future__ import annotations

import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Annotated, cast

from src.app.plugin_system.base import BaseTool

from ..config import MoFoxCodeAgentConfig
from ..utils import human_size, resolve_allowed_path


class ZipFolderTool(BaseTool):
    """将允许目录内的文件夹压缩为 zip。"""

    tool_name = "zip_folder"
    tool_description = "把白名单目录内的文件夹压缩为 zip 文件。"

    async def execute(
        self,
        source_dir: Annotated[str, "要压缩的文件夹绝对路径，必须位于 allowed_roots 内"],
        output_zip: Annotated[str, "输出 zip 文件绝对路径，必须位于 allowed_roots 内"],
    ) -> tuple[bool, str]:
        """压缩文件夹。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        source = resolve_allowed_path(config, source_dir)
        output = resolve_allowed_path(config, output_zip)
        if not source.exists() or not source.is_dir():
            return False, f"源文件夹不存在: {source_dir}"
        if output.suffix.lower() != ".zip":
            return False, "output_zip 必须以 .zip 结尾"

        total_size = 0
        files: list[Path] = []
        for path in source.rglob("*"):
            if path.is_file():
                if path.resolve() == output.resolve():
                    continue
                total_size += path.stat().st_size
                if total_size > config.workspace.max_zip_bytes:
                    return False, f"源文件夹过大，超过压缩限制: {human_size(total_size)}"
                files.append(path)

        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in files:
                zf.write(file_path, file_path.relative_to(source))
        return True, f"已压缩: {source} -> {output} ({human_size(output.stat().st_size)})"


class DeletePathTool(BaseTool):
    """删除允许目录内的文件或文件夹。"""

    tool_name = "delete_path"
    tool_description = "删除白名单目录内的文件或文件夹。默认只允许删除 .zip 文件，目录删除需配置开启。"

    async def execute(
        self,
        path: Annotated[str, "要删除的文件或文件夹绝对路径，必须位于 allowed_roots 内"],
    ) -> tuple[bool, str]:
        """删除路径。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        target = resolve_allowed_path(config, path)
        if not target.exists():
            return False, f"路径不存在: {path}"

        if target.is_dir():
            if not config.workspace.allow_delete_directory:
                return False, "当前配置不允许删除文件夹"
            shutil.rmtree(target)
            return True, f"已删除文件夹: {target}"

        if not config.workspace.allow_delete_file:
            return False, "当前配置不允许删除文件"
        allowed_exts = {ext.lower() for ext in config.workspace.deletable_extensions}
        if allowed_exts and target.suffix.lower() not in allowed_exts:
            return False, f"当前配置不允许删除 {target.suffix or '无扩展名'} 文件"
        target.unlink()
        return True, f"已删除文件: {target}"


class ScreenshotDesktopTool(BaseTool):
    """截取桌面截图并保存为 png。"""

    tool_name = "screenshot_desktop"
    tool_description = "截取当前桌面截图，保存到白名单目录内的 png 文件。"

    async def execute(
        self,
        output_path: Annotated[str, "截图输出 png 绝对路径；为空时保存到 workspace/screenshots/"] = "",
    ) -> tuple[bool, str]:
        """截取桌面。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        if not output_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshots_dir = Path(config.workspace.workspace_dir) / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(screenshots_dir / f"screenshot_{timestamp}.png")
        output = resolve_allowed_path(config, output_path)
        if output.suffix.lower() != ".png":
            return False, "截图输出路径必须是 .png 文件"
        output.parent.mkdir(parents=True, exist_ok=True)

        try:
            from PIL import ImageGrab

            image = ImageGrab.grab(all_screens=True)
            image.save(output)
        except Exception as pil_error:
            try:
                import mss
                from PIL import Image

                with mss.mss() as sct:
                    monitor = sct.monitors[0]
                    raw = sct.grab(monitor)
                    image = Image.frombytes("RGB", raw.size, raw.rgb)
                    image.save(output)
            except Exception as mss_error:
                return False, f"截图失败: PIL={pil_error}; mss={mss_error}"

        return True, f"已截图: {output} ({human_size(output.stat().st_size)})"
