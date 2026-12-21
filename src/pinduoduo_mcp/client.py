"""拼多多买家订单只读客户端（非官方）。

原理（2026-12-21 实测，见 RESEARCH.md）：
用户在自己浏览器登录拼多多网页版（mobile.yangkeduo.com）后导出完整
cookie（浏览器小饼干，即登录凭证）导入本机，工具带 cookie 直连订单
列表接口：

    POST https://mobile.yangkeduo.com/proxy/api/api/aristotle/order_list_v4?pdduid=<pdd_user_id>
    {"type": "all", "page": 1, "size": 20, "origin_host_name": "mobile.yangkeduo.com"}

关键实测结论：
- 不带 anti_content（防爬签名参数）也能查：纯 cookie 直连返回 200，
  两单验证订单与网页版一致。旧开源脚本靠提取页面 JS 生成
  anti_content，那条路现在不是必需的，本工具不实现它。
- 分页游标是上一批最后一条订单自己的 offset 字段，不是页号：
  page 参数单独递增只会重复返回第一批，offset 传订单号也不行。
- type 筛选取值来自网页版前端代码：all / unpaidV2（待付款）/
  grouping（拼团中）/ unshipping（待发货）/ unreceived（待收货）/
  unrated（待评价）。无效 type 与空结果都返回空列表，无法区分。
- 未登录/登录失效：HTTP 424 + error_code 40001。
- size 请求 30 实测只回 20，本工具每页上限按 20。

全程只读：只调订单列表这一个接口，不下单、不付款、不确认收货、
不申请退款。登录（短信验证码/扫码/滑块）由用户本人在浏览器完成，
工具不实现、不绕过。
"""

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

SESSION_PATH = os.environ.get(
    "PINDUODUO_SESSION_FILE",
    os.path.expanduser("~/.pinduoduo-mcp/session.json"),
)
API_URL = "https://mobile.yangkeduo.com/proxy/api/api/aristotle/order_list_v4"
REFERER = "https://mobile.yangkeduo.com/orders.html"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
PAGE_SIZE_MAX = 20
PAGE_DELAY_SECONDS = 0.6
MAX_PAGES = 50

# 状态筛选：中文名 / 英文别名 -> 接口 type 值（前端代码核实）
STATUS_MAP = {
    "全部": "all",
    "all": "all",
    "待付款": "unpaidV2",
    "unpaid": "unpaidV2",
    "unpaidV2": "unpaidV2",
    "拼团中": "grouping",
    "grouping": "grouping",
    "待发货": "unshipping",
    "unshipping": "unshipping",
    "待收货": "unreceived",
    "unreceived": "unreceived",
    "待评价": "unrated",
    "unrated": "unrated",
}

IMPORT_HINT = (
    "未找到拼多多登录凭证文件 {path}。\n"
    "请在自己电脑的 Chrome 打开 https://mobile.yangkeduo.com/orders.html "
    "登录（手机号验证码或拼多多 App 扫码），确认订单可见后，"
    "用 cookie 导出扩展导出 mobile.yangkeduo.com 域的完整 cookie"
    "（JSON 数组格式，与闲鱼那次一致），然后导入：\n"
    "  python3 ~/workspace/custom-connectors/custom.pinduoduo/bin/import_cookie.py < 导出的文件.json\n"
    "详见 CONNECTOR.md。"
)

EXPIRED_HINT = (
    "拼多多登录态已失效（接口返回 error_code 40001）。"
    "请在自己电脑的 Chrome 重新登录 mobile.yangkeduo.com，"
    "重新导出 cookie 并导入（见 CONNECTOR.md）。"
)


class AuthError(Exception):
    """登录凭证缺失、格式不对或已失效。"""


class ApiError(Exception):
    """订单接口返回了非登录类的错误。"""


def parse_cookie_export(text):
    """把导出的 cookie 文本解析成 [{name, value, domain, ...}] 列表。

    支持三种格式：
    1. Chrome cookie 导出扩展的 JSON 数组（每项含 name/value/domain）；
    2. {"cookies": [...]} 或 {"cookies": {"名": "值"}}；
    3. 纯文本 "名=值; 名=值"（从请求头复制的那种）。
    """
    text = text.strip()
    if not text:
        raise AuthError("cookie 内容为空。")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if data is not None:
        if isinstance(data, dict) and "cookies" in data:
            data = data["cookies"]
        if isinstance(data, dict):
            return [{"name": k, "value": str(v)} for k, v in data.items()]
        if isinstance(data, list):
            cookies = []
            for item in data:
                if isinstance(item, dict) and item.get("name"):
                    cookies.append(item)
            if cookies:
                return cookies
        raise AuthError("cookie JSON 格式无法识别：需要 cookie 数组或 {\"cookies\": ...}。")
    cookies = []
    for part in text.split(";"):
        part = part.strip()
        if "=" in part:
            name, value = part.split("=", 1)
            cookies.append({"name": name.strip(), "value": value.strip()})
    if not cookies:
        raise AuthError("cookie 文本无法识别：需要 JSON 数组或「名=值; 名=值」格式。")
    return cookies


