# Draft Picks

Draft Picks studies how fantasy football draft decisions relate to team scoring. It combines historical Sleeper picks with average draft position (ADP) to estimate how a team's drafted starters will perform given its roster and the players still available.

## Stack

- Python, pandas, and NumPy
- scikit-learn and joblib
- Sleeper API and historical ADP data

## Features

- Reconstruct roster needs and positional scarcity at each pick
- Train a Ridge regression model on seasons before 2025
- Report mean squared error on 2025 and later seasons and save the model to `draft_model.joblib`

## How to run

From the repo root, install dependencies and unpack the included draft history before training.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
unzip data/clean/drafts_metadata.json.zip drafts_metadata.json -d data/clean
.venv/bin/python main.py
```
