"""
Bot Discord de Monitoring Serveurs
Collecte et affiche les métriques de Proxmox, Dokploy et Synology en temps réel
"""
import discord
from discord import app_commands
import asyncio
import logging
import sys
import os
from datetime import datetime

from config import (
    DISCORD_TOKEN,
    DISCORD_CHANNEL_ID,
    PROXMOX_HOST, PROXMOX_USER, PROXMOX_PASSWORD, PROXMOX_VERIFY_SSL,
    DOKPLOY_HOST, DOKPLOY_API_KEY,
    SYNOLOGY_HOST, SYNOLOGY_USER, SYNOLOGY_PASSWORD,
    REFRESH_INTERVAL,
    validate_config
)
from connectors import ProxmoxConnector, DokployConnector, SynologyConnector
from metrics_manager import MetricsManager
from formatters import create_dashboard_embed

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


class MonitoringBot(discord.Client):
    """Bot Discord pour le monitoring des serveurs"""

    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.messages = True
        super().__init__(intents=intents)
        self.connectors = {}
        self.metrics_manager = None
        self.dashboard_message = None

    async def setup_hook(self):
        """Initialisation du bot"""
        logger.info("🔧 Initialisation du bot...")

        # Initialiser les connecteurs
        self.connectors = {
            "proxmox": ProxmoxConnector(
                host=PROXMOX_HOST,
                user=PROXMOX_USER,
                password=PROXMOX_PASSWORD,
                verify_ssl=PROXMOX_VERIFY_SSL
            ),
            "dokploy": DokployConnector(
                host=DOKPLOY_HOST,
                api_key=DOKPLOY_API_KEY
            ),
            "synology": SynologyConnector(
                host=SYNOLOGY_HOST,
                user=SYNOLOGY_USER,
                password=SYNOLOGY_PASSWORD
            )
        }

        # Initialiser le gestionnaire de métriques
        self.metrics_manager = MetricsManager(self.connectors)

        # Configurer les commandes
        tree = discord.app_commands.CommandTree(self)

        # Dashboard
        @tree.command(name="dashboard", description="📊 Vue d'ensemble de tous les serveurs")
        async def dashboard(interaction: discord.Interaction):
            await interaction.response.defer()
            metrics = self.metrics_manager.get_all_metrics()
            embed = create_dashboard_embed(
                metrics.get("proxmox"),
                metrics.get("dokploy"),
                metrics.get("synology")
            )
            await interaction.followup.send(embed=embed)

        # Status
        @tree.command(name="status", description="🔌 Statut des connecteurs")
        async def status(interaction: discord.Interaction):
            await interaction.response.defer()
            status_dict = {
                "Proxmox": self.connectors["proxmox"].is_connected,
                "Dokploy": self.connectors["dokploy"].is_connected,
                "Synology": self.connectors["synology"].is_connected
            }
            embed = discord.Embed(
                title="🔌 Statut des Connecteurs",
                color=0x5865F2,
                timestamp=datetime.now()
            )
            for name, connected in status_dict.items():
                emoji = "🟢" if connected else "🔴"
                embed.add_field(
                    name=f"{emoji} {name}",
                    value="✅ Connecté" if connected else "❌ Déconnecté",
                    inline=True
                )
            await interaction.followup.send(embed=embed)

        # Proxmox
        @tree.command(name="proxmox", description="🖥️  Métriques Proxmox VE")
        @app_commands.describe(with_vms="Inclure les VMs et LXCs")
        async def proxmox(interaction: discord.Interaction, with_vms: bool = False):
            await interaction.response.defer()
            self.connectors["proxmox"].connect()
            metrics = self.connectors["proxmox"].get_node_metrics()

            from formatters import create_proxmox_embed, create_proxmox_vms_embed
            embed = create_proxmox_embed(metrics)
            await interaction.followup.send(embed=embed)

            if with_vms:
                vm_data = self.connectors["proxmox"].get_vms()
                vm_embed = create_proxmox_vms_embed(vm_data)
                await interaction.followup.send(embed=vm_embed)

        # Proxmox VMs
        @tree.command(name="proxmox-vms", description="📦 VMs et LXCs Proxmox")
        async def proxmox_vms(interaction: discord.Interaction):
            await interaction.response.defer()
            self.connectors["proxmox"].connect()
            vm_data = self.connectors["proxmox"].get_vms()
            from formatters import create_proxmox_vms_embed
            embed = create_proxmox_vms_embed(vm_data)
            await interaction.followup.send(embed=embed)

        # Dokploy
        @tree.command(name="dokploy", description="🚀 Métriques Dokploy")
        async def dokploy(interaction: discord.Interaction):
            await interaction.response.defer()
            self.connectors["dokploy"].connect()
            metrics = self.connectors["dokploy"].get_server_metrics()
            from formatters import create_dokploy_embed
            embed = create_dokploy_embed(metrics)
            await interaction.followup.send(embed=embed)

        # Synology
        @tree.command(name="synology", description="🏠 Métriques Synology NAS")
        @app_commands.describe(with_docker="Inclure les infos Docker")
        async def synology(interaction: discord.Interaction, with_docker: bool = False):
            await interaction.response.defer()
            self.connectors["synology"].connect()
            metrics = self.connectors["synology"].get_system_metrics()

            if with_docker:
                docker_info = self.connectors["synology"].get_docker_info()
                if docker_info:
                    metrics["docker"] = docker_info

            from formatters import create_synology_embed
            embed = create_synology_embed(metrics)
            await interaction.followup.send(embed=embed)

        # Refresh
        @tree.command(name="refresh", description="🔄 Force une mise à jour des métriques")
        async def refresh(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            await self.metrics_manager.refresh_all()
            await interaction.followup.send("✅ Métriques rafraîchies!", ephemeral=True)

        # Help
        @tree.command(name="help", description="❓ Affiche l'aide")
        async def help_cmd(interaction: discord.Interaction):
            embed = discord.Embed(
                title="🤖 Monitoring Bot - Aide",
                description="Commandes disponibles:",
                color=0x5865F2,
                timestamp=datetime.now()
            )
            cmds = [
                ("`/dashboard`", "📊 Vue d'ensemble de tous les serveurs"),
                ("`/status`", "🔌 Statut des connecteurs"),
                ("`/proxmox`", "🖥️  Métriques Proxmox VE"),
                ("`/proxmox-vms`", "📦 VMs et LXCs Proxmox"),
                ("`/dokploy`", "🚀 Métriques Dokploy"),
                ("`/synology`", "🏠 Métriques Synology NAS"),
                ("`/refresh`", "🔄 Force une mise à jour"),
                ("`/help`", "❓ Cette aide"),
            ]
            for cmd, desc in cmds:
                embed.add_field(name=cmd, value=desc, inline=False)
            embed.set_footer(text=f"Mise à jour auto toutes les {REFRESH_INTERVAL}s")
            await interaction.response.send_message(embed=embed)

        # Sync commands
        await tree.sync()
        logger.info("✅ Commandes synchronisées")

    async def on_ready(self):
        """Quand le bot est prêt"""
        logger.info(f"✅ Bot connecté en tant que {self.user}")
        logger.info(f"🆔 ID: {self.user.id}")
        logger.info(f"🌐 Serveurs: {len(self.guilds)}")

        # Nettoyer le canal du dashboard (supprime TOUS les messages dashboard existants)
        await self._clear_dashboard_channel()

        # Premier refresh des métriques
        await self.metrics_manager.refresh_all()

        # Démarrer la mise à jour automatique du dashboard
        asyncio.create_task(self._update_dashboard_loop())

    async def _clear_dashboard_channel(self):
        """Supprime TOUS les messages dashboard du bot dans le canal au démarrage"""
        channel = self.get_channel(DISCORD_CHANNEL_ID)
        if not channel:
            logger.warning(f"⚠️  Channel {DISCORD_CHANNEL_ID} non trouvé")
            return

        try:
            deleted_count = 0
            async for msg in channel.history(limit=100):
                if msg.author == self.user:
                    try:
                        await msg.delete()
                        deleted_count += 1
                    except (discord.NotFound, discord.Forbidden):
                        pass
            logger.info(f"🧹 {deleted_count} message(s) du bot supprimé(s) dans #{channel.name}")
            # Petit délai pour être sûr que tout est nettoyé avant de créer le nouveau
            await asyncio.sleep(1)
        except Exception as e:
            logger.error(f"❌ Erreur lors du nettoyage du canal: {e}")

    async def _update_dashboard_loop(self):
        """Boucle de mise à jour automatique du dashboard - un seul message"""
        channel = self.get_channel(DISCORD_CHANNEL_ID)

        if not channel:
            logger.warning(f"⚠️  Channel {DISCORD_CHANNEL_ID} non trouvé")
            return

        logger.info(f"📊 Dashboard activé dans #{channel.name}")

        # Créer le premier message dashboard
        metrics = self.metrics_manager.get_all_metrics()
        embed = self._build_full_dashboard_embed(metrics)
        self.dashboard_message = await channel.send(embed=embed)
        logger.info("📝 Message dashboard créé")

        # Boucle de mise à jour (édite toujours le même message)
        while True:
            await asyncio.sleep(REFRESH_INTERVAL)

            try:
                # Rafraîchir les métriques
                await self.metrics_manager.refresh_all()

                # Créer le nouvel embed
                metrics = self.metrics_manager.get_all_metrics()
                embed = self._build_full_dashboard_embed(metrics)

                # Éditer le message existant
                await self.dashboard_message.edit(embed=embed)

            except discord.NotFound:
                logger.warning("⚠️  Message dashboard perdu, recréation...")
                try:
                    metrics = self.metrics_manager.get_all_metrics()
                    embed = self._build_full_dashboard_embed(metrics)
                    self.dashboard_message = await channel.send(embed=embed)
                except Exception as e:
                    logger.error(f"❌ Erreur recréation dashboard: {e}")

            except discord.Forbidden:
                logger.error("❌ Permissions insuffisantes pour éditer le dashboard")
                break

            except Exception as e:
                logger.error(f"❌ Erreur dans la boucle dashboard: {e}")

    def _build_full_dashboard_embed(self, metrics):
        """Construit un embed dashboard complet avec tous les détails"""
        from formatters import (
            create_proxmox_embed,
            create_dokploy_embed,
            create_synology_embed,
            create_progress_bar,
            get_color_for_percentage
        )

        # Calculer le statut global
        online_count = sum(1 for v in metrics.values() if v is not None)
        total_count = len(metrics)

        if online_count == total_count:
            color = 0x00FF00
            status_emoji = "🟢"
        elif online_count > 0:
            color = 0xFFA500
            status_emoji = "🟡"
        else:
            color = 0xFF0000
            status_emoji = "🔴"

        embed = discord.Embed(
            title=f"{status_emoji} Dashboard - Monitoring Serveurs",
            description=f"**Serveurs en ligne:** {online_count}/{total_count} | **Mis à jour:** {datetime.now().strftime('%H:%M:%S')}",
            color=color,
            timestamp=datetime.now()
        )

        # === PROXMOX ===
        proxmox = metrics.get("proxmox")
        if proxmox:
            cpu = proxmox["cpu"]["usage_percent"]
            mem = proxmox["memory"]["used_percent"]
            cpu_bar = create_progress_bar(cpu)
            mem_bar = create_progress_bar(mem)
            embed.add_field(
                name="🖥️  Proxmox VE",
                value=f"```node: {proxmox['node']}\n🔥 CPU: {cpu_bar}\n💾 RAM: {mem_bar}\n🔄 Uptime: {proxmox['uptime_human']}\n💿 Disques: {len(proxmox['disks'])}```",
                inline=False
            )
        else:
            embed.add_field(
                name="🖥️  Proxmox VE",
                value="```❌ Hors ligne```",
                inline=False
            )

        # === DOKPLOY ===
        dokploy = metrics.get("dokploy")
        if dokploy:
            apps = dokploy.get("apps", {})
            containers = dokploy.get("containers", {})
            embed.add_field(
                name="🚀 Dokploy",
                value=f"```📦 Apps: {apps.get('running', 0)}/{apps.get('total', 0)}\n🐳 Containers: {containers.get('running', 0)}/{containers.get('total', 0)}\n💾 Volumes: {dokploy.get('volumes', {}).get('total', 0)}```",
                inline=False
            )
        else:
            embed.add_field(
                name="🚀 Dokploy",
                value="```❌ Hors ligne```",
                inline=False
            )

        # === SYNOLOGY ===
        synology = metrics.get("synology")
        if synology:
            # Nouvelle structure: uptime est une string, pas un dict
            # CPU et memory ont changé aussi
            model = synology.get("model", "N/A")
            uptime = synology.get("uptime", "N/A")
            if isinstance(uptime, dict):
                uptime = uptime.get("human", uptime.get("uptime", "N/A"))
            temp = synology.get("temperature", {}).get("celsius", 0)
            cpu_vendor = synology.get("cpu", {}).get("vendor", "N/A")
            cpu_cores = synology.get("cpu", {}).get("cores", 0)
            mem_total = synology.get("memory", {}).get("total_human", "N/A")
            embed.add_field(
                name="🏠 Synology NAS",
                value=f"```model: {model}\n🔥 CPU: {cpu_vendor} ({cpu_cores} cœurs)\n💾 RAM: {mem_total}\n🌡️  Temp: {temp}°C\n🔄 Uptime: {uptime}```",
                inline=False
            )
        else:
            embed.add_field(
                name="🏠 Synology NAS",
                value="```❌ Hors ligne```",
                inline=False
            )

        # Footer
        embed.set_footer(
            text=f"Rafraîchissement auto toutes les {REFRESH_INTERVAL}s | /dashboard pour plus de détails"
        )

        return embed

    async def on_message(self, message):
        """Gestion des messages classiques"""
        if message.author == self.user:
            return

        from config import BOT_PREFIX
        if message.content.startswith(BOT_PREFIX):
            command = message.content[len(BOT_PREFIX):].strip().lower()

            if command == "dashboard":
                metrics = self.metrics_manager.get_all_metrics()
                embed = create_dashboard_embed(
                    metrics.get("proxmox"),
                    metrics.get("dokploy"),
                    metrics.get("synology")
                )
                await message.channel.send(embed=embed)

            elif command == "status":
                status_dict = {
                    "Proxmox": self.connectors["proxmox"].is_connected,
                    "Dokploy": self.connectors["dokploy"].is_connected,
                    "Synology": self.connectors["synology"].is_connected
                }
                embed = discord.Embed(
                    title="🔌 Statut des Connecteurs",
                    color=0x5865F2
                )
                for name, connected in status_dict.items():
                    emoji = "🟢" if connected else "🔴"
                    embed.add_field(
                        name=f"{emoji} {name}",
                        value="✅ Connecté" if connected else "❌ Déconnecté",
                        inline=True
                    )
                await message.channel.send(embed=embed)

            elif command == "help":
                embed = discord.Embed(
                    title="🤖 Monitoring Bot - Aide",
                    description="Utilisez les commandes slash `/dashboard`, `/status`, `/proxmox`, `/dokploy`, `/synology`, `/refresh`, `/help`",
                    color=0x5865F2
                )
                await message.channel.send(embed=embed)


def main():
    """Point d'entrée principal"""
    # Validation de la config
    errors = validate_config()
    if errors:
        logger.error("❌ Erreurs de configuration:")
        for err in errors:
            logger.error(f"  {err}")
        logger.error("📝 Vérifiez votre fichier .env")
        sys.exit(1)

    # Création et démarrage du bot
    bot = MonitoringBot()

    try:
        logger.info("🚀 Démarrage du bot de monitoring...")
        bot.run(DISCORD_TOKEN)
    except KeyboardInterrupt:
        logger.info("👋 Arrêt du bot")
    except Exception as e:
        logger.error(f"❌ Erreur fatale: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()