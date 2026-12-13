# Utsav – AI Event Manager

An AI-powered event management system designed to simplify event planning, decoration coordination, and approval workflows through conversational AI and automated processes.

## 1. Project Overview

Utsav is an AI-based event management assistant that aims to make event coordination more organized and efficient.

Traditional event planning involves several activities, such as collecting customer requirements, managing budgets, coordinating decorations, maintaining records, and handling approvals.

Utsav brings these activities into an integrated application using Python, AI agents, Telegram, Google Sheets, and external APIs.

The project combines conversational AI with agent-based workflows to support event managers throughout the planning process.

## 2. Project Objectives

- Automate event requirement collection.
- Simplify customer interaction through Telegram.
- Use AI agents to process event-related tasks.
- Collect and organize decoration preferences.
- Retrieve decoration inspiration images.
- Maintain structured event records.
- Support manager approval workflows.
- Explore multi-agent coordination for event management.

## 3. Key Features

### 3.1 AI-Powered Event Planning

- Collects event requirements through conversational interaction.
- Processes details such as event type, guest count, budget, and date.
- Uses an AI-powered language model to understand user inputs.
- Maintains event information for subsequent workflow steps.

### 3.2 Decoration Assistant

The decoration assistant collects customer preferences and retrieves visual inspiration.

Information collected includes:

- Event type
- Decoration theme
- Preferred colours
- Venue type
- Decoration budget
- Design preferences

The system uses the Pixabay API to retrieve decoration inspiration images based on customer preferences.

### 3.3 Multi-Agent Architecture

The project contains multiple agent-related modules, including:

- `agents.py`
- `supervisor.py`
- `graph.py`
- `team_graph.py`
- `state.py`
- `team_state.py`
- `tools.py`

These modules form the project's agent and workflow organization. Their exact responsibilities should be documented according to their implemented functions.

### 3.4 Google Sheets Integration

Google Sheets is used to maintain event-related information.

The project includes:

- Event records
- Decoration records
- Unique event identification
- Event status tracking

The `sheets.py` module handles spreadsheet-related operations.

### 3.5 Email Integration

The project includes Gmail-related functionality for email communication and testing.

The `gmail_test.py` file is used for Gmail integration testing.

### 3.6 Approval Workflow

The project includes Flask-related files:

- `app.py`
- `test_flask.py`

These files are part of the application's Flask-related implementation and testing. The exact server and approval responsibilities should be confirmed from their source code.

### 3.7 Telegram Bot Interface

The Telegram bot provides a conversational interface for interacting with the event management system.

The project contains:

- `telegram_bot.py`
- `telegram_bot_backup.py`

The primary Telegram bot implementation is maintained separately from its backup.

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Groq API | AI-powered language processing |
| Telegram Bot API | Conversational interface |
| Google Sheets API | Event data management |
| gspread | Google Sheets integration |
| Pixabay API | Decoration inspiration images |
| Gmail SMTP | Email communication |
| Flask | Web application and endpoint functionality |
| python-dotenv | Environment variable management |
| Graph-based workflow modules | Agent coordination and workflow organization |

## 5. Project Architecture

The project is organized into separate modules for application logic, agent workflows, integrations, and data management.

```text
                  User
                    |
                    |
              Telegram Bot
                    |
                    |
             Event Management
                    |
                    |
             Agent Workflow
                    |
          ----------------------
          |                    |
      AI Agents           Supervisor
          |                    |
          -----------|----------
                     |
               Tools / State
                     |
          ----------------------
          |                    |
      Google Sheets        External APIs
          |                    |
     Event Records       Pixabay / Groq
                     |
              Email Workflow
                     |
              Manager Review
```

This diagram represents the high-level organization of the project. The exact execution sequence depends on the implemented graph and agent definitions.

## 6. Project Structure

```text
Event_Manager/
│
├── data/
│   └── events.csv
│
├── .env
├── .gitignore
│
├── agents.py
├── app.py
├── credentials.json
├── decoration_agent.py
├── gmail_test.py
├── graph.py
├── requirements.txt
├── ROLE_CARDS.md
├── sheets.py
├── state.py
├── supervisor.py
├── team_graph.py
├── team_state.py
├── telegram_bot_backup.py
├── telegram_bot.py
├── test_flask.py
└── tools.py
```

## 7. File and Module Overview

