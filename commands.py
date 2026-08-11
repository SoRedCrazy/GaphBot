"""
Commandes Discord slash commands pour le bot de monitoring
"""
import discord
from discord import app_commands
import asyncio
from datetime import datetime

from formatters import (
    create_proxmox_embed,
    create_proxmox_vms_embed,
    create_dokploy_embed,
    create_synology_embed,
    create_dashboard_embed,
    create_status_embed
)


class MonitoringCommands(discord.app_commands.CommandTree):
    """Commandes slash pour le bot de monitoring"""

    def __init__(self, bot, connectors, metrics_manager):
        self.bot = bot
        self.connectors = connectors
        self.metrics_manager = metrics_manager
        self._setup_commands()

    def _setup_commands(self):
        """Configure toutes les commandes slash"""
        # Commande principale: dashboard
        self.bot.tree.add_command(self.dashboard)

        # Commande de statut
        self.bot.tree.add_command(self.status)

        # Commandes par serveur
        self.bot.tree.add_command(self.proxmox)
        self.bot.tree.add_command(self.proxmox_vms)
        self.bot.tree.add_command(self.dokploy)
        self.bot.tree.add_command(self.synology)

        # Commande de rafraîchissement
        self.bot.tree.add_command(self.refresh)

        # Commande d'aide
        self.bot.tree.add_command(self.help_cmd)

    @app_commands.command(name="dashboard", description="Affiche le dashboard de tous les serveurs")
    async def dashboard(self, interaction: discord.Interaction):
        """Affiche le dashboard combiné"""
        await interaction.response.defer(ephemeral=False)

        metrics = self.metrics_manager.get_all_metrics()
        embed = create_dashboard_embed(
            metrics.get("proxmox"),
            metrics.get("dokploy"),
            metrics.get("synology")
        )

        await interaction.followup.send(embed=embed)

    @app_commands.command(name="status", description="Affiche le statut des connecteurs")
    async def status(self, interaction: discord.Interaction):
        """Affiche le statut de connexion des serveurs"""
        await interaction.response.defer(ephemeral=False)

        status = {
            "Proxmox": self.connectors["proxmox"].is_connected,
            "Dokploy": self.connectors["dokploy"].is_connected,
            "Synology": self.connectors["synology"].is_connected
        }

        embed = create_status_embed(status)
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="proxmox", description="Affiche les métriques Proxmox")
    @app_commands.describe(include_vms="Inclure les VMs et LXCs")
    async def proxmox(self, interaction: discord.Interaction, include_vms: bool = False):
        """Affiche les métriques Proxmox"""
        await interaction.response.defer(ephemeral=False)

        # Force un refresh
        self.connectors["proxmox"].connect()
        metrics = self.connectors["proxmox"].get_node_metrics()

        embed = create_proxmox_embed(metrics)
        await interaction.followup.send(embed=embed)

        if include_vms:
            vm_data = self.connectors["proxmox"].get_vms()
            vm_embed = create_proxmox_vms_embed(vm_data)
            await interaction.followup.send(embed=vm_embed)

    @app_commands.command(name="proxmox-vms", description="Affiche les VMs et LXCs Proxmox")
    async def proxmox_vms(self, interaction: discord.Interaction):
        """Affiche les VMs et LXCs Proxmox"""
        await interaction.response.defer(ephemeral=False)

        self.connectors["proxmox"].connect()
        vm_data = self.connectors["proxmox"].get_vms()
        embed = create_proxmox_vms_embed(vm_data)
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="dokploy", description="Affiche les métriques Dokploy")
    async def dokploy(self, interaction: discord.Interaction):
        """Affiche les métriques Dokploy"""
        await interaction.response.defer(ephemeral=False)

        self.connectors["dokploy"].connect()
        metrics = self.connectors["dokploy"].get_server_metrics()
        embed = create_dokploy_embed(metrics)
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="synology", description="Affiche les métriques Synology")
    @app_commands.describe(include_docker="Inclure les infos Docker")
    async def synology(self, interaction: discord.Interaction, include_docker: bool = False):
        """Affiche les métriques Synology"""
        await interaction.response.defer(ephemeral=False)

        self.connectors["synology"].connect()
        metrics = self.connectors["synology"].get_system_metrics()

        if include_docker:
            docker_info = self.connectors["synology"].get_docker_info()
            if docker_info:
                metrics["docker"] = docker_info

        embed = create_synology_embed(metrics)
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="refresh", description="Force une mise à jour des métriques")
    async def refresh(self, interaction: discord.Interaction):
        """Force une mise à jour immédiate des métriques"""
        await interaction.response.defer(ephemeral=True)

        # Lance le refresh en arrière-plan
        asyncio.create_task(self._do_refresh(interaction))

    async def _do_refresh(self, interaction: discord.Interaction):
        """Effectue le rafraîchissement"""
        try:
            await self.metrics_manager.refresh_all()
            await interaction.followup.send("✅ Métriques rafraîchies avec succès!", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Erreur lors du rafraîchissement: {str(e)}", ephemeral=True)

    @app_commands.command(name="help", description="Affiche l'aide du bot")
    async def help_cmd(self, interaction: discord.Interaction):
        """Affiche l'aide"""
        embed = discord.Embed(
            title="🤖 Monitoring Bot - Aide",
            description="Liste des commandes disponibles",
            color=0x5865F2,
            timestamp=datetime.now()
        )

        commands_list = [
            ("`/dashboard`", "📊 Vue d'ensemble de tous les serveurs"),
            ("`/status`", "🔌 Statut des connecteurs"),
            ("`/proxmox`", "🖥️  Métriques Proxmox VE"),
            ("`/proxmox-vms`", "📦 VMs et LXCs Proxmox"),
            ("`/dokploy`", "🚀 Métriques Dokploy"),
            ("`/synology`", "🏠 Métriques Synology NAS"),
            ("`/refresh`", "🔄 Force une mise à jour des métriques"),
            ("`/help`", "❓ Affiche cette aide"),
        ]

        for cmd, desc in commands_list:
            embed.add_field(name=cmd, value=desc, inline=False)

        embed.set_footer(text="Le bot met à jour automatiquement les métriques toutes les 30 secondes")
        await interaction.response.send_message(embed=embed)
