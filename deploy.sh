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

# Verify required environment variables
REQUIRED_VARS=("SECRET_KEY" "JWT_SECRET_KEY" "DATABASE_URL")
for var in "${REQUIRED_VARS[@]}"; do
    if ! grep -q "^${var}=" .env; then
        echo -e "${RED}Error: ${var} is not set in .env${NC}"
        exit 1
    fi
done

# Warn about default values
if grep -q "your-super-secret-key" .env; then
    echo -e "${YELLOW}⚠ WARNING: SECRET_KEY is using default value. Change immediately!${NC}"
fi

if grep -q "your-jwt-secret-key" .env; then
    echo -e "${YELLOW}⚠ WARNING: JWT_SECRET_KEY is using default value. Change immediately!${NC}"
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
docker compose exec -T api python -m alembic upgrade head || {
    echo -e "${YELLOW}⚠ Migration may have already been applied or DB not ready yet.${NC}"
    echo "You can run migrations manually:"
    echo "  docker compose exec api python -m alembic upgrade head"
}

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
    echo "  → Health:     http://localhost:${NGINX_PORT:-80}/health"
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