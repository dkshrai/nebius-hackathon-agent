# Codebase Explorer — hackathon prototype

A small FastAPI wrapper around a tool-calling language model on Nebius Token Factory. It takes a question about a repository and can shallow-clone the repository, list its files, then read a limited amount of text from a selected file before answering.

## API

- `GET /` returns the running status and model name.
- `POST /api/chat` accepts a JSON body with a `prompt` string and returns `status`, `answer` and `tools_used`.
- `main.py` contains the tools and request loop. Tool calls are capped at four model turns. The file list is capped at 100 entries and reads at 4,000 characters.

## Local setup

This is an experiment, not a hosted service. The original dependencies are recorded in `requirements.txt`. Set `NEBIUS_API_KEY` in a local environment file (ignored by Git); a working Nebius account is required. Start the app locally with Uvicorn after installing compatible dependencies.

```sh
python -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

Dependencies and live model calls have not been reverified for this documentation.

## Current limitations

Only use this prototype with trusted input in an isolated local environment. The shared clone path is global, file-path confinement is missing, temporary directories are not consistently cleaned up, and the API has broad CORS settings and no authentication. Repository contents are untrusted input and model answers are not independently checked. The next engineering steps would be request-scoped storage, explicit path validation, cleanup, access controls and mocked tool-call tests before a public deployment.
