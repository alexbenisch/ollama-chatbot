#!/bin/bash
# Migrate ChromaDB data to correct volume mount
set -e

SERVER="root@46.224.96.79"
CONTAINER="chromadb"
COMPOSE_DIR="/opt/local-ollama-chatbot/docker"

echo "================================"
echo "ChromaDB Volume Migration"
echo "================================"
echo ""

echo "[1] Creating backup of current data..."
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER tar czf /tmp/chromadb_backup.tar.gz -C /data ."
ssh -o StrictHostKeyChecking=no $SERVER "docker cp $CONTAINER:/tmp/chromadb_backup.tar.gz /tmp/chromadb_backup.tar.gz"
echo "✓ Backup created at /tmp/chromadb_backup.tar.gz on server"
echo ""

echo "[2] Current data location:"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER du -sh /data"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER ls -lh /data/chroma.sqlite3"
echo ""

echo "[3] Stopping container..."
ssh -o StrictHostKeyChecking=no $SERVER "cd $COMPOSE_DIR && docker-compose stop chromadb"
echo "✓ Container stopped"
echo ""

echo "[4] Copying current docker-compose.yml and updating..."
scp -o StrictHostKeyChecking=no docker/docker-compose.yml $SERVER:$COMPOSE_DIR/docker-compose.yml
echo "✓ Updated docker-compose.yml uploaded"
echo ""

echo "[5] Starting container with new volume mount..."
ssh -o StrictHostKeyChecking=no $SERVER "cd $COMPOSE_DIR && docker-compose up -d chromadb"
sleep 5
echo "✓ Container started"
echo ""

echo "[6] Restoring data to new volume location..."
ssh -o StrictHostKeyChecking=no $SERVER "docker cp /tmp/chromadb_backup.tar.gz $CONTAINER:/tmp/chromadb_backup.tar.gz"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER sh -c 'cd /data && tar xzf /tmp/chromadb_backup.tar.gz'"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER rm /tmp/chromadb_backup.tar.gz"
echo "✓ Data restored"
echo ""

echo "[7] Verifying data..."
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER ls -lah /data"
echo ""
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER du -sh /data"
echo ""

echo "[8] Restarting container to ensure clean state..."
ssh -o StrictHostKeyChecking=no $SERVER "docker restart $CONTAINER"
sleep 3
echo "✓ Container restarted"
echo ""

echo "[9] Final verification..."
ssh -o StrictHostKeyChecking=no $SERVER "docker ps --filter 'name=$CONTAINER' --format 'Status: {{.Status}}'"
echo ""

echo "================================"
echo "Migration Complete!"
echo "================================"
echo ""
echo "Backup location: /tmp/chromadb_backup.tar.gz (on server)"
echo "You can remove it after verifying everything works:"
echo "  ssh $SERVER 'rm /tmp/chromadb_backup.tar.gz'"
