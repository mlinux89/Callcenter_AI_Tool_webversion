import sys
import uuid
import io
from fastapi import FastAPI, Request, HTTPException, Depends, UploadFile, File
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse, Response
from fastapi.middleware.cors import CORSMiddleware
import base64, mimetypes
from os import path, makedirs, scandir, remove, walk, rename, getenv
from datetime import datetime, timedelta
from shutil import move, copy2, rmtree
from openpyxl import Workbook, load_workbook
import polars as pl
import subprocess
import warnings
import fastexcel
warnings.simplefilter("ignore")
from threading import Thread

# ==========================================
# Configuration
# ==========================================
if sys.platform.strip().lower().startswith("linux") or sys.platform.strip().lower().startswith("darwin"):
    db_location = r"/media/hard/VBOX/s7ared/LinuxProjects/python/Tickets Tool/DB/"
else:
    # Resolve cgywin.dll relative to the exe when frozen, or script dir in dev
    if getattr(sys, 'frozen', False):
        _base = path.dirname(sys.executable)
        _cfg  = path.join(_base, "_internal", "cgywin.dll")
    else:
        _cfg  = path.join(path.dirname(path.abspath(__file__)), "cgywin.dll")
    with open(file=_cfg, mode='r') as pathdatabase:
        db_location = pathdatabase.readline().strip()

# ==========================================
# In-memory session store  {token: user_dict}
# ==========================================
sessions: dict = {}

# ==========================================
# Utility Functions (identical to main.py)
# ==========================================

def opendb(location, colname=None):
    try:
        if colname:
            data = pl.scan_csv(source=location, has_header=True, ignore_errors=True,
                               low_memory=False, missing_utf8_is_empty_string=True,
                               schema_overrides={colname: pl.Utf8})
        else:
            data = pl.scan_csv(source=location, has_header=True, ignore_errors=True,
                               low_memory=False, missing_utf8_is_empty_string=True)
        return data
    except Exception:
        pass


def opencsv(location, type="one"):
    try:
        if type == "one":
            with open(location, "r") as file:
                for line in file:
                    return str(line).strip().split(sep=",")
        else:
            grouplist = []
            with open(file=location, mode="r") as file:
                for everyline in file.readlines():
                    grouplist.append(everyline.strip().replace("\n", ""))
            return grouplist
    except:
        pass


def writetkt(location, dateofcase: str, tkttype: str = "new", Category: str = "-",
             item: str = "-", Q: str = "-", requestime: str = "-", requestby: str = "-",
             ACD1: str = "-", oldshift1: str = "-", newshift1: str = "-", ACD2: str = "-",
             oldshift2: str = "-", newshift2: str = "-", approvewfmtime: str = "-",
             approvewfmby: str = "-", comment: str = "-", resolution: str = "Pending"):
    fullpath = path.join(location, resolution)
    if tkttype == "new":
        filename = (dateofcase + "," + Category + "," + item + "," + Q + "," + requestime + ","
                    + requestby + "," + ACD1 + "," + oldshift1 + "," + newshift1 + "," + ACD2 + ","
                    + oldshift2 + "," + newshift2 + "," + approvewfmtime + "," + approvewfmby + "," + comment)
        with open(file=path.join(fullpath, filename), mode="a") as tkt:
            pass


def writeshift(location: str, filename: str, Shift: str):
    try:
        with open(file=path.join(location, "Updated_Roster", filename + ".linux"), mode="w") as file:
            file.write(Shift.replace("\n", "").strip())
    except:
        pass


def check_exist(filename):
    try:
        return path.exists(filename)
    except Exception:
        pass


def checkpendingticket(datecase, loginid: str):
    try:
        try:
            datte = str(datecase.strftime("%d@%m@%Y")).strip()
        except:
            pass
        logiin = "," + loginid + ","
        dirr = path.join(db_location, datecase.strftime("%b-%y"), "Tickets", "Pending")
        with scandir(path=dirr) as ticket:
            for file in ticket:
                if (datte + ",") in file.name and logiin in file.name:
                    return True
    except:
        return False


def get_tickets_data(datecase: str, loginid: str = None, tkttype: str = "Pending",
                     usertitle: str = "Other", userlob: list = None):
    if userlob is None:
        userlob = []
    header = ["Date", "Category", "Item", "Q", "Request Time", "Request By", "ACD 1",
              "Old shift1", "New shift1", "ACD 2", "Old shift2", "New shift2",
              "Approval WFM Time", "Approval WFM By", "Comment", "Resolution", "SN"]
    try:
        files = [split_data for everyfile in scandir(path.join(db_location, datecase, "Tickets", tkttype))
                 if (len(split_data := ((everyfile.name + f",{tkttype}").split(",") + [everyfile.name])) == len(header))]
        tktssemi = pl.DataFrame(data=files, schema=header, strict=False, orient="row")
        itemcol = tktssemi.with_columns([
            pl.col("Date").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("Date"),
            pl.col("Request Time").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("Request Time"),
            pl.col("Old shift1").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("Old shift1"),
            pl.col("New shift1").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("New shift1"),
            pl.col("Old shift2").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("Old shift2"),
            pl.col("New shift2").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("New shift2"),
            pl.col("Approval WFM Time").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).alias("Approval WFM Time"),
            pl.col("Comment").str.replace_all("!", " ", literal=True).alias("Comment"),
            pl.col("Category").str.replace_all("0", "Schedule", literal=True).str.replace_all("1", "Schedule", literal=True).str.replace_all("2", "Schedule", literal=True).str.replace_all("3", "Schedule", literal=True).str.replace_all("4", "Conformance", literal=True).str.replace_all("5", "Justification", literal=True).str.replace_all("6", "Adherence", literal=True).alias("Category"),
            pl.col("Item").str.replace_all("0", "Swap Shift", literal=True).str.replace_all("1", "Move Shift", literal=True).str.replace_all("2", "Move OFF", literal=True).str.replace_all("3", "Update Shift", literal=True).str.replace_all("4", "LOE", literal=True).str.replace_all("5", "Absent", literal=True).alias("Item")
        ])

        if usertitle != "OP/TR" and (loginid is None or loginid == ''):
            itemcolfinal = itemcol
        elif usertitle != "OP/TR" and loginid:
            itemcolfinal = itemcol.filter((pl.col('ACD 1') == loginid) | (pl.col('ACD 2') == loginid))
        elif usertitle == "OP/TR" and (loginid is None or loginid == ''):
            itemcolfinal = itemcol.filter(pl.col("Q").is_in(userlob))
        else:
            itemcolfinal = itemcol.filter((pl.col("Q").is_in(userlob)) & ((pl.col('ACD 1') == loginid) | (pl.col('ACD 2') == loginid)))

        return {"headers": header, "rows": [list(r) for r in itemcolfinal.rows()]}
    except:
        return {"headers": header, "rows": []}


def get_agent_info(login_id: str, date_obj):
    """Get agent info from Original_Roster file for a given date"""
    try:
        serial = str((date_obj - datetime(1899, 12, 30).date()).days)
        month_str = date_obj.strftime("%b-%y")
        file = path.join(db_location, month_str, "Original_Roster", f"{serial}_{login_id}.linux")
        rowdata = opencsv(location=file)
        if not rowdata:
            return None
        # Try updated roster first
        try:
            ufile = path.join(db_location, month_str, "Updated_Roster", f"{serial}_{login_id}.linux")
            udata = opencsv(location=ufile)
            shift_today = udata[0] if udata else rowdata[17]
        except:
            shift_today = rowdata[17]

        return {
            "lob": rowdata[7],
            "name": rowdata[5],
            "tl": rowdata[15],
            "batch": rowdata[9],
            "shift": shift_today,
            "serial": serial,
        }
    except:
        return None


def get_user_shifts_5days(login_id: str, start_date, db_loc: str):
    """Get 5 days shifts for an agent starting from start_date"""
    shifts = []
    for i in range(5):
        d = start_date + timedelta(days=i)
        serial = str((d - datetime(1899, 12, 30).date()).days)
        month = d.strftime("%b-%y")
        try:
            ufile = path.join(db_loc, month, "Updated_Roster", f"{serial}_{login_id}.linux")
            udata = opencsv(location=ufile)
            if udata:
                shifts.append(udata[0])
                continue
        except:
            pass
        try:
            ofile = path.join(db_loc, month, "Original_Roster", f"{serial}_{login_id}.linux")
            odata = opencsv(location=ofile)
            shifts.append(odata[17] if odata else "")
        except:
            shifts.append("")
    return shifts


# ==========================================
# FastAPI app
# ==========================================
app = FastAPI(title="WF Tickets Tool")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache_static(request, call_next):
    response = await call_next(request)
    if request.url.path in ('/', '/favicon.ico') or request.url.path.startswith('/static/'):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


# ── Static file serving ──────────────────────────────────────────────────────
# In compiled (Nuitka) mode: serve from embedded bytes in static_bundle.py
# In dev mode: serve from disk via StaticFiles
try:
    import static_bundle as _sb
    _STATIC = {k: base64.b64decode(v) for k, v in _sb.FILES.items()}
except ImportError:
    _STATIC = {}
    from fastapi.staticfiles import StaticFiles
    app.mount("/static", StaticFiles(directory=path.join(path.dirname(__file__), "static")), name="static")

_STATIC_MIME = {'.html': 'text/html; charset=utf-8',
                '.js':   'application/javascript; charset=utf-8',
                '.css':  'text/css; charset=utf-8',
                '.ico':  'image/x-icon'}

if _STATIC:
    @app.get("/static/{filename}")
    def serve_static(filename: str):
        if filename not in _STATIC:
            raise HTTPException(status_code=404)
        ext = path.splitext(filename)[1]
        return Response(content=_STATIC[filename],
                        media_type=_STATIC_MIME.get(ext, 'application/octet-stream'))


# ==========================================
# Session dependency
# ==========================================
def get_session(request: Request):
    token = request.cookies.get("session_token") or request.headers.get("X-Session-Token")
    if not token or token not in sessions:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return sessions[token]


# ==========================================
# Routes
# ==========================================

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    if 'joke.ico' in _STATIC:
        return Response(content=_STATIC['joke.ico'], media_type="image/x-icon")
    return FileResponse(path.join(path.dirname(__file__), "icons", "joke.ico"), media_type="image/x-icon")


@app.get("/api/system-user", include_in_schema=False)
def system_user():
    username = (getenv('USER') or getenv('USERNAME') or '').strip()
    return {"citrix": username}


@app.get("/")
def index():
    if 'index.html' in _STATIC:
        return Response(content=_STATIC['index.html'], media_type="text/html; charset=utf-8")
    return FileResponse(path.join(path.dirname(__file__), "static", "index.html"))


