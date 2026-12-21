"""拼多多买家订单 MCP server（stdio，只读）。

MCP（模型上下文协议）server：让 AI 助手通过标准协议调用本地工具。
工具：
- auth_status：查看 cookie 登录凭证导入状态（不回显 cookie 值）
- list_orders：分页查询买家订单，可按状态筛选
- get_order_detail：按订单号查一单（来自列表接口原始数据）
- search_orders：在自己的订单里按关键词搜索（本地过滤）
- order_stats：订单按状态/按月统计（本地聚合）
- user_info：账号信息（昵称、头像等）
- list_addresses：收货地址列表
- list_coupons：优惠券列表（按平台券/商家券/多多支付券分类）

凭证来自用户在自己浏览器登录 mobile.yangkeduo.com 后导出的完整
cookie，存放在 ~/.pinduoduo-mcp/session.json（0600），可用环境变量
PINDUODUO_SESSION_FILE 覆盖路径。导入方法见 README.md。
全部只读：不下单、不付款、不确认收货、不申请退款。
"""

from typing import Optional

try:
    from mcp.server.fastmcp import FastMCP as _Server  # mcp 1.x
except ImportError:
    from mcp.server.mcpserver import MCPServer as _Server  # mcp 2.x 改名

from . import client

mcp = _Server("pinduoduo-mcp")


@mcp.tool()
def auth_status(verify: bool = False) -> dict:
    """查看拼多多登录凭证的导入状态（只读，不回显 cookie 值）。

    返回凭证文件路径、是否已导入、cookie 条数、是否含关键 cookie
    （PDDAccessToken / pdd_user_id）、登录令牌过期时间（如导出里有）。
    verify=True 时额外发一次订单列表请求确认登录态还活着。
    """
    return client.auth_status(verify=verify)


@mcp.tool()
def list_orders(
    status: str = "全部",
    limit: Optional[int] = None,
    page_size: int = 20,
    raw: bool = False,
) -> dict:
    """查询拼多多买家订单（只读），按时间从新到旧。

    参数：
    - status: 全部 / 待付款 / 拼团中 / 待发货 / 待收货 / 待评价。
      注意：某状态下没订单与筛选无效都返回空列表（接口行为），
      筛选值来自网页版前端代码。
    - limit: 最多返回条数，不传则分页拉全量。
    - page_size: 每页条数，接口实测上限 20。
    - raw: True 返回接口原始订单对象；False 返回整理摘要
      （订单号、状态、店铺、下单时间、金额、商品清单、物流单号）。
      金额单位元；接口金额与实付可能差几分，以详情页为准。

    返回 count、complete（是否确认拉到底）、orders。
    需要先导入 cookie（见 README.md）；未导入或登录失效时
    返回 error 字段说明导入方法，不会崩溃。
    """
    try:
        return client.list_orders(
            status=status, limit=limit, page_size=page_size, raw=raw
        )
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


@mcp.tool()
def get_order_detail(order_sn: str) -> dict:
    """按订单号查一单拼多多订单（只读），如 260101-000000000000001。

    网页版没有公开的订单详情接口，这里分页拉订单列表定位该单，
    返回整理摘要 + 接口原始对象（含商品、店铺、金额、物流单号）。
    收货地址、支付明细等详情页独有信息拿不到。
    没找到时返回 found=False 和已搜索条数。
    """
    try:
        return client.get_order_detail(order_sn)
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


@mcp.tool()
def search_orders(keyword: str, limit: Optional[int] = None) -> dict:
    """在自己的拼多多订单里按关键词搜索（只读）。

    匹配商品名、规格、店铺名、订单号，数据来自订单列表本地过滤。
    注意：这是搜已买订单；拼多多商品搜索接口需要防爬签名，
    纯 cookie 直连被拒绝（实测），本工具不提供商品搜索。
    """
    try:
        return client.search_orders(keyword, limit=limit)
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


@mcp.tool()
def order_stats() -> dict:
    """拼多多订单统计（只读）：总单数、接口金额合计、按状态和按月汇总。

    金额是接口 order_amount 合计，含已退款订单，与实付可能差几分，
    结合 by_status 解读。
    """
    try:
        return client.order_stats()
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


@mcp.tool()
def user_info() -> dict:
    """拼多多账号信息（只读）：昵称、头像、性别、是否装有 App。"""
    try:
        return client.user_info()
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


@mcp.tool()
def list_addresses() -> dict:
    """拼多多收货地址列表（只读）：姓名、手机号、省市区、详细地址、
    是否默认。用户自己的地址簿，仅供本人查询，不要外发。"""
    try:
        return client.list_addresses()
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


@mcp.tool()
def list_coupons(
    coupon_type: str = "平台券全部", limit: Optional[int] = None
) -> dict:
    """拼多多优惠券列表（只读）。

    coupon_type 可选：平台券全部/平台券即将过期/平台券新获得/
    平台券推荐好券/平台券全场通用/商家券全部/商家券快过期/
    商家券新获得/多多支付券。
    返回 count、total_size、coupons（接口原始对象；开发时测试账号
    各类均为 0 张，单张券字段结构未实测）。
    """
    try:
        return client.list_coupons(coupon_type=coupon_type, limit=limit)
    except (client.AuthError, client.ApiError) as e:
        return {"error": str(e)}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
