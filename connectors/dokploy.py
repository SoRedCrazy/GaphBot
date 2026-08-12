"""
Connecteur Dokploy - Récupère les métriques depuis l'API Dokploy
Auth: header x-api-key
Endpoints basés sur OpenAPI v0.29.14
Métriques système via SSH sur la VM Dokploy
"""
import re
import subprocess
import requests
from datetime import datetime


class DokployConnector:
    """Connecteur pour Dokploy (plateforme de déploiement)"""

    def __init__(self, host, api_key, ssh_host="", ssh_port=22, ssh_user="", ssh_password=""):
        self.host = host.rstrip('/')
        self.api_key = api_key
        self.ssh_host = ssh_host
        self.ssh_port = ssh_port
        self.ssh_user = ssh_user
        self.ssh_password = ssh_password
        self._connected = False
        self._last_error = None
        self._ssh_connected = False

    def connect(self):
        """Teste la connexion à Dokploy"""
        try:
            headers = {"x-api-key": self.api_key}
            response = requests.get(
                f"{self.host}/api/health",
                headers=headers,
                timeout=10,
                verify=False
            )
            if response.status_code == 200:
                self._connected = True
                self._last_error = None
                return True
            else:
                self._connected = False
                self._last_error = f"Status code: {response.status_code}"
                return False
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

    def _ssh_connect(self):
        """Teste la connexion SSH à la VM Dokploy"""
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
            print("⚠️  sshpass non installé: apt install sshpass")
            self._ssh_connected = False
            return False
        except Exception as e:
            self._ssh_connected = False
            return False

    def _ssh_exec(self, command):
        """Exécute une commande SSH et retourne le stdout"""
        if not self._ssh_connected:
            if not self._ssh_connect():
                return None
        try:
            result = subprocess.run(
                ["sshpass", "-p", self.ssh_password, "ssh",
                 "-o", "StrictHostKeyChecking=no",
                 "-p", str(self.ssh_port),
                 f"{self.ssh_user}@{self.ssh_host}",
                 command],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                return result.stdout.strip()
            return None
        except Exception as e:
            print(f"⚠️  SSH erreur: {e}")
            return None

    def _get_system_metrics_via_ssh(self):
        """Récupère les métriques système via SSH (top, free, df)"""
        if not self._ssh_connected:
            if not self._ssh_connect():
                return None

        result = {}

        # CPU: 100 - idle (LC_ALL=C pour les décimales en point)
        output = self._ssh_exec("LC_ALL=C top -bn1 | grep '^%Cpu' | awk '{print $8}'")
        if output:
            try:
                idle = float(output)
                result["cpu_percent"] = round(100.0 - idle, 1)
            except ValueError:
                result["cpu_percent"] = 0.0

        # CPU cores
        output = self._ssh_exec("nproc")
        if output:
            try:
                result["cores"] = int(output)
            except ValueError:
                result["cores"] = 0

        # Load average
        output = self._ssh_exec("cat /proc/loadavg | awk '{print $1}'")
        if output:
            try:
                result["load_1m"] = round(float(output), 2)
            except ValueError:
                result["load_1m"] = 0.0

        # Memory: free -b
        output = self._ssh_exec("free -b | grep '^Mem:'")
        if output:
            parts = output.split()
            if len(parts) >= 3:
                try:
                    result["memory_total"] = int(parts[1])
                    result["memory_used"] = int(parts[2])
                    if result["memory_total"] > 0:
                        result["memory_percent"] = round(
                            (result["memory_used"] / result["memory_total"]) * 100, 1
                        )
                except (ValueError, IndexError):
                    pass

        # Disk: df -P / (root partition)
        output = self._ssh_exec("df -P / | tail -1 | awk '{print $5}' | tr -d '%'")
        if output:
            try:
                result["disk_percent"] = round(float(output), 1)
            except ValueError:
                result["disk_percent"] = 0.0

        return result if result else None

    def _request(self, path, method="get", params=None, json_body=None):
        """Fait une requête API Dokploy avec x-api-key"""
        try:
            url = f"{self.host}/api{path}"
            headers = {"x-api-key": self.api_key, "accept": "application/json"}
            resp = requests.request(
                method, url,
                headers=headers,
                timeout=10,
                verify=False,
                params=params,
                json=json_body
            )
            if resp.status_code == 200:
                return resp.json()
            else:
                print(f"⚠️  Dokploy {path} -> {resp.status_code}: {resp.text[:80]}")
                return None
        except Exception as e:
            print(f"❌ Dokploy {path} erreur: {e}")
            return None

    def get_server_metrics(self):
        """Récupère les métriques du serveur Dokploy (CPU, RAM, Disk via SSH)"""
        if not self._connected:
            if not self.connect():
                return None

        try:
            # Récupérer les métriques système via SSH
            sys_metrics = self._get_system_metrics_via_ssh()

            # Récupérer les containers Docker
            containers = self._get_containers()
            # Récupérer les applications
            apps = self._get_apps()
            # Récupérer les stats home
            home_stats = self._get_home_stats()

            # Utiliser home_stats pour les stats globales (plus fiables)
            global_stats = {"apps": {"total": 0, "running": 0}, "volumes": {"total": 0, "databases": 0, "services": 0}}
            if home_stats and isinstance(home_stats, dict):
                status = home_stats.get("status", {})
                global_stats = {
                    "apps": {
                        "total": home_stats.get("applications", 0),
                        "running": status.get("running", 0)
                    },
                    "volumes": {
                        "total": home_stats.get("compose", 0),
                        "databases": home_stats.get("databases", 0),
                        "services": home_stats.get("services", 0)
                    },
                    "projects": home_stats.get("projects", 0),
                    "environments": home_stats.get("environments", 0)
                }

            # Métriques système par défaut si SSH échoue
            cpu_percent = 0.0
            memory_percent = 0.0
            memory_used = 0
            memory_total = 0
            disk_percent = 0.0
            load_1m = 0.0
            cores = 0

            if sys_metrics:
                cpu_percent = sys_metrics.get("cpu_percent", 0.0)
                memory_percent = sys_metrics.get("memory_percent", 0.0)
                memory_used = sys_metrics.get("memory_used", 0)
                memory_total = sys_metrics.get("memory_total", 0)
                disk_percent = sys_metrics.get("disk_percent", 0.0)
                load_1m = sys_metrics.get("load_1m", 0.0)
                cores = sys_metrics.get("cores", 0)

            return {
                "type": "dokploy",
                "status": "online",
                "timestamp": datetime.now().isoformat(),
                "host": self.host,
                "cpu": {
                    "usage_percent": cpu_percent,
                    "cores": cores,
                    "load": {"1m": load_1m}
                },
                "memory": {
                    "used": memory_used,
                    "total": memory_total,
                    "used_percent": memory_percent,
                    "used_human": self._format_bytes(memory_used),
                    "total_human": self._format_bytes(memory_total)
                },
                "disk": {
                    "used_percent": disk_percent
                },
                "containers": containers,
                "apps": global_stats.get("apps"),
                "volumes": global_stats.get("volumes"),
                "projects": global_stats.get("projects", 0),
                "home_stats": home_stats
            }
        except Exception as e:
            self._connected = False
            self._last_error = str(e)
            return None

    def _get_servers_raw(self):
        """Récupère la liste brute des serveurs via /server.all"""
        return self._request("/server.all") or []

    def _get_servers(self):
        """Récupère la liste des serveurs via /server.all"""
        data = self._get_servers_raw()
        servers = []
        if isinstance(data, list):
            for s in data:
                servers.append({
                    "id": s.get("id", "unknown"),
                    "name": s.get("name", "unknown"),
                    "status": s.get("status", "unknown"),
                    "ip": s.get("ip", s.get("url", "unknown"))
                })
        elif isinstance(data, dict):
            servers.append({
                "id": data.get("id", "unknown"),
                "name": data.get("name", "unknown"),
                "status": data.get("status", "unknown"),
                "ip": data.get("ip", data.get("url", "unknown"))
            })
        return {
            "list": servers,
            "total": len(servers)
        }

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

    def _get_containers(self):
        """Récupère les containers via /docker.getContainers (serverId optionnel)"""
        data = self._request("/docker.getContainers")
        containers = []
        if isinstance(data, list):
            for c in data:
                containers.append({
                    "id": c.get("containerId", c.get("id", "unknown"))[:12],
                    "name": c.get("name", "unknown"),
                    "image": c.get("image", "unknown"),
                    "status": c.get("state", c.get("status", "unknown")),
                    "ports": c.get("ports", ""),
                    "uptime": c.get("status", "")
                })
        return {
            "list": containers,
            "total": len(containers),
            "running": sum(1 for c in containers if "running" in c.get("status", "").lower())
        }

    def _get_apps(self):
        """Récupère les applications via /application.search (retourne dict avec 'items')"""
        data = self._request("/application.search", params={"limit": 100})
        apps = []
        # La réponse est un dict {"items": [...], "total": N}
        if isinstance(data, dict):
            items = data.get("items", [])
            for app in items:
                apps.append({
                    "id": app.get("applicationId", "unknown"),
                    "name": app.get("name", app.get("appName", "unknown")),
                    "status": app.get("applicationStatus", "unknown"),
                    "image": app.get("dockerImage", ""),
                    "project": app.get("environmentId", "")
                })
        elif isinstance(data, list):
            for app in data:
                apps.append({
                    "id": app.get("applicationId", app.get("id", "unknown")),
                    "name": app.get("name", app.get("appName", "unknown")),
                    "status": app.get("applicationStatus", app.get("status", "unknown")),
                    "image": app.get("dockerImage", ""),
                    "project": app.get("environmentId", app.get("projectId", ""))
                })
        return {
            "list": apps,
            "total": len(apps),
            "running": len([a for a in apps if a.get("status") in ["running", "active", "deployed"]])
        }

    def _get_home_stats(self):
        """Récupère les stats globales via /project.homeStats"""
        return self._request("/project.homeStats")