@app.post("/api/user-lookup")
async def user_lookup(request: Request):
    body = await request.json()
    citrix_id = str(body.get("citrix_id", "")).strip()
    if not citrix_id:
        raise HTTPException(status_code=400, detail="Citrix ID required")
    system_user = (getenv('USER') or getenv('USERNAME') or '').strip()
    if system_user and citrix_id.lower() != system_user.lower():
        raise HTTPException(status_code=401, detail="Citrix ID does not match the system user")
    try:
        userinfofull = opendb(location=path.join(db_location, 'usersettings.linux'))
        userinfo = userinfofull.filter(pl.col('Citrix ID') == citrix_id).collect()
        if userinfo.is_empty():
            raise HTTPException(status_code=401, detail="User not found")
        return {"ok": True, "fullname": userinfo.select("Full Name")[0, 0], "citrix": citrix_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/login")
async def login(request: Request):
    body = await request.json()
    citrix_id = str(body.get("citrix_id", "")).strip()
    if not citrix_id:
        raise HTTPException(status_code=400, detail="Citrix ID required")
    # Check against OS system user (same as main.py: getenv('USER') Linux / getenv('USERNAME') Windows)
    system_user = (getenv('USER') or getenv('USERNAME') or '').strip()
    if system_user and citrix_id.lower() != system_user.lower():
        raise HTTPException(status_code=401, detail="Citrix ID does not match the system user")
    try:
        userinfofull = opendb(location=path.join(db_location, 'usersettings.linux'))
        userinfo = userinfofull.filter(pl.col('Citrix ID') == citrix_id).collect()
        if userinfo.is_empty():
            raise HTTPException(status_code=401, detail="User not found")
        usertitle = userinfo.select("Access")[0, 0]
        userfullname = userinfo.select("Full Name")[0, 0]
        if usertitle == "OP/TR":
            userlob = userinfo.select('LOBs')[:, 0].to_list()
        else:
            lobs = opendb(location=path.join(db_location, 'rostersettings.linux')).collect()
            userlob = lobs[:, 0].to_list()

        # Freeze check: non-Admin users blocked when app is frozen
        frozen = check_exist(path.join(db_location, "freeze.linux"))
        if frozen and usertitle != "Admin":
            raise HTTPException(status_code=423, detail="😉🤞 Application is in maintenance mode, please come back later")

        token = str(uuid.uuid4())
        sessions[token] = {
            "citrix": citrix_id,
            "fullname": userfullname,
            "title": usertitle,
            "lob": userlob,
        }
        resp = JSONResponse({"ok": True, "fullname": userfullname, "title": usertitle, "lob": userlob})
        resp.set_cookie("session_token", token, httponly=True, samesite="lax")
        return resp
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0

def kill_port(port=8000):
    result = subprocess.run(f'netstat -ano | findstr :{port}', shell=True, capture_output=True, text=True, creationflags=_NO_WINDOW)
    pids = set()
    for line in result.stdout.strip().splitlines():
        parts = line.split()
        if parts:
            pid = parts[-1]
            if pid.isdigit() and pid != '0':
                pids.add(pid)
    for pid in pids:
        subprocess.run(f'taskkill /F /T /PID {pid}', shell=True, capture_output=True, creationflags=_NO_WINDOW)


def _do_restart():
    from time import sleep
    sleep(1)
    subprocess.Popen([sys.executable, path.abspath(__file__)], creationflags=_NO_WINDOW)


@app.post("/api/logout")
def logout(request: Request):
    token = request.cookies.get("session_token")
    if token and token in sessions:
        del sessions[token]
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("session_token")
    Thread(target=_do_restart, daemon=True).start()
    return resp


@app.get("/api/me")
def me(user=Depends(get_session)):
    return user


@app.get("/api/freeze-status")
def freeze_status(user=Depends(get_session)):
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    return {"frozen": bool(frozen), "is_admin": user["title"] == "Admin"}


@app.get("/api/process")
def get_process(user=Depends(get_session)):
    try:
        processdata = opencsv(path.join(db_location, "processticket.linux"), type="many")
        return {
            "apply": str(processdata[0].replace("apply=", "").replace("\n", "")),
            "absent": int(processdata[1].replace("Absent=", "").replace("\n", "")),
            "other": int(processdata[2].replace("other=", "").replace("\n", "")),
            "lob1": str(processdata[3].replace("lob1=", "").replace("\n", "")),
            "lob2": str(processdata[4].replace("lob2=", "").replace("\n", "")),
            "lob3": str(processdata[5].replace("lob3=", "").replace("\n", "")),
            "lob4": str(processdata[6].replace("lob4=", "").replace("\n", "")),
        }
    except:
        return {}


@app.get("/api/months")
def get_months(user=Depends(get_session)):
    try:
        months = []
        for entry in scandir(db_location):
            if entry.is_dir() and "-" in entry.name and len(entry.name) == 6:
                months.append(entry.name)
        months.sort(key=lambda m: datetime.strptime(m, "%b-%y"))
        return months
    except:
        return []


# ==========================================
# Schedule endpoints
# ==========================================

@app.get("/api/schedule/lobs")
def get_lobs(user=Depends(get_session)):
    return user["lob"]


@app.post("/api/schedule")
async def get_schedule(request: Request, user=Depends(get_session)):
    """Generate schedule - returns CSV as download"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    lobs_selected = body.get("lobs", [])
    view_type = body.get("view_type", "MTD")   # MTD | Day | Week
    style = body.get("style", "New")           # New | Old
    sch_type = body.get("sch_type", "Planner") # Planner | Updated
    date_str = body.get("date", datetime.today().strftime("%d/%m/%Y"))  # dd/mm/yyyy
    month_str = body.get("month", datetime.today().strftime("%b-%y"))   # e.g. Mar-25

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
    except:
        date_obj = datetime.today().date()

    userlob = user["lob"]
    lobselected = [l for l in lobs_selected if l in userlob] if lobs_selected else userlob

    try:
        columns_new = ["Date", "Premises", "Segment", "PT User", "ACD ID", "Name", "G", "Queue",
                       "Language", "Batch", "Citrix UID", "Date of Join", "Certified Date",
                       "Go Live Date", "Team Leader", "Supervisor", "Manager", "Shift", "HC", "Staff ID", "Operation Date"]
        columns_old = ["Premises", "Segment", "PT User", "ACD ID", "Name", "G", "Queue",
                       "Language", "Batch", "Citrix UID", "Date of Join", "Certified Date",
                       "Go Live Date", "Team Leader", "Supervisor", "Manager", "HC", "Staff ID", "Operation Date"]
        columns_upd = ["Date", "Premises", "Segment", "PT User", "ACD ID", "Name", "G", "Queue",
                       "Language", "Batch", "Citrix UID", "Date of Join", "Certified Date",
                       "Go Live Date", "Team Leader", "Supervisor", "Manager", "Shift", "HC", "Staff ID", "Operation Date", "Serial"]

        def make_days(base):
            return [( base + timedelta(days=i)).strftime("%d/%m/%Y") for i in range(7)]

        # --- Planner + New Style ---
        if sch_type == "Planner" and style == "New":
            if view_type == "MTD":
                rosterfull = opendb(path.join(db_location, month_str, "RosterFull.linux"), "ACD ID").filter(pl.col("Queue").is_in(lobselected)).select(columns_new).collect().sort("Queue", multithreaded=True)
            elif view_type == "Day":
                rosterfull = opendb(path.join(db_location, date_obj.strftime("%b-%y"), "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date") == date_obj.strftime("%d/%m/%Y"))).select(columns_new).collect().sort("Queue", multithreaded=True)
            else:  # Week
                DAYS = make_days(date_obj)
                m1 = opendb(path.join(db_location, date_obj.strftime("%b-%y"), "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS))).select(columns_new).collect().sort("Queue", multithreaded=True)
                try:
                    m2 = opendb(path.join(db_location, (date_obj + timedelta(days=6)).strftime("%b-%y"), "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS))).select(columns_new).collect().sort("Queue", multithreaded=True)
                    rosterfull = m1.extend(m2) if not m2.is_empty() else m1
                except:
                    rosterfull = m1

            buf = io.BytesIO()
            rosterfull.write_csv(buf, include_header=True)
            buf.seek(0)
            return StreamingResponse(buf, media_type="text/csv",
                                     headers={"Content-Disposition": f"attachment; filename=Roster_{datetime.now().strftime('%d%m%y-%H%M%S')}.csv"})

        # --- Planner + Old Style (pivot) ---
        elif sch_type == "Planner" and style == "Old":
            if view_type == "MTD":
                rosterfull1 = opendb(path.join(db_location, month_str, "RosterFull.linux"), "ACD ID").filter(pl.col("Queue").is_in(lobselected)).collect()
            elif view_type == "Day":
                rosterfull1 = opendb(path.join(db_location, date_obj.strftime("%b-%y"), "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date") == date_obj.strftime("%d/%m/%Y"))).collect()
            else:
                DAYS = make_days(date_obj)
                m1 = opendb(path.join(db_location, date_obj.strftime("%b-%y"), "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS))).collect()
                try:
                    m2 = opendb(path.join(db_location, (date_obj + timedelta(days=6)).strftime("%b-%y"), "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS))).collect()
                    rosterfull1 = m1.extend(m2) if not m2.is_empty() else m1
                except:
                    rosterfull1 = m1

            rosterfulldetails = rosterfull1.select(columns_old).reverse().unique(subset="ACD ID")
            rosteragentshifts = rosterfull1.select(["Date", "ACD ID", "Shift"]).pivot(values="Shift", index="ACD ID", on="Date", aggregate_function=None)
            rosterfull = rosterfulldetails.join(other=rosteragentshifts, on="ACD ID", how="left").fill_null("NO").sort("Queue", multithreaded=True)
            rosterfinalfull = rosterfull.select(pl.exclude(["HC", "Staff ID", "Operation Date"]), "HC", "Staff ID", "Operation Date")
            buf = io.BytesIO()
            rosterfinalfull.write_csv(buf, include_header=True)
            buf.seek(0)
            return StreamingResponse(buf, media_type="text/csv",
                                     headers={"Content-Disposition": f"attachment; filename=Roster_{datetime.now().strftime('%d%m%y-%H%M%S')}.csv"})

        # --- Updated + New Style ---
        elif sch_type == "Updated" and style == "New":
            columns_out_new = ["Date", "Premises", "Segment", "PT User", "ACD ID", "Name", "G", "Queue",
                               "Language", "Batch", "Citrix UID", "Date of Join", "Certified Date",
                               "Go Live Date", "Team Leader", "Supervisor", "Manager", "Shift Update",
                               "HC", "Staff ID", "Operation Date"]
            nextmonth = None
            if view_type == "MTD":
                datte = month_str
                roster_lazy = opendb(path.join(db_location, month_str, "RosterFull.linux"), "ACD ID").filter(pl.col("Queue").is_in(lobselected))
            elif view_type == "Day":
                datte = date_obj.strftime("%b-%y")
                roster_lazy = opendb(path.join(db_location, datte, "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date") == date_obj.strftime("%d/%m/%Y")))
            else:  # Week
                datte = date_obj.strftime("%b-%y")
                DAYS = make_days(date_obj)
                next_datte = (date_obj + timedelta(days=6)).strftime("%b-%y")
                m1 = opendb(path.join(db_location, datte, "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS)))
                if next_datte != datte:
                    try:
                        m2 = opendb(path.join(db_location, next_datte, "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS)))
                        if not m2.limit(1).collect().is_empty():
                            roster_lazy = m1.collect().extend(m2.collect()).lazy()
                            nextmonth = next_datte
                        else:
                            roster_lazy = m1
                    except:
                        roster_lazy = m1
                else:
                    roster_lazy = m1

            try:
                has_serial = "Serial" in roster_lazy.columns
                if not has_serial:
                    raise ValueError("Serial column not found in roster, falling back to planner shifts")
                rosterfull = roster_lazy.select(columns_upd).sort("Queue", multithreaded=True)
                files = [everyfile.path for everyfile in scandir(path.join(db_location, datte, "Updated_Roster")) if everyfile.name.endswith(".linux")]
                if nextmonth:
                    try:
                        files2 = [everyfile.path for everyfile in scandir(path.join(db_location, nextmonth, "Updated_Roster")) if everyfile.name.endswith(".linux")]
                        files.extend(files2)
                    except:
                        pass
                loadticketsemi = pl.scan_csv(files, ignore_errors=True, low_memory=False, has_header=False, include_file_paths="ticketname").with_columns(pl.col("ticketname").str.replace(r"^.*[\/\\]", "").str.replace(".linux", "", literal=True).str.strip_chars())
                tkts = loadticketsemi.with_columns(pl.col("ticketname").str.replace(".linux", "", literal=True).str.strip_chars()).rename({"column_1": "Shiftt"})
                initailsch = rosterfull.join(other=tkts, how='left', right_on="ticketname", left_on="Serial")
                initailsch = initailsch.with_columns(
                    pl.when(pl.col("Shiftt").is_null()).then(pl.col("Shift")).otherwise(pl.col("Shiftt")).alias("Shift Update")
                )
                rosterfull1 = initailsch.select(columns_out_new).rename({"Shift Update": "Shift"}).collect().fill_null("NO").sort("Queue", multithreaded=True)
            except:
                # Fallback: Serial missing or Updated_Roster empty — output planner shifts
                rosterfull1 = roster_lazy.select(columns_new).collect().fill_null("NO").sort("Queue", multithreaded=True)

            buf = io.BytesIO()
            rosterfull1.write_csv(buf, include_header=True)
            buf.seek(0)
            return StreamingResponse(buf, media_type="text/csv",
                                     headers={"Content-Disposition": f"attachment; filename=Roster_{datetime.now().strftime('%d%m%y-%H%M%S')}.csv"})

        # --- Updated + Old Style (pivot) ---
        else:
            columns_upd2 = ["Premises", "Segment", "PT User", "ACD ID", "Name", "G", "Queue",
                            "Language", "Batch", "Citrix UID", "Date of Join", "Certified Date",
                            "Go Live Date", "Team Leader", "Supervisor", "Manager", "HC", "Staff ID", "Operation Date"]
            columns_out_old = ["Date", "Premises", "Segment", "PT User", "ACD ID", "Name", "G", "Queue",
                               "Language", "Batch", "Citrix UID", "Date of Join", "Certified Date",
                               "Go Live Date", "Team Leader", "Supervisor", "Manager", "Shift Update",
                               "HC", "Staff ID", "Operation Date"]
            nextmonth = None
            if view_type == "MTD":
                datte = month_str
                roster_lazy = opendb(path.join(db_location, month_str, "RosterFull.linux"), "ACD ID").filter(pl.col("Queue").is_in(lobselected))
            elif view_type == "Day":
                datte = date_obj.strftime("%b-%y")
                roster_lazy = opendb(path.join(db_location, datte, "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date") == date_obj.strftime("%d/%m/%Y")))
            else:  # Week
                datte = date_obj.strftime("%b-%y")
                DAYS = make_days(date_obj)
                next_datte = (date_obj + timedelta(days=6)).strftime("%b-%y")
                m1 = opendb(path.join(db_location, datte, "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS)))
                if next_datte != datte:
                    try:
                        m2 = opendb(path.join(db_location, next_datte, "RosterFull.linux"), "ACD ID").filter((pl.col("Queue").is_in(lobselected)) & (pl.col("Date").is_in(DAYS)))
                        if not m2.limit(1).collect().is_empty():
                            roster_lazy = m1.collect().extend(m2.collect()).lazy()
                            nextmonth = next_datte
                        else:
                            roster_lazy = m1
                    except:
                        roster_lazy = m1
                else:
                    roster_lazy = m1

            try:
                has_serial = "Serial" in roster_lazy.columns
                if not has_serial:
                    raise ValueError("Serial column not found in roster, falling back to planner shifts")
                rosterfullfinal = roster_lazy.select(columns_upd).sort("Queue", multithreaded=True)
                files = [everyfile.path for everyfile in scandir(path.join(db_location, datte, "Updated_Roster")) if everyfile.name.endswith(".linux")]
                if nextmonth:
                    try:
                        files2 = [everyfile.path for everyfile in scandir(path.join(db_location, nextmonth, "Updated_Roster")) if everyfile.name.endswith(".linux")]
                        files.extend(files2)
                    except:
                        pass
                loadticketsemi = pl.scan_csv(files, ignore_errors=True, low_memory=False, has_header=False, include_file_paths="ticketname").with_columns(pl.col("ticketname").str.replace(r"^.*[\/\\]", "").str.replace(".linux", "", literal=True).str.strip_chars())
                tkts = loadticketsemi.with_columns(pl.col("ticketname").str.replace(".linux", "", literal=True).str.strip_chars()).rename({"column_1": "Shiftt"})
                initailsch = rosterfullfinal.join(other=tkts, how='left', right_on="ticketname", left_on="Serial")
                initailsch = initailsch.with_columns(
                    pl.when(pl.col("Shiftt").is_null()).then(pl.col("Shift")).otherwise(pl.col("Shiftt")).alias("Shift Update")
                )
                rosterfull1 = initailsch.select(columns_out_old).rename({"Shift Update": "Shift"}).collect()
            except:
                # Fallback: Serial missing or Updated_Roster empty — output planner shifts
                rosterfull1 = roster_lazy.select(columns_new).collect()

            rosterfulldetails = rosterfull1.select(columns_upd2).reverse().unique(subset="ACD ID")
            rosteragentshifts = rosterfull1.select(["Date", "ACD ID", "Shift"]).pivot(values="Shift", index="ACD ID", on="Date", aggregate_function=None)
            rosterfull = rosterfulldetails.join(other=rosteragentshifts, on="ACD ID", how="left").select(pl.exclude(["HC", "Staff ID", "Operation Date"]), "HC", "Staff ID", "Operation Date").fill_null("NO").sort("Queue", multithreaded=True)
            buf = io.BytesIO()
            rosterfull.write_csv(buf, include_header=True)
            buf.seek(0)
            return StreamingResponse(buf, media_type="text/csv",
                                     headers={"Content-Disposition": f"attachment; filename=Roster_{datetime.now().strftime('%d%m%y-%H%M%S')}.csv"})

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# Agent info endpoint
# ==========================================

@app.get("/api/agent/{login_id}")
def get_agent(login_id: str, date: str = None, user=Depends(get_session)):
    """Get agent info for a given login_id and date (dd/mm/yyyy)"""
    try:
        if date:
            date_obj = datetime.strptime(date, "%d/%m/%Y").date()
        else:
            date_obj = datetime.today().date()
        info = get_agent_info(login_id, date_obj)
        if not info:
            return {"error": "Agent not found"}
        if info["lob"] not in user["lob"]:
            return {"error": "Agent not in your LOB"}
        # Also get 5-day shifts
        shifts = get_user_shifts_5days(login_id, date_obj, db_location)
        info["shifts_5days"] = shifts
        return info
    except Exception as e:
        return {"error": str(e)}


# ==========================================
# Ticket lists
# ==========================================

@app.get("/api/tickets/loe-list")
def get_loe_list(user=Depends(get_session)):
    try:
        data = opencsv(path.join(db_location, "loe.linux"), type="many")
        return data or []
    except:
        return []


@app.get("/api/tickets/move-shift-list")
def get_move_shift_list(user=Depends(get_session)):
    try:
        data = opencsv(path.join(db_location, "moveshift.linux"), type="many")
        return data or []
    except:
        return []


@app.get("/api/tickets")
def get_tickets(month: str, tkttype: str = "Pending", loginid: str = None, user=Depends(get_session)):
    """Get tickets for a given month and type"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")
    result = get_tickets_data(
        datecase=month,
        loginid=loginid,
        tkttype=tkttype,
        usertitle=user["title"],
        userlob=user["lob"]
    )
    return result


