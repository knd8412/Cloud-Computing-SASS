from fastapi import FastAPI
from pydantic import BaseModel
from bitnet_inference import run_llm


app = FastAPI(
    title="LLM Service",
    version="0.1.0",
    description="Placeholder BitNet LLM service that echoes prompts."
)


class GenerateRequest(BaseModel):
    prompt: str


@app.get("/check-up")
def check_up():
    return {"status": "ok"}



@app.post("/generate")
def generate(req: GenerateRequest):
    """
    Accept a JSON body: {"prompt": "..."}
    Return the model's response as JSON.
    """
    response = run_llm(req.prompt)
    return {"response": response}
