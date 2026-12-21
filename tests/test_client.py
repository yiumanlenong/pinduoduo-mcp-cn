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


if __name__ == "__main__":
    test_parse_chrome_array()
    test_parse_dict_and_text()
    test_summarize()
    test_pagination_cursor()
    print("全部离线测试通过")
