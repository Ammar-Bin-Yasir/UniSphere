"""Local setup and HTTPS entry point. Use run:app with a production WSGI server."""
import getpass
import secrets
import sys
from datetime import datetime, timedelta
from core import app, connect, ROOT, DOMAIN, PKT, email_address, generate_password_hash
import events
import registration

def sample_campus(db, admin_id):
    accounts = []
    for name,roll,local in [("Ali Hassan","2025-CS-017","ali"),("Ayesha Khan","2025-CS-029","ayesha")]:
        password = secrets.token_urlsafe(12)
        uid = db.execute("INSERT INTO users(name,display,roll,email,password) VALUES(?,?,?,?,?)",
            (name,name,roll,local+"@"+DOMAIN,generate_password_hash(password))).lastrowid
        accounts.append((uid,roll,password))
    organizer = accounts[0][0]
    def log(actor,action,entity,record):
        db.execute("INSERT INTO audit(actor,action,entity,record) VALUES(?,?,?,?)",(actor,action,entity,record))
    for name,description,mail in [
        ("Tech Club","Build robots, write software and share projects with other students.","tech"),
        ("Literary Society","A community for readers, writers and spoken word performers.","books")]:
        sid = db.execute("INSERT INTO societies(name,description,email) VALUES(?,?,?)",
                         (name,description,mail+"@example.org")).lastrowid
        log(admin_id,"Created","society",sid)
        aid = db.execute("INSERT INTO assignments(sid,uid) VALUES(?,?)",(sid,organizer)).lastrowid
        log(admin_id,"Grant","assignment",aid)
        if mail=="tech":
            tech = sid
    def date(days):
        return (datetime.now(PKT)+timedelta(days=days)).strftime("%Y-%m-%dT15:00")
    for society,title,description,mode,days,fee,venue in [
        (sid,"Open mic afternoon","Bring an original poem or come along to listen.","Open",5,0,"Library courtyard"),
        (tech,"Build your first circuit","Work in pairs to assemble a light sensor. All materials provided.","Standard",8,0,"Electronics lab"),
        (tech,"Tech Fest","Enter the robotics challenge or showcase your latest software project.","Category",12,0,"Main auditorium"),
        (sid,"Bookbinding workshop","Make a hand-stitched journal with the society. The fee covers materials.","Standard",16,35000,"Studio 2"),
        (tech,"Project night","Present a prototype in a five-minute talk.","Standard",21,0,"Seminar hall")]:
        instructions = "Bring your campus ID and arrive ten minutes early."
        transfer = "Illustrative event only. Do not transfer real money or upload real bank details." if fee or mode=="Category" else ""
        eid = db.execute("""INSERT INTO events(sid,creator,title,description,mode,starts,deadline,fee,
            venue,instructions,multi,transfer,link,cap,original_title,original_description,original_instructions)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(society,organizer,title,description,mode,date(days),
            date(days-1) if mode!="Open" else None,fee,venue,instructions,mode=="Category",transfer,"",
            60 if mode!="Open" else None,title,description,instructions)).lastrowid
        log(organizer,"Submitted","event",eid)
        if mode=="Category":
            db.executemany("INSERT INTO categories(eid,name,fee,cap) VALUES(?,?,?,?)",
                           [(eid,"Robotics",50000,30),(eid,"Software showcase",20000,25),(eid,"Poster session",0,10)])
        if days!=21:
            db.execute("UPDATE events SET status='Approved' WHERE id=?",(eid,))
            db.execute("INSERT INTO decisions(eid,actor,decision,note) VALUES(?,?,'Approved','')",(eid,admin_id))
            log(admin_id,"Approved","event",eid)
    return accounts

def setup():
    db = connect()
    try:
        db.executescript((ROOT/"schema.sql").read_text(encoding="utf8"))
        if db.execute("SELECT id FROM users WHERE admin=1").fetchone():
            return
        print("Create the sole UniSphere administrator. Store these credentials safely.")
        email = input("Administrator email: ").strip().lower()
        while not email_address(email):
            email = input("Enter a valid email: ").strip().lower()
        while True:
            pw = getpass.getpass("Password (12-128 characters): ")
            if 12<=len(pw)<=128 and pw==getpass.getpass("Confirm password: "):
                break
            print("Check length and matching passwords.")
        demo = input("Include fictional societies, events and two demo accounts? [y/N] ").lower()=="y"
        with db:
            uid = db.execute("""INSERT INTO users(name,display,email,password,admin)
                VALUES('Administrator','Administrator',?,?,1)""",(email,generate_password_hash(pw))).lastrowid
            accounts = sample_campus(db,uid) if demo else []
        for role,account in zip(("Organizer","Student"),accounts):
            print(f"{role} demo login (shown once): {account[1]}   password: {account[2]}")
    finally:
        db.close()

if __name__=="__main__":
    setup()
    if "--setup-only" in sys.argv:
        sys.exit(0)
    if "--local-demo" in sys.argv:
        from waitress import serve
        app.config.update(SESSION_COOKIE_NAME="unisphere_local_demo", SESSION_COOKIE_SECURE=False,
                          TRUSTED_HOSTS=["127.0.0.1"])
        print("Local demo only. Open http://127.0.0.1:5080 (HTTP). Press Ctrl+C to stop.", flush=True)
        serve(app, host="127.0.0.1", port=5080)
    else:
        print("Open https://localhost:5443 in your browser. Local demo uses a self-signed certificate.")
        app.run(host="127.0.0.1",port=5443,ssl_context="adhoc",debug=False,use_reloader=False)
