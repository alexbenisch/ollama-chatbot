#!/bin/bash
# Quick access to ChromaDB container shell and utilities

SERVER="root@46.224.96.79"
CONTAINER="chromadb"

case "${1:-shell}" in
  shell)
    echo "Accessing ChromaDB container shell..."
    ssh -t $SERVER "docker exec -it $CONTAINER /bin/sh"
    ;;

  logs)
    LINES="${2:-50}"
    echo "Fetching last $LINES lines of logs..."
    ssh $SERVER "docker logs --tail $LINES -f $CONTAINER"
    ;;

  stats)
    echo "Container resource usage:"
    ssh $SERVER "docker stats $CONTAINER --no-stream"
    ;;

  collections)
    echo "Checking collections..."
    ssh $SERVER "docker exec $CONTAINER ls -la /data/ | grep '^d' | grep -E '[0-9a-f]{8}-[0-9a-f]{4}'"
    echo ""
    echo "Database size:"
    ssh $SERVER "docker exec $CONTAINER ls -lh /data/chroma.sqlite3"
    ;;

  vacuum)
    echo "Running vacuum on ChromaDB database..."
    ssh $SERVER "docker exec $CONTAINER /usr/local/bin/chroma vacuum --path /data"
    ;;

  restart)
    echo "Restarting ChromaDB container..."
    ssh $SERVER "docker restart $CONTAINER"
    ;;

  *)
    echo "Usage: $0 {shell|logs|stats|collections|vacuum|restart}"
    echo ""
    echo "Commands:"
    echo "  shell       - Access container shell (interactive)"
    echo "  logs [N]    - Show last N lines of logs (default 50)"
    echo "  stats       - Show resource usage"
    echo "  collections - List collections and database info"
    echo "  vacuum      - Optimize database"
    echo "  restart     - Restart the container"
    exit 1
    ;;
esac
