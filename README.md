# <span style="color:yellow">Us</span><span style="color:green">AI</span><span style="color:yellow">n</span> Bot

> *"I don't think limits."* — Usain Bolt

**Usain St. Leo Bolt**, born August 21, 1986 in Sherwood Content, Jamaica, is widely regarded as the greatest sprinter of all time. With 8 Olympic gold medals and world records of 9.58s (100m) and 19.19s (200m), the "Lightning Bolt" redefined what was humanly possible on the track. His explosive speed, charismatic personality, and iconic victory pose inspired millions around the globe to lace up their running shoes.

**UsAIn Bot** carries that spirit forward. It's an AI-powered running coach that helps you go from couch to finish line — whether your goal is a 5K, a marathon, or simply getting back in shape.

---

## What is UsAIn Bot?

UsAIn Bot is an intelligent running coach application that leverages **generative AI** to create, manage, and dynamically adapt personalized training programs. The app combines a local LLM (Ollama), voice interaction (TTS/STT), real-time weather data, and a modern web interface to deliver a complete coaching experience — 100% local, no cloud API required.

### Key Features

- **AI-Generated Training Programs** — Tell the coach your level, goal, and availability. A 4-step LLM pipeline generates a full structured program with weather-aware scheduling and progressive periodization.
- **Dynamic Program Adjustment** — After each session, submit your feedback (time, pace, feeling). The AI analyzes your performance and provides personalized recommendations.
- **Interactive Calendar** — Visualize all your sessions on a calendar with color-coded session types (easy run, tempo, intervals, long run, recovery).
- **Chat with Your Coach** — Real-time conversational interface with the AI coach via WebSocket. Ask questions, get advice, request program changes — with intermediate progress streaming.
- **Voice Interaction** — Speak to your coach (Speech-to-Text with faster-whisper) and listen to responses (Text-to-Speech with Piper TTS). Fully in French.
- **Weather-Aware Recommendations** — The AI checks weather conditions via Open-Meteo and avoids scheduling hard sessions on rainy days.
- **LLM Observability** — Full tracing of every AI interaction via Langfuse (traces, latency, prompts, responses) with automatic setup.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                       DOCKER COMPOSE                             │
│                                                                  │
│  ┌──────────────┐    ┌──────────────────────────────────────┐    │
│  │   Frontend   │    │            Backend                   │    │
│  │  React 18    │◄──►│         FastAPI + litellm            │    │
│  │  + nginx     │    │  ┌────────────────────────────────┐  │    │
│  │    :3000     │    │  │   Router LLM (intent classify) │  │    │
│  └──────────────┘    │  │          ┌─────┴─────┐         │  │    │
│                      │  │    ┌─────┤  Handlers ├─────┐   │  │    │
│  ┌──────────────┐    │  │    │     └───────────┘     │   │  │    │
│  │    Ollama    │◄───│  │ Converse Create Modify Weather │  │    │
│  │ ministral-3  │    │  │  (1 LLM) (4 LLM) (2 LLM) (1) │  │    │
│  │   :11434    │    │  └────────────────────────────────┘  │    │
│  └──────────────┘    │  Piper TTS | faster-whisper | SQLite │    │
│                      └──────────────────────────────────────┘    │
│  ┌──────────────┐                                                │
│  │   Langfuse   │    Observability: traces, latency, prompts     │
│  │    :3001     │    Auto-provisioned (no manual setup)          │
│  │  + Postgres  │                                                │
│  └──────────────┘                                                │
└──────────────────────────────────────────────────────────────────┘
```

### LLM Pipeline

Every user message goes through a **router + handler** pipeline:

```
User Message
     │
     ▼
┌──────────────┐
│  Router LLM  │  ← 1 LLM call: intent classification
│  (temp=0.1)  │     Returns: conversation | create_program | modify_program | weather
└──────┬───────┘
       │
  ┌────┴────┬──────────┬──────────┐
  ▼         ▼          ▼          ▼
CONVERSE  CREATE    MODIFY     WEATHER
(1 LLM)  PROGRAM   PROGRAM    (1 LLM)
         (4 LLM)   (2 LLM)
```

**Create Program — 4-step pipeline:**

| Step | Decision | Temperature |
|------|----------|-------------|
| 1 | Choose number + which training days | 0.3 |
| 2 | Define sessions (type, km, pace) — weather-aware | 0.2 |
| 3 | Plan weekly loads and periodization (base/build/deload/taper/race) | 0.3 |
| 4 | Write the full presentation message (total creative freedom) | 0.7 |

Between each LLM call, Python applies safety guardrails (max pace per level, volume caps, valid session types) but never overrides the LLM's creative coaching decisions.

### Tech Stack

| Layer | Technology | Role |
|-------|-----------|------|
| Frontend | React 18 + Vite + TailwindCSS | SPA with chat, calendar, forms |
| Calendar | react-big-calendar + moment | Month/week training views |
| Markdown | react-markdown + remark-gfm | Render AI responses (tables, lists, emojis) |
| Backend | FastAPI 0.115 + SQLAlchemy 2.0 | REST API + WebSocket |
| Database | SQLite | Lightweight, single file |
| LLM | Ollama + litellm 1.51 | Local inference, unified API wrapper |
| TTS | Piper TTS (fr_FR-siwis-medium) | French text-to-speech, fully local |
| STT | faster-whisper (base model) | French speech-to-text, fully local |
| Weather | Open-Meteo API | Free weather data, no API key needed |
| Monitoring | Langfuse 2 + PostgreSQL | LLM observability with auto-provisioning |
| Deployment | Docker Compose | Full orchestration, single command |

---

## Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- At least **4 GB RAM** available
- ~3 GB disk space for the LLM model (downloaded automatically)

### Deploy

```bash
# Clone the repository
git clone git@github.com:gorreclu/DATA12_Projet_IAGen.git
cd usain-bot

