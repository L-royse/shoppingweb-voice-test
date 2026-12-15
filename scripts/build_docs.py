# -*- coding: utf-8 -*-
"""生成两份测试报告与两套 Excel 用例库。"""
import sys
from pathlib import Path
from collections import Counter, OrderedDict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent))
import cases_shop
import cases_voice

BASE = Path(__file__).resolve().parent.parent
OUT_SHOP = BASE / "01_商城"
OUT_VOICE = BASE / "02_语音社区"
OUT_SHOP.mkdir(exist_ok=True)
OUT_VOICE.mkdir(exist_ok=True)

STATUS_ORDER = ["通过", "失败", "阻塞", "未执行"]


# --------------------------------------------------------------------------
# 缺陷数据
# --------------------------------------------------------------------------
SHOP_DEFECTS = [
    dict(id="SHOP-D-001", title="购物车数量缺少服务端校验，可构造超大或负数订单",
         module="购物车", severity="严重", priority="P1", status="待修复",
         cases="TC-SHOP-CART-005、006、007",
         steps="1. 打开 MacBook 商品详情；2. 数量输入 999999 并加入购物车；3. 再次加入 1 件；4. 将数量改为 -5；5. 将数量改为 abc。",
         actual="服务端接受 999999 并与已有数量合并为 1000000 件，总价 602,000,002 USD；-5 被接受并从总量中扣减；abc 提示添加成功但数量未变化。",
         expected="数量必须为大于 0 的整数，且不得超过库存与单笔限购上限；非法值应拒绝并给出明确提示。",
         impact="可生成远超库存与合理金额的订单，存在超卖、资金与库存数据失真风险。",
         advice="在服务端统一校验数量类型、范围、库存与限购；前端校验仅作辅助，不能作为唯一防线。"),
    dict(id="SHOP-D-002", title="任意不存在的 URL 返回 HTTP 200 并渲染首页",
         module="商品", severity="严重", priority="P1", status="待修复",
         cases="TC-SHOP-GOODS-006、TC-SHOP-CONTENT-005",
         steps="1. 访问 /no-such-page-xyz；2. 访问 product_id=999999；3. 访问 /sitemap.xml。",
         actual="三者均返回 HTTP 200：前两者渲染首页或“cannot be found”文案，sitemap.xml 返回 HTML 首页。",
         expected="不存在的页面返回 404；无效商品返回 404；sitemap.xml 返回合法 XML。",
         impact="搜索引擎会大量收录无效页面，形成重复内容；安全扫描器无法通过状态码识别异常路径。",
         advice="在 nginx 或 OpenCart 控制器层统一处理 404；为 sitemap 提供真实 XML；增加 canonical。"),
    dict(id="SHOP-D-003", title="站点仍保留 OpenCart 演示数据与占位信息",
         module="内容", severity="严重", priority="P1", status="待修复",
         cases="TC-SHOP-GOODS-002、TC-SHOP-CONTENT-006",
         steps="1. 访问首页；2. 展开 MP3 Players 分类；3. 查看页脚与联系方式。",
         actual="标题与页脚为 Your Store，存在 test 4 至 test 24 等演示分类、演示商品与品牌，联系电话为 123456789。",
         expected="使用真实站点名称、Logo、联系方式、商品与分类，清理全部演示数据。",
         impact="直接影响品牌可信度与转化率，用户可能误购演示商品，SEO 关键词混乱。",
         advice="上线前执行数据初始化清单：站点信息、分类、商品、品牌、页面、支付与配送配置。"),
    dict(id="SHOP-D-004", title="未启用 HSTS",
         module="安全", severity="一般", priority="P2", status="待修复",
         cases="TC-SHOP-SEC-001",
         steps="1. 使用 HTTPS 访问首页；2. 查看响应头。",
         actual="响应中无 Strict-Transport-Security。",
         expected="返回 max-age 不少于 6 个月的 HSTS，并覆盖子域名。",
         impact="首次访问仍可能被降级到 HTTP，存在 SSL Stripping 风险。",
         advice="先以 max-age=300 灰度，确认全站 HTTPS 后提升至一年并考虑 includeSubDomains。"),
    dict(id="SHOP-D-005", title="缺少内容安全策略 CSP",
         module="安全", severity="一般", priority="P2", status="待修复",
         cases="TC-SHOP-SEC-002",
         steps="1. 使用 HTTPS 访问首页；2. 查看 Content-Security-Policy。",
         actual="响应中无 CSP。",
         expected="配置 default-src、script-src、img-src 等白名单策略。",
         impact="一旦出现 XSS，缺少浏览器侧的第二道缓解措施。",
         advice="先以 Report-Only 收集资源清单，再逐步收紧并上线强制策略。"),
    dict(id="SHOP-D-006", title="CORS 同时允许任意源与凭据，配置矛盾",
         module="安全", severity="一般", priority="P2", status="待确认",
         cases="TC-SHOP-SEC-005",
         steps="1. 请求首页并携带 Origin；2. 查看 CORS 响应头。",
         actual="Access-Control-Allow-Origin 为 *，同时 Access-Control-Allow-Credentials 为 true，并允许 PUT、DELETE。",
         expected="按业务白名单返回具体源；不需要跨域时移除相关响应头。",
         impact="浏览器会拒绝该组合，但配置意图混乱，后续若改为反射 Origin 将直接产生跨域凭据风险。",
         advice="确认实际跨域需求后改为白名单，并限制方法与请求头。"),
    dict(id="SHOP-D-007", title="管理后台登录页对公网直接暴露",
         module="安全", severity="一般", priority="P2", status="待修复",
         cases="TC-SHOP-SEC-006",
         steps="1. 访问 https://shop.liu-royse.site/admin/。",
         actual="返回 200 与后台登录页。",
         expected="限制来源 IP、启用双因素，或至少修改默认路径并增加访问控制。",
         impact="后台成为撞库与暴力破解的直接入口。",
         advice="配置 nginx allow/deny 或 VPN 访问；启用双因素与登录失败锁定。"),
    dict(id="SHOP-D-008", title="找回密码接口可枚举已注册账号",
         module="账户", severity="一般", priority="P2", status="待修复",
         cases="TC-SHOP-ACC-017",
         steps="1. 打开忘记密码页；2. 提交未注册邮箱；3. 提交已注册邮箱并比较提示。",
         actual="未注册邮箱返回“The E-Mail Address was not found in our records”。",
         expected="无论邮箱是否存在均返回相同提示，并通过邮件完成后续流程。",
         impact="攻击者可批量判断邮箱是否注册，为撞库与钓鱼提供依据。",
         advice="统一提示文案，加入图形验证码与频率限制。"),
    dict(id="SHOP-D-009", title="存储日志路径可公网访问",
         module="安全", severity="一般", priority="P2", status="待修复",
         cases="TC-SHOP-SEC-008",
         steps="1. 请求 /system/storage/logs/error.log。",
         actual="返回 200，Content-Type 为 application/octet-stream，当前文件为 0 字节。",
         expected="日志目录禁止公网访问，返回 403 或 404。",
         impact="一旦日志写入内容，可能泄露路径、SQL、用户信息等敏感数据。",
         advice="在 nginx 中屏蔽 storage、system/storage 等目录，并将日志移出 Web 根目录。"),
    dict(id="SHOP-D-010", title="购物车数量改为 0 时静默删除商品",
         module="购物车", severity="轻微", priority="P3", status="待修复",
         cases="TC-SHOP-CART-004",
         steps="1. 购物车中有商品；2. 将数量改为 0 并更新。",
         actual="商品被直接移除，无确认与提示。",
         expected="提示数量至少为 1，或明确询问是否移除。",
         impact="用户误操作导致购物车内容丢失。",
         advice="增加前端二次确认与后端最小数量校验。"),
    dict(id="SHOP-D-011", title="空关键词搜索进入空结果页且无提示",
         module="商品", severity="轻微", priority="P3", status="待修复",
         cases="TC-SHOP-GOODS-008",
         steps="1. 搜索框留空提交。",
         actual="进入标题为“Search -”的空结果页，无任何提示。",
         expected="提示请输入关键词，或展示全部商品与热门推荐。",
         impact="用户不知道下一步该做什么，体验受损。",
         advice="前端阻止空提交并给出提示；服务端返回友好空状态页。"),
    dict(id="SHOP-D-012", title="sitemap.xml 返回 HTML 首页",
         module="内容", severity="轻微", priority="P3", status="待修复",
         cases="TC-SHOP-CONTENT-005",
         steps="1. 访问 /sitemap.xml。",
         actual="返回 200 与 text/html 首页内容。",
         expected="返回 application/xml 的站点地图。",
         impact="搜索引擎无法获取有效站点结构。",
         advice="生成真实 sitemap 并在 robots.txt 中声明。"),
    dict(id="SHOP-D-013", title="首页可访问性审计三项不达标",
         module="界面", severity="轻微", priority="P3", status="待修复",
         cases="TC-SHOP-UI-010",
         steps="1. 对首页执行 Lighthouse 可访问性审计。",
         actual="得分 0.79；存在按钮无可访问名、文字对比度不足、触控目标过小。",
         expected="得分不低于 0.9，关键控件具备可访问名与足够对比度。",
         impact="屏幕阅读器用户与低视力用户使用困难。",
         advice="为图标按钮补充 aria-label，调整配色至 4.5:1，增大触控目标。"),
    dict(id="SHOP-D-014", title="未启用 HTTP/2 且静态资源缓存策略未验证",
         module="性能", severity="轻微", priority="P3", status="待优化",
         cases="TC-SHOP-PERF-007",
         steps="1. 检查 TLS ALPN；2. 检查静态资源响应头。",
         actual="ALPN 协商结果为 http/1.1；动态页使用 no-store。",
         expected="启用 HTTP/2，静态资源使用长缓存与内容哈希。",
         impact="并发加载多个资源时效率偏低。",
         advice="nginx 开启 http2，静态资源设置 expires 与 immutable。"),
]

