#!/bin/bash
# ============================================================
# Ilm AI - Production Deployment Script
# ============================================================
set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}   Ilm AI - Production Deployment       ${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check for .env file
if [ ! -f .env ]; then
    echo -e "${RED}Error: .env file not found!${NC}"
    echo "Copy .env.example to .env and fill in your production values:"
    echo "  cp .env.example .env"
    echo "  vim .env"
    exit 1
fi

# Verify required production secrets before building images.
REQUIRED_VARS=("SECRET_KEY" "JWT_SECRET_KEY" "POSTGRES_PASSWORD" "S3_ENDPOINT_URL" "AWS_ACCESS_KEY_ID" "AWS_SECRET_ACCESS_KEY" "AWS_S3_BUCKET_NAME" "AWS_REGION" "EMAIL_FROM")
EMAIL_PROVIDER=$(sed -n 's/^EMAIL_PROVIDER=//p' .env | head -n 1)
EMAIL_PROVIDER=${EMAIL_PROVIDER:-brevo}
case "$EMAIL_PROVIDER" in
    brevo) REQUIRED_VARS+=("BREVO_API_KEY") ;;
    gmail) REQUIRED_VARS+=("GMAIL_SENDER_EMAIL" "GMAIL_OAUTH_CLIENT_ID" "GMAIL_OAUTH_CLIENT_SECRET" "GMAIL_OAUTH_REFRESH_TOKEN") ;;
    *) echo -e "${RED}Error: EMAIL_PROVIDER must be brevo or gmail.${NC}"; exit 1 ;;
esac
for var in "${REQUIRED_VARS[@]}"; do
    value=$(sed -n "s/^${var}=//p" .env | head -n 1)
    if [ -z "$value" ]; then
        echo -e "${RED}Error: ${var} must be set in .env${NC}"
        exit 1
    fi
    if [ "$var" = "POSTGRES_PASSWORD" ]; then
        if [ "$value" = "postgres" ] || [[ ! "$value" =~ ^[a-zA-Z0-9._~-]+$ ]]; then
            echo -e "${RED}Error: POSTGRES_PASSWORD must be unique and URL-safe (letters, digits, . _ ~ -).${NC}"
            exit 1
        fi
    elif [[ "$var" == AWS_* || "$var" == "S3_ENDPOINT_URL" || "$var" == "BREVO_API_KEY" || "$var" == "EMAIL_FROM" || "$var" == GMAIL_* ]]; then
        if [[ "$value" == your-* || "$value" == \<* || "$value" == *your-verified-domain.com* ]]; then
            echo -e "${RED}Error: ${var} must be set to a real value.${NC}"
            exit 1
        fi
    elif [ "${#value}" -lt 32 ] || [[ "$value" == your-* ]]; then
        echo -e "${RED}Error: ${var} must be a unique secret of at least 32 characters.${NC}"
        exit 1
    fi
done

if ! grep -qx 'STORAGE_TYPE=s3' .env; then
    echo -e "${RED}Error: production STORAGE_TYPE must be s3.${NC}"
    exit 1
fi

if [[ "$(sed -n 's/^S3_ENDPOINT_URL=//p' .env | head -n 1)" != https://* ]]; then
    echo -e "${RED}Error: S3_ENDPOINT_URL must be an HTTPS Neon Object Storage endpoint.${NC}"
    exit 1
fi

echo -e "${GREEN}[1/5] Pulling latest images...${NC}"
docker compose pull

echo ""
echo -e "${GREEN}[2/5] Building application images...${NC}"
docker compose build --no-cache

echo ""
echo -e "${GREEN}[3/5] Starting services...${NC}"
docker compose up -d

echo ""
echo -e "${GREEN}[4/5] Running database migrations...${NC}"
sleep 5  # Wait for database to be ready
docker compose exec -T api python -m alembic upgrade head

echo ""
echo -e "${GREEN}[5/5] Checking service health...${NC}"
sleep 3

# Check if all services are running
RUNNING=$(docker compose ps --services --filter "status=running" | wc -l | tr -d ' ')
TOTAL_SERVICES=$(docker compose config --services | wc -l | tr -d ' ')

if [ "$RUNNING" -ge 3 ]; then
    echo -e "${GREEN}✅ Deployment successful!${NC}"
    echo ""
    echo "Services running:"
    docker compose ps
    echo ""
    echo "Access your application at:"
    echo "  → Web app:    http://localhost:${NGINX_PORT:-80}"
    echo "  → API docs:   http://localhost:${NGINX_PORT:-80}/docs"
    echo "  → Readiness:  http://localhost:${NGINX_PORT:-80}/health/ready"
    echo ""
    echo "Useful commands:"
    echo "  docker compose logs -f [service]    # View logs"
    echo "  docker compose ps                   # View running services"
    echo "  docker compose down                 # Stop all services"
    echo "  docker compose exec api python -m alembic upgrade head  # Run migrations"
else
    echo -e "${RED}❌ Some services failed to start. Check logs:${NC}"
    docker compose logs
    exit 1
fi
