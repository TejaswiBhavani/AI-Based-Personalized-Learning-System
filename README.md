<div align="center">

# AI-Based Personalized Learning System

**An AI tutor that plans what you learn next, writes lessons at your level, and notices when you are struggling.**

[![Open the live site](https://img.shields.io/badge/Open_the_live_site-autolearnai.web.app-4f46e5?style=for-the-badge)](https://autolearnai.web.app)

![React 18](https://img.shields.io/badge/React_18-20232a?logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-3178c6?logo=typescript&logoColor=white)
![Flask 3](https://img.shields.io/badge/Flask_3-000000?logo=flask)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169e1?logo=postgresql&logoColor=white)
![Gemini 2.5 Flash-Lite](https://img.shields.io/badge/Gemini_2.5_Flash--Lite-1c69ff?logo=googlegemini&logoColor=white)
![Firebase](https://img.shields.io/badge/Firebase-dd2c00?logo=firebase&logoColor=white)

[Features](#features) · [How it works](#how-it-works) · [Run it locally](#run-it-locally) · [Deployment](#deployment) · [Research](#research)

<img src="docs/images/dashboard.png" alt="Dashboard with a study plan, a dropout risk score and a map of completed and locked topics" width="900">

</div>

> [!NOTE]
> The live site runs on free hosting. After 15 quiet minutes the server goes to sleep, so the first load can take about a minute.

## Features

| Feature | What it does |
|---|---|
| 🗺️ **Personal study plan** | Orders topics by what you already know. Score 70% or more on a topic's quiz to complete it and unlock the next ones. |
| 🎓 **AI Tutor** | Writes a lesson on any topic, adjusted to your age, results and learning style, then quizzes you and explains your mistakes. |
| 📄 **Study Buddy** | Turns a PDF or pasted notes into a quiz. |
| 🧭 **Learning roadmap** | Builds a step-by-step path for any goal you type in. |
| 💬 **Mood check-in** | Asks how you feel after a quiz and responds with a mini game, a calming story or a challenge. |
| 📈 **Progress** | Tracks streaks, badges, recent activity and a dropout risk score. |

Programming, mathematics and data science are built in. Type any other subject and the AI creates a topic map for it.

<div align="center">
<img src="docs/images/study-buddy.png" alt="Study Buddy page for turning a PDF or notes into a quiz" width="70%">
&nbsp;
<img src="docs/images/dashboard-phone.png" alt="The dashboard on a phone" width="17.5%">
</div>

## How it works

```mermaid
flowchart LR
    L([Learner]) --> W["React app<br/>Firebase Hosting + Auth"]
    W -->|signed-in requests| F["Flask API<br/>Render"]
    F --> C["Adaptive core<br/>difficulty, risk, path"]
    F --> G["AI agents<br/>tutor, mood, Study Buddy,<br/>roadmap, topic maps"]
    F --> D[("PostgreSQL")]
    G --> M["Gemini 2.5<br/>Flash-Lite"]
```

The AI agents write the content. A separate adaptive core, which makes no AI calls, decides what each learner needs:

| Decision | Method | Code |
|---|---|---|
| **How hard should a lesson be?** | A complexity score based on age and recent success rate | [`learner_profile.py`](backend/modules/learner_profile.py) |
| **Is the learner struggling?** | A risk score based on recent mistakes and slow answers | [`affective_analyzer.py`](backend/modules/affective_analyzer.py) |
| **What should they study next?** | Reinforcement learning over a graph of prerequisites | [`graph_rl_planner.py`](backend/modules/graph_rl_planner.py) |
| **What kind of help fits?** | Q-learning over eight options, such as a hint, a break or an easier problem (available in the API, not yet shown in the AI Tutor) | [`rl_agent.py`](backend/modules/rl_agent.py) |

## Run it locally

**You need** Python 3.13, Node.js 20, a [Gemini API key](https://aistudio.google.com/apikey), and a free [Firebase project](https://console.firebase.google.com) with **Email/Password** sign-in turned on.

### 1. Start the backend

The Windows commands are for PowerShell.

```bash
git clone https://github.com/TejaswiBhavani/AI-Based-Personalized-Learning-System.git
cd AI-Based-Personalized-Learning-System/backend
python -m venv .venv
.venv\Scripts\activate          # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS or Linux: cp .env.example .env
```

Set these three values in `backend/.env`:

| Setting | Value |
|---|---|
| `GEMINI_API_KEY` | Your Gemini API key |
| `FIREBASE_PROJECT_ID` | Your Firebase project ID |
| `DATABASE_URL` | `sqlite:///local.db`, or the address of a PostgreSQL database |

Then start the API at `http://localhost:5000`:

```bash
python app.py
```

### 2. Start the website

In a second terminal, from the project folder:

```bash
cd frontend
npm ci
copy .env.example .env          # macOS or Linux: cp .env.example .env
```

Fill in `frontend/.env` with your Firebase web app's settings (`VITE_FIREBASE_API_TOKEN` is the one Firebase calls `apiKey`), then run:

```bash
npm run dev
```

Open `http://localhost:5173` and create an account.

> [!IMPORTANT]
> Never commit a `.env` file. Git already ignores them in this project.

### 3. Run the tests

These run offline and don't use your Gemini quota. From `backend/`:

```bash
python test_auth.py
python test_progress.py
```

The other `test_*.py` scripts need a running server or a Gemini key.

## Deployment

| Part | Host | How to update it |
|---|---|---|
| API and database | [Render](https://render.com), set up by [`render.yaml`](render.yaml) | Push to `main` |
| Website | [Firebase Hosting](https://firebase.google.com/docs/hosting), set up by [`firebase.json`](firebase.json) | Run the command below |

```bash
npx firebase-tools@14.27.0 deploy --only hosting:web
```

This builds the website and uploads it. If you host your own copy, put your API's address in [`frontend/.env.hosting`](frontend/.env.hosting) and your own project and site names in [`.firebaserc`](.firebaserc) first.

Things to know:

- **One server worker only.** The Gemini rate limiter counts requests per process, so a second worker would break the quota. The [`Dockerfile`](Dockerfile) already sets this.
- **Render's free database expires after 30 days.** Upgrade it or export the data before then.

## Project structure

```text
backend/
  app.py            API routes
  auth.py           Firebase sign-in checks
  modules/          AI agents and the adaptive core
  data/             Topic graphs and trained weights
  research/         Experiments, results and figures
frontend/
  src/pages/        Dashboard, AI Tutor, Study Buddy, Roadmap, Progress
  src/components/   Shared interface parts
paper/              Research paper and the script that builds it
```

## Research

The system is described and evaluated in a paper prepared for ICCNOVA 2027:

> **Developmentally Adaptive Educational Interfaces: Affect-Aware Multi-Agent LLM Tutoring with Graph Reinforcement Learning Path Planning**<br>
> N. Rajasekhar Reddy, Hari Tejaswi Bhavani, Yenugandla Vyshnavi and Veerabathini Lahari<br>
> Institute of Aeronautical Engineering, Hyderabad · [Read the PDF](paper/ICCNOVA2027_Developmentally_Adaptive_MAS.pdf)

| Question | Result |
|---|---|
| Do lessons match the requested difficulty? | Yes. Readability tracked it closely (Spearman ρ = 0.83, live Gemini output). |
| Can damaged AI output be recovered? | 100% of recoverable cases, up from 30% with the original parser. |
| Does well-timed help keep learners going? | Simulated session completion rose from 58.1% to 65.6% with rule-based help. Q-learning did not beat the rules. |
| Does the path planner help? | Final mastery on unseen subjects was 0.715, against 0.646 for the original ordering. A simpler heuristic reached 0.723. |

> [!NOTE]
> The learners in these experiments were simulated. The system has not yet been tested with students.

<details>
<summary><b>Reproduce the experiments</b></summary>

<br>

Run these from `backend/`. None of them call Gemini.

```bash
python -m research.exp_affect        # risk score and types of help
python -m research.exp_paths         # path planner
python -m research.exp_rate_limit    # classroom traffic against the Gemini quota
python -m research.exp_json          # readability and parsing, from recorded AI output
python -m research.figures           # redraw the paper's figures
```

Each run replaces the saved results in `backend/research/results/`. `exp_affect` and `exp_paths` also retrain the models in `backend/data/`. To record new AI output, run `python -m research.live_gemini_bench`, which uses your Gemini quota.

</details>