def save_session(cookies, path=None):
    """把 cookie 列表写入凭证文件，权限 0600（仅本人可读写）。"""
    path = path or SESSION_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(cookies, f, ensure_ascii=False)
    os.chmod(path, 0o600)
    return path


def load_session(path=None):
    path = path or SESSION_PATH
    if not os.path.exists(path):
        raise AuthError(IMPORT_HINT.format(path=path))
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise AuthError(f"凭证文件 {path} 读取失败：{e}。请重新导入（见 CONNECTOR.md）。")
    cookies = parse_cookie_export(text)
    names = {c["name"] for c in cookies}
    missing = [n for n in ("PDDAccessToken", "pdd_user_id") if n not in names]
    if missing:
        raise AuthError(
            f"凭证文件缺少关键 cookie：{', '.join(missing)}。"
            "请确认导出的是 mobile.yangkeduo.com 域的完整 cookie 后重新导入。"
        )
    return cookies


def auth_status(verify=False):
    """登录凭证状态（不回显任何 cookie 值）。

    verify=True 时额外发一次订单列表请求（每页 1 条）确认登录态还活着。
    """
    result = {"session_file": SESSION_PATH, "imported": False}
    if not os.path.exists(SESSION_PATH):
        result["hint"] = IMPORT_HINT.format(path=SESSION_PATH)
        return result
    try:
        cookies = load_session()
    except AuthError as e:
        result["error"] = str(e)
        return result
    names = [c["name"] for c in cookies]
    result.update(
        imported=True,
        cookie_count=len(cookies),
        has_access_token="PDDAccessToken" in names,
        has_user_id="pdd_user_id" in names,
        domains=sorted({c.get("domain", "") for c in cookies if c.get("domain")}),
    )
    for c in cookies:
        if c["name"] == "PDDAccessToken" and c.get("expirationDate"):
            result["access_token_expires_at"] = _iso_time(c["expirationDate"])
    if verify:
        try:
            page = _fetch_page(cookies, "all", size=1)
            result["verified"] = True
            result["first_page_orders"] = len(page)
        except (AuthError, ApiError) as e:
            result["verified"] = False
            result["verify_error"] = str(e)
    return result


def _fetch_page(cookies, order_type, size=PAGE_SIZE_MAX, offset=None):
    """请求一页订单。offset 是上一批最后一条订单的 offset 字段。"""
    values = {c["name"]: str(c.get("value", "")) for c in cookies}
    body = {
        "type": order_type,
        "page": 1,
        "size": size,
        "origin_host_name": "mobile.yangkeduo.com",
    }
    if offset is not None:
        body["offset"] = offset
    url = f"{API_URL}?pdduid={values.get('pdd_user_id', '')}"
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://mobile.yangkeduo.com",
        "Referer": REFERER,
        "User-Agent": USER_AGENT,
        "Cookie": "; ".join(f"{c['name']}={c.get('value', '')}" for c in cookies),
        "AccessToken": values.get("PDDAccessToken", ""),
        "token": values.get("PDDAccessToken", ""),
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            status, text = resp.status, resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", "ignore")
    except urllib.error.URLError as e:
        raise ApiError(f"请求拼多多订单接口失败（网络错误）：{e.reason}")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ApiError(
            f"拼多多订单接口返回非 JSON（HTTP {status}），可能触发了风控验证。"
            "请先在浏览器打开订单页确认能正常看订单，再重试；"
            "本工具不绕过验证码/滑块。"
        )
    error_code = data.get("error_code")
    if error_code == 40001:
        raise AuthError(EXPIRED_HINT)
    if error_code:
        raise ApiError(
            f"拼多多订单接口错误 error_code={error_code}"
            f"{('：' + str(data['error_msg'])) if data.get('error_msg') else ''}"
        )
    if status != 200:
        raise ApiError(f"拼多多订单接口 HTTP {status}。")
    orders = data.get("orders")
    return orders if isinstance(orders, list) else []


