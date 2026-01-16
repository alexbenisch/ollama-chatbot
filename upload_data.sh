#!/bin/bash

# Upload CSV data to chatbot RAG system
# Usage: ./upload_data.sh [username] [password]
#
# This script uploads CSV files from the data directory to the RAG system.
# Each CSV file should have 'question' and 'answer' columns.

set -e

# Configuration - customize these for your deployment
API_URL="${API_URL:-http://localhost:8000/documents/upload-csv}"
DATA_DIR="${DATA_DIR:-./data/sample/}"

# Get credentials
if [ -n "$1" ] && [ -n "$2" ]; then
  AUTH_USER="$1"
  AUTH_PASS="$2"
else
  # Try to read from docker/.env if it exists
  if [ -f "docker/.env" ]; then
    AUTH_USER=$(grep AUTH_USERNAME docker/.env | cut -d '=' -f2)
    AUTH_PASS=$(grep AUTH_PASSWORD docker/.env | cut -d '=' -f2)
  else
    echo "Error: Credentials not provided and docker/.env not found"
    echo "Usage: $0 <username> <password>"
    echo ""
    echo "Or set environment variables:"
    echo "  API_URL=https://your-chatbot.example.com/documents/upload-csv"
    echo "  DATA_DIR=./data/your-data/"
    exit 1
  fi
fi

# Check if data directory exists
if [ ! -d "$DATA_DIR" ]; then
  echo "Error: Data directory not found: $DATA_DIR"
  exit 1
fi

echo "========================================="
echo "Uploading Data to RAG System"
echo "========================================="
echo "Target API: $API_URL"
echo "Data directory: $DATA_DIR"
echo ""

# Count total files
TOTAL_FILES=$(find "$DATA_DIR" -name "*.csv" | wc -l)
if [ "$TOTAL_FILES" -eq 0 ]; then
  echo "No CSV files found in $DATA_DIR"
  exit 0
fi

echo "Found $TOTAL_FILES CSV file(s) to upload"
echo ""

# Upload each CSV file
SUCCESS_COUNT=0
FAIL_COUNT=0

for csv_file in "$DATA_DIR"/*.csv; do
  if [ -f "$csv_file" ]; then
    FILENAME=$(basename "$csv_file")
    echo -n "Uploading: $FILENAME ... "

    RESPONSE=$(curl -s -u "$AUTH_USER:$AUTH_PASS" \
      -F "file=@$csv_file" \
      -F "question_column=question" \
      -F "answer_column=answer" \
      "$API_URL")

    if echo "$RESPONSE" | grep -q '"success":true'; then
      echo "Success"
      SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
    else
      echo "Failed"
      echo "  Response: $RESPONSE"
      FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
  fi
done

echo ""
echo "========================================="
echo "Upload Summary"
echo "========================================="
echo "Total files: $TOTAL_FILES"
echo "Successful: $SUCCESS_COUNT"
echo "Failed: $FAIL_COUNT"
echo ""

if [ "$FAIL_COUNT" -gt 0 ]; then
  exit 1
fi
