# 悉尼服务器双站点 API 接口文档

| 项目 | 内容 |
| --- | --- |
| 文档编号 | DOC-SYD-API-2026-001 |
| 文档版本 | V1.0 |
| 被测系统 | `https://shop.liu-royse.site/`（OpenCart 商城）<br>`https://voice.liu-royse.site/`（回声 Echo Room 语音社区） |
| 探测日期 | 2026-11-19 09:53–10:30（UTC+8） |
| 编制日期 | 2026-12-14 |
| 数据来源 | 黑盒探测 + 两份测试报告与用例库实测记录 |
| 依据报告 | [商城软件测试报告](01_商城/商城软件测试报告.md)（RPT-SYD-SHOP-2026-001）<br>[语音社区软件测试报告](02_语音社区/语音社区软件测试报告.md)（RPT-SYD-VOICE-2026-001） |

---

## 0 阅读说明

1. **本文档是黑盒测试视角的接口探测汇总，不是官方接口规范。** 项目方未提供源码、OpenAPI/Swagger 或接口说明，全部条目来自实际发起的 HTTP 请求与页面行为观察，未获取到任何服务端路由表。
2. **每条接口标注可信级别**，避免把推断当成事实：

| 标记 | 含义 |
| --- | --- |
| 【实测·正常】 | 已实际请求，行为符合预期 |
| 【实测·异常】 | 已实际请求，行为与预期不符（多为已登记缺陷） |
| 【推测·未验证】 | 由前端代码特征、页面行为或接口命名推断存在，**未经实际请求验证** |
| 【未执行】 | 已知需要但受账号、授权或环境限制无法测试 |

3. 未登录状态下无法进入业务内部，**登录后的绝大部分接口（频道、消息、语音信令）未能枚举**，仅能确认鉴权拦截行为。完整接口清单需项目方提供源码或授权账号后补充。
4. 与用例、缺陷的对应关系直接引用原编号，便于回溯：商城 `TC-SHOP-*` / `SHOP-D-*`，语音 `TC-VOICE-*` / `VOICE-D-*`。

---

## 1 两站架构与公共约定

### 1.1 架构差异

| 维度 | 商城（OpenCart） | 语音社区（Echo Room） |
| --- | --- | --- |
| 应用形态 | 服务端渲染（PHP） | 单页应用（SPA，前端 `app.js` 约 248KB） |
| 路由风格 | `index.php?route=<模块/动作>` 查询串 + 少量真实路径 | `/api/*` REST 风格 JSON 接口 + `/ws` WebSocket |
| 服务端 | nginx 1.24.0 + PHP（OpenCart） | nginx 1.24.0 反向代理 + Node.js/Express（由 404 默认页推断） |
| 鉴权载体 | 会话 Cookie `OCSESSID`（Secure、HttpOnly、SameSite=Strict） | 未登录请求返回 401，推测为 Cookie 或 Bearer 会话（未确证） |
| 未登录访问受保护资源 | 302 重定向到 `account/login` | 401 + 统一 JSON 错误体 |

### 1.2 共同传输与安全基线

| 项目 | 商城 | 语音社区 |
| --- | --- | --- |
| 协议 | HTTPS，TLS 1.3（TLS_AES_256_GCM_SHA384） | HTTPS，TLS 1.3（TLS_AES_256_GCM_SHA384） |
| 证书 | Let's Encrypt，CN=shop.liu-royse.site，2026-11-16 至 2027-02-14 | Let's Encrypt，CN=voice.liu-royse.site，2026-11-17 至 2027-02-15 |
| HTTP 版本 | HTTP/1.1（ALPN 未协商 h2） | HTTP/1.1（ALPN 未协商 h2） |
| HSTS | **缺失**（SHOP-D-004） | 已配置 |
| CSP | **缺失**（SHOP-D-005） | 已配置 |
| 其他响应头 | X-Frame-Options: SAMEORIGIN、X-Content-Type-Options、Referrer-Policy | X-Content-Type-Options、Referrer-Policy、Permissions-Policy |
| CORS | `ACAO: *` 且 `ACAC: true` 并存，允许 PUT/DELETE（配置矛盾，SHOP-D-006） | 不返回 `ACAO`（带伪造 Origin 实测无回显，TC-VOICE-SEC-008） |
| 压缩 | HTML 启用 gzip | HTML 启用 gzip；`app.js`/`style.css` 未压缩 |
| www 子域 | 未单独探测 | DNS 解析失败（VOICE-D-003） |

