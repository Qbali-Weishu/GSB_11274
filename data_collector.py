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

        uptime = self._parse_uptime()
        raw_outputs["uptime_command"] = self._execute_safe("uptime")

        memory = self._parse_free()
        raw_outputs["free_command"] = self._execute_safe("free -h")

        disk = self._parse_df()
        raw_outputs["df_command"] = self._execute_safe("df -h")

        cpu = self._parse_sar_cpu()
        raw_outputs["sar_cpu_command"] = self._execute_safe("sar -u 1 1")

        network = self._parse_network()
        raw_outputs["network_command"] = self._execute_safe("cat /proc/net/dev")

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

    def _parse_uptime(self) -> UptimeData:
        output = self.ssh.execute_command("uptime")
        parts = output.split(",")

        time_part = parts[0].strip()
        current_time = time_part.split()[0] if "up" in time_part else time_part

        up_time = ""
        users = 0
        load_1m = load_5m = load_15m = 0.0

        for i, part in enumerate(parts):
            part = part.strip()
            if "up" in part:
                up_parts = part.split("up")
                if len(up_parts) > 1:
                    up_time = up_parts[1].strip()
            elif "user" in part:
                users = int(part.split()[0])
            elif "load average" in part:
                load_parts = part.split(":")
                if len(load_parts) > 1:
                    loads = load_parts[1].split()
                    if len(loads) >= 3:
                        load_1m = float(loads[0].rstrip(","))
                        load_5m = float(loads[1].rstrip(","))
                        load_15m = float(loads[2])

        return UptimeData(
            current_time=current_time,
            up_time=up_time,
            users=users,
            load_1m=load_1m,
            load_5m=load_5m,
            load_15m=load_15m,
        )

    def _parse_free(self) -> MemoryData:
        output = self.ssh.execute_command("free -b")
        lines = output.strip().split("\n")

        mem_line = lines[1].split()
        total = int(mem_line[1])
        used = int(mem_line[2])
        free = int(mem_line[3])
        shared = int(mem_line[4]) if len(mem_line) > 4 else 0
        buffers = int(mem_line[5]) if len(mem_line) > 5 else 0
        cached = int(mem_line[6]) if len(mem_line) > 6 else 0
        available = int(mem_line[6]) if len(mem_line) > 6 else free

        swap_total = swap_used = swap_free = 0
        if len(lines) > 2:
            swap_line = lines[2].split()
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

    def _parse_sar_cpu(self) -> Optional[CPUData]:
        try:
            output = self.ssh.execute_command("sar -u 1 1")
            lines = output.strip().split("\n")

            for line in lines:
                if "all" in line.lower() and "%" in line:
                    parts = line.split()
                    if len(parts) >= 8:
                        return CPUData(
                            user=float(parts[3]),
                            system=float(parts[5]),
                            iowait=float(parts[6]),
                            idle=float(parts[7]),
                        )

            return None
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
