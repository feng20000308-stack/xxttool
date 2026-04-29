"""登录模块：自动填写账号密码并完成登录。"""

import asyncio

from playwright.async_api import Page

from .config import (
    LOGIN_URL,
    PAGE_TIMEOUT,
    SEL_LOGIN_BTN,
    SEL_LOGIN_ERR,
    SEL_PHONE,
    SEL_PWD,
    SEL_USER_AVATAR,
)

# Milliseconds between individual keystrokes — simulates human typing speed
TYPING_DELAY_MS = 80


async def login(page: Page, phone: str, password: str) -> bool:
    """
    导航到登录页并使用手机号+密码完成登录。

    Returns:
        True  — 登录成功
        False — 登录失败（凭据错误或其他异常）
    """
    await page.goto(LOGIN_URL, timeout=PAGE_TIMEOUT, wait_until="domcontentloaded")
    await page.wait_for_load_state("networkidle", timeout=PAGE_TIMEOUT)

    # 清空并填写手机号
    await page.fill(SEL_PHONE, "")
    await page.type(SEL_PHONE, phone, delay=TYPING_DELAY_MS)

    # 清空并填写密码
    await page.fill(SEL_PWD, "")
    await page.type(SEL_PWD, password, delay=TYPING_DELAY_MS)

    # 点击登录按钮
    await page.click(SEL_LOGIN_BTN)

    # 等待页面跳转或错误提示
    try:
        await page.wait_for_load_state("networkidle", timeout=PAGE_TIMEOUT)
    except Exception:
        pass

    # 判断结果：若还在 passport 域且有错误提示，则失败
    current_url = page.url
    if "passport" in current_url:
        err = page.locator(SEL_LOGIN_ERR)
        if await err.count() > 0:
            msg = await err.first.inner_text()
            raise RuntimeError(f"登录失败：{msg.strip()}")
        # 可能在等验证码或二次跳转，再等一会
        await asyncio.sleep(2)
        current_url = page.url
        if "passport" in current_url:
            raise RuntimeError("登录失败：跳转超时，请检查账号密码。")

    return True