---

## 2 商城（OpenCart）接口

### 2.1 接口清单

| # | 方法 | 路径 / 参数 | 用途 | 鉴权 | 实测结果 | 关联 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S-01 | GET | `/` | 首页 | 无 | 200，HTML 33,452 B（gzip），中位数 807ms | TC-SHOP-GOODS-001 | 【实测·正常】 |
| S-02 | GET | `index.php?route=account/register` | 注册页 | 无 | 200，字段齐全 | TC-SHOP-ACC-001 | 【实测·正常】 |
| S-03 | POST | `index.php?route=account/register` | 提交注册 | 无 | 空提交返回四项字段校验错误；非法邮箱/短密码均被拒，未创建账号 | TC-SHOP-ACC-002/003/004 | 【实测·正常】 |
| S-04 | GET | `index.php?route=account/login` | 登录页 | 无 | 200 | TC-SHOP-ACC-007 | 【实测·正常】 |
| S-05 | POST | `index.php?route=account/login` | 提交登录 | 无 | 错误凭据返回统一 Warning，不泄露账号存在性；同一邮箱连续 6 次失败后锁定，提示“1 小时后重试” | TC-SHOP-ACC-008/009/010 | 【实测·正常】 |
| S-06 | GET | `index.php?route=account/forgotten` | 忘记密码页 | 无 | 200；提交未注册邮箱返回 “The E-Mail Address was not found in our records” | TC-SHOP-ACC-016/017，**SHOP-D-008** | 【实测·异常】账号可枚举 |
| S-07 | GET | `index.php?route=account/order` | 订单列表 | 登录 | 未登录应重定向登录页（未单独执行，收藏夹场景已验证同类行为） | TC-SHOP-ACC-014 | 【未执行】 |
| S-08 | GET | `index.php?route=account/wishlist` | 收藏夹 | 登录 | 未登录跳转 Account Login | TC-SHOP-ACC-015 | 【实测·正常】 |
| S-09 | GET | `index.php?route=product/product&product_id=43` | 商品详情 | 无 | 200，MacBook，602 USD | TC-SHOP-GOODS-005 | 【实测·正常】 |
| S-10 | GET | `index.php?route=product/product&product_id=999999` | 不存在商品 | 无 | **HTTP 200**，正文 “cannot be found”，状态码错误（soft 404） | TC-SHOP-GOODS-006，**SHOP-D-002** | 【实测·异常】 |
| S-11 | GET | `index.php?route=product/product&product_id=43'` / `abc` | 商品 ID 注入 / 非法参数 | 无 | `43'` 正常返回商品页；`abc` 返回 404；均无 SQL 报错 | TC-SHOP-SEC-009 | 【实测·正常】 |
| S-12 | GET | `index.php?route=product/search&search=...` | 关键词搜索 | 无 | 正常关键词返回结果；空关键词进入空结果页无提示；`' OR 1=1 --` 返回 0 件无报错；`<script>` 被转义为 `&lt;script&gt;` | TC-SHOP-GOODS-007/008/009/010 | 【实测·异常】空词（SHOP-D-011） |
| S-13 | GET | 分类页（含 `path` 参数）、`route=product/category` | 分类浏览 | 无 | 一级/二级/空分类均 200，商品数量与导航一致 | TC-SHOP-GOODS-002/003/004 | 【实测·正常】 |
| S-14 | GET/POST | `index.php?route=checkout/cart` | 购物车 | 会话 Cookie（游客可用） | 加购/删除/金额计算正常；**数量可被篡改为 999999、-5、0、abc**，服务端无校验 | TC-SHOP-CART-001~011 | 【实测·异常】SHOP-D-001/D-010 |
| S-15 | GET | `index.php?route=checkout/checkout` | 结算页 | 会话 | 200，含 Register/Guest 选项；必填、邮箱、密码、隐私政策校验正常 | TC-SHOP-ORDER-001~005 | 【实测·正常】 |
| S-16 | POST | 结算提交 / 下单动作 | 生成订单 | 会话 | 为免污染生产库未执行 | TC-SHOP-ORDER-006/007/011 | 【未执行】 |
| S-17 | GET | `/no-such-page-xyz` | 任意不存在路径 | 无 | **HTTP 200，渲染首页**（全站 soft 404） | TC-SHOP-GOODS-006，**SHOP-D-002** | 【实测·异常】 |
| S-18 | GET | `/sitemap.xml` | 站点地图 | 无 | **HTTP 200，返回 HTML 首页** | TC-SHOP-CONTENT-005，**SHOP-D-012** | 【实测·异常】 |
| S-19 | GET | `/robots.txt` | 爬虫规则 | 无 | 200，含 `page`、`sort`、`filter` 等屏蔽规则 | TC-SHOP-CONTENT-004 | 【实测·正常】 |
| S-20 | GET | `/admin/` | 后台入口 | 无（公网直接可达） | 200，返回后台登录页 | TC-SHOP-SEC-006，**SHOP-D-007** | 【实测·异常】 |
| S-21 | GET | `/system/storage/logs/error.log` | 日志文件 | 无 | 200，`application/octet-stream`，当前 0 字节 | TC-SHOP-SEC-008，**SHOP-D-009** | 【实测·异常】 |
| S-22 | GET | `/.env`、`/.git/HEAD`、`/phpinfo.php` | 敏感文件 | 无 | 分别返回 403、403、404 | TC-SHOP-SEC-007 | 【实测·正常】 |
| S-23 | OPTIONS/GET | 任意接口 + 伪造 `Origin` | CORS 行为 | — | 返回 `ACAO: *` 且 `ACAC: true`，允许 PUT/DELETE，组合矛盾 | TC-SHOP-SEC-005，SHOP-D-006 | 【实测·异常】 |
| S-24 | POST | `route=checkout/...` 支付网关回调 | 支付回调 | 网关验签 | 无沙箱与授权，未验证金额篡改/重放/验签 | TC-SHOP-PAY-002~007 | 【未执行】 |

