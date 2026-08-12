"""
Générateur de graphiques - Crée des visualisations temporelles avec matplotlib
"""
import io
import logging
from datetime import datetime

import matplotlib
matplotlib.use("Agg")  # Backend non-interactif pour serveur
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.gridspec import GridSpec

logger = logging.getLogger(__name__)

# Palette de couleurs
COLORS = {
    "cpu": "#FF6B6B",
    "memory": "#4ECDC4",
    "swap": "#45B7D1",
    "disk": "#96CEB4",
    "load": "#FFEAA7",
    "net_rx": "#74B9FF",
    "net_tx": "#A29BFE",
    "disk_read": "#55E6C1",
    "disk_write": "#F8A5C2",
    "grid": "#2D3436",
    "bg": "#1A1A2E",
    "text": "#DFE6E9",
    "title": "#FFFFFF",
}

# Style global
plt.rcParams.update({
    "figure.facecolor": COLORS["bg"],
    "axes.facecolor": COLORS["bg"],
    "axes.edgecolor": "#333355",
    "axes.labelcolor": COLORS["text"],
    "xtick.color": COLORS["text"],
    "ytick.color": COLORS["text"],
    "text.color": COLORS["text"],
    "font.size": 9,
    "figure.dpi": 100,
})


def _format_timestamp(ts_str: str) -> datetime:
    """Parse une chaîne ISO en datetime"""
    try:
        return datetime.fromisoformat(ts_str)
    except (ValueError, TypeError):
        return datetime.now()