VOICE_DEFECTS = [
    dict(id="VOICE-D-001", title="邀请码错误时前端无任何提示",
         module="准入", severity="严重", priority="P1", status="待修复",
         cases="TC-VOICE-INVITE-008",
         steps="1. 点击“使用邀请码加入”；2. 填写用户名、12 位密码与错误邀请码；3. 提交。",
         actual="后端返回 403 与 {error: 邀请码不正确}，页面错误区域仍为空，用户无反馈。",
         expected="在表单下方展示“邀请码不正确”，并保留已填写内容。",
         impact="新用户无法判断失败原因，直接阻断注册转化。",
         advice="在注册请求的 catch 分支读取 error 字段并写入 #auth-error；补充网络异常兜底提示。"),
    dict(id="VOICE-D-002", title="登录接口缺少失败次数限制",
         module="安全", severity="一般", priority="P2", status="待修复",
         cases="TC-VOICE-SEC-010、TC-VOICE-INVITE-010",
         steps="1. 连续 8 次提交错误密码；2. 连续 10 次提交错误邀请码。",
         actual="登录均返回 401，邀请码均返回 403，未出现 429、延迟或锁定。",
         expected="按 IP 与账号双维度限制失败频率，触发后返回 429 或临时锁定。",
         impact="可被用于密码与邀请码暴力枚举。",
         advice="增加滑动窗口限流与指数退避，记录失败审计日志。"),
    dict(id="VOICE-D-003", title="www 子域名无法解析",
         module="准入", severity="一般", priority="P2", status="待修复",
         cases="—",
         steps="1. 访问 https://www.voice.liu-royse.site/；2. 执行 DNS 解析。",
         actual="DNS 解析失败，而 voice.liu-royse.site 正常。",
         expected="www 与主域名均可访问，并 301 统一到首选域名。",
         impact="按习惯输入 www 的用户无法访问，品牌入口分裂。",
         advice="添加 www 的 CNAME/A 记录，配置 301 到主域名。"),
    dict(id="VOICE-D-004", title="404 页面暴露 Express 默认错误页",
         module="安全", severity="一般", priority="P2", status="待修复",
         cases="TC-VOICE-SEC-005",
         steps="1. 访问 /no-such-page。",
         actual="返回 Express 默认页：Cannot GET /no-such-page，英文且暴露框架特征。",
         expected="返回与站点风格一致的中文 404 页面。",
         impact="暴露技术栈，且与中文产品体验不一致。",
         advice="增加统一 404 处理中间件，关闭 x-powered-by。"),
    dict(id="VOICE-D-005", title="主脚本 app.js 未压缩且禁止缓存",
         module="性能", severity="一般", priority="P2", status="待修复",
         cases="TC-VOICE-PERF-002、TC-VOICE-PERF-004",
         steps="1. 首次访问首页；2. 查看 app.js 的 Content-Encoding、大小与耗时；3. 刷新页面观察缓存。",
         actual="248KB 未压缩传输，中位数加载 1896ms；Cache-Control 为 public, max-age=0，每次回源。",
         expected="启用 gzip 或 brotli，使用内容哈希文件名并设置长缓存。",
         impact="跨境访问首屏明显变慢，重复访问无收益。",
         advice="nginx 开启 gzip/brotli；构建产物加 hash；设置 Cache-Control immutable。"),
    dict(id="VOICE-D-006", title="样式表未压缩且不缓存",
         module="性能", severity="一般", priority="P2", status="待修复",
         cases="TC-VOICE-PERF-003",
         steps="1. 首次访问首页；2. 查看 style.css 响应头与耗时。",
         actual="13.8KB 未压缩，中位数 823ms，max-age=0。",
         expected="压缩传输并启用协商或长缓存。",
         impact="增加首屏阻塞时间。",
         advice="与静态资源策略一并整改。"),
    dict(id="VOICE-D-007", title="缺少 meta description",
         module="界面", severity="轻微", priority="P3", status="待修复",
         cases="TC-VOICE-UI-009",
         steps="1. 查看首页源码 head；2. 执行 Lighthouse SEO 审计。",
         actual="无 meta description，SEO 得分 0.75。",
         expected="提供 120–160 字的中文描述。",
         impact="搜索结果摘要不可控，点击率受影响。",
         advice="补充 description、Open Graph 与 canonical。"),
    dict(id="VOICE-D-008", title="部分文字对比度不足",
         module="界面", severity="轻微", priority="P3", status="待修复",
         cases="TC-VOICE-UI-008",
         steps="1. 执行 Lighthouse 可访问性审计。",
         actual="得分 0.94，存在对比度不足提示。",
         expected="正文与背景对比度不低于 4.5:1。",
         impact="低视力用户阅读困难。",
         advice="调整次级文字与占位符颜色。"),
    dict(id="VOICE-D-009", title="畸形 JSON 返回底层解析错误",
         module="安全", severity="轻微", priority="P3", status="待修复",
         cases="TC-VOICE-SEC-009",
         steps="1. 向 /api/auth/login 提交非法 JSON。",
         actual="返回 400，内容为 JSON 解析器的原始错误信息。",
         expected="返回统一的“请求格式不正确”，不暴露实现细节。",
         impact="泄露运行时与解析器特征。",
         advice="增加全局错误处理，屏蔽内部异常文本。"),
    dict(id="VOICE-D-010", title="缺少 robots.txt",
         module="界面", severity="轻微", priority="P3", status="待修复",
         cases="TC-VOICE-UI-010",
         steps="1. 访问 /robots.txt。",
         actual="返回 404。",
         expected="提供 robots.txt，明确允许或禁止抓取。",
         impact="爬虫行为不可控，私有空间页面可能被索引。",
         advice="输出 robots.txt 并禁止抓取 /api 与频道路径。"),
    dict(id="VOICE-D-011", title="登录页密码最小长度可能阻断历史短密码账号",
         module="准入", severity="轻微", priority="P3", status="待确认",
         cases="TC-VOICE-INVITE-005",
         steps="1. 打开登录页；2. 输入少于 12 位的密码。",
         actual="输入框 minlength=12，浏览器直接阻止提交。",
         expected="登录只校验必填，长度策略由注册与服务端控制。",
         impact="若存在早期短密码账号，将无法登录且无提示。",
         advice="确认历史账号策略；登录页移除 minlength，仅保留服务端校验。"),
    dict(id="VOICE-D-012", title="未登录引导接口 401 在控制台产生错误噪声",
         module="界面", severity="轻微", priority="P3", status="待优化",
         cases="TC-VOICE-UI-001",
         steps="1. 未登录打开首页；2. 查看控制台。",
         actual="每次加载均出现一条 401 资源错误。",
         expected="未登录状态属正常分支，不应记为前端错误。",
         impact="干扰真实错误监控与告警。",
         advice="将 401 作为预期分支处理，或在登录后再请求 bootstrap。"),
]


