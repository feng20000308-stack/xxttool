"""课程 / 章节 / 任务导航模块。"""

import asyncio
from dataclasses import dataclass, field
from typing import Optional

from playwright.async_api import Page

from .config import (
    COURSE_LIST_URL,
    IDLE_TIMEOUT,
    MAIN_URL,
    PAGE_TIMEOUT,
    RETRY_LIMIT,
    SEL_CHAPTER_EXPAND,
    SEL_CHAPTER_ROOT,
    SEL_COURSE_ITEM,
    SEL_COURSE_LINK,
    SEL_COURSE_NAME,
    SEL_TASK_DONE,
    SEL_TASK_ITEM,
    SEL_VIDEO_FLAG,
    SEL_VIDEO_IFRAME,
)
from .progress import log_info, log_warn
from .video import watch_video


# Maximum characters to keep when truncating a chapter name for display
MAX_CHAPTER_NAME_LENGTH = 60


@dataclass
class TaskInfo:
    index: int
    has_video: bool
    done: bool
    element_index: int


@dataclass
class ChapterInfo:
    name: str
    tasks: list[TaskInfo] = field(default_factory=list)


@dataclass
class CourseInfo:
    name: str
    url: str
    chapters: list[ChapterInfo] = field(default_factory=list)


# ── Course list ───────────────────────────────────────────────────────────────

async def get_course_list(page: Page) -> list[CourseInfo]:
    """
    从主页 / 课程列表页抓取所有课程。
    Returns a list of CourseInfo with name and url filled in.
    """
    # 先尝试专用课程列表页，失败则退回主页
    for url in (COURSE_LIST_URL, MAIN_URL):
        try:
            await page.goto(url, timeout=PAGE_TIMEOUT, wait_until="domcontentloaded")
            await page.wait_for_load_state("networkidle", timeout=IDLE_TIMEOUT)
            items = await page.query_selector_all(SEL_COURSE_ITEM)
            if items:
                break
        except Exception:
            continue
    else:
        log_warn("无法加载课程列表页，请检查网络或登录状态。")
        return []

    courses: list[CourseInfo] = []
    for item in items:
        # 课程名
        name_el = await item.query_selector(SEL_COURSE_NAME)
        name = (await name_el.inner_text()).strip() if name_el else "未知课程"

        # 课程链接
        link_el = await item.query_selector(SEL_COURSE_LINK)
        if link_el is None:
            link_el = await item.query_selector("a")
        if link_el is None:
            continue
        href = await link_el.get_attribute("href") or ""
        if not href.startswith("http"):
            href = "https://i.chaoxing.com" + href
        courses.append(CourseInfo(name=name, url=href))

    return courses


# ── Chapter / task discovery ──────────────────────────────────────────────────

async def _expand_all_chapters(page: Page) -> None:
    """点击所有折叠的章节标题，展开完整章节树。"""
    try:
        roots = await page.query_selector_all(SEL_CHAPTER_ROOT)
        for root in roots:
            try:
                toggle = await root.query_selector(SEL_CHAPTER_EXPAND)
                if toggle:
                    await toggle.click()
                    await asyncio.sleep(0.3)
            except Exception:
                pass
    except Exception:
        pass


async def _get_chapter_name(page: Page, chapter_el) -> str:
    """从章节元素提取章节名。"""
    try:
        title_el = await chapter_el.query_selector(SEL_CHAPTER_EXPAND)
        if title_el:
            return (await title_el.inner_text()).strip()
        return (await chapter_el.inner_text()).strip()[:MAX_CHAPTER_NAME_LENGTH]
    except Exception:
        return "未知章节"


async def get_chapters(page: Page) -> list[ChapterInfo]:
    """解析当前课程页的章节列表（不含任务细节）。"""
    await _expand_all_chapters(page)
    await asyncio.sleep(0.5)

    chapter_els = await page.query_selector_all(SEL_CHAPTER_ROOT)
    chapters: list[ChapterInfo] = []
    for el in chapter_els:
        name = await _get_chapter_name(page, el)
        chapters.append(ChapterInfo(name=name))
    return chapters


