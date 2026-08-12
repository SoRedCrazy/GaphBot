"""
Formateurs d'embeds Discord pour les métriques
"""
import discord
from datetime import datetime


def get_color_for_percentage(percentage, warnings_at=70, critical_at=90):
    """Retourne la couleur Discord selon le pourcentage"""
    if percentage >= critical_at:
        return 0xFF0000  # Rouge
    elif percentage >= warnings_at:
        return 0xFFA500  # Orange
    return 0x00FF00  # Vert


def create_progress_bar(percentage, length=10):
    """Crée une barre de progression en emojis"""
    filled = round(length * percentage / 100)
    empty = length - filled
    return "█" * filled + "░" * empty + f" {percentage}%"


def create_proxmox_embed(metrics):
    """Crée un embed pour les métriques Proxmox"""
    if not metrics:
        return discord.Embed(
            title="❌ Proxmox - Erreur de connexion",
            description="Impossible de se connecter au serveur Proxmox",
            color=0xFF0000
        )

    cpu_pct = metrics["cpu"]["usage_percent"]
    mem_pct = metrics["memory"]["used_percent"]

    # Couleur basée sur la pire métrique
    color = get_color_for_percentage(max(cpu_pct, mem_pct))

    embed = discord.Embed(
        title="🖥️  Proxmox VE - Métriques",
        description=f"**Nœud:** `{metrics['node']}` | **Statut:** ✅ Online",
        color=color,
        timestamp=datetime.now()
    )

    embed.set_footer(
        text=f"Uptime: {metrics['uptime_human']} | Version: {metrics['version']}",
        icon_url="https://www.proxmox.com/en/media/images/proxmox-ve-logo_0.png"
    )

    # CPU
    embed.add_field(
        name="🔥 CPU",
        value=f"```{create_progress_bar(cpu_pct)}\n{metrics['cpu']['cores']} cœurs | Load: {metrics['cpu']['load']['1m']}```",
        inline=True
    )

    # RAM
    embed.add_field(
        name="💾 RAM",
        value=f"```{create_progress_bar(mem_pct)}\n{metrics['memory']['used_human']} / {metrics['memory']['total_human']}```",
        inline=True
    )

    # Swap
    swap_pct = metrics["swap"]["used_percent"]
    embed.add_field(
        name="🔄 Swap",
        value=f"```{create_progress_bar(swap_pct)}\n{swap_pct}% utilisé```",
        inline=True
    )

    # Disques
    if metrics["disks"]:
        disk_lines = []
        for disk in metrics["disks"][:5]:  # Max 5 disques
            disk_pct = round((disk["used"] / disk["total"] * 100) if disk["total"] > 0 else 0, 1)
            disk_lines.append(f"📀 {disk['dev']}: {create_progress_bar(disk_pct)}")
        embed.add_field(
            name="💿 Disques",
            value="```" + "\n".join(disk_lines) + "```",
            inline=False
        )

    # Réseau
    if metrics["network"]:
        net_lines = []
        for iface in metrics["network"][:3]:
            net_lines.append(f"🌐 {iface['name']}: {iface['ip']}")
        embed.add_field(
            name="🌍 Réseau",
            value="\n".join(net_lines),
            inline=False
        )

    # VMs & LXCs
    embed.add_field(
        name="📊 Résumé",
        value=f"```Disques: {len(metrics['disks'])} | Interfaces: {len(metrics['network'])}```",
        inline=False
    )

    return embed


def create_proxmox_vms_embed(vm_data):
    """Crée un embed pour les VMs et LXCs Proxmox"""
    if not vm_data:
        return discord.Embed(
            title="❌ Proxmox VMs - Erreur",
            description="Impossible de récupérer la liste des VMs",
            color=0xFF0000
        )

    embed = discord.Embed(
        title="🖥️  Proxmox - VMs & Conteneurs LXCs",
        color=0x5865F2,
        timestamp=datetime.now()
    )

    # Résumé
    embed.add_field(
        name="📊 Résumé",
        value=f"```✅ VMs: {vm_data['running_vms']}/{vm_data['total_vms']} en cours\n✅ LXCs: {vm_data['running_lxc']}/{vm_data['total_lxc']} en cours```",
        inline=False
    )

    # VMs
    if vm_data["vms"]:
        vm_lines = []
        for vm in vm_data["vms"][:10]:
            status_emoji = "🟢" if vm["status"] == "running" else "🔴"
            mem_pct = round((vm["mem"] / vm["maxmem"] * 100) if vm["maxmem"] > 0 else 0, 0)
            vm_lines.append(f"{status_emoji} **{vm['name']}** (ID: {vm['id']})\n   CPU: {vm['cpu']}% | RAM: {mem_pct}%")
        embed.add_field(
            name="🖥️  Machines Virtuelles",
            value="\n".join(vm_lines[:7]),
            inline=False
        )

    # LXCs
    if vm_data["lxc_containers"]:
        lxc_lines = []
        for lxc in vm_data["lxc_containers"][:10]:
            status_emoji = "🟢" if lxc["status"] == "running" else "🔴"
            mem_pct = round((lxc["mem"] / lxc["maxmem"] * 100) if lxc["maxmem"] > 0 else 0, 0)
            lxc_lines.append(f"{status_emoji} **{lxc['name']}** (ID: {lxc['id']})\n   CPU: {lxc['cpu']}% | RAM: {mem_pct}%")
        embed.add_field(
            name="📦 Conteneurs LXCs",
            value="\n".join(lxc_lines[:7]),
            inline=False
        )

    return embed