# --------------------------------------------------------------------------
# 工具函数
# --------------------------------------------------------------------------
def summarize(cases):
    total = len(cases)
    cnt = Counter(c[8] for c in cases)
    executed = cnt["通过"] + cnt["失败"]
    return {
        "total": total,
        "pass": cnt["通过"],
        "fail": cnt["失败"],
        "blocked": cnt["阻塞"],
        "notrun": cnt["未执行"],
        "executed": executed,
        "pass_rate_exec": (cnt["通过"] / executed * 100) if executed else 0,
        "exec_rate": executed / total * 100,
    }


def module_rows(cases):
    order = OrderedDict()
    for c in cases:
        order.setdefault(c[1], []).append(c)
    rows = []
    for mod, items in order.items():
        cnt = Counter(x[8] for x in items)
        ex = cnt["通过"] + cnt["失败"]
        rows.append({
            "module": mod, "total": len(items), "pass": cnt["通过"],
            "fail": cnt["失败"], "blocked": cnt["阻塞"], "notrun": cnt["未执行"],
            "exec": ex, "rate": (cnt["通过"] / ex * 100) if ex else 0,
        })
    return rows


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def severity_counts(defects):
    c = Counter(d["severity"] for d in defects)
    return [("严重", c.get("严重", 0)), ("一般", c.get("一般", 0)), ("轻微", c.get("轻微", 0))]


def defect_sections(defects):
    out = []
    for d in defects:
        out.append(f"### {d['id']}　{d['title']}\n")
        out.append(md_table(["项目", "内容"], [
            ["缺陷编号", d["id"]],
            ["所属模块", d["module"]],
            ["严重程度", d["severity"]],
            ["优先级", d["priority"]],
            ["当前状态", d["status"]],
            ["关联用例", d["cases"]],
            ["复现步骤", d["steps"].replace("\n", "<br>")],
            ["实际结果", d["actual"]],
            ["预期结果", d["expected"]],
            ["影响分析", d["impact"]],
            ["修复建议", d["advice"]],
        ]))
        out.append("")
    return "\n".join(out)


def appendix_rows(cases):
    return [[c[0], c[1], c[2], c[3], c[8]] for c in cases]


