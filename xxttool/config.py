"""配置常量：URL、CSS 选择器、超时时间。"""

# ── URLs ──────────────────────────────────────────────────────────────────────
LOGIN_URL = "https://passport2.chaoxing.com/login"
MAIN_URL = "https://i.chaoxing.com"
COURSE_LIST_URL = "https://mooc2.chaoxing.com/visit/stuCourselist"

# ── Timeouts ──────────────────────────────────────────────────────────────────
PAGE_TIMEOUT = 30_000      # Playwright timeout (ms) for navigation / wait
IDLE_TIMEOUT = 15_000      # networkidle grace period (ms)
VIDEO_POLL = 3.0           # seconds between video progress polls
MAX_VIDEO_SECONDS = 7_200  # hard ceiling: 2 h per single video task
RETRY_LIMIT = 3            # retries before skipping a task

# ── Login selectors ───────────────────────────────────────────────────────────
SEL_PHONE = "#phone"
SEL_PWD = "#pwd"
SEL_LOGIN_BTN = ".btn_login"
SEL_LOGIN_ERR = ".error-msg, .passError"
SEL_USER_AVATAR = ".user-avatar, .userTip, [class*='loginUser']"

# ── Course list selectors (i.chaoxing.com / mooc2 after login) ────────────────
SEL_COURSE_ITEM = ".course-list-box .course-info, .courseLi, [class*='course-item']"
SEL_COURSE_NAME = ".course-name p, .course-name, .inf p:first-child"
SEL_COURSE_LINK = (
    "a[href*='courseId'], a[href*='clazzid'], a.course-cover, a[href*='mooc']"
)

# ── Chapter / task selectors ──────────────────────────────────────────────────
SEL_CHAPTER_ROOT = ".catalog-root-node, .catalogWrap"
SEL_CHAPTER_EXPAND = (
    ".catalog-root-node .catalog-level-desc, "
    ".catalog-root-node .chapter-name, "
    ".catalog_node .chapter-title"
)
SEL_TASK_ITEM = ".visual-cell, .taskitem, [class*='task-cell']"
SEL_VIDEO_FLAG = ".video, .video-icon, [class*='video']"
SEL_TASK_LOCK = ".lock, .locked, [class*='lock']"
SEL_TASK_DONE = (
    ".icon-finished, .finish-icon, [class*='finish'], "
    ".complete, [class*='complete']"
)

# ── Video-player selectors ────────────────────────────────────────────────────
SEL_VIDEO_IFRAME = (
    "iframe[id^='lv'], "
    "iframe[src*='ananas/modules/task'], "
    "iframe[src*='mooc1.chaoxing.com/ananas'], "
    "iframe[src*='mooc2.chaoxing.com/ananas']"
)
SEL_VIDEO_EL = "video"
SEL_PLAY_BTN = ".vjs-play-control, .ans-play-btn, .play-btn, .bf-play"

# ── Anti-pause JavaScript injected into the video iframe ─────────────────────
ANTI_PAUSE_JS = """
(function() {
    // 1. 覆盖 Page Visibility API，让页面始终认为自己可见
    try {
        Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
        Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
    } catch(e) {}

    // 2. 拦截 visibilitychange / blur / pause 事件，阻止冒泡
    ['visibilitychange', 'webkitvisibilitychange', 'blur', 'focusout'].forEach(function(evt) {
        document.addEventListener(evt, function(e) { e.stopImmediatePropagation(); }, true);
        window.addEventListener(evt, function(e) { e.stopImmediatePropagation(); }, true);
    });

    // 3. 劫持 HTMLMediaElement.prototype.pause，让视频不响应 pause() 调用
    const origPause = HTMLMediaElement.prototype.pause;
    HTMLMediaElement.prototype.pause = function() {
        // 只允许在视频结束时暂停
        if (this.ended) { origPause.call(this); }
    };

    // 4. 定时检测：若视频暂停则自动恢复播放
    setInterval(function() {
        document.querySelectorAll('video').forEach(function(v) {
            if (v.paused && !v.ended && v.readyState >= 2 && v.duration > 0) {
                v.play().catch(function(){});
            }
        });
    }, 2000);
})();
"""
