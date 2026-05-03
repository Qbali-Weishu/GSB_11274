from dataclasses import dataclass
from typing import Optional, List
from ssh_client import SSHClient


@dataclass
class UptimeData:
    current_time: str
    up_time: str
    users: int
    load_1m: float
    load_5m: float
    load_15m: float


@dataclass
class MemoryData:
    total: int
    used: int
    free: int
    shared: int
    buffers: int
    cached: int
    available: int
    swap_total: int
    swap_used: int
    swap_free: int


@dataclass
class DiskUsage:
    filesystem: str
    size: int
    used: int
    available: int
    used_percent: str
    mount_point: str


@dataclass
class DiskData:
    filesystems: List[DiskUsage]


@dataclass
class CPUData:
    user: float
    system: float
    iowait: float
    idle: float


@dataclass
class NetworkData:
    interface: str
    rx_packets: int
    tx_packets: int
    rx_bytes: int
    tx_bytes: int


@dataclass
class ServerMetrics:
    hostname: str
    uptime: UptimeData
    memory: MemoryData
    disk: DiskData
    cpu: Optional[CPUData] = None
    network: Optional[List[NetworkData]] = None
    raw_outputs: dict = None


class DataCollector:
    def __init__(self, ssh_client: SSHClient):
        self.ssh = ssh_client

    def collect_all(self) -> ServerMetrics:
        if self.ssh.client is None or not self.ssh.client.get_transport().is_active():
            self.ssh.connect()

        raw_outputs = {}

        hostname = self._get_hostname()
        raw_outputs["hostname"] = hostname

        uptime_output = self._execute_safe("uptime")
        raw_outputs["uptime_command"] = uptime_output
        uptime = self._parse_uptime(uptime_output)

        free_output = self._execute_safe("free -h")
        raw_outputs["free_command"] = free_output
        memory = self._parse_free()

        df_output = self._execute_safe("df -h")
        raw_outputs["df_command"] = df_output
        disk = self._parse_df()

        sar_cpu_output = self._execute_safe("sar -u 1 1")
        raw_outputs["sar_cpu_command"] = sar_cpu_output
        cpu = self._parse_sar_cpu(sar_cpu_output)

        network_output = self._execute_safe("cat /proc/net/dev")
        raw_outputs["network_command"] = network_output
        network = self._parse_network()

        return ServerMetrics(
            hostname=hostname,
            uptime=uptime,
            memory=memory,
            disk=disk,
            cpu=cpu,
            network=network,
            raw_outputs=raw_outputs,
        )

    def _get_hostname(self) -> str:
        output = self.ssh.execute_command("hostname").strip()
        return output

    def _execute_safe(self, command: str) -> str:
        try:
            return self.ssh.execute_command(command)
        except Exception as e:
            return f"Command failed: {str(e)}"

    def _parse_uptime(self, output: Optional[str] = None) -> UptimeData:
        import re
        if output is None:
            output = self.ssh.execute_command("uptime").strip()
        else:
            output = output.strip()

        current_time = ""
        up_time = ""
        users = 0
        load_1m = load_5m = load_15m = 0.0

        time_match = re.match(r"^(\d{1,2}:\d{2}:\d{2})\s+", output)
        if time_match:
            current_time = time_match.group(1)
        else:
            first_part = output.split(",")[0].strip()
            current_time = first_part.split()[0] if first_part else ""

        up_match = re.search(r"up\s+(.+?)(?:,\s+\d+\s+user|,\s+load\s+average)", output)
        if up_match:
            up_time = up_match.group(1).strip()
        else:
            parts = output.split(",")
            for part in parts:
                part = part.strip()
                if "up" in part:
                    up_parts = part.split("up")
                    if len(up_parts) > 1:
                        up_time = up_parts[1].strip()
                    break

        user_match = re.search(r"(\d+)\s+user", output)
        if user_match:
            users = int(user_match.group(1))

        load_match = re.search(r"load\s+average:\s+([\d.]+),?\s+([\d.]+),?\s+([\d.]+)", output, re.IGNORECASE)
        if load_match:
            load_1m = float(load_match.group(1))
            load_5m = float(load_match.group(2))
            load_15m = float(load_match.group(3))

        return UptimeData(
            current_time=current_time,
            up_time=up_time,
            users=users,
            load_1m=load_1m,
            load_5m=load_5m,
            load_15m=load_15m,
        )

    def _parse_free(self) -> MemoryData:
        import re

        free_output = self.ssh.execute_command("free -b")
        free_lines = free_output.strip().split("\n")

        meminfo_output = self.ssh.execute_command("cat /proc/meminfo")
        meminfo_lines = meminfo_output.strip().split("\n")

        meminfo = {}
        for line in meminfo_lines:
            match = re.match(r"^(\w+):\s+(\d+)\s*(kB)?$", line.strip(), re.IGNORECASE)
            if match:
                key = match.group(1)
                value = int(match.group(2))
                if match.group(3) and match.group(3).lower() == "kb":
                    value *= 1024
                meminfo[key] = value

        total = 0
        used = 0
        free = 0
        shared = 0
        buff_cache = 0
        available = 0

        if len(free_lines) >= 2:
            mem_line = free_lines[1].split()
            if len(mem_line) >= 7:
                total = int(mem_line[1])
                used = int(mem_line[2])
                free = int(mem_line[3])
                shared = int(mem_line[4])
                buff_cache = int(mem_line[5])
                available = int(mem_line[6])

        if total == 0:
            total = meminfo.get("MemTotal", 0)
            free = meminfo.get("MemFree", 0)
            available = meminfo.get("MemAvailable", free)
            used = total - available

        buffers = meminfo.get("Buffers", 0)
        cached = meminfo.get("Cached", 0) + meminfo.get("SReclaimable", 0)

        swap_total = meminfo.get("SwapTotal", 0)
        swap_free = meminfo.get("SwapFree", 0)
        swap_used = swap_total - swap_free

        if len(free_lines) >= 3:
            swap_line = free_lines[2].split()
            if len(swap_line) >= 4:
                swap_total = int(swap_line[1])
                swap_used = int(swap_line[2])
                swap_free = int(swap_line[3])

        return MemoryData(
            total=total,
            used=used,
            free=free,
            shared=shared,
            buffers=buffers,
            cached=cached,
            available=available,
            swap_total=swap_total,
            swap_used=swap_used,
            swap_free=swap_free,
        )

    def _parse_df(self) -> DiskData:
        output = self.ssh.execute_command("df -k")
        lines = output.strip().split("\n")

        filesystems = []
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 6:
                filesystems.append(
                    DiskUsage(
                        filesystem=parts[0],
                        size=int(parts[1]) * 1024,
                        used=int(parts[2]) * 1024,
                        available=int(parts[3]) * 1024,
                        used_percent=parts[4],
                        mount_point=parts[5],
                    )
                )

        return DiskData(filesystems=filesystems)

    def _parse_sar_cpu(self, output: Optional[str] = None) -> Optional[CPUData]:
        try:
            if output is None:
                output = self.ssh.execute_command("sar -u 1 1")
            lines = output.strip().split("\n")

            header_line = None
            data_lines = []
            avg_line = None

            for line in lines:
                line = line.strip()
                if not line:
                    continue

                if "%user" in line and "%idle" in line:
                    header_line = line
                elif "Average:" in line:
                    avg_line = line
                elif "all" in line and "%" not in line and "CPU" not in line and "Average:" not in line:
                    data_lines.append(line)

            if not header_line:
                return None

            header_parts = header_line.split()
            col_indices = {}
            for i, col in enumerate(header_parts):
                if col == "%user":
                    col_indices["user"] = i
                elif col == "%system":
                    col_indices["system"] = i
                elif col == "%iowait":
                    col_indices["iowait"] = i
                elif col == "%idle":
                    col_indices["idle"] = i

            if len(col_indices) < 4:
                return None

            target_line = None
            if data_lines:
                target_line = data_lines[-1]
            elif avg_line:
                target_line = avg_line

            if not target_line:
                return None

            target_parts = target_line.split()

            has_time_am_pm = False
            if len(target_parts) >= 2:
                if target_parts[1] in ["AM", "PM", "am", "pm"]:
                    has_time_am_pm = True

            all_index = -1
            for i, part in enumerate(target_parts):
                if part == "all":
                    all_index = i
                    break

            if all_index < 0:
                return None

            user = 0.0
            system = 0.0
            iowait = 0.0
            idle = 0.0

            if has_time_am_pm:
                user_idx = all_index + 1
                system_idx = all_index + 3
                iowait_idx = all_index + 4
                idle_idx = all_index + 6

                if user_idx < len(target_parts):
                    user = float(target_parts[user_idx])
                if system_idx < len(target_parts):
                    system = float(target_parts[system_idx])
                if iowait_idx < len(target_parts):
                    iowait = float(target_parts[iowait_idx])
                if idle_idx < len(target_parts):
                    idle = float(target_parts[idle_idx])
            else:
                user_idx = all_index + 1
                system_idx = all_index + 3
                iowait_idx = all_index + 4
                idle_idx = all_index + 6

                if idle_idx >= len(target_parts):
                    idle_idx = all_index + 5

                if user_idx < len(target_parts):
                    user = float(target_parts[user_idx])
                if system_idx < len(target_parts):
                    system = float(target_parts[system_idx])
                if iowait_idx < len(target_parts):
                    iowait = float(target_parts[iowait_idx])
                if idle_idx < len(target_parts):
                    idle = float(target_parts[idle_idx])

            return CPUData(
                user=user,
                system=system,
                iowait=iowait,
                idle=idle,
            )

        except Exception:
            return None

    def _parse_network(self) -> List[NetworkData]:
        try:
            output = self.ssh.execute_command("cat /proc/net/dev")
            lines = output.strip().split("\n")

            networks = []
            for line in lines[2:]:
                if ":" in line:
                    parts = line.split(":")
                    interface = parts[0].strip()
                    values = parts[1].split()

                    if len(values) >= 10:
                        networks.append(
                            NetworkData(
                                interface=interface,
                                rx_bytes=int(values[0]),
                                rx_packets=int(values[1]),
                                tx_bytes=int(values[8]),
                                tx_packets=int(values[9]),
                            )
                        )

            return networks
        except Exception:
            return []