# --------------------------------------------------------------------------
# Excel 生成
# --------------------------------------------------------------------------
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
HEAD_FONT = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="微软雅黑", size=9)
TITLE_FONT = Font(name="微软雅黑", size=16, bold=True, color="1F3864")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
STATUS_FILL = {
    "通过": PatternFill("solid", fgColor="C6EFCE"),
    "失败": PatternFill("solid", fgColor="FFC7CE"),
    "阻塞": PatternFill("solid", fgColor="FFE699"),
    "未执行": PatternFill("solid", fgColor="E7E6E6"),
}
SEV_FILL = {
    "严重": PatternFill("solid", fgColor="FFC7CE"),
    "一般": PatternFill("solid", fgColor="FFE699"),
    "轻微": PatternFill("solid", fgColor="DDEBF7"),
}


def style_header(ws, row, cols):
    for c in range(1, cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[row].height = 28


def write_sheet(ws, headers, rows, widths, status_col=None, sev_col=None, freeze="A2"):
    ws.append(headers)
    style_header(ws, 1, len(headers))
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=len(headers)):
        for cell in row:
            cell.font = BODY_FONT
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    if status_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row=row, column=status_col)
            f = STATUS_FILL.get(cell.value)
            if f:
                cell.fill = f
                cell.alignment = Alignment(horizontal="center", vertical="center")
    if sev_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row=row, column=sev_col)
            f = SEV_FILL.get(cell.value)
            if f:
                cell.fill = f
                cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = freeze
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"


def build_excel(path, title, subtitle, cases, defects, extra_info):
    s = summarize(cases)
    wb = Workbook()

    ws = wb.active
    ws.title = "概览"
    ws.sheet_view.showGridLines = False
    ws.merge_cells("A1:D1")
    ws["A1"] = title
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 32

    ws["A2"] = subtitle
    ws["A2"].font = Font(name="微软雅黑", size=10, color="595959")

    info = list(extra_info.items()) + [
        ("用例总数", s["total"]), ("已执行", s["executed"]),
        ("通过", s["pass"]), ("失败", s["fail"]),
        ("阻塞", s["blocked"]), ("未执行", s["notrun"]),
        ("执行率", f"{s['exec_rate']:.1f}%"),
        ("执行通过率", f"{s['pass_rate_exec']:.1f}%"),
    ]
    start = 4
    for i, (k, v) in enumerate(info):
        r = start + i
        ws.cell(row=r, column=1, value=k).font = Font(name="微软雅黑", size=9, bold=True)
        ws.cell(row=r, column=2, value=v).font = BODY_FONT
        ws.cell(row=r, column=1).border = BORDER
        ws.cell(row=r, column=2).border = BORDER

    ws.cell(row=start + len(info) + 2, column=1, value="状态说明").font = Font(name="微软雅黑", size=9, bold=True)
    notes = [
        ("通过", "实际结果与预期一致"),
        ("失败", "实际结果与预期不符，已登记缺陷"),
        ("阻塞", "因缺少账号、环境或授权无法执行，需外部条件解除"),
        ("未执行", "本轮未覆盖，原因见备注列"),
    ]
    for i, (k, v) in enumerate(notes):
        r = start + len(info) + 3 + i
        c1 = ws.cell(row=r, column=1, value=k)
        c1.fill = STATUS_FILL[k]
        c1.font = BODY_FONT
        c1.alignment = Alignment(horizontal="center")
        c1.border = BORDER
        c2 = ws.cell(row=r, column=2, value=v)
        c2.font = BODY_FONT
        c2.border = BORDER

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 70

    ws2 = wb.create_sheet("用例明细")
    write_sheet(
        ws2,
        ["用例编号", "模块", "用例标题", "优先级", "前置条件", "测试步骤", "预期结果", "实际结果", "状态", "备注"],
        [[c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], ""] for c in cases],
        [22, 8, 30, 7, 18, 42, 42, 42, 8, 12],
        status_col=9,
    )

    ws3 = wb.create_sheet("缺陷清单")
    write_sheet(
        ws3,
        ["缺陷编号", "缺陷标题", "模块", "严重程度", "优先级", "状态", "关联用例", "复现步骤", "实际结果", "预期结果", "影响分析", "修复建议"],
        [[d["id"], d["title"], d["module"], d["severity"], d["priority"], d["status"],
          d["cases"], d["steps"], d["actual"], d["expected"], d["impact"], d["advice"]] for d in defects],
        [14, 34, 8, 9, 7, 8, 22, 40, 40, 34, 30, 34],
        sev_col=4,
    )

    ws4 = wb.create_sheet("模块统计")
    mod_rows = [[m["module"], m["total"], m["pass"], m["fail"], m["blocked"], m["notrun"], m["exec"],
                 "—" if m["exec"] == 0 else f"{m['rate']:.1f}%"]
                for m in module_rows(cases)]
    mod_rows.append(["合计", s["total"], s["pass"], s["fail"], s["blocked"], s["notrun"], s["executed"],
                     f"{s['pass_rate_exec']:.1f}%"])
    write_sheet(
        ws4,
        ["模块", "用例数", "通过", "失败", "阻塞", "未执行", "已执行", "通过率"],
        mod_rows,
        [12, 10, 8, 8, 8, 10, 10, 10],
    )

    wb.save(path)
    return s


