from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import urlsplit
import re
from core import (app, request, g, sql, one, many, admin, student, assigned, audit,
                  field, require, allow, find_student, email_address, now, done,
                  abort, render_template, redirect, Invalid)

EVENTS = """SELECT e.*,s.name society,s.email contact,u.name organizer,d.note,
 (SELECT count(*) FROM registrations r WHERE r.eid=e.id AND r.status!='Rejected') occupied,
 (SELECT count(*) FROM registrations r WHERE r.eid=e.id AND r.status='Awaiting Verification') waiting,
 (SELECT min(fee) FROM categories c WHERE c.eid=e.id) cheapest
 FROM events e JOIN societies s ON s.id=e.sid JOIN users u ON u.id=e.creator
 LEFT JOIN decisions d ON d.eid=e.id """

def event(eid):
    return one(EVENTS+"WHERE e.id=?",eid) or abort(404)

def categories(eid):
    return many("""SELECT c.*, (SELECT count(*) FROM choices x JOIN registrations r ON r.id=x.rid
                 WHERE x.cid=c.id AND r.status!='Rejected') occupied
                 FROM categories c WHERE eid=? ORDER BY id""",eid)

def society(sid):
    return one("SELECT * FROM societies WHERE id=?",sid) or abort(404)

@app.get("/")
def home():
    if g.user["admin"]:
        return redirect("/admin")
    q, date, sid, mode = [request.args.get(k,"").strip() for k in ("q","date","sid","mode")]
    rows = many(EVENTS+"""WHERE e.status='Approved' AND NOT deleted AND starts>?
             AND instr(lower(title),lower(?)) AND (?='' OR substr(starts,1,10)=?)
             AND (?='' OR sid=?) AND (?='' OR mode=?) ORDER BY starts""",now(),q,date,date,sid,sid,mode,mode)
    return render_template("home.html",events=rows,societies=many("SELECT * FROM societies ORDER BY name"),now=now())

@app.get("/societies")
@app.get("/societies/<int:sid>")
def directory(sid=None):
    student()
    return render_template("societies.html",societies=many("SELECT * FROM societies ORDER BY name"),
                           s=society(sid) if sid else None)

@app.get("/admin")
@app.get("/admin/<section>")
def dashboard(section="overview"):
    admin()
    if section not in ("overview","access","societies","queue"):
        abort(404)
    return render_template("admin.html",section=section,societies=many("SELECT * FROM societies ORDER BY name"),
        queue=many(EVENTS+"WHERE status='Pending' AND NOT deleted ORDER BY starts"),
        roles=many("""SELECT a.*,u.name,u.roll FROM assignments a JOIN users u ON a.uid=u.id
                      WHERE active ORDER BY u.name"""))

@app.post("/society/<int:sid>")
def save_society(sid):
    if not sid:
        admin()
    else:
        society(sid)
    if g.user["admin"]:
        name = field("name")
    else:
        assigned(sid)
        allow(set(request.form)=={"description","email"})
    description = field("description",3000)
    email = field("email",254).lower()
    require(email_address(email),"Enter a valid contact email.")
    if not sid:
        sid = sql("INSERT INTO societies(name,description,email) VALUES(?,?,?)",name,description,email).lastrowid
        audit("Created","society",sid)
    else:
        if g.user["admin"]:
            sql("UPDATE societies SET name=? WHERE id=?",name,sid)
        sql("UPDATE societies SET description=?,email=? WHERE id=?",description,email,sid)
        audit("Updated","society",sid)
    return done("Society saved.","/admin/societies" if g.user["admin"] else f"/organizer/{sid}")

@app.post("/access/<int:sid>")
def access(sid):
    admin()
    s = society(sid)
    candidate = find_student()
    uid = candidate["id"]
    row = one("SELECT * FROM assignments WHERE sid=? AND uid=?",sid,uid)
    action = field("action")
    if action=="Revoke":
        require(row and row["active"] and request.form.get("confirm")==str(row["id"]),"Confirm this active assignment first.")
        sql("UPDATE assignments SET active=0 WHERE id=?",row["id"])
    else:
        require(action in ("Find","Grant") and not (row and row["active"]),"Check the assignment. This student may already have access.")
        if action=="Find":
            return {"candidate":candidate["name"]+" · "+candidate["roll"],"uid":uid,"society":s["name"]}
        require(request.form.get("confirm")==str(uid),"Confirm the student first.")
        sql("""INSERT INTO assignments(sid,uid) VALUES(?,?) ON CONFLICT(sid,uid)
               DO UPDATE SET active=1,assigned=CURRENT_TIMESTAMP""",sid,uid)
    audit(action,"assignment",one("SELECT id FROM assignments WHERE sid=? AND uid=?",sid,uid)["id"])
    return done("Organizer access updated.","/admin/access")

@app.get("/organizer")
@app.get("/organizer/<int:sid>")
def organizer(sid=None):
    allow(g.societies)
    sid = sid or g.societies[0]["id"]
    assigned(sid)
    return render_template("organizer.html",s=society(sid),events=many(EVENTS+"WHERE sid=? ORDER BY deleted,starts DESC",sid))

