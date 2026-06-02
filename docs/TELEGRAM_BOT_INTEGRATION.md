# Telegram Bot Integration for Ilm AI

## Overview

The Telegram bot integration provides a conversational interface for Ilm AI users, enabling:

- **Daily Learning Reminders** - Automated notifications at user-specified times
- **Streak Tracking** - Gamification through learning streak visualization
- **Quick 5-Question Quizzes** - Fast knowledge checks from study materials
- **Account Linking** - Secure connection between Telegram and Ilm AI accounts
- **Multilingual Support** - English, Uzbek, and Russian interfaces

## Architecture

```
┌─────────────────┐     Webhook      ┌─────────────────┐
│    Telegram     │ ───────────────► │   FastAPI App   │
│     Servers     │ ◄─────────────── │   (Ilm AI)      │
└─────────────────┘    Response      └────────┬────────┘
                                              │
                                              ▼
                                     ┌─────────────────┐
                                     │   PostgreSQL    │
                                     │    Database     │
                                     └─────────────────┘
```

### Components

1. **`backend/app/models/telegram.py`** - Database models
   - `TelegramUser` - Links Telegram accounts to Ilm AI users
   - `TelegramReminder` - Tracks sent reminders
   - `TelegramStreak` - Gamification streak data

2. **`backend/app/services/telegram_bot.py`** - Core bot logic
   - `TelegramBotService` - Main bot handler with async methods
   - Command handlers (`/start`, `/help`, `/quiz`, `/streak`, etc.)
   - Daily reminder scheduler
   - Multilingual translation system

3. **`backend/app/routes/telegram.py`** - FastAPI endpoints
   - `/api/v1/telegram/webhook` - Webhook receiver
   - `/api/v1/telegram/info` - Bot status
   - `/api/v1/telegram/webhook/set` - Configure webhook
   - `/api/v1/telegram/link/*` - Account linking
   - `/api/v1/telegram/user/*` - User preferences

## Setup

### 1. Create a Telegram Bot

1. Open Telegram and search for [@BotFather](https://t.me/botfather)
2. Send `/newbot` and follow the prompts
3. Copy the bot token (looks like: `1234567890:ABCdefGHIjklMNOpqrsTUVwxyz`)

### 2. Configure Environment Variables

Add to your `.env` file:

```bash
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_WEBHOOK_URL=https://your-domain.com/api/v1/telegram/webhook
```

### 3. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

The required packages (`python-telegram-bot==20.7`) are already in requirements.txt.

### 4. Run Database Migrations

```bash
cd backend
alembic upgrade head
```

This creates the following tables:
- `telegram_users`
- `telegram_reminders`
- `telegram_streaks`

### 5. Set the Webhook

After deploying your application, configure the webhook:

```bash
curl -X POST https://your-domain.com/api/v1/telegram/webhook/set \
  -H "Content-Type: application/json" \
  -d '{"webhook_url": "https://your-domain.com/api/v1/telegram/webhook"}'
```

Or verify the webhook was set automatically by checking:

```bash
curl https://your-domain.com/api/v1/telegram/info
```

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message and account setup |
| `/help` | Show all available commands |
| `/quiz` | Start a quick 5-question quiz |
| `/streak` | View learning streak statistics |
| `/remind` | Set daily reminder time |
| `/language` | Change bot language |
| `/unlink` | Disconnect Telegram account |

## Account Linking Flow

1. User starts the bot with `/start`
2. Bot creates a placeholder account and shows a "Link Account" button
3. User clicks the button or uses the link code
4. User enters the code in the Ilm AI web app (Settings > Connected Accounts)
5. Accounts are linked, enabling personalized features

### API-Based Linking

```python
# Generate a link code
POST /api/v1/telegram/link/generate-code?telegram_id=123456789

# Link accounts
POST /api/v1/telegram/link
{
  "telegram_id": "123456789",
  "link_code": "abc123",
  "user_email": "user@example.com"
}
```

## Daily Reminders

Reminders are sent automatically based on user preferences:

1. User sets reminder time with `/remind`
2. Bot stores the time in `HH:MM` format
3. Every minute, the system checks for users who should receive reminders
4. Personalized messages include:
   - User's name
   - Current streak
   - Daily learning goal

### Manual Reminder Trigger

```bash
curl -X POST https://your-domain.com/api/v1/telegram/reminders/send
```

## Streak Tracking

Streaks are calculated based on daily activity:

- **Activity Triggers**: Taking a quiz, completing a learning session
- **Calculation**: Consecutive days with at least one activity
- **Storage**: JSON activity log in `telegram_streaks.activity_log`

### Streak Data Structure

```json
{
  "current_streak": 7,
  "best_streak": 14,
  "last_activity_date": "2024-01-15",
  "activity_log": {
    "2024-01-09": true,
    "2024-01-10": true,
    "2024-01-11": true,
    "2024-01-12": true,
    "2024-01-13": true,
    "2024-01-14": true,
    "2024-01-15": true
  }
}
```

## Quick Quizzes

The `/quiz` command generates a 5-question quiz from the user's study materials:

1. Checks if user has uploaded documents
2. Generates questions using the existing QuizService
3. Presents questions one at a time with inline buttons
4. Shows results with score and feedback
5. Records activity for streak tracking

### Quiz Flow

```
User: /quiz
Bot: 🧠 Quick Quiz Time! (5 questions)

Bot: Question 1/5
     What is the capital of France?
     A) London    B) Paris
     C) Berlin    D) Madrid
     [Inline buttons for each option]

User: [clicks B]

Bot: Question 2/5
     ...

Bot: 🎯 Quiz Complete!
     Score: 4/5 (80%)
     👍 Good job! Keep practicing.
```

## Multilingual Support

The bot supports three languages with automatic detection:

| Code | Language | Flag |
|------|----------|------|
| `en` | English | 🇬🇧 |
| `uz` | Uzbek | 🇺🇿 |
| `ru` | Russian | 🇷🇺 |

### Adding New Languages

Add translations to `TRANSLATIONS` dict in `telegram_bot.py`:

```python
TRANSLATIONS = {
    "en": {
        "welcome": "Welcome, {name}!",
        # ... more keys
    },
    "new_lang": {
        "welcome": "New language welcome message",
        # ... more keys
    },
}
```

## Deployment

### Docker Deployment

Create a `docker-compose.yml`:

```yaml
version: '3.8'

services:
  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      - TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}
      - TELEGRAM_WEBHOOK_URL=https://your-domain.com/api/v1/telegram/webhook
      - DATABASE_URL=postgresql://user:pass@db:5432/ilm_ai
    depends_on:
      - db

  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: ilm_ai
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

### Nginx Configuration

```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    ssl_certificate /path/to/certificate.crt;
    ssl_certificate_key /path/to/private.key;
    
    client_max_body_size 50M;
    
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # Telegram webhook specific
    location /api/v1/telegram/webhook {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Telegram webhook verification
        proxy_set_header X-Forwarded-Host $host;
    }
}
```

### HTTPS Requirement

Telegram requires HTTPS for webhooks. Use Let's Encrypt for free SSL:

```bash
sudo certbot --nginx -d your-domain.com
```

### Production Checklist

- [ ] Set `TELEGRAM_BOT_TOKEN` in environment
- [ ] Set `TELEGRAM_WEBHOOK_URL` to HTTPS URL
- [ ] Configure `APP_ENV=production`
- [ ] Set up SSL certificate
- [ ] Run database migrations
- [ ] Test webhook with `/api/v1/telegram/health`
- [ ] Verify bot responds to `/start`

## Monitoring

### Health Check

```bash
curl https://your-domain.com/api/v1/telegram/health
```

Response:
```json
{
  "status": "healthy",
  "bot_configured": true,
  "webhook_url": "https://your-domain.com/api/v1/telegram/webhook"
}
```

### Bot Info

```bash
curl https://your-domain.com/api/v1/telegram/info
```

### Logs

Monitor bot activity:

```bash
# View recent logs
docker logs ilm-ai-web --tail 100

