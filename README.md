# Local Ollama Chatbot

🔒 **A privacy-first, self-hosted LLM chatbot powered by Ollama. Your data never leaves your infrastructure.**

Perfect for organizations that value data sovereignty, compliance, and complete control over their AI conversations.

---

## Why Self-Host Your AI?

### Data Sovereignty
All conversations, documents, and data stay on **your hardware**. No third-party servers, no external data retention, no trust required in cloud providers.

### Privacy & Compliance
- **GDPR compliant** by design - data never leaves your jurisdiction
- **HIPAA-ready** for healthcare organizations
- **IP protection** for R&D and legal teams
- **Full audit trail** under your control

### Control & Flexibility
- Choose your own LLM model
- Define security policies
- Control data lifecycle (retention, deletion, encryption)
- Run offline or in air-gapped environments

### Cost Efficiency
- No per-token billing or API costs
- One-time hardware investment
- Scale without recurring fees

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│              Docker Compose Stack               │
│                                                 │
│  ┌─────────┐    ┌─────────┐    ┌─────────────┐  │
│  │  Caddy  │───▶│ FastAPI │───▶│   Ollama    │  │
│  │ :80/:443│    │  :8000  │    │   :11434    │  │
│  └────┬────┘    └────┬────┘    └─────────────┘  │
│       │              │          │               │
│       │              │          │ LLM +         │
│  ┌────▼────┐    ┌────▼────┐    │ Embeddings   │
│  │ Chat-UI │    │ChromaDB │◀───┘               │
│  │  :3000  │    │  :8000  │                    │
│  └─────────┘    └─────────┘                     │
│                 RAG Database                    │
└─────────────────────────────────────────────────┘
```

### Components

| Service | Purpose |
|---------|---------|
| **Ollama** | Local LLM inference + embedding model (llama3.1:8b + nomic-embed-text) |
| **ChromaDB** | Vector database for document embeddings and semantic search |
| **FastAPI** | REST API with authentication and RAG endpoints |
| **Caddy** | Reverse proxy with automatic HTTPS (Let's Encrypt) |
| **Chat-UI** | Modern web interface |

---

## Quick Start

### Prerequisites

- Docker and Docker Compose installed
- 8GB+ RAM recommended (for llama3.1:8b model)
- (Optional) Domain name for HTTPS via Caddy

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/alexbenisch/local-ollama-chatbot.git
   cd local-ollama-chatbot
   ```

2. **Configure environment:**
   ```bash
   cp docker/.env.example docker/.env
   # Edit docker/.env with your secure passwords
   nano docker/.env
   ```

3. **Generate secure secrets:**
   ```bash
   # Generate a secure SECRET_KEY (32+ characters)
   openssl rand -hex 32

   # Generate secure password for AUTH_PASSWORD
   openssl rand -base64 24
   ```

4. **Start services:**
   ```bash
   cd docker
   docker-compose up -d
   ```

5. **Pull the LLM model:**
   ```bash
   docker exec -it ollama ollama pull llama3.1:8b
   ```

6. **Access the chatbot:**
   - **API**: http://localhost:8000
   - **Chat UI**: http://localhost:3000
   - **API Docs**: http://localhost:8000/docs

7. **Upload documents for RAG (optional):**
   ```bash
   # Pull embedding model
   docker exec ollama ollama pull nomic-embed-text

   # Upload a document
   curl -u "chatbot:password" \
     -F "file=@your_document.txt" \
     http://localhost:8000/documents/upload
   ```

---

## RAG (Retrieval-Augmented Generation)

The chatbot includes built-in RAG to answer questions based on your documents!

### How It Works

1. **Upload documents** (.txt, .md, or .csv files)
2. **Documents are chunked** and embedded using nomic-embed-text
3. **Stored in pgvector** for fast similarity search
4. **Chat queries retrieve** relevant chunks automatically
5. **LLM answers** using your document context

### Quick Start with RAG

**Add documents to your repository:**
```
local-ollama-chatbot/
├── data/
│   └── product_faq.txt
└── company_policies.md
```

