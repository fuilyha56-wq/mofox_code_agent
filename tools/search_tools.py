"""MoFox Code Agent 搜索工具。"""
from __future__ import annotations

import fnmatch
from typing import Annotated, cast

from src.app.plugin_system.base import BaseTool

from ..config import MoFoxCodeAgentConfig
from ..utils import resolve_allowed_path


DEFAULT_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


class SearchFilesTool(BaseTool):
    """按 glob 模式搜索文件。"""

    tool_name = "search_files"
    tool_description = "在 allowed_roots 内按文件名 glob 模式搜索文件，例如 '*.py'、'**/config.py'。"

    async def execute(
        self,
        root: Annotated[str, "搜索根目录，必须位于 allowed_roots 内"],
        pattern: Annotated[str, "文件名 glob 模式，例如 '*.py' 或 '**/README.md'"],
        limit: Annotated[int, "最多返回多少条结果"] = 100,
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            base = resolve_allowed_path(config, root)
            if not base.exists() or not base.is_dir():
                return False, f"搜索根目录无效: {root}"
            max_items = max(1, min(limit, 500))
            results: list[str] = []
            for path in base.rglob("*"):
                if len(results) >= max_items:
                    break
                if any(part in DEFAULT_SKIP_DIRS for part in path.parts):
                    continue
                if path.is_file():
                    rel = path.relative_to(base).as_posix()
                    if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(path.name, pattern):
                        results.append(path.as_posix())
            return True, "\n".join(results) or "未找到匹配文件"
        except Exception as e:
            return False, f"搜索文件失败: {e}"


class GrepTextTool(BaseTool):
    """搜索文本内容。"""

    tool_name = "grep_text"
    tool_description = "在 allowed_roots 内搜索文本内容。适合查找函数名、配置项、关键字。"

    async def execute(
        self,
        root: Annotated[str, "搜索根目录，必须位于 allowed_roots 内"],
        query: Annotated[str, "要搜索的文本，按普通字符串匹配（非正则）"],
        file_pattern: Annotated[str, "文件名 glob 过滤，例如 '*.py' 或 '*' "] = "*",
        limit: Annotated[int, "最多返回多少条匹配行"] = 100,
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            base = resolve_allowed_path(config, root)
            if not base.exists() or not base.is_dir():
                return False, f"搜索根目录无效: {root}"
            if not query:
                return False, "query 不能为空"
            max_items = max(1, min(limit, 500))
            results: list[str] = []
            for path in base.rglob("*"):
                if len(results) >= max_items:
                    break
                if any(part in DEFAULT_SKIP_DIRS for part in path.parts):
                    continue
                if not path.is_file():
                    continue
                rel = path.relative_to(base).as_posix()
                if not (fnmatch.fnmatch(rel, file_pattern) or fnmatch.fnmatch(path.name, file_pattern)):
                    continue
                try:
                    if path.stat().st_size > config.workspace.max_read_bytes:
                        continue
                    text = path.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                for line_no, line in enumerate(text.splitlines(), 1):
                    if query in line:
                        results.append(f"{path.as_posix()}:{line_no}: {line.strip()[:200]}")
                        if len(results) >= max_items:
                            break
            return True, "\n".join(results) or "未找到匹配文本"
        except Exception as e:
            return False, f"搜索文本失败: {e}"
