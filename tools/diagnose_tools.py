"""MoFox Code Agent 环境自检工具。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import cast

from src.app.plugin_system.base import BaseTool

from ..config import MoFoxCodeAgentConfig


class DiagnoseEnvironmentTool(BaseTool):
    """检查插件运行环境。"""

    tool_name = "diagnose_environment"
    tool_description = "检查 workspace、allowed_roots、Python 依赖、Playwright Chromium 等环境状态。发布部署或功能异常时优先调用。"

    async def execute(self) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        lines: list[str] = []
        ok = True

        workspace = Path(config.workspace.workspace_dir)
        lines.append(f"workspace_dir: {workspace}")
        if workspace.exists() and workspace.is_dir():
            lines.append("  OK: workspace 存在")
        else:
            ok = False
            lines.append("  FAIL: workspace 不存在或不是目录")
        try:
            test_file = workspace / ".mofox_code_agent_write_test"
            test_file.write_text("ok", encoding="utf-8")
            test_file.unlink(missing_ok=True)
            lines.append("  OK: workspace 可写")
        except Exception as e:
            ok = False
            lines.append(f"  FAIL: workspace 不可写: {e}")

        lines.append("allowed_roots:")
        for root in config.workspace.allowed_roots:
            path = Path(root)
            status = "OK" if path.exists() else "WARN"
            lines.append(f"  {status}: {root}")

        deps = ["pyautogui", "pyperclip", "PIL", "mss", "playwright"]
        lines.append("Python 依赖:")
        for dep in deps:
            found = importlib.util.find_spec(dep) is not None
            if not found and dep != "playwright":
                ok = False
            lines.append(f"  {'OK' if found else 'FAIL'}: {dep}")

        if importlib.util.find_spec("playwright") is not None:
            try:
                from playwright.async_api import async_playwright

                pw = await async_playwright().start()
                try:
                    browser = await pw.chromium.launch(headless=True)
                    await browser.close()
                    lines.append("  OK: Playwright Chromium 可启动")
                finally:
                    await pw.stop()
            except Exception as e:
                ok = False
                lines.append(f"  FAIL: Playwright Chromium 不可用: {e}")
                lines.append("  提示: 请执行 python -m playwright install chromium")
        else:
            ok = False
            lines.append("  FAIL: 未安装 playwright")

        return ok, "\n".join(lines)
