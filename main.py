"""XXTTool 命令行入口。

用法：
    python main.py -u 手机号 -p 密码
    python main.py -u 手机号 -p 密码 --headless
    python main.py -u 手机号 -p 密码 --courses 高数 英语
"""

import argparse
import asyncio
import sys

from xxttool.app import XXTTool


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="xxttool",
        description="超星学习通全自动刷课辅助工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  python main.py -u 13800000000 -p mypassword
  python main.py -u 13800000000 -p mypassword --headless
  python main.py -u 13800000000 -p mypassword --courses 高等数学 大学英语
        """,
    )
    parser.add_argument("-u", "--user", required=True, metavar="手机号", help="登录手机号")
    parser.add_argument("-p", "--password", required=True, metavar="密码", help="登录密码")
    parser.add_argument(
        "--headless",
        action="store_true",
        default=False,
        help="无头模式（后台运行，不显示浏览器窗口）",
    )
    parser.add_argument(
        "--browser",
        choices=["chromium", "firefox", "webkit"],
        default="chromium",
        help="浏览器内核（默认：chromium）",
    )
    parser.add_argument(
        "--courses",
        nargs="*",
        metavar="关键词",
        default=None,
        help="只处理名称包含指定关键词的课程，不填则处理全部课程",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    tool = XXTTool(
        phone=args.user,
        password=args.password,
        headless=args.headless,
        browser_type=args.browser,
        course_filter=args.courses,
    )
    try:
        asyncio.run(tool.run())
    except KeyboardInterrupt:
        print("\n[中断] 用户手动终止。")
        sys.exit(0)
    except RuntimeError as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
