# Technical Design: Circle Recommendation API

## What I Built

A FastAPI service backed by SQLite that takes a user_id and returns a ranked 
list of Circles the user should join, each with a plain-English explanation.

## Database Schema

7 tables total:

- users - Member profiles
- user_topics - User's topic interests (one row per interest)
- circles - Circle metadata and activity stats
- circle_tags - Circle tags (one row per tag)
- memberships - Who belongs to which Circle
- activity - Feed posts per Circle
- topics - Topic taxonomy

Indexes on user_id, circle_id, and topic columns for fast queries.

## Scoring Model (0-100 points)

A. Topic Relevance (0-50 pts) - most important signal
   - Primary topic matches user interest = 50 pts
   - Tag matches user interest = 25 pts
   - Cold-start user (no interests) = 0 pts

B. Activity Score (0-30 pts)
   - Posts in last 30 days = up to 15 pts
   - Chat messages in last 30 days = up to 10 pts
   - Recency of last activity = up to 5 pts

C. Social Proof (0-10 pts)
   - Average member profile completeness = up to 5 pts
   - Leader has photo and bio = 2 pts
   - Open join policy = 3 pts

D. User Alignment (0-10 pts)
   - User industry matches circle members = 5 pts
   - User profile completeness above 0.8 = 3 pts
   - User joined recently = 2 pts

## Hard Filters (before scoring)

- Already a member = excluded
- Circle is full = excluded
- Circle inactive over 180 days with zero posts = excluded

## Deduplication

Only the best scoring Circle per topic is shown.
Prevents 3 identical Negotiation Circles all appearing.

## Scenario Results

- User 42 (cold-start): ranked by activity only, no topic score
- User 7 (obvious matches): Leadership and Public Speaking rank 1 and 2
- User 15 (duplicates): only 1 Negotiation Circle shown
- User 23 (full/inactive): Circle 20 and 21 filtered out, Circle 22 ranks first

## Tradeoffs

- Used simple scoring instead of ML for explainability
- Used SQLite instead of Postgres for easy local setup
- Used topic slug for deduplication instead of fuzzy matching

## What I Would Add for Production

1. Semantic embeddings for better cold-start recommendations
2. Collaborative filtering based on membership patterns
3. Postgres with pgvector for scale
4. Caching layer for precomputed recommendations
5. A/B testing on scoring weights
6. Feedback loop using join events as training data