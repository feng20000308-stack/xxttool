"""进度显示模块：使用 Rich 在终端展示刷课进度。"""

from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table

console = Console()


def make_progress() -> Progress:
    """创建 Rich Progress 实例。"""
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(bar_width=30),
        TaskProgressColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    )


def print_banner() -> None:
    """打印工具横幅。"""
    console.print(
        Panel.fit(
            "[bold cyan]XXTTool[/bold cyan]  "
            "[dim]超星学习通全自动刷课辅助工具[/dim]\n"
            "[dim]基于 Playwright · 安全挂机 · 无需值守[/dim]",
            border_style="cyan",
        )
    )


def print_course_table(courses: list[dict]) -> None:
    """打印即将刷课的课程列表。"""
    table = Table(title="待刷课程", show_lines=True)
    table.add_column("序号", style="bold", justify="right")
    table.add_column("课程名称", style="cyan")
    table.add_column("链接", style="dim", overflow="fold")
    for idx, c in enumerate(courses, 1):
        table.add_row(str(idx), c.get("name", "—"), c.get("url", "—"))
    console.print(table)


def log_info(msg: str) -> None:
    console.print(f"[bold green][INFO][/bold green] {msg}")


def log_warn(msg: str) -> None:
    console.print(f"[bold yellow][WARN][/bold yellow] {msg}")


def log_error(msg: str) -> None:
    console.print(f"[bold red][ERR ][/bold red] {msg}")


def log_video(course: str, chapter: str, idx: int, total: int, pct: float) -> None:
    """打印视频播放进度行。"""
    # BAR_WIDTH chars wide; each char represents (100 / BAR_WIDTH) percent
    BAR_WIDTH = 20
    bar_filled = int(pct / (100 / BAR_WIDTH))
    bar = "█" * bar_filled + "░" * (BAR_WIDTH - bar_filled)
    console.print(
        f"[dim]{course}[/dim] › [cyan]{chapter}[/cyan]  "
        f"任务[{idx}/{total}]  "
        f"[green]{bar}[/green] {pct:.1f}%"
    )