def list_orders(status="全部", limit=None, page_size=PAGE_SIZE_MAX, raw=False):
    """分页拉取买家订单（只读）。

    status: 全部/待付款/拼团中/待发货/待收货/待评价（或 all 等英文值）。
    limit: 最多返回条数，不传则拉全量（上限 MAX_PAGES 页）。
    raw: True 返回接口原始订单对象；False 返回整理后的摘要。
    返回 {"count", "complete", "status", "orders"}；
    complete=False 表示没确认拉到底（到页数上限或服务端重复回同一批）。
    """
    order_type = STATUS_MAP.get(status)
    if order_type is None:
        raise ApiError(
            f"不支持的状态筛选：{status}。可选：全部、待付款、拼团中、"
            "待发货、待收货、待评价。"
        )
    cookies = load_session()
    size = max(1, min(int(page_size), PAGE_SIZE_MAX))
    collected, seen = [], set()
    offset, complete = None, False
    for page_no in range(MAX_PAGES):
        if page_no:
            time.sleep(PAGE_DELAY_SECONDS)
        batch = _fetch_page(cookies, order_type, size=size, offset=offset)
        added = 0
        for order in batch:
            sn = order.get("order_sn")
            if sn and sn not in seen:
                seen.add(sn)
                collected.append(order)
                added += 1
        if limit is not None and len(collected) >= limit:
            collected = collected[:limit]
            complete = len(batch) < size
            break
        if len(batch) < size:
            complete = True
            break
        if added == 0:
            # 服务端无视游标、重复回同一批：停下并如实标注不完整
            break
        offset = batch[-1].get("offset")
        if not offset:
            break
    return {
        "count": len(collected),
        "complete": complete,
        "status": status,
        "orders": collected if raw else [summarize_order(o) for o in collected],
    }


def get_order_detail(order_sn):
    """按订单号查一单（只读）。

    网页版订单页没有公开的详情接口（前端代码里只有订单列表接口），
    这里分页拉列表定位该单，返回整理摘要 + 接口原始对象。
    原始对象含商品、店铺、金额、物流单号等列表接口给的全部字段；
    收货地址、支付明细等详情页独有信息拿不到，如实标注。
    """
    result = list_orders(status="全部", raw=True)
    for order in result["orders"]:
        sub_sns = [s.get("order_sn") for s in (order.get("orders") or [])]
        if order.get("order_sn") == order_sn or order_sn in sub_sns:
            return {
                "found": True,
                "order": summarize_order(order),
                "raw": order,
                "note": "详情来自订单列表接口原始数据；收货地址/支付明细等"
                        "详情页独有信息不在列表接口里。",
            }
    return {
        "found": False,
        "order_sn": order_sn,
        "searched_orders": result["count"],
        "complete": result["complete"],
        "note": "在已拉取的订单列表里没找到该订单号。"
                + ("" if result["complete"] else "列表未确认拉全，可能在更早的订单里。"),
    }


_CST = timezone(timedelta(hours=8))


def _iso_time(ts):
    try:
        ts = float(ts)
    except (TypeError, ValueError):
        return None
    if ts <= 0:
        return None
    if ts > 1e12:  # 毫秒
        ts /= 1000
    return datetime.fromtimestamp(ts, tz=_CST).strftime("%Y-%m-%d %H:%M:%S")


def _yuan(fen):
    try:
        return round(int(fen) / 100, 2)
    except (TypeError, ValueError):
        return None


def summarize_order(order):
    """把接口原始订单整理成摘要。金额接口给的是分，这里换算成元。

    注意（实测）：order_amount 与实际支付可能差几分（支付立减等
    不在这个字段里），核对实付以订单详情页为准。
    """
    subs = order.get("orders") or []
    if subs:
        goods = [g for s in subs for g in (s.get("order_goods") or [])]
    else:
        goods = order.get("order_goods") or []
    link = order.get("order_link_url") or ""
    if link and not link.startswith("http"):
        link = "https://mobile.yangkeduo.com/" + link.lstrip("/")
    return {
        "order_sn": order.get("order_sn"),
        "parent_order_sn": order.get("parent_order_sn") or None,
        "sub_order_sns": [s.get("order_sn") for s in subs if s.get("order_sn")],
        "status": order.get("order_status_prompt")
        or (subs[0].get("order_status_prompt") if subs else None),
        "status_code": order.get("status"),
        "mall_name": (order.get("mall") or {}).get("mall_name"),
        "order_time": _iso_time(order.get("order_time")),
        "order_amount_yuan": _yuan(order.get("order_amount")),
        "display_amount_yuan": _yuan(order.get("display_amount")),
        "shipping_amount_yuan": _yuan(order.get("shipping_amount")),
        "discount_amount_yuan": _yuan(order.get("discount_amount")),
        "goods": [
            {
                "goods_name": g.get("goods_name"),
                "spec": g.get("spec"),
                "goods_price_yuan": _yuan(g.get("goods_price")),
                "goods_number": g.get("goods_number"),
                "goods_id": g.get("goods_id"),
                "thumb_url": g.get("thumb_url"),
            }
            for g in goods
        ],
        "tracking_number": order.get("tracking_number") or None,
        "shipping_time": _iso_time(order.get("shipping_time")),
        "receive_time": _iso_time(order.get("receive_time")),
        "order_link_url": link or None,
        "type": order.get("type"),
    }
