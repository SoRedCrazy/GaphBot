# 🤖 Bot Discord de Monitoring de Serveurs

Bot Discord professionnel pour surveiller les métriques de vos serveurs **Proxmox**, **Dokploy** et **Synology DSM**. Affiche des embeds colorés avec des barres de progression en temps réel.

## 📋 Fonctionnalités

- ✅ **Métriques en temps réel** : CPU, RAM, Disque, Réseau, Uptime
- ✅ **Embeds Discord colorés** : Vert (OK), Jaune (Avertissement), Rouge (Critique)
- ✅ **Barres de progression** visuelles avec caractères Unicode
- ✅ **Messages persistants** mis à jour automatiquement toutes les N secondes
- ✅ **Commandes slash** : `/metrics`, `/status`, `/server info`, `/refresh`, `/alert config`
- ✅ **Gestion d'erreurs robuste** avec notifications en cas de problème
- ✅ **Support multi-serveurs** pour chaque plateforme
- ✅ **Monitoring des VMs/LXCs** sur Proxmox
- ✅ **Monitoring des conteneurs** sur Dokploy
- ✅ **Températures** sur Synology DSM

## 🚀 Installation

### Prérequis

- Python 3.8+
- Un serveur Discord avec un bot créé (Portail des développeurs Discord)
- Accès API à vos serveurs Proxmox, Dokploy et/ou Synology

### Étapes

1. **Cloner le projet** (ou copier les fichiers) :
```bash
cd "/home/julien/Bureau/test dev"
```

2. **Créer un environnement virtuel** :
```bash
python3 -m venv venv
source venv/bin/activate
```

3. **Installer les dépendances** :
```bash
pip install -r requirements.txt
```

4. **Configurer les variables d'environnement** :
```bash
cp .env.example .env
```

5. **Éditer `.env`** et remplir vos identifiants :
```env
DISCORD_BOT_TOKEN=votre_token_bot_discord
DISCORD_CHANNEL_ID=votre_id_canal_discord
REFRESH_INTERVAL=60

# Proxmox (optionnel)
PROXMOX_HOST=https://votre-proxmox:8006
PROXMOX_USER=root@pam
PROXMOX_PASSWORD=votre_mot_de_passe
PROXMOX_VERIFY_SSL=false

# Dokploy (optionnel)
DOKPLOY_HOST=http://votre-dokploy:8080
DOKPLOY_API_KEY=votre_cle_api
DOKPLOY_SSH_HOST=192.168.x.x
DOKPLOY_SSH_PORT=22
DOKPLOY_SSH_USER=votre_utilisateur_ssh
DOKPLOY_SSH_PASSWORD=votre_mot_de_passe_ssh

# Synology (optionnel)
SYNOLOGY_HOST=https://votre-synology:5001
SYNOLOGY_USER=votre_utilisateur
SYNOLOGY_PASSWORD=votre_mot_de_passe
SYNOLOGY_SSH_HOST=192.168.x.x
SYNOLOGY_SSH_PORT=22
SYNOLOGY_SSH_USER=votre_utilisateur_ssh
SYNOLOGY_SSH_PASSWORD=votre_mot_de_passe_ssh
```

6. **Lancer le bot** :
```bash
python bot.py
```

## ⚙️ Configuration

### Variables d'environnement

| Variable | Description | Requis |
|----------|-------------|--------|
| `DISCORD_BOT_TOKEN` | Token du bot Discord | ✅ Oui |
| `DISCORD_CHANNEL_ID` | ID du canal pour les mises à jour | ✅ Oui |
| `REFRESH_INTERVAL` | Intervalle de rafraîchissement (secondes) | Non (défaut: 60) |
| `PROXMOX_HOST` | URL du serveur Proxmox | Non |
| `PROXMOX_USER` | Utilisateur Proxmox | Non |
| `PROXMOX_PASSWORD` | Mot de passe Proxmox | Non |
| `PROXMOX_VERIFY_SSL` | Vérifier le certificat SSL Proxmox | Non |
| `DOKPLOY_HOST` | URL du serveur Dokploy | Non |
| `DOKPLOY_API_KEY` | Clé API Dokploy | Non |
| `DOKPLOY_SSH_HOST` | Adresse IP SSH du serveur Dokploy | Non |
| `DOKPLOY_SSH_PORT` | Port SSH Dokploy (défaut: 22) | Non |
| `DOKPLOY_SSH_USER` | Utilisateur SSH Dokploy | Non |
| `DOKPLOY_SSH_PASSWORD` | Mot de passe SSH Dokploy | Non |
| `SYNOLOGY_HOST` | URL du serveur Synology | Non |
| `SYNOLOGY_USER` | Utilisateur Synology | Non |
| `SYNOLOGY_PASSWORD` | Mot de passe Synology | Non |
| `SYNOLOGY_SSH_HOST` | Adresse IP SSH du NAS Synology | Non |
| `SYNOLOGY_SSH_PORT` | Port SSH Synology (défaut: 22) | Non |
| `SYNOLOGY_SSH_USER` | Utilisateur SSH Synology | Non |
| `SYNOLOGY_SSH_PASSWORD` | Mot de passe SSH Synology | Non |


### Seuils d'alerte

Les seuils sont configurables dans `formatters.py` :
- **Vert** : < 70% utilisation
- **Jaune** : 70-90% utilisation
- **Rouge** : > 90% utilisation

## 📡 Commandes Slash

| Commande | Description |
|----------|-------------|
| `/metrics` | Affiche toutes les métriques des serveurs |
| `/status` | Affiche le statut rapide (OK/Warning/Critical) |
| `/server info <serveur>` | Affiche les détails d'un serveur spécifique |
| `/refresh` | Force un rafraîchissement immédiat des métriques |
| `/alert config` | Affiche la configuration actuelle des alertes |

## 📁 Structure du Projet

```
├── bot.py              # Point d'entrée principal
├── config.py           # Chargement et validation de la configuration
├── commands.py         # Commandes slash Discord
├── formatters.py       # Formatage des embeds Discord
├── requirements.txt    # Dépendances Python
├── .env.example        # Template de configuration
├── README.md           # Ce fichier
└── connectors/
    ├── __init__.py     # Package connectors
    ├── base.py         # Classe de base abstraite
    ├── proxmox.py      # Connecteur Proxmox
    ├── dokploy.py      # Connecteur Dokploy
    └── synology.py     # Connecteur Synology DSM
```

## 🔧 Dépannage

### Le bot ne se connecte pas
- Vérifiez que `DISCORD_BOT_TOKEN` est correct
- Assurez-vous que le bot a les permissions nécessaires sur le serveur Discord

### Erreur de connexion à un serveur
- Vérifiez les identifiants dans `.env`
- Assurez-vous que le serveur est accessible depuis la machine du bot
- Pour Proxmox, vérifiez que l'utilisateur a les permissions API

### Les commandes slash n'apparaissent pas
- Les commandes se registrent automatiquement au démarrage (peut prendre quelques minutes)
- Redémarrez le bot si nécessaire

## 📝 Licences

Projet créé pour monitoring personnel. Les bibliothèques utilisées ont leurs propres licences.