# Follow logs
docker logs -f ilm-ai-web | grep "Telegram"
```

## Troubleshooting

### Webhook Not Receiving Updates

1. Verify webhook URL is accessible:
   ```bash
   curl -I https://your-domain.com/api/v1/telegram/webhook
   ```

2. Check SSL certificate is valid:
   ```bash
   curl -v https://your-domain.com/api/v1/telegram/webhook
   ```

3. Re-set the webhook:
   ```bash
   curl -X POST https://your-domain.com/api/v1/telegram/webhook/set
   ```

### Bot Not Responding

1. Check bot token is correct
2. Verify bot is initialized: `GET /api/v1/telegram/info`
3. Check logs for errors

### Database Errors

1. Run migrations: `alembic upgrade head`
2. Check database connection
3. Verify `telegram_users`, `telegram_reminders`, `telegram_streaks` tables exist

## API Reference

### Webhook Endpoint

**POST** `/api/v1/telegram/webhook`

Receives updates from Telegram. No authentication required (Telegram verifies via token in URL if set).

### Bot Management

**GET** `/api/v1/telegram/info`

Returns bot information and webhook status.

**POST** `/api/v1/telegram/webhook/set`

Sets the webhook URL.

**POST** `/api/v1/telegram/webhook/delete`

Deletes the webhook (for switching to polling mode).

### Account Linking

**GET** `/api/v1/telegram/link/status?telegram_id=123`

Gets linking status for a Telegram account.

**POST** `/api/v1/telegram/link`

Links a Telegram account to an Ilm AI account.

**POST** `/api/v1/telegram/link/generate-code?telegram_id=123`

Generates a linking code.

### User Management

**GET** `/api/v1/telegram/user/{telegram_id}`

Gets user information and preferences.

**PATCH** `/api/v1/telegram/user/{telegram_id}/preferences`

Updates user preferences (language, reminders).

**DELETE** `/api/v1/telegram/user/{telegram_id}/unlink`

Unlinks a Telegram account.

### Reminders

**POST** `/api/v1/telegram/reminders/send`

Manually triggers sending daily reminders.