def number(value, fee=False):
    if fee:
        require(re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,2})?",value),"Use nonnegative fees with up to two decimals.")
        whole, _, cents = value.partition(".")
        return int(whole)*100 + int(cents.ljust(2,"0"))
    if not value:
        return None
    require(re.fullmatch(r"[1-9][0-9]{0,7}",value),"Use a positive whole capacity or leave it blank.")
    return int(value)

def moment(name):
    value = field(name,16,16)
    try:
        return datetime.strptime(value,"%Y-%m-%dT%H:%M").strftime("%Y-%m-%dT%H:%M")
    except ValueError:
        raise Invalid("Enter a valid date and time.")

@app.route("/new/<int:sid>",methods=["GET","POST"])
def create(sid):
    assigned(sid)
    if request.method=="GET":
        return render_template("create.html",s=society(sid))
    title, description, instructions = field("title"),field("description",4000),field("instructions",2500)
    starts, venue = moment("starts"),field("venue",250)
    require(starts>now(),"Choose a future event time.")
    mode = field("mode")
    require(mode in ("Open","Standard","Category"),"Choose a registration mode.")
    fee, cap, deadline, multi, link, transfer = 0,None,None,False,"",""
    cats = []
    if mode!="Open":
        cap, deadline = number(field("capacity",8,0)),moment("deadline")
        require(now()<deadline<=starts,"The deadline must be in the future and no later than the event.")
        link = field("link",1000,0)
        if link:
            try:
                url = urlsplit(link)
                require(url.scheme=="https" and url.hostname and not url.username and not re.search(r"[\s\\]",link),
                        "Use a valid HTTPS group link.")
            except ValueError:
                raise Invalid("Invalid group link.")
        if mode=="Standard":
            fee = number(field("fee"),True)
        else:
            multi = request.form.get("multi")=="on"
            names,fees,caps = [request.form.getlist(k) for k in ("category","price","limit")]
            require(0<len(names)==len(fees)==len(caps)<=100,"Enter 1–100 complete categories.")
            for name,price,limit in zip(names,fees,caps):
                name = name.strip()
                require(0<len(name)<=100 and all(c[0].casefold()!=name.casefold() for c in cats),"Use distinct category names.")
                cats.append((name,number(price,True),number(limit)))
        if fee or any(c[1] for c in cats):
            transfer = field("transfer",1500)
    eid = sql("""INSERT INTO events(sid,creator,title,description,instructions,starts,venue,mode,fee,cap,
                 deadline,multi,link,transfer,original_title,original_description,original_instructions)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",sid,g.user["id"],title,description,instructions,
                 starts,venue,mode,fee,cap,deadline,multi,link,transfer,title,description,instructions).lastrowid
    for cat in cats:
        sql("INSERT INTO categories(eid,name,fee,cap) VALUES(?,?,?,?)",eid,*cat)
    audit("Submitted","event",eid)
    return done("Submitted for publication review.",f"/manage/{eid}")

@app.get("/manage/<int:eid>")
def manage(eid):
    e = event(eid)
    if not g.user["admin"]:
        assigned(e["sid"])
    return render_template("manage.html",e=e,cats=categories(eid),owner=e["creator"]==g.user["id"])

@app.post("/decision/<int:eid>")
def decide(eid):
    admin()
    e = event(eid)
    require(not e["deleted"] and e["status"]=="Pending","This submission is no longer pending.")
    decision = field("decision")
    require(decision in ("Approved","Rejected"),"Select a decision.")
    note = field("note",500,0) if decision=="Rejected" else ""
    sql("INSERT INTO decisions(eid,actor,decision,note) VALUES(?,?,?,?)",eid,g.user["id"],decision,note)
    sql("UPDATE events SET status=? WHERE id=?",decision,eid)
    audit(decision,"event",eid)
    return done("Publication decision recorded.","/admin/queue")

@app.post("/manage/<int:eid>/<action>")
def change(eid,action):
    e = event(eid)
    assigned(e["sid"])
    allow(e["creator"]==g.user["id"] and not e["deleted"])
    if action=="delete":
        require(field("confirm")==str(eid),"Confirm deletion first.")
        sql("UPDATE events SET deleted=1 WHERE id=?",eid)
        audit("Deleted","event",eid)
        return done("Event deleted. Records are retained.",f"/manage/{eid}")
    allow(action=="correct" and set(request.form)=={"title","description","instructions","confirm"})
    require(field("confirm")=="on","Confirm that meaning is unchanged.")
    values = []
    for key,limit in (("title",150),("description",4000),("instructions",2500)):
        value = field(key,limit)
        original = e["original_"+key].casefold()
        require(re.findall(r"\d+|https?://\S+", original)==re.findall(r"\d+|https?://\S+",value.casefold())
                and SequenceMatcher(None,original,value.casefold(),autojunk=False).ratio()>=0.85,
                "Only minor text corrections are allowed. Delete and replace for material changes.")
        values.append(value)
    sql("UPDATE events SET title=?,description=?,instructions=? WHERE id=?",*values,eid)
    audit("Corrected text","event",eid)
    return done("Corrections saved.",f"/manage/{eid}")
