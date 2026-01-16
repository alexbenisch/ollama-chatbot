#!/bin/bash

set -e

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Server Setup for Local Ollama Chatbot${NC}"
echo -e "${GREEN}=========================================${NC}"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
  echo -e "${RED}Error: This script must be run as root${NC}"
  echo "Run with: sudo $0"
  exit 1
fi

# Configuration
APP_USER="${APP_USER:-deploy}"
APP_DIR="/opt/local-ollama-chatbot"
BACKUP_DIR="/opt/backups/chatbot"

echo -e "${BLUE}This script will:${NC}"
echo "  • Update system packages"
echo "  • Install Docker and Docker Compose"
echo "  • Create deployment user ($APP_USER)"
echo "  • Configure firewall (ufw)"
echo "  • Set up directories"
echo "  • Optimize system for Docker"
echo ""
read -p "Continue? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
  echo "Aborted."
  exit 1
fi

echo ""
echo -e "${YELLOW}[1/8] Updating system packages...${NC}"
apt-get update
apt-get upgrade -y

echo ""
echo -e "${YELLOW}[2/8] Installing required packages...${NC}"
apt-get install -y \
  apt-transport-https \
  ca-certificates \
  curl \
  gnupg \
  lsb-release \
  git \
  ufw \
  fail2ban \
  unattended-upgrades

echo ""
echo -e "${YELLOW}[3/8] Installing Docker...${NC}"
if ! command -v docker &> /dev/null; then
  # Add Docker's official GPG key
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg

  # Set up the repository
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
    $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null

  # Install Docker Engine
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

  # Enable and start Docker
  systemctl enable docker
  systemctl start docker

  echo -e "${GREEN}✓ Docker installed${NC}"
else
  echo -e "${GREEN}✓ Docker already installed${NC}"
fi

# Install docker-compose (standalone) for compatibility
echo ""
echo -e "${YELLOW}[4/8] Installing Docker Compose...${NC}"
if ! command -v docker-compose &> /dev/null; then
  DOCKER_COMPOSE_VERSION=$(curl -s https://api.github.com/repos/docker/compose/releases/latest | grep 'tag_name' | cut -d\" -f4)
  curl -L "https://github.com/docker/compose/releases/download/${DOCKER_COMPOSE_VERSION}/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
  chmod +x /usr/local/bin/docker-compose
  echo -e "${GREEN}✓ Docker Compose installed (${DOCKER_COMPOSE_VERSION})${NC}"
else
  echo -e "${GREEN}✓ Docker Compose already installed${NC}"
fi

echo ""
echo -e "${YELLOW}[5/8] Creating deployment user: $APP_USER${NC}"
if ! id "$APP_USER" &>/dev/null; then
  useradd -m -s /bin/bash $APP_USER
  usermod -aG docker $APP_USER
  usermod -aG sudo $APP_USER

  # Set up SSH for deployment user
  mkdir -p /home/$APP_USER/.ssh
  chmod 700 /home/$APP_USER/.ssh

  # Copy root's authorized_keys if exists
  if [ -f /root/.ssh/authorized_keys ]; then
    cp /root/.ssh/authorized_keys /home/$APP_USER/.ssh/authorized_keys
    chmod 600 /home/$APP_USER/.ssh/authorized_keys
    chown -R $APP_USER:$APP_USER /home/$APP_USER/.ssh
  fi

  echo -e "${GREEN}✓ User created and added to docker group${NC}"
else
  echo -e "${GREEN}✓ User already exists${NC}"
fi

echo ""
echo -e "${YELLOW}[6/8] Setting up directories...${NC}"
mkdir -p $APP_DIR
mkdir -p $BACKUP_DIR
chown -R $APP_USER:$APP_USER $APP_DIR
chown -R $APP_USER:$APP_USER $BACKUP_DIR
echo -e "${GREEN}✓ Directories created${NC}"

echo ""
echo -e "${YELLOW}[7/8] Configuring firewall...${NC}"
# Configure UFW
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
echo -e "${GREEN}✓ Firewall configured${NC}"

echo ""
echo -e "${YELLOW}[8/8] Optimizing system for Docker...${NC}"

# Increase file descriptors
cat >> /etc/security/limits.conf << EOF
* soft nofile 65536
* hard nofile 65536
EOF

# Optimize sysctl for Docker
cat >> /etc/sysctl.conf << EOF

# Docker optimizations
vm.max_map_count=262144
fs.file-max=65536
net.core.somaxconn=1024
net.ipv4.tcp_max_syn_backlog=2048
EOF

sysctl -p

# Configure Docker daemon
mkdir -p /etc/docker
cat > /etc/docker/daemon.json << EOF
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "storage-driver": "overlay2"
}
EOF

systemctl restart docker

echo -e "${GREEN}✓ System optimizations applied${NC}"

echo ""
echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Server Setup Complete!${NC}"
echo -e "${GREEN}=========================================${NC}"
echo ""
echo -e "${BLUE}Next Steps:${NC}"
echo ""
echo "1. Log in as deployment user:"
echo "   su - $APP_USER"
echo ""
echo "2. Clone the repository:"
echo "   cd $APP_DIR"
echo "   git clone https://github.com/alexbenisch/local-ollama-chatbot.git ."
echo ""
echo "3. Configure environment:"
echo "   cd docker"
echo "   cp .env.example .env"
echo "   nano .env  # Edit with your configuration"
echo ""
echo "4. Run deployment script:"
echo "   cd .."
echo "   ./scripts/deploy.sh"
echo ""
echo -e "${YELLOW}System Info:${NC}"
echo "  • Docker version: $(docker --version)"
echo "  • Docker Compose version: $(docker-compose --version)"
echo "  • Deployment user: $APP_USER"
echo "  • App directory: $APP_DIR"
echo "  • Backup directory: $BACKUP_DIR"
echo ""
echo -e "${YELLOW}Security:${NC}"
echo "  • Firewall: Enabled (ports 22, 80, 443 open)"
echo "  • Fail2ban: Installed"
echo "  • Unattended upgrades: Enabled"
echo ""
