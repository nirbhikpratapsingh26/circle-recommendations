# Lean In – Circle Recommendations API

A FastAPI service that returns a ranked list of Circles a given member should join, with a plain-English explanation for each recommendation.

## Quick Start

Requirements: Python 3.8+

Step 1 - Install dependencies:

    pip install fastapi uvicorn pydantic

Step 2 - Start the server:

    python -m uvicorn app.main:app --reload

Step 3 - Open your browser:

    http://localhost:8000/docs

## API Endpoints

| Endpoint | Description |
|---|---|
| GET /health | Check if server is running |
| GET /recommendations/{user_id} | Get ranked Circles for a user |
| GET /recommendations/{user_id}/debug | Same with score breakdown |

## Test the 4 Scenarios

Cold-start user (no interests):
    http://localhost:8000/recommendations/42

Obvious matches:
    http://localhost:8000/recommendations/7

Duplicate Circles deduplicated:
    http://localhost:8000/recommendations/15

Full and inactive Circles filtered:
    http://localhost:8000/recommendations/23

## Project Structure

    circle-recommendations/
    ├── app/
    │   ├── db.py          - Database schema and data loading
    │   ├── recommender.py - Scoring and ranking logic
    │   └── main.py        - FastAPI routes
    ├── data/              - JSON seed files
    ├── DESIGN.md          - Technical design document
    └── README.md