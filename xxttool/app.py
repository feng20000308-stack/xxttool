"""主应用类：串联登录→课程遍历→视频刷课流程。"""

import asyncio

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from .courses import CourseInfo, get_course_list, process_course
from .login import login
from .progress import (
    console,
    log_error,
    log_info,
    log_warn,
    print_banner,
    print_course_table,
)


class XXTTool:
    """XXTTool 应用主类。"""

    def __init__(
        self,
        phone: str,
        password: str,
        headless: bool = False,
        browser_type: str = "chromium",
        course_filter: list[str] | None = None,
    ) -> None:
        self.phone = phone
        self.password = password
        self.headless = headless
        self.browser_type = browser_type
        self.course_filter = [f.strip() for f in course_filter] if course_filter else []

    # ── Public entry point ────────────────────────────────────────────────────

    async def run(self) -> None:
        """启动工具，执行完整刷课流程。"""
        print_banner()

        async with async_playwright() as pw:
            browser, context, page = await self._launch(pw)
            try:
                await self._do_login(page)
                courses = await self._load_courses(page)
                await self._process_all(page, courses)
            finally:
                await context.close()
                await browser.close()

        log_info("全部课程处理完毕，工具退出。")

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _launch(self, pw) -> tuple[Browser, BrowserContext, Page]:
        """启动浏览器并创建上下文。"""
        launcher = getattr(pw, self.browser_type)
        browser = await launcher.launch(
            headless=self.headless,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars",
                "--start-maximized",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            java_script_enabled=True,
        )
        # 注入：让 navigator.webdriver = false
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        page = await context.new_page()
        return browser, context, page

    async def _do_login(self, page: Page) -> None:
        """登录超星学习通。"""
        log_info("正在登录超星学习通…")
        await login(page, self.phone, self.password)
        log_info("登录成功。")

    async def _load_courses(self, page: Page) -> list[CourseInfo]:
        """加载并过滤课程列表。"""
        log_info("正在获取课程列表…")
        courses = await get_course_list(page)
        if not courses:
            log_warn("未获取到任何课程，请确认已选课。")
            return []

        # 按课程名过滤（若用户指定了白名单）
        if self.course_filter:
            courses = [
                c for c in courses
                if any(kw in c.name for kw in self.course_filter)
            ]
            if not courses:
                log_warn("过滤后无匹配课程，请检查 --courses 参数。")
                return []

        print_course_table([{"name": c.name, "url": c.url} for c in courses])
        return courses

    async def _process_all(self, page: Page, courses: list[CourseInfo]) -> None:
        """依次处理每门课程。"""
        total_done = 0
        total_skip = 0

        for ci, course in enumerate(courses, 1):
            log_info(
                f"[{ci}/{len(courses)}] 开始处理课程：[bold]{course.name}[/bold]"
            )
            stats = await process_course(page, course)
            total_done += stats["done_tasks"]
            total_skip += stats["skipped_tasks"]
            log_info(
                f"  课程 [{course.name}] 完成：{stats['done_tasks']} 个任务"
                f"，跳过：{stats['skipped_tasks']} 个。"
            )

        console.rule("[bold green]刷课完成[/bold green]")
        log_info(f"总计完成任务：{total_done}，跳过：{total_skip}。")
