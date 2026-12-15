# -*- coding: utf-8 -*-
"""
Lighthouse CI 基线（可读为 CI 步骤）

目标（项目书 §10.4）：可访问性 ≥ 0.9、SEO ≥ 0.9、性能 ≥ 0.8
当前基线（报告）：语音可访问性 0.94 / SEO 0.75；商城可访问性 0.79 / SEO 0.83

用法：
    python lighthouse_ci.py --url https://voice.liu-royse.site/
    python lighthouse_ci.py --url https://shop.liu-royse.site/

依赖：
    npm install -g lighthouse
"""
import subprocess
import sys
import json

targets = {
    "voice": {
        "url": "https://voice.liu-royse.site/",
        "thresholds": {"accessibility": 0.9, "seo": 0.9, "performance": 0.8},
    },
    "shop": {
        "url": "https://shop.liu-royse.site/",
        "thresholds": {"accessibility": 0.9, "seo": 0.9, "performance": 0.8},
    },
}


def run_lighthouse(url, name):
    try:
        result = subprocess.run(
            ["lighthouse", url, "--output=json", "--chrome-flags=--headless"],
            capture_output=True, text=True, timeout=180,
        )
        if result.returncode != 0:
            print(f"[{name}] Lighthouse 执行失败: {result.stderr[-200:]}")
            return None
        return json.loads(result.stdout)
    except FileNotFoundError:
        print("[!] 未找到 lighthouse，请先 `npm install -g lighthouse`")
        return None


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", choices=list(targets), default="voice")
    args = parser.parse_args()

    target = targets[args.url]
    data = run_lighthouse(target["url"], args.url)
    if not data:
        sys.exit(2)

    lhr = data.get("lighthouseResult", {})
    scores = {
        k: lhr.get("categories", {}).get(k, {}).get("score", 0)
        for k in target["thresholds"]
    }
    print(f"[{args.url}] {target['url']}")
    for k, v in scores.items():
        ok = "✓" if v >= target["thresholds"][k] else "✗"
        print(f"  {ok} {k}: {v} (目标 {target['thresholds'][k]})")

    failed = any(v < target["thresholds"][k] for k, v in scores.items())
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
