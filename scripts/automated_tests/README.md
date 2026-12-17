# -*- coding: utf-8 -*-
"""
自动化测试脚本框架（P0 优先级）

覆盖：
├─ api_smoke_shop.py        商城接口冒烟/回归（pytest）
├─ api_smoke_voice.py       语音社区接口冒烟/回归（pytest）
├─ regression_blockers.py   阻断缺陷回归（pytest，可独立运行）
├─ lighthouse_ci.py         Lighthouse CI 基线（可读为 CI 步骤）
└─ k6_load.sh               并发压力脚本（k6，需安装 k6）

运行方式：
    pip install -r requirements.txt
    pytest                                     # 在仓库根目录一键运行全部用例（根目录 pytest.ini 已配置）
    pytest api_smoke_shop.py -v --tb=short
    pytest api_smoke_voice.py -v --tb=short
    pytest regression_blockers.py -v --tb=short
    python lighthouse_ci.py --url https://voice.liu-royse.site/
    ./k6_load.sh

限流说明：语音站 /api/auth/* 有 IP 级限流，重复运行遇到 429 时相关用例会
skip 并提示等待限流窗口，而不是误判为失败。

凭据配置：
    仓库内不含任何真实密码，测试账号统一从环境变量读取（见 conftest.py）：
        Windows cmd:   set SYDNEY_QA_USERNAME=xxx & set SYDNEY_QA_PASSWORD=xxx
        PowerShell:    $env:SYDNEY_QA_PASSWORD="xxx"
        bash:          export SYDNEY_QA_PASSWORD=xxx
    未设置时使用占位默认值（NotARealPw12345）。现有注册/登录用例均走
    「预期被拒」路径（邀请码错误、Origin 不符、用户名不存在），密码只需
    满足语音站 12–128 字的长度约束，不需要真实可用凭据。

备注：脚本只读生产环境，默认安全（不产生真实订单/账号）。
"""
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