def create_dokploy_embed(metrics):
    """Crée un embed pour les métriques Dokploy"""
    if not metrics:
        return discord.Embed(
            title="❌ Dokploy - Erreur de connexion",
            description="Impossible de se connecter au serveur Dokploy",
            color=0xFF0000
        )

    apps = metrics.get("apps", {})
    containers = metrics.get("containers", {})

    # Couleur basée sur le statut
    all_running = apps.get("running", 0) == apps.get("total", 0)
    color = 0x00FF00 if all_running else 0xFFA500

    embed = discord.Embed(
        title="🚀 Dokploy - Métriques",
        description=f"**Serveur:** `{metrics['host']}` | **Statut:** ✅ Online",
        color=color,
        timestamp=datetime.now()
    )

    # Applications
    embed.add_field(
        name="📦 Applications",
        value=f"```Total: {apps.get('total', 0)}\nEn cours: {apps.get('running', 0)}\nArrêtées: {apps.get('total', 0) - apps.get('running', 0)}```",
        inline=True
    )

    # Containers
    embed.add_field(
        name="🐳 Containers",
        value=f"```Total: {containers.get('total', 0)}\nEn cours: {containers.get('running', 0)}\nArrêtés: {containers.get('total', 0) - containers.get('running', 0)}```",
        inline=True
    )

    # Volumes & Réseaux
    volumes = metrics.get("volumes", {})
    networks = metrics.get("networks", {})
    embed.add_field(
        name="💾 Stockage & Réseau",
        value=f"```Volumes: {volumes.get('total', 0)}\nRéseaux: {networks.get('total', 0)}```",
        inline=True
    )

    # Liste des apps
    if apps.get("list"):
        app_lines = []
        for app in apps["list"][:8]:
            status_emoji = "🟢" if app["status"] in ["running", "active"] else "🔴"
            app_lines.append(f"{status_emoji} **{app['name']}** ({app['type']})")
        embed.add_field(
            name="📋 Liste des Applications",
            value="\n".join(app_lines),
            inline=False
        )

    return embed


def create_synology_embed(metrics):
    """Crée un embed pour les métriques Synology"""
    if not metrics:
        return discord.Embed(
            title="❌ Synology - Erreur de connexion",
            description="Impossible de se connecter au NAS Synology",
            color=0xFF0000
        )

    # Couleur basée sur la température
    temp = metrics.get("temperature", {}).get("celsius", 0)
    temp_warning = metrics.get("temperature", {}).get("warning", False)
    if temp_warning or temp >= 70:
        color = 0xFF0000
    elif temp >= 60:
        color = 0xFFA500
    else:
        color = 0x00FF00

    embed = discord.Embed(
        title="🏠 Synology NAS - Métriques",
        description=f"**NAS:** `{metrics.get('model', 'N/A')}` | **Statut:** ✅ Online",
        color=color,
        timestamp=datetime.now()
    )

    embed.set_footer(
        text=f"Uptime: {metrics.get('uptime', 'N/A')} | {metrics.get('firmware', 'N/A')}"
    )

    # CPU
    cpu = metrics.get("cpu", {})
    cpu_info = f"{cpu.get('vendor', 'N/A')} {cpu.get('family', '')} {cpu.get('series', '')}".strip()
    embed.add_field(
        name="🔥 CPU",
        value=f"```{cpu_info}\n{cpu.get('cores', 0)} cœurs @ {cpu.get('clock_speed_mhz', 0)}MHz```",
        inline=True
    )

    # RAM
    mem = metrics.get("memory", {})
    embed.add_field(
        name="💾 RAM",
        value=f"```{mem.get('total_human', 'N/A')}\n{mem.get('total_mb', 0)} MB```",
        inline=True
    )

    # Température
    temp_emoji = "🟢" if temp < 50 else "🟡" if temp < 65 else "🔴"
    embed.add_field(
        name=f"{temp_emoji} Température",
        value=f"```{temp}°C\n{'⚠️ Warning' if temp_warning else '✅ Normal'}```",
        inline=True
    )

    # Docker
    docker = metrics.get("docker", {})
    if docker.get("available"):
        containers = docker.get("containers", {})
        embed.add_field(
            name="🐳 Docker",
            value=f"```{containers.get('running', 0)}/{containers.get('total', 0)} running```",
            inline=True
        )
        # Liste des containers
        container_lines = []
        for c in containers.get("list", [])[:5]:
            status_emoji = "🟢" if "running" in c.get("status", "").lower() else "🔴"
            container_lines.append(f"{status_emoji} {c.get('name', 'N/A')}")
        if container_lines:
            embed.add_field(
                name="📦 Containers",
                value="\n".join(container_lines),
                inline=False
            )
    else:
        embed.add_field(
            name="🐳 Docker",
            value=f"```❌ Non disponible\nPermissions limitées```",
            inline=True
        )

    # Heure
    embed.add_field(
        name="🕐 Heure",
        value=f"```{metrics.get('time', 'N/A')}```",
        inline=False
    )

    return embed


