import io, secrets, time
from PIL import Image
from flask import send_file
from core import (app, request, g, sql, one, many, student, assigned, audit,
                  field, require, allow, find_student, now, done, abort, render_template,
                  Invalid, PROOFS, check_password_hash, session, money)
from events import event, categories

WAIT = "Awaiting Verification"
RECORDS = """SELECT r.*, e.title,e.venue,e.starts,e.instructions,e.deleted,e.sid,e.link,
             s.name society,s.email contact,u.name,u.roll,u.email,p.method,p.note,p.reviewer,
             p.reviewed,v.name receiver,
             (SELECT group_concat(c.name, ', ') FROM choices x JOIN categories c ON c.id=x.cid
              WHERE x.rid=r.id) selections
             FROM registrations r JOIN events e ON e.id=r.eid JOIN societies s ON s.id=e.sid
             JOIN users u ON u.id=r.uid LEFT JOIN payments p ON r.id=p.rid
             LEFT JOIN users v ON v.id=p.reviewer """

def live(e):
    return not e["deleted"] and e["status"]=="Approved" and e["starts"]>now()

def full(row):
    return row["cap"] is not None and row["occupied"]>=row["cap"]

def active(eid,uid):
    return one("SELECT id FROM registrations WHERE eid=? AND uid=? AND status!='Rejected'",eid,uid)

def receivers(sid):
    return many("""SELECT u.name,u.id FROM assignments a JOIN users u ON u.id=a.uid
                   WHERE a.sid=? AND a.active=1 ORDER BY u.name""",sid)

@app.get("/event/<int:eid>")
@app.get("/cash/<int:eid>")
def details(eid):
    student()
    e = event(eid)
    direct = request.path.startswith("/cash/")
    if direct:
        assigned(e["sid"])
    if not live(e):
        abort(404)
    return render_template("event.html",e=e,cats=categories(eid),direct=direct,
        existing=None if direct else active(eid,g.user["id"]),now=now(),receivers=receivers(e["sid"]))

def selection(e,uid):
    require(live(e) and e["mode"]!="Open","This event does not accept registrations.")
    require(e["deadline"]>now(),"Registration has closed.")
    require(not active(e["id"],uid),"This student already has an active registration.")
    require(not full(e),"The event is full.")
    ids = request.form.getlist("choice")
    chosen = [c for c in categories(e["id"]) if str(c["id"]) in ids]
    require(len(chosen)==len(ids),"Invalid or duplicate category.")
    if e["mode"]=="Category":
        require(len(chosen)==1 or (e["multi"] and chosen),"Check the category selection rules.")
        require(not any(full(c) for c in chosen),"A selected category is now full.")
        return chosen,sum(c["fee"] for c in chosen)
    require(not ids,"Standard events have no categories.")
    return [],e["fee"]

def screenshot():
    files = request.files.getlist("proof")
    require(len(files)==1,"Attach one screenshot.")
    data = files[0].read(5*1024**2+1)
    require(0<len(data)<=5*1024**2,"Select one PNG/JPEG screenshot up to 5 MiB.")
    try:
        with Image.open(io.BytesIO(data),formats=["PNG","JPEG"]) as im:
            require(im.width*im.height<=16000000 and not getattr(im,"is_animated",False),
                    "Choose a single image up to 16 megapixels.")
            im.load()
            clean = im.convert("RGB")
            clean.info.clear()
    except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):
        raise Invalid("Invalid screenshot. Choose a readable PNG or JPEG.")
    path = PROOFS / (secrets.token_hex(24)+".png")
    g.proof = path
    clean.save(path,"PNG")
    return path.name

def authorize(sid,total):
    require(request.form.get("received")==str(total),"Acknowledge the exact cash amount.")
    uid = field("receiver")
    row = one("""SELECT u.id,u.password FROM users u JOIN assignments a ON u.id=a.uid
                 WHERE a.sid=? AND a.active=1 AND u.id=?""",sid,uid)
    require(row,"Select an active receiving organizer.")
    token = session["token"]
    stamp = int(time.time())
    sql("DELETE FROM failures WHERE at<=?",stamp-900)
    count = one("SELECT count(*) n FROM failures WHERE uid=? AND token=?",row["id"],token)["n"]
    require(count<5,"Too many failed attempts. Wait 15 minutes before trying again.")
    password = request.form.get("password","")
    if len(password)>128 or not check_password_hash(row["password"],password):
        sql("INSERT INTO failures VALUES(?,?,?)",row["id"],token,stamp)
        # Persist only the failed authentication attempt. No registration writes yet.
        g.db.commit()
        raise Invalid("Incorrect organizer password. No place allocated.")
    return row["id"]

