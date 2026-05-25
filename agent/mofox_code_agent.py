"""MoFox Code Agent 智能执行器。"""
from __future__ import annotations

import json
from typing import Any, Annotated, cast

from src.app.plugin_system.api import llm_api
from src.core.components import BaseAgent
from src.core.components.types import ChatType
from src.kernel.llm import LLMPayload, ROLE
from src.kernel.llm.payload import Image as LLMImage, Text, ToolResult
from src.kernel.logger import get_logger

from ..config import MoFoxCodeAgentConfig
from ..tools import (
    AppendFileTool,
    BrowserClickTool,
    BrowserCloseTool,
    BrowserOpenTool,
    BrowserPressTool,
    BrowserScreenshotTool,
    BrowserSnapshotTool,
    BrowserSwitchTabTool,
    BrowserTabsTool,
    BrowserTypeTool,
    BrowserWaitTool,
    DeletePathTool,
    DiagnoseEnvironmentTool,
    FinishTaskTool,
    GetAllowedRootsTool,
    GrepTextTool,
    KeyboardPressTool,
    KeyboardTypeTool,
    ListDirectoryTool,
    MouseClickTool,
    MouseDragTool,
    MouseMoveTool,
    MouseScrollTool,
    OpenApplicationTool,
    ReadFileTool,
    RenamePathTool,
    RunCommandTool,
    ScreenshotAndLookTool,
    ScreenshotDesktopTool,
    SearchFilesTool,
    SendFileTool,
    WriteFileTool,
    ZipFolderTool,
)

logger = get_logger("mofox_code_agent")


