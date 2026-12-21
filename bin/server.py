#!/usr/bin/env python3
"""启动拼多多订单 MCP server（stdio，只读）。

需要先在 .venv 里装好依赖（见 CONNECTOR.md），用 venv 的 python 运行：
    .venv/bin/python bin/server.py
"""

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)

from pinduoduo_mcp.server import main  # noqa: E402

if __name__ == "__main__":
    main()
