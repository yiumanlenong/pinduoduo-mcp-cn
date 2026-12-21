"""离线测试：合成数据，不发网络请求、不碰真实 cookie。

运行：python3 -m pytest tests/ 或 python3 tests/test_client.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from pinduoduo_mcp import client  # noqa: E402


def test_parse_chrome_array():
    text = '[{"name":"PDDAccessToken","value":"x","domain":"mobile.yangkeduo.com"},' \
           '{"name":"pdd_user_id","value":"123"}]'
    cookies = client.parse_cookie_export(text)
    assert [c["name"] for c in cookies] == ["PDDAccessToken", "pdd_user_id"]


def test_parse_dict_and_text():
    assert client.parse_cookie_export('{"cookies":{"a":"1"}}')[0]["name"] == "a"
    cookies = client.parse_cookie_export("a=1; b=2")
    assert [(c["name"], c["value"]) for c in cookies] == [("a", "1"), ("b", "2")]


def test_summarize():
    order = {
        "order_sn": "260101-000000000000001",
        "order_status_prompt": "交易成功",
        "status": 4,
        "mall": {"mall_name": "合成店铺"},
        "order_time": 1767225600,
        "order_amount": 1234,
        "display_amount": 1234,
        "order_goods": [{
            "goods_name": "合成商品", "spec": "规格A", "goods_price": 1234,
            "goods_number": 1, "goods_id": "1", "thumb_url": "https://example.com/a.jpg",
        }],
        "order_link_url": "order.html?order_sn=260101-000000000000001",
        "type": 1,
    }
    s = client.summarize_order(order)
    assert s["order_amount_yuan"] == 12.34
    assert s["mall_name"] == "合成店铺"
    assert s["order_link_url"].startswith("https://mobile.yangkeduo.com/order.html")
    assert s["order_time"] is not None


def test_pagination_cursor(monkeypatch=None):
    """分页必须用上一批最后一条的 offset 作游标，短页结束。"""
    pages = [
        [{"order_sn": f"s{i}", "offset": f"off{i}"} for i in range(20)],
        [{"order_sn": "s20", "offset": "off20"}],
    ]
    calls = []

    def fake_fetch(cookies, order_type, size=20, offset=None):
        calls.append(offset)
        return pages[len(calls) - 1]

    orig_fetch, orig_load = client._fetch_page, client.load_session
    orig_delay = client.PAGE_DELAY_SECONDS
    client._fetch_page = fake_fetch
    client.load_session = lambda path=None: []
    client.PAGE_DELAY_SECONDS = 0
    try:
        result = client.list_orders(status="全部")
    finally:
        client._fetch_page, client.load_session = orig_fetch, orig_load
        client.PAGE_DELAY_SECONDS = orig_delay
    assert result["count"] == 21 and result["complete"] is True
    assert calls == [None, "off19"]


def _fake_orders():
    return {
        "count": 2, "complete": True, "status": "全部",
        "orders": [
            {"order_sn": "260101-000000000000001", "status": "交易成功",
             "mall_name": "合成店铺", "order_time": "2026-01-02 10:00:00",
             "order_amount_yuan": 12.34,
             "goods": [{"goods_name": "合成牙刷头", "spec": "2支装"}]},
            {"order_sn": "260101-000000000000002", "status": "已退款",
             "mall_name": "另一家店", "order_time": "2026-01-20 10:00:00",
             "order_amount_yuan": 5.0,
             "goods": [{"goods_name": "合成垃圾袋", "spec": None}]},
        ],
    }


def test_search_orders_and_stats():
    orig = client.list_orders
    client.list_orders = lambda **kw: _fake_orders()
    try:
        found = client.search_orders("牙刷")
        assert found["count"] == 1 and found["searched_orders"] == 2
        assert client.search_orders("不存在的词")["count"] == 0
        stats = client.order_stats()
        assert stats["total_orders"] == 2
        assert stats["total_amount_yuan"] == 17.34
        assert stats["by_status"]["交易成功"]["count"] == 1
        assert stats["by_month"]["2026-01"]["count"] == 2
    finally:
        client.list_orders = orig


def test_summarize_address():
    item = {"address_id": 1, "name": "张三", "mobile": "13800000000",
            "province": "广东省", "city": "深圳市", "district": "宝安区",
            "address": "示例路1号", "post_code": "", "is_default": 1,
            "uid": 999, "address_snapshot_id": "x"}
    s = client.summarize_address(item)
    assert s["is_default"] is True and s["post_code"] is None
    assert "uid" not in s and "address_snapshot_id" not in s


def test_coupon_type_map():
    assert client.COUPON_TYPES["平台券全部"] == 1
    assert client.COUPON_TYPES["多多支付券"] == 9
    orig = client._api_request
    calls = []

    def fake(method, path, params=None, body=None, referer=None):
        calls.append(body)
        return {"coupons": [], "has_more": False, "total_size": 0,
                "offset": None}

    client._api_request = fake
    try:
        result = client.list_coupons("商家券全部")
        assert result["list_type"] == 6 and result["count"] == 0
        assert calls[0]["list_type"] == 6
        try:
            client.list_coupons("不存在的类型")
            raise AssertionError("应抛 ApiError")
        except client.ApiError:
            pass
    finally:
        client._api_request = orig


if __name__ == "__main__":
    test_parse_chrome_array()
    test_parse_dict_and_text()
    test_summarize()
    test_pagination_cursor()
    test_search_orders_and_stats()
    test_summarize_address()
    test_coupon_type_map()
    print("全部离线测试通过")
