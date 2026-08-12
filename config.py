"""
Configuration centrale du bot - Charge les variables d'environnement
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Discord
DISCORD_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
DISCORD_CHANNEL_ID = int(os.getenv("DISCORD_CHANNEL_ID", "0"))

# Proxmox
PROXMOX_HOST = os.getenv("PROXMOX_HOST", "https://192.168.1.100:8006").rstrip("/")
PROXMOX_USER = os.getenv("PROXMOX_USER", "root@pam")
PROXMOX_PASSWORD = os.getenv("PROXMOX_PASSWORD", "")
PROXMOX_VERIFY_SSL = os.getenv("PROXMOX_VERIFY_SSL", "false").lower() == "true"

# Dokploy
DOKPLOY_HOST = os.getenv("DOKPLOY_HOST", "http://192.168.1.101:3000").rstrip("/")
DOKPLOY_API_KEY = os.getenv("DOKPLOY_API_KEY", "")
DOKPLOY_SSH_HOST = os.getenv("DOKPLOY_SSH_HOST", "")
DOKPLOY_SSH_PORT = int(os.getenv("DOKPLOY_SSH_PORT", "22"))
DOKPLOY_SSH_USER = os.getenv("DOKPLOY_SSH_USER", "")
DOKPLOY_SSH_PASSWORD = os.getenv("DOKPLOY_SSH_PASSWORD", "")

# Synology
SYNOLOGY_HOST = os.getenv("SYNOLOGY_HOST", "https://192.168.1.102:5001").rstrip("/")
SYNOLOGY_USER = os.getenv("SYNOLOGY_USER", "")
SYNOLOGY_PASSWORD = os.getenv("SYNOLOGY_PASSWORD", "")
SYNOLOGY_SSH_HOST = os.getenv("SYNOLOGY_SSH_HOST", "")
SYNOLOGY_SSH_PORT = int(os.getenv("SYNOLOGY_SSH_PORT", "22"))
SYNOLOGY_SSH_USER = os.getenv("SYNOLOGY_SSH_USER", "")
SYNOLOGY_SSH_PASSWORD = os.getenv("SYNOLOGY_SSH_PASSWORD", "")

# Configuration générale
REFRESH_INTERVAL = int(os.getenv("REFRESH_INTERVAL", "30"))
BOT_PREFIX = os.getenv("BOT_PREFIX", "!")


def validate_config():
    """Valide que les configurations essentielles sont présentes"""
    errors = []
    if not DISCORD_TOKEN:
        errors.append("⚠️  DISCORD_BOT_TOKEN est requis")
    if not DISCORD_CHANNEL_ID:
        errors.append("⚠️  DISCORD_CHANNEL_ID est requis")
    return errors