> 说明：OpenCart 的 `route=` 为逻辑路由，真实 URL 形如 `index.php?route=account/login`，也可能经 SEO 重写为路径形式。表中 `account/forgotten`、`product/category` 等为标准 OpenCart 默认路由名，实测通过页面交互触发；若站点启用了 SEO URL，实际路径可能不同。

### 2.2 商城接口层主要结论

- **鉴权与防护**：登录错误提示不泄露账号存在性、具备失败锁定；商品 ID 与搜索参数对 SQL 注入、反射型 XSS 有基本防护；Cookie 关键属性齐全。
- **状态码语义失效**：任意不存在路径与不存在商品均返回 200（S-10、S-17），`sitemap.xml` 亦返回 HTML（S-18），影响 SEO 与安全扫描识别。
- **参数校验缺失在交易链路**：购物车数量接口无服务端校验（S-14），可构造超大/负数订单，属发布阻断项。
- **配置类**：HSTS/CSP 缺失、CORS 矛盾、后台与日志路径公网可达。

---

## 3 语音社区（Echo Room）接口

### 3.1 接口清单（已实测）

| # | 方法 | 路径 | 用途 | 鉴权 | 实测结果 | 关联 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V-01 | GET | `/` | SPA 入口 / 落地页 | 无 | 200，HTML 7,078 B（gzip），中位数 759ms | TC-VOICE-INVITE-001 | 【实测·正常】 |
| V-02 | POST | `/api/auth/register` | 邀请码注册 | 无（凭邀请码） | **403**，JSON `{"error":"邀请码不正确"}`；后端正确，但前端不展示 | TC-VOICE-INVITE-008/009，**VOICE-D-001** | 【实测·异常】前端无提示 |
| V-03 | POST | `/api/auth/register`（连续 10 次错误邀请码） | 邀请码爆破防护 | 无 | 10 次均 403，**无限流、无延迟、无锁定** | TC-VOICE-INVITE-010，**VOICE-D-002** | 【实测·异常】 |
| V-04 | POST | `/api/auth/login` | 登录 | 无 | 错误密码返回 401；连续 8 次均 401，无限流 | TC-VOICE-SEC-010，**VOICE-D-002** | 【实测·异常】 |
| V-05 | POST | `/api/auth/login`（提交非法 JSON） | 错误处理 | 无 | **400**，返回解析器原始错误（如 `Expected property name or }`） | TC-VOICE-SEC-009，**VOICE-D-009** | 【实测·异常】 |
| V-06 | GET | `/api/bootstrap` | 加载空间引导数据 | 登录 | 未登录 **401**，JSON `{"error":"请先登录"}` | TC-VOICE-ACC-006、TC-VOICE-SEC-007 | 【实测·正常】 |
| V-07 | GET | `/api/channels/1/messages` | 拉取频道消息 | 登录 | 未登录 **401**，不返回任何消息 | TC-VOICE-ACC-007、TC-VOICE-SEC-007 | 【实测·正常】 |
| V-08 | 任意 | 带 `Origin: https://evil.example` 请求 API | CORS 校验 | — | 响应不含 `Access-Control-Allow-Origin`，浏览器阻止跨域读取 | TC-VOICE-SEC-008 | 【实测·正常】 |
| V-09 | GET | `/no-such-page` | 不存在路径 | 无 | 404，返回 Express 默认页 `Cannot GET /no-such-page`（暴露框架） | TC-VOICE-SEC-005，**VOICE-D-004** | 【实测·异常】 |
| V-10 | GET | `/.env`、`/.git/HEAD`、`/app.js.map`、`/backup.zip` | 敏感文件 | 无 | 均返回 404 | TC-VOICE-SEC-006 | 【实测·正常】 |
| V-11 | GET | `/robots.txt` | 爬虫规则 | 无 | 404（缺失） | TC-VOICE-UI-010，**VOICE-D-010** | 【实测·异常】 |
| V-12 | GET | `/app.js`、`/style.css` | 静态资源 | 无 | 247,723 B / 13,834 B，均未压缩，`Cache-Control: max-age=0`，中位数 1,896ms / 823ms | TC-VOICE-PERF-002/003/004，**VOICE-D-005/006** | 【实测·异常】 |
| V-13 | WS | `/ws` | WebSocket 长连接 | 登录（推断） | 未登录不可用；握手与心跳、鉴权未测 | TC-VOICE-RT-001、TC-VOICE-SEC-011 | 【未执行】 |
| V-14 | WS | `/ws` 直接发送加入房间指令 | WebSocket 鉴权 | 未认证 | 未测（需分析信令协议与授权） | TC-VOICE-SEC-011 | 【未执行】 |

