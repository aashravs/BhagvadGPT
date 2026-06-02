# BhagvadGPT

BhagvadGPT is a Retrieval-Augmented Generation (RAG) system that provides contextual spiritual guidance based on the Bhagavad Gita. It retrieves semantically relevant verses from a vector database of all 700 verses, generates grounded responses using a large language model, and verifies each response against the source material using an automated hallucination detection pipeline.

## Table of Contents

- [Architecture](#architecture)
- [Knowledge Base](#knowledge-base)
- [Hallucination Detection](#hallucination-detection)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Setup and Installation](#setup-and-installation)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Deployment](#deployment)
- [License](#license)

## Architecture

The system consists of two independent services connected via HTTP, orchestrated by Docker Compose alongside supporting infrastructure.

```
User (Browser)
     |
     v
LibreChat Frontend (Node.js, port 3080)
     |
     |--- MongoDB (port 27017, authenticated)      [user accounts, chat history, sessions]
     |--- MeiliSearch (port 7700)                   [full-text search over conversations]
     |--- RAG API --> pgvector (PostgreSQL)          [LibreChat's built-in RAG feature]
     |
     v  HTTP (OpenAI-compatible API)
BhagvadGPT Backend (FastAPI, port 8000)
     |
     |--- ChromaDB (embedded, local)                [700 verse embeddings, 384-dim vectors]
     |--- Groq API (external, cloud)                [Llama 3.3 70B inference]
     |--- Verification Module (embedded)            [cosine similarity grounding check]
```

All services communicate over a private Docker network. Only ports 3080 (frontend) and 8000 (backend API) are exposed to the host.

## Knowledge Base

- **Source**: All 700 verses across 18 chapters of the Bhagavad Gita
- **Data file**: `bhagvadgpt-backend/all_verses.json` (~1.5 MB)
- **Per-verse fields**: Sanskrit shloka, English translation, custom purport, modern thematic tags, chapter/verse reference
- **Searchable document**: Each verse is stored as a composite of `Themes + Purport + Translation` (English only), averaging 200-400 words per entry
- **Total embedded corpus**: approximately 210,000 words across 700 documents
- **Embedding model**: `all-MiniLM-L6-v2` (384-dimensional vectors, ~80 MB)
- **Vector database**: ChromaDB with persistent local storage
- **Retrieval**: Top-3 semantically similar verses per query using cosine similarity

Sanskrit text is stored as metadata and returned in responses but is excluded from the embedding and search process to avoid confusing the English-trained embedding model.

## Hallucination Detection

Every response passes through a verification module before being returned to the user. The system operates at the chunk level, not sentence level.

**Pipeline**:

1. The LLM response is split into typed chunks: `verse`, `translation`, `explanation`, and `other` (boilerplate)
2. Each scoreable chunk is embedded using the same `all-MiniLM-L6-v2` model
3. Cosine similarity is computed against two reference embeddings derived from the retrieved source documents:
   - Primary: extracted Translation and Purport sections
   - Secondary: full raw document text
4. The higher similarity score is taken for each chunk

**Classification thresholds**:

| Cosine Similarity | Label |
|---|---|
| >= 0.50 | Grounded |
| 0.35 - 0.49 | Weakly Grounded |
| < 0.35 | Possibly Hallucinated |

**Aggregation**: Chunk scores are weighted by type (explanation: 2.0x, verse: 1.5x, translation: 1.0x). The final status is determined by the proportion of grounded chunks across the response.

**Limitations**: No formal benchmark dataset exists for this domain. The system reliably catches fabricated verses and incorrect translations but may produce borderline scores for valid explanations that paraphrase the source material. It functions as a confidence signal, not a hard filter.

## Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| Frontend | LibreChat (Node.js, React, TypeScript) | Chat interface, user authentication, session management |
| Backend API | FastAPI (Python 3.11) | Verse retrieval, prompt construction, LLM interaction |
| Vector Database | ChromaDB | Semantic search over Gita verse embeddings |
| LLM Provider | Groq (Llama 3.3 70B Versatile) | Response generation |
| Embedding Model | all-MiniLM-L6-v2 (sentence-transformers) | Embedding generation for search and verification |
| Application Database | MongoDB 8.0 | User accounts, chat history, session storage |
| Search Engine | MeiliSearch | Full-text search over past conversations |
| Vector Store (LibreChat) | pgvector (PostgreSQL) | LibreChat's built-in RAG feature |
| Containerization | Docker, Docker Compose | Service orchestration and deployment |

## Project Structure

```
BhagavadGPT/
|
|-- bhagvadgpt-backend/              # FastAPI backend service
|   |-- main.py                      # API endpoints, GroqKeyRotator, prompt template
|   |-- build_db.py                  # Builds ChromaDB vector database from all_verses.json
|   |-- all_verses.json              # 700 Gita verses (shloka, translation, purport, themes)
|   |-- verification/
|   |   |-- verifier.py              # Chunk-level hallucination detection module
|   |-- requirements.txt             # Python dependencies (pinned versions)
|   |-- Dockerfile                   # Multi-stage build: installs deps, builds vector DB, runs API
|   |-- .dockerignore
|   |-- .env.example                 # Template for API keys
|
|-- BhagvadGPT-frontend/             # LibreChat-based frontend
|   |-- docker-compose.yml           # Orchestrates all 6 services
|   |-- librechat_config.yaml        # LibreChat configuration (endpoints, model settings)
|   |-- custom-theme.css             # Saffron-themed UI customization
|   |-- mongo-init.js                # MongoDB user initialization script
|   |-- .env.example                 # Template for frontend environment variables
|   |-- client/                      # React frontend source
|   |-- api/                         # LibreChat backend source
|   |-- packages/                    # Shared packages
|
|-- .gitignore
|-- LICENSE
|-- README.md
```

## Setup and Installation

### Prerequisites

- Docker and Docker Compose
- A Groq API key (free tier available at https://console.groq.com/keys)

### Installation

1. Clone the repository:

```bash
git clone https://github.com/aashravs/BhagvadGPT.git
cd BhagvadGPT
```

2. Configure the backend environment:

```bash
cp bhagvadgpt-backend/.env.example bhagvadgpt-backend/.env
```

Edit `bhagvadgpt-backend/.env` and add your Groq API key(s):

```
GROQ_API_KEY_1=gsk_your_first_key_here
GROQ_API_KEY_2=gsk_your_second_key_here
GROQ_API_KEY_3=gsk_your_third_key_here
```

The backend supports up to 9 keys and rotates between them automatically to maximize rate limits. A single key is sufficient to get started.

3. Configure the frontend environment:

```bash
cp BhagvadGPT-frontend/.env.example BhagvadGPT-frontend/.env
```

Edit `BhagvadGPT-frontend/.env` and set:
- `JWT_SECRET` and `JWT_REFRESH_SECRET` (generate at https://www.librechat.ai/toolkit/creds_generator)
- `CREDS_KEY` and `CREDS_IV` (same generator)
- `MONGO_INITDB_ROOT_PASSWORD` (choose a strong password)
- `GROQ_API_KEY_1`, `GROQ_API_KEY_2`, `GROQ_API_KEY_3` (same keys as backend)

4. Start all services:

```bash
cd BhagvadGPT-frontend
docker compose up -d --build
```

The first build takes 5-10 minutes as it downloads dependencies and builds the verse embedding database inside the container. Subsequent starts take seconds.

5. Access the application at `http://localhost:3080`. Create an account and begin asking questions.

## Configuration

### API Key Rotation

The backend implements round-robin key rotation across multiple Groq API keys. When a rate limit is hit on one key, the system automatically retries with the next available key. Environment variables follow the pattern `GROQ_API_KEY_1`, `GROQ_API_KEY_2`, etc.

### MongoDB Authentication

MongoDB runs with authentication enabled. The root credentials are set via `MONGO_INITDB_ROOT_USERNAME` and `MONGO_INITDB_ROOT_PASSWORD` in the frontend `.env` file. The connection string uses `authSource=admin`.

### Safety Filters

The prompt template includes built-in safety filters for:
- Suicide and self-harm queries (responds with crisis helpline numbers)
- Violence and illegal activity queries (declines with a message about peace)
- Out-of-domain queries (redirects to Gita-relevant topics)
- Non-questions such as greetings (prompts the user to ask a question)

Human emotions, workplace stress, relationship conflicts, and ethical dilemmas in modern contexts are treated as valid spiritual inquiries and are answered with relevant verses.

## API Reference

The backend exposes an OpenAI-compatible API.

### POST /v1/chat/completions

Accepts a chat completion request and returns a response grounded in Gita verses.

**Request**:

```json
{
  "messages": [
    {
      "role": "user",
      "content": "How do I deal with anxiety about the future?"
    }
  ],
  "model": "bhagvadgpt",
  "stream": false
}
```

**Response**: Standard OpenAI chat completion format. The response body includes the relevant Sanskrit verses, English translations, and a personalized explanation connecting the teaching to the user's question. A groundedness score is appended at the end.

Streaming is supported by setting `"stream": true`.

### GET /v1/models

Returns the list of available models. Currently returns a single model: `bhagvadgpt`.

## Deployment

The application is containerized and can be deployed on any platform that supports Docker Compose:

- **Oracle Cloud Free Tier**: 4 ARM cores, 24 GB RAM (recommended for zero-cost hosting)
- **DigitalOcean**: $12/month droplet with 4 GB RAM
- **Railway**: Usage-based pricing, approximately $15-25/month
- **Any VPS**: Ubuntu 22.04+ with Docker installed

For production deployments, configure a reverse proxy (Nginx or Caddy) with HTTPS and point your domain's DNS records to the server's IP address.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

## Acknowledgments

- The Bhagavad Gita, the source text that powers this application
- [LibreChat](https://github.com/danny-avila/LibreChat) for the chat interface framework
- [Groq](https://groq.com/) for high-speed LLM inference
- [ChromaDB](https://www.trychroma.com/) for the vector database
- [sentence-transformers](https://www.sbert.net/) for embedding models
