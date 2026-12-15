#!/usr/bin/env bash
# 并发压力脚本（k6）
# 用法: ./k6_load.sh <voice|shop> <concurrency(default 10)>
# 依赖: k6 (https://k6.io/docs/getting-started/installation)
# 目标（项目书 §10.4）：P95 ≤ 2s（简单查询），30 并发错误率 < 1%

set -e

SITE="${1:-voice}"
CONC="${2:-10}"

case "$SITE" in
  voice) URL="https://voice.liu-royse.site/" ;;
  shop)  URL="https://shop.liu-royse.site/" ;;
  *) echo "用法: $0 <voice|shop> [concurrency]" >&2; exit 1 ;;
esac

cat > /tmp/k6_scenario.js <<EOF
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    load: {
      executor: "constant-vus",
      vus: $CONC,
      duration: "2m",
      gracefulRampDown: "10s",
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<2000"],
    http_req_failed: ["rate<0.01"],
  },
};

export default function () {
  const res = http.get("$URL");
  check(res, {
    "status 200": (r) => r.status === 200,
  });
  sleep(1);
}
EOF

k6 run /tmp/k6_scenario.js