### 3.2 推测存在但未验证的接口

> 以下由 SPA 前端行为与接口命名规范推断，**未经实际请求验证**，仅用于提示后续测试重点，不作为接口契约。

| # | 方法 | 推测路径 | 推测用途 | 依据 | 建议验证点 |
| --- | --- | --- | --- | --- | --- |
| P-01 | POST | `/api/auth/logout` | 退出登录 | 与 `/api/auth/login` 同族 | 会话失效、Cookie 清除 |
| P-02 | GET | `/api/channels` | 获取频道列表 | 与 `/api/channels/1/messages` 同级资源 | 越权可见性、私有频道过滤 |
| P-03 | POST | `/api/channels` | 创建频道 | 前端具备频道管理 UI | 权限校验、名称冲突与长度 |
| P-04 | POST | `/api/channels/:id/messages` | 发送消息 | 消息接口需读写对称 | XSS 存储、长度、频率限制 |
| P-05 | PUT/DELETE | `/api/channels/:id` | 修改/删除频道 | 频道管理 UI | 越权改删 |
| P-06 | GET | `/api/members` 或 `/api/spaces/:id/members` | 成员列表 | 页面含成员列表模块 | 隐私字段暴露 |
| P-07 | WS 事件 | `join` / `leave` / `offer` / `answer` / `ice-candidate` | 语音房间信令（SIP over WebSocket / WebRTC） | 前端内置 SIP over WS 相关实现 | 未认证入房、跨空间越权、信令伪造 |
| P-08 | GET | `/api/health` 或 `/healthz` | 健康检查 | Express 常见约定 | 是否泄露版本/内部信息 |

