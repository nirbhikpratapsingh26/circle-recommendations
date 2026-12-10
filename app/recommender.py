import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

NOW = datetime.now(timezone.utc)


@dataclass
class RankedCircle:
    circle_id: int
    name: str
    description: Optional[str]
    topic: Optional[str]
    format: str
    member_count: int
    score: float
    reason: str
    score_breakdown: dict = field(default_factory=dict)


def _days_ago(ts_str: Optional[str]) -> float:
    if not ts_str:
        return 9999.0
    try:
        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return (NOW - ts).total_seconds() / 86400
    except Exception:
        return 9999.0


def _normalise(value: float, max_val: float) -> float:
    if max_val <= 0:
        return 0.0
    return min(value / max_val, 1.0)


def recommend(user_id: int, conn: sqlite3.Connection, limit: int = 10) -> list:
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        return []

    interest_rows = conn.execute(
        "SELECT topic_slug FROM user_topics WHERE user_id = ?", (user_id,)
    ).fetchall()
    user_interests: set = {r["topic_slug"] for r in interest_rows}
    is_cold_start = len(user_interests) == 0

    already_member: set = {
        r["circle_id"]
        for r in conn.execute(
            "SELECT circle_id FROM memberships WHERE user_id = ?", (user_id,)
        ).fetchall()
    }

    circles = conn.execute("SELECT * FROM circles").fetchall()

    tag_rows = conn.execute("SELECT circle_id, tag FROM circle_tags").fetchall()
    circle_tags: dict = {}
    for r in tag_rows:
        circle_tags.setdefault(r["circle_id"], set()).add(r["tag"])

    mem_quality = {
        r["circle_id"]: r["avg_comp"]
        for r in conn.execute(
            """SELECT m.circle_id, AVG(u.profile_completeness) AS avg_comp
               FROM memberships m JOIN users u ON u.id = m.user_id
               GROUP BY m.circle_id"""
        ).fetchall()
    }

    leader_quality: dict = {}
    for r in conn.execute(
        """SELECT m.circle_id,
                  MAX(CASE WHEN u.has_photo=1 AND u.bio IS NOT NULL THEN 1 ELSE 0 END) AS has_rich_leader
           FROM memberships m JOIN users u ON u.id = m.user_id
           WHERE m.role = 'leader' GROUP BY m.circle_id"""
    ).fetchall():
        leader_quality[r["circle_id"]] = bool(r["has_rich_leader"])

    user_industry = user["industry"]
    industry_match_circles: set = set()
    if user_industry:
        for r in conn.execute(
            """SELECT DISTINCT m.circle_id FROM memberships m
               JOIN users u ON u.id = m.user_id WHERE u.industry = ?""",
            (user_industry,),
        ).fetchall():
            industry_match_circles.add(r["circle_id"])

    max_posts = max((c["feed_posts_30d"] for c in circles), default=1) or 1
    max_chat = max((c["chat_messages_30d"] for c in circles), default=1) or 1

    label_map = {
        r["slug"]: r["label"]
        for r in conn.execute("SELECT slug, label FROM topics").fetchall()
    }

    scored = []

    for c in circles:
        cid = c["id"]

        if cid in already_member:
            continue

        is_full = (c["max_members"] is not None and c["member_count"] >= c["max_members"])
        if is_full:
            continue

        days_since_active = _days_ago(c["last_activity_at"])
        is_inactive = days_since_active > 180 and c["feed_posts_30d"] == 0
        if is_inactive:
            continue

        c_topic = c["topic"]
        c_tags = circle_tags.get(cid, set())

        topic_score = 0.0
        matched_topics = []
        if not is_cold_start:
            if c_topic and c_topic in user_interests:
                topic_score = 50.0
                matched_topics.append(c_topic)
            elif user_interests & c_tags:
                matching_tags = user_interests & c_tags
                topic_score = 25.0
                matched_topics.extend(matching_tags)

        posts_norm = _normalise(c["feed_posts_30d"], max_posts)
        chat_norm = _normalise(c["chat_messages_30d"], max_chat)
        recency_score = max(0.0, 1.0 - days_since_active / 180) * 5.0
        activity_score = posts_norm * 15.0 + chat_norm * 10.0 + recency_score

        avg_comp = mem_quality.get(cid, 0.5)
        social_score = avg_comp * 5.0
        if leader_quality.get(cid, False):
            social_score += 2.0
        if c["join_policy"] == "open":
            social_score += 3.0

        alignment_score = 0.0
        if cid in industry_match_circles:
            alignment_score += 5.0
        if user["profile_completeness"] >= 0.8:
            alignment_score += 3.0
        if _days_ago(user["joined_at"]) <= 90:
            alignment_score += 2.0

        total = topic_score + activity_score + social_score + alignment_score

        reasons = []
        if matched_topics:
            topic_labels = [label_map.get(t, t.replace("-", " ").title()) for t in matched_topics]
            reasons.append(f"matches your interest in {', '.join(topic_labels)}")
        if c["feed_posts_30d"] >= 8:
            reasons.append(f"very active ({c['feed_posts_30d']} posts in the last 30 days)")
        elif c["feed_posts_30d"] >= 3:
            reasons.append("regularly active community")
        if cid in industry_match_circles and user_industry:
            reasons.append(f"members work in {user_industry}")
        if c["join_policy"] == "open":
            reasons.append("open to join instantly")
        if is_cold_start and not reasons:
            reasons.append("one of the most active communities — a great place to start")

        reason = "Recommended because it " + "; ".join(reasons) + "." if reasons else "Active community that matches your profile."

        scored.append(RankedCircle(
            circle_id=cid,
            name=c["name"],
            description=c["description"],
            topic=c_topic,
            format=c["format"],
            member_count=c["member_count"],
            score=round(total, 2),
            reason=reason,
            score_breakdown={
                "topic": round(topic_score, 2),
                "activity": round(activity_score, 2),
                "social": round(social_score, 2),
                "alignment": round(alignment_score, 2),
            },
        ))

    scored.sort(key=lambda x: x.score, reverse=True)

    seen_topics: set = set()
    deduped = []
    deferred = []

    for rc in scored:
        key = rc.topic or f"__notopic_{rc.circle_id}"
        if key not in seen_topics:
            seen_topics.add(key)
            deduped.append(rc)
        else:
            deferred.append(rc)

    result = deduped[:limit]
    if len(result) < limit:
        for rc in deferred:
            if len(result) >= limit:
                break
            result.append(rc)

    result.sort(key=lambda x: x.score, reverse=True)
    return result[:limit]