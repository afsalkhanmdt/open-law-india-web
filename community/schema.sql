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
CREATE TABLE IF NOT EXISTS details(post INTEGER PRIMARY KEY, parent INTEGER, stance TEXT, draft TEXT);
CREATE TABLE IF NOT EXISTS reports(post INTEGER PRIMARY KEY, created INTEGER DEFAULT (unixepoch()), resolved INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS queue_state ON posts(state,id);
CREATE VIEW IF NOT EXISTS moderation_queue AS SELECT p.id,p.topic,p.created,p.body,CASE WHEN p.state='held' THEN 'held' ELSE 'reported' END AS reason FROM posts p LEFT JOIN reports r ON r.post=p.id WHERE p.state='held' OR (p.state='published' AND r.resolved=0);
CREATE TABLE IF NOT EXISTS votes(topic TEXT NOT NULL, voter TEXT NOT NULL, choice INTEGER NOT NULL CHECK(choice IN (-1,1)), PRIMARY KEY(topic,voter)) WITHOUT ROWID;