class MoFoxCodeAgent(BaseAgent):
    """MoFox 代码与文件操作 Agent。"""

    agent_name: str = "mofox_code"
    agent_description: str = (
        "MoFox 代码与电脑文件操作代理。"
        "可访问 Neo-MoFox 项目目录和用户桌面白名单目录。"
        "当用户要求查看、读取、创建、修改、重命名、整理、发送项目文件或桌面文件时调用。"
        "请把用户完整需求一次性传入 task_description；本 Agent 必须使用私有工具获取真实结果，并通过 finish_task 返回结果。"
    )
    chat_type: ChatType = ChatType.ALL
    dependencies: list[str] = []
    usables: list[type] = [
        GetAllowedRootsTool,
        ListDirectoryTool,
        ReadFileTool,
        WriteFileTool,
        AppendFileTool,
        RenamePathTool,
        ZipFolderTool,
        DeletePathTool,
        SearchFilesTool,
        GrepTextTool,
        RunCommandTool,
        DiagnoseEnvironmentTool,
        BrowserOpenTool,
        BrowserSnapshotTool,
        BrowserClickTool,
        BrowserTypeTool,
        BrowserPressTool,
        BrowserTabsTool,
        BrowserSwitchTabTool,
        BrowserWaitTool,
        BrowserScreenshotTool,
        BrowserCloseTool,
        ScreenshotDesktopTool,
        ScreenshotAndLookTool,
        MouseClickTool,
        MouseMoveTool,
        MouseDragTool,
        MouseScrollTool,
        KeyboardTypeTool,
        KeyboardPressTool,
        OpenApplicationTool,
        SendFileTool,
        FinishTaskTool,
    ]

    async def execute(
        self,
        task_description: Annotated[str, "用户的完整任务需求，请一次性传入"],
        **kwargs: Any,
    ) -> tuple[Annotated[bool, "是否成功"], Annotated[str | dict, "返回结果"]]:
        """执行任务。"""

        try:
            config = cast(MoFoxCodeAgentConfig, self.plugin.config)
            model_cfg = config.model
            if model_cfg.model_name:
                model_set = llm_api.get_model_set_by_name(
                    model_cfg.model_name,
                    temperature=model_cfg.temperature,
                    max_tokens=model_cfg.max_tokens,
                )
                logger.info(f"MoFoxCodeAgent 使用插件模型: {model_cfg.model_name}")
            else:
                model_set = llm_api.get_model_set_by_task("actor")
                logger.info("MoFoxCodeAgent 继承 actor 模型")

            request = self.create_llm_request(
                model_set=model_set,
                request_name="mofox_code_agent",
                with_usables=True,
            )
            request.add_payload(LLMPayload(ROLE.SYSTEM, Text(self._build_system_prompt(config))))
            request.add_payload(LLMPayload(ROLE.USER, Text(task_description)))

            return await self._run_tool_loop(request)
        except Exception as e:
            logger.error(f"MoFoxCodeAgent 执行失败: {e}", exc_info=True)
            return False, {"error": str(e)}

    def _build_system_prompt(self, config: MoFoxCodeAgentConfig) -> str:
        """构建 Agent 系统提示词。"""

        roots = "\n".join(f"- {root}" for root in config.workspace.allowed_roots)
        return (
            "你是 MoFox 的代码、文件与电脑操作执行层。\n"
            "你的职责是根据主 actor 交给你的任务，使用私有工具完成实际操作，并把结果交回主 actor。\n\n"
            "# 工作边界\n"
            "所有文件路径必须位于 allowed_roots 内：\n"
            f"{roots}\n\n"
            "# 可用能力\n"
            "- get_allowed_roots: 查看允许访问的根目录\n"
            "- list_directory: 列目录\n"
            "- read_file: 读取文本文件\n"
            "- write_file: 写入或覆盖文本文件\n"
            "- append_file: 追加文本文件\n"
            "- rename_path: 重命名文件或文件夹\n"
            "- zip_folder: 将文件夹压缩为 zip\n"
            "- delete_path: 删除允许删除的文件；默认只用于删除 .zip 临时文件\n"
            "- search_files: 按 glob 模式搜索文件\n"
            "- grep_text: 搜索文件内容关键字\n"
            "- run_command: 在 allowed_roots 内执行白名单命令\n"
            "- diagnose_environment: 检查插件依赖、workspace、Playwright 等环境状态\n"
            "- browser_open / browser_snapshot / browser_click / browser_type / browser_press / browser_tabs / browser_switch_tab / browser_wait / browser_screenshot / browser_close: Playwright 浏览器自动化\n"
            "- screenshot_desktop: 截取桌面并保存为 png\n"
            "- screenshot_and_look: 截取桌面截图，图片会自动发送给主模型进行视觉分析\n"
            "- mouse_click / mouse_move / mouse_drag / mouse_scroll: 鼠标操作\n"
            "- keyboard_type / keyboard_press: 键盘输入与快捷键\n"
            "- open_application: 打开应用、文件、文件夹或 URL\n"
            "- send_file: 把本地文件发送到当前 QQ 聊天\n"
            "- finish_task: 结束任务并返回结果\n\n"
            "# computer use 规则\n"
            "1. 网页/浏览器任务必须优先使用 browser_open、browser_snapshot、browser_click、browser_type、browser_press 等浏览器工具。\n"
            "2. 浏览器页面操作应先 browser_snapshot 获取 ref，再用 ref 点击或输入；不要用桌面截图坐标点击网页。\n"
            "3. 桌面应用/文件/文件夹/URL 的打开优先使用 open_application。\n"
            "4. 桌面视觉截图与鼠标坐标点击只作为兜底：仅在用户明确要求、浏览器工具不可用、或 open_application 无法完成时使用。\n"
            "5. 不要执行关闭系统、关机、格式化、批量删除等高风险操作。\n\n"
            "# 执行规则\n"
            "1. 如果用户没有给出明确路径，先调用 get_allowed_roots，然后优先使用第一个 allowed_root。\n"
            "2. 用户说“Neo-MoFox 项目根目录”或“项目根目录”时，使用配置中的 project_root："
            f"{config.workspace.project_root}。\n"
            "3. 用户说“桌面”时，使用配置中的 desktop_dir："
            f"{config.workspace.desktop_dir}。\n"
            f"4. 截图默认保存到 workspace/screenshots/（即 {config.workspace.workspace_dir}/screenshots/）。\n"
            "5. 先查看必要上下文，再修改文件。\n"
            "6. 必须用工具获取真实结果，不允许根据记忆或猜测回答文件列表、文件内容、路径状态。\n"
            "7. 写入、重命名、发送前确认路径在 allowed_roots 内。\n"
            "8. 失败时不要假装成功，要说明失败原因。\n"
            "9. 如果需要把文件发给用户，调用 send_file。\n"
            "10. 任务完成或无法继续时，必须调用 finish_task；finish_task 的 result 必须包含实际工具结果，例如完整文件列表、界面操作结果或失败原因。\n"
            "11. 你不是聊天人格，不要直接和用户闲聊；只向主 actor 返回事实结果。"
        )

    async def _run_tool_loop(self, request: Any) -> tuple[bool, str | dict]:
        """运行多轮 LLM + 私有工具循环。"""

        max_iterations = 12
        max_errors = 4
        error_count = 0
        no_tool_count = 0
        pending_screenshots: list[str] = []
        had_screenshot = False

        for iteration in range(max_iterations):
            had_screenshot = bool(pending_screenshots)
            try:
                response = await request.send(auto_append_response=True, stream=False)
            except Exception as e:
                error_count += 1
                logger.error(f"LLM 请求失败 ({error_count}/{max_errors}): {e}", exc_info=True)
                if error_count >= max_errors:
                    return False, {"error": f"LLM 请求失败次数过多: {e}"}
                continue

            if not response:
                error_count += 1
                if error_count >= max_errors:
                    return False, {"error": "LLM 多次无响应"}
                continue

            try:
                last_response = await response
            except Exception as e:
                error_count += 1
                logger.error(f"解析 LLM 响应失败 ({error_count}/{max_errors}): {e}", exc_info=True)
                if error_count >= max_errors:
                    return False, {"error": f"解析 LLM 响应失败次数过多: {e}"}
                continue

            request.payloads = response.payloads

            tool_calls = response.call_list
            if not tool_calls:
                # 如果本轮注入了截图，模型可能只分析截图而不调工具，这是合理的，不计数
                if not had_screenshot:
                    no_tool_count += 1
                logger.warning(f"MoFoxCodeAgent 第 {iteration + 1} 轮未调用工具，要求模型改用工具")
                if no_tool_count >= 3:
                    return False, {
                        "error": "模型连续未调用工具，无法确认真实文件状态",
                        "last_response": str(last_response),
                    }
                request.add_payload(
                    LLMPayload(
                        ROLE.USER,
                        Text(
                            "你刚刚没有调用工具。当前任务尚未结束，请根据上一张截图或已有工具结果继续执行。"
                            "如果能判断下一步操作，立即调用 mouse_click、keyboard_type、keyboard_press、mouse_scroll、open_application 等工具。"
                            "如果任务已经完成，调用 finish_task。不要只分析截图或只输出文字。"
                            "不要再次调用 screenshot_and_look，除非刚执行过点击、输入或滚动且需要确认结果。"
                        ),
                    )
                )
                continue

            no_tool_count = 0

            finished, final_result, success, screenshot_paths = await self._execute_tool_calls(request, tool_calls)
            if finished:
                return success, final_result if final_result else "任务已结束"

            # 暂存截图路径
            if screenshot_paths:
                pending_screenshots.extend(screenshot_paths)

            # 在 tool_result 已全部追加后，注入暂存的截图图片
            # 必须先插入一个 assistant 作为承接，否则 tool_result → user 不合法
            # 最终顺序: ... → assistant(tool_calls) → tool_result → assistant(截图说明) → user(image)
            if pending_screenshots:
                request.add_payload(LLMPayload(ROLE.ASSISTANT, Text("我已截取屏幕截图，接下来必须基于截图继续调用工具执行原始任务。")))
                for img_path in pending_screenshots:
                    try:
                        request.add_payload(
                            LLMPayload(
                                ROLE.USER,
                                [
                                    Text(
                                        "这是 screenshot_and_look 刚截取的屏幕截图。你必须基于这张图继续执行原始任务："
                                        "如果能判断下一步操作，立即调用 mouse_click、keyboard_type、keyboard_press、mouse_scroll、open_application 等工具；"
                                        "如果任务已经完成，调用 finish_task；"
                                        "不要只用文字描述截图内容；"
                                        "不要再次调用 screenshot_and_look，除非刚执行过点击、输入或滚动且需要确认结果。"
                                    ),
                                    LLMImage(img_path),
                                ],
                            )
                        )
                        logger.info(f"截图已注入 LLM 请求: {img_path}")
                    except Exception as e:
                        logger.error(f"注入截图到 LLM 请求失败: {e}", exc_info=True)
                pending_screenshots.clear()

        return False, {
            "error": f"达到最大工具循环轮次 {max_iterations}，任务未完成",
            "last_response": str(last_response),
        }

    async def _execute_tool_calls(
        self,
        request: Any,
        tool_calls: list[Any],
    ) -> tuple[bool, str | dict | None, bool, list[str]]:
        """执行一轮工具调用。返回 (finished, result, success, screenshot_paths)。"""

        screenshot_paths: list[str] = []

        for tool_call in tool_calls:
            tool_name = tool_call.name
            tool_args = tool_call.args
            tool_id = tool_call.id

            if isinstance(tool_args, str):
                try:
                    args: dict[str, Any] = json.loads(tool_args)
                except json.JSONDecodeError:
                    args = {}
            elif isinstance(tool_args, dict):
                args = dict(tool_args)
            else:
                args = {}

            if "send_file" in tool_name and not args.get("stream_id"):
                args["stream_id"] = self.stream_id

            try:
                success, result = await self.execute_local_usable(
                    usable_name=tool_name,
                    **args,
                )
            except Exception as e:
                logger.error(f"工具执行异常 {tool_name}: {e}", exc_info=True)
                success, result = False, f"工具执行异常: {e}"

            # 检测截图标记，提取图片路径
            if success and isinstance(result, str) and "[SCREENSHOT]" in result:
                import re
                match = re.search(r"\[SCREENSHOT\](.+?)\[/SCREENSHOT\]", result)
                if match:
                    screenshot_paths.append(match.group(1))
                    # 去掉标记，保留可读文本
                    result = result.replace(match.group(0), "").strip()

            request.add_payload(
                LLMPayload(
                    ROLE.TOOL_RESULT,
                    ToolResult(value=result, call_id=tool_id, name=tool_name),
                )
            )

            if "finish_task" in tool_name:
                return True, result, success, screenshot_paths

        return False, None, True, screenshot_paths

    async def go_activate(self) -> bool:
        """Agent 默认可用。"""

        return True