**Documents are automatically imported during deployment!**

**Upload manually:**
```bash
curl -u "username:password" \
  -F "file=@document.txt" \
  http://localhost:8000/documents/upload
```

**Chat with RAG enabled:**
```bash
curl -u "username:password" \
  -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is your shipping policy?", "use_rag": true}'
```

**See [docs/RAG.md](docs/RAG.md) for complete documentation.**

---

## GitOps Deployment

Want automated deployments? Set up GitOps to automatically deploy to your VPS whenever you push to the main branch!

### Quick GitOps Setup

1. **Prepare your VPS:**
   ```bash
   curl -fsSL https://raw.githubusercontent.com/alexbenisch/local-ollama-chatbot/main/scripts/setup-server.sh | sudo bash
   ```

2. **Configure GitHub Secrets:**
   - Go to **Settings** → **Secrets and variables** → **Actions**
   - Add required secrets: `VPS_HOST`, `VPS_USERNAME`, `VPS_SSH_KEY`, etc.
   - See [GITHUB-SECRETS-SETUP.md](docs/GITHUB-SECRETS-SETUP.md) for details

3. **Push to main branch:**
   ```bash
   git push origin main
   ```

4. **Watch automatic deployment:**
   - GitHub Actions automatically deploys to your VPS
   - Monitor progress in the **Actions** tab

### Benefits of GitOps

- **Automated deployments** - Push code and deploy automatically
- **Version controlled** - Infrastructure matches your repository
- **Rollback capability** - Easy rollback to previous versions
- **Zero-downtime** - Graceful service updates

**Full documentation:** [docs/GITOPS.md](docs/GITOPS.md)

---

## Configuration

### Environment Variables

Edit `docker/.env` before deployment:

| Variable | Description | Example |
|----------|-------------|---------|
| `CHROMADB_HOST` | ChromaDB connection URL | `http://chromadb:8000` |
| `OLLAMA_MODEL` | LLM model to use | `llama3.1:8b` |
| `SECRET_KEY` | FastAPI secret key (32+ chars) | *(generate with openssl)* |
| `AUTH_USERNAME` | API Basic Auth username | `admin` |
| `AUTH_PASSWORD` | API Basic Auth password | *(generate secure password)* |

**⚠️ IMPORTANT:** Never commit the `.env` file to version control. It's gitignored by default.

### Custom Domains (HTTPS)

To use your own domains with automatic HTTPS:

1. Point your DNS records to your server IP
2. Edit `docker/Caddyfile`:
   ```caddyfile
   api.yourdomain.com {
       reverse_proxy fastapi:8000
   }

   chat.yourdomain.com {
       reverse_proxy chat-ui:3000
   }
   ```
3. Restart: `docker-compose restart caddy`

Caddy automatically obtains Let's Encrypt certificates.

### Changing LLM Models

1. Update `OLLAMA_MODEL` in `docker/.env`
2. Pull the model:
   ```bash
   docker exec -it ollama ollama pull <model-name>
   ```
3. Restart: `docker-compose restart fastapi`

**Available models:** https://ollama.com/library

---

## API Usage

### Chat Endpoint

```bash
curl -u "username:password" \
  -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Explain quantum computing",
    "system_prompt": "You are a helpful technical assistant."
  }'
```

**Response:**
```json
{
  "response": "Quantum computing uses quantum mechanics principles...",
  "model": "llama3.1:8b"
}
```

### Health Check

```bash
curl http://localhost:8000/health
```

### API Documentation

Interactive API docs available at: http://localhost:8000/docs

---

## Security Best Practices

### 🔐 Essential Security Measures

1. **Strong Passwords**: Use generated passwords (32+ characters)
2. **Never Commit Secrets**: The `.env` file is gitignored - keep it that way
3. **Use HTTPS**: Configure Caddy with your domain for automatic TLS
4. **Regular Updates**: Keep Docker images and dependencies updated
5. **Firewall**: Only expose necessary ports (80, 443)
6. **Backups**: Regularly backup ChromaDB data volume

