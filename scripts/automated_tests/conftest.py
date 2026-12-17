# -*- coding: utf-8 -*-
"""pytest 公共配置：会话、站点地址、语音站 Origin 处理。

关键发现（2026-12-15 实测）：
- 语音站 /api/auth/* 校验 Origin：缺少或非本站 Origin 时返回 403 "请求来源不匹配"。
  因此 API 写请求必须带 Origin: https://voice.liu-royse.site。
- 语音站登录密码约束 12–128 字，短密码返回 400 "内容长度须为 12–128 字"。
"""
import os

import pytest
import requests

SHOP = "https://shop.liu-royse.site/"
VOICE = "https://voice.liu-royse.site/"
ORIGIN = "https://voice.liu-royse.site"
TIMEOUT = 20
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SydneyQA/1.0"

# 测试账号凭据统一从环境变量读取，仓库内不落任何真实密码。
# 默认值是明显不可用的占位串：现有注册/登录用例都走「预期被拒」路径
# （邀请码错误、Origin 不符、用户名不存在），密码只需满足站点 12–128 字的长度约束。
# 日后若要新增需要真实登录的用例，请设置 SYDNEY_QA_USERNAME / SYDNEY_QA_PASSWORD，
# 不要把真实密码写进代码或提交进仓库。
TEST_USERNAME = os.getenv("SYDNEY_QA_USERNAME", "badcodeuser")
TEST_PASSWORD = os.getenv("SYDNEY_QA_PASSWORD", "NotARealPw12345")


def skip_if_rate_limited(resp, action):
    """语音站 /api/auth/* 有 IP 级限流：上一次运行触发的 429 会污染后续用例。

    429 属于环境状态而非被测逻辑的结论，跳过并提示等待限流窗口，避免误判为缺陷。
    """
    if resp.status_code == 429:
        pytest.skip(f"{action} 被站点限流（HTTP 429），本轮无法验证，等待限流窗口后重跑")


def _new_session():
    s = requests.Session()
    s.headers["User-Agent"] = UA
    return s


@pytest.fixture(scope="module")
def shop():
    s = _new_session()
    yield s
    s.close()


@pytest.fixture(scope="module")
def voice():
    s = _new_session()
    s.headers["Origin"] = ORIGIN  # 语音站 API 要求同源
    yield s
    s.close()
