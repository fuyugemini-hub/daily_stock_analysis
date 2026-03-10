#!/usr/bin/env python3
"""
截图分析页面并发送到飞书
用法: python scripts/send_screenshot_to_feishu.py [--url URL] [--output FILE]
"""

import argparse
import os
import subprocess
import sys
import requests
from pathlib import Path

# 默认配置
DEFAULT_URL = "http://127.0.0.1:8002/"
DEFAULT_OUTPUT = "stock_analysis_screenshot.png"
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080

# 飞书配置 (从 .env 读取或使用默认值)
def load_env():
    """从 .env 文件加载配置"""
    env_path = Path(__file__).parent.parent / ".env"
    config = {}
    if env_path.exists():
        with open(env_path, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    config[key.strip()] = value.strip()
    return config


def take_screenshot(url: str, output: str, width: int = DEFAULT_WIDTH, height: int = DEFAULT_HEIGHT) -> bool:
    """使用 playwright 截图"""
    print(f"正在截图: {url}")

    # 使用 playwright CLI 截图
    script = f"""
const {{ chromium }} = require('playwright');
(async () => {{
    const browser = await chromium.launch();
    const page = await browser.newPage();
    await page.setViewportSize({{ width: {width}, height: {height} }});
    await page.goto('{url}');
    await page.waitForTimeout(2000);  // 等待数据加载
    await page.screenshot({{ path: '{output}', fullPage: true }});
    await browser.close();
    console.log('截图完成');
}})();
"""

    # 尝试使用 node 运行 playwright
    try:
        result = subprocess.run(
            ["node", "-e", script],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            print("截图成功")
            return True
        else:
            print(f"playwright 截图失败: {result.stderr}")
    except Exception as e:
        print(f"playwright 方式失败: {e}")

    # 备用方案: 使用 playwright python
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.set_viewport_size({"width": width, "height": height})
            page.goto(url)
            page.wait_for_timeout(2000)
            page.screenshot(path=output, full_page=True)
            browser.close()
            print("截图成功 (python playwright)")
            return True
    except ImportError:
        print("playwright 未安装，请运行: pip install playwright && playwright install chromium")
    except Exception as e:
        print(f"python playwright 失败: {e}")

    return False


def send_to_feishu(image_path: str, config: dict, title: str = "股票分析报告") -> bool:
    """上传图片并发送到飞书"""
    app_id = config.get("FEISHU_APP_ID")
    app_secret = config.get("FEISHU_APP_SECRET")
    webhook_url = config.get("FEISHU_WEBHOOK_URL")

    if not all([app_id, app_secret, webhook_url]):
        print("错误: 缺少飞书配置 (FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_WEBHOOK_URL)")
        return False

    # 1. 获取 tenant_access_token
    print("获取飞书 token...")
    token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    token_resp = requests.post(token_url, json={
        "app_id": app_id,
        "app_secret": app_secret
    })
    token_data = token_resp.json()
    if token_data.get("code") != 0:
        print(f"获取 token 失败: {token_data}")
        return False

    tenant_access_token = token_data["tenant_access_token"]
    print("Token 获取成功")

    # 2. 上传图片
    print(f"上传图片: {image_path}")
    upload_url = "https://open.feishu.cn/open-apis/im/v1/images"
    headers = {"Authorization": f"Bearer {tenant_access_token}"}

    with open(image_path, "rb") as f:
        files = {"image": ("screenshot.png", f, "image/png")}
        data = {"image_type": "message"}
        upload_resp = requests.post(upload_url, headers=headers, files=files, data=data)

    upload_data = upload_resp.json()
    if upload_data.get("code") != 0:
        print(f"上传图片失败: {upload_data}")
        return False

    image_key = upload_data["data"]["image_key"]
    print(f"上传成功, image_key: {image_key}")

    # 3. 通过 webhook 发送富文本消息
    print("发送到飞书...")
    webhook_payload = {
        "msg_type": "post",
        "content": {
            "post": {
                "zh_cn": {
                    "title": title,
                    "content": [
                        [{"tag": "text", "text": "分析完成，请查看截图："}],
                        [{"tag": "img", "image_key": image_key}]
                    ]
                }
            }
        }
    }
    webhook_resp = requests.post(webhook_url, json=webhook_payload)
    result = webhook_resp.json()

    if result.get("code") == 0 or result.get("StatusCode") == 0:
        print("发送成功!")
        return True
    else:
        print(f"发送失败: {result}")
        return False


def main():
    parser = argparse.ArgumentParser(description="截图分析页面并发送到飞书")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"截图URL (默认: {DEFAULT_URL})")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help=f"截图文件名 (默认: {DEFAULT_OUTPUT})")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help=f"浏览器宽度 (默认: {DEFAULT_WIDTH})")
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT, help=f"浏览器高度 (默认: {DEFAULT_HEIGHT})")
    parser.add_argument("--title", default="股票分析报告", help="飞书消息标题")
    parser.add_argument("--skip-screenshot", action="store_true", help="跳过截图，直接发送已有图片")
    parser.add_argument("--image", help="直接发送指定图片文件")
    args = parser.parse_args()

    # 加载配置
    config = load_env()

    # 确定图片路径
    if args.image:
        image_path = args.image
    else:
        image_path = args.output

        # 截图
        if not args.skip_screenshot:
            if not take_screenshot(args.url, image_path, args.width, args.height):
                print("截图失败，尝试发送已有图片...")

    # 检查图片是否存在
    if not os.path.exists(image_path):
        print(f"错误: 图片文件不存在: {image_path}")
        sys.exit(1)

    # 发送到飞书
    if send_to_feishu(image_path, config, args.title):
        print("完成!")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