def _setup_axis(ax, xlabel="", ylabel="", ylim=None, yfmt=None):
    """Configure un axe avec le style sombre"""
    ax.set_xlabel(xlabel, color=COLORS["text"], fontsize=8)
    ax.set_ylabel(ylabel, color=COLORS["text"], fontsize=8)
    ax.tick_params(axis="both", labelsize=7)
    ax.grid(True, alpha=0.15, color=COLORS["grid"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#333355")
    ax.spines["bottom"].set_color("#333355")
    if ylim:
        ax.set_ylim(ylim)
    if yfmt:
        ax.yaxis.set_major_formatter(yfmt)


def _format_bytes_label(bytes_val) -> str:
    """Format bytes en chaîne lisible"""
    if bytes_val is None:
        return "N/A"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(bytes_val) < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} PB"


def generate_overview_chart(history: list, server_name: str, hours: int = 24) -> bytes:
    """
    Génère un graphique d'aperçu avec CPU, RAM, Swap, Load sur 4 sous-graphiques.
    Retourne les données PNG en bytes.
    """
    if not history or len(history) < 2:
        return _generate_empty_chart(server_name, "Données insuffisantes")

    timestamps = [_format_timestamp(h["timestamp"]) for h in history]
    cpu_data = [h.get("cpu_percent") or 0 for h in history]
    mem_data = [h.get("memory_percent") or 0 for h in history]
    swap_data = [h.get("swap_percent") or 0 for h in history]
    load_data = [h.get("load_1m") or 0 for h in history]

    fig = plt.figure(figsize=(14, 10), facecolor=COLORS["bg"])
    gs = GridSpec(4, 1, figure=fig, hspace=0.35, top=0.92, bottom=0.06, left=0.12, right=0.92)

    # Titre principal
    fig.suptitle(f"📊 {server_name} — Aperçu ({hours}h)", fontsize=14, fontweight="bold",
                 color=COLORS["title"], y=0.96)

    # CPU
    ax1 = fig.add_subplot(gs[0])
    _setup_axis(ax1, ylim=(-2, 105), ylabel="CPU %")
    ax1.fill_between(timestamps, cpu_data, alpha=0.3, color=COLORS["cpu"])
    ax1.plot(timestamps, cpu_data, color=COLORS["cpu"], linewidth=1.5)
    avg = sum(cpu_data) / len(cpu_data)
    ax1.axhline(avg, color=COLORS["cpu"], linestyle="--", alpha=0.5, label=f"Moy: {avg:.1f}%")
    ax1.legend(fontsize=7, loc="upper left")
    ax1.set_title("🔥 CPU", fontsize=10, color=COLORS["cpu"], fontweight="bold")

    # Memory
    ax2 = fig.add_subplot(gs[1])
    _setup_axis(ax2, ylim=(-2, 105), ylabel="RAM %")
    ax2.fill_between(timestamps, mem_data, alpha=0.3, color=COLORS["memory"])
    ax2.plot(timestamps, mem_data, color=COLORS["memory"], linewidth=1.5)
    avg = sum(mem_data) / len(mem_data)
    ax2.axhline(avg, color=COLORS["memory"], linestyle="--", alpha=0.5, label=f"Moy: {avg:.1f}%")
    ax2.legend(fontsize=7, loc="upper left")
    ax2.set_title("💾 RAM", fontsize=10, color=COLORS["memory"], fontweight="bold")

    # Swap
    ax3 = fig.add_subplot(gs[2])
    _setup_axis(ax3, ylim=(-2, 105), ylabel="Swap %")
    ax3.fill_between(timestamps, swap_data, alpha=0.3, color=COLORS["swap"])
    ax3.plot(timestamps, swap_data, color=COLORS["swap"], linewidth=1.5)
    avg = sum(swap_data) / len(swap_data)
    ax3.axhline(avg, color=COLORS["swap"], linestyle="--", alpha=0.5, label=f"Moy: {avg:.1f}%")
    ax3.legend(fontsize=7, loc="upper left")
    ax3.set_title("🔄 Swap", fontsize=10, color=COLORS["swap"], fontweight="bold")

    # Load
    ax4 = fig.add_subplot(gs[3])
    _setup_axis(ax4, ylabel="Load 1m")
    ax4.fill_between(timestamps, load_data, alpha=0.3, color=COLORS["load"])
    ax4.plot(timestamps, load_data, color=COLORS["load"], linewidth=1.5)
    avg = sum(load_data) / len(load_data)
    ax4.axhline(avg, color=COLORS["load"], linestyle="--", alpha=0.5, label=f"Moy: {avg:.2f}")
    ax4.legend(fontsize=7, loc="upper left")
    ax4.set_title("⚡ Load Average", fontsize=10, color=COLORS["load"], fontweight="bold")

    # Format des dates sur l'axe X
    for ax in [ax1, ax2, ax3, ax4]:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf.getvalue()


def generate_memory_chart(history: list, server_name: str, hours: int = 24) -> bytes:
    """
    Génère un graphique détaillé de la mémoire (usage en Go + pourcentage).
    """
    if not history or len(history) < 2:
        return _generate_empty_chart(server_name, "Données insuffisantes")

    timestamps = [_format_timestamp(h["timestamp"]) for h in history]
    mem_used_gb = [(h.get("memory_used") or 0) / (1024 ** 3) for h in history]
    mem_total_gb = [(h.get("memory_total") or 0) / (1024 ** 3) for h in history]
    mem_pct = [h.get("memory_percent") or 0 for h in history]

    fig, ax1 = plt.subplots(figsize=(14, 5), facecolor=COLORS["bg"])
    fig.suptitle(f"💾 {server_name} — Mémoire ({hours}h)", fontsize=14, fontweight="bold",
                 color=COLORS["title"], y=1.05)

    # Axe gauche: Go
    ax1.set_color(COLORS["memory"])
    ax1.fill_between(timestamps, mem_used_gb, alpha=0.3, color=COLORS["memory"])
    ax1.plot(timestamps, mem_used_gb, color=COLORS["memory"], linewidth=1.5, label="Utilisé")
    if mem_total_gb[0] > 0:
        ax1.axhline(mem_total_gb[0], color="#FF7675", linestyle="--", alpha=0.5, label="Total")
    ax1.set_ylabel(f"Utilisé ({_format_bytes_label(mem_total_gb[0] * 1024**3) if mem_total_gb[0] else 'Go'})",
                   color=COLORS["memory"], fontsize=9)
    ax1.tick_params(axis="y", labelcolor=COLORS["memory"])
    ax1.grid(True, alpha=0.15, color=COLORS["grid"])
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.set_xlabel("")

    # Axe droit: %
    ax2 = ax1.twinx()
    ax2.set_color(COLORS["cpu"])
    ax2.plot(timestamps, mem_pct, color=COLORS["cpu"], linewidth=1.5, alpha=0.7, label="Pourcentage")
    ax2.set_ylabel("Pourcentage %", color=COLORS["cpu"], fontsize=9)
    ax2.tick_params(axis="y", labelcolor=COLORS["cpu"])
    ax2.set_ylim(0, 105)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # Légende combinée
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=7)

    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax1.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf.getvalue()


def generate_cpu_chart(history: list, server_name: str, hours: int = 24) -> bytes:
    """
    Génère un graphique CPU + Load Average.
    """
    if not history or len(history) < 2:
        return _generate_empty_chart(server_name, "Données insuffisantes")

    timestamps = [_format_timestamp(h["timestamp"]) for h in history]
    cpu_data = [h.get("cpu_percent") or 0 for h in history]
    load_data = [h.get("load_1m") or 0 for h in history]

    fig, ax1 = plt.subplots(figsize=(14, 5), facecolor=COLORS["bg"])
    fig.suptitle(f"🔥 {server_name} — CPU & Load ({hours}h)", fontsize=14, fontweight="bold",
                 color=COLORS["title"], y=1.05)

    # CPU %
    ax1.set_color(COLORS["cpu"])
    ax1.fill_between(timestamps, cpu_data, alpha=0.3, color=COLORS["cpu"])
    ax1.plot(timestamps, cpu_data, color=COLORS["cpu"], linewidth=1.5, label="CPU %")
    ax1.set_ylabel("CPU %", color=COLORS["cpu"], fontsize=9)
    ax1.tick_params(axis="y", labelcolor=COLORS["cpu"])
    ax1.set_ylim(0, 105)
    ax1.grid(True, alpha=0.15, color=COLORS["grid"])
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Load
    ax2 = ax1.twinx()
    ax2.set_color(COLORS["load"])
    ax2.plot(timestamps, load_data, color=COLORS["load"], linewidth=1.5, label="Load 1m")
    ax2.set_ylabel("Load 1m", color=COLORS["load"], fontsize=9)
    ax2.tick_params(axis="y", labelcolor=COLORS["load"])
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=7)

    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax1.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf.getvalue()


