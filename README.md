# Ilm AI - Intelligent Learning Management System

A comprehensive RAG-based educational platform with AI-powered quiz generation, personalized learning plans, and document-based Q&A.

## Features

- **📚 Document Processing** - Upload PDFs, DOCX, TXT files and process them into searchable embeddings
- **🧠 AI Quiz Generation** - Generate quizzes from your documents with multiple question types
- **📈 Learning Plans** - AI creates personalized day-by-day learning plans
- **💬 RAG Chat** - Ask questions and get answers grounded in your uploaded materials
- **📱 Telegram Bot** - Get reminders and quick quizzes via Telegram
- **💳 Subscriptions** - Stripe-powered premium features

## Tech Stack

### Backend
- **FastAPI** (Python 3.11)
- **PostgreSQL** with **pgvector** for vector storage
- **SQLAlchemy** ORM with Alembic migrations
- **OpenAI GPT-4o** for AI features
- **Redis** for caching

### Frontend
- **Next.js 14** with App Router
- **TypeScript**
- **Tailwind CSS** with shadcn/ui components
- **React Query** for data fetching

### Infrastructure
- **Docker** & **Docker Compose**
- **GitHub Actions** CI/CD
- **Sentry** for error monitoring

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- PostgreSQL 15+ (with pgvector extension)

### Using Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/ssamadjon3106/PROJECTS.git
cd ilm-ai

# Copy environment files
cp .env.example .env
cp frontend/.env.example frontend/.env

# Start all services
docker compose up -d

# The API will be available at http://localhost:8000
# The frontend will be available at http://localhost:3000
```

### Manual Setup

#### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Run database migrations
alembic upgrade head

# Start the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Start development server
npm run dev
```

## Project Structure

```
ilm-ai/
├── backend/
│   ├── app/
│   │   ├── models/         # Database models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── routes/         # API endpoints
│   │   ├── services/       # Business logic
│   │   ├── config.py       # Configuration
│   │   └── database.py     # Database connection
│   ├── alembic/            # Database migrations
│   ├── tests/              # Test suite
│   ├── main.py             # FastAPI entry point
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── app/            # Next.js App Router
│   │   ├── components/     # React components
│   │   ├── lib/            # Utilities & API client
│   │   └── hooks/          # Custom hooks
│   ├── package.json
│   └── next.config.js
├── docs/                   # Documentation
├── docker-compose.yml      # Docker services
├── Dockerfile              # Backend container
└── .github/workflows/      # CI/CD pipeline
```

## API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Environment Variables

### Backend (.env)

```env
# Application
APP_NAME="Ilm AI"
APP_ENV=development
SECRET_KEY=your-secret-key

# Database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ilm_ai

# OpenAI
OPENAI_API_KEY=sk-your-key
OPENAI_MODEL=gpt-4o-mini

# JWT
JWT_SECRET_KEY=your-jwt-secret

# Redis
REDIS_URL=redis://localhost:6379/0
```

### Frontend (.env)

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

## Development

### Running Tests

```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test
```

### Code Quality

```bash
# Backend linting
black . --check
isort --check-only .
flake8 .

# Frontend linting
npm run lint
```

### Pre-commit Hooks

```bash
# Install pre-commit hooks
pre-commit install
```

## Deployment

### Docker Production Build

```bash
docker build -t ilm-ai-backend .
docker run -p 8000:8000 ilm-ai-backend
```

### CI/CD

The project uses GitHub Actions for:
- Linting (Black, isort, flake8)
- Testing with coverage
- Security scanning (Bandit)
- Docker image building and pushing

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request