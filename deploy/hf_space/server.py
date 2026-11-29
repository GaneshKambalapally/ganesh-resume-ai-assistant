"""Entry point for a Hugging Face Gradio Space: start the FastAPI app on the port Spaces expect.
The Space type is only the free way to run a Python server.

Free accounts can only pick ZeroGPU hardware, which refuses to start unless it finds a Gradio app with a function
marked @spaces.GPU. The tiny hidden Gradio page below satisfies that check (mounted at /_gradio; no GPU is ever used).
Locally, or if either package is missing, it is skipped and the API starts as normal."""

import os

import uvicorn

from app.api import app

try:
    import gradio as gr
    import spaces

    @spaces.GPU
    def _gpu_placeholder(text: str) -> str:
        return text

    _demo = gr.Interface(fn=_gpu_placeholder, inputs="text", outputs="text", api_name=False)
    app = gr.mount_gradio_app(app, _demo, path="/_gradio", ssr_mode=False)
except ImportError:
    pass

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "7860")))
