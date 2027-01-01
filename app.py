import spaces
import gradio as gr


# The reference Space is provisioned for ZeroGPU. Keep its numerical
# projection kernel independent of corpora and out of both tool catalogs.
@spaces.GPU(duration=20)
def project_on_device(matrix):
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return latent_vectors(matrix, device), device


def latent_vectors(matrix, device):
    """Randomized truncated SVD with a fixed seed, projected onto the learned axes."""
    import torch
    with torch.inference_mode(), torch.random.fork_rng(devices=[0] if device == "cuda" else []):
        if device == "cuda":
            torch.cuda.manual_seed(42)
        else:
            torch.random.default_generator.manual_seed(42)
        x = torch.as_tensor(matrix, device=device)
        _, _, axes = torch.svd_lowrank(x, q=144, niter=4)
        return torch.nn.functional.normalize(x @ axes[:, :128], dim=1).cpu().numpy()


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
