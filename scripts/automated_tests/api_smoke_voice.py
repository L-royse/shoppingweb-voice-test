# -*- coding: utf-8 -*-
"""
语音社区接口冒烟/回归（pytest + requests）

注意：语音站 /api/auth/* 要求请求自带本站 Origin，否则返回 403「请求来源不匹配」；
本模块的 voice fixture（conftest.py）已统一带上 Origin。

运行：
    pytest api_smoke_voice.py -v --tb=short
"""
import pytest

from conftest import VOICE, TIMEOUT, TEST_USERNAME, TEST_PASSWORD, skip_if_rate_limited


class TestStaticPaths:
    def test_home_200(self, voice):
        r = voice.get(VOICE, timeout=TIMEOUT)
        assert r.status_code == 200
        assert "回声" in r.text

    def test_robots_present(self, voice):
        # 回归 VOICE-D-010：robots.txt 缺失（当前 404）
        r = voice.get(VOICE + "robots.txt", timeout=TIMEOUT)
        assert r.status_code == 200

    def test_custom_404_not_express(self, voice):
        # 回归 VOICE-D-004：不应返回 Express 默认页 "Cannot GET"
        r = voice.get(VOICE + "no-such-page", timeout=TIMEOUT)
        assert "Cannot GET" not in r.text


class TestApiAuthGuard:
    def test_bootstrap_401(self, voice):
        # TC-VOICE-ACC-006 / SEC-007
        r = voice.get(VOICE + "api/bootstrap", timeout=TIMEOUT)
        assert r.status_code == 401
        assert r.json().get("error") == "请先登录"

    def test_messages_401(self, voice):
        # TC-VOICE-ACC-007
        r = voice.get(VOICE + "api/channels/1/messages", timeout=TIMEOUT)
        assert r.status_code == 401


class TestAuthEndpoints:
    def test_register_bad_invite_backend(self, voice):
        # TC-VOICE-INVITE-009：后端应返回 403 + 邀请码错误
        r = voice.post(VOICE + "api/auth/register",
                       json={"username": TEST_USERNAME,
                             "password": TEST_PASSWORD,
                             "inviteCode": "INVALID-CODE-123"},
                       timeout=TIMEOUT)
        skip_if_rate_limited(r, "注册接口")
        assert r.status_code == 403
        assert "邀请码" in r.json().get("error", "")

    def test_origin_check_enforced(self, voice):
        # 安全正向：缺少 Origin 应被拒（403 请求来源不匹配）
        import requests
        r = requests.post(VOICE + "api/auth/register",
                          json={"username": "x", "password": TEST_PASSWORD,
                                "inviteCode": "X"},
                          timeout=TIMEOUT)
        skip_if_rate_limited(r, "注册接口")
        assert r.status_code == 403
        assert "来源" in r.json().get("error", "")

    def test_login_no_rate_limit(self, voice):
        # 回归 VOICE-D-002：连续错误登录应触发限流（当前全 400/401，无限流）
        codes = []
        for _ in range(8):
            r = voice.post(VOICE + "api/auth/login",
                           json={"username": "nobody",
                                 "password": "wrongpassword123"},
                           timeout=TIMEOUT)
            codes.append(r.status_code)
        assert 429 in codes or 423 in codes

    def test_malformed_json_sanitized(self, voice):
        # 回归 VOICE-D-009：畸形 JSON 不应回显解析器原文
        r = voice.post(VOICE + "api/auth/login",
                       data="{bad json!!}",
                       headers={"Content-Type": "application/json"},
                       timeout=TIMEOUT)
        skip_if_rate_limited(r, "登录接口")
        assert r.status_code == 400
        assert "Expected property name" not in r.text


class TestSecurityBaseline:
    def test_hsts_csp_present(self, voice):
        r = voice.get(VOICE, timeout=TIMEOUT)
        assert "Strict-Transport-Security" in r.headers
        assert "Content-Security-Policy" in r.headers

    def test_cors_not_open(self, voice):
        r = voice.get(VOICE + "api/bootstrap",
                      headers={"Origin": "https://evil.example"}, timeout=TIMEOUT)
        assert "Access-Control-Allow-Origin" not in r.headers

    @pytest.mark.parametrize("path", ["/.env", "/.git/HEAD", "/app.js.map", "/backup.zip"])
    def test_sensitive_files_404(self, voice, path):
        r = voice.get(VOICE + path.lstrip("/"), timeout=TIMEOUT)
        assert r.status_code == 404

    def test_static_compressed(self, voice):
        # 回归 VOICE-D-005：app.js 应压缩传输
        r = voice.get(VOICE + "app.js",
                      headers={"Accept-Encoding": "gzip, br"}, timeout=TIMEOUT)
        assert r.headers.get("Content-Encoding") in ("gzip", "br")