# --------------------------------------------------------------------------
# 报告生成
# --------------------------------------------------------------------------
def build_report(path, meta, cases, defects, summary, sections):
    modules = module_rows(cases)
    sev = severity_counts(defects)
    sev_map = dict(sev)
    mod_count = Counter(d["module"] for d in defects)
    dist = (f"- 按严重程度：严重 {sev_map.get('严重', 0)} 项、一般 {sev_map.get('一般', 0)} 项、"
            f"轻微 {sev_map.get('轻微', 0)} 项。\n"
            f"- 按模块：{'、'.join(f'{k} {v} 项' for k, v in mod_count.items())}。\n"
            f"- 缺陷总数：{len(defects)} 项。")

    header = md_table(["项目", "内容"], [
        ["报告编号", meta["report_id"]],
        ["报告版本", meta.get("version", "V1.0")],
        ["被测系统", meta["system"]],
        ["系统地址", meta["url"]],
        ["测试日期", "2026-11-19"],
        ["测试类型", meta["test_type"]],
        ["测试结论", meta["conclusion"]],
        ["编制人", "【待填写】"],
        ["审核人", "【待填写】"],
    ])

    stat_rows = [
        ["用例总数", summary["total"], "100%"],
        ["已执行", summary["executed"], f"{summary['exec_rate']:.1f}%"],
        ["通过", summary["pass"], f"{summary['pass'] / summary['total'] * 100:.1f}%"],
        ["失败", summary["fail"], f"{summary['fail'] / summary['total'] * 100:.1f}%"],
        ["阻塞", summary["blocked"], f"{summary['blocked'] / summary['total'] * 100:.1f}%"],
        ["未执行", summary["notrun"], f"{summary['notrun'] / summary['total'] * 100:.1f}%"],
    ]
    stat_table = md_table(["指标", "数量", "占比"], stat_rows)

    mod_table = md_table(
        ["模块", "用例数", "通过", "失败", "阻塞", "未执行", "执行率", "执行通过率"],
        [[m["module"], m["total"], m["pass"], m["fail"], m["blocked"], m["notrun"],
          f"{m['exec']} ({m['exec'] / m['total'] * 100:.0f}%)",
          "—" if m["exec"] == 0 else f"{m['rate']:.1f}%"] for m in modules]
        + [["合计", summary["total"], summary["pass"], summary["fail"], summary["blocked"],
            summary["notrun"], f"{summary['executed']} ({summary['exec_rate']:.0f}%)",
            f"{summary['pass_rate_exec']:.1f}%"]]
    )

    sev_table = md_table(
        ["严重程度", "数量", "说明"],
        [[s, n, {"严重": "阻断主流程或造成资金、数据风险",
                 "一般": "功能受限或存在明确安全风险，有替代路径",
                 "轻微": "体验、SEO、可维护性问题"}[s]] for s, n in sev]
        + [["合计", len(defects), ""]]
    )

    app = md_table(
        ["用例编号", "模块", "用例标题", "优先级", "结果"],
        appendix_rows(cases)
    )

    revision_section = ""
    if meta.get("revision"):
        revision_section = f"## 修订记录\n\n{meta['revision']}\n\n---\n\n"

    if meta.get("exit_criteria"):
        exit_section = f"### 7.1 准出标准判定\n\n{meta['exit_criteria']}\n\n"
        h_advice, h_risk = "### 7.2 发布建议", "### 7.3 遗留风险"
    else:
        exit_section = ""
        h_advice, h_risk = "### 7.1 发布建议", "### 7.2 遗留风险"

    content = f"""# {meta['title']}

{header}

---

{revision_section}## 1 测试概述

### 1.1 测试目的

{meta['purpose']}

### 1.2 测试范围

**范围内：** {meta['in_scope']}

**范围外：** {meta['out_scope']}

### 1.3 测试依据

GB/T 25000.51-2016、ISO/IEC 25010、OWASP Top 10:2021、OWASP ASVS 4.0、WCAG 2.1 AA；以及项目方提供的站点功能与部署现状。

---

## 2 被测对象概况

{meta['system_profile']}

### 2.1 部署与证书

{meta['infra']}

### 2.2 测试环境

{meta['env']}

---

## 3 测试策略与方法

{meta['method']}

### 3.1 本轮实际执行方式

{meta['execution_note']}

### 3.2 测试限制

{meta['limits']}

---

## 4 测试执行统计

{stat_table}

**说明：** 通过率按“已执行用例”计算，即 `通过 ÷（通过 + 失败）`，不含阻塞与未执行；执行率按全部用例计算；无已执行用例的模块，执行通过率以“—”表示。

### 4.1 分模块统计

{mod_table}

### 4.2 执行结论摘要

{meta['exec_summary']}

---

## 5 缺陷统计

{sev_table}

### 5.1 缺陷分布

{dist}

> 缺陷模块口径与用例模块一致；严重程度定义：严重＝主流程中断、资金或数据风险；一般＝功能受限或明确安全风险；轻微＝体验、SEO、可维护性问题。

---

## 6 缺陷详情

{defect_sections(defects)}

---

## 7 测试结论

{meta['conclusion_detail']}

{exit_section}{h_advice}

{meta['release_advice']}

{h_risk}

{meta['residual_risk']}

---

## 8 改进建议

{meta['recommendations']}

---

## 附录 A 用例执行索引（{summary['total']} 条）

> 完整步骤、前置条件与实测数据见同目录 Excel 用例库；下表为索引与结果。

{app}

---

## 附录 B 环境与探测记录

{meta['probe']}

---

## 附录 C 未执行与阻塞说明

{meta['notrun_note']}
"""
    path.write_text(content, encoding="utf-8")
    return content


