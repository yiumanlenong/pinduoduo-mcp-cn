"""拼多多买家订单 MCP server（stdio，只读）。

MCP（模型上下文协议）server：让 AI 助手通过标准协议调用本地工具。
工具：
- auth_status：查看 cookie 登录凭证导入状态（不回显 cookie 值）
- list_orders：分页查询买家订单，可按状态筛选
- get_order_detail：按订单号查一单（来自列表接口原始数据）

凭证来自用户在自己浏览器登录 mobile.yangkeduo.com 后导出的完整
cookie，存放在 ~/.pinduoduo-mcp/session.json（0600），可用环境变量
PINDUODUO_SESSION_FILE 覆盖路径。导入方法见 CONNECTOR.md。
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
    需要先导入 cookie（见 CONNECTOR.md）；未导入或登录失效时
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


def main():
    mcp.run()


if __name__ == "__main__":
    main()
