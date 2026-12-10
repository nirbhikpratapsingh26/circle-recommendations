import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "circles.db"
DATA_DIR = Path(__file__).parent.parent / "data"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


DDL = """
CREATE TABLE IF NOT EXISTS topics (
    id      INTEGER PRIMARY KEY,
    slug    TEXT NOT NULL UNIQUE,
    label   TEXT NOT NULL,
    domain  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id                   INTEGER PRIMARY KEY,
    first_name           TEXT NOT NULL,
    last_name            TEXT NOT NULL,
    has_photo            INTEGER NOT NULL DEFAULT 0,
    bio                  TEXT,
    job_title            TEXT,
    company              TEXT,
    industry             TEXT,
    location             TEXT,
    joined_at            TEXT NOT NULL,
    profile_completeness REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS user_topics (
    user_id    INTEGER NOT NULL REFERENCES users(id),
    topic_slug TEXT    NOT NULL,
    PRIMARY KEY (user_id, topic_slug)
);

CREATE TABLE IF NOT EXISTS circles (
    id               INTEGER PRIMARY KEY,
    name             TEXT NOT NULL,
    slug             TEXT NOT NULL UNIQUE,
    description      TEXT,
    topic            TEXT,
    cover_image_url  TEXT,
    format           TEXT NOT NULL,
    access           TEXT NOT NULL,
    join_policy      TEXT NOT NULL,
    max_members      INTEGER,
    member_count     INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT NOT NULL,
    last_activity_at TEXT,
    feed_posts_30d   INTEGER NOT NULL DEFAULT 0,
    chat_messages_30d INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS circle_tags (
    circle_id  INTEGER NOT NULL REFERENCES circles(id),
    tag        TEXT    NOT NULL,
    PRIMARY KEY (circle_id, tag)
);

CREATE TABLE IF NOT EXISTS memberships (
    user_id   INTEGER NOT NULL REFERENCES users(id),
    circle_id INTEGER NOT NULL REFERENCES circles(id),
    role      TEXT NOT NULL DEFAULT 'member',
    joined_at TEXT NOT NULL,
    PRIMARY KEY (user_id, circle_id)
);

CREATE TABLE IF NOT EXISTS activity (
    id             INTEGER PRIMARY KEY,
    circle_id      INTEGER NOT NULL REFERENCES circles(id),
    author_user_id INTEGER NOT NULL REFERENCES users(id),
    body           TEXT,
    reaction_count  INTEGER NOT NULL DEFAULT 0,
    comment_count   INTEGER NOT NULL DEFAULT 0,
    save_count      INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memberships_user   ON memberships(user_id);
CREATE INDEX IF NOT EXISTS idx_memberships_circle ON memberships(circle_id);
CREATE INDEX IF NOT EXISTS idx_user_topics_user   ON user_topics(user_id);
CREATE INDEX IF NOT EXISTS idx_circle_tags_circle ON circle_tags(circle_id);
CREATE INDEX IF NOT EXISTS idx_activity_circle    ON activity(circle_id);
CREATE INDEX IF NOT EXISTS idx_circles_topic      ON circles(topic);
"""


def seed(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    topics = json.loads((DATA_DIR / "topics.json").read_text())
    cur.executemany(
        "INSERT OR IGNORE INTO topics(id, slug, label, domain) VALUES(:id,:slug,:label,:domain)",
        topics,
    )

    users = json.loads((DATA_DIR / "users.json").read_text())
    cur.executemany(
        """INSERT OR IGNORE INTO users
           (id,first_name,last_name,has_photo,bio,job_title,company,industry,
            location,joined_at,profile_completeness)
           VALUES(:id,:first_name,:last_name,:has_photo,:bio,:job_title,:company,
                  :industry,:location,:joined_at,:profile_completeness)""",
        users,
    )
    for u in users:
        for slug in u.get("topic_interests", []):
            cur.execute(
                "INSERT OR IGNORE INTO user_topics(user_id, topic_slug) VALUES(?,?)",
                (u["id"], slug),
            )

    circles = json.loads((DATA_DIR / "circles.json").read_text())
    cur.executemany(
        """INSERT OR IGNORE INTO circles
           (id,name,slug,description,topic,cover_image_url,format,access,join_policy,
            max_members,member_count,created_at,last_activity_at,
            feed_posts_30d,chat_messages_30d)
           VALUES(:id,:name,:slug,:description,:topic,:cover_image_url,:format,
                  :access,:join_policy,:max_members,:member_count,:created_at,
                  :last_activity_at,:feed_posts_30d,:chat_messages_30d)""",
        circles,
    )
    for c in circles:
        for tag in c.get("tags", []):
            cur.execute(
                "INSERT OR IGNORE INTO circle_tags(circle_id, tag) VALUES(?,?)",
                (c["id"], tag),
            )

    memberships = json.loads((DATA_DIR / "memberships.json").read_text())
    cur.executemany(
        "INSERT OR IGNORE INTO memberships(user_id,circle_id,role,joined_at) VALUES(:user_id,:circle_id,:role,:joined_at)",
        memberships,
    )

    activity = json.loads((DATA_DIR / "activity.json").read_text())
    cur.executemany(
        """INSERT OR IGNORE INTO activity
           (id,circle_id,author_user_id,body,reaction_count,comment_count,save_count,created_at)
           VALUES(:id,:circle_id,:author_user_id,:body,:reaction_count,:comment_count,
                  :save_count,:created_at)""",
        activity,
    )

    conn.commit()


def init_db() -> None:
    conn = get_conn()
    conn.executescript(DDL)
    seed(conn)
    conn.close()