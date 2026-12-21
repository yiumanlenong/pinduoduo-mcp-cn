"""导入拼多多 cookie 登录凭证。

用法：
    python3 bin/import_cookie.py < 导出的cookie.json
    python3 bin/import_cookie.py 导出的cookie.json

支持 Chrome cookie 导出扩展的 JSON 数组（与闲鱼那次一致）、
{"cookies": ...} 以及「名=值; 名=值」纯文本。
写入 ~/.pinduoduo-mcp/session.json（0600），只打印 cookie 名称和
条数，绝不回显 cookie 值。
"""

import sys

from . import client


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv:
        try:
            with open(argv[0], encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print(f"读取文件失败：{e}", file=sys.stderr)
            return 1
    else:
        text = sys.stdin.read()
    try:
        cookies = client.parse_cookie_export(text)
    except client.AuthError as e:
        print(str(e), file=sys.stderr)
        return 1
    names = [c["name"] for c in cookies]
    missing = [n for n in ("PDDAccessToken", "pdd_user_id") if n not in names]
    if missing:
        print(
            f"导入失败：缺少关键 cookie {', '.join(missing)}。"
            "请确认已在浏览器登录 mobile.yangkeduo.com 并导出该域完整 cookie。",
            file=sys.stderr,
        )
        return 1
    path = client.save_session(cookies)
    print(f"已导入 {len(cookies)} 个 cookie 到 {path}（0600）。")
    print("cookie 名称：" + ", ".join(sorted(names)))
    print("可用 bin/client.py auth-status --verify 验证登录态。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
