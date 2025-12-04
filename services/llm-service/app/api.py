from fastapi import FastAPI
from fastapi import Query
from pydantic import BaseModel

from bitnet_inference import run_llm
from db import save_request, get_recent_requests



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

    #save this request in the SQLite DB
    save_request(prompt=req.prompt, response=response)

    return {"response": response}

@app.get("/history")
def history(limit: int = Query(50, ge=1, le=500)):
    """
    Return up to `limit` most recent LLM requests from the database.
    """
    items = get_recent_requests(limit=limit)
    return {"count": len(items), "items": items}