# ==========================================
# Ticket submission endpoints
# ==========================================

@app.post("/api/tickets/swap")
async def submit_swap(request: Request, user=Depends(get_session)):
    """Submit Swap Shift ticket"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    date_str = body.get("date")   # dd/mm/yyyy
    login1 = body.get("login1", "").strip()
    login2 = body.get("login2", "").strip()
    comment = body.get("comment", "Mahmoud Linux")

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
        month_str = date_obj.strftime("%b-%y")
        serial = str((date_obj - datetime(1899, 12, 30).date()).days)

        # Check process deadlines
        processdata = opencsv(path.join(db_location, "processticket.linux"), type="many")
        Applyprocess = str(processdata[0].replace("apply=", "").replace("\n", ""))
        resttktprocess = int(processdata[2].replace("other=", "").replace("\n", ""))
        lob1p = str(processdata[3].replace("lob1=", "").replace("\n", ""))
        lob2p = str(processdata[4].replace("lob2=", "").replace("\n", ""))
        lob3p = str(processdata[5].replace("lob3=", "").replace("\n", ""))
        lob4p = str(processdata[6].replace("lob4=", "").replace("\n", ""))

        info1 = get_agent_info(login1, date_obj)
        info2 = get_agent_info(login2, date_obj)

        if not info1 or not info2:
            raise HTTPException(status_code=400, detail="Agent not found")
        if info1["lob"] not in user["lob"] or info2["lob"] not in user["lob"]:
            raise HTTPException(status_code=403, detail="Agent not in your LOB")
        if info1["lob"] != info2["lob"]:
            raise HTTPException(status_code=400, detail="Agents must be in the same LOB")
        if login1 == login2:
            raise HTTPException(status_code=400, detail="Cannot swap same agent")
        if info1["shift"] == info2["shift"]:
            raise HTTPException(status_code=400, detail="Shifts are already the same")

        bad_shifts = ["", None, "NO", "No Data", "Before Live"]
        for s in [info1["shift"], info2["shift"]]:
            if s in bad_shifts or (s and (s[:4] == "Cer-" or s[:6] == "Fixed-")):
                raise HTTPException(status_code=400, detail="Invalid shift for swap")

        # Deadline check
        variancee = (datetime.today().date() - date_obj).days
        if (info1["lob"] in [lob1p, lob2p, lob3p, lob4p]) and user["title"] in ["OP/TR", "Other"] and (variancee > resttktprocess) and resttktprocess != -1:
            raise HTTPException(status_code=400, detail="Request exceeded deadline")

        checkpending1 = checkpendingticket(date_obj, login1)
        checkpending2 = checkpendingticket(date_obj, login2)
        if checkpending1 or checkpending2:
            raise HTTPException(status_code=400, detail="Pending ticket already exists")

        time = datetime.now()
        if user["title"] in ["Admin", "WF"]:
            wfuser = user["citrix"]
            wfdate = time.strftime("%d-%m-%Y %H:%M:%S.%f")
            resolution = "Done"
        else:
            wfuser = "-"
            wfdate = "-"
            resolution = "Done"  # Swap goes to Done directly

        enc = lambda s: str(s).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")

        writetkt(
            path.join(db_location, month_str, "Tickets"),
            dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
            tkttype="new",
            requestby=user["citrix"],
            requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
            Category="0", item="0",
            Q=info1["lob"],
            ACD1=login1, oldshift1=enc(info1["shift"]), newshift1=enc(info2["shift"]),
            ACD2=login2, oldshift2=enc(info2["shift"]), newshift2=enc(info1["shift"]),
            approvewfmtime=enc(wfdate), approvewfmby=wfuser,
            comment=enc(comment) or "-",
            resolution=resolution
        )

        # Write shifts
        writeshift(location=path.join(db_location, month_str),
                   filename=f"{serial}_{login1}", Shift=info2["shift"])
        writeshift(location=path.join(db_location, month_str),
                   filename=f"{serial}_{login2}", Shift=info1["shift"])

        return {"ok": True, "message": "Swap Shift request created successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tickets/move")
async def submit_move(request: Request, user=Depends(get_session)):
    """Submit Move Shift or Move OFF ticket"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    date_str = body.get("date")        # dd/mm/yyyy - main date
    date2_str = body.get("date2", "")  # dd/mm/yyyy - second date (for Move OFF)
    login1 = body.get("login1", "").strip()
    new_shift = body.get("new_shift", "")
    comment = body.get("comment", "Mahmoud Linux")
    is_move_off = body.get("is_move_off", False)

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
        month_str = date_obj.strftime("%b-%y")
        serial = str((date_obj - datetime(1899, 12, 30).date()).days)

        processdata = opencsv(path.join(db_location, "processticket.linux"), type="many")
        Applyprocess = str(processdata[0].replace("apply=", "").replace("\n", ""))
        resttktprocess = int(processdata[2].replace("other=", "").replace("\n", ""))
        lob1p = str(processdata[3].replace("lob1=", "").replace("\n", ""))
        lob2p = str(processdata[4].replace("lob2=", "").replace("\n", ""))
        lob3p = str(processdata[5].replace("lob3=", "").replace("\n", ""))
        lob4p = str(processdata[6].replace("lob4=", "").replace("\n", ""))

        info1 = get_agent_info(login1, date_obj)
        if not info1:
            raise HTTPException(status_code=400, detail="Agent not found")
        if info1["lob"] not in user["lob"]:
            raise HTTPException(status_code=403, detail="Agent not in your LOB")

        variancee = (datetime.today().date() - date_obj).days
        if (info1["lob"] in [lob1p, lob2p, lob3p, lob4p]) and user["title"] in ["OP/TR", "Other"] and (variancee > resttktprocess) and resttktprocess != -1:
            raise HTTPException(status_code=400, detail="Request exceeded deadline")

        checkpending1 = checkpendingticket(date_obj, login1)
        if checkpending1:
            raise HTTPException(status_code=400, detail="Pending ticket already exists")

        time = datetime.now()
        if user["title"] in ["Admin", "WF"]:
            wfuser = user["citrix"]
            wfdate = time.strftime("%d-%m-%Y %H:%M:%S.%f")
            finalaction = "Done"
        else:
            wfuser = "-"
            wfdate = "-"
            finalaction = "Pending"

        enc = lambda s: str(s).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")

        if is_move_off and date2_str:
            # Move OFF - needs two dates
            date2_obj = datetime.strptime(date2_str, "%d/%m/%Y").date()
            if date_obj.strftime("%b-%y") != date2_obj.strftime("%b-%y"):
                raise HTTPException(status_code=400, detail="Both dates must be in same month")

            serial2 = str((date2_obj - datetime(1899, 12, 30).date()).days)
            info2 = get_agent_info(login1, date2_obj)
            if not info2:
                raise HTTPException(status_code=400, detail="Agent not found for second date")

            oldshifts1 = info1["shift"]
            oldshifts2 = info2["shift"]

            if not (oldshifts1 == "OFF" or oldshifts2 == "OFF"):
                raise HTTPException(status_code=400, detail="One of the days must be OFF")
            if oldshifts1 == oldshifts2:
                raise HTTPException(status_code=400, detail="Both shifts are the same")

            bad_shifts = ["", None, "NO", "No Data", "Before Live"]
            for s in [oldshifts1, oldshifts2]:
                if s in bad_shifts or (s and (s[:4] == "Cer-" or s[:6] == "Fixed-")):
                    raise HTTPException(status_code=400, detail="Invalid shift")

            checkpending2 = checkpendingticket(date2_obj, login1)
            if checkpending2:
                raise HTTPException(status_code=400, detail="Pending ticket exists for second date")

            writetkt(
                path.join(db_location, month_str, "Tickets"),
                dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
                tkttype="new", requestby=user["citrix"],
                requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
                Category="2", item="2", Q=info1["lob"],
                ACD1=login1, oldshift1=enc(oldshifts1), newshift1=enc(oldshifts2),
                ACD2=login1, oldshift2=enc(oldshifts2), newshift2=enc(oldshifts1),
                approvewfmtime=enc(wfdate), approvewfmby=wfuser,
                comment=enc(comment) or "-", resolution=finalaction
            )

            if finalaction == "Done":
                writeshift(location=path.join(db_location, month_str),
                           filename=f"{serial}_{login1}", Shift=oldshifts2)
                writeshift(location=path.join(db_location, month_str),
                           filename=f"{serial2}_{login1}", Shift=oldshifts1)

        else:
            # Move Shift
            oldshifts1 = info1["shift"]
            bad_shifts = ["", None, "OFF", "NO", "No Data", "Before Live"]
            if oldshifts1 in bad_shifts or (oldshifts1 and (oldshifts1[:4] == "Cer-" or oldshifts1[:6] == "Fixed-")):
                raise HTTPException(status_code=400, detail="Invalid shift for move")
            if not new_shift:
                raise HTTPException(status_code=400, detail="New shift required")

            writetkt(
                path.join(db_location, month_str, "Tickets"),
                dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
                tkttype="new", requestby=user["citrix"],
                requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
                Category="1", item="1", Q=info1["lob"],
                ACD1=login1, oldshift1=enc(oldshifts1),
                newshift1=enc(new_shift).replace("\n", "").strip(),
                approvewfmtime=enc(wfdate), approvewfmby=wfuser,
                comment=enc(comment) or "-", resolution=finalaction
            )

            if finalaction == "Done":
                writeshift(location=path.join(db_location, month_str),
                           filename=f"{serial}_{login1}", Shift=new_shift.strip())

        return {"ok": True, "message": "Move request created successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tickets/loe")