# Copy environment config
cp .env.example .env

# Start everything
docker compose up -d

# Wait for the model to download (first run only, ~5 min)
docker compose logs -f ollama-init
```

### Access

| Service | URL | Credentials |
|---------|-----|-------------|
| **UsAIn Bot** (app) | [http://localhost:3000](http://localhost:3000) | — |
| **FastAPI docs** | [http://localhost:8000/docs](http://localhost:8000/docs) | — |
| **Langfuse** (monitoring) | [http://localhost:3001](http://localhost:3001) | `admin@usainbot.local` / `admin123456` |
| **Ollama** (LLM API) | [http://localhost:11434](http://localhost:11434) | — |

### First Steps

1. Go to [http://localhost:3000/profile](http://localhost:3000/profile)
2. Fill in your runner profile (name, level, goal, available days, city)
3. Click **"Générer un Programme IA"**
4. Explore your program on the **Calendar**
5. After a session, click on it and submit your **feedback**
6. Chat with the coach for advice or program adjustments

---

## Project Structure

```
usain-bot/
├── docker-compose.yml          # All services orchestration
├── .env.example                # Environment variables template
├── frontend/
│   ├── Dockerfile              # Multi-stage build (node → nginx)
│   ├── nginx.conf              # Reverse proxy + SPA routing + WebSocket
│   ├── package.json
│   ├── tailwind.config.js      # Jamaican color theme
│   └── src/
│       ├── api/client.ts       # API client + WebSocket + TypeScript types
│       ├── components/
│       │   ├── Layout.tsx          # Page wrapper with Navbar
│       │   ├── Navbar.tsx          # Navigation bar with logo
│       │   ├── ChatMessage.tsx     # Markdown-rendered chat bubble
│       │   ├── AudioControls.tsx   # Push-to-talk STT button
│       │   ├── FeedbackForm.tsx    # Session feedback with auto-pace
│       │   └── ConfirmDialog.tsx   # Themed confirmation modal
│       └── pages/
│           ├── Dashboard.tsx       # Stats, next session, quick actions
│           ├── Chat.tsx            # WebSocket chat + TTS/STT
│           ├── Calendar.tsx        # Color-coded training calendar
│           ├── SessionDetail.tsx   # Session info + feedback + AI recommendation
│           └── Profile.tsx         # Runner profile + program generation
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py             # FastAPI entry point
│       ├── database.py         # SQLite + SQLAlchemy setup
│       ├── models.py           # 5 ORM models
│       ├── schemas.py          # Pydantic v2 request/response schemas
│       ├── routers/
│       │   ├── profile.py      # CRUD user profile
│       │   ├── program.py      # Program generation + retrieval
│       │   ├── sessions.py     # Sessions + feedback + AI recommendation
│       │   ├── chat.py         # WebSocket chat + step streaming
│       │   └── audio.py        # TTS + STT endpoints
│       ├── agent/
│       │   ├── llm.py          # litellm wrapper + Langfuse callbacks
│       │   ├── router.py       # Intent classification (LLM-based)
│       │   ├── handlers/
│       │   │   ├── conversation.py    # General coaching chat
│       │   │   ├── create_program.py  # 4-step program creation pipeline
│       │   │   ├── modify_program.py  # Program modification (2 LLM calls)
│       │   │   └── weather_advice.py  # Weather-based running advice
│       │   └── tools/
│       │       ├── generate_program.py  # Validation, DB persistence, guardrails
│       │       └── weather.py           # Open-Meteo forecast fetcher
│       └── services/
│           ├── tts.py              # Piper TTS wrapper
│           ├── stt.py              # faster-whisper STT wrapper
│           └── markdown_strip.py   # Clean markdown for TTS
└── docs/
    └── architecture.tex        # LaTeX architecture document (with diagrams)
```

---

## Langfuse Integration

[Langfuse](https://langfuse.com/) provides full observability over every LLM interaction:

- **Trace grouping**: Each user message generates a unique `trace_id` (UUID). All LLM calls triggered by that message (router + handler) are grouped under the same trace.
- **Automatic tracing**: `litellm.success_callback = ["langfuse"]` sends model, prompt, response, latency, and tokens to Langfuse automatically.
- **Zero setup**: The admin account, organization, project, and API keys are auto-provisioned on first startup via `LANGFUSE_INIT_*` environment variables — no manual configuration needed.
- **Dashboard**: Real-time overview at [http://localhost:3001](http://localhost:3001) (login: `admin@usainbot.local` / `admin123456`).

---

## Configuration

### Environment Variables (`.env`)

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `ministral-3:3b` | LLM model name (alt: `qwen2.5:1.5b`) |
| `WHISPER_MODEL` | `base` | STT model size (tiny/base/small/medium/large) |
| `LANGFUSE_ENABLED` | `true` | Enable/disable LLM tracing |
| `LANGFUSE_PUBLIC_KEY` | `pk-lf-usainbot-public` | Auto-created by Langfuse init |
| `LANGFUSE_SECRET_KEY` | `sk-lf-usainbot-secret` | Auto-created by Langfuse init |

---

## Team

Built as a POC for the **DATA712 — IA Générative** course at MS Télécom Paris.

Group project — 2025/2026.

---

## License

Academic project. Not intended for commercial use.
