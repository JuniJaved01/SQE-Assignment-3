"""Executes all black-box test cases (Task 1 design, Task 3 execution) and writes docs/results.json."""  # description
import json, os, sys, tempfile  # standard libraries
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))  # make app.py importable
import app as tt  # the application under test

RESULTS = []  # every executed test case is stored here
GOOD_PW = "Passw0rdX"  # a valid password used by many cases


def fresh_client():  # new empty database + new client for every test case
    tt.DB_PATH = tempfile.mktemp(suffix=".db")  # unique database file
    tt.init_db()  # create tables
    return tt.app.test_client()  # Flask test client (acts like a browser)


def reg(c, u, p=GOOD_PW, e="user@mail.com"):  # helper: register through the API
    return c.post("/api/register", json={"username": u, "password": p, "email": e})  # send request


def login(c, u, p):  # helper: login through the API
    return c.post("/api/login", json={"username": u, "password": p})  # send request


def record(tid, technique, feature, data, expected, actual, ok):  # store one result
    RESULTS.append(dict(id=tid, technique=technique, feature=feature, data=data,
                        expected=expected, actual=actual, status="Pass" if ok else "Fail"))  # save dict


def check_status(tid, tech, feat, data, expected_code, resp):  # compare HTTP status only
    record(tid, tech, feat, data, f"HTTP {expected_code}", f"HTTP {resp.status_code}", resp.status_code == expected_code)  # save


# ---------------- S1 Registration: Equivalence Partitioning + Boundary Value Analysis ----------------
c = fresh_client()  # TC01
check_status("TC01", "EP", "Registration", "user=alice01, pw=Passw0rdX, email=a@b.com (valid partition)", 201,
             reg(c, "alice01", GOOD_PW, "a@b.com"))
c = fresh_client()  # TC02
check_status("TC02", "EP", "Registration", "user=ali@ce! (invalid chars partition)", 400, reg(c, "ali@ce!"))
for tid, name, code, label in [("TC03", "abc", 400, "length 3 (min-1)"), ("TC04", "abcd", 201, "length 4 (min)"),
                               ("TC05", "abcdefghijkl", 201, "length 12 (max)"),
                               ("TC06", "abcdefghijklm", 400, "length 13 (max+1)")]:  # username BVA
    c = fresh_client()  # clean database
    check_status(tid, "BVA", "Registration", f"username {label}: {name}", code, reg(c, name))  # run
for tid, pw, code, label in [("TC07", "Passw0r", 400, "length 7 (min-1)"), ("TC08", "Passw0rd", 201, "length 8 (min)"),
                             ("TC09", "Passw0rdPassw0rd", 201, "length 16 (max)"),
                             ("TC10", "Passw0rdPassw0rdX", 400, "length 17 (max+1)")]:  # password BVA
    c = fresh_client()  # clean database
    check_status(tid, "BVA", "Registration", f"password {label}: {pw}", code, reg(c, "bob12345", pw))  # run

# ---------------- S2 Login: Decision Table ----------------
c = fresh_client(); reg(c, "alice01")  # TC11 rule R1: exists + correct + not locked
check_status("TC11", "Decision Table", "Login", "R1: user exists, password correct, not locked", 200, login(c, "alice01", GOOD_PW))
c = fresh_client(); reg(c, "alice01")  # TC12 rule R2
check_status("TC12", "Decision Table", "Login", "R2: user exists, password wrong, not locked", 401, login(c, "alice01", "Wrong123X"))
c = fresh_client()  # TC13 rule R3
check_status("TC13", "Decision Table", "Login", "R3: user does not exist", 401, login(c, "ghost99", GOOD_PW))
c = fresh_client(); reg(c, "alice01")  # TC14 rule R4: locked account, correct password
for _ in range(3):  # lock the account first
    login(c, "alice01", "Wrong123X")  # wrong password
check_status("TC14", "Decision Table", "Login", "R4: account locked, correct password supplied", 423, login(c, "alice01", GOOD_PW))

# ---------------- S3 Account lockout + S4 task status: State Transition ----------------
c = fresh_client(); reg(c, "alice01")  # TC15 Active -> Locked after 3 wrong passwords
codes = [login(c, "alice01", "Wrong123X").status_code for _ in range(3)]  # three wrong attempts
codes.append(login(c, "alice01", GOOD_PW).status_code)  # 4th attempt with the right password
record("TC15", "State Transition", "Account lockout", "3 wrong passwords then correct password",
       "401,401,401,423", ",".join(map(str, codes)), codes == [401, 401, 401, 423])  # save
c = fresh_client(); reg(c, "alice01")  # TC16 failure counter resets after success
codes = [login(c, "alice01", "Wrong123X").status_code, login(c, "alice01", "Wrong123X").status_code,
         login(c, "alice01", GOOD_PW).status_code, login(c, "alice01", "Wrong123X").status_code,
         login(c, "alice01", GOOD_PW).status_code]  # wrong, wrong, right, wrong, right
record("TC16", "State Transition", "Account lockout", "wrong,wrong,correct,wrong,correct",
       "401,401,200,401,200", ",".join(map(str, codes)), codes == [401, 401, 200, 401, 200])  # save


