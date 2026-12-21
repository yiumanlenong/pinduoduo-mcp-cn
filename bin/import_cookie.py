#!/usr/bin/env python3
"""导入拼多多 cookie：python3 bin/import_cookie.py < 导出的cookie.json

写入 ~/.pinduoduo-mcp/session.json（0600），不回显 cookie 值。
格式与闲鱼那次一致：Chrome cookie 导出扩展的 JSON 数组，
导出 mobile.yangkeduo.com 域完整 cookie。详见 CONNECTOR.md。
"""

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)

from pinduoduo_mcp.import_cookie import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
