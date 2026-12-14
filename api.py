import joblib
from fastapi import FastAPI

with open("draft_model.joblib", "rb") as f:
    model = joblib.load(f)

app = FastAPI()


@app.post("predict-pick")
async def predict_pick():
    pass
