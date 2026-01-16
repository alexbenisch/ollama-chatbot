# Security Guidelines

This document provides comprehensive security guidelines for deploying and operating the Local Ollama Chatbot in production environments.

---

## Table of Contents

- [Credential Management](#credential-management)
- [Network Security](#network-security)
- [Data Protection](#data-protection)
- [Access Control](#access-control)
- [Monitoring & Auditing](#monitoring--auditing)
- [Incident Response](#incident-response)
- [Security Updates](#security-updates)
- [Vulnerability Reporting](#vulnerability-reporting)

---

## Credential Management

### Generating Secure Secrets

**Never use default or weak passwords.** Generate cryptographically secure credentials:

```bash
# Generate SECRET_KEY (32+ characters minimum)
openssl rand -hex 32

# Generate passwords
openssl rand -base64 24

# Or use a password manager to generate 32+ character passwords
```

### Environment Variable Security

1. **Never commit `.env` files:**
   ```bash
   # Verify .env is gitignored
   git ls-files | grep "\.env$"
   # Should return nothing (only .env.example should be tracked)
   ```

2. **Set restrictive permissions:**
   ```bash
   chmod 600 docker/.env
   ```

3. **Separate environments:**
   - Use different credentials for dev, staging, production
   - Never reuse production secrets in development

### Password Requirements

| Credential | Minimum Length | Recommended |
|------------|----------------|-------------|
| `SECRET_KEY` | 32 characters | 64 characters |
| `POSTGRES_PASSWORD` | 16 characters | 32 characters |
| `AUTH_PASSWORD` | 16 characters | 32 characters |

### Secret Rotation

Rotate credentials regularly:

1. **Generate new credentials:**
   ```bash
   # New SECRET_KEY
   NEW_SECRET=$(openssl rand -hex 32)

   # New database password
   NEW_DB_PASSWORD=$(openssl rand -base64 24)
   ```

2. **Update `.env` file:**
   ```bash
   nano docker/.env
   # Update the relevant variables
   ```

3. **Update database password (if rotating POSTGRES_PASSWORD):**
   ```bash
   docker exec -it postgres psql -U chatbot
   ALTER USER chatbot WITH PASSWORD 'new_password_here';
   \q
   ```

4. **Restart services:**
   ```bash
   cd docker
   docker-compose down
   docker-compose up -d
   ```

5. **Update API clients** with new `AUTH_PASSWORD`

---

## Network Security

### Firewall Configuration

**Restrict inbound traffic** to only necessary ports:

```bash
# Ubuntu/Debian with UFW
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 80/tcp      # HTTP (for Let's Encrypt)
sudo ufw allow 443/tcp     # HTTPS
sudo ufw allow 22/tcp      # SSH (consider restricting to specific IPs)
sudo ufw enable

# Check status
sudo ufw status verbose
```

### HTTPS Configuration

**Always use HTTPS in production.** Caddy handles this automatically:

1. **Configure your domain:**
   ```bash
   # Edit docker/Caddyfile
   api.yourdomain.com {
       reverse_proxy fastapi:8000
   }

   chat.yourdomain.com {
       reverse_proxy chat-ui:3000
   }
   ```

2. **Ensure DNS points to your server**

3. **Restart Caddy:**
   ```bash
   docker-compose restart caddy
   ```

Caddy automatically:
- Obtains Let's Encrypt certificates
- Renews certificates before expiration
- Enforces HTTPS (redirects HTTP to HTTPS)

### PostgreSQL Network Isolation

By default, PostgreSQL is only accessible within the Docker network. **Never expose port 5432 to the public internet.**

In `docker-compose.yml`, ensure PostgreSQL ports are NOT published:
```yaml
# GOOD - not exposed to host
postgres:
  ports: []  # Or omit the ports section entirely

# BAD - exposed to host
postgres:
  ports:
    - "5432:5432"  # DO NOT DO THIS in production
```

### SSH Hardening

If managing the server via SSH:

1. **Disable password authentication:**
   ```bash
   # /etc/ssh/sshd_config
   PasswordAuthentication no
   PubkeyAuthentication yes
   PermitRootLogin no
   ```

2. **Use SSH keys only**

3. **Consider limiting SSH to specific IPs:**
   ```bash
   sudo ufw allow from YOUR_IP_ADDRESS to any port 22
   ```

---

## Data Protection

### Database Encryption

**At-rest encryption:**

1. **Enable PostgreSQL SSL:**

   Add to `docker-compose.yml`:
   ```yaml
   postgres:
     command: postgres -c ssl=on -c ssl_cert_file=/var/lib/postgresql/server.crt -c ssl_key_file=/var/lib/postgresql/server.key
     volumes:
       - ./certs/server.crt:/var/lib/postgresql/server.crt
       - ./certs/server.key:/var/lib/postgresql/server.key
   ```

2. **Generate SSL certificates:**
   ```bash
   mkdir -p certs
   openssl req -new -x509 -days 365 -nodes -text \
     -out certs/server.crt \
     -keyout certs/server.key \
     -subj "/CN=postgres"
   chmod 600 certs/server.key
   ```

### Backup Security

1. **Encrypt backups:**
   ```bash
   # Backup and encrypt
   docker exec postgres pg_dump -U chatbot chatbot_db | \
     gpg --symmetric --cipher-algo AES256 > \
     backup_$(date +%Y%m%d).sql.gpg
   ```

2. **Store backups securely:**
   - Use encrypted storage
   - Store off-site (separate from primary server)
   - Restrict access to backup files

3. **Regular backup schedule:**
   ```bash
   # Add to crontab
   0 2 * * * /path/to/backup-script.sh
   ```

### Data Retention

Define and implement a data retention policy:

```sql
-- Example: Delete conversations older than 90 days
DELETE FROM conversations
WHERE created_at < NOW() - INTERVAL '90 days';
```

Automate with cron:
```bash
# Weekly cleanup
0 3 * * 0 docker exec postgres psql -U chatbot -d chatbot_db -c "DELETE FROM conversations WHERE created_at < NOW() - INTERVAL '90 days';"
```

---

## Access Control

### API Authentication

The chatbot uses HTTP Basic Authentication by default. For enhanced security:

1. **Strong passwords** (see [Credential Management](#credential-management))

2. **Consider implementing:**
   - OAuth2 / OpenID Connect for SSO
   - API tokens with expiration
   - Rate limiting
   - IP whitelisting

### Docker Security

1. **Run containers as non-root** (where possible)

2. **Use read-only file systems:**
   ```yaml
   fastapi:
     read_only: true
     tmpfs:
       - /tmp
   ```

3. **Limit container capabilities:**
   ```yaml
   fastapi:
     cap_drop:
       - ALL
     cap_add:
       - NET_BIND_SERVICE  # Only if needed
   ```

4. **Use Docker secrets** (for Docker Swarm):
   ```yaml
   secrets:
     postgres_password:
       external: true

   services:
     postgres:
       secrets:
         - postgres_password
       environment:
         POSTGRES_PASSWORD_FILE: /run/secrets/postgres_password
   ```

### Multi-User Setup

For multiple users with different access levels:

1. **Implement role-based access control (RBAC)** in FastAPI
2. **Create separate database users** with limited privileges
3. **Use reverse proxy authentication** (e.g., Caddy with auth plugins)

---

## Monitoring & Auditing

### Log Management

1. **Configure log rotation:**

   Create `/etc/logrotate.d/docker-containers`:
   ```
   /var/lib/docker/containers/*/*.log {
     daily
     rotate 7
     compress
     missingok
     notifempty
     copytruncate
   }
   ```

2. **Monitor application logs:**
   ```bash
   # Real-time monitoring
   docker-compose logs -f --tail=100

   # Search for errors
   docker-compose logs fastapi | grep -i error
   ```

3. **Consider centralized logging:**
   - ELK Stack (Elasticsearch, Logstash, Kibana)
   - Graylog
   - Loki + Grafana

### Health Monitoring

Set up automated health checks:

```bash
# Add to cron for monitoring
*/5 * * * * curl -f http://localhost:8000/health || echo "Health check failed" | mail -s "Alert: Chatbot Down" admin@example.com
```

Or use dedicated monitoring tools:
- Prometheus + Grafana
- Uptime Kuma
- Netdata

### Audit Trail

Log all API access:

```python
# Example middleware in FastAPI (app/main.py)
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"{request.method} {request.url.path} from {request.client.host}")
    response = await call_next(request)
    logger.info(f"Response status: {response.status_code}")
    return response
```

Store audit logs separately with retention:
```bash
# Export logs to secure storage
docker logs fastapi --since 24h > /secure/audit/logs/fastapi_$(date +%Y%m%d).log
```

---

## Incident Response

### Security Incident Procedure

1. **Identify the incident:**
   - Unauthorized access attempts
   - Data breach
   - Service compromise
   - Credential exposure

2. **Immediate actions:**
   ```bash
   # Stop services if compromised
   docker-compose down

   # Preserve logs for forensics
   docker logs fastapi > incident_fastapi.log
   docker logs postgres > incident_postgres.log
   ```

3. **Rotate all credentials immediately**

4. **Analyze:**
   - Review logs for unauthorized access
   - Check for data exfiltration
   - Identify attack vector

5. **Remediate:**
   - Apply security patches
   - Update firewall rules
   - Strengthen authentication

6. **Document:**
   - Timeline of events
   - Actions taken
   - Lessons learned

### Compromised Credentials

If credentials are exposed:

1. **Rotate immediately** (see [Secret Rotation](#secret-rotation))
2. **Review access logs** for unauthorized use
3. **Notify stakeholders** if data was accessed
4. **Implement additional controls** to prevent recurrence

---

## Security Updates

### Keep Software Updated

Regular updates are critical:

```bash
# Update Docker images
cd docker
docker-compose pull
docker-compose up -d

# Update host system
sudo apt update && sudo apt upgrade -y

# Check for security updates
sudo apt list --upgradable
```

### Automate Updates (Optional)

Enable unattended security updates (Ubuntu/Debian):

```bash
sudo apt install unattended-upgrades
sudo dpkg-reconfigure --priority=low unattended-upgrades
```

### Vulnerability Scanning

Regularly scan for vulnerabilities:

```bash
# Scan Docker images
docker scout cves

# Or use Trivy
trivy image your-image:tag
```

---

## Vulnerability Reporting

### Responsible Disclosure

If you discover a security vulnerability:

1. **Do NOT open a public GitHub issue**
2. **Use GitHub Security Advisories:**
   - Go to the repository
   - Click "Security" tab
   - Click "Report a vulnerability"

3. **Include in your report:**
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if applicable)

4. **Expected response time:** 48-72 hours for acknowledgment

### Security Contact

For urgent security matters:
- Create a private security advisory on GitHub
- Allow 48-72 hours for initial response

---

## Security Checklist

### Pre-Deployment

- [ ] Generate strong, unique passwords (32+ characters)
- [ ] Configure `.env` file with secure credentials
- [ ] Set file permissions: `chmod 600 docker/.env`
- [ ] Configure firewall (only ports 80, 443, 22)
- [ ] Set up HTTPS with real domain in Caddyfile
- [ ] Verify PostgreSQL is NOT exposed on host network
- [ ] Disable password SSH authentication (keys only)
- [ ] Test backup and restore procedures

### Post-Deployment

- [ ] Verify HTTPS is working (valid certificate)
- [ ] Test health monitoring endpoint
- [ ] Configure log rotation
- [ ] Set up automated backups
- [ ] Document incident response procedures
- [ ] Schedule regular security updates
- [ ] Enable monitoring/alerting

### Regular Maintenance

- [ ] Review logs weekly for anomalies
- [ ] Update Docker images monthly
- [ ] Rotate credentials quarterly
- [ ] Test backup restoration quarterly
- [ ] Review and update firewall rules
- [ ] Scan for vulnerabilities

---

## Additional Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [Docker Security Best Practices](https://docs.docker.com/engine/security/)
- [PostgreSQL Security](https://www.postgresql.org/docs/current/security.html)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)

---

**Remember:** Security is an ongoing process, not a one-time configuration. Regular reviews and updates are essential for maintaining a secure system.
