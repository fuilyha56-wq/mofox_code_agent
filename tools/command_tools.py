"""MoFox Code Agent 命令执行工具。"""
from __future__ import annotations

import asyncio
import shlex
from typing import Annotated, cast

from src.app.plugin_system.base import BaseTool

from ..config import MoFoxCodeAgentConfig
from ..utils import resolve_allowed_path


DANGEROUS_COMMANDS = {
    "rm",
    "rmdir",
    "del",
    "erase",
    "format",
    "shutdown",
    "reboot",
    "poweroff",
    "taskkill",
    "kill",
    "reg",
    "regedit",
    "diskpart",
    "powershell",
    "pwsh",
    "cmd",
}

DANGEROUS_TOKENS = {"&&", "||", ";", "|", ">", ">>", "<", "`", "$()"}


class RunCommandTool(BaseTool):
    """在白名单目录中执行安全命令。"""

    tool_name = "run_command"
    tool_description = (
        "在 allowed_roots 内指定 cwd 执行白名单命令。"
        "用于 git status、运行测试、执行 Python/NPM 脚本等。"
        "禁止 shell 管道、重定向和危险命令。"
    )

    async def execute(
        self,
        command: Annotated[str, "要执行的命令，例如 'git status' 或 'python -m pytest'"],
        cwd: Annotated[str, "工作目录，必须位于 allowed_roots 内"],
        timeout_seconds: Annotated[int, "超时时间（秒）；0 表示使用配置默认值"] = 0,
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            workdir = resolve_allowed_path(config, cwd)
            if not workdir.exists() or not workdir.is_dir():
                return False, f"cwd 不是有效目录: {cwd}"

            args = shlex.split(command, posix=False)
            if not args:
                return False, "命令不能为空"

            executable = args[0].strip().lower()
            if executable in DANGEROUS_COMMANDS:
                return False, f"禁止执行危险命令: {executable}"
            if executable not in {cmd.lower() for cmd in config.workspace.allowed_commands}:
                return False, f"命令不在白名单中: {executable}；允许: {', '.join(config.workspace.allowed_commands)}"
            if any(token in command for token in DANGEROUS_TOKENS):
                return False, "命令包含管道、重定向或 shell 连接符，已拒绝"

            timeout = timeout_seconds if timeout_seconds > 0 else config.workspace.max_command_seconds
            timeout = max(1, min(timeout, config.workspace.max_command_seconds))
            proc = await asyncio.create_subprocess_exec(
                *args,
                cwd=str(workdir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return False, f"命令超时（>{timeout}s）: {command}"

            output = (stdout + stderr).decode("utf-8", errors="replace")
            data = output.encode("utf-8", errors="replace")
            truncated = ""
            if len(data) > config.workspace.max_command_output_bytes:
                output = data[: config.workspace.max_command_output_bytes].decode("utf-8", errors="replace")
                truncated = "\n[输出已截断]"
            ok = proc.returncode == 0
            return ok, f"cwd: {workdir}\nexit_code: {proc.returncode}\n$ {command}\n{output}{truncated}".strip()
        except Exception as e:
            return False, f"命令执行失败: {e}"