| File / Folder | Purpose |
|---|---|
| `data/` | Stores project data files. |
| `events.csv` | CSV file associated with event records. |
| `.env` | Stores local environment variables and API credentials. |
| `.gitignore` | Specifies files and folders excluded from Git tracking. |
| `agents.py` | Agent-related implementation. |
| `app.py` | Application entry or configuration module; verify its current implementation. |
| `credentials.json` | Google service account credentials for local integration. |
| `decoration_agent.py` | Decoration preference collection and image retrieval. |
| `gmail_test.py` | Gmail integration testing. |
| `graph.py` | Graph-related workflow implementation. |
| `requirements.txt` | Python dependency list. |
| `ROLE_CARDS.md` | Documentation for agent roles. |
| `sheets.py` | Google Sheets operations. |
| `state.py` | State management definitions. |
| `supervisor.py` | Supervisor-related agent coordination. |
| `team_graph.py` | Team workflow graph implementation. |
| `team_state.py` | Team workflow state definitions. |
| `telegram_bot_backup.py` | Backup copy of the Telegram bot. |
| `telegram_bot.py` | Main Telegram bot implementation. |
| `test_flask.py` | Flask-related testing. |
| `tools.py` | Shared tools or utility functions. |

## 8. Installation and Setup

### Prerequisites

- Python 3.10 or later
- Git
- Telegram account
- Google account
- Required API credentials

### Step 1: Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd Event_Manager
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate on Windows:

```bash
venv\Scripts\activate
```

Activate on Linux or macOS:

```bash
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root.

Add the required configuration:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
GROQ_API_KEY=your_groq_api_key
GOOGLE_SHEET_ID=your_google_sheet_id
GMAIL_ADDRESS=your_gmail_address
GMAIL_APP_PASSWORD=your_gmail_app_password
PIXABAY_API_KEY=your_pixabay_api_key
```

Replace the placeholder values with your own credentials.

### Step 5: Configure Google Sheets

1. Create a Google Cloud project.
2. Enable the Google Sheets API.
3. Create a service account.
4. Download the service account JSON credentials.
5. Share the Google Sheet with the service account email.
6. Configure the project to use the credentials file.

Keep the credentials file local and private.

### Step 6: Configure Telegram

1. Create a Telegram bot using BotFather.
2. Generate a bot token.
3. Add the token to `.env`.
4. Configure the bot according to the project's entry point.

## 9. Environment Variables

| Variable | Description |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Telegram bot authentication token. |
| `GROQ_API_KEY` | Groq API authentication key. |
| `GOOGLE_SHEET_ID` | Google Sheets document identifier. |
| `GMAIL_ADDRESS` | Gmail account used for email communication. |
| `GMAIL_APP_PASSWORD` | Gmail application password. |
| `PIXABAY_API_KEY` | Pixabay API authentication key. |

Never upload actual credentials or passwords to GitHub.

## 10. Security Configuration

Add the following entries to `.gitignore`:

```gitignore
.env
credentials.json
venv/
__pycache__/
*.pyc
```

Before pushing the project:

- Verify that `.env` is not tracked.
- Verify that `credentials.json` is not tracked.
- Do not upload passwords or API keys.
- Keep private configuration outside the repository.
- Check previously committed files for exposed secrets.

## 11. Current Development Status

Utsav is under active development.

The project repository contains modules for:

- Telegram-based event management.
- AI-powered agent workflows.
- Decoration preference collection.
- Decoration image retrieval.
- Google Sheets integration.
- Gmail integration.
- Flask-related functionality.
- Graph and state management.

## 12. Future Enhancements

- Improved theme-based decoration image matching.
- Vendor discovery and quotation management.
- Automated event planning checklists.
- Event-day schedules and reminders.
- Risk identification and event coordination.
- Web-based event management dashboard.
- Improved multi-agent collaboration.
- Better customer and manager interaction workflows.

## 13. Project Vision

The vision of Utsav is to build an intelligent event management platform that combines conversational AI, agent-based automation, and structured data management.

By bringing different event-planning activities into a unified workflow, Utsav aims to reduce manual coordination and support more efficient event management.

## 14. Project Information

**Project Name:** Utsav – AI Event Manager

**Domain:** Artificial Intelligence and Event Management

**Primary Language:** Python

**Development Status:** Under Development