# --------------------------------------------------------------------------
# 商城报告
# --------------------------------------------------------------------------
SHOP_META = dict(
    report_id="RPT-SYD-SHOP-2026-001",
    title="悉尼服务器在线商城软件测试报告",
    system="在线商城（OpenCart）",
    url="https://shop.liu-royse.site/",
    test_type="系统测试（功能、兼容性、性能、安全基线）",
    conclusion="不通过（存在 3 项发布阻断问题，建议整改后复测）",
    purpose="验证商城核心购物链路的功能正确性、边界处理能力、跨境访问性能与基础安全配置，识别上线运营前的阻断问题，为整改与复测提供依据。",
    in_scope="首页与导航、商品分类与详情、搜索、购物车、结算表单校验、多语言与多币种、联系表单、robots 与 sitemap、桌面端兼容性、响应性能、安全响应头与常见配置风险。",
    out_scope="真实支付与退款、真实下单与库存扣减、会员账户全流程、后台全功能、源代码审计、等保测评与渗透测试取证。",
    system_profile="""商城基于 OpenCart 搭建，采用 PHP 服务端渲染，前端使用 Bootstrap 风格组件，支持多语言（en-gb）与多币种（USD、EUR、GBP）。站点包含完整的商品、购物车、结算、会员、订单与后台管理模块。

页面结构由 `index.php?route=...` 路由驱动，商品与分类通过 `product_id`、`path` 参数访问。当前对外展示的仍是 OpenCart 默认演示数据。""",
    infra="""| 项目 | 实测值 |
| --- | --- |
| Web 服务器 | nginx/1.24.0 (Ubuntu) |
| 应用框架 | OpenCart（PHP） |
| 协议 | HTTPS，TLS 1.3，TLS_AES_256_GCM_SHA384 |
| 证书 | Let's Encrypt，CN=shop.liu-royse.site，有效期 2026-11-16 至 2027-02-14 |
| HTTP 版本 | HTTP/1.1（ALPN 未协商 h2） |
| 会话 Cookie | OCSESSID：Secure、HttpOnly、SameSite=Strict |
| 安全响应头 | X-Frame-Options、X-Content-Type-Options、Referrer-Policy；缺少 HSTS 与 CSP |
| 压缩 | HTML 启用 gzip |""",
    env="""| 项目 | 配置 |
| --- | --- |
| 测试终端 | Windows 11 |
| 浏览器 | Chromium 152.0.7977.167（OpenCode 内置浏览器） |
| 视口 | 1000 × 1000 |
| 网络 | 中国境内办公网络直连悉尼节点，未使用代理或 CDN |
| 性能工具 | Python urllib、curl、并发线程池 |
| 安全工具 | curl、浏览器开发者工具、响应头分析 |
| 可访问性 | Lighthouse（Chromium 内置） |""",
    method="""采用风险驱动策略，优先覆盖资金相关链路与可被外部利用的配置问题：

1. **功能验证**：以真实用户路径执行浏览、搜索、加购、改数量、结算表单校验，配合等价类与边界值覆盖负数、0、超大值、非数字。
2. **负向与安全验证**：对搜索、登录、找回密码、商品 ID 注入探测，检查响应头、Cookie 属性、CORS、后台与敏感路径。
3. **性能基线**：单请求 5 次取中位数，并以 5、10、30 并发测量吞吐与 P95。
4. **兼容与可访问性**：当前浏览器实测 + Lighthouse 自动审计；其余浏览器与真机列为未执行。""",
    execution_note="""本轮为**生产环境只读与负向验证**：未注册账号、未提交订单、未发起真实支付、未发送邮件、未上传文件。所有写操作仅作用于当前浏览器会话（购物车），测试后已清空。因此账户、订单、支付类用例大量处于阻塞或未执行状态，相关问题需在测试环境补齐。""",
    limits="""1. 项目方未提供独立测试环境、测试账号与支付沙箱，账户与交易链路无法端到端验证。
2. 两站点同机部署，压测控制在 30 并发以内，未执行稳定性长跑。
3. 兼容性仅覆盖 Chromium 桌面端，未覆盖 Safari、Firefox、iOS、Android 与微信。
4. 安全测试为非侵入式基线检查，不等同于渗透测试。""",
    exec_summary="""已完成 68 条用例，通过 54 条，失败 14 条，执行通过率 79.4%。核心浏览、搜索、加购、金额计算、表单校验与登录限流表现正常；问题集中在购物车数量边界、全站 404 处理、演示数据与安全响应头配置。""",
    conclusion_detail="""**测试结论：不通过。**

商城的基础浏览与购物车交互可用，价格与税费计算正确，登录具备失败锁定，Cookie 关键属性配置良好，搜索对 SQL 注入与 XSS 具备基本防护。但存在三项必须在正式运营前解决的问题：

1. **交易数据可被构造**：数量缺少服务端校验，实测可生成 1,000,000 件、总额 602,000,002 USD 的购物车，且负数被接受。
2. **全站 404 失效**：任意不存在的 URL 返回 200 并渲染首页，sitemap.xml 同样返回首页，SEO 与安全扫描均受影响。
3. **演示数据未清理**：站点名称、分类、商品、品牌、联系电话仍为 OpenCart 默认值。

在上述问题修复前，不建议对外正式推广或投放广告。""",
    release_advice="""建议按以下顺序整改并复测：

- **第一优先级（阻断）**：SHOP-D-001、SHOP-D-002、SHOP-D-003。
- **第二优先级（上线前）**：SHOP-D-004 至 SHOP-D-009，重点是 HSTS、CSP、后台访问控制、账号枚举与日志目录。
- **第三优先级（迭代）**：其余体验与 SEO 问题。

复测范围：购物车数量与库存边界、404 与 sitemap、站点信息初始化、安全响应头、后台与日志访问控制。复测通过后再执行账户与订单全链路验收。""",
    residual_risk="""- 未验证真实支付回调验签、重复回调与退款，存在未知资金风险。
- 未验证订单越权、库存并发扣减与重复下单。
- 未验证移动端与 Safari 的兼容性，语音与支付在 iOS 上的表现未知。
- 性能数据受跨境链路影响，30 并发以上容量未知。""",
    recommendations="""1. **数量与库存**：服务端统一校验整数、范围、库存与限购；下单时再次校验并加行锁，避免并发超卖。
2. **路由与状态码**：统一 404 处理，禁止 catch-all 返回 200；生成真实 sitemap 并配置 canonical。
3. **数据初始化**：建立上线检查单，清理演示分类、商品、品牌、评价与默认文案，替换 Logo、电话、地址与政策页面。
4. **安全基线**：启用 HSTS 与 CSP（先 Report-Only）、收敛 CORS、限制 /admin 来源、屏蔽 storage 日志目录、统一找回密码提示。
5. **性能**：启用 HTTP/2、静态资源长缓存与 brotli；接入 CDN 改善跨境首屏。
6. **可访问性**：为图标按钮补充可访问名，调整对比度与触控目标尺寸。""",
    probe="""**探测时间：** 2026-11-19 09:53–10:30（UTC+8）
**探测方式：** GET/HEAD 请求、DNS 与 TLS 握手、响应头读取、浏览器交互；未登录后台、未提交订单、未发送邮件。

| 项目 | 结果 |
| --- | --- |
| 首页 HTTP 状态 | 200 |
| 首页 HTML 大小 | 33,452 B（gzip） |
| 首页 5 次中位数 | 807 ms |
| 分类页中位数 | 855 ms |
| 详情页中位数 | 825 ms |
| 5 并发 P95 | 1,248 ms |
| 10 并发 P95 | 1,404 ms |
| 30 并发 P95 | 2,240 ms，错误率 0 |
| 不存在页面 | HTTP 200，渲染首页 |
| /sitemap.xml | HTTP 200，返回 HTML 首页 |
| /admin/ | HTTP 200，后台登录页 |
| /system/storage/logs/error.log | HTTP 200，0 字节 |
| HSTS / CSP | 均缺失 |
| Lighthouse | 可访问性 0.79、最佳实践 1.00、SEO 0.83 |""",
    notrun_note="""未执行与阻塞共 52 条，主要原因：

- **无测试账号（阻塞）**：登录后会话、地址簿、订单列表、订单越权、取消订单、退换货等。
- **无支付沙箱且不生成真实订单（阻塞）**：支付跳转、成功/失败回调、金额篡改、重放、退款。
- **无独立测试环境**：2 小时稳定性、并发库存扣减。
- **无多端设备**：Edge、Firefox、Safari、iOS、Android、微信。
- **本轮未覆盖**：排序、分页、有效优惠券、下架商品、超长搜索等。

建议项目方提供测试环境、测试账号、支付沙箱与至少一台 iOS/Android 真机后，补测上述用例并更新本报告。""",
)