@app.post("/register/<int:eid>")
def register(eid):
    student()
    e = event(eid)
    direct = request.form.get("direct")=="1"
    if direct:
        assigned(e["sid"])
        user = find_student()
    else:
        user = g.user
    uid = user["id"]
    chosen,total = selection(e,uid)
    method = field("method")
    if method=="Quote":
        require(not direct or total,"Direct cash entry requires a paid selection.")
        return {"total":total,"amount":money(total),"person":user["name"]+" · "+user["roll"],
                "selection":", ".join(c["name"] for c in chosen) or "Standard registration"}
    require(field("amount")==str(total),"The amount changed. Review your selection again.")
    require(not direct or method=="Cash","Use cash for direct entry.")
    proof = reviewer = None
    if not total:
        require(method=="Free","Confirm this free registration.")
    elif method=="Digital":
        proof = screenshot()
    elif method=="Cash":
        reviewer = authorize(e["sid"],total)
    else:
        raise Invalid("Choose digital transfer or cash.")
    # The immediate transaction serializes capacity checks and writes.
    require(e["deadline"]>now(),"Registration closed before submission.")
    status = WAIT if proof else "Confirmed"
    rid = sql("INSERT INTO registrations(uid,eid,total,status) VALUES(?,?,?,?)",uid,eid,total,status).lastrowid
    for c in chosen:
        sql("INSERT INTO choices(rid,cid) VALUES(?,?)",rid,c["id"])
    if total:
        sql("""INSERT INTO payments(rid,method,amount,proof,decision,reviewer,reviewed)
               VALUES(?,?,?,?,?,?,CASE WHEN ? IS NOT NULL THEN CURRENT_TIMESTAMP END)""",
               rid,method,total,proof,"Pending" if proof else "Approved",reviewer,reviewer)
    audit("Cash confirmed" if reviewer else status,"registration",rid,reviewer)
    return done("Registration saved · "+status,("/review/" if direct else "/registrations/")+str(rid))

@app.get("/registrations")
def history():
    student()
    return render_template("records.html",rows=many(RECORDS+"WHERE r.uid=? ORDER BY r.id DESC",g.user["id"]),now=now())

@app.get("/participants/<int:eid>")
def participants(eid):
    e = event(eid)
    assigned(e["sid"])
    cid = request.args.get("category","")
    state = request.args.get("status","")
    rows = many(RECORDS+"""WHERE r.eid=? AND (?='' OR EXISTS(SELECT 1 FROM choices
                WHERE rid=r.id AND cid=?)) AND (?='' OR r.status=?) ORDER BY r.id DESC""",eid,cid,cid,state,state)
    return render_template("records.html",e=e,cats=categories(eid),rows=rows,now=now())

@app.get("/registrations/<int:rid>")
@app.get("/review/<int:rid>")
def record(rid):
    r = one(RECORDS+"WHERE r.id=?",rid) or abort(404)
    review = request.path.startswith("/review/")
    if review:
        assigned(r["sid"])
    else:
        allow(r["uid"]==g.user["id"])
    return render_template("record.html",r=r,review=review,now=now())

def pending(rid):
    row = one("""SELECT e.sid,e.deleted,r.status,p.proof FROM registrations r JOIN events e ON e.id=r.eid
                 JOIN payments p ON p.rid=r.id WHERE r.id=?""",rid) or abort(404)
    assigned(row["sid"])
    require(not row["deleted"] and row["status"]==WAIT and row["proof"],"Payment unavailable or already reviewed.")
    path = PROOFS / row["proof"]
    require(path.is_file(),"Payment screenshot unavailable. No decision saved.")
    return path

@app.get("/proof/<int:rid>")
def proof(rid):
    return send_file(pending(rid),mimetype="image/png",download_name="transfer.png",conditional=False)

@app.post("/review/<int:rid>")
def review_payment(rid):
    pending(rid)
    decision = field("decision")
    require(decision in ("Approved","Rejected"),"Choose a payment decision.")
    note = field("note",500,0) if decision=="Rejected" else ""
    sql("UPDATE payments SET decision=?,note=?,reviewer=?,reviewed=CURRENT_TIMESTAMP WHERE rid=?",
        decision,note,g.user["id"],rid)
    sql("UPDATE registrations SET status=? WHERE id=?","Confirmed" if decision=="Approved" else "Rejected",rid)
    audit("Payment "+decision,"registration",rid)
    return done("Payment decision recorded.",f"/review/{rid}")
