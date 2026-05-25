"""MoFox Code Agent 插件配置。"""
from __future__ import annotations

from typing import ClassVar

from src.app.plugin_system.base import BaseConfig, Field, SectionBase, config_section


class MoFoxCodeAgentConfig(BaseConfig):
    """MoFox Code Agent 插件配置。"""

    config_name: ClassVar[str] = "config"
    config_description: ClassVar[str] = "MoFox Code Agent 插件配置"

    @config_section("plugin")
    class PluginSection(SectionBase):
        """插件基本配置。"""

        enabled: bool = Field(default=True, description="是否启用插件")

    @config_section("permission")
    class PermissionSection(SectionBase):
        """权限配置。"""

        master_user_ids: list[str] = Field(
            default=[],
            description="允许使用插件的 master QQ 账号列表",
        )
        allow_private_chat: bool = Field(default=True, description="是否允许私聊使用")
        allow_group_chat: bool = Field(default=True, description="是否允许群聊使用")
        allowed_group_ids: list[str] = Field(
            default=[],
            description="允许使用插件的群号列表；为空表示不限制群号，但仍只允许 master 使用",
        )
        deny_non_master_silently: bool = Field(
            default=False,
            description="非 master 触发时是否静默拒绝",
        )

    @config_section("workspace")
    class WorkspaceSection(SectionBase):
        """工作区配置。"""

        project_root: str = Field(
            default="",
            description="Neo-MoFox 项目根目录；为空时根据插件所在位置自动推断",
        )
        desktop_dir: str = Field(
            default="",
            description="用户桌面目录；为空时自动使用当前系统用户的 Desktop 目录",
        )
        workspace_dir: str = Field(
            default="",
            description="插件工作区目录；为空时自动使用 Neo-MoFox/data/workspace，插件加载时自动创建",
        )
        allowed_roots: list[str] = Field(
            default=[],
            description="允许访问的根目录列表；为空时自动包含 Neo-MoFox 根目录、用户桌面和 workspace_dir；workspace_dir 会自动追加",
        )
        max_read_bytes: int = Field(default=20000, description="单次读取最大字节数")
        max_write_bytes: int = Field(default=50000, description="单次写入最大字节数")
        max_send_file_bytes: int = Field(default=10485760, description="单次发送文件最大字节数")
        send_path_mode: str = Field(default="wsl", description="发送文件路径模式：windows 或 wsl")
        allowed_commands: list[str] = Field(
            default=["git", "python", "pip", "npm", "pnpm", "node", "pytest"],
            description="run_command 允许执行的命令名白名单",
        )
        max_command_seconds: int = Field(default=60, description="run_command 最大执行秒数")
        max_command_output_bytes: int = Field(default=20000, description="run_command 最大输出字节数")
        max_zip_bytes: int = Field(default=104857600, description="单次压缩源文件总大小上限")
        allow_create_file: bool = Field(default=True, description="是否允许创建新文件")
        allow_overwrite_file: bool = Field(default=True, description="是否允许覆盖已有文件")
        allow_delete_file: bool = Field(default=True, description="是否允许删除文件")
        allow_delete_directory: bool = Field(default=False, description="是否允许删除目录")
        deletable_extensions: list[str] = Field(default=[".zip"], description="允许删除的文件扩展名列表")

    @config_section("browser")
    class BrowserSection(SectionBase):
        """浏览器自动化配置。"""

        enabled: bool = Field(default=True, description="是否启用 Playwright 浏览器自动化")
        headless: bool = Field(default=False, description="是否使用无头浏览器")
        browser_profile_dir: str = Field(
            default="",
            description="浏览器用户数据目录；为空时自动使用 workspace/browser_profile",
        )
        default_timeout_ms: int = Field(default=10000, description="浏览器操作默认超时时间（毫秒）")

    @config_section("model")
    class ModelSection(SectionBase):
        """模型配置。"""

        model_name: str = Field(
            default="",
            description="插件执行模型；为空时继承 actor，非空时使用指定模型名",
        )
        temperature: float = Field(default=0.2, description="插件模型温度，仅 model_name 非空时生效")
        max_tokens: int = Field(default=8192, description="插件模型最大输出 token，仅 model_name 非空时生效")

    plugin: PluginSection = Field(default_factory=PluginSection)
    permission: PermissionSection = Field(default_factory=PermissionSection)
    workspace: WorkspaceSection = Field(default_factory=WorkspaceSection)
    browser: BrowserSection = Field(default_factory=BrowserSection)
    model: ModelSection = Field(default_factory=ModelSection)
