"""MoFox Code Agent 任务结束工具。"""
from __future__ import annotations

from typing import Annotated

from src.app.plugin_system.base import BaseTool


class FinishTaskTool(BaseTool):
    """结束 Agent 任务并返回最终结果。"""

    tool_name = "finish_task"
    tool_description = "任务完成或无法继续时调用，向主 actor 返回最终结果。"

    async def execute(
        self,
        result: Annotated[str, "给主 actor 的最终结果，说明做了什么、改了哪些文件、是否有失败"],
        success: Annotated[bool, "任务是否成功完成"] = True,
    ) -> tuple[bool, str]:
        """结束任务。"""

        return success, result
