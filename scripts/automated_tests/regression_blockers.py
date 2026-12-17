# -*- coding: utf-8 -*-
"""
阻断缺陷回归（pytest + requests）

直接复测首轮报告中判定的发布阻断项；修复后本文件应全部 PASS。
- SHOP-D-002 全站 soft-404
- SHOP-D-003 演示数据未清理（"Your Store" / "test 4"）
- SHOP-D-001 购物车数量非法值被放行
- VOICE-D-001 邀请码错误后端响应（前端展示需 UI 自动化另验）
- VOICE-D-004 404 暴露 Express 默认页

运行：
    pytest regression_blockers.py -v --tb=short
"""
import pytest

from conftest import SHOP, VOICE, TIMEOUT, TEST_USERNAME, TEST_PASSWORD, skip_if_rate_limited


def test_shop_d002_soft404(shop):
    assert shop.get(SHOP + "no-such-page-xyz", timeout=TIMEOUT).status_code == 404


def test_shop_d003_demo_data_cleaned(shop):
    r = shop.get(SHOP, timeout=TIMEOUT)
    assert "Your Store" not in r.text
    assert "test 4" not in r.text.lower()


@pytest.mark.parametrize("qty", ["-5", "999999", "abc"])
def test_shop_d001_cart_quantity(shop, qty):
    shop.get(SHOP + "index.php?route=product/product&product_id=43", timeout=TIMEOUT)
    r = shop.post(SHOP + "index.php?route=checkout/cart/add",
                  data={"product_id": "43", "quantity": qty},
                  timeout=TIMEOUT, allow_redirects=True)
    assert "quantity" in r.text.lower() or "error" in r.text.lower()


def test_voice_d001_register_backend(voice):
    r = voice.post(VOICE + "api/auth/register",
                   json={"username": TEST_USERNAME, "password": TEST_PASSWORD,
                         "inviteCode": "INVALID-CODE-123"}, timeout=TIMEOUT)
    skip_if_rate_limited(r, "注册接口")
    assert r.status_code == 403
    assert "邀请码" in r.json().get("error", "")


def test_voice_d004_custom_404(voice):
    r = voice.get(VOICE + "no-such-page", timeout=TIMEOUT)
    assert "Cannot GET" not in r.text