async def submit_loe(request: Request, user=Depends(get_session)):
    """Submit LOE ticket"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    date_str = body.get("date")
    login1 = body.get("login1", "").strip()
    loe_type = body.get("loe_type", "")
    duration_from = body.get("duration_from", "")
    duration_to = body.get("duration_to", "")
    comment = body.get("comment", "Mahmoud Linux")

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
        month_str = date_obj.strftime("%b-%y")

        processdata = opencsv(path.join(db_location, "processticket.linux"), type="many")
        Applyprocess = str(processdata[0].replace("apply=", "").replace("\n", ""))
        resttktprocess = int(processdata[2].replace("other=", "").replace("\n", ""))
        lob1p = str(processdata[3].replace("lob1=", "").replace("\n", ""))
        lob2p = str(processdata[4].replace("lob2=", "").replace("\n", ""))
        lob3p = str(processdata[5].replace("lob3=", "").replace("\n", ""))
        lob4p = str(processdata[6].replace("lob4=", "").replace("\n", ""))

        info1 = get_agent_info(login1, date_obj)
        if not info1:
            raise HTTPException(status_code=400, detail="Agent not found")
        if info1["lob"] not in user["lob"]:
            raise HTTPException(status_code=403, detail="Agent not in your LOB")

        variancee = (datetime.today().date() - date_obj).days
        if (info1["lob"] in [lob1p, lob2p, lob3p, lob4p]) and user["title"] in ["OP/TR", "Other"] and (variancee > resttktprocess) and resttktprocess != -1:
            raise HTTPException(status_code=400, detail="Request exceeded deadline")

        checkpending1 = checkpendingticket(date_obj, login1)
        if checkpending1:
            raise HTTPException(status_code=400, detail="Pending ticket already exists")

        time = datetime.now()
        if user["title"] in ["Admin", "WF"]:
            wfuser = user["citrix"]
            wfdate = time.strftime("%d-%m-%Y %H:%M:%S.%f")
            finalaction = "Done"
        else:
            wfuser = "-"
            wfdate = "-"
            finalaction = "Pending"

        enc = lambda s: str(s).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")

        writetkt(
            path.join(db_location, month_str, "Tickets"),
            dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
            tkttype="new", requestby=user["citrix"],
            requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
            Category="4", item="4", Q=info1["lob"],
            ACD1=login1, oldshift1=enc(info1["shift"]),
            newshift1=enc(loe_type),
            ACD2="-",
            oldshift2=enc(duration_from) if duration_from else "-",
            newshift2=enc(duration_to) if duration_to else "-",
            approvewfmtime=enc(wfdate), approvewfmby=wfuser,
            comment=enc(comment) or "-", resolution=finalaction
        )
        return {"ok": True, "message": "LOE request created successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tickets/absent")
async def submit_absent(request: Request, user=Depends(get_session)):
    """Submit Absent Justification ticket"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    date_str = body.get("date")
    login1 = body.get("login1", "").strip()
    absent_type = body.get("absent_type", "")
    comment = body.get("comment", "Mahmoud Linux")

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
        month_str = date_obj.strftime("%b-%y")

        processdata = opencsv(path.join(db_location, "processticket.linux"), type="many")
        Absentprocess = int(processdata[1].replace("Absent=", "").replace("\n", ""))
        lob1p = str(processdata[3].replace("lob1=", "").replace("\n", ""))
        lob2p = str(processdata[4].replace("lob2=", "").replace("\n", ""))
        lob3p = str(processdata[5].replace("lob3=", "").replace("\n", ""))
        lob4p = str(processdata[6].replace("lob4=", "").replace("\n", ""))
        Applyprocess = str(processdata[0].replace("apply=", "").replace("\n", ""))

        info1 = get_agent_info(login1, date_obj)
        if not info1:
            raise HTTPException(status_code=400, detail="Agent not found")
        if info1["lob"] not in user["lob"]:
            raise HTTPException(status_code=403, detail="Agent not in your LOB")

        variancee = (datetime.today().date() - date_obj).days
        if (info1["lob"] in [lob1p, lob2p, lob3p, lob4p]) and user["title"] in ["OP/TR", "Other"] and (variancee > Absentprocess) and Absentprocess != -1:
            raise HTTPException(status_code=400, detail="Request exceeded deadline")

        time = datetime.now()
        if user["title"] in ["Admin", "WF"]:
            wfuser = user["citrix"]
            wfdate = time.strftime("%d-%m-%Y %H:%M:%S.%f")
            finalaction = "Done"
        else:
            wfuser = "-"
            wfdate = "-"
            finalaction = "Pending"

        enc = lambda s: str(s).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")

        writetkt(
            path.join(db_location, month_str, "Tickets"),
            dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
            tkttype="new", requestby=user["citrix"],
            requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
            Category="5", item="5", Q=info1["lob"],
            ACD1=login1, oldshift1=enc(info1["shift"]),
            newshift1=enc(absent_type),
            ACD2="-", oldshift2="-", newshift2="-",
            approvewfmtime=enc(wfdate), approvewfmby=wfuser,
            comment=enc(comment) or "-", resolution=finalaction
        )
        return {"ok": True, "message": "Absent Justification request created successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tickets/adherence")
async def submit_adherence(request: Request, user=Depends(get_session)):
    """Submit Adherence ticket"""
    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    date_str = body.get("date")
    login1 = body.get("login1", "").strip()
    consider_type = body.get("consider_type", "")
    duration_from = body.get("duration_from", "")
    duration_to = body.get("duration_to", "")
    comment = body.get("comment", "Mahmoud Linux")

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
        month_str = date_obj.strftime("%b-%y")

        processdata = opencsv(path.join(db_location, "processticket.linux"), type="many")
        resttktprocess = int(processdata[2].replace("other=", "").replace("\n", ""))
        lob1p = str(processdata[3].replace("lob1=", "").replace("\n", ""))
        lob2p = str(processdata[4].replace("lob2=", "").replace("\n", ""))
        lob3p = str(processdata[5].replace("lob3=", "").replace("\n", ""))
        lob4p = str(processdata[6].replace("lob4=", "").replace("\n", ""))
        Applyprocess = str(processdata[0].replace("apply=", "").replace("\n", ""))

        info1 = get_agent_info(login1, date_obj)
        if not info1:
            raise HTTPException(status_code=400, detail="Agent not found")
        if info1["lob"] not in user["lob"]:
            raise HTTPException(status_code=403, detail="Agent not in your LOB")

        variancee = (datetime.today().date() - date_obj).days
        if (info1["lob"] in [lob1p, lob2p, lob3p, lob4p]) and user["title"] in ["OP/TR", "Other"] and (variancee > resttktprocess) and resttktprocess != -1:
            raise HTTPException(status_code=400, detail="Request exceeded deadline")

        time = datetime.now()
        if user["title"] in ["Admin", "WF"]:
            wfuser = user["citrix"]
            wfdate = time.strftime("%d-%m-%Y %H:%M:%S.%f")
            finalaction = "Done"
        else:
            wfuser = "-"
            wfdate = "-"
            finalaction = "Pending"

        enc = lambda s: str(s).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")

        if consider_type == "Aux Break":
            newshift1_val = enc(f"{duration_from or '00:00'} TO {duration_to or '00:00'}")
        else:
            newshift1_val = enc(duration_from or "00:00")

        writetkt(
            path.join(db_location, month_str, "Tickets"),
            dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
            tkttype="new", requestby=user["citrix"],
            requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
            Category="6", item=consider_type, Q=info1["lob"],
            ACD1=login1, oldshift1=enc(info1["shift"]),
            newshift1=newshift1_val,
            ACD2="-", oldshift2="-", newshift2="-",
            approvewfmtime=enc(wfdate), approvewfmby=wfuser,
            comment=enc(comment) or "-", resolution=finalaction
        )
        return {"ok": True, "message": "Adherence request created successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tickets/update-shift")
