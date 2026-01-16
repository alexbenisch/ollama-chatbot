# GitOps Deployment Guide

This guide explains how to set up automated GitOps-style deployment for the Local Ollama Chatbot using GitHub Actions.

## Overview

The GitOps workflow automatically deploys your chatbot to your VPS whenever you push changes to the `main` branch. This ensures your production environment always matches your repository state.

### Architecture

```
┌─────────────┐     Push to main      ┌──────────────┐
│  Developer  │ ─────────────────────▶│    GitHub    │
└─────────────┘                       │  Repository  │
                                      └──────┬───────┘
                                             │
                                             │ Trigger
                                             ▼
                                      ┌──────────────┐
                                      │GitHub Actions│
                                      │   Workflow   │
                                      └──────┬───────┘
                                             │
                                             │ SSH Deploy
                                             ▼
                                      ┌──────────────┐
                                      │ Hetzner VPS  │
                                      │  Production  │
                                      └──────────────┘
                                             │
                                             │ Runs
                                             ▼
                                      ┌──────────────┐
                                      │Docker Compose│
                                      │   Services   │
                                      └──────────────┘
```

## Prerequisites

1. **VPS Server** - Ubuntu 22.04 or newer (Hetzner, DigitalOcean, AWS EC2, etc.)
2. **GitHub Repository** - Your fork or clone of this repository
3. **SSH Access** - SSH key for deployment
4. **Domain (Optional)** - For HTTPS with Caddy

## Setup Instructions

### Step 1: Prepare Your Server

SSH into your VPS and run the server setup script:

```bash
# Download and run the setup script
curl -fsSL https://raw.githubusercontent.com/alexbenisch/local-ollama-chatbot/main/scripts/setup-server.sh -o setup-server.sh
sudo bash setup-server.sh
```

This script will:
- Install Docker and Docker Compose
- Create a deployment user
- Configure firewall (UFW)
- Optimize system settings
- Set up application directories

**Alternative: Manual Setup**

If you prefer manual setup:

```bash
# Update system
sudo apt-get update && sudo apt-get upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo apt-get install docker-compose-plugin

# Create deployment user
sudo useradd -m -s /bin/bash deploy
sudo usermod -aG docker deploy
sudo usermod -aG sudo deploy

# Create directories
sudo mkdir -p /opt/local-ollama-chatbot
sudo mkdir -p /opt/backups/chatbot
sudo chown -R deploy:deploy /opt/local-ollama-chatbot
```

### Step 2: Configure Server Environment

As the deployment user, set up the application:

```bash
# Switch to deployment user
su - deploy

# Clone repository
cd /opt/local-ollama-chatbot
git clone https://github.com/YOUR_USERNAME/local-ollama-chatbot.git .

# Configure environment
cd docker
cp .env.example .env
nano .env
```

Edit `.env` with your secure passwords and configuration:

```bash
# PostgreSQL Configuration
POSTGRES_USER=chatbot
POSTGRES_PASSWORD=your_secure_password_here
POSTGRES_DB=chatbot_db

# Ollama Configuration
OLLAMA_MODEL=llama3.1:8b

# FastAPI Configuration
SECRET_KEY=your_secret_key_32_chars_minimum
AUTH_USERNAME=chatbot
AUTH_PASSWORD=your_secure_auth_password
```

**Generate secure passwords:**
```bash
# For SECRET_KEY (32+ characters)
openssl rand -hex 32

# For passwords
openssl rand -base64 24
```

### Step 3: Set Up GitHub Secrets

GitHub Secrets store sensitive information needed for deployment. Navigate to your repository on GitHub:

**Settings → Secrets and variables → Actions → New repository secret**

Add the following secrets:

| Secret Name | Description | Example Value |
|------------|-------------|---------------|
| `VPS_HOST` | Your server's IP address | `46.224.70.11` |
| `VPS_USERNAME` | Deployment user on server | `deploy` |
| `VPS_SSH_KEY` | Private SSH key for deployment | `-----BEGIN OPENSSH PRIVATE KEY-----...` |
| `VPS_PORT` | SSH port (usually 22) | `22` |
| `DEPLOY_PATH` | Path on server for app | `/opt/local-ollama-chatbot` |
| `OLLAMA_MODEL` | Ollama model to use | `llama3.1:8b` |

