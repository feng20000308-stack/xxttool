"""视频播放控制模块：监控播放进度、注入防暂停脚本。"""

import asyncio

from playwright.async_api import Frame, Page

from .config import (
    ANTI_PAUSE_JS,
    MAX_VIDEO_SECONDS,
    SEL_PLAY_BTN,
    SEL_VIDEO_EL,
    SEL_VIDEO_IFRAME,
    VIDEO_POLL,
)
from .progress import log_video, log_warn


async def _find_video_frame(page: Page) -> Frame | None:
    """在页面中找到包含视频的 iframe Frame 对象。"""
    for iframe_el in await page.query_selector_all(SEL_VIDEO_IFRAME):
        try:
            frame = await iframe_el.content_frame()
            if frame is None:
                continue
            vid = await frame.query_selector(SEL_VIDEO_EL)
            if vid is not None:
                return frame
        except Exception:
            continue
    return None


async def _inject_anti_pause(frame: Frame) -> None:
    """向指定 Frame 注入防暂停脚本。"""
    try:
        await frame.evaluate(ANTI_PAUSE_JS)
    except Exception:
        pass


async def _get_video_progress(frame: Frame) -> tuple[float, float]:
    """
    返回 (currentTime, duration)；出错时返回 (0.0, 0.0)。
    """
    try:
        result = await frame.evaluate(
            """() => {
                const v = document.querySelector('video');
                if (!v) return [0, 0];
                return [v.currentTime || 0, v.duration || 0];
            }"""
        )
        ct, dur = float(result[0]), float(result[1])
        return ct, dur
    except Exception:
        return 0.0, 0.0


async def _ensure_playing(frame: Frame) -> None:
    """若视频处于暂停状态则点击播放。"""
    try:
        paused = await frame.evaluate(
            """() => {
                const v = document.querySelector('video');
                return v ? v.paused : true;
            }"""
        )
        if paused:
            # 优先调用 JS play()
            await frame.evaluate(
                "() => { const v = document.querySelector('video'); if(v) v.play().catch(()=>{}); }"
            )
            # 同时尝试点击播放按钮
            btn = await frame.query_selector(SEL_PLAY_BTN)
            if btn:
                await btn.click()
    except Exception:
        pass


async def watch_video(
    page: Page,
    course_name: str,
    chapter_name: str,
    task_idx: int,
    task_total: int,
    completion_ratio: float = 0.98,
) -> bool:
    """
    等待当前页面的视频任务播放完成。

    Args:
        page:             当前 Playwright Page
        course_name:      课程名（用于日志）
        chapter_name:     章节名（用于日志）
        task_idx:         当前任务序号
        task_total:       章节内任务总数
        completion_ratio: 视频完成判定比例，默认 98%

    Returns:
        True — 视频播放完成；False — 超时或无法找到视频
    """
    # 等待 iframe 出现
    try:
        await page.wait_for_selector(SEL_VIDEO_IFRAME, timeout=15_000)
    except Exception:
        log_warn(f"未找到视频 iframe，跳过任务 [{task_idx}/{task_total}]")
        return False

    frame = await _find_video_frame(page)
    if frame is None:
        log_warn(f"iframe 内无视频元素，跳过任务 [{task_idx}/{task_total}]")
        return False

    # 注入防暂停脚本
    await _inject_anti_pause(frame)

    elapsed_seconds = 0.0
    last_pct = -1.0

    while elapsed_seconds < MAX_VIDEO_SECONDS:
        ct, dur = await _get_video_progress(frame)

        if dur > 0:
            pct = min(ct / dur * 100, 100.0)
        else:
            pct = 0.0

        # 每隔一个百分点或每次均输出进度
        if abs(pct - last_pct) >= 1.0:
            log_video(course_name, chapter_name, task_idx, task_total, pct)
            last_pct = pct

        if dur > 0 and ct / dur >= completion_ratio:
            log_video(course_name, chapter_name, task_idx, task_total, 100.0)
            return True

        # 确保视频在播放
        await _ensure_playing(frame)

        await asyncio.sleep(VIDEO_POLL)
        elapsed_seconds += VIDEO_POLL

        # 如果 iframe 销毁（任务自动跳转），视为完成
        try:
            await frame.evaluate("1")
        except Exception:
            return True

    log_warn(f"视频任务超时（{MAX_VIDEO_SECONDS}s），强制跳过。")
    return False
