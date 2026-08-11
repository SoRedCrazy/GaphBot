"""
Connecteur Dokploy - Récupère les métriques depuis l'API Dokploy
Auth: header x-api-key
Endpoints basés sur OpenAPI v0.29.14
"""
import requests
from datetime import datetime


class DokployConnector:
    """Connecteur pour Dokploy (plateforme de déploiement)"""

    def __init__(self, host, api_key):
        self.host = host.rstrip('/')
        self.api_key = api_key
        self._connected = False
        self._last_error = None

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
        """Récupère les métriques du serveur Dokploy"""
        if not self._connected:
            if not self.connect():
                return None

        try:
            # Récupérer les serveurs
            servers = self._get_servers()
            # Récupérer les containers Docker
            containers = self._get_containers()
            # Récupérer les applications
            apps = self._get_apps()
            # Récupérer les stats home
            home_stats = self._get_home_stats()

            # Utiliser home_stats pour les stats globales (plus fiables)
            # home_stats a: projects, environments, applications, compose, databases, services, status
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

            return {
                "type": "dokploy",
                "status": "online",
                "timestamp": datetime.now().isoformat(),
                "host": self.host,
                "servers": servers,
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

    def _get_servers(self):
        """Récupère la liste des serveurs via /server.all"""
        data = self._request("/server.all")
        servers = []
        if isinstance(data, list):
            for s in data:
                servers.append({
                    "id": s.get("id", "unknown"),
                    "name": s.get("name", "unknown"),
                    "status": s.get("status", "unknown"),
                    "ip": s.get("ip", "unknown")
                })
        elif isinstance(data, dict):
            servers.append({
                "id": data.get("id", "unknown"),
                "name": data.get("name", "unknown"),
                "status": data.get("status", "unknown"),
                "ip": data.get("ip", "unknown")
            })
        return {
            "list": servers,
            "total": len(servers)
        }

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