def generate_disk_chart(history: list, server_name: str, hours: int = 24) -> bytes:
    """
    Génère un graphique de l'utilisation des disques.
    """
    if not history or len(history) < 2:
        return _generate_empty_chart(server_name, "Données insuffisantes")

    timestamps = [_format_timestamp(h["timestamp"]) for h in history]
    disk_data = [h.get("disk_percent") or 0 for h in history]

    fig, ax = plt.subplots(figsize=(14, 4), facecolor=COLORS["bg"])
    fig.suptitle(f"💿 {server_name} — Disques ({hours}h)", fontsize=14, fontweight="bold",
                 color=COLORS["title"], y=1.08)

    ax.fill_between(timestamps, disk_data, alpha=0.3, color=COLORS["disk"])
    ax.plot(timestamps, disk_data, color=COLORS["disk"], linewidth=1.5)
    avg = sum(disk_data) / len(disk_data)
    ax.axhline(avg, color=COLORS["disk"], linestyle="--", alpha=0.5, label=f"Moy: {avg:.1f}%")
    ax.set_ylim(0, 105)
    ax.set_ylabel("Utilisation %", color=COLORS["text"], fontsize=9)
    ax.grid(True, alpha=0.15, color=COLORS["grid"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(fontsize=7, loc="upper left")

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf.getvalue()


def generate_comparison_chart(histories: dict, hours: int = 24) -> bytes:
    """
    Génère un graphique comparant CPU et RAM de plusieurs serveurs.
    histories = {"Proxmox": [...], "Dokploy": [...], "Synology": [...]}
    """
    valid_servers = {k: v for k, v in histories.items() if v and len(v) >= 2}
    if not valid_servers:
        return _generate_empty_chart("Comparaison", "Aucune donnée disponible")

    server_emojis = {"Proxmox": "🖥️", "Dokploy": "🚀", "Synology": "🏠"}
    server_colors = {"Proxmox": COLORS["cpu"], "Dokploy": COLORS["memory"], "Synology": COLORS["swap"]}

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 7), facecolor=COLORS["bg"],
                                    gridspec_kw={"hspace": 0.35})
    fig.suptitle(f"📊 Comparaison serveurs — CPU & RAM ({hours}h)", fontsize=14,
                 fontweight="bold", color=COLORS["title"])

    # CPU
    for name, history in valid_servers.items():
        timestamps = [_format_timestamp(h["timestamp"]) for h in history]
        cpu_data = [h.get("cpu_percent") or 0 for h in history]
        color = server_colors.get(name, "#FFFFFF")
        emoji = server_emojis.get(name, "📌")
        ax1.plot(timestamps, cpu_data, color=color, linewidth=1.5, label=f"{emoji} {name}")
    ax1.set_ylabel("CPU %", color=COLORS["text"], fontsize=9)
    ax1.set_ylim(0, 105)
    ax1.grid(True, alpha=0.15, color=COLORS["grid"])
    ax1.legend(fontsize=7, loc="upper left")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.set_title("🔥 CPU", fontsize=11, fontweight="bold", color=COLORS["text"])

    # RAM
    for name, history in valid_servers.items():
        timestamps = [_format_timestamp(h["timestamp"]) for h in history]
        mem_data = [h.get("memory_percent") or 0 for h in history]
        color = server_colors.get(name, "#FFFFFF")
        emoji = server_emojis.get(name, "📌")
        ax2.plot(timestamps, mem_data, color=color, linewidth=1.5, label=f"{emoji} {name}")
    ax2.set_ylabel("RAM %", color=COLORS["text"], fontsize=9)
    ax2.set_ylim(0, 105)
    ax2.grid(True, alpha=0.15, color=COLORS["grid"])
    ax2.legend(fontsize=7, loc="upper left")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.set_title("💾 RAM", fontsize=11, fontweight="bold", color=COLORS["text"])

    for ax in [ax1, ax2]:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf.getvalue()


def _generate_empty_chart(server_name: str, message: str) -> bytes:
    """Génère un graphique vide avec un message"""
    fig, ax = plt.subplots(figsize=(14, 5), facecolor=COLORS["bg"])
    fig.suptitle(f"📊 {server_name}", fontsize=14, fontweight="bold",
                 color=COLORS["title"])
    ax.text(0.5, 0.5, message, ha="center", va="center", fontsize=14,
            color=COLORS["text"], transform=ax.transAxes)
    ax.axis("off")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf.getvalue()