def logged_in_task():  # helper: client logged in with one task
    c2 = fresh_client(); reg(c2, "alice01"); login(c2, "alice01", GOOD_PW)  # register + login
    tid = c2.post("/api/tasks", json={"title": "Study SQE", "priority": "high"}).get_json()["id"]  # create task
    return c2, tid  # client and task id


c, tid = logged_in_task()  # TC17 invalid transition todo -> done
check_status("TC17", "State Transition", "Task status", "PUT status todo -> done", 409, c.put(f"/api/tasks/{tid}", json={"status": "done"}))
c, tid = logged_in_task()  # TC18 valid path then illegal move out of the final state
codes = [c.put(f"/api/tasks/{tid}", json={"status": "inprogress"}).status_code,
         c.put(f"/api/tasks/{tid}", json={"status": "done"}).status_code,
         c.put(f"/api/tasks/{tid}", json={"status": "todo"}).status_code]  # todo->inprogress->done->todo
record("TC18", "State Transition", "Task status", "todo->inprogress, inprogress->done, done->todo",
       "200,200,409", ",".join(map(str, codes)), codes == [200, 200, 409])  # save

# ---------------- S5 Scenario-based ----------------
c = fresh_client()  # TC19 end-to-end user journey
steps = [reg(c, "alice01").status_code, login(c, "alice01", GOOD_PW).status_code]  # register, login
t = c.post("/api/tasks", json={"title": "Write report", "priority": "medium"})  # create
steps.append(t.status_code); tid = t.get_json()["id"]  # remember id
steps.append(c.put(f"/api/tasks/{tid}", json={"status": "inprogress"}).status_code)  # start
steps.append(c.put(f"/api/tasks/{tid}", json={"status": "done"}).status_code)  # finish
steps.append(c.delete(f"/api/tasks/{tid}").status_code)  # delete
final = c.get("/api/tasks").get_json()  # list should be empty now
record("TC19", "Scenario", "End-to-end journey", "register > login > create > start > done > delete > list",
       "201,200,201,200,200,200 and empty list", ",".join(map(str, steps)) + f" and list length {len(final)}",
       steps == [201, 200, 201, 200, 200, 200] and final == [])  # save
c = fresh_client(); reg(c, "alice01"); login(c, "alice01", GOOD_PW)  # TC20 two users must not see each other's tasks
tid = c.post("/api/tasks", json={"title": "Private", "priority": "low"}).get_json()["id"]  # Alice task
c2 = tt.app.test_client(); reg(c2, "bobby01"); login(c2, "bobby01", GOOD_PW)  # second browser = Bob
check_status("TC20", "Scenario", "Data isolation", "Bob GETs Alice's task id", 404, c2.get(f"/api/tasks/{tid}"))

# ---------------- S6 Error guessing ----------------
c, _ = logged_in_task()  # TC21 whitespace-only title
check_status("TC21", "Error Guessing", "Task creation", "title = 5 spaces", 400, c.post("/api/tasks", json={"title": "     ", "priority": "low"}))
c = fresh_client(); reg(c, "alice01")  # TC22 SQL injection in login
check_status("TC22", "Error Guessing", "Login", "username = ' OR '1'='1, password = x", 401, login(c, "' OR '1'='1", "x"))
c, _ = logged_in_task()  # TC23 XSS stored in title must be escaped in HTML
c.post("/tasks", data={"title": "<script>alert(1)</script>", "priority": "low"})  # add through the HTML form
html = c.get("/tasks").get_data(as_text=True)  # read the page
record("TC23", "Error Guessing", "Task page", "title = <script>alert(1)</script>",
       "Script tag shown as text (escaped)", "escaped" if "&lt;script&gt;" in html and "<script>alert" not in html else "NOT escaped",
       "&lt;script&gt;" in html and "<script>alert" not in html)  # save
c = fresh_client(); reg(c, "alice01")  # TC24 duplicate user differing only by case
check_status("TC24", "Error Guessing", "Registration", "register Alice01 after alice01 exists", 409, reg(c, "Alice01"))
c, _ = logged_in_task()  # TC25 wrong data type in JSON
try:  # the app may crash
    r = c.post("/api/tasks", json={"title": 12345, "priority": "low"})  # title is a number
    check_status("TC25", "Error Guessing", "Task creation", 'JSON {"title": 12345}', 400, r)  # compare
except Exception as e:  # unhandled exception in test mode
    record("TC25", "Error Guessing", "Task creation", 'JSON {"title": 12345}', "HTTP 400", f"HTTP 500 ({type(e).__name__})", False)  # save
c = fresh_client()  # TC26 superscript character counted as digit
check_status("TC26", "Error Guessing", "Registration", "password = Passwor² (no real digit, superscript two)", 400,
             reg(c, "carol123", "Passwor²"))

os.makedirs(os.path.join(os.path.dirname(__file__), "..", "docs"), exist_ok=True)  # make docs folder
with open(os.path.join(os.path.dirname(__file__), "..", "docs", "results.json"), "w") as f:  # open output
    json.dump(RESULTS, f, indent=1)  # write results
for r in RESULTS:  # print summary table
    print(f'{r["id"]:5} {r["technique"]:17} {r["status"]:5} exp={r["expected"]:<28} act={r["actual"]}')  # one line each
print("PASS:", sum(r["status"] == "Pass" for r in RESULTS), "FAIL:", sum(r["status"] == "Fail" for r in RESULTS))  # totals
