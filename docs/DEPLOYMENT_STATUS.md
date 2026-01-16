# Deployment Status Template

**Server**: your-server-ip (your-domain.example.com)
**Status**: [PENDING/DEPLOYED]

---

## Deployment Summary

Your Ollama Chatbot deployment status.

### Live URLs (configure for your domain)

- **Chat Interface**: https://chat.example.com
- **API Endpoint**: https://api.example.com
- **API Documentation**: https://api.example.com/docs
- **Health Check**: https://api.example.com/health

### Service Status

All services should be running and healthy:

| Service | Status | Details |
|---------|--------|---------|
| **Ollama** | ? | llama3.1:8b + nomic-embed-text |
| **ChromaDB** | ? | Vector database for RAG |
| **FastAPI** | ? | API backend |
| **Chat UI** | ? | Web interface |
| **Caddy** | ? | HTTPS reverse proxy |

---

## Security Recommendations

### 1. Firewall Configuration

Configure UFW or equivalent:

**Allow**:
- Port 22 (SSH) - Key-based authentication only
- Port 80 (HTTP) - Redirects to HTTPS
- Port 443 (HTTPS) - Secure web traffic

**Block**:
- Port 11434 (Ollama) - Internal only
- Port 8000 (FastAPI) - Via reverse proxy only
- Port 3000 (Chat UI) - Via reverse proxy only

### 2. Authentication

Configure strong credentials in `docker/.env`:
- `AUTH_USERNAME` - Change from default
- `AUTH_PASSWORD` - Use a strong password
- `SECRET_KEY` - Generate a secure random key

### 3. HTTPS

Caddy automatically obtains Let's Encrypt certificates when configured with a valid domain.

---

## Quick Verification Commands

```bash
# Check health endpoint
curl https://api.example.com/health

# Check with authentication
curl -u "user:password" https://api.example.com/health

# Test chat endpoint
curl -u "user:password" -X POST https://api.example.com/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}'

# Check container status
docker compose ps

# View logs
docker compose logs -f
```

---

## Troubleshooting

### Services not starting
- Check `docker compose logs <service-name>`
- Verify environment variables in `docker/.env`

### Connection refused
- Verify firewall allows ports 80/443
- Check Caddy logs for certificate issues

### Slow responses
- Ollama may need time to load models on first request
- Check available RAM with `docker stats`
