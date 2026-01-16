# GitHub Workflows

Dieses Repository verwendet mehrere Workflows für Deployment, Validierung und Wartung.

## Workflows

### 1. `validate-stack.yml`
**Trigger:** Pull Requests, Push zu main, Manuell

Validiert die Stack-Konfiguration bevor Änderungen merged werden:
- ✅ Docker Compose Syntax
- ✅ ChromaDB Konfiguration (Memory/CPU Limits)
- ✅ Environment Variables
- ✅ Security Scan

**Usage:**
```bash
# Automatisch bei PR/Push
# Oder manuell über GitHub Actions UI
```

### 2. `chromadb-health.yml`
**Trigger:** Alle 6 Stunden, Manuell

ChromaDB Health Monitoring und Wartung:
- ✅ Health Check (API, Memory, CPU, Disk)
- 💾 Backup (mit 7-Tage Rotation)
- ♻️ Restore (von letztem Backup)
- 🔧 Optimize (Memory Flush, Restart)

**Usage:**
```bash
# Manuell über GitHub Actions UI:
# Action: health-check | backup | restore | optimize
```

**Automatische Health Checks:**
- Läuft alle 6 Stunden
- Bei Fehler wird Status geloggt
- Erweitere um Notifications (Slack/Discord)

### 3. `deploy-production.yml`
**Trigger:** Nur Manuell (workflow_dispatch)

Deployment des kompletten Stacks auf Production VPS:
- 📦 Package erstellen
- 📤 Upload zum Server
- 💾 Pre-Deployment Backup
- 🚀 Rolling Deployment
- 🔍 Health Checks
- 📊 Resource Monitoring

**Usage:**
```bash
# Über GitHub Actions UI:
# - Ohne Validation (nur bei Notfall): skip_validation = true
```

### 4. `terraform-infrastructure.yml`
**Trigger:** Nur Manuell

Terraform Infrastructure Management:
- 🏗️ Plan - Zeigt geplante Änderungen
- ✅ Apply - Erstellt Infrastruktur
- 💥 Destroy - Entfernt Infrastruktur

**Usage:**
```bash
# Über GitHub Actions UI:
# Action: plan | apply | destroy
```

## Deployment Flow
```
1. Code ändern
   ↓
2. PR erstellen
   ↓
3. validate-stack.yml läuft automatisch
   ↓
4. PR mergen zu main
   ↓
5. Manuell: terraform-infrastructure.yml (bei Bedarf)
   ↓
6. Manuell: deploy-production.yml
   ↓
7. Automatisch: chromadb-health.yml (alle 6h)
```

## Required Secrets

Konfiguriere folgende Secrets in GitHub Settings:
```bash
# VPS Access
VPS_HOST=<server-ip>
VPS_SSH_KEY=<private-ssh-key>

# Application Config
OLLAMA_MODEL=llama3.2
SECRET_KEY=<random-secret>
AUTH_USERNAME=<username>
AUTH_PASSWORD=<password>

# Hetzner (für Terraform)
HCLOUD_TOKEN=<hetzner-api-token>
```

## ChromaDB Memory Protection

Die Workflows stellen sicher, dass ChromaDB **immer** mit Resource Limits deployed wird:
```yaml
deploy:
  resources:
    limits:
      cpus: '0.90'    # 90% CPU wie gefordert
      memory: 2G      # Verhindert Memory-Crash
    reservations:
      cpus: '0.25'
      memory: 512M
```

## Monitoring

### Automatische Health Checks
- Alle 6 Stunden via `chromadb-health.yml`
- Checkt: API, Memory, CPU, Disk, Collections

### Manuelles Monitoring
```bash
# SSH zum Server
ssh root@$VPS_HOST

# Stack Status
cd /root/local-ollama-chatbot/scripts
docker compose ps

# Resource Usage
docker stats

# ChromaDB Health
docker exec chromadb curl http://localhost:8000/api/v1/heartbeat

# Logs
docker compose logs -f chromadb
```

## Troubleshooting

### ChromaDB crasht wegen Memory
```bash
# Über GitHub Actions:
# 1. chromadb-health.yml → Action: backup
# 2. deploy-production.yml → Re-deploy mit Limits
# 3. chromadb-health.yml → Action: restore
```

### Validation schlägt fehl
```bash
# Lokal testen:
cd scripts
./validate-stack.sh

# Häufige Probleme:
# - .env fehlt
# - Memory Limits nicht gesetzt
# - Docker Compose Syntax
```

### Deployment Timeout
```bash
# Services brauchen zu lange:
# 1. Checke Server Resources: free -h
# 2. Checke Docker Logs
# 3. Erhöhe Timeout in Workflow (aktuell 5 min)
```

## Best Practices

1. **Nie ohne Validation deployen**
   - `validate-stack.yml` muss grün sein

2. **Immer vor Deploy backup**
   - Workflow macht automatisch Pre-Deployment Backup

3. **Resource Limits nie entfernen**
   - ChromaDB braucht Memory Limit (2GB)
   - CPU Limit: 90% wie gefordert

4. **Regelmäßige Backups**
   - Manuell via `chromadb-health.yml` (Action: backup)
   - Retention: 7 Tage

## Erweiterungen

### Slack/Discord Notifications
```yaml
# In chromadb-health.yml hinzufügen:
- name: Send Notification
  if: failure()
  uses: 8398a7/action-slack@v3
  with:
    status: ${{ job.status }}
    webhook_url: ${{ secrets.SLACK_WEBHOOK }}
```

### Prometheus Monitoring
```yaml
# chromadb mit Metrics Exporter:
chromadb:
  environment:
    - CHROMA_METRICS_ENABLED=true
    - CHROMA_METRICS_PORT=9090
```