### Production Deployment Checklist

- [ ] Generate strong, unique passwords for all credentials
- [ ] Configure firewall rules
- [ ] Set up HTTPS with Caddy and real domain
- [ ] Set up automated backups
- [ ] Configure log rotation
- [ ] Review and restrict network access

**See [docs/SECURITY.md](docs/SECURITY.md) for detailed security guidelines.**

---

## Use Cases

### Organizations That Benefit Most

✅ **Legal Teams & Law Firms**
   - Handle privileged documents and case files
   - Attorney-client confidentiality maintained
   - No third-party data exposure

✅ **Healthcare Providers**
   - HIPAA-compliant patient data handling
   - Medical records stay on-premises
   - No PHI leaves your infrastructure

✅ **R&D & IP-Driven Companies**
   - Protect trade secrets and proprietary research
   - Zero risk of AI training on your data
   - Complete control over sensitive information

✅ **Enterprise Compliance**
   - Meet GDPR, SOC2, ISO requirements
   - Data residency guaranteed
   - Full audit capabilities

✅ **Government & Security-Sensitive Teams**
   - Air-gapped deployment capability
   - No external dependencies
   - Maximum data control

---

## Monitoring & Management

### Check Service Health

```bash
# Overall health
curl http://localhost:8000/health

# Individual service logs
docker-compose logs -f fastapi
docker-compose logs -f ollama
docker-compose logs -f chromadb
```

### Manage RAG Documents

```bash
# List all documents
./manage_chromadb_rag.py list

# Search documents
./manage_chromadb_rag.py search --query "your search term"

# Health check
./manage_chromadb_rag.py health

# Delete a document by ID
./manage_chromadb_rag.py delete-id --id 12345
```

### Backup ChromaDB Data

```bash
# Backup ChromaDB volume
docker run --rm -v docker_chromadb_data:/data -v $(pwd):/backup alpine tar czf /backup/chromadb_backup_$(date +%Y%m%d).tar.gz /data
```

### Update Services

```bash
cd docker
docker-compose pull
docker-compose up -d
```

---

## Troubleshooting

### Ollama Model Not Loading

```bash
# Check if model is pulled
docker exec -it ollama ollama list

# Pull the model manually
docker exec -it ollama ollama pull llama3.1:8b

# Check Ollama logs
docker logs ollama
```

### Database Connection Failed

```bash
# Verify ChromaDB is running
docker logs chromadb

# Check connection from FastAPI
docker exec fastapi env | grep CHROMADB

# Test ChromaDB health
curl http://localhost:8000/api/v1/heartbeat
```

### API Returns 401 Unauthorized

Verify your credentials match the `AUTH_USERNAME` and `AUTH_PASSWORD` in `docker/.env`.

### Chat UI Shows "Offline"

The UI checks `/health` endpoint. Ensure FastAPI container is running:
```bash
docker-compose ps
docker logs fastapi
```

---

## Documentation

- **[RAG Guide](docs/RAG.md)** - Complete RAG documentation and best practices
- **[GitOps Deployment Guide](docs/GITOPS.md)** - Complete automated deployment setup
- **[GitHub Secrets Setup](docs/GITHUB-SECRETS-SETUP.md)** - Configure deployment credentials
- **[Security Best Practices](docs/SECURITY.md)** - Detailed security hardening guide
- **[API Documentation](http://localhost:8000/docs)** - Interactive API reference (when running)

---

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Submit a pull request with clear description

For security vulnerabilities, please see [docs/SECURITY.md](docs/SECURITY.md) for responsible disclosure.

---

## License

MIT License - see [LICENSE](LICENSE) for details.

---

## Privacy Philosophy

This project exists because **privacy matters**. When working with sensitive information, your organization shouldn't have to choose between cutting-edge AI and data sovereignty. This chatbot gives you both.

Your data. Your infrastructure. Your control.

---

**Questions?** Open an issue or discussion on GitHub.

**Production deployment?** Review [docs/SECURITY.md](docs/SECURITY.md) first.
