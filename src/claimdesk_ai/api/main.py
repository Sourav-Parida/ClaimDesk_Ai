from fastapi import FastAPI

from claimdesk_ai.api.routes import claims, knowledge, reviews

app = FastAPI(title="ClaimDesk AI")
app.include_router(knowledge.router)
app.include_router(claims.router)
app.include_router(reviews.router)


@app.get("/health")
def health():
    return {"status": "Its working Bro!"}
