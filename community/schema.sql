CREATE TABLE IF NOT EXISTS posts(
 id INTEGER PRIMARY KEY, topic TEXT NOT NULL, body TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('published','held','hidden')),
 created INTEGER DEFAULT (unixepoch()), UNIQUE(topic,body));
CREATE INDEX IF NOT EXISTS thread ON posts(topic,state,id);
CREATE TABLE IF NOT EXISTS limits(bucket TEXT PRIMARY KEY, hits INTEGER DEFAULT 1, expires INTEGER);
CREATE INDEX IF NOT EXISTS expiration ON limits(expires);
CREATE TABLE IF NOT EXISTS salts(id INTEGER PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO salts VALUES(1,hex(randomblob(32)));
CREATE TABLE IF NOT EXISTS readiness(id INTEGER PRIMARY KEY, state TEXT NOT NULL);
INSERT OR IGNORE INTO readiness VALUES(1,'pending');
