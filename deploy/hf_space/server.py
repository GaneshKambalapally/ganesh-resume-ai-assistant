"""Entry point for a Hugging Face Gradio Space: start the FastAPI app on the port Spaces expect.
Gradio is not used; the Space type is only the free way to run a Python server."""

import os

import uvicorn

from app.api import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "7860")))
