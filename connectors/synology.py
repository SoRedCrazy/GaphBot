"""
Connecteur Synology - Récupère les métriques depuis l'API DSM
Métriques dynamiques (CPU/RAM/Disk) via SSH
Infos statiques via SYNO.Core.System
"""
import subprocess
import requests
from datetime import datetime


class SynologyConnector:
    """Connecteur pour Synology NAS (DSM API + SSH)"""

    def __init__(self, host, user, password, ssh_host="", ssh_port=22, ssh_user="", ssh_password=""):
        self.host = host.rstrip('/')
        self.user = user
        self.password = password
        self.ssh_host = ssh_host
        self.ssh_port = ssh_port
        self.ssh_user = ssh_user
        self.ssh_password = ssh_password
        self._session = requests.Session()
        self._sid = None
        self._connected = False
        self._ssh_connected = False
        self._last_error = None

    def connect(self):
        """Établit la connexion au NAS Synology (session Desktop)"""
        try:
            login_url = f"{self.host}/webapi/auth.cgi"
            login_data = {
                "api": "SYNO.API.Auth",
                "version": "6",
                "method": "login",
                "account": self.user,
                "passwd": self.password,
                "format": "sid",
                "session": "Desktop"
            }

            response = self._session.post(
                login_url,
                data=login_data,
                verify=False,
                timeout=10
            )

            data = response.json()

            if data.get("success"):
                self._sid = data["data"]["sid"]
                self._connected = True
                self._last_error = None
                return True
            else:
                self._connected = False
                self._last_error = f"Login failed: {data.get('errcode', 'Unknown')}"
                return False

        except Exception as e:
            self._connected = False
            self._last_error = str(e)
            return False

    @property
    def is_connected(self):
        return self._connected and self._sid is not None

    @property
    def last_error(self):
        return self._last_error

    def _ssh_connect(self):
        """Teste la connexion SSH au NAS Synology"""
        if not self.ssh_host or not self.ssh_user:
            return False
        try:
            result = subprocess.run(
                ["sshpass", "-p", self.ssh_password, "ssh",
                 "-o", "StrictHostKeyChecking=no",
                 "-o", "ConnectTimeout=5",
                 "-p", str(self.ssh_port),
                 f"{self.ssh_user}@{self.ssh_host}",
                 "echo connected"],
                capture_output=True, text=True, timeout=10
            )
            self._ssh_connected = result.returncode == 0
            return self._ssh_connected
        except FileNotFoundError:
            self._ssh_connected = False
            return False
        except Exception:
            self._ssh_connected = False
            return False

    def _ssh_exec(self, command):
        """Exécute une commande SSH sur le NAS Synology"""
        if not self._ssh_connected:
            if not self._ssh_connect():
                return None
        try:
            result = subprocess.run(
                ["sshpass", "-p", self.ssh_password, "ssh",
                 "-o", "StrictHostKeyChecking=no",
                 "-o", "ConnectTimeout=5",
                 "-p", str(self.ssh_port),
                 f"{self.ssh_user}@{self.ssh_host}",
                 command],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                return result.stdout.strip()
            return None
        except Exception:
            return None

    def _get_system_metrics_via_ssh(self):
        """Récupère CPU, RAM, Disk via SSH (méthodes directes sur le système)"""
        if not self._ssh_connected:
            if not self._ssh_connect():
                return None

        # CPU: top -bn1, colonne %Cpu(s), on prend idle ($8) puis 100 - idle
        cpu_idle_raw = self._ssh_exec("LC_ALL=C top -bn1 | grep '^%Cpu' | awk '{print $8}'")
        cpu_percent = 0.0
        if cpu_idle_raw:
            try:
                cpu_idle = float(cpu_idle_raw.replace(',', '.'))
                cpu_percent = round(100.0 - cpu_idle, 1)
            except (ValueError, IndexError):
                pass

        # RAM: free -m
        free_raw = self._ssh_exec("LC_ALL=C free -m | grep '^Mem:'")
        memory_used = 0
        memory_total = 0
        memory_percent = 0.0
        if free_raw:
            try:
                parts = free_raw.split()
                # Mem: total used free shared buff/cache available
                memory_total = int(parts[1])
                memory_used = int(parts[2])
                if memory_total > 0:
                    memory_percent = round((memory_used / memory_total) * 100, 1)
            except (ValueError, IndexError):
                pass

        # Disk: df -P /
        df_raw = self._ssh_exec("LC_ALL=C df -P / | tail -1")
        disk_percent = 0.0
        if df_raw:
            try:
                parts = df_raw.split()
                disk_percent = float(parts[4].replace('%', ''))
            except (ValueError, IndexError):
                pass

        return {
            "cpu_percent": cpu_percent,
            "memory_used": memory_used,
            "memory_total": memory_total,
            "memory_percent": memory_percent,
            "disk_percent": disk_percent
        }

    def _api_call(self, api, method, version=1, **kwargs):
        """Effectue un appel API via entry.cgi avec le SID"""
        if not self.is_connected:
            if not self.connect():
                return None

        url = f"{self.host}/webapi/entry.cgi"
        params = {
            "api": api,
            "version": version,
            "method": method,
            "_sid": self._sid
        }
        params.update(kwargs)

        try:
            response = self._session.get(
                url,
                params=params,
                verify=False,
                timeout=10
            )

            # Session expirée ? Reconnecter
            content_type = response.headers.get("Content-Type", "")
            if "text/html" in content_type:
                self._sid = None
                if self.connect():
                    params["_sid"] = self._sid
                    response = self._session.get(
                        url,
                        params=params,
                        verify=False,
                        timeout=10
                    )
                else:
                    return None

            return response.json()
        except Exception as e:
            self._connected = False
            self._last_error = str(e)
            return None

    def get_system_metrics(self):
        """Récupère les métriques système du NAS (infos statiques API + métriques dynamiques SSH)"""
        if not self.is_connected:
            if not self.connect():
                return None

        # Récupérer les infos système statiques via API
        sys_info = self._get_system_info()
        if not sys_info:
            return None

        # Récupérer les métriques dynamiques via SSH
        ssh_metrics = self._get_system_metrics_via_ssh()

        # CPU
        cpu_percent = 0.0
        if ssh_metrics:
            cpu_percent = ssh_metrics.get("cpu_percent", 0.0)

        # Memory
        memory_used = 0
        memory_total = 0
        memory_percent = 0.0
        if ssh_metrics:
            memory_used = ssh_metrics.get("memory_used", 0)
            memory_total = ssh_metrics.get("memory_total", 0)
            memory_percent = ssh_metrics.get("memory_percent", 0.0)

        # Disk
        disk_percent = 0.0
        if ssh_metrics:
            disk_percent = ssh_metrics.get("disk_percent", 0.0)

        metrics = {
            "type": "synology",
            "status": "online",
            "timestamp": datetime.now().isoformat(),
            "host": self.host,
            "model": sys_info.get("model", "N/A"),
            "firmware": sys_info.get("firmware", "N/A"),
            "cpu": {
                "usage_percent": cpu_percent,
                "vendor": sys_info.get("cpu_vendor", "N/A"),
                "family": sys_info.get("cpu_family", "N/A"),
                "series": sys_info.get("cpu_series", "N/A"),
                "cores": sys_info.get("cpu_cores", 0),
                "clock_speed_mhz": sys_info.get("cpu_clock_speed", 0)
            },
            "memory": {
                "used": memory_used,
                "total": memory_total,
                "used_percent": memory_percent,
                "total_mb": sys_info.get("ram_size", 0),
                "total_human": f"{sys_info.get('ram_size', 0) / 1024:.1f} GB"
            },
            "disk": {
                "used_percent": disk_percent
            },
            "temperature": {
                "celsius": sys_info.get("sys_temp", 0),
                "warning": sys_info.get("temperature_warning", False)
            },
            "uptime": sys_info.get("up_time", "N/A"),
            "time": sys_info.get("time", "N/A"),
            "docker": self._get_docker_info()
        }

        return metrics

    def _get_system_info(self):
        """Récupère les infos système via SYNO.Core.System (version 1)"""
        data = self._api_call("SYNO.Core.System", "info", 1)
        if data and data.get("success"):
            info = data.get("data", {})
            return {
                "model": info.get("model", "N/A"),
                "firmware": info.get("firmware_ver", "N/A"),
                "cpu_vendor": info.get("cpu_vendor", "N/A"),
                "cpu_family": info.get("cpu_family", "N/A"),
                "cpu_series": info.get("cpu_series", "N/A"),
                "cpu_cores": info.get("cpu_cores", 0),
                "cpu_clock_speed": info.get("cpu_clock_speed", 0),
                "ram_size": info.get("ram_size", 0),
                "sys_temp": info.get("sys_temp", 0),
                "temperature_warning": info.get("temperature_warning", False),
                "up_time": info.get("up_time", "N/A"),
                "time": info.get("time", "N/A"),
                "serial": info.get("serial", "N/A")
            }
        return None

    def _get_docker_info(self):
        """Tente de récupérer les infos Docker (Container Manager)"""
        return self.get_docker_info()

    def get_docker_info(self):
        """Récupère les infos Docker (méthode publique pour metrics_manager)"""
        try:
            # Login séparé pour ContainerManager
            login_url = f"{self.host}/webapi/auth.cgi"
            login_data = {
                "api": "SYNO.API.Auth",
                "version": "6",
                "method": "login",
                "account": self.user,
                "passwd": self.password,
                "format": "sid",
                "session": "ContainerManager"
            }

            resp = self._session.post(
                login_url,
                data=login_data,
                verify=False,
                timeout=10
            )

            data = resp.json()
            if not data.get("success"):
                return {"available": False, "error": "Login ContainerManager échoué"}

            cm_sid = data["data"]["sid"]

            # Essayer ContainerManager.Container List
            containers_data = self._api_call("ContainerManager.Container", "List", 1, _sid=cm_sid)
            if containers_data and containers_data.get("success"):
                containers_list = containers_data.get("data", {}).get("list", [])
                containers = []
                for c in containers_list[:20]:
                    containers.append({
                        "name": c.get("name", "N/A"),
                        "image": c.get("image", "N/A"),
                        "status": c.get("state", "unknown")
                    })
                return {
                    "available": True,
                    "containers": {
                        "list": containers,
                        "total": len(containers_list),
                        "running": sum(1 for c in containers_list if "running" in c.get("state", "").lower())
                    }
                }

            return {"available": False, "error": "API ContainerManager non disponible (permissions limitées)"}
        except Exception as e:
            return {"available": False, "error": str(e)}
