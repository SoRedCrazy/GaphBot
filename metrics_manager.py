"""
Gestionnaire de métriques - Collecte et met en cache les données
"""
import asyncio
import logging
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MetricsManager:
    """Gère la collecte et le cache des métriques"""

    def __init__(self, connectors):
        self.connectors = connectors
        self._cache = {}
        self._last_update = None
        self._cache_ttl = timedelta(seconds=5)  # Cache de 5 secondes

    def get_all_metrics(self):
        """Retourne toutes les métriques en cache"""
        return self._cache.copy()

    def get_metrics(self, server_type):
        """Retourne les métriques d'un serveur spécifique"""
        if self._last_update and datetime.now() - self._last_update < self._cache_ttl:
            return self._cache.get(server_type)
        return None

    async def refresh_all(self):
        """Rafraîchit toutes les métriques"""
        logger.info("🔄 Rafraîchissement des métriques...")
        self._last_update = datetime.now()

        # Proxmox
        try:
            proxmox = self.connectors["proxmox"]
            if proxmox.connect():
                self._cache["proxmox"] = proxmox.get_node_metrics()
                logger.info("✅ Proxmox: métriques collectées")
            else:
                self._cache["proxmox"] = None
                logger.warning(f"❌ Proxmox: {proxmox.last_error}")
        except Exception as e:
            self._cache["proxmox"] = None
            logger.error(f"❌ Proxmox erreur: {e}")

        # Dokploy
        try:
            dokploy = self.connectors["dokploy"]
            if dokploy.connect():
                self._cache["dokploy"] = dokploy.get_server_metrics()
                logger.info("✅ Dokploy: métriques collectées")
            else:
                self._cache["dokploy"] = None
                logger.warning(f"❌ Dokploy: {dokploy.last_error}")
        except Exception as e:
            self._cache["dokploy"] = None
            logger.error(f"❌ Dokploy erreur: {e}")

        # Synology
        try:
            synology = self.connectors["synology"]
            if synology.connect():
                self._cache["synology"] = synology.get_system_metrics()
                # Docker info si disponible
                docker_info = synology.get_docker_info()
                if docker_info:
                    self._cache["synology"]["docker"] = docker_info
                logger.info("✅ Synology: métriques collectées")
            else:
                self._cache["synology"] = None
                logger.warning(f"❌ Synology: {synology.last_error}")
        except Exception as e:
            self._cache["synology"] = None
            logger.error(f"❌ Synology erreur: {e}")

        logger.info(f"📊 Mise à jour terminée à {self._last_update.strftime('%H:%M:%S')}")

    async def periodic_refresh(self, interval_seconds):
        """Boucle de rafraîchissement périodique"""
        while True:
            try:
                await self.refresh_all()
            except Exception as e:
                logger.error(f"❌ Erreur lors du rafraîchissement: {e}")
            await asyncio.sleep(interval_seconds)