#### How to Add Each Secret:

**VPS_HOST:**
```
Value: Your server IP (e.g., 46.224.70.11)
```

**VPS_USERNAME:**
```
Value: deploy
```

**VPS_SSH_KEY:**
1. Generate a new SSH key on your local machine (if you don't have one):
   ```bash
   ssh-keygen -t ed25519 -C "github-actions-deployment" -f ~/.ssh/chatbot_deploy
   ```

2. Copy the PUBLIC key to your server:
   ```bash
   ssh-copy-id -i ~/.ssh/chatbot_deploy.pub deploy@YOUR_SERVER_IP
   ```

3. Copy the PRIVATE key contents:
   ```bash
   cat ~/.ssh/chatbot_deploy
   ```

4. Paste the entire private key (including header and footer) as the secret value:
   ```
   -----BEGIN OPENSSH PRIVATE KEY-----
   G5vbmUAAAAEbm9uZQAAAAAAA...............
   ...
   -----END OPENSSH PRIVATE KEY-----
   ```

**VPS_PORT:**
```
Value: 22
```

**DEPLOY_PATH:**
```
Value: /opt/local-ollama-chatbot
```

**OLLAMA_MODEL:**
```
Value: llama3.1:8b
```

### Step 4: Test Manual Deployment

Before enabling automated deployment, test manually:

```bash
# SSH into your server
ssh deploy@YOUR_SERVER_IP

# Navigate to app directory
cd /opt/local-ollama-chatbot

# Run deployment script
./scripts/deploy.sh
```

Verify all services are running:
```bash
cd docker
docker-compose ps
```

Check health:
```bash
curl http://localhost:8000/health
```

### Step 5: Enable Automated Deployment

Once manual deployment works, push the workflow to your repository:

```bash
# Commit and push the workflow
git add .github/workflows/deploy.yml
git commit -m "Add GitOps deployment workflow"
git push origin main
```

This will trigger the first automated deployment!

Monitor the deployment in GitHub:
- Go to your repository
- Click **Actions** tab
- Click on the running workflow
- Watch the deployment logs in real-time

### Step 6: Configure Domain (Optional)

For HTTPS access with a custom domain:

1. **Point your domain DNS to your server IP:**
   ```
   Type: A
   Name: chatbot (or @)
   Value: YOUR_SERVER_IP
   TTL: 3600
   ```

2. **Update Caddyfile on your server:**
   ```bash
   ssh deploy@YOUR_SERVER_IP
   cd /opt/local-ollama-chatbot/docker
   nano Caddyfile
   ```

   Replace with:
   ```caddyfile
   chatbot.yourdomain.com {
       reverse_proxy chat-ui:3000
   }

   api.yourdomain.com {
       reverse_proxy fastapi:8000
   }
   ```

3. **Restart Caddy:**
   ```bash
   docker-compose restart caddy
   ```

Caddy will automatically obtain Let's Encrypt SSL certificates!

## Daily Workflow

Once GitOps is configured, your deployment workflow is simple:

1. Make changes locally
2. Commit and push to main branch:
   ```bash
   git add .
   git commit -m "Update feature X"
   git push origin main
   ```
3. GitHub Actions automatically deploys to production
4. Monitor deployment in GitHub Actions tab
5. Verify at your domain or IP address

## Manual Deployment Trigger

You can also manually trigger deployment without pushing code:

1. Go to **Actions** tab in GitHub
2. Click **Deploy to Production** workflow
3. Click **Run workflow** dropdown
4. Select branch and click **Run workflow**

## Monitoring & Management

### View Deployment Logs

In GitHub:
- Go to **Actions** tab
- Click on a workflow run
- Expand each step to see detailed logs

On server:
```bash
ssh deploy@YOUR_SERVER_IP
cd /opt/local-ollama-chatbot/docker
docker-compose logs -f
```

### Check Service Health

```bash
# Health check endpoint
curl http://YOUR_SERVER_IP:8000/health

# Service status
ssh deploy@YOUR_SERVER_IP
cd /opt/local-ollama-chatbot/docker
docker-compose ps
```

### View Application Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f fastapi
docker-compose logs -f ollama

# Last 100 lines
docker-compose logs --tail=100
```

### Database Backups

Backups are automatically created before each deployment at:
```
/opt/backups/chatbot/
```

Manual backup:
```bash
ssh deploy@YOUR_SERVER_IP
docker exec postgres pg_dump -U chatbot chatbot_db > backup_$(date +%Y%m%d).sql
```

Restore backup:
```bash
cat backup.sql | docker exec -i postgres psql -U chatbot chatbot_db
```

## Troubleshooting

### Deployment Fails at SSH Connection

**Error:** `Permission denied (publickey)`

**Solution:**
1. Verify SSH key is correctly added to GitHub Secrets
2. Ensure public key is in `~/.ssh/authorized_keys` on server:
   ```bash
   ssh deploy@YOUR_SERVER_IP
   cat ~/.ssh/authorized_keys
   ```

### Deployment Fails at Docker Build

**Error:** `Cannot connect to the Docker daemon`

**Solution:**
1. Ensure deployment user is in docker group:
   ```bash
   ssh deploy@YOUR_SERVER_IP
   groups  # Should show 'docker'
   ```
2. If not, add to group and re-login:
   ```bash
   sudo usermod -aG docker deploy
   exit
   ```

### Services Not Starting

**Error:** `Container exited with code 1`

**Solution:**
1. Check logs:
   ```bash
   ssh deploy@YOUR_SERVER_IP
   cd /opt/local-ollama-chatbot/docker
   docker-compose logs
   ```
2. Verify .env file exists and is configured
3. Check disk space: `df -h`
4. Check memory: `free -h`

### Ollama Model Not Loading

**Error:** `Model not found`

**Solution:**
1. Manually pull the model:
   ```bash
   ssh deploy@YOUR_SERVER_IP
   docker exec -it ollama ollama pull llama3.1:8b
   ```
2. Verify model is listed:
   ```bash
   docker exec ollama ollama list
   ```

### HTTPS Certificate Not Working

**Error:** `Certificate not valid`

**Solution:**
1. Verify DNS is pointing to your server:
   ```bash
   dig chatbot.yourdomain.com
   ```
2. Check Caddy logs:
   ```bash
   docker logs caddy
   ```
3. Ensure ports 80 and 443 are open:
   ```bash
   sudo ufw status
   ```

## Security Best Practices

1. **SSH Key Security:**
   - Use separate SSH keys for deployment
   - Never commit private keys to repository
   - Rotate keys periodically

2. **Environment Secrets:**
   - Never commit `.env` file
   - Use strong, unique passwords
   - Store secrets only in GitHub Secrets

3. **Server Security:**
   - Keep system updated: `sudo apt update && sudo apt upgrade`
   - Enable firewall (UFW)
   - Use fail2ban for SSH protection
   - Enable automatic security updates

4. **Docker Security:**
   - Regularly update images: `docker-compose pull`
   - Review container logs
   - Limit resource usage if needed

5. **Backups:**
   - Enable automated database backups
   - Test restore procedures
   - Store backups off-server

## Advanced Configuration

### Multiple Environments

Create separate workflows for staging and production:

**.github/workflows/deploy-staging.yml:**
```yaml
on:
  push:
    branches:
      - develop
```

Use different GitHub Secrets for each environment:
- `STAGING_VPS_HOST`
- `PROD_VPS_HOST`

### Rollback Deployment

If deployment fails or causes issues:

```bash
# SSH into server
ssh deploy@YOUR_SERVER_IP
cd /opt/local-ollama-chatbot

# View git history
git log --oneline

# Rollback to previous commit
git reset --hard PREVIOUS_COMMIT_HASH

# Redeploy
./scripts/deploy.sh
```

### Custom Deployment Notifications

Add Slack/Discord notifications to workflow:

```yaml
- name: Notify Slack
  if: always()
  uses: slackapi/slack-github-action@v1
  with:
    webhook: ${{ secrets.SLACK_WEBHOOK }}
    payload: |
      {
        "text": "Deployment ${{ job.status }}"
      }
```

## Resources

- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Ollama Models](https://ollama.com/library)
- [Caddy Documentation](https://caddyserver.com/docs/)

## Support

For issues or questions:
1. Check [Troubleshooting](#troubleshooting) section
2. Review GitHub Actions logs
3. Open an issue on GitHub
4. Review [SECURITY.md](SECURITY.md) for security concerns
