#!/bin/bash
set -e

# Fix permissions on /data directory (volumes are mounted as root)
chown -R botuser:botuser /data
chmod -R 755 /data

# Switch to botuser and run the command
exec su -s /bin/bash botuser -c "$@"
