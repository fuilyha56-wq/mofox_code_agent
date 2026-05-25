"""MoFox Code Agent Playwright 浏览器自动化工具。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, cast

from src.app.plugin_system.base import BaseTool

from ..config import MoFoxCodeAgentConfig


@dataclass
class BrowserSession:
    playwright: Any | None = None
    context: Any | None = None
    page: Any | None = None
    refs: dict[str, int] = field(default_factory=dict)


_session = BrowserSession()


INTERACTIVE_SELECTORS = "button, a, input, textarea, select, [role=button], [role=link], [contenteditable=true]"


async def _ensure_browser(config: MoFoxCodeAgentConfig) -> Any:
    """启动或复用 Playwright 浏览器页面。"""

    if not config.browser.enabled:
        raise RuntimeError("浏览器自动化已在配置中禁用")

    if _session.page is not None and not _session.page.is_closed():
        return _session.page

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("未安装 playwright，请执行: pip install playwright && python -m playwright install chromium") from exc

    if _session.playwright is None:
        _session.playwright = await async_playwright().start()

    profile_dir = config.browser.browser_profile_dir.strip()
    if not profile_dir:
        profile_dir = str(Path(config.workspace.workspace_dir) / "browser_profile")
    Path(profile_dir).mkdir(parents=True, exist_ok=True)

    _session.context = await _session.playwright.chromium.launch_persistent_context(
        user_data_dir=profile_dir,
        headless=config.browser.headless,
        viewport={"width": 1280, "height": 800},
    )
    pages = _session.context.pages
    _session.page = pages[0] if pages else await _session.context.new_page()
    _session.page.set_default_timeout(config.browser.default_timeout_ms)
    return _session.page


def _shorten(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


class BrowserOpenTool(BaseTool):
    """打开浏览器并访问 URL。"""

    tool_name = "browser_open"
    tool_description = "使用 Playwright 打开浏览器并访问 URL。网页任务优先使用此工具，而不是 open_application 或截图坐标点击。"

    async def execute(
        self,
        url: Annotated[str, "要打开的 URL，例如 https://example.com；空字符串则打开 about:blank"] = "about:blank",
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            target = url.strip() or "about:blank"
            await page.goto(target)
            return True, f"浏览器已打开: {page.url}"
        except Exception as e:
            return False, f"打开浏览器失败: {e}"


class BrowserSnapshotTool(BaseTool):
    """生成网页可交互元素快照。"""

    tool_name = "browser_snapshot"
    tool_description = "获取当前网页的可交互元素列表，并为每个元素生成 ref。后续点击/输入应使用 ref，不要用坐标。"

    async def execute(
        self,
        limit: Annotated[int, "最多返回多少个元素"] = 80,
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            elements = await page.locator(INTERACTIVE_SELECTORS).evaluate_all(
                """
                (nodes) => nodes.map((node, index) => {
                    const el = node;
                    const rect = el.getBoundingClientRect();
                    const style = window.getComputedStyle(el);
                    const visible = rect.width > 0 && rect.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
                    const tag = el.tagName.toLowerCase();
                    const role = el.getAttribute('role') || tag;
                    const type = el.getAttribute('type') || '';
                    const label = el.getAttribute('aria-label') || el.getAttribute('title') || el.getAttribute('placeholder') || el.innerText || el.value || el.name || el.id || '';
                    return { index, visible, tag, role, type, label, x: Math.round(rect.x), y: Math.round(rect.y), w: Math.round(rect.width), h: Math.round(rect.height) };
                })
                """
            )
            _session.refs.clear()
            lines = [f"URL: {page.url}", f"Title: {await page.title()}", "", "可交互元素:"]
            count = 0
            for item in elements:
                if not item.get("visible"):
                    continue
                count += 1
                if count > max(1, limit):
                    break
                ref = f"e{count}"
                _session.refs[ref] = int(item["index"])
                label = _shorten(str(item.get("label") or ""))
                role = item.get("role") or item.get("tag")
                type_text = f" type={item['type']}" if item.get("type") else ""
                lines.append(f"[{ref}] {role}{type_text} \"{label}\" at ({item['x']},{item['y']}) size {item['w']}x{item['h']}")
            if count == 0:
                lines.append("（未找到可交互元素，可尝试 browser_screenshot 辅助观察）")
            return True, "\n".join(lines)
        except Exception as e:
            return False, f"获取浏览器快照失败: {e}"


def _index_for_ref(ref: str) -> int:
    normalized = ref.strip().lstrip("@")
    index = _session.refs.get(normalized)
    if index is None:
        raise RuntimeError(f"未知 ref: {ref}，请先调用 browser_snapshot 获取最新 ref")
    return index


class BrowserClickTool(BaseTool):
    """按 ref 点击网页元素。"""

    tool_name = "browser_click"
    tool_description = "点击 browser_snapshot 返回的 ref 对应网页元素。比坐标点击更快更准。"

    async def execute(
        self,
        ref: Annotated[str, "browser_snapshot 返回的元素 ref，例如 e1"],
        double_click: Annotated[bool, "是否双击"] = False,
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            locator = page.locator(INTERACTIVE_SELECTORS).nth(_index_for_ref(ref))
            if double_click:
                await locator.dblclick()
            else:
                await locator.click()
            return True, f"已点击浏览器元素: {ref}"
        except Exception as e:
            return False, f"点击浏览器元素失败: {e}"


class BrowserTypeTool(BaseTool):
    """按 ref 输入文字。"""

    tool_name = "browser_type"
    tool_description = "向 browser_snapshot 返回的 ref 对应输入元素写入文字，可选择提交。"

    async def execute(
        self,
        ref: Annotated[str, "browser_snapshot 返回的输入元素 ref，例如 e1"],
        text: Annotated[str, "要输入的文字"],
        submit: Annotated[bool, "输入后是否按 Enter 提交"] = False,
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            locator = page.locator(INTERACTIVE_SELECTORS).nth(_index_for_ref(ref))
            await locator.fill(text)
            if submit:
                await locator.press("Enter")
            return True, f"已向浏览器元素 {ref} 输入文字: {_shorten(text, 50)}"
        except Exception as e:
            return False, f"浏览器输入失败: {e}"


class BrowserPressTool(BaseTool):
    """在浏览器页面中按键。"""

    tool_name = "browser_press"
    tool_description = "向当前浏览器页面发送按键，例如 Enter、Escape、Control+L。"

    async def execute(
        self,
        key: Annotated[str, "按键名称，例如 Enter、Escape、Control+L"],
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            await page.keyboard.press(key)
            return True, f"浏览器已按键: {key}"
        except Exception as e:
            return False, f"浏览器按键失败: {e}"


class BrowserScreenshotTool(BaseTool):
    """截取浏览器页面截图。"""

    tool_name = "browser_screenshot"
    tool_description = "截取当前浏览器页面截图。仅在 browser_snapshot 信息不足时使用。"

    async def execute(self) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            screenshots_dir = Path(config.workspace.workspace_dir) / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            output_path = screenshots_dir / "browser_screenshot.png"
            await page.screenshot(path=str(output_path), full_page=True)
            return True, f"浏览器截图已保存到: {output_path}"
        except Exception as e:
            return False, f"浏览器截图失败: {e}"


class BrowserTabsTool(BaseTool):
    """列出浏览器标签页。"""

    tool_name = "browser_tabs"
    tool_description = "列出当前 Playwright 浏览器会话中的所有标签页。"

    async def execute(self) -> tuple[bool, str]:
        try:
            if _session.context is None:
                return False, "浏览器尚未启动，请先调用 browser_open"
            lines: list[str] = []
            for index, page in enumerate(_session.context.pages):
                marker = "*" if page is _session.page else " "
                title = await page.title()
                lines.append(f"{marker}[{index}] {title} - {page.url}")
            return True, "\n".join(lines) or "没有打开的标签页"
        except Exception as e:
            return False, f"列出浏览器标签页失败: {e}"


class BrowserSwitchTabTool(BaseTool):
    """切换浏览器标签页。"""

    tool_name = "browser_switch_tab"
    tool_description = "按标签页序号切换当前浏览器页面。先调用 browser_tabs 查看序号。"

    async def execute(
        self,
        index: Annotated[int, "browser_tabs 返回的标签页序号"],
    ) -> tuple[bool, str]:
        try:
            if _session.context is None:
                return False, "浏览器尚未启动，请先调用 browser_open"
            pages = _session.context.pages
            if index < 0 or index >= len(pages):
                return False, f"标签页序号无效: {index}"
            _session.page = pages[index]
            await _session.page.bring_to_front()
            _session.refs.clear()
            return True, f"已切换到标签页 [{index}]: {await _session.page.title()} - {_session.page.url}"
        except Exception as e:
            return False, f"切换浏览器标签页失败: {e}"


class BrowserWaitTool(BaseTool):
    """等待浏览器状态。"""

    tool_name = "browser_wait"
    tool_description = "等待浏览器页面加载、等待指定文本出现，或等待固定时间。"

    async def execute(
        self,
        time_ms: Annotated[int, "固定等待毫秒数；0 表示不固定等待"] = 0,
        text: Annotated[str, "等待页面出现的文本；为空则不等待文本"] = "",
        load_state: Annotated[str, "等待加载状态：load、domcontentloaded、networkidle 或空"] = "",
    ) -> tuple[bool, str]:
        config = cast(MoFoxCodeAgentConfig, self.plugin.config)
        try:
            page = await _ensure_browser(config)
            if load_state:
                await page.wait_for_load_state(load_state, timeout=config.browser.default_timeout_ms)
            if text:
                await page.get_by_text(text).first.wait_for(timeout=config.browser.default_timeout_ms)
            if time_ms > 0:
                await page.wait_for_timeout(max(0, min(time_ms, 60000)))
            return True, f"浏览器等待完成: url={page.url}"
        except Exception as e:
            return False, f"浏览器等待失败: {e}"


class BrowserCloseTool(BaseTool):
    """关闭浏览器会话。"""

    tool_name = "browser_close"
    tool_description = "关闭当前 Playwright 浏览器会话。"

    async def execute(self) -> tuple[bool, str]:
        try:
            if _session.context is not None:
                await _session.context.close()
            if _session.playwright is not None:
                await _session.playwright.stop()
            _session.playwright = None
            _session.context = None
            _session.page = None
            _session.refs.clear()
            return True, "浏览器会话已关闭"
        except Exception as e:
            return False, f"关闭浏览器失败: {e}"