def create_dashboard_embed(proxmox_metrics, dokploy_metrics, synology_metrics):
    """Crée un embed dashboard combiné pour tous les serveurs"""
    embed = discord.Embed(
        title="📊 Dashboard - Monitoring Serveurs",
        description="Vue d'ensemble de tous les serveurs",
        color=0x5865F2,
        timestamp=datetime.now()
    )

    # Proxmox
    if proxmox_metrics:
        cpu = proxmox_metrics["cpu"]["usage_percent"]
        mem = proxmox_metrics["memory"]["used_percent"]
        uptime = proxmox_metrics.get("uptime_human", "N/A")
        disk_count = len(proxmox_metrics.get("disks", []))
        status = "🟢" if max(cpu, mem) < 70 else "🟡" if max(cpu, mem) < 90 else "🔴"
        embed.add_field(
            name=f"{status} Proxmox VE",
            value=f"```🔥 CPU: {create_progress_bar(cpu)}\n💾 RAM: {create_progress_bar(mem)}\n🔄 Uptime: {uptime}\n💿 Disques: {disk_count}```",
            inline=True
        )
    else:
        embed.add_field(
            name="🔴 Proxmox VE",
            value="```❌ Hors ligne```",
            inline=True
        )

    # Dokploy
    if dokploy_metrics:
        cpu = dokploy_metrics.get("cpu", {}).get("usage_percent", 0)
        mem = dokploy_metrics.get("memory", {}).get("used_percent", 0)
        disk = dokploy_metrics.get("disk", {}).get("used_percent", 0)
        apps = dokploy_metrics.get("apps", {})
        containers = dokploy_metrics.get("containers", {})
        status = "🟢" if max(cpu, mem) < 70 else "🟡" if max(cpu, mem) < 90 else "🔴"
        embed.add_field(
            name=f"{status} Dokploy",
            value=f"```🔥 CPU: {create_progress_bar(cpu)}\n💾 RAM: {create_progress_bar(mem)}\n💿 Disk: {create_progress_bar(disk)}\n📦 Apps: {apps.get('running', 0)}/{apps.get('total', 0)}```",
            inline=True
        )
    else:
        embed.add_field(
            name="🔴 Dokploy",
            value="```❌ Hors ligne```",
            inline=True
        )

    # Synology
    if synology_metrics:
        cpu = synology_metrics.get("cpu", {}).get("usage_percent", 0)
        mem = synology_metrics.get("memory", {}).get("used_percent", 0)
        disk = synology_metrics.get("disk", {}).get("used_percent", 0)
        temp = synology_metrics.get("temperature", {}).get("celsius", 0)
        uptime = synology_metrics.get("uptime", "N/A")
        # uptime est maintenant une string directement (ex: "103:45:03")
        if isinstance(uptime, dict):
            uptime = uptime.get("human", uptime.get("uptime", "N/A"))
        status = "🟢" if temp < 60 else "🟡" if temp < 70 else "🔴"
        model = synology_metrics.get("model", "N/A")
        embed.add_field(
            name=f"{status} Synology NAS",
            value=f"```{model}\n🔥 CPU: {create_progress_bar(cpu)}\n💾 RAM: {create_progress_bar(mem)}\n💿 Disk: {create_progress_bar(disk)}\n🌡️  Temp: {temp}°C | Uptime: {uptime}```",
            inline=True
        )
    else:
        embed.add_field(
            name="🔴 Synology NAS",
            value="```❌ Hors ligne```",
            inline=True
        )

    embed.set_footer(text="Dernière mise à jour")
    return embed


def create_alert_embed(server_name, metric_name, value, threshold, unit="%"):
    """Crée un embed d'alerte"""
    embed = discord.Embed(
        title="🚨 Alerte - Seuil dépassé",
        description=f"**Serveur:** {server_name}\n**Métrique:** {metric_name}\n**Valeur:** {value}{unit}\n**Seuil:** {threshold}{unit}",
        color=0xFF0000,
        timestamp=datetime.now()
    )
    embed.set_footer(text="Action requise")
    return embed


def create_status_embed(connectors_status):
    """Crée un embed de statut des connecteurs"""
    embed = discord.Embed(
        title="🔌 Statut des Connecteurs",
        color=0x5865F2,
        timestamp=datetime.now()
    )

    for name, status in connectors_status.items():
        emoji = "🟢" if status else "🔴"
        embed.add_field(
            name=f"{emoji} {name}",
            value="✅ Connecté" if status else "❌ Déconnecté",
            inline=True
        )

    return embed
