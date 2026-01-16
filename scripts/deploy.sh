#!/bin/bash

set -e

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Local Ollama Chatbot - Deployment Script${NC}"
echo -e "${GREEN}=========================================${NC}"
echo ""

# Configuration
APP_DIR="${APP_DIR:-/opt/local-ollama-chatbot}"
BACKUP_DIR="${BACKUP_DIR:-/opt/backups/chatbot}"
REPO_URL="${REPO_URL:-https://github.com/alexbenisch/local-ollama-chatbot.git}"
DOCUMENTS_DIR="${1:-}"  # Optional first argument for documents directory

echo -e "${YELLOW}Configuration:${NC}"
echo "  APP_DIR: $APP_DIR"
echo "  BACKUP_DIR: $BACKUP_DIR"
echo "  REPO_URL: $REPO_URL"
if [ -n "$DOCUMENTS_DIR" ]; then
  echo "  DOCUMENTS_DIR: $DOCUMENTS_DIR"
fi
echo ""

# Check if running as root
if [ "$EUID" -eq 0 ]; then
  echo -e "${RED}Error: Do not run this script as root${NC}"
  echo "Run as regular user with sudo privileges"
  exit 1
fi

# Create directories
echo -e "${YELLOW}Creating directories...${NC}"
sudo mkdir -p $APP_DIR
sudo mkdir -p $BACKUP_DIR
sudo chown -R $USER:$USER $APP_DIR

# Navigate to app directory
cd $APP_DIR

# Backup current .env file
if [ -f docker/.env ]; then
  echo -e "${YELLOW}Backing up .env file...${NC}"
  cp docker/.env $BACKUP_DIR/.env.$(date +%Y%m%d_%H%M%S)
  RESTORE_ENV=true
else
  RESTORE_ENV=false
fi

# Pull or clone repository
if [ -d .git ]; then
  echo -e "${YELLOW}Pulling latest code...${NC}"
  git fetch origin main
  git reset --hard origin/main
  git clean -fd
else
  echo -e "${YELLOW}Cloning repository...${NC}"
  git clone $REPO_URL .
  git checkout main
fi

# Restore .env file
if [ "$RESTORE_ENV" = true ]; then
  LATEST_ENV=$(ls -t $BACKUP_DIR/.env.* 2>/dev/null | head -1)
  if [ -n "$LATEST_ENV" ]; then
    echo -e "${YELLOW}Restoring .env file...${NC}"
    cp $LATEST_ENV docker/.env
  fi
fi

# Check if .env exists
if [ ! -f docker/.env ]; then
  echo -e "${RED}ERROR: docker/.env not found${NC}"
  echo ""
  echo "Please create docker/.env before deploying:"
  echo "  1. cd $APP_DIR/docker"
  echo "  2. cp .env.example .env"
  echo "  3. Edit .env with your configuration"
  echo "  4. Run this script again"
  exit 1
fi

# Navigate to docker directory
cd docker

# Backup database if postgres is running
if docker ps 2>/dev/null | grep -q postgres; then
  echo -e "${YELLOW}Backing up database...${NC}"
  docker exec postgres pg_dump -U chatbot chatbot_db > $BACKUP_DIR/db_backup_$(date +%Y%m%d_%H%M%S).sql || true
  echo -e "${GREEN}✓ Database backed up${NC}"
fi

# Pull latest base images
echo -e "${YELLOW}Pulling latest Docker images...${NC}"
docker-compose pull ollama postgres caddy

# Build custom images
echo -e "${YELLOW}Building application images...${NC}"
docker-compose build --no-cache fastapi chat-ui

# Stop services
echo -e "${YELLOW}Stopping current services...${NC}"
docker-compose down --remove-orphans

# Start services
echo -e "${YELLOW}Starting services...${NC}"
docker-compose up -d

# Wait for services
echo -e "${YELLOW}Waiting for services to initialize...${NC}"
sleep 15

# Check and pull Ollama model
MODEL=$(grep OLLAMA_MODEL .env | cut -d '=' -f2)
echo -e "${YELLOW}Checking Ollama model: $MODEL${NC}"

# Wait for Ollama to be ready
for i in {1..30}; do
  if docker exec ollama ollama list &>/dev/null; then
    echo -e "${GREEN}✓ Ollama is ready${NC}"
    break
  fi
  echo "Waiting for Ollama... ($i/30)"
  sleep 2
done

# Pull model if not exists
if ! docker exec ollama ollama list | grep -q "${MODEL}"; then
  echo -e "${YELLOW}Pulling Ollama model: $MODEL (this may take several minutes)...${NC}"
  docker exec ollama ollama pull $MODEL
  echo -e "${GREEN}✓ Model pulled successfully${NC}"
else
  echo -e "${GREEN}✓ Model already exists${NC}"
fi

# Pull embedding model for RAG
echo -e "${YELLOW}Checking embedding model for RAG...${NC}"
if ! docker exec ollama ollama list | grep -q "nomic-embed-text"; then
  echo -e "${YELLOW}Pulling embedding model: nomic-embed-text...${NC}"
  docker exec ollama ollama pull nomic-embed-text
  echo -e "${GREEN}✓ Embedding model pulled successfully${NC}"
else
  echo -e "${GREEN}✓ Embedding model already exists${NC}"
fi

