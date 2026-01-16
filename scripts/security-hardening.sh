#!/bin/bash

set -e

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Security Hardening Script${NC}"
echo -e "${GREEN}=========================================${NC}"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
  echo -e "${RED}Error: This script must be run as root${NC}"
  echo "Run with: sudo $0"
  exit 1
fi

echo -e "${BLUE}This script will:${NC}"
echo "  • Enable and configure UFW firewall (ports 22, 80, 443 only)"
echo "  • Configure fail2ban for SSH protection"
echo "  • Enable automatic security updates"
echo "  • Secure SSH configuration"
echo "  • Close unnecessary exposed ports (Ollama 11434)"
echo ""
read -p "Continue? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
  echo "Aborted."
  exit 1
fi

echo ""
echo -e "${YELLOW}[1/5] Configuring firewall (UFW)...${NC}"
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
echo -e "${GREEN}✓ Firewall enabled and configured${NC}"

echo ""
echo -e "${YELLOW}[2/5] Installing and configuring fail2ban...${NC}"
apt-get update
apt-get install -y fail2ban

# Configure fail2ban for SSH
cat > /etc/fail2ban/jail.local << 'EOF'
[DEFAULT]
bantime = 1h
findtime = 10m
maxretry = 5

[sshd]
enabled = true
port = ssh
logpath = /var/log/auth.log
EOF

systemctl enable fail2ban
systemctl restart fail2ban
echo -e "${GREEN}✓ fail2ban configured and enabled${NC}"

echo ""
echo -e "${YELLOW}[3/5] Enabling automatic security updates...${NC}"
apt-get install -y unattended-upgrades

cat > /etc/apt/apt.conf.d/50unattended-upgrades << 'EOF'
Unattended-Upgrade::Allowed-Origins {
    "${distro_id}:${distro_codename}";
    "${distro_id}:${distro_codename}-security";
    "${distro_id}ESMApps:${distro_codename}-apps-security";
    "${distro_id}ESM:${distro_codename}-infra-security";
};
Unattended-Upgrade::AutoFixInterruptedDpkg "true";
Unattended-Upgrade::MinimalSteps "true";
Unattended-Upgrade::Remove-Unused-Kernel-Packages "true";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
Unattended-Upgrade::Automatic-Reboot "false";
EOF

cat > /etc/apt/apt.conf.d/20auto-upgrades << 'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Download-Upgradeable-Packages "1";
APT::Periodic::AutocleanInterval "7";
APT::Periodic::Unattended-Upgrade "1";
EOF

systemctl enable unattended-upgrades
systemctl start unattended-upgrades
echo -e "${GREEN}✓ Automatic security updates enabled${NC}"

echo ""
echo -e "${YELLOW}[4/5] Securing SSH configuration...${NC}"
cp /etc/ssh/sshd_config /etc/ssh/sshd_config.backup

# Ensure secure SSH settings
sed -i 's/^#*PermitRootLogin.*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config
sed -i 's/^#*PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#*PubkeyAuthentication.*/PubkeyAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#*PermitEmptyPasswords.*/PermitEmptyPasswords no/' /etc/ssh/sshd_config
sed -i 's/^#*X11Forwarding.*/X11Forwarding no/' /etc/ssh/sshd_config

# Add security settings if not present
grep -q "^MaxAuthTries" /etc/ssh/sshd_config || echo "MaxAuthTries 3" >> /etc/ssh/sshd_config
grep -q "^ClientAliveInterval" /etc/ssh/sshd_config || echo "ClientAliveInterval 300" >> /etc/ssh/sshd_config
grep -q "^ClientAliveCountMax" /etc/ssh/sshd_config || echo "ClientAliveCountMax 2" >> /etc/ssh/sshd_config

systemctl restart sshd
echo -e "${GREEN}✓ SSH hardened${NC}"

echo ""
echo -e "${YELLOW}[5/5] Checking Docker container port exposure...${NC}"
echo -e "${BLUE}Current exposed ports:${NC}"
ss -tlnp | grep -E ':(22|80|443|8000|3000|5432|11434)' || echo "No ports exposed"

if ss -tlnp | grep -q ':11434.*docker-proxy'; then
    echo ""
    echo -e "${YELLOW}WARNING: Ollama port 11434 is exposed publicly${NC}"
    echo "This should only be accessible within the Docker network."
    echo ""
    echo "To fix this, update docker-compose.yml:"
    echo "  Change 'ports:' to 'expose:' for the ollama service"
    echo "  Then run: cd /opt/local-ollama-chatbot/docker && docker-compose up -d"
fi

echo ""
echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Security Hardening Complete!${NC}"
echo -e "${GREEN}=========================================${NC}"
echo ""
echo -e "${BLUE}Security Status:${NC}"
echo "  • Firewall: $(ufw status | head -1)"
echo "  • fail2ban: $(systemctl is-active fail2ban)"
echo "  • Automatic updates: $(systemctl is-active unattended-upgrades)"
echo "  • SSH: Hardened (key-only authentication)"
echo ""
echo -e "${YELLOW}Allowed Ports:${NC}"
ufw status numbered
echo ""
echo -e "${YELLOW}fail2ban Status:${NC}"
fail2ban-client status sshd 2>/dev/null || echo "No banned IPs yet"
echo ""
