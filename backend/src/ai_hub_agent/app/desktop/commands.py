from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel
from ai_hub_agent.app.desktop.models import ScreenshotRegion


class DesktopCommand(AppModel):
    command_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    timeout: float | None = 30.0
    retry_limit: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    command_name: str


class MoveMouseParameters(AppModel):
    x: int
    y: int
    duration: float = 0.0
    relative: bool = False


class MoveMouseCommand(DesktopCommand):
    command_name: Literal["MoveMouseCommand"] = "MoveMouseCommand"
    parameters: MoveMouseParameters


class ClickMouseParameters(AppModel):
    button: Literal["left", "middle", "right"] = "left"
    clicks: int = 1
    interval: float = 0.0
    x: int | None = None
    y: int | None = None


class ClickMouseCommand(DesktopCommand):
    command_name: Literal["ClickMouseCommand"] = "ClickMouseCommand"
    parameters: ClickMouseParameters


class DoubleClickParameters(AppModel):
    button: Literal["left", "middle", "right"] = "left"
    interval: float = 0.0
    x: int | None = None
    y: int | None = None


class DoubleClickCommand(DesktopCommand):
    command_name: Literal["DoubleClickCommand"] = "DoubleClickCommand"
    parameters: DoubleClickParameters


class RightClickParameters(AppModel):
    x: int | None = None
    y: int | None = None


class RightClickCommand(DesktopCommand):
    command_name: Literal["RightClickCommand"] = "RightClickCommand"
    parameters: RightClickParameters


class ScrollParameters(AppModel):
    amount: int = 0
    dx: int = 0
    dy: int = 0
    x: int | None = None
    y: int | None = None


class ScrollCommand(DesktopCommand):
    command_name: Literal["ScrollCommand"] = "ScrollCommand"
    parameters: ScrollParameters


class TypeTextParameters(AppModel):
    text: str
    interval: float = 0.0


class TypeTextCommand(DesktopCommand):
    command_name: Literal["TypeTextCommand"] = "TypeTextCommand"
    parameters: TypeTextParameters


class KeyPressParameters(AppModel):
    key: str


class KeyPressCommand(DesktopCommand):
    command_name: Literal["KeyPressCommand"] = "KeyPressCommand"
    parameters: KeyPressParameters


class HotkeyParameters(AppModel):
    keys: list[str]


class HotkeyCommand(DesktopCommand):
    command_name: Literal["HotkeyCommand"] = "HotkeyCommand"
    parameters: HotkeyParameters


class CopyParameters(AppModel):
    text: str | None = None


class CopyCommand(DesktopCommand):
    command_name: Literal["CopyCommand"] = "CopyCommand"
    parameters: CopyParameters = Field(default_factory=CopyParameters)


class PasteParameters(AppModel):
    text: str | None = None


class PasteCommand(DesktopCommand):
    command_name: Literal["PasteCommand"] = "PasteCommand"
    parameters: PasteParameters = Field(default_factory=PasteParameters)


class ReadClipboardParameters(AppModel):
    pass


class ReadClipboardCommand(DesktopCommand):
    command_name: Literal["ReadClipboardCommand"] = "ReadClipboardCommand"
    parameters: ReadClipboardParameters = Field(default_factory=ReadClipboardParameters)


class WriteClipboardParameters(AppModel):
    text: str


class WriteClipboardCommand(DesktopCommand):
    command_name: Literal["WriteClipboardCommand"] = "WriteClipboardCommand"
    parameters: WriteClipboardParameters


class ClearClipboardParameters(AppModel):
    pass


class ClearClipboardCommand(DesktopCommand):
    command_name: Literal["ClearClipboardCommand"] = "ClearClipboardCommand"
    parameters: ClearClipboardParameters = Field(default_factory=ClearClipboardParameters)


class TakeScreenshotParameters(AppModel):
    full_screen: bool = True
    region: ScreenshotRegion | None = None
    save_path: str | None = None


class TakeScreenshotCommand(DesktopCommand):
    command_name: Literal["TakeScreenshotCommand"] = "TakeScreenshotCommand"
    parameters: TakeScreenshotParameters = Field(default_factory=TakeScreenshotParameters)


class GetActiveWindowParameters(AppModel):
    pass


class GetActiveWindowCommand(DesktopCommand):
    command_name: Literal["GetActiveWindowCommand"] = "GetActiveWindowCommand"
    parameters: GetActiveWindowParameters = Field(default_factory=GetActiveWindowParameters)


class FocusWindowParameters(AppModel):
    title: str | None = None
    handle: int | None = None


class FocusWindowCommand(DesktopCommand):
    command_name: Literal["FocusWindowCommand"] = "FocusWindowCommand"
    parameters: FocusWindowParameters


class ListWindowsParameters(AppModel):
    pass


class ListWindowsCommand(DesktopCommand):
    command_name: Literal["ListWindowsCommand"] = "ListWindowsCommand"
    parameters: ListWindowsParameters = Field(default_factory=ListWindowsParameters)


class FindWindowParameters(AppModel):
    title: str


class FindWindowCommand(DesktopCommand):
    command_name: Literal["FindWindowCommand"] = "FindWindowCommand"
    parameters: FindWindowParameters


class MinimizeWindowParameters(AppModel):
    title: str | None = None
    handle: int | None = None


class MinimizeWindowCommand(DesktopCommand):
    command_name: Literal["MinimizeWindowCommand"] = "MinimizeWindowCommand"
    parameters: MinimizeWindowParameters


class MaximizeWindowParameters(AppModel):
    title: str | None = None
    handle: int | None = None


class MaximizeWindowCommand(DesktopCommand):
    command_name: Literal["MaximizeWindowCommand"] = "MaximizeWindowCommand"
    parameters: MaximizeWindowParameters


class RestoreWindowParameters(AppModel):
    title: str | None = None
    handle: int | None = None


class RestoreWindowCommand(DesktopCommand):
    command_name: Literal["RestoreWindowCommand"] = "RestoreWindowCommand"
    parameters: RestoreWindowParameters