async def submit_update_shift(request: Request, user=Depends(get_session)):
    """Submit Update Shift ticket (WF only)"""
    if user["title"] not in ["Admin", "WF"]:
        raise HTTPException(status_code=403, detail="WF or Admin access required")

    frozen = check_exist(path.join(db_location, "freeze.linux"))
    if frozen and user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Application is frozen")

    body = await request.json()
    date_str = body.get("date")
    login1 = body.get("login1", "").strip()
    new_shift = body.get("new_shift", "").strip()
    comment = body.get("comment", "Linux")

    allowed_shift = [
        "OFF", "Annual", "Comp", "P.sick", "Training Support", "Operation Support",
        "Floor Support", "SME", "Loan", "Marriage", "Maternity", "Paternity",
        "Support", "HR Support", "WF support", "Transfer", "Training Shadowing",
        "23:30", "23:00", "22:30", "22:00", "21:30", "21:00", "20:30", "20:00",
        "19:30", "19:00", "18:30", "18:00", "17:30", "17:00", "16:30", "16:00",
        "15:30", "15:00", "14:30", "14:00", "13:30", "13:00", "12:30", "12:00",
        "11:30", "11:00", "10:30", "10:00", "0:00", "0:30", "1:00", "1:30",
        "2:00", "2:30", "3:00", "3:30", "4:00", "4:30", "5:00", "5:30",
        "6:00", "6:30", "7:00", "7:30", "8:00", "8:30", "9:00", "9:30",
        "00:00", "00:30", "01:00", "01:30", "02:00", "02:30", "03:00", "03:30",
        "04:00", "04:30", "05:00", "05:30", "06:00", "06:30", "07:00", "07:30",
        "08:00", "08:30", "09:00", "09:30", "Military"
    ]

    try:
        date_obj = datetime.strptime(date_str, "%d/%m/%Y").date()
        month_str = date_obj.strftime("%b-%y")
        serial = str((date_obj - datetime(1899, 12, 30).date()).days)

        info1 = get_agent_info(login1, date_obj)
        if not info1:
            raise HTTPException(status_code=400, detail="Agent not found")

        checkpending = checkpendingticket(date_obj, login1)

        # WF: shift must be in allowed list (pending tickets don't block)
        if user["title"] == "WF" and new_shift not in allowed_shift:
            raise HTTPException(status_code=403, detail="Shift not in allowed list for WF")
        # Admin: any shift allowed, but no pending ticket
        if user["title"] == "Admin" and checkpending:
            raise HTTPException(status_code=400, detail="Pending ticket already exists")

        time = datetime.now()
        enc = lambda s: str(s).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")

        writetkt(
            path.join(db_location, month_str, "Tickets"),
            dateofcase=enc(date_obj.strftime("%d-%m-%Y")),
            tkttype="new", requestby=user["citrix"],
            requestime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
            Category="3", item="3", Q=info1["lob"],
            ACD1=login1, oldshift1=enc(info1["shift"]),
            newshift1=enc(new_shift),
            ACD2="-", oldshift2="-", newshift2="-",
            approvewfmtime=enc(time.strftime("%d-%m-%Y %H:%M:%S.%f")),
            approvewfmby=user["citrix"],
            comment=enc(comment) or "-", resolution="Done"
        )

        writeshift(location=path.join(db_location, month_str),
                   filename=f"{serial}_{login1}", Shift=new_shift)

        return {"ok": True, "message": "Update Shift done successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# Approve / Reject tickets
# ==========================================

@app.put("/api/tickets/approve")
async def approve_ticket(request: Request, user=Depends(get_session)):
    if user["title"] not in ["Admin", "WF"]:
        raise HTTPException(status_code=403, detail="WF or Admin access required")

    body = await request.json()
    month = body.get("month")
    sn_old = body.get("sn")         # original filename
    tkt_resolution = body.get("resolution")  # Pending | Done | Rejected
    comment_extra = body.get("comment", "")
    category = body.get("category", "")
    item = body.get("item", "")
    date_val = body.get("date_val", "")   # decoded date dd-mm-yyyy
    acd1 = body.get("acd1", "")
    new_shift1 = body.get("new_shift1", "")

    try:
        approvedtime = str(datetime.now().strftime("%d-%m-%Y %H:%M:%S.%f")).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")
        old_path = path.join(db_location, month, "Tickets", tkt_resolution, sn_old)

        snsemi = str(sn_old).split(",")
        snsemi[12] = approvedtime
        snsemi[13] = user["citrix"]
        if comment_extra:
            snsemi[14] = snsemi[14] + "WF-" + comment_extra.replace("/", "").replace(",", "").replace("\n", "").replace("\t", "").replace("@", "").strip()
        snnew = ",".join(snsemi)

        new_path = path.join(db_location, month, "Tickets", "Done", snnew)
        move(old_path, new_path)

        # For Move/Update tickets write shift
        if item in ["Move Shift", "Move OFF", "Update Shift"] and category == "Schedule":
            try:
                convertdate = datetime.strptime(date_val, "%d-%m-%Y").date()
                dateserial = str((convertdate - datetime(1899, 12, 30).date()).days)
                filename1 = dateserial + "_" + acd1 + ".linux"
                shift_clean = new_shift1.replace("\n", "").replace("\t", "").strip()
                with open(file=path.join(db_location, convertdate.strftime("%b-%y"), "Updated_Roster", filename1), mode="w") as first:
                    first.write(shift_clean)
            except:
                pass

        return {"ok": True, "message": "Ticket approved"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/tickets/reject")
async def reject_ticket(request: Request, user=Depends(get_session)):
    if user["title"] not in ["Admin", "WF"]:
        raise HTTPException(status_code=403, detail="WF or Admin access required")

    body = await request.json()
    month = body.get("month")
    sn_old = body.get("sn")
    tkt_resolution = body.get("resolution")
    comment_extra = body.get("comment", "")

    try:
        # Check: Done schedule tickets can't be rejected
        snsemi_check = str(sn_old).split(",")
        category_code = snsemi_check[1] if len(snsemi_check) > 1 else ""
        if category_code in ["0", "1", "2", "3"] and tkt_resolution == "Done":
            raise HTTPException(status_code=400, detail="Scheduled Tickets can't be rejected here")

        approvedtime = str(datetime.now().strftime("%d-%m-%Y %H:%M:%S.%f")).replace(":", "#").replace("-", "@").replace(".", "_").replace(" ", "!")
        old_path = path.join(db_location, month, "Tickets", tkt_resolution, sn_old)

        snsemi = str(sn_old).split(",")
        snsemi[12] = approvedtime
        snsemi[13] = user["citrix"]
        if comment_extra:
            snsemi[14] = snsemi[14] + "WF-" + comment_extra.replace("/", "").replace(",", "").replace("\n", "").replace("\t", "").replace("@", "").strip()
        snnew = ",".join(snsemi)

        new_path = path.join(db_location, month, "Tickets", "Rejected", snnew)
        move(old_path, new_path)
        return {"ok": True, "message": "Ticket rejected"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# Chat endpoints
# ==========================================

@app.get("/api/chat")
def get_chat(user=Depends(get_session)):
    chat_file = path.join(db_location, "Chat.linux")
    if not check_exist(chat_file):
        with open(file=chat_file, mode="a", encoding="utf-8", errors="ignore") as f:
            pass
    try:
        with open(file=chat_file, mode="r", encoding="utf-8", errors="ignore") as chats:
            lines = chats.readlines()
        messages = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            is_bot = "AI_Linux_Bot" in line
            messages.append({"text": line, "is_bot": is_bot})
        return messages
    except:
        return []


@app.post("/api/chat")
async def send_chat(request: Request, user=Depends(get_session)):
    body = await request.json()
    msg = body.get("message", "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Message required")

    chat_file = path.join(db_location, "Chat.linux")
    if not check_exist(chat_file):
        with open(file=chat_file, mode="a", encoding="utf-8", errors="ignore") as f:
            pass

    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    log_entry = f"\n{user['fullname']} ({user['citrix']}-{user['title']} {timestamp}): {msg}"

    with open(file=chat_file, mode="a", encoding="utf-8", errors="ignore") as chats:
        chats.write(log_entry)
        chats.flush()

    return {"ok": True}


# ==========================================
# Leaves / HC endpoints
# ==========================================

@app.get("/api/leaves/hc-list")
def get_hc_list(status: str = "All", user=Depends(get_session)):
    """Download HC list: All, Active, Resign"""
    try:
        if status == "All":
            alllist = pl.read_csv(source=path.join(db_location, 'HC', 'Current', 'Active List.linux'),
                                  has_header=True, encoding='utf8-lossy', ignore_errors=True, low_memory=False, infer_schema=False
                                  ).extend(pl.read_csv(source=path.join(db_location, 'HC', 'Current', 'ATT List.linux'),
                                                        has_header=True, encoding='utf8-lossy', ignore_errors=True, low_memory=False, infer_schema=False))
        elif status == "Active":
            alllist = pl.read_csv(source=path.join(db_location, 'HC', 'Current', 'Active List.linux'),
                                  has_header=True, encoding='utf8-lossy', ignore_errors=True, low_memory=False, infer_schema=False)
        else:  # Resign
            alllist = pl.read_csv(source=path.join(db_location, 'HC', 'Current', 'ATT List.linux'),
                                  has_header=True, encoding='utf8-lossy', ignore_errors=True, low_memory=False, infer_schema=False)

        buf = io.BytesIO()
        alllist.write_csv(buf, include_header=True)
        buf.seek(0)
        return StreamingResponse(buf, media_type="text/csv",
                                 headers={"Content-Disposition": f"attachment; filename=HC_{status}_list.csv"})
    except Exception as e:
        raise HTTPException(status_code=404, detail="File not found")


@app.get("/api/leaves/report")
def get_leaves_report(month: str, report_type: str, user=Depends(get_session)):
    """Download a report file from DB/{month}/Reports/{report_type}.xlsx"""
    try:
        file_path = path.join(db_location, month, "Reports", f"{report_type}.xlsx")
        if not path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"File not found: {report_type}.xlsx for {month}")
        return FileResponse(
            path=file_path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"{report_type}.xlsx"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail="File not found")


# ==========================================
# Settings endpoints (Admin only)
# ==========================================

@app.post("/api/settings/freeze")
def freeze_app(user=Depends(get_session)):
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    try:
        with open(path.join(db_location, "freeze.linux"), mode="w") as file:
            pass
        return {"ok": True, "message": "Application frozen for non-Admin users"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/settings/freeze")
def unfreeze_app(user=Depends(get_session)):
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    try:
        remove(path.join(db_location, "freeze.linux"))
        return {"ok": True, "message": "Application resumed for all users"}
    except:
        return {"ok": True, "message": "Application was not frozen"}


@app.post("/api/settings/new-month")
async def create_new_month(request: Request, user=Depends(get_session)):
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    body = await request.json()
    month = body.get("month")
    if not month:
        raise HTTPException(status_code=400, detail="Month required")
    try:
        src = path.join(db_location, "Templates")
        desc = path.join(db_location, month)
        for root, dirs, files in walk(src):
            relative_path = path.relpath(root, src)
            destination_dir = path.join(desc, relative_path)
            makedirs(destination_dir, exist_ok=True)
            for file in files:
                src_file = path.join(root, file)
                dst_file = path.join(destination_dir, file)
                if not path.exists(dst_file):
                    copy2(src_file, dst_file)
        return {"ok": True, "message": "Month created successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/settings/backup")
async def backup_db(request: Request, user=Depends(get_session)):
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    body = await request.json()
    month = body.get("month")
    if not month:
        raise HTTPException(status_code=400, detail="Month required")
    try:
        src = path.join(db_location, month)
        des = path.join(db_location, "Backup", month + datetime.now().strftime("%d%m%Y-%H%M%S"))
        makedirs(des, exist_ok=True)
        for root, dirs, files in walk(src):
            relative_path = path.relpath(root, src)
            destination_dir = path.join(des, relative_path)
            makedirs(destination_dir, exist_ok=True)
            for file in files:
                copy2(path.join(root, file), path.join(destination_dir, file))
        return {"ok": True, "message": f"Backup of {month} completed"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/settings/upload-schedule")
async def upload_schedule(month: str, file: UploadFile = File(...), user=Depends(get_session)):
    """Upload schedule CSV, process columns (rename Helper Duplicate→Serial), optional HC merge, write RosterFull.linux and Original_Roster"""
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    try:
        content = await file.read()

        # Clean up old files first
        try:
            remove(path.join(db_location, month, "RosterFull.linux"))
        except:
            pass
        try:
            rmtree(path.join(db_location, month, "Original_Roster"), ignore_errors=True)
        except:
            pass
        makedirs(path.join(db_location, month, "Original_Roster"), exist_ok=True)

        # Read and clean the uploaded CSV (all as string, strip whitespace, replace special chars)
        schdata = pl.scan_csv(io.BytesIO(content), infer_schema_length=0, has_header=True,
                              ignore_errors=True, encoding='utf8-lossy',
                              missing_utf8_is_empty_string=True).with_columns(
            pl.all().cast(pl.Utf8).str.strip_chars()
              .str.replace_all('\u00A0', '-')
              .str.replace_all(r'\p{C}', '-')
        )

        # Select required columns and rename Helper Duplicate → Serial
        schclean = schdata.select([
            'Date', 'Premises', 'Segment', 'PT User', 'ACD ID', 'Name', 'G', 'Queue',
            'Language', 'Batch', 'Citrix UID', 'Date of Join', 'Certified Date',
            'Go Live Date', 'Team Leader', 'Supervisor', 'Manager', 'Shift', 'HC',
            'Staff ID', 'Operation Date', pl.col('Helper Duplicate').alias('Serial')
        ])

        # Optional HC merge — updates Date of Join, Staff ID, Citrix UID, Go Live Date, Operation Date
        hc_path = path.join(db_location, 'HC', 'full', 'HC-' + month + '.linux')
        try:
            if path.exists(hc_path):
                hc = pl.scan_csv(source=hc_path, ignore_errors=True, infer_schema_length=0,
                                 has_header=True, encoding='utf8-lossy', low_memory=False).select(
                    ['ACD ID', 'Joining Date', 'Staff ID', 'Citrix UID', 'Go live Date', 'OP Date']
                )
                schinital = schclean.join(other=hc, how='left', on='ACD ID')
                sch = schinital.with_columns(
                    pl.coalesce([pl.col('Joining Date'), pl.col('Date of Join')]).alias('Date of Join new'),
                    pl.col('Staff ID_right').alias('Staff ID'),
                    pl.coalesce([pl.col('Citrix UID_right'), pl.col('Citrix UID')]).alias('Citrix UID new'),
                    pl.coalesce([pl.col('Go live Date'), pl.col('Go Live Date')]).alias('Go Live Date new'),
                ).drop(['Citrix UID', 'Date of Join', 'Go Live Date', 'Staff ID_right',
                        'Joining Date', 'Citrix UID_right', 'Go live Date']
                ).rename({'Date of Join new': 'Date of Join', 'Citrix UID new': 'Citrix UID',
                          'Go Live Date new': 'Go Live Date', 'OP Date': 'Operation Date'}
                ).select(['Date', 'Premises', 'Segment', 'PT User', 'ACD ID', 'Name', 'G', 'Queue',
                          'Language', 'Batch', 'Citrix UID', 'Date of Join', 'Certified Date',
                          'Go Live Date', 'Operation Date', 'Team Leader', 'Supervisor', 'Manager',
                          'Shift', 'HC', 'Staff ID', 'Serial'])
            else:
                sch = schclean
        except:
            sch = schclean

        # Write RosterFull.linux
        roster_path = path.join(db_location, month, 'RosterFull.linux')
        makedirs(path.dirname(roster_path), exist_ok=True)
        try:
            sch.collect().write_csv(file=roster_path, include_header=True, null_value="-")
        except:
            schclean.collect().write_csv(file=roster_path, include_header=True, null_value="-")

        # Generate Original_Roster: filename = row[21] (Serial), content = full row as CSV line
        mainsch = pl.read_csv(source=roster_path, has_header=True, ignore_errors=True,
                              encoding='utf8-lossy', missing_utf8_is_empty_string=True,
                              infer_schema_length=0, try_parse_dates=False, low_memory=False)
        orig_dir = path.join(db_location, month, 'Original_Roster')
        for row in mainsch.rows():
            try:
                filename = row[21]
            except:
                filename = row[20]
            with open(path.join(orig_dir, str(filename) + '.linux'), 'w',
                      encoding='utf-8', errors='ignore') as f:
                f.write(','.join([str(item) for item in row]))
                f.flush()

        return {"ok": True, "message": f"Schedule for {month} uploaded successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/settings/update-hc")
async def update_hc(month: str, file: UploadFile = File(...), user=Depends(get_session)):
    """Upload HC xlsx file and process it"""
    if user["title"] not in ["Admin", "WF"]:
        raise HTTPException(status_code=403, detail="Admin or WF access required")
    try:
        content = await file.read()
        hc_buf = io.BytesIO(content)

        unaccepted = ["", "N/A", "NA", "null", "Null", "NULL", "#VALUE!", "#REF!", "#DIV/0!", "#NAME?", ",", "\n", "\t", "nan"]
        months = {"Feb": "02", "Mar": "03", "Apr": "04", "May": "05", "Jun": "06", "Jul": "07",
                  "Aug": "08", "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"}
        firstday = datetime(year=int('20' + month.split("-")[1]), month=int(months[month.split("-")[0]]), day=1)

        # Backup
        try:
            copy2(src=path.join(db_location, "HC", "info.linux"),
                  dst=path.join(db_location, "HC", "Backup", "info.linux" + datetime.now().strftime("%d%m%Y-%H%M%S")))
        except:
            pass

        # Save info file
        INFO = fastexcel.read_excel(hc_buf).load_sheet("Map", header_row=0, dtypes='string', dtype_coercion='coerce', whitespace_as_null=True).to_polars().lazy().with_columns(
            pl.all().str.strip_chars().replace(unaccepted, "-").str.replace_all(r'\p{C}', "-").str.replace_all('\u00A0', "-").fill_null("-"))
        INFO.collect().write_csv(file=path.join(db_location, "HC", "info.linux"), include_header=True, separator=",")

        return {"ok": True, "message": "HC updated successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/settings/users")
def get_users(user=Depends(get_session)):
    """Return usersettings.linux as JSON for in-browser editing (Admin only)"""
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    try:
        df = opendb(path.join(db_location, 'usersettings.linux')).collect()
        return {"columns": df.columns, "rows": df.rows()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/settings/users")
async def save_users(request: Request, user=Depends(get_session)):
    """Save edited users back to usersettings.linux (Admin only)"""
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")
    try:
        body = await request.json()
        columns = body.get("columns", [])
        rows = body.get("rows", [])
        if not columns:
            raise HTTPException(status_code=400, detail="No columns provided")
        lines = [",".join(str(c) for c in columns)]
        for row in rows:
            lines.append(",".join(str(v).replace(",", ";") for v in row))
        dest = path.join(db_location, 'usersettings.linux')
        with open(dest, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return {"ok": True, "message": f"Saved {len(rows)} users"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/settings/process-file")
def get_process_file(user=Depends(get_session)):
    """Download processticket.linux"""
    if user["title"] not in ["Admin", "WF"]:
        raise HTTPException(status_code=403, detail="Admin or WF access required")
    return FileResponse(path.join(db_location, "processticket.linux"), filename="processticket.linux")


@app.get("/api/settings/roster-settings")
def get_roster_settings(user=Depends(get_session)):
    """Get rostersettings.linux as JSON"""
    if user["title"] not in ["Admin", "WF"]:
        raise HTTPException(status_code=403, detail="Admin or WF required")
    try:
        lobs = opendb(location=path.join(db_location, 'rostersettings.linux')).collect()
        return lobs.to_dicts()
    except:
        return []


# ==========================================
# Attendance Analysis
# ==========================================
@app.post("/api/settings/run-attendance")
async def run_attendance_endpoint(request: Request, user=Depends(get_session)):
    """Generate Attendance Analysis Excel (Admin only) — mirrors run_attendance() from main.py"""
    if user["title"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    body = await request.json()
    date_str = body.get("date", "")
    try:
        current_date = datetime.strptime(date_str, "%d-%m-%Y")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date, expected dd-mm-yyyy")

    selected_date = current_date.date()
    prev_month_date = current_date.replace(day=1) - timedelta(days=1)

    tickets_path      = path.join(db_location, current_date.strftime("%b-%y"), "Tickets", "Done")
    roster_path       = path.join(db_location, current_date.strftime("%b-%y"), "RosterFull.linux")
    rosterupdate_path = path.join(db_location, current_date.strftime("%b-%y"), "Updated_Roster")

    request_map  = {"0": "Swap Shift", "1": "Move Shift", "2": "Move OFF",
                    "3": "Update Shift", "4": "LOE", "5": "Absent", "6": "Adherence"}
    request_map2 = {"0": "Schedule", "1": "Schedule", "2": "Schedule",
                    "3": "Schedule", "4": "Conformance", "5": "Justification", "6": "Adherence"}
    target_columns_indices = [2] + [12] + [18] + [19] + list(range(20, 54))
    allowed_requests2 = ["Justification", "Adherence", "Conformance"]

    # ── schrules.xlsx ─────────────────────────────────────────────────────────
    try:
        lobrules = (
            fastexcel.read_excel(path.join(db_location, "schrules.xlsx"))
            .load_sheet("LOB", dtype_coercion="coerce", dtypes="string", whitespace_as_null=True, header_row=0)
            .to_polars().lazy()
            .with_columns([
                pl.col("Accepted Extra time").str.extract(r"(\d{1,2}):\d{2}").cast(pl.Int64).fill_null(0).alias("ex_h"),
                pl.col("Start Shift window").str.extract(r"(\d{1,2}):\d{2}").cast(pl.Int64).fill_null(0).alias("start_win_h"),
                pl.col("Start Shift window").str.extract(r"\d{1,2}:(\d{2})").cast(pl.Int64).fill_null(0).alias("start_win_m"),
                pl.col("End Shift window").str.extract(r"(\d{1,2}):\d{2}").cast(pl.Int64).fill_null(0).alias("end_win_h"),
                pl.col("End Shift window").str.extract(r"\d{1,2}:(\d{2})").cast(pl.Int64).fill_null(0).alias("end_win_m"),
            ])
        )
        _date_coerce_exprs = [
            pl.col("Day").str.to_date("%d-%m-%Y", strict=False),
            pl.col("Day").str.to_date("%d/%m/%Y", strict=False),
            pl.col("Day").str.to_date("%d.%m.%Y", strict=False),
            pl.col("Day").str.to_date("%d-%m-%y", strict=False),
            pl.col("Day").str.to_date("%d/%m/%y", strict=False),
            pl.col("Day").str.to_date("%Y-%m-%d", strict=False),
            pl.col("Day").str.to_date("%Y/%m/%d", strict=False),
            pl.col("Day").str.to_date("%d-%b-%Y", strict=False),
            pl.col("Day").str.to_date("%d %b %Y", strict=False),
            pl.col("Day").str.to_date("%d-%b-%y", strict=False),
            pl.col("Day").str.to_date("%d %B %Y", strict=False),
            pl.col("Day").str.to_datetime("%Y-%m-%d %H:%M:%S", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%Y-%m-%d %H:%M", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%d-%m-%Y %H:%M:%S", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%d/%m/%Y %H:%M:%S", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%Y-%m-%dT%H:%M:%S", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%Y-%m-%dT%H:%M:%S.%f", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%d/%m/%Y %I:%M:%S %p", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%d-%m-%Y %I:%M %p", strict=False).dt.date(),
            pl.col("Day").str.to_datetime("%Y-%m-%d %I:%M:%S %p", strict=False).dt.date(),
            pl.col("Day").str.to_date("%m/%d/%Y", strict=False),
            pl.col("Day").str.to_date("%m-%d-%Y", strict=False),
            pl.col("Day").str.to_datetime("%m/%d/%Y %I:%M:%S %p", strict=False).dt.date(),
        ]
        logintimefullrules = (
            fastexcel.read_excel(path.join(db_location, "schrules.xlsx"))
            .load_sheet("LoginTarget", dtype_coercion="coerce", dtypes="string", whitespace_as_null=True, header_row=0)
            .to_polars().lazy()
            .with_columns([
                pl.coalesce(_date_coerce_exprs).alias("Day"),
                pl.col("Full Time Login").cast(pl.Int64, strict=False),
            ])
            .filter(pl.col("Day").is_not_null() & (pl.col("Day") <= selected_date))
        )
        egvsuaerules = (
            fastexcel.read_excel(path.join(db_location, "schrules.xlsx"))
            .load_sheet("Timevar", dtype_coercion="coerce", dtypes="string", whitespace_as_null=True, header_row=0)
            .to_polars().lazy()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading schrules.xlsx: {e}")

    # ── HC files ──────────────────────────────────────────────────────────────
    HC = None
    try:
        files_to_read = [
            f for f in [
                path.join(db_location, "HC", "full", f"HC-{current_date.strftime('%b-%y')}.linux"),
                path.join(db_location, "HC", "full", f"HC-{prev_month_date.strftime('%b-%y')}.linux"),
            ] if path.exists(f)
        ]
        if files_to_read:
            HC = (
                pl.scan_csv(files_to_read, has_header=True, infer_schema_length=0, ignore_errors=True, separator=",", encoding="utf8-lossy")
                .select(pl.nth(target_columns_indices))
                .unpivot(index=["ACD Login", "UAE", "Go live Date", "OP Date", "LWD", "Promoted Date"],
                         variable_name="Date", value_name="Headcount Status")
                .filter(pl.col("Headcount Status").is_not_null())
                .filter(pl.col("Headcount Status") != "-")
                .with_columns(pl.col("Date").str.to_date("%d-%b-%Y", strict=False))
                .with_columns(pl.col(["Go live Date", "OP Date", "LWD", "Promoted Date"]).str.to_date("%d-%b-%y", strict=False))
                .unique(subset=["Date", "ACD Login"], keep="first")
                .filter(pl.col("Date") <= selected_date)
            )
            if HC.head(1).collect().is_empty():
                HC = None
    except Exception:
        HC = None

    # ── Tickets (Done) ────────────────────────────────────────────────────────
    df_tickets = None
    try:
        if path.exists(tickets_path):
            ticket_names = [f.name for f in scandir(tickets_path) if f.is_file() and "," in f.name]
            if ticket_names:
                df_tickets = (
                    pl.DataFrame({"raw": ticket_names}, infer_schema_length=0, strict=False).lazy()
                    .with_columns(pl.col("raw").str.split(",").alias("parts"))
                    .select(
                        pl.col("parts").list.get(0).alias("Date of case"),
                        pl.col("parts").list.get(1).alias("Main Request"),
                        pl.col("parts").list.get(2).alias("Sub Request"),
                        pl.col("parts").list.get(4).alias("Request Date Time"),
                        pl.col("parts").list.get(6).alias("Login ID"),
                        pl.col("parts").list.get(8).alias("New Update"),
                    )
                    .with_columns(
                        pl.col("Date of case").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True),
                        pl.col("Request Date Time").str.replace_all("@", "-", literal=True).str.replace_all("!", " ", literal=True).str.replace_all("#", ":", literal=True).str.replace_all("_", ".", literal=True).str.strptime(pl.Datetime, "%d-%m-%Y %H:%M:%S.%f", strict=False),
                        pl.col("Main Request").replace(request_map2),
                        pl.col("Sub Request").replace(request_map),
                    )
                    .filter(pl.col("Main Request").is_in(allowed_requests2))
                    .with_columns(
                        pl.col("New Update").str.replace_all("#", ":", literal=True).str.replace_all("!", " ", literal=True).str.strip_chars().str.replace_all("Half Annual", "4:30", literal=True).str.replace_all("Halfday", "4:30", literal=True)
                    )
                    .with_columns(pl.col("Date of case").str.strptime(pl.Date, "%d-%m-%Y", strict=False))
                    .sort("Request Date Time", descending=True)
                    .unique(subset=["Login ID", "Date of case", "Sub Request"], keep="first", maintain_order=True)
                    .drop("Request Date Time", strict=False)
                )
                if df_tickets.head(1).collect().is_empty():
                    df_tickets = None
    except Exception:
        df_tickets = None

    # ── Planned Roster ────────────────────────────────────────────────────────
    if not path.exists(roster_path):
        raise HTTPException(status_code=404, detail=f"RosterFull.linux not found for {current_date.strftime('%b-%y')}")
    try:
        plannedroster = (
            pl.scan_csv(roster_path, has_header=True, infer_schema_length=0, ignore_errors=True, separator=",", encoding="utf8-lossy")
            .rename({"Shift": "Planned Shift"})
            .with_columns(pl.col("Date").str.to_date("%d/%m/%Y", strict=False))
            .filter(pl.col("Date") <= selected_date)
        )
        if plannedroster.head(1).collect().is_empty():
            raise HTTPException(status_code=404, detail="No roster data up to selected date")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading roster: {e}")

    # ── Updated Roster ────────────────────────────────────────────────────────
    updated_roster = None
    try:
        updates_pattern = path.join(rosterupdate_path, "*.linux")
        updated_roster = (
            pl.scan_csv(updates_pattern, has_header=False, new_columns=["New_Shift"],
                        include_file_paths="filepath", infer_schema_length=0, ignore_errors=True,
                        separator=",", encoding="utf8-lossy")
            .with_columns(pl.col("filepath").str.extract(r"(\d+_\d+)", 1).alias("Serial"))
            .select(["Serial", "New_Shift"])
        )
        if updated_roster.head(1).collect().is_empty():
            updated_roster = None
    except Exception:
        updated_roster = None

    if updated_roster is not None:
        final_roster = (
            plannedroster.join(updated_roster, on="Serial", how="left")
            .with_columns(pl.coalesce([pl.col("New_Shift"), pl.col("Planned Shift")]).alias("Shift"))
            .drop(["New_Shift"])
        )
    else:
        final_roster = plannedroster.with_columns(pl.col("Planned Shift").alias("Shift"))

    # ── Join HC ───────────────────────────────────────────────────────────────
    try:
        if HC is not None:
            roster_with_hc = (
                final_roster.join(HC, left_on=["Date", "ACD ID"], right_on=["Date", "ACD Login"], how="left", allow_parallel=True)
                .drop(["Serial", "Staff ID", "HC", "Operation Date", "Go Live Date"])
                .rename({"Go live Date": "Go Live Date", "UAE": "Staff ID", "OP Date": "Operation Date"})
            )
        else:
            roster_with_hc = (
                final_roster.drop(["Serial"])
                .rename({"HC": "Headcount Status"})
                .with_columns(pl.lit("-").alias("LWD"), pl.lit("-").alias("Promoted Date"))
            )
    except Exception:
        roster_with_hc = (
            final_roster.drop(["Serial"])
            .rename({"HC": "Headcount Status"})
            .with_columns(pl.lit("-").alias("LWD"), pl.lit("-").alias("Promoted Date"))
        )

    # ── Join Tickets ──────────────────────────────────────────────────────────
    empty_cols = [
        "Approved Absent", "Approved LOE", "Approved Tardy", "Approved Logout",
        "Approved Aux SPV", "Approved Aux Coaching", "Approved Aux Meeting",
        "Approved Aux Techincal", "Approved Aux Training", "Approved Aux Briefing",
        "Approved Aux Transcation", "Approved Aux Clerical",
    ]
    try:
        if df_tickets is not None:
            roster_with_tickets = roster_with_hc
            ticket_types = {
                "Absent": "Approved Absent", "LOE": "Approved LOE", "Tardy": "Approved Tardy",
                "Logout": "Approved Logout", "Aux SPV": "Approved Aux SPV",
                "Aux Coaching": "Approved Aux Coaching", "Aux Meeting": "Approved Aux Meeting",
                "Aux Techincal": "Approved Aux Techincal", "Aux Training": "Approved Aux Training",
                "Aux Briefing": "Approved Aux Briefing", "Aux Transcation": "Approved Aux Transcation",
                "Aux Clerical": "Approved Aux Clerical",
            }
            for sub_req, new_col_name in ticket_types.items():
                tkt_subset = df_tickets.filter(pl.col("Sub Request") == sub_req).select([
                    "Date of case", "Login ID", pl.col("New Update").alias(new_col_name)
                ])
                roster_with_tickets = roster_with_tickets.join(
                    tkt_subset, left_on=["Date", "ACD ID"], right_on=["Date of case", "Login ID"], how="left"
                )
            time_cols = [
                "Approved LOE", "Approved Tardy", "Approved Logout",
                "Approved Aux SPV", "Approved Aux Coaching", "Approved Aux Meeting",
                "Approved Aux Techincal", "Approved Aux Training", "Approved Aux Briefing",
                "Approved Aux Transcation", "Approved Aux Clerical",
            ]
            roster_with_tickets = roster_with_tickets.with_columns([
                (pl.col(col).str.split(":").list.get(0).cast(pl.Int64, strict=False) * 3600 +
                 pl.col(col).str.split(":").list.get(1).cast(pl.Int64, strict=False) * 60).cast(pl.Utf8).alias(col)
                for col in time_cols
            ]).with_columns(pl.lit(None).alias("Approved Aux Break"))
        else:
            roster_with_tickets = roster_with_hc.with_columns([pl.lit(None).cast(pl.Utf8).alias(col) for col in empty_cols])
    except Exception:
        roster_with_tickets = roster_with_hc.with_columns([pl.lit(None).cast(pl.Utf8).alias(col) for col in empty_cols])

    # ── Shift timing calculations ─────────────────────────────────────────────
    try:
        timevar_clean = egvsuaerules.select([
            pl.col("MLinuxvsuae").cast(pl.Utf8).str.split(" ").list.last()
            .str.split(":").list.first().cast(pl.Int64, strict=False).fill_null(0).alias("uae_diff_hours")
        ]).head(1)

        roster_with_shifts = roster_with_tickets.join(timevar_clean, how="cross")
        roster_with_shifts = roster_with_shifts.join(
            logintimefullrules.select(["Day", "Full Time Login"]), left_on="Date", right_on="Day", how="left"
        )
        roster_with_shifts = roster_with_shifts.join(lobrules, left_on="Queue", right_on="LOB", how="left")

        roster_with_shifts = roster_with_shifts.with_columns(
            pl.col("Shift").cast(pl.Utf8).str.strip_chars().str.contains(r"^\d{1,2}:\d{2}$").alias("is_real_shift"),
            pl.col("Shift").cast(pl.Utf8).str.extract(r"(\d{1,2}):\d{2}", 1).cast(pl.Int64, strict=False).fill_null(0).alias("shift_h"),
            pl.col("Shift").cast(pl.Utf8).str.extract(r"\d{1,2}:(\d{2})", 1).cast(pl.Int64, strict=False).fill_null(0).alias("shift_m"),
        ).with_columns(
            pl.when(pl.col("is_real_shift"))
            .then(pl.col("Date").cast(pl.Datetime) + pl.duration(hours=pl.col("shift_h"), minutes=pl.col("shift_m")) + pl.duration(hours=pl.col("uae_diff_hours")))
            .otherwise(pl.col("Date").cast(pl.Datetime)).alias("start_shift_time")
        ).with_columns(
            pl.when(pl.col("is_real_shift"))
            .then(pl.col("start_shift_time") + pl.duration(seconds=pl.col("Full Time Login").fill_null(0)))
            .otherwise(pl.col("start_shift_time") + pl.duration(hours=24))
            .alias("end_shift_time"),
            (pl.col("Date").cast(pl.Datetime) + pl.duration(hours=pl.col("start_win_h"), minutes=pl.col("start_win_m"))).alias("lob_start_dt"),
            (pl.col("Date").cast(pl.Datetime) + pl.duration(hours=pl.col("end_win_h"), minutes=pl.col("end_win_m"))).alias("lob_end_dt"),
        ).with_columns(
            (pl.col("start_shift_time") - pl.duration(hours=pl.col("ex_h"))).alias("raw_accept_start"),
            (pl.col("end_shift_time") + pl.duration(hours=pl.col("ex_h"))).alias("raw_accept_end"),
        ).with_columns(
            pl.when(~pl.col("is_real_shift")).then(pl.col("start_shift_time"))
            .when(pl.col("Working hours") == "continues").then(pl.col("raw_accept_start"))
            .otherwise(pl.max_horizontal("raw_accept_start", "lob_start_dt")).alias("accept start shift"),
            pl.when(~pl.col("is_real_shift")).then(pl.col("end_shift_time"))
            .when(pl.col("Working hours") == "continues").then(pl.col("raw_accept_end"))
            .otherwise(pl.min_horizontal("raw_accept_end", "lob_end_dt")).alias("accept end shift"),
        ).with_columns(
            pl.col("start_shift_time").dt.to_string("%d-%m-%Y %H:%M"),
            pl.col("end_shift_time").dt.to_string("%d-%m-%Y %H:%M"),
            pl.col("accept start shift").dt.replace_time_zone(None),
            pl.col("accept end shift").dt.replace_time_zone(None),
            pl.col("Date"),
            pl.when(pl.col("is_real_shift")).then(pl.lit("3600")).otherwise(pl.lit("0")).alias("Approved Aux Break"),
            (pl.col("Full Time Login") / 2).cast(pl.Int64).alias("Login Time Target"),
        ).drop([
            "uae_diff_hours", "Full Time Login", "shift_h", "shift_m",
            "ex_h", "start_win_h", "start_win_m", "end_win_h", "end_win_m",
            "lob_start_dt", "lob_end_dt", "raw_accept_start", "raw_accept_end",
            "Start Shift window", "End Shift window", "Accepted Extra time",
        ]).with_columns(pl.col("is_real_shift").cast(pl.Int8)).rename({"is_real_shift": "#Shift"}).with_columns((1 - pl.col("#Shift")).alias("# Non Shift"))

        roster_with_shifts = roster_with_shifts.with_columns(
            pl.when(pl.col("Supervisor").cast(pl.Utf8).fill_null("").str.to_lowercase().str.starts_with("cer")).then(pl.lit("Certification"))
            .when(pl.col("Supervisor").cast(pl.Utf8).fill_null("").str.to_lowercase().str.starts_with("evo")).then(pl.lit("Evolve"))
            .otherwise(pl.lit("Operation")).alias("Stage")
        ).with_columns(
            pl.when(pl.col("Headcount Status").cast(pl.Utf8).fill_null("").str.to_lowercase().str.ends_with("_op")).then(pl.lit("Operation"))
            .when(pl.col("Headcount Status").cast(pl.Utf8).fill_null("").str.to_lowercase().str.ends_with("_evo")).then(pl.lit("Evolve"))
            .otherwise(pl.col("Stage")).alias("Stage WF HC")
        )
        roster_with_shifts = roster_with_shifts.with_columns(
            pl.when(pl.col("Headcount Status").cast(pl.Utf8).fill_null("").str.to_lowercase().str.strip_chars().is_in(["", "-", "nan", "none", "null"]))
            .then(pl.lit("Not Found"))
            .otherwise(pl.col("Headcount Status").cast(pl.Utf8).str.split("_").list.first())
            .alias("Agent Status")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error computing shift timings: {e}")

    # ── CMS interval data ─────────────────────────────────────────────────────
    _date_coerce_cms = [
        pl.col("Date").str.to_date("%d-%m-%Y", strict=False),
        pl.col("Date").str.to_date("%d/%m/%Y", strict=False),
        pl.col("Date").str.to_date("%d.%m.%Y", strict=False),
        pl.col("Date").str.to_date("%d-%m-%y", strict=False),
        pl.col("Date").str.to_date("%d/%m/%y", strict=False),
        pl.col("Date").str.to_date("%Y-%m-%d", strict=False),
        pl.col("Date").str.to_date("%Y/%m/%d", strict=False),
        pl.col("Date").str.to_date("%d-%b-%Y", strict=False),
        pl.col("Date").str.to_date("%d %b %Y", strict=False),
        pl.col("Date").str.to_date("%d-%b-%y", strict=False),
        pl.col("Date").str.to_date("%d %B %Y", strict=False),
        pl.col("Date").str.to_datetime("%Y-%m-%d %H:%M:%S", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%Y-%m-%d %H:%M", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%d-%m-%Y %H:%M:%S", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%d/%m/%Y %H:%M:%S", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%Y-%m-%dT%H:%M:%S", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%Y-%m-%dT%H:%M:%S.%f", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%d/%m/%Y %I:%M:%S %p", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%d-%m-%Y %I:%M %p", strict=False).dt.date(),
        pl.col("Date").str.to_datetime("%Y-%m-%d %I:%M:%S %p", strict=False).dt.date(),
        pl.col("Date").str.to_date("%m/%d/%Y", strict=False),
        pl.col("Date").str.to_date("%m-%d-%Y", strict=False),
        pl.col("Date").str.to_datetime("%m/%d/%Y %I:%M:%S %p", strict=False).dt.date(),
    ]
    try:
        system_files_path = path.join(db_location, current_date.strftime("%b-%y"), "CMS")
        sys_dfs = []
        if path.exists(system_files_path):
            sys_files = [f.path for f in scandir(system_files_path)
                         if f.is_file() and f.name.startswith("stafftime_") and f.name.endswith(".txt")]
            for f in sys_files:
                try:
                    with open(f, "r", encoding="utf8", errors="ignore") as file:
                        lines = file.readlines()
                    header_idx = next((i for i, l in enumerate(lines) if l.lower().startswith("date,")), -1)
                    if header_idx == -1:
                        continue
                    seen, new_headers = set(), []
                    for h in lines[header_idx].strip().split(","):
                        h_clean = h.strip().replace('"', '')
                        new_headers.append(f"{h_clean}_dup" if h_clean in seen else h_clean)
                        seen.add(h_clean)
                    lines[header_idx] = ",".join(new_headers) + "\n"
                    sys_dfs.append(pl.read_csv(io.StringIO("".join(lines[header_idx:])), ignore_errors=True).lazy())
                except Exception:
                    pass

        if sys_dfs:
            sys_data = pl.concat(sys_dfs, how="diagonal_relaxed")
            sys_clean = (
                sys_data
                .filter((pl.col("Login ID").cast(pl.Utf8).str.to_lowercase() != "totals") & pl.col("Login ID").is_not_null())
                .with_columns(
                    pl.all().exclude(["Date", "Login ID", "Time", "Login ID_dup"])
                    .cast(pl.Utf8).str.strip_chars().str.replace_all(",", "")
                    .cast(pl.Float64, strict=False).fill_null(0)
                )
                .with_columns((pl.col("AHT") * pl.col("ACD Calls")).alias("Total Handle Time"))
                .drop(["AHT", "Login ID_dup", "Occupancy", "Utilization"], strict=False)
                .with_columns([pl.coalesce(_date_coerce_cms).dt.date().alias("Date")])
                .unique(subset=["Date", "Login ID", "Time"], keep="first", maintain_order=True)
                .rename({
                    "Staffed Time": "Day Staff Time", "ACD Calls": "#Ans Calls",
                    "Scheduled Break": "Actual Aux Break", "Meeting": "Actual Aux Meeting",
                    "Coach_Councel": "Actual Aux Coaching", "Training_Refreshers": "Actual Aux Training",
                    "Briefing": "Actual Aux Briefing", "Clerical": "Actual Aux Clerical",
                    "Email_Cstm.Cmplt": "Actual Aux Techincal", "Transition time": "Actual Aux Transcation",
                    "Supervisors": "Actual Aux SPV", "Total Handle Time": "THT",
                    "Outbound Calls": "#Outbound Calls", "AUXOUTTIME": "Actual Aux OB",
                    "Avail Time": "Actual Avail Time",
                })
            )
            sys_agg_daily = (
                sys_clean.drop(["Time"]).group_by(["Date", "Login ID"]).sum()
                .with_columns(pl.all().exclude(["Date", "Login ID"]).cast(pl.Int64, strict=False).cast(pl.Utf8))
            )
            roster_with_shifts = roster_with_shifts.join(
                sys_agg_daily, left_on=["Date", "ACD ID"], right_on=["Date", "Login ID"], how="left"
            )

            sys_agg_interval = (
                sys_clean.drop([
                    "Actual Avail Time", "#Ans Calls", "Actual Aux Break", "Actual Aux Meeting",
                    "Actual Aux Coaching", "Actual Aux Training", "Actual Aux Briefing",
                    "Actual Aux Clerical", "Actual Aux Techincal", "#Outbound Calls",
                    "Actual Aux OB", "Actual Aux Transcation", "Actual Aux SPV", "THT",
                ])
                .with_columns([
                    pl.coalesce([
                        pl.col("Time").cast(pl.Utf8).str.strip_chars().str.to_uppercase().str.to_time(fmt, strict=False)
                        for fmt in ["%I:%M %p", "%I:%M:%S %p", "%H:%M", "%H:%M:%S", "%I:%M%p", "%I:%M:%S%p"]
                    ]).alias("Time")
                ])
                .with_columns([pl.col("Date").dt.combine(pl.col("Time")).dt.replace_time_zone(None).alias("Date_Time")])
                .drop(["Date", "Time"])
                .with_columns(pl.all().exclude(["Login ID", "Date_Time"]).cast(pl.Int64, strict=False))
            )

            interval_filtered = (
                roster_with_shifts.join(sys_agg_interval, left_on="ACD ID", right_on="Login ID", how="inner")
                .filter((pl.col("Date_Time") >= pl.col("accept start shift")) & (pl.col("Date_Time") <= pl.col("accept end shift")))
            )
            stafftime = (
                interval_filtered.select(["Date", "ACD ID", "Day Staff Time_right"])
                .group_by(["Date", "ACD ID"]).sum()
                .rename({"Day Staff Time_right": "Staff Time"})
            )
            roster_with_shifts = (
                roster_with_shifts.join(stafftime, on=["Date", "ACD ID"], how="left")
                .drop(["accept start shift", "accept end shift", "start_shift_time", "end_shift_time"])
                .fill_nan(0).fill_null(0)
            )
            roster_with_shifts = roster_with_shifts.with_columns(
                pl.when(pl.col("Staff Time").cast(pl.Int64) >= pl.col("Login Time Target").cast(pl.Int64)).then(pl.lit("Available"))
                .when(pl.col("#Shift") == 1).then(pl.lit("No Show"))
                .otherwise(pl.col("Shift")).alias("Validation")
            )
            ooh_pattern = r"(?i)annual|annual exception|casual|comp|sick|p\.sick"
            roster_with_shifts = roster_with_shifts.with_columns(
                pl.when(pl.col("Agent Status") == "Resign").then(pl.lit("Resign"))
                .when(pl.col("Validation") == "Available").then(pl.lit("Available"))
                .when(pl.col("Validation") == "No Show")
                .then(pl.when(pl.col("Approved Absent").fill_null("No Show").str.contains(ooh_pattern)).then(pl.lit("OOHC")).otherwise(pl.col("Approved Absent").fill_null("No Show")))
                .otherwise(pl.col("Shift")).alias("Final Status")
            )
            roster_with_shifts = roster_with_shifts.with_columns(
                pl.col([
                    "Approved LOE", "Approved Tardy", "Approved Logout", "Approved Aux SPV",
                    "Approved Aux Coaching", "Approved Aux Meeting", "Approved Aux Techincal",
                    "Approved Aux Training", "Approved Aux Briefing", "Approved Aux Transcation",
                    "Approved Aux Clerical", "Approved Aux Break", "Actual Avail Time",
                    "Day Staff Time", "#Ans Calls", "Actual Aux Break", "Actual Aux Meeting",
                    "Actual Aux Coaching", "Actual Aux Training", "Actual Aux Briefing",
                    "Actual Aux Clerical", "Actual Aux Techincal", "#Outbound Calls",
                    "Actual Aux OB", "Actual Aux Transcation", "Actual Aux SPV", "THT",
                    "Staff Time", "Login Time Target", "ACD ID",
                ]).cast(pl.Utf8).str.strip_chars().cast(pl.Float64, strict=False).fill_nan(0).fill_null(0).cast(pl.Int64)
            )
            roster_with_shifts = roster_with_shifts.with_columns([
                pl.lit("Soon").alias("Actual Tardy"),
                pl.lit("Soon").alias("Total Lost"),
                pl.lit("Soon").alias("Adherence%"),
                pl.lit("Soon").alias("OCC%"),
                pl.lit("Soon").alias("UTI%"),
            ])
    except Exception:
        pass

    # ── Write Excel and return as download ────────────────────────────────────
    try:
        reports_path = path.join(db_location, current_date.strftime("%b-%y"), "Reports")
        makedirs(reports_path, exist_ok=True)
        output_path = path.join(reports_path, "Attendance Analysis.xlsx")
        roster_with_shifts.collect().write_excel(
            workbook=output_path,
            worksheet="Daily Attendance",
            autofit=True,
            table_style="Table Style black 10",
            header_format={"bold": True, "font_color": "white", "bg_color": "#000000", "align": "center", "valign": "vcenter"},
            dtype_formats={pl.Int64: "General", pl.Float64: "General", pl.Int32: "General", pl.Date: "dd/mm/yyyy"},
            conditional_formats={
                "Final Status": [
                    {"type": "cell", "criteria": "==", "value": '"Available"', "format": {"bg_color": "#C6EFCE", "font_color": "#006100"}},
                    {"type": "cell", "criteria": "==", "value": '"No Show"',   "format": {"bg_color": "#FFC7CE", "font_color": "#9C0006"}},
                    {"type": "cell", "criteria": "==", "value": '"RESIGN"',    "format": {"bg_color": "#D9D9D9", "font_color": "#595959"}},
                    {"type": "cell", "criteria": "==", "value": '"OOH"',       "format": {"bg_color": "#FFEB9C", "font_color": "#9C5700"}},
                ]
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error writing Excel: {e}")

    return FileResponse(
        output_path,
        filename=f"Attendance Analysis {current_date.strftime('%d-%m-%Y')}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def openbrowsers():
    from time import sleep
    from webbrowser import open
    sleep(3)
    open("http://localhost:8000/")


# ==========================================
# Run
# ==========================================
if __name__ == "__main__":
    # When compiled with -w (no console), stdout/stderr are None.
    # Uvicorn's log formatter calls .isatty() and crashes — redirect to devnull.
    import os as _os
    if sys.stdout is None:
        sys.stdout = open(_os.devnull, 'w')
    if sys.stderr is None:
        sys.stderr = open(_os.devnull, 'w')

    kill_port(8000)
    Thread(target=openbrowsers, daemon=True).start()
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
    