# ── Task runner ───────────────────────────────────────────────────────────────

async def _task_has_video(page: Page, task_el) -> bool:
    """判断任务单元格是否包含视频。"""
    try:
        flag = await task_el.query_selector(SEL_VIDEO_FLAG)
        return flag is not None
    except Exception:
        return False


async def _task_is_done(page: Page, task_el) -> bool:
    """判断任务是否已完成。"""
    try:
        done_el = await task_el.query_selector(SEL_TASK_DONE)
        return done_el is not None
    except Exception:
        return False


async def process_course(page: Page, course: CourseInfo) -> dict:
    """
    进入课程页，遍历所有章节并刷完所有视频任务。

    Returns:
        dict with keys: total_tasks, done_tasks, skipped_tasks
    """
    stats = {"total_tasks": 0, "done_tasks": 0, "skipped_tasks": 0}

    # 导航到课程页
    for attempt in range(1, RETRY_LIMIT + 1):
        try:
            await page.goto(course.url, timeout=PAGE_TIMEOUT, wait_until="domcontentloaded")
            await page.wait_for_load_state("networkidle", timeout=IDLE_TIMEOUT)
            break
        except Exception as exc:
            if attempt == RETRY_LIMIT:
                log_warn(f"课程 [{course.name}] 加载失败，跳过。({exc})")
                return stats
            await asyncio.sleep(2)

    # 展开章节树
    await _expand_all_chapters(page)
    await asyncio.sleep(1)

    # 获取所有任务条目（整个课程页面级）
    task_els = await page.query_selector_all(SEL_TASK_ITEM)
    if not task_els:
        log_warn(f"课程 [{course.name}] 未发现任务节点（可能为纯文档课程，跳过）。")
        return stats

    log_info(f"课程 [{course.name}] 共发现 {len(task_els)} 个任务节点。")

    # 尝试推断章节名（尽力而为）
    chapter_name = "—"
    try:
        first_chapter_el = await page.query_selector(SEL_CHAPTER_ROOT)
        if first_chapter_el:
            chapter_name = await _get_chapter_name(page, first_chapter_el)
    except Exception:
        pass

    for idx, task_el in enumerate(task_els, 1):
        stats["total_tasks"] += 1

        has_video = await _task_has_video(page, task_el)
        already_done = await _task_is_done(page, task_el)

        if already_done:
            log_info(f"  任务 [{idx}/{len(task_els)}] 已完成，跳过。")
            stats["done_tasks"] += 1
            continue

        if not has_video:
            # 无视频任务：点击一次即标记访问
            try:
                await task_el.click()
                await asyncio.sleep(1)
                log_info(f"  任务 [{idx}/{len(task_els)}] 纯文档任务，已点击访问。")
            except Exception:
                pass
            stats["done_tasks"] += 1
            continue

        # 视频任务：点击后等待 iframe 加载再监控
        for attempt in range(1, RETRY_LIMIT + 1):
            try:
                await task_el.click()
                await asyncio.sleep(2)

                # 等待视频 iframe 出现
                try:
                    await page.wait_for_selector(SEL_VIDEO_IFRAME, timeout=15_000)
                except Exception:
                    pass

                success = await watch_video(
                    page=page,
                    course_name=course.name,
                    chapter_name=chapter_name,
                    task_idx=idx,
                    task_total=len(task_els),
                )
                if success:
                    stats["done_tasks"] += 1
                else:
                    stats["skipped_tasks"] += 1
                break
            except Exception as exc:
                if attempt == RETRY_LIMIT:
                    log_warn(f"  任务 [{idx}] 重试 {RETRY_LIMIT} 次仍失败，跳过。({exc})")
                    stats["skipped_tasks"] += 1
                else:
                    log_warn(f"  任务 [{idx}] 第 {attempt} 次失败，重试…")
                    await asyncio.sleep(3)

        # 每个任务结束后短暂停顿，避免操作过快
        await asyncio.sleep(1)

    return stats
