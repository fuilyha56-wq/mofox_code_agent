"""MoFox Code Agent Computer Use 工具——鼠标、键盘、屏幕操作。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Annotated, cast

from src.app.plugin_system.base import BaseTool
from src.kernel.logger import get_logger

from ..config import MoFoxCodeAgentConfig

logger = get_logger("mofox_code_agent_computer_use")


class ScreenshotAndLookTool(BaseTool):
    """截取桌面截图并返回截图路径，供主模型识图。"""

    tool_name = "screenshot_and_look"
    tool_description = (
        "截取当前桌面截图并保存到 workspace/screenshots/，返回截图文件路径。"
        "截图会自动作为图片发送给主模型进行视觉分析。"
        "用于 computer use 流程中观察当前屏幕状态。"
    )

    async def execute(
        self,
        question: Annotated[str, "对屏幕内容的具体问题，例如'当前打开了什么窗口'或'某个按钮在哪里'"] = "描述当前屏幕上的所有可见 UI 元素、窗口、按钮及其位置",
    ) -> tuple[bool, str]:
        """截图并返回路径，由 Agent 将图片注入下一轮 LLM 请求。"""

        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        screenshots_dir = Path(config.workspace.workspace_dir) / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        output_path = screenshots_dir / f"cu_screenshot_{timestamp}.png"

        try:
            from PIL import ImageGrab

            image = ImageGrab.grab(all_screens=True)
        except Exception:
            try:
                import mss
                from PIL import Image

                with mss.mss() as sct:
                    monitor = sct.monitors[0]
                    raw = sct.grab(monitor)
                    image = Image.frombytes("RGB", raw.size, raw.rgb)
            except Exception as e:
                return False, f"截图失败: {e}"

        image.save(str(output_path))
        # 返回特殊标记行，Agent 的 _execute_tool_calls 据此将图片注入下一轮 LLM 请求
        return True, f"[SCREENSHOT]{output_path}[/SCREENSHOT]\n截图已保存到: {output_path}\n请根据截图分析屏幕内容，回答: {question}"


class MouseClickTool(BaseTool):
    """鼠标点击操作。"""

    tool_name = "mouse_click"
    tool_description = "在屏幕指定坐标执行鼠标点击。坐标基于屏幕左上角 (0,0)。"

    async def execute(
        self,
        x: Annotated[int, "点击的 X 坐标（像素）"],
        y: Annotated[int, "点击的 Y 坐标（像素）"],
        button: Annotated[str, "鼠标按钮：left、right 或 middle"] = "left",
        clicks: Annotated[int, "点击次数：1=单击，2=双击"] = 1,
    ) -> tuple[bool, str]:
        """执行鼠标点击。"""

        try:
            import pyautogui

            pyautogui.click(x=x, y=y, button=button, clicks=clicks)
            action = "双击" if clicks == 2 else "点击"
            btn = {"left": "左键", "right": "右键", "middle": "中键"}.get(button, button)
            return True, f"已{action}坐标 ({x}, {y})，按钮: {btn}"
        except Exception as e:
            return False, f"鼠标点击失败: {e}"


class MouseMoveTool(BaseTool):
    """鼠标移动操作。"""

    tool_name = "mouse_move"
    tool_description = "将鼠标移动到屏幕指定坐标，不点击。用于悬停等操作。"

    async def execute(
        self,
        x: Annotated[int, "目标 X 坐标（像素）"],
        y: Annotated[int, "目标 Y 坐标（像素）"],
    ) -> tuple[bool, str]:
        """移动鼠标。"""

        try:
            import pyautogui

            pyautogui.moveTo(x=x, y=y)
            return True, f"鼠标已移动到 ({x}, {y})"
        except Exception as e:
            return False, f"鼠标移动失败: {e}"


class MouseDragTool(BaseTool):
    """鼠标拖拽操作。"""

    tool_name = "mouse_drag"
    tool_description = "从起点拖拽鼠标到终点。用于拖动窗口、选择文本等。"

    async def execute(
        self,
        start_x: Annotated[int, "起点 X 坐标（像素）"],
        start_y: Annotated[int, "起点 Y 坐标（像素）"],
        end_x: Annotated[int, "终点 X 坐标（像素）"],
        end_y: Annotated[int, "终点 Y 坐标（像素）"],
        button: Annotated[str, "鼠标按钮：left 或 right"] = "left",
    ) -> tuple[bool, str]:
        """执行鼠标拖拽。"""

        try:
            import pyautogui

            pyautogui.moveTo(start_x, start_y)
            pyautogui.drag(end_x - start_x, end_y - start_y, button=button, duration=0.5)
            return True, f"已从 ({start_x}, {start_y}) 拖拽到 ({end_x}, {end_y})"
        except Exception as e:
            return False, f"鼠标拖拽失败: {e}"


class MouseScrollTool(BaseTool):
    """鼠标滚轮操作。"""

    tool_name = "mouse_scroll"
    tool_description = "在当前位置滚动鼠标滚轮。正数向上滚，负数向下滚。"

    async def execute(
        self,
        amount: Annotated[int, "滚动量：正数向上，负数向下，数值越大滚动越多"],
        x: Annotated[int, "滚动位置 X 坐标（像素）；-1 表示当前位置"] = -1,
        y: Annotated[int, "滚动位置 Y 坐标（像素）；-1 表示当前位置"] = -1,
    ) -> tuple[bool, str]:
        """执行鼠标滚轮。"""

        try:
            import pyautogui

            if x >= 0 and y >= 0:
                pyautogui.moveTo(x, y)
            pyautogui.scroll(amount)
            direction = "上" if amount > 0 else "下"
            return True, f"已向{direction}滚动 {abs(amount)} 格"
        except Exception as e:
            return False, f"鼠标滚轮失败: {e}"


class KeyboardTypeTool(BaseTool):
    """键盘输入文字。"""

    tool_name = "keyboard_type"
    tool_description = "在当前焦点位置输入文字。中文会优先使用剪贴板粘贴。"

    async def execute(
        self,
        text: Annotated[str, "要输入的文字内容"],
        interval: Annotated[float, "每个字符输入间隔（秒）"] = 0.02,
    ) -> tuple[bool, str]:
        """输入文字。"""

        try:
            import pyautogui

            if text.isascii():
                pyautogui.typewrite(text, interval=interval)
            else:
                import pyperclip

                pyperclip.copy(text)
                pyautogui.hotkey("ctrl", "v")
            return True, f"已输入文字: {text[:50]}{'...' if len(text) > 50 else ''}"
        except Exception as e:
            return False, f"键盘输入失败: {e}"


class KeyboardPressTool(BaseTool):
    """键盘按键/组合键。"""

    tool_name = "keyboard_press"
    tool_description = "按下键盘按键或组合键。组合键用 + 连接，例如 ctrl+c、alt+f4、ctrl+shift+s。"

    async def execute(
        self,
        keys: Annotated[str, "按键或组合键，例如 enter、escape、ctrl+c、alt+f4"],
    ) -> tuple[bool, str]:
        """按下按键。"""

        try:
            import pyautogui

            if "+" in keys:
                key_parts = [key.strip() for key in keys.split("+")]
                pyautogui.hotkey(*key_parts)
                return True, f"已按下组合键: {keys}"
            pyautogui.press(keys.strip())
            return True, f"已按下按键: {keys}"
        except Exception as e:
            return False, f"按键操作失败: {e}"


class OpenApplicationTool(BaseTool):
    """打开应用或文件。"""

    tool_name = "open_application"
    tool_description = "通过系统方式打开应用、文件或 URL。Windows 下使用 os.startfile。"

    async def execute(
        self,
        target: Annotated[str, "应用名、文件路径、文件夹路径或 URL，例如 notepad、calc、C:/path/file.txt"],
    ) -> tuple[bool, str]:
        """打开目标。"""

        try:
            import os
            import subprocess

            if hasattr(os, "startfile"):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", target])
            return True, f"已请求打开: {target}"
        except Exception as e:
            try:
                import subprocess

                subprocess.Popen(target, shell=False)
                return True, f"已启动应用: {target}"
            except Exception as e2:
                return False, f"打开失败: startfile={e}; subprocess={e2}"
