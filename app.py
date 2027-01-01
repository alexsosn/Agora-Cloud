import gradio as gr

with gr.Blocks() as demo:
    gr.Markdown("# Agora Cloud\nPrivate research gateway. [Run your own server](https://github.com/alexsosn/Agora-Cloud).")


def create_app():
    from contextlib import asynccontextmanager
    import os
    from fastapi import FastAPI
    import uvicorn
    from agora_bridge import bridge_lifespan, endpoint

    @asynccontextmanager
    async def lifespan(app):
        async with bridge_lifespan():
            yield

    app = FastAPI(lifespan=lifespan)
    @app.get("/agora/version")
    async def version():
        from research import VERSION, REV
        return {"agora_version": VERSION, "agora_revision": REV}

    app.mount("/agora/cal/mcp", endpoint)
    os.environ["GRADIO_MCP_SERVER"] = "false"
    demo.queue(default_concurrency_limit=1)
    app = gr.mount_gradio_app(app, demo, path="/", mcp_server=False)
    return app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="0.0.0.0", port=7860)
