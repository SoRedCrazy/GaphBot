# ============================================
# Discord Monitoring Bot - Dockerfile
# ============================================

# Image de base légère avec Python 3.14
FROM python:3.14-slim AS base

# Variables d'environnement
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Installer les dépendances système nécessaires
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    openssh-client \
    sshpass \
    && rm -rf /var/lib/apt/lists/*

# Créer un utilisateur non-root pour la sécurité
RUN groupadd -r botuser && useradd -r -g botuser -d /app -s /sbin/nologin botuser

# Définir le répertoire de travail
WORKDIR /app

# Copier et installer les dépendances Python en premier (meilleure utilisation du cache Docker)
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Créer le dossier de données pour la base SQLite
RUN mkdir -p /data

# Copier le code source
COPY bot.py config.py formatters.py metrics_manager.py metrics_history.py commands.py ./
COPY connectors/ connectors/
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Changer les permissions
RUN chown -R botuser:botuser /app

# Point d'entrée (fixe les permissions du volume puis switch vers botuser)
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python3", "bot.py"]
