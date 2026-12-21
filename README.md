# pinduoduo-mcp-cn（拼多多买家订单只读 MCP，非官方）

让 AI 助手通过 MCP（模型上下文协议，Model Context Protocol）只读查询
你自己的拼多多买家订单。

登录方式是 cookie 导入：你在自己的浏览器里登录拼多多网页版，导出
完整 cookie 后导入本工具，工具带 cookie 直连网页版订单列表接口
（`mobile.yangkeduo.com` 的 `order_list_v4`）。

只读设计：不下单、不付款、不确认收货、不申请退款。登录时的扫码、
短信验证码、滑块等认证全部由你本人在浏览器里完成，本工具不处理、
不绕过任何验证码。

## 原理说明

- 拼多多网页版订单列表接口在带完整登录 cookie（关键是
  `PDDAccessToken` 和 `pdd_user_id`）时可直接返回订单数据。
- `anti_content`（拼多多网页端的防爬签名参数）经实测**不是必需的**：
  不带该参数、纯 cookie 直连即可查到订单，因此本工具不实现签名生成。
  若拼多多日后升级风控导致接口不可用，工具会如实报错，不做绕过。
- 分页游标使用上一批最后一条订单自身的 `offset` 字段（实测结论；
  单独递增页码只会重复第一批）。

## 工具

| 工具 | 说明 |
|---|---|
| `auth_status` | 登录凭证导入状态（不回显 cookie 值），可选在线验证登录态 |
| `list_orders` | 分页查订单，可按全部/待付款/拼团中/待发货/待收货/待评价筛选 |
| `get_order_detail` | 按订单号查一单（数据来自列表接口，含原始对象） |

## 安装

需要 Python 3.10+。

```bash
git clone https://github.com/yiumanlenong/pinduoduo-mcp-cn.git
cd pinduoduo-mcp-cn
python3 -m venv .venv
.venv/bin/pip install -e .
```

## 导入登录凭证

1. 在自己电脑的 Chrome 打开 https://mobile.yangkeduo.com/orders.html ，
   用手机号验证码或拼多多 App 扫码登录，确认订单可见。
2. 用 cookie 导出扩展导出 `mobile.yangkeduo.com` 域的完整 cookie
   （JSON 数组格式；关键 cookie 是 `PDDAccessToken` 和 `pdd_user_id`）。
3. 导入（存到 `~/.pinduoduo-mcp/session.json`，权限 0600）：

   ```bash
   python3 bin/import_cookie.py < 导出的文件.json
   python3 bin/client.py auth-status --verify
   ```

cookie 失效（接口返回未登录错误）时，重复以上步骤重新导出导入即可。

## 使用

MCP server（stdio，标准输入输出）：

```bash
.venv/bin/pinduoduo-mcp
```

在支持 MCP 的客户端里把上面这条命令配置为 server 启动命令即可。

命令行直接查：

```bash
python3 bin/client.py list --limit 10
python3 bin/client.py list --status 待收货
python3 bin/client.py detail <订单号>
```

## 说明与限制（如实标注）

- 网页版没有公开的订单详情接口，`get_order_detail` 的数据来自列表
  接口定位该订单，拿不到收货地址、支付明细等详情页独有信息。
- 接口返回的金额与实际支付可能有小额差异（例如支付立减不体现在
  该字段），核对实付请以订单详情页为准。
- 状态筛选的取值来自网页版前端代码；开发时测试账号的订单均为终态，
  各筛选的非空结果未实测，如遇异常欢迎提 issue。
- 请控制请求频率，仅用于查询自己的订单数据。
- 凭证文件（`~/.pinduoduo-mcp/session.json`）等同于登录态，
  不要提交到任何仓库、不要外发。

## 许可证

MIT。非拼多多官方产品，与拼多多无关联。
