"""
Connecteur Proxmox - Récupère les métriques depuis l'API Proxmox VE
Supporte Proxmox 7.x, 8.x et 9.x
"""
import time
import proxmoxer
import requests
from datetime import datetime


class ProxmoxConnector:
    """Connecteur pour Proxmox VE"""

    def __init__(self, host, user, password, verify_ssl=False):
        self.host = host.replace("https://", "").replace("http://", "")
        self.user = user
        self.password = password
        self.verify_ssl = verify_ssl
        self.api = None
        self._connected = False
        self._last_error = None
        self._node_name = None

    def connect(self):
        """Établit la connexion à Proxmox"""
        try:
            self.api = proxmoxer.ProxmoxAPI(
                self.host,
                user=self.user,
                password=self.password,
                verify_ssl=self.verify_ssl
            )
            # Test la connexion et récupère le premier nœud
            self.api.version.get()
            nodes = self.api.nodes.get()
            self._node_name = nodes[0]["node"]
            self._connected = True
            self._last_error = None
            return True
        except Exception as e:
            self._connected = False
            self._last_error = str(e)
            return False

    @property
    def is_connected(self):
        return self._connected

    @property
    def last_error(self):
        return self._last_error

    def _safe_get(self, api_call, default=None):
        """Effectue un appel API de manière sécurisée"""
        try:
            return api_call()
        except Exception as e:
            print(f"  ⚠️  Proxmox API warning: {e}")
            return default

    def get_node_metrics(self, node_name=None):
        """Récupère les métriques d'un nœud Proxmox"""
        if not self._connected:
            if not self.connect():
                return None

        try:
            node = node_name or self._node_name
            if not node:
                self._last_error = "Aucun nœud trouvé"
                return None

            # Récupère le statut du nœud
            status = self._safe_get(lambda: self.api.nodes(node).status.get(), {})

            # Parse les données - Proxmox 9.x retourne des dicts pour memory/swap
            uptime_seconds = status.get("uptime", 0)
            cpu_usage = status.get("cpu", 0) or 0
            max_cpu = status.get("maxcpu", 0) or 1

            # Memory: peut être un dict (v9) ou un int (v7/v8)
            memory_raw = status.get("memory", {})
            if isinstance(memory_raw, dict):
                memory_used = memory_raw.get("used", 0) or 0
                memory_total = memory_raw.get("total", 0) or 1
            else:
                memory_used = memory_raw or 0
                memory_total = status.get("maxmemory", 0) or 1

            # Swap: peut être un dict ou un int
            swap_raw = status.get("swap", {})
            if isinstance(swap_raw, dict):
                swap_used = swap_raw.get("used", 0) or 0
                swap_total = swap_raw.get("total", 0) or 1
            else:
                swap_used = swap_raw or 0
                swap_total = status.get("maxswap", 0) or 1

            # Calcul des pourcentages
            cpu_percent = round((cpu_usage / max_cpu * 100) if max_cpu > 0 else 0, 1)
            mem_percent = round((memory_used / memory_total * 100) if memory_total > 0 else 0, 1)
            swap_percent = round((swap_used / swap_total * 100) if swap_total > 0 else 0, 1)

            # Load average
            loadavg = status.get("loadaverage", [0, 0, 0])
            if isinstance(loadavg, list) and len(loadavg) >= 1:
                load_1m = round(loadavg[0], 2)
            else:
                load_1m = 0

            # Récupère les infos disque (disques physiques)
            disks = []
            disk_data = self._safe_get(lambda: self.api.nodes(node).disks.get(), [])
            if disk_data:
                for disk in disk_data:
                    disks.append({
                        "id": disk.get("disk", "unknown"),
                        "dev": disk.get("dev", "unknown"),
                        "model": disk.get("model", "unknown"),
                        "health": disk.get("smart", {}).get("status", "unknown") if isinstance(disk.get("smart"), dict) else "unknown"
                    })

            # Récupère les stats de stockage depuis l'API storage
            storage_data = self._safe_get(lambda: self.api.nodes(node).storage.get(), [])
            storage_total = 0
            storage_used = 0
            if storage_data:
                for store in storage_data:
                    storage_total += store.get("total", 0) or 0
                    storage_used += store.get("used", 0) or 0

            # Récupère les stats réseau
            network = []
            net_data = self._safe_get(lambda: self.api.nodes(node).network.get(), [])
            if net_data:
                for iface in net_data:
                    if iface.get("active", 0) == 1 and iface.get("type") in ("linux", "bond"):
                        iface_name = iface.get("iface", "unknown")
                        cidr = iface.get("cidr", "")
                        ip = cidr.split("/")[0] if cidr else "N/A"
                        network.append({
                            "name": iface_name,
                            "speed": iface.get("rate", "unknown"),
                            "ip": ip,
                            "type": iface.get("type", "unknown")
                        })

            # Récupère la version Proxmox (endpoint /version)
            version_info = self._safe_get(lambda: self.api.version.get(), {})

            return {
                "node": node,
                "type": "proxmox",
                "status": "online",
                "timestamp": datetime.now().isoformat(),
                "uptime_seconds": uptime_seconds,
                "uptime_human": self._format_uptime(uptime_seconds),
                "cpu": {
                    "usage_percent": cpu_percent,
                    "cores": max_cpu,
                    "load": {"1m": load_1m}
                },
                "memory": {
                    "used": memory_used,
                    "total": memory_total,
                    "used_percent": mem_percent,
                    "used_human": self._format_bytes(memory_used),
                    "total_human": self._format_bytes(memory_total)
                },
                "swap": {
                    "used": swap_used,
                    "total": swap_total,
                    "used_percent": swap_percent
                },
                "disks": disks,
                "storage": {
                    "total": storage_total,
                    "used": storage_used,
                    "used_percent": round((storage_used / storage_total * 100) if storage_total > 0 else 0, 1)
                },
                "network": network,
                "version": version_info.get("version", "unknown"),
                "kernel": status.get("kernel", "unknown")
            }
        except Exception as e:
            self._connected = False
            self._last_error = str(e)
            return None

    def get_vms(self, node_name=None):
        """Récupère la liste des VMs et LXCs"""
        if not self._connected:
            if not self.connect():
                return None

        try:
            node = node_name or self._node_name
            if not node:
                return None

            vms = []
            lxc_containers = []

            # Récupère les VMs
            vm_list = self._safe_get(lambda: self.api.nodes(node).qemu.get(), [])
            if vm_list:
                for vm in vm_list:
                    vmid = vm["vmid"]
                    status = self._safe_get(
                        lambda v=vmid: self.api.nodes(node).qemu(v).status.current.get(), {}
                    )
                    maxmem = status.get("maxmem", 0) or 1
                    mem = status.get("mem", 0) or 0
                    vms.append({
                        "id": vmid,
                        "name": vm.get("name", "N/A"),
                        "status": status.get("status", "unknown"),
                        "maxcpu": status.get("maxcpu", 0) or 0,
                        "cpu": round(status.get("cpu", 0) * 100, 1) if status.get("cpu") else 0,
                        "maxmem": maxmem,
                        "mem": mem,
                        "mem_percent": round((mem / maxmem * 100) if maxmem > 0 else 0, 1),
                        "maxdisk": status.get("maxdisk", 0) or 0,
                        "disk": status.get("disk", 0) or 0,
                        "type": "vm"
                    })

            # Récupère les LXCs
            lxc_list = self._safe_get(lambda: self.api.nodes(node).lxc.get(), [])
            if lxc_list:
                for container in lxc_list:
                    vmid = container["vmid"]
                    status = self._safe_get(
                        lambda v=vmid: self.api.nodes(node).lxc(v).status.current.get(), {}
                    )
                    maxmem = status.get("maxmem", 0) or 1
                    mem = status.get("mem", 0) or 0
                    lxc_containers.append({
                        "id": vmid,
                        "name": container.get("name", "N/A"),
                        "status": status.get("status", "unknown"),
                        "maxcpu": status.get("maxcpu", 0) or 0,
                        "cpu": round(status.get("cpu", 0) * 100, 1) if status.get("cpu") else 0,
                        "maxmem": maxmem,
                        "mem": mem,
                        "mem_percent": round((mem / maxmem * 100) if maxmem > 0 else 0, 1),
                        "maxdisk": status.get("maxdisk", 0) or 0,
                        "disk": status.get("disk", 0) or 0,
                        "type": "lxc"
                    })

            return {
                "vms": vms,
                "lxc_containers": lxc_containers,
                "total_vms": len(vms),
                "total_lxc": len(lxc_containers),
                "running_vms": sum(1 for v in vms if v["status"] == "running"),
                "running_lxc": sum(1 for c in lxc_containers if c["status"] == "running")
            }
        except Exception as e:
            self._last_error = str(e)
            return None

    @staticmethod
    def _format_bytes(bytes_val):
        """Formate les octets en unité lisible"""
        if not bytes_val:
            return "0 B"
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if bytes_val < 1024:
                return f"{bytes_val:.2f} {unit}"
            bytes_val /= 1024
        return f"{bytes_val:.2f} PB"

    @staticmethod
    def _format_uptime(seconds):
        """Formate l'uptime en format lisible"""
        if not seconds:
            return "0m"
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        minutes = (seconds % 3600) // 60
        parts = []
        if days > 0:
            parts.append(f"{days}j")
        if hours > 0:
            parts.append(f"{hours}h")
        parts.append(f"{minutes}m")
        return " ".join(parts)
