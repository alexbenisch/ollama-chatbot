#!/bin/bash
# Test script for strict_mode validation with decreasing relevance

API_URL="${API_URL:-http://localhost:8000/chat}"

echo "=========================================="
echo "Testing Strict Mode with 10 Questions"
echo "Relevance: High -> Low"
echo "=========================================="
echo ""

# Question 1: Highly relevant - exact match from document
echo "1. HIGHLY RELEVANT: Exact question from FAQ"
echo "Question: What is your return policy?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is your return policy?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 2: Very relevant - paraphrased from document
echo "2. VERY RELEVANT: Paraphrased - delivery process"
echo "Question: How does shipping work?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "How does shipping work?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 3: Relevant - about product details
echo "3. RELEVANT: About product specifications"
echo "Question: What are the product dimensions?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What are the product dimensions?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 4: Related - packaging
echo "4. RELATED: About packaging/delivery"
echo "Question: How is the product packaged?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "How is the product packaged?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 5: Somewhat related - general product question
echo "5. SOMEWHAT RELATED: General product question"
echo "Question: Which product is best for me?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Which product is best for me?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 6: Tangentially related - general advice
echo "6. TANGENTIALLY RELATED: General advice"
echo "Question: How can I make a better purchasing decision?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "How can I make a better purchasing decision?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 7: Barely related - general shopping
echo "7. BARELY RELATED: About shopping"
echo "Question: What should I consider when buying online?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What should I consider when buying online?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 8: Unrelated - different topic
echo "8. UNRELATED: Different topic"
echo "Question: How does a vacuum cleaner work?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "How does a vacuum cleaner work?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 9: Completely irrelevant - general knowledge
echo "9. COMPLETELY IRRELEVANT: General knowledge"
echo "Question: What is the capital of France?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is the capital of France?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

# Question 10: Completely irrelevant - math
echo "10. COMPLETELY IRRELEVANT: Math question"
echo "Question: What is 25 multiplied by 4?"
curl -s -u "$AUTH" -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is 25 multiplied by 4?",
    "strict_mode": true,
    "use_rag": true
  }' | jq -r '.response' | head -3
echo ""
echo "---"
echo ""

echo "=========================================="
echo "Test completed!"
echo "=========================================="
