#!/usr/bin/env python3
"""拼多多买家订单只读查询命令行。

用法：
    python3 bin/client.py auth-status [--verify]
    python3 bin/client.py list [--status 全部|待付款|拼团中|待发货|待收货|待评价]
                               [--limit N] [--raw]
    python3 bin/client.py detail <订单号>
    python3 bin/client.py search <关键词> [--limit N]
    python3 bin/client.py stats
    python3 bin/client.py user-info
    python3 bin/client.py addresses
    python3 bin/client.py coupons [--type 平台券全部] [--limit N]

凭证在 ~/.pinduoduo-mcp/session.json（0600），导入见 README.md。
全部只读，不回显 cookie 值。
"""

import argparse
import json
import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)

from pinduoduo_mcp import client  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description="拼多多买家订单只读查询")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_auth = sub.add_parser("auth-status", help="查看登录凭证状态")
    p_auth.add_argument("--verify", action="store_true",
                        help="额外发一次请求确认登录态还活着")
    p_list = sub.add_parser("list", help="查询订单列表")
    p_list.add_argument("--status", default="全部",
                        help="全部/待付款/拼团中/待发货/待收货/待评价")
    p_list.add_argument("--limit", type=int, default=None, help="最多返回条数")
    p_list.add_argument("--raw", action="store_true", help="输出接口原始 JSON")
    p_detail = sub.add_parser("detail", help="按订单号查一单")
    p_detail.add_argument("order_sn", help="订单号，如 260101-000000000000001")
    p_search = sub.add_parser("search", help="在自己的订单里按关键词搜索")
    p_search.add_argument("keyword", help="关键词（商品名/店铺/订单号）")
    p_search.add_argument("--limit", type=int, default=None, help="最多返回条数")
    sub.add_parser("stats", help="订单按状态/按月统计")
    sub.add_parser("user-info", help="账号信息（昵称等）")
    sub.add_parser("addresses", help="收货地址列表")
    p_coupons = sub.add_parser("coupons", help="优惠券列表")
    p_coupons.add_argument("--type", default="平台券全部",
                           help="平台券全部/商家券全部/多多支付券等")
    p_coupons.add_argument("--limit", type=int, default=None, help="最多返回条数")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "auth-status":
            result = client.auth_status(verify=args.verify)
        elif args.cmd == "list":
            result = client.list_orders(
                status=args.status, limit=args.limit, raw=args.raw
            )
        elif args.cmd == "detail":
            result = client.get_order_detail(args.order_sn)
        elif args.cmd == "search":
            result = client.search_orders(args.keyword, limit=args.limit)
        elif args.cmd == "stats":
            result = client.order_stats()
        elif args.cmd == "user-info":
            result = client.user_info()
        elif args.cmd == "addresses":
            result = client.list_addresses()
        else:
            result = client.list_coupons(
                coupon_type=args.type, limit=args.limit
            )
    except (client.AuthError, client.ApiError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
