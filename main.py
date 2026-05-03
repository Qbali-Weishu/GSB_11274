#!/usr/bin/env python3
"""
服务器监控周报自动化工具
用于收集服务器监控数据并生成周报发送到汇报接口
"""

import argparse
import os
import sys
from datetime import datetime
from typing import Optional

from config.settings import Settings
from config.api_config import APIConfig
from ssh_client import SSHClient
from data_collector import DataCollector
from report_generator import ReportGenerator
from api_client import APIClient


def load_api_config(settings: Settings) -> APIConfig:
    if os.path.exists(settings.api_config_path):
        return APIConfig.load_from_file(settings.api_config_path)
    else:
        api_host = os.getenv("API_HOST", "http://127.0.0.1:5000")
        api_endpoint = os.getenv("API_ENDPOINT", "/api/report")
        api_token = os.getenv("API_TOKEN", None)
        api_timeout = int(os.getenv("API_TIMEOUT", 30))

        return APIConfig(
            host=api_host,
            endpoint=api_endpoint,
            timeout=api_timeout,
            token=api_token,
            headers={
                "Content-Type": "application/json",
                "X-Client": "ServerMonitor",
            },
        )


def collect_server_data(settings: Settings) -> dict:
    print(f"[*] 正在连接服务器: {settings.server.host}")

    with SSHClient(settings.server) as ssh:
        print(f"[+] SSH连接成功: {settings.server.username}@{settings.server.host}")

        print("[*] 正在收集服务器数据...")
        collector = DataCollector(ssh)
        metrics = collector.collect_all()
        print("[+] 数据收集完成")

        print("[*] 正在生成报告...")
        generator = ReportGenerator(metrics, settings.server.host)
        markdown_report = generator.generate_markdown()
        report_data = generator.to_dict()
        print("[+] 报告生成完成")

        return report_data


def save_report_locally(report_data: dict, output_dir: str = "output") -> str:
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    server_host = report_data.get("server_host", "unknown")

    md_filename = f"weekly_report_{server_host}_{timestamp}.md"
    md_filepath = os.path.join(output_dir, md_filename)

    with open(md_filepath, "w", encoding="utf-8") as f:
        f.write(report_data["markdown_report"])

    json_filename = f"weekly_report_{server_host}_{timestamp}.json"
    json_filepath = os.path.join(output_dir, json_filename)

    with open(json_filepath, "w", encoding="utf-8") as f:
        import json
        json.dump(report_data, f, indent=2, ensure_ascii=False)

    print(f"[+] 报告已保存到本地:")
    print(f"    - Markdown: {md_filepath}")
    print(f"    - JSON: {json_filepath}")

    return md_filepath


def send_to_api(report_data: dict, api_config: APIConfig) -> dict:
    print(f"[*] 正在发送报告到API: {api_config.full_url}")

    client = APIClient(api_config)

    try:
        response = client.send_report(report_data)
        print(f"[+] 报告发送成功!")
        print(f"    - 报告ID: {response.get('report_id')}")
        print(f"    - 接收时间: {response.get('received_at')}")
        return response
    except Exception as e:
        print(f"[-] 报告发送失败: {e}")
        raise


def main():
    parser = argparse.ArgumentParser(
        description="服务器监控周报自动化工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                    # 完整流程: 收集 -> 生成报告 -> 发送API
  %(prog)s --no-api           # 只收集数据并生成本地报告，不发送API
  %(prog)s --local-only       # 同上，只生成本地报告
  %(prog)s --output ./reports # 指定输出目录
        """,
    )

    parser.add_argument(
        "--no-api",
        action="store_true",
        help="不发送到API，只生成本地报告",
    )

    parser.add_argument(
        "--local-only",
        action="store_true",
        help="只生成本地报告，不发送API (同--no-api)",
    )

    parser.add_argument(
        "--output",
        "-o",
        default="output",
        help="报告输出目录 (默认: output)",
    )

    parser.add_argument(
        "--env",
        default=".env",
        help="环境变量文件路径 (默认: .env)",
    )

    parser.add_argument(
        "--api-config",
        default=None,
        help="API配置文件路径 (默认: config/api_config.json)",
    )

    args = parser.parse_args()

    print("=" * 60)
    print("服务器监控周报自动化工具")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    try:
        print("[*] 正在加载配置...")
        settings = Settings.load_from_env(args.env)
        if args.api_config:
            settings.api_config_path = args.api_config

        api_config = load_api_config(settings)
        print(f"[+] 配置加载完成")
        print(f"    - 服务器: {settings.server.host}")
        print(f"    - API地址: {api_config.full_url}")
        print()

        report_data = collect_server_data(settings)
        print()

        print("[*] 正在保存本地报告...")
        md_path = save_report_locally(report_data, args.output)
        print()

        if not args.no_api and not args.local_only:
            try:
                send_to_api(report_data, api_config)
            except Exception as e:
                print(f"[-] API发送失败，但本地报告已生成: {md_path}")
                print(f"    可以使用 --no-api 参数跳过API发送")
        else:
            print("[*] 跳过API发送 (--no-api 或 --local-only 参数已启用)")

        print()
        print("=" * 60)
        print("[+] 任务完成!")
        print("=" * 60)

        return 0

    except Exception as e:
        print()
        print("=" * 60)
        print(f"[-] 执行失败: {e}")
        print("=" * 60)
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