### 3.3 语音社区接口层主要结论

- **鉴权基线良好**：未登录访问 `/api/bootstrap`、`/api/channels/*/messages` 统一 401 且不泄露数据；CORS 未放开。
- **准入接口存在两类问题**：一是错误邀请码后端返回正确但前端未提示（阻断转化）；二是登录/邀请码接口均无失败限流，可被暴力枚举。
- **错误处理不统一**：畸形 JSON 直接回显解析器原文（V-05），404 暴露 Express 默认页（V-09）。
- **核心业务接口未覆盖**：频道、消息、语音信令均在登录后，缺少有效邀请码与账号，全部未验证（见 P-01~P-08）。

---

## 4 两站接口安全基线对比

| 检查项 | 商城 | 语音社区 | 说明 |
| --- | --- | --- | --- |
| 未登录受保护接口 | 302 重定向登录页 | 401 + 统一 JSON | 两者均未泄露数据 |
| 登录失败限流 | 有（6 次锁定 1 小时） | **无** | 语音需补限流（VOICE-D-002） |
| 账号枚举 | 找回密码可枚举（SHOP-D-008） | 登录提示不泄露 | 商城需统一提示 |
| CORS | 配置矛盾（`*`+凭据） | 不放开 | 商城需收敛 |
| HSTS / CSP | 均缺失 | 均已配置 | 商城需补齐 |
| 不存在路径状态码 | 200（soft 404） | 404（但暴露框架） | 商城更严重，语音需自定义页 |
| 敏感文件 | `.env`/`.git` 403，`phpinfo` 404 | 均 404 | 均未泄露 |
| 参数注入防护 | 商品 ID/搜索有基本防护 | 未验证（需登录） | 语音待补 |
| 错误信息 | 较克制 | 畸形 JSON 回显原文、404 暴露框架 | 语音需统一错误处理 |
| 后台/日志暴露 | `/admin/` 与日志路径公网可达 | 未见同类路径 | 商城需限制 |

---

## 5 覆盖缺口与后续建议

### 5.1 本轮未能覆盖的接口

1. **商城**：登录后账户接口（地址簿、订单、退换货）、结算提交与订单生成、支付网关跳转及异步回调（验签、重放、金额篡改）、后台全部接口。
2. **语音社区**：全部登录后业务接口（频道 CRUD、成员、消息收发与历史分页）、`/ws` 握手与信令鉴权、跨空间越权、音频编解码协商相关接口。

### 5.2 建议

1. **请项目方提供**：接口文档或源码路由表（OpenAPI/Express 路由/OpenCart 控制器清单）、测试环境与测试账号、支付沙箱、语音信令与 TURN 配置说明。
2. **补齐接口级测试**：以本文档 S-01~S-24、V-01~V-14 为已有基线，登录后按 P-01~P-08 方向枚举并验证鉴权与越权。
3. **接口规范建议**：统一错误响应结构（`{code,message,data}`）、统一 4xx/5xx 状态码语义、为写接口增加幂等键与限流、补全 OpenAPI 文档。

### 5.3 证据说明

各接口的关键实测数据（状态码、响应体摘要、响应头、耗时）逐条记录于两份报告的附录 B 与 Excel 用例库“实际结果”列；原始请求响应报文与截图未随本文件归档，需要复核时按本文档路径与参数重放。

> 本文档为测试交付物，随 [README](README.md) 一同维护；接口有变更时请同步更新本文档与关联用例。
