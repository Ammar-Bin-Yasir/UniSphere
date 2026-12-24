PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, display TEXT NOT NULL,
 email TEXT COLLATE NOCASE UNIQUE NOT NULL, roll TEXT COLLATE NOCASE UNIQUE,
 password TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0,
 CHECK ((admin=1 AND roll IS NULL) OR (admin=0 AND roll IS NOT NULL)));
CREATE UNIQUE INDEX IF NOT EXISTS sole_admin ON users(admin) WHERE admin=1;
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid INTEGER REFERENCES users, expires INTEGER);
CREATE TABLE IF NOT EXISTS failures(uid INTEGER, token TEXT, at INTEGER);
CREATE TABLE IF NOT EXISTS societies(
 id INTEGER PRIMARY KEY, name TEXT COLLATE NOCASE UNIQUE NOT NULL, description TEXT NOT NULL, email TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assignments(
 id INTEGER PRIMARY KEY, sid INTEGER REFERENCES societies, uid INTEGER REFERENCES users,
 active INTEGER DEFAULT 1, assigned TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(sid,uid));
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, sid INTEGER NOT NULL REFERENCES societies, creator INTEGER REFERENCES users,
 title TEXT, description TEXT, starts TEXT, venue TEXT, instructions TEXT, link TEXT,
 mode TEXT CHECK(mode IN ('Open','Standard','Category')), fee INTEGER, deadline TEXT, cap INTEGER,
 multi INTEGER, transfer TEXT, status TEXT DEFAULT 'Pending', deleted INTEGER DEFAULT 0,
 original_title TEXT, original_description TEXT, original_instructions TEXT);
CREATE INDEX IF NOT EXISTS discovery ON events(status,deleted,starts);
CREATE TABLE IF NOT EXISTS categories(
 id INTEGER PRIMARY KEY, eid INTEGER REFERENCES events, name TEXT COLLATE NOCASE, fee INTEGER, cap INTEGER,
 UNIQUE(eid,name));
CREATE TABLE IF NOT EXISTS decisions(
 eid INTEGER PRIMARY KEY REFERENCES events, actor INTEGER REFERENCES users, decision TEXT, note TEXT,
 decided TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS registrations(
 id INTEGER PRIMARY KEY, uid INTEGER REFERENCES users, eid INTEGER REFERENCES events,
 total INTEGER NOT NULL, status TEXT CHECK(status IN ('Awaiting Verification','Confirmed','Rejected')),
 created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON registrations(eid,uid) WHERE status!='Rejected';
CREATE TABLE IF NOT EXISTS choices(
 rid INTEGER REFERENCES registrations, cid INTEGER REFERENCES categories,
 selected TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(rid,cid));
CREATE INDEX IF NOT EXISTS by_category ON choices(cid);
CREATE TABLE IF NOT EXISTS payments(
 rid INTEGER PRIMARY KEY REFERENCES registrations, method TEXT, amount INTEGER, proof TEXT UNIQUE,
 decision TEXT, reviewer INTEGER REFERENCES users, note TEXT, submitted TEXT DEFAULT CURRENT_TIMESTAMP, reviewed TEXT);
CREATE TABLE IF NOT EXISTS audit(
 id INTEGER PRIMARY KEY, actor INTEGER REFERENCES users, action TEXT, entity TEXT, record INTEGER, at TEXT DEFAULT CURRENT_TIMESTAMP);