# Import knowledge base documents
echo ""
echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Importing Knowledge Base:${NC}"
echo -e "${GREEN}=========================================${NC}"

# Get credentials from .env
AUTH_USER=$(grep AUTH_USERNAME .env | cut -d '=' -f2)
AUTH_PASS=$(grep AUTH_PASSWORD .env | cut -d '=' -f2)

# Get FQDN from terraform variables if available
FQDN=$(grep -oP 'default\s*=\s*"\K[^"]+' "$APP_DIR/terraform/variables.tf" 2>/dev/null | grep -E '^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$' | head -1)

# Wait for API to be fully ready
for i in {1..30}; do
  # First try HTTPS with FQDN if available
  if [ -n "$FQDN" ] && curl -sf "https://${FQDN}/health" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ API is ready (via https://${FQDN})${NC}"
    break
  # Fallback to docker exec
  elif docker exec fastapi curl -sf http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "${GREEN}✓ API is ready (via docker exec)${NC}"
    break
  fi
  echo "Waiting for API to be ready... ($i/30)"
  sleep 2
done

FILES_IMPORTED=0

# Set API URL based on FQDN availability
if [ -n "$FQDN" ]; then
  API_URL="https://${FQDN}"
else
  # Fallback: use docker exec with localhost
  API_URL="http://localhost:8000"
  USE_DOCKER_EXEC=true
fi

# Only import documents if DOCUMENTS_DIR is provided
if [ -n "$DOCUMENTS_DIR" ]; then
  if [ ! -d "$DOCUMENTS_DIR" ]; then
    echo -e "${RED}Error: Documents directory not found: $DOCUMENTS_DIR${NC}"
    exit 1
  fi

  # Import text and markdown files
  for file in "$DOCUMENTS_DIR"/*.txt "$DOCUMENTS_DIR"/*.md; do
    if [ -f "$file" ]; then
      echo -e "${YELLOW}Importing: $(basename "$file")${NC}"
      RESPONSE=$(curl -s -u "$AUTH_USER:$AUTH_PASS" \
        -F "file=@$file" \
        "$API_URL/documents/upload")

      if echo "$RESPONSE" | grep -q '"success":true'; then
        CHUNKS=$(echo "$RESPONSE" | grep -oP '"chunks_created":\s*\K\d+' || echo "?")
        echo -e "${GREEN}✓ Imported $(basename "$file") ($CHUNKS chunks)${NC}"
        FILES_IMPORTED=$((FILES_IMPORTED + 1))
      else
        echo -e "${RED}✗ Failed to import $(basename "$file")${NC}"
        echo "Response: $RESPONSE"
      fi
    fi
  done

  # Import CSV files
  for csv_file in "$DOCUMENTS_DIR"/*.csv; do
    if [ -f "$csv_file" ]; then
      echo -e "${YELLOW}Importing CSV: $(basename "$csv_file")${NC}"
      RESPONSE=$(curl -s -u "$AUTH_USER:$AUTH_PASS" \
        -F "file=@$csv_file" \
        -F "question_column=question" \
        -F "answer_column=answer" \
        "$API_URL/documents/upload-csv")

      if echo "$RESPONSE" | grep -q '"success":true'; then
        DOCS_COUNT=$(echo "$RESPONSE" | grep -oP '"documents_created":\s*\K\d+' || echo "?")
        echo -e "${GREEN}✓ Imported $(basename "$csv_file") ($DOCS_COUNT Q&A pairs)${NC}"
        FILES_IMPORTED=$((FILES_IMPORTED + 1))
      else
        echo -e "${RED}✗ Failed to import $(basename "$csv_file")${NC}"
        echo "Response: $RESPONSE"
      fi
    fi
  done

  if [ $FILES_IMPORTED -gt 0 ]; then
    echo -e "${GREEN}✓ Successfully imported $FILES_IMPORTED document(s) to RAG database${NC}"
  else
    echo -e "${YELLOW}No documents found in: $DOCUMENTS_DIR${NC}"
  fi
else
  echo -e "${YELLOW}Skipping document import (no DOCUMENTS_DIR provided)${NC}"
  echo "Usage: $0 [documents_directory]"
fi

# Display service status
echo ""
echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Service Status:${NC}"
echo -e "${GREEN}=========================================${NC}"
docker-compose ps

# Run health checks
echo ""
echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Health Checks:${NC}"
echo -e "${GREEN}=========================================${NC}"

sleep 5

# Check FastAPI
if curl -sf http://localhost:8000/health > /dev/null; then
  echo -e "${GREEN}✓ FastAPI: Healthy${NC}"
else
  echo -e "${RED}✗ FastAPI: Health check failed${NC}"
fi

# Check containers
for service in ollama postgres caddy chat-ui; do
  if docker ps | grep -q $service; then
    echo -e "${GREEN}✓ ${service^}: Running${NC}"
  else
    echo -e "${RED}✗ ${service^}: Not running${NC}"
  fi
done

echo ""
echo -e "${GREEN}=========================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}=========================================${NC}"
echo ""
echo "Access Points:"
echo "  • Chat UI: http://localhost:3000"
echo "  • API: http://localhost:8000"
echo "  • API Docs: http://localhost:8000/docs"
echo ""
echo "To view logs:"
echo "  cd $APP_DIR/docker && docker-compose logs -f"
echo ""
