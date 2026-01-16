#!/bin/bash
# ChromaDB Container Diagnostic Script
# Run this on the chatbot server to diagnose ChromaDB

set -e

SERVER="root@46.224.96.79"
CONTAINER="chromadb"

echo "================================"
echo "ChromaDB Container Diagnostics"
echo "================================"
echo ""

echo "[1] Container Status:"
ssh -o StrictHostKeyChecking=no $SERVER "docker ps --filter 'name=$CONTAINER' --format 'ID: {{.ID}}\nName: {{.Names}}\nStatus: {{.Status}}\nImage: {{.Image}}'"
echo ""

echo "[2] ChromaDB Version:"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER /usr/local/bin/chroma --version"
echo ""

echo "[3] Container Logs (last 20 lines):"
ssh -o StrictHostKeyChecking=no $SERVER "docker logs --tail 20 $CONTAINER"
echo ""

echo "[4] Data Directory Structure:"
echo "--- /data (actual data location) ---"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER ls -lah /data"
echo ""
echo "--- /chroma (volume mount) ---"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER ls -lah /chroma"
echo ""

echo "[5] Disk Usage:"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER du -sh /data /chroma 2>/dev/null"
echo ""

echo "[6] Environment Variables:"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER env | grep -E '(CHROMA|PERSIST|DATA|SQLITE)'"
echo ""

echo "[7] Database Files:"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER find /data -type f 2>/dev/null"
echo ""

echo "[8] Browse Collections (Chroma CLI):"
ssh -o StrictHostKeyChecking=no $SERVER "docker exec $CONTAINER /usr/local/bin/chroma browse --path /data || echo 'Unable to browse collections'"
echo ""

echo "[9] Container Resource Usage:"
ssh -o StrictHostKeyChecking=no $SERVER "docker stats $CONTAINER --no-stream --format 'CPU: {{.CPUPerc}}\nMemory: {{.MemUsage}}\nNet I/O: {{.NetIO}}\nBlock I/O: {{.BlockIO}}'"
echo ""

echo "[10] Volume Mounts:"
ssh -o StrictHostKeyChecking=no $SERVER "docker inspect $CONTAINER --format '{{range .Mounts}}Source: {{.Source}}\nDestination: {{.Destination}}\nType: {{.Type}}\n---\n{{end}}'"
echo ""

echo "================================"
echo "Diagnostics Complete"
echo "================================"
