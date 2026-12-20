CREATE TABLE IF NOT EXISTS posts(
 id INTEGER PRIMARY KEY, topic TEXT NOT NULL, body TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('published','held','hidden')),
 created INTEGER DEFAULT (unixepoch()), UNIQUE(topic,body));
CREATE INDEX IF NOT EXISTS thread ON posts(topic,state,id);
CREATE TABLE IF NOT EXISTS limits(bucket TEXT PRIMARY KEY, hits INTEGER DEFAULT 1, expires INTEGER);
CREATE INDEX IF NOT EXISTS expiration ON limits(expires);
