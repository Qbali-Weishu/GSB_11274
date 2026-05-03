from datetime import datetime
from typing import List, Dict, Any
from dataclasses import asdict
from data_collector import ServerMetrics, DiskUsage, NetworkData


def format_bytes(bytes_val: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if bytes_val < 1024.0:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024.0
    return f"{bytes_val:.2f} PB"


def format_percent(part: int, total: int) -> str:
    if total == 0:
        return "0.00%"
    return f"{(part / total) * 100:.2f}%"


class ReportGenerator:
    def __init__(self, metrics: ServerMetrics, server_host: str):
        self.metrics = metrics
        self.server_host = server_host
        self.report_time = datetime.now()

    def generate_markdown(self) -> str:
        lines = []

        lines.append(f"# 服务器周报 - {self.metrics.hostname}")
        lines.append("")
        lines.append(f"**服务器地址**: {self.server_host}")
        lines.append(f"**报告时间**: {self.report_time.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        lines.append("---")
        lines.append("")

        lines.append("## 1. 系统基本信息")
        lines.append("")
        lines.append("| 项目 | 内容 |")
        lines.append("|------|------|")
        lines.append(f"| 主机名 | {self.metrics.hostname} |")
        lines.append(f"| 运行时间 | {self.metrics.uptime.up_time} |")
        lines.append(f"| 当前登录用户数 | {self.metrics.uptime.users} |")
        lines.append("")
        lines.append("### 系统负载")
        lines.append("")
        lines.append("| 时间范围 | 负载值 |")
        lines.append("|----------|--------|")
        lines.append(f"| 1分钟 | {self.metrics.uptime.load_1m} |")
        lines.append(f"| 5分钟 | {self.metrics.uptime.load_5m} |")
        lines.append(f"| 15分钟 | {self.metrics.uptime.load_15m} |")
        lines.append("")

        lines.append("---")
        lines.append("")

        lines.append("## 2. 内存使用情况")
        lines.append("")
        lines.append("| 项目 | 数值 | 使用率 |")
        lines.append("|------|------|--------|")
        lines.append(f"| 总内存 | {format_bytes(self.metrics.memory.total)} | - |")
        lines.append(f"| 已使用 | {format_bytes(self.metrics.memory.used)} | {format_percent(self.metrics.memory.used, self.metrics.memory.total)} |")
        lines.append(f"| 可用 | {format_bytes(self.metrics.memory.free)} | - |")
        lines.append(f"| 缓冲区 | {format_bytes(self.metrics.memory.buffers)} | - |")
        lines.append(f"| 缓存 | {format_bytes(self.metrics.memory.cached)} | - |")
        lines.append("")

        lines.append("### Swap 内存")
        lines.append("")
        lines.append("| 项目 | 数值 | 使用率 |")
        lines.append("|------|------|--------|")
        lines.append(f"| 总Swap | {format_bytes(self.metrics.memory.swap_total)} | - |")
        lines.append(f"| 已使用 | {format_bytes(self.metrics.memory.swap_used)} | {format_percent(self.metrics.memory.swap_used, self.metrics.memory.swap_total) if self.metrics.memory.swap_total > 0 else '0.00%'} |")
        lines.append(f"| 可用 | {format_bytes(self.metrics.memory.swap_free)} | - |")
        lines.append("")

        lines.append("---")
        lines.append("")

        lines.append("## 3. 磁盘使用情况")
        lines.append("")
        lines.append("| 文件系统 | 总大小 | 已使用 | 可用 | 使用率 | 挂载点 |")
        lines.append("|----------|--------|--------|------|--------|--------|")
        for fs in self.metrics.disk.filesystems:
            lines.append(f"| {fs.filesystem} | {format_bytes(fs.size)} | {format_bytes(fs.used)} | {format_bytes(fs.available)} | {fs.used_percent} | {fs.mount_point} |")
        lines.append("")

        lines.append("---")
        lines.append("")

        if self.metrics.cpu:
            lines.append("## 4. CPU 使用情况")
            lines.append("")
            lines.append("| 类型 | 使用率 |")
            lines.append("|------|--------|")
            lines.append(f"| 用户态 | {self.metrics.cpu.user}% |")
            lines.append(f"| 系统态 | {self.metrics.cpu.system}% |")
            lines.append(f"| IO 等待 | {self.metrics.cpu.iowait}% |")
            lines.append(f"| 空闲 | {self.metrics.cpu.idle}% |")
            lines.append("")
            lines.append("---")
            lines.append("")

        if self.metrics.network:
            lines.append("## 5. 网络统计")
            lines.append("")
            lines.append("| 接口 | 接收字节 | 接收数据包 | 发送字节 | 发送数据包 |")
            lines.append("|------|----------|------------|----------|------------|")
            for net in self.metrics.network:
                lines.append(f"| {net.interface} | {format_bytes(net.rx_bytes)} | {net.rx_packets:,} | {format_bytes(net.tx_bytes)} | {net.tx_packets:,} |")
            lines.append("")
            lines.append("---")
            lines.append("")

        lines.append("## 6. 原始命令输出")
        lines.append("")

        if self.metrics.raw_outputs:
            lines.append("### uptime")
            lines.append("")
            lines.append("```bash")
            lines.append(self.metrics.raw_outputs.get("uptime_command", "N/A"))
            lines.append("```")
            lines.append("")

            lines.append("### free -h")
            lines.append("")
            lines.append("```bash")
            lines.append(self.metrics.raw_outputs.get("free_command", "N/A"))
            lines.append("```")
            lines.append("")

            lines.append("### df -h")
            lines.append("")
            lines.append("```bash")
            lines.append(self.metrics.raw_outputs.get("df_command", "N/A"))
            lines.append("```")
            lines.append("")

            lines.append("### sar -u (CPU统计)")
            lines.append("")
            lines.append("```bash")
            lines.append(self.metrics.raw_outputs.get("sar_cpu_command", "N/A"))
            lines.append("```")
            lines.append("")

        lines.append("---")
        lines.append("")
        lines.append("*报告生成时间: " + self.report_time.strftime("%Y-%m-%d %H:%M:%S") + "*")

        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "server_host": self.server_host,
            "hostname": self.metrics.hostname,
            "report_time": self.report_time.isoformat(),
            "metrics": {
                "uptime": asdict(self.metrics.uptime),
                "memory": asdict(self.metrics.memory),
                "disk": {
                    "filesystems": [asdict(fs) for fs in self.metrics.disk.filesystems]
                },
                "cpu": asdict(self.metrics.cpu) if self.metrics.cpu else None,
                "network": [asdict(n) for n in self.metrics.network] if self.metrics.network else None,
            },
            "markdown_report": self.generate_markdown(),
        }
