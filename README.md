
# SoulSync AI: Psych-Wellness Platform 🇳🇬

SoulSync AI is a culturally nuanced wellness platform designed for the Nigerian context. It combines local emotion detection (DistilRoBERTa) with the generative power of Gemini 1.5 Flash to provide empathetic, CBT-informed support in English and Nigerian Pidgin.

## 🚀 Key Features
- **Hybrid AI:** Local BERT-based emotion classification + Google Gemini conversational agents.
- **Safety First:** Automated crisis detection with localized Nigerian emergency resources.
- **Therapeutic Visuals:** Dynamic UI that changes themes and imagery based on detected emotions.
- **Mood Tracking:** A gratitude journal with AI-generated weekly growth summaries.
- **Dockerized:** Full-stack deployment with Docker Compose.

---

## 🛠️ Tech Stack
- **Frontend:** React (Vite), Redux Toolkit, Tailwind CSS, Recharts.
- **Backend:** FastAPI (Python), Google Generative AI (Gemini), HuggingFace Transformers.
- **Database:** Supabase (PostgreSQL & Auth).
- **Deployment:** Docker & Docker Compose.

---

## ⚙️ Setup Instructions

### 1. Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed.
- A [Supabase](https://supabase.com/) project.
- A [Google AI Studio](https://aistudio.google.com/) API Key.

### 2. Environment Configuration

Create a `.env` file in the **backend** folder:
```bash
SUPABASE_URL=your_supabase_url
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
GEMINI_API_KEY=your_gemini_api_key