# --------------------------------------------------------------------------
# 语音社区报告
# --------------------------------------------------------------------------
VOICE_META = dict(
    report_id="RPT-SYD-VOICE-2026-001",
    version="V1.1",
    title="悉尼服务器语音社区软件测试报告",
    revision="""| 版本 | 日期 | 修订说明 |
| --- | --- | --- |
| V1.0 | 2026-11-19 | 初版发布 |
| V1.1 | 2026-12-14 | 新增 7.1 准出标准判定（引用《软件测试项目书》10.3）；补充 3.1 测试证据记录方式说明；缺陷模块口径与用例模块对齐（VOICE-D-003 改为准入、VOICE-D-012 改为界面）；无已执行用例的模块其执行通过率改以“—”显示，用例库模块统计表同步并增加合计行；商城对比补充报告编号引用 |""",
    exit_criteria="""依据《悉尼服务器软件测试项目书》10.3 准出标准逐项判定：

| 维度 | 标准 | 本轮实际 | 判定 |
| --- | --- | --- | --- |
| 用例执行 | 执行率 100%，P0/P1 用例通过率 100% | 执行率 30.0%（36/120）；P1 用例 43 条中仅执行 16 条（通过 12、失败 4） | 不满足 |
| 整体通过率 | ≥ 95%（不含延期项） | 执行通过率 69.4%（25/36） | 不满足 |
| 缺陷收敛 | 无致命、严重级未关闭缺陷；一般级遗留 ≤ 5 个且有明确计划 | 严重级未关闭 1 项（VOICE-D-001）；一般级 5 项均待修复，整改计划待项目方确认 | 不满足 |
| 性能 | 设计并发内全部指标达标，稳定性测试无内存泄漏 | 仅完成 5/10 并发基线；30 并发与 2 小时稳定性未执行 | 不满足 |
| 安全 | 无高危、严重漏洞；中危漏洞有整改方案与时限 | 基线检查未发现高危项，登录限流缺失（VOICE-D-002）已有修复建议；WebSocket 鉴权与跨空间越权未验证 | 部分满足 |
| 兼容性 | 矩阵内组合全部通过，无阻断级问题 | 仅覆盖 Chromium 桌面端，其余 5 类浏览器/设备未执行 | 不满足 |
| 回归 | 冒烟集 100% 通过，核心集 ≥ 98% | 未完成全量执行，未开展回归 | 不满足 |
| 文档 | 测试报告、缺陷清单、上线检查单齐全并签署 | 报告与缺陷清单齐备；上线检查单缺失，报告编制/审核未签署 | 不满足 |

按项目书“未满足上述任一条时，测试负责人有权出具‘有条件通过’或‘不通过’结论”的约定，本轮判定为**暂不具备准出条件（受限）**。必须整改项见 7.2 发布建议，解除阻塞所需条件见附录 C。""",
    system="回声 Echo Room 语音社区",
    url="https://voice.liu-royse.site/",
    test_type="系统测试（功能、兼容性、性能、安全基线）",
    conclusion="暂不具备准出条件（受限）：缺少有效邀请码，核心语音未验证；邀请码错误提示为阻断问题",
    purpose="验证语音社区的登录与邀请码准入、页面交互、接口鉴权、静态资源性能与安全配置，识别新用户注册链路的阻断问题，并评估后续完整测试所需条件。",
    in_scope="落地页与登录表单、邀请码注册入口、错误提示、接口鉴权、静态资源性能、CSP/HSTS 等安全响应头、桌面端显示、SEO 基础项。",
    out_scope="登录后的频道管理、文字消息、实时语音、弱网与多端通话、服务端容量、源代码审计与渗透测试取证。",
    system_profile="""语音社区为单页应用（SPA），前端由 `app.js`（约 248KB）与 `style.css` 驱动，通过 `/api/*` 提供 JSON 接口，并通过 `/ws` 建立 WebSocket 长连接。页面包含登录、邀请码注册、空间首页、文字频道、语音频道与成员列表等模块。

从资源与接口特征判断，实时语音基于浏览器 WebRTC，前端内置 SIP over WebSocket 相关实现；服务端表现为 Node.js/Express（由 404 默认页推断）。确切架构需项目方确认。""",
    infra="""| 项目 | 实测值 |
| --- | --- |
| Web 服务器 | nginx/1.24.0 (Ubuntu) 反向代理 |
| 应用服务 | Node.js/Express（推断） |
| 协议 | HTTPS，TLS 1.3，TLS_AES_256_GCM_SHA384 |
| 证书 | Let's Encrypt，CN=voice.liu-royse.site，有效期 2026-11-17 至 2027-02-15 |
| HTTP 版本 | HTTP/1.1（ALPN 未协商 h2） |
| 安全响应头 | HSTS、CSP、X-Content-Type-Options、Referrer-Policy、Permissions-Policy |
| 域名 | voice 正常；www.voice 无 DNS 解析 |
| 静态资源 | app.js 未压缩且 max-age=0；style.css 未压缩且 max-age=0 |""",
    env="""| 项目 | 配置 |
| --- | --- |
| 测试终端 | Windows 11 |
| 浏览器 | Chromium 152.0.7977.167（OpenCode 内置浏览器） |
| 视口 | 1000 × 1000 |
| 网络 | 中国境内办公网络直连悉尼节点 |
| 性能工具 | Python urllib、curl、并发线程池 |
| 安全工具 | curl、浏览器开发者工具、响应头与接口分析 |
| 可访问性 | Lighthouse |""",
    method="""采用“准入优先 + 接口鉴权 + 基线与性能”的策略：

1. **准入链路**：验证登录表单约束、错误凭据提示、邀请码入口切换、无效邀请码的前端反馈与后端响应。
2. **接口鉴权**：未登录直接请求 bootstrap 与消息接口，验证是否返回 401 且不泄露数据。
3. **安全基线**：检查 CSP、HSTS、Permissions-Policy、CORS、敏感文件与错误页。
4. **性能基线**：测量首页与静态资源加载，执行 5/10 并发。
5. **可访问性与 SEO**：Lighthouse 自动审计 + 源码检查。""",
    execution_note="""本轮为**未登录状态下的只读与负向验证**：未持有有效邀请码，未创建账号，未加入语音频道。因此频道、消息与语音类用例按“未执行/阻塞”记录，未做任何推测性判定。

已执行的 36 条用例集中在准入、接口鉴权、安全配置、静态性能与页面显示。证据记录方式：各用例的关键实测数据（响应码、响应体摘要、耗时、响应头）逐条载于 Excel 用例库“实际结果”列，环境级与接口级探测汇总载于本报告附录 B；原始请求响应报文与页面截图未随报告单独归档，需要复核时按用例步骤与附录 B 探测方式重放。""",
    limits="""1. 无有效邀请码与测试账号，无法进入空间，核心业务（频道、消息、语音）未验证。
2. 无第二台客户端与可控弱网环境，实时通话质量与并发未验证。
3. 未做协议级 WebSocket 鉴权测试与跨空间越权测试。
4. 安全测试为非侵入式基线检查，不等同于渗透测试。""",
    exec_summary="""已完成 36 条用例，通过 25 条，失败 11 条，执行通过率 69.4%。准入表单、接口鉴权、CORS、CSP、HSTS 与权限策略表现良好；问题集中在邀请码错误无提示、登录无失败限流、404 泄露框架、静态资源未压缩未缓存与 SEO 基础项缺失。""",
    conclusion_detail="""**测试结论：暂不具备准出条件（受限）。**

在可验证的范围内，站点的安全基线明显优于同批次测试的商城项目（RPT-SYD-SHOP-2026-001，见 01_商城《商城软件测试报告》）：CSP、HSTS、Permissions-Policy 均已配置，未登录接口统一返回 401，敏感文件探测均返回 404，CORS 未放开。页面结构与中文文案完整，登录错误提示不泄露账号存在性。

但存在一项阻断问题：**无效邀请码提交后前端没有任何提示**。后端已正确返回 `403 {"error":"邀请码不正确"}`，前端未展示，用户会停留在注册页且不知道失败原因。

由于缺少有效邀请码，频道、文字消息与实时语音均未验证，本报告不能作为核心业务通过的依据。""",
    release_advice="""1. **立即修复**：VOICE-D-001（邀请码错误提示），修复后 1 小时内可复测。
2. **上线前修复**：VOICE-D-002（登录限流）、VOICE-D-003（www 解析）、VOICE-D-004（404 页面）、VOICE-D-005/006（静态资源压缩与缓存）。
3. **迭代优化**：SEO、对比度、robots.txt、错误信息统一。

在提供有效邀请码与测试账号后，应补测频道、消息、语音与弱网场景，再出具最终准出结论。""",
    residual_risk="""- 核心实时语音完全未验证，无法判断连接成功率、延迟、丢包与多人并发表现。
- 未验证 WebSocket 鉴权与跨空间越权，存在未授权加入房间的可能。
- 未验证会话 Cookie 属性与 CSRF 防护，若使用 Cookie 鉴权需重点复核。
- 单房间人数上限与服务器容量未知。""",
    recommendations="""1. **错误处理**：统一前端错误展示组件，读取后端 `error` 字段；对网络异常、401、403、429、500 分别给出可操作提示。
2. **准入安全**：登录与邀请码校验增加 IP + 账号维度的滑动窗口限流与审计日志；邀请码使用一次性、带有效期的随机值。
3. **性能**：启用 brotli/gzip，构建产物加 hash 并设置长缓存；将 app.js 拆包或按需加载。
4. **可观测性**：增加统一 404 与全局错误处理，关闭框架特征头，区分预期 401 与真实错误。
5. **SEO 与可访问性**：补充 meta description、robots.txt、Open Graph；修正对比度。
6. **域名**：为 www 增加解析并 301 到主域名。""",
    probe="""**探测时间：** 2026-11-19 09:53–10:30（UTC+8）
**探测方式：** GET/POST 请求、DNS 与 TLS 握手、响应头读取、浏览器交互；未创建账号、未加入语音、未发送消息。

| 项目 | 结果 |
| --- | --- |
| 首页 HTTP 状态 | 200 |
| 首页 HTML 大小 | 7,078 B（gzip） |
| 首页 5 次中位数 | 759 ms |
| app.js | 247,723 B，未压缩，中位数 1,896 ms |
| style.css | 13,834 B，未压缩，中位数 823 ms |
| 5 并发 P95 | 856 ms |
| 10 并发 P95 | 852 ms，吞吐 12.3 rps |
| /api/bootstrap 未登录 | 401，{"error":"请先登录"} |
| /api/channels/1/messages 未登录 | 401 |
| /no-such-page | 404，Express 默认页 Cannot GET |
| /.env、/.git/HEAD、/app.js.map | 均 404 |
| www.voice 域名 | DNS 解析失败 |
| Lighthouse | 可访问性 0.94、最佳实践 1.00、SEO 0.75 |""",
    notrun_note="""未执行与阻塞共 84 条，主要原因：

- **无有效邀请码（阻塞）**：注册成功、登录后空间、频道创建与切换、成员列表等。
- **无测试账号（阻塞）**：文字消息收发、历史分页、XSS、消息同步、语音加入/退出/静音、多人通话。
- **无第二客户端与弱网环境**：双人/多人通话质量、丢包与延迟、断线重连、移动端切后台。
- **无移动端真机**：iOS、Android、微信。
- **无独立测试环境**：2 小时稳定性与 30 并发。

建议项目方提供：1 个有效邀请码、2 个测试账号、1 台 iOS 与 1 台 Android 设备、可用的 TURN/信令环境说明，以及测试环境访问权限。""",
)


def main():
    s_shop = build_excel(
        OUT_SHOP / "商城测试用例库.xlsx",
        "悉尼服务器在线商城测试用例库",
        "OpenCart 商城 · 120 条用例 · 2026-11-19",
        cases_shop.CASES, SHOP_DEFECTS,
        {"被测系统": "在线商城", "站点地址": "https://shop.liu-royse.site/", "测试日期": "2026-11-19"},
    )
    s_voice = build_excel(
        OUT_VOICE / "语音社区测试用例库.xlsx",
        "悉尼服务器语音社区测试用例库",
        "Echo Room · 120 条用例 · 2026-11-19",
        cases_voice.CASES, VOICE_DEFECTS,
        {"被测系统": "回声 Echo Room", "站点地址": "https://voice.liu-royse.site/", "测试日期": "2026-11-19"},
    )

    build_report(OUT_SHOP / "商城软件测试报告.md", SHOP_META, cases_shop.CASES, SHOP_DEFECTS, s_shop, None)
    build_report(OUT_VOICE / "语音社区软件测试报告.md", VOICE_META, cases_voice.CASES, VOICE_DEFECTS, s_voice, None)

    print("shop", s_shop)
    print("voice", s_voice)


if __name__ == "__main__":
    main()
