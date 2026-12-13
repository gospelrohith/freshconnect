# FreshConnect

FreshConnect is a Python and Streamlit app for exploring food-related workflows, including account access, an AI kitchen, chat, recipe discovery, pantry and marketplace features.

## Run locally

Requires Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit. Runtime databases, logs, and uploaded files are created locally and are excluded from Git.

## Configuration

Copy `.env.example` to `.env` if you want to override local paths or maintenance settings. Never put API keys or passwords in a committed file.

## Project layout

- `modules/` Streamlit screens and app features
- `services/` recipe, authentication, and other application services
- `utils/` configuration, database, logging, and file helpers
