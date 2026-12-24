"""
serve.py - Runs the API and the built web app together, at one address.

    uvicorn serve:app
The web app is at / and the API is under /api, the same paths Vite uses in development.
One address means the login cookie works without any cross-site settings.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from main import app as api

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
app.mount("/", StaticFiles(directory="frontend/dist", html=True))
