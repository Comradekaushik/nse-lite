#start
from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def health_check():
    return {"status": "ok", "message" : "you have reached the root path"}

@app.get("/health")
def health_check():
    return {"status": "ok"}
