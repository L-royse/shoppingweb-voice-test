# -*- coding: utf-8 -*-
"""
商城接口冒烟/回归（pytest + requests）

基线取自首轮报告实测值；断言按 2026-12-15 复测校准。
每条用例在“当前已知缺陷未修复”时表现为 FAIL，修复后转 PASS——即回归门禁。

运行：
    pytest api_smoke_shop.py -v --tb=short
"""
import pytest

from conftest import SHOP, TIMEOUT


class TestStaticPaths:
    def test_home_200(self, shop):
        r = shop.get(SHOP, timeout=TIMEOUT)
        assert r.status_code == 200
        assert "text/html" in r.headers.get("Content-Type", "")

    def test_robots_200(self, shop):
        r = shop.get(SHOP + "robots.txt", timeout=TIMEOUT)
        assert r.status_code == 200
        assert "user-agent" in r.text.lower()

    def test_sitemap_not_html(self, shop):
        # 回归 SHOP-D-012：sitemap.xml 应返回 XML，而非 HTML 首页
        r = shop.get(SHOP + "sitemap.xml", timeout=TIMEOUT)
        assert "text/html" not in r.headers.get("Content-Type", "") or r.status_code == 404

    def test_soft404_returns_404(self, shop):
        # 回归 SHOP-D-002：不存在路径应返回 404
        r = shop.get(SHOP + "no-such-page-xyz", timeout=TIMEOUT)
        assert r.status_code == 404


class TestSecurityHeaders:
    def test_hsts_present(self, shop):
        # 回归 SHOP-D-004
        r = shop.get(SHOP, timeout=TIMEOUT)
        assert "Strict-Transport-Security" in r.headers

    def test_csp_present(self, shop):
        # 回归 SHOP-D-005
        r = shop.get(SHOP, timeout=TIMEOUT)
        assert "Content-Security-Policy" in r.headers

    def test_cors_no_wildcard_with_credentials(self, shop):
        # 回归 SHOP-D-006：不应 ACAO=* 且 ACAC=true
        r = shop.options(SHOP + "index.php?route=common/home",
                         headers={"Origin": "https://evil.example.com",
                                  "Access-Control-Request-Method": "POST"},
                         timeout=TIMEOUT)
        acao = r.headers.get("Access-Control-Allow-Origin")
        acac = r.headers.get("Access-Control-Allow-Credentials")
        assert not (acao == "*" and str(acac).lower() == "true")


class TestExposure:
    def test_admin_requires_login(self, shop):
        # 回归 SHOP-D-007：/admin/ 可达但只能是登录页，不得泄露后台数据
        # 站点所有者决定保留 /admin/ 入口，故断言「登录页 + 无后台内容」而非 403/404
        r = shop.get(SHOP + "admin/", timeout=TIMEOUT)
        assert r.status_code == 200
        assert 'name="username"' in r.text and 'name="password"' in r.text
        assert "user_token" not in r.text

    def test_error_log_not_public(self, shop):
        # 回归 SHOP-D-009
        r = shop.get(SHOP + "system/storage/logs/error.log", timeout=TIMEOUT)
        assert r.status_code in (403, 404)

    @pytest.mark.parametrize("path", ["/.env", "/.git/HEAD", "/phpinfo.php"])
    def test_sensitive_files_blocked(self, shop, path):
        r = shop.get(SHOP + path.lstrip("/"), timeout=TIMEOUT)
        assert r.status_code in (403, 404)


class TestAuthBehaviour:
    def test_login_wrong_credential_rejected(self, shop):
        # 错误凭据不应建立会话（无 Set-Cookie 新会话 / 返回登录页）
        shop.get(SHOP + "index.php?route=account/login", timeout=TIMEOUT)
        r = shop.post(SHOP + "index.php?route=account/login",
                      data={"email": "notexist@example.com",
                            "password": "wrongpass123"},
                      timeout=TIMEOUT, allow_redirects=True)
        # 仍在登录页路由，说明未登录成功
        assert "route=account/login" in r.url

    def test_forgotten_no_account_enumeration(self, shop):
        # 回归 SHOP-D-008：不应出现 "not found in our records"
        r = shop.post(SHOP + "index.php?route=account/forgotten",
                      data={"email": "notexist@example.com"},
                      timeout=TIMEOUT, allow_redirects=True)
        assert "not found" not in r.text.lower()


class TestCartValidation:
    @pytest.mark.parametrize("qty", ["-5", "999999", "abc"])
    def test_cart_illegal_quantity_rejected(self, shop, qty):
        # 回归 SHOP-D-001：非法数量应被拒绝，不得静默加入
        shop.get(SHOP + "index.php?route=product/product&product_id=43", timeout=TIMEOUT)
        r = shop.post(SHOP + "index.php?route=checkout/cart/add",
                      data={"product_id": "43", "quantity": qty},
                      timeout=TIMEOUT, allow_redirects=True)
        # 成功提示 + 未报错即为放行，属缺陷；修复后应出现校验错误
        assert "quantity" in r.text.lower() or "error" in r.text.lower()
