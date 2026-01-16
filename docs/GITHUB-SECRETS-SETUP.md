# GitHub Secrets Setup Guide

This document provides step-by-step instructions for configuring GitHub Secrets for automated deployment.

## Quick Overview

GitHub Secrets store sensitive deployment credentials that are used by GitHub Actions workflows. These secrets are encrypted and never exposed in logs.

## How to Add Secrets

1. Navigate to your repository on GitHub
2. Click **Settings** (top menu)
3. In the left sidebar, click **Secrets and variables** → **Actions**
4. Click **New repository secret**
5. Enter the secret name and value
6. Click **Add secret**

## Required Secrets

Configure the following secrets for GitOps deployment:

### 1. VPS_HOST
**Description:** IP address of your VPS server

```
Name: VPS_HOST
Value: 46.224.70.11
```

### 2. VPS_USERNAME
**Description:** Username for SSH deployment on the VPS

```
Name: VPS_USERNAME
Value: deploy
```

(or whatever username you created during server setup)

### 3. VPS_SSH_KEY
**Description:** Private SSH key for authentication

**Generate a new SSH key pair:**
```bash
ssh-keygen -t ed25519 -C "github-actions-deploy" -f ~/.ssh/chatbot_deploy
```

**Copy public key to server:**
```bash
ssh-copy-id -i ~/.ssh/chatbot_deploy.pub deploy@46.224.70.11
```

**Get private key:**
```bash
cat ~/.ssh/chatbot_deploy
```

**Add to GitHub:**
```
Name: VPS_SSH_KEY
Value: (paste entire private key including header/footer)
```



### 4. VPS_PORT
**Description:** SSH port on your VPS

```
Name: VPS_PORT
Value: 22
```

(default SSH port, change if using custom port)

### 5. DEPLOY_PATH
**Description:** Directory path on VPS where app is deployed

```
Name: DEPLOY_PATH
Value: /opt/local-ollama-chatbot
```

### 6. OLLAMA_MODEL
**Description:** Ollama model to use

```
Name: OLLAMA_MODEL
Value: llama3.1:8b
```

(can also use `llama3.1:70b`, `mistral`, `codellama`, etc.)

## Optional Secrets

### HCLOUD_TOKEN
**Description:** Hetzner Cloud API token (only needed for infrastructure automation)

```
Name: HCLOUD_TOKEN
Value: your_hetzner_api_token_here
```

Only required if:
- Using Terraform for infrastructure provisioning
- Automating server creation/management via Hetzner Cloud API
- Using hcloud CLI in workflows

**How to get:**
1. Log in to [Hetzner Cloud Console](https://console.hetzner.cloud/)
2. Select your project
3. Go to **Security** → **API Tokens**
4. Click **Generate API Token**
5. Name it (e.g., "GitHub Actions")
6. Set permissions (Read & Write if managing infrastructure)
7. Copy the token (shown only once)

### SLACK_WEBHOOK / DISCORD_WEBHOOK
**Description:** Webhook URLs for deployment notifications

```
Name: SLACK_WEBHOOK
Value: https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

## Verification Checklist

After adding all secrets, verify:

- [ ] All 6 required secrets are added
- [ ] VPS_HOST matches your server IP
- [ ] VPS_SSH_KEY includes header and footer
- [ ] SSH key public part is on server in `~/.ssh/authorized_keys`
- [ ] DEPLOY_PATH matches directory on server
- [ ] You can SSH manually: `ssh -i ~/.ssh/chatbot_deploy deploy@YOUR_IP`

## Testing Secrets

Test your configuration:

1. **Manual SSH Test:**
   ```bash
   ssh -i ~/.ssh/chatbot_deploy deploy@46.224.70.11
   ```
   Should connect without password.

2. **Trigger Workflow:**
   - Go to **Actions** tab
   - Click **Deploy to Production**
   - Click **Run workflow**
   - Monitor the output

3. **Check Deployment:**
   ```bash
   ssh deploy@46.224.70.11
   cd /opt/local-ollama-chatbot/docker
   docker-compose ps
   ```

## Security Best Practices

1. **Never commit secrets to repository**
   - Secrets should only exist in GitHub Secrets
   - Never in code, `.env` files committed to git, or logs

2. **Use separate keys for deployment**
   - Don't reuse your personal SSH key
   - Create deployment-specific keys

3. **Rotate secrets regularly**
   - Update SSH keys periodically
   - Generate new tokens every 6-12 months

4. **Limit secret permissions**
   - Use read-only tokens when possible
   - Grant minimum required permissions

5. **Monitor secret usage**
   - Review GitHub Actions logs
   - Check for unauthorized access

## Troubleshooting

### "Permission denied (publickey)"
- Verify `VPS_SSH_KEY` contains the private key (not public)
- Check public key is in server's `~/.ssh/authorized_keys`
- Ensure proper line breaks in secret (copy entire key)

### "Host key verification failed"
- Add server to known hosts manually once
- Or add this to workflow (less secure):
  ```yaml
  - name: Add SSH known hosts
    run: ssh-keyscan -H ${{ secrets.VPS_HOST }} >> ~/.ssh/known_hosts
  ```

### Secrets not updating
- After changing a secret, GitHub Actions uses the new value immediately
- No need to restart workflows
- If issues persist, delete and re-add the secret

## Additional Resources

- [GitHub Encrypted Secrets Documentation](https://docs.github.com/en/actions/security-guides/encrypted-secrets)
- [SSH Key Generation Guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/generating-a-new-ssh-key-and-adding-it-to-the-ssh-agent)
- [Hetzner Cloud API Tokens](https://docs.hetzner.cloud/#authentication)

## Summary

Once all secrets are configured, your GitOps workflow will:
1. Automatically deploy on push to `main`
2. SSH into your VPS using the provided key
3. Pull latest code
4. Build and restart services
5. Verify deployment health

Your chatbot will stay synchronized with your repository automatically!
