"""
Connecteur Synology - Récupère les métriques depuis l'API DSM
Utilise SYNO.Core.System (info disponibles selon permissions)
"""
import requests
from datetime import datetime


class SynologyConnector:
    """Connecteur pour Synology NAS (DSM API)"""

    def __init__(self, host, user, password):
        self.host = host.rstrip('/')
        self.user = user
        self.password = password
        self._session = requests.Session()
        self._sid = None
        self._connected = False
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
        """Récupère les métriques système du NAS"""
        if not self.is_connected:
            if not self.connect():
                return None

        # Récupérer les infos système
        sys_info = self._get_system_info()
        if not sys_info:
            return None

        metrics = {
            "type": "synology",
            "status": "online",
            "timestamp": datetime.now().isoformat(),
            "host": self.host,
            "model": sys_info.get("model", "N/A"),
            "firmware": sys_info.get("firmware", "N/A"),
            "cpu": {
                "vendor": sys_info.get("cpu_vendor", "N/A"),
                "family": sys_info.get("cpu_family", "N/A"),
                "series": sys_info.get("cpu_series", "N/A"),
                "cores": sys_info.get("cpu_cores", 0),
                "clock_speed_mhz": sys_info.get("cpu_clock_speed", 0)
            },
            "memory": {
                "total_mb": sys_info.get("ram_size", 0),
                "total_human": f"{sys_info.get('ram_size', 0) / 1024:.1f} GB"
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
        """Récupère les infos système via SYNO.Core.System"""
        data = self._api_call("SYNO.Core.System", "info", 3)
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
