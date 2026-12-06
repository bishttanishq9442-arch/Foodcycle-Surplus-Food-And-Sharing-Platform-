import sqlite3
import hashlib
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta

DB_NAME = "foodcycle.db"
DT_FORMAT = "%Y-%m-%d %H:%M"
GREEN = "#2e7d32"


# ================================================================ database
def connect():
    con = sqlite3.connect(DB_NAME)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def hash_pw(password):
    return hashlib.sha256(password.encode()).hexdigest()


def now():
    return datetime.now().strftime(DT_FORMAT)


def init_db():
    with connect() as con:
        # Check existing table schema for food_items if it was created by database.py
        cursor = con.cursor()
        cursor.execute("PRAGMA table_info(food_items)")
        columns = [row[1] for row in cursor.fetchall()]

        # If food_items exists with old simple schema (id, donor_name, food_name, quantity, expiry_date)
        # but lacks donor_id/location/status columns, we should handle or migrate it gracefully.
        if columns and "donor_id" not in columns:
            # Rename old table and create new schema, or migrate
            con.execute("ALTER TABLE food_items RENAME TO food_items_old")

        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            user_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL,
            email     TEXT UNIQUE NOT NULL,
            password  TEXT NOT NULL,
            phone     TEXT,
            city      TEXT,
            role      TEXT NOT NULL CHECK(role IN ('donor','receiver','admin'))
        );
        CREATE TABLE IF NOT EXISTS food_items(
            food_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_id  INTEGER NOT NULL REFERENCES users(user_id),
            food_name TEXT NOT NULL,
            quantity  TEXT NOT NULL,
            location  TEXT NOT NULL,
            expiry    TEXT NOT NULL,
            status    TEXT NOT NULL DEFAULT 'available'
        );
        CREATE TABLE IF NOT EXISTS requests(
            request_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            food_id      INTEGER NOT NULL REFERENCES food_items(food_id),
            receiver_id  INTEGER NOT NULL REFERENCES users(user_id),
            request_date TEXT NOT NULL,
            status       TEXT NOT NULL DEFAULT 'pending'
        );
        """)

        # If we migrated from food_items_old, let's migrate any old records into users and food_items if possible
        if columns and "donor_name" in columns and "donor_id" not in columns:
            try:
                old_rows = con.execute("SELECT * FROM food_items_old").fetchall()
                for row in old_rows:
                    # row: id, donor_name, food_name, quantity, expiry_date
                    donor_name = row["donor_name"]
                    email = f"{donor_name.lower().replace(' ', '')}@example.com"
                    # Check if user exists
                    user_row = con.execute("SELECT user_id FROM users WHERE name=?", (donor_name,)).fetchone()
                    if user_row:
                        donor_id = user_row["user_id"]
                    else:
                        cur = con.execute(
                            "INSERT INTO users(name, email, password, role) VALUES(?, ?, ?, ?)",
                            (donor_name, email, hash_pw("password123"), "donor")
                        )
                        donor_id = cur.lastrowid

                    # Convert expiry date to datetime format if needed
                    exp = str(row["expiry_date"])
                    if len(exp) == 10:  # YYYY-MM-DD
                        exp += " 23:59"

                    con.execute(
                        "INSERT INTO food_items(donor_id, food_name, quantity, location, expiry, status) VALUES(?, ?, ?, ?, ?, ?)",
                        (donor_id, row["food_name"], str(row["quantity"]), "Default Location", exp, "available")
                    )
                con.execute("DROP TABLE food_items_old")
            except Exception as e:
                print("Migration note:", e)

        if not con.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            con.execute(
                "INSERT INTO users(name,email,password,phone,city,role) VALUES(?,?,?,?,?,?)",
                ("Admin", "admin@foodcycle.com", hash_pw("admin123"), "", "", "admin"))


def expire_old_food():
    with connect() as con:
        con.execute("UPDATE food_items SET status='expired' "
                    "WHERE status IN ('available','reserved') AND expiry < ?", (now(),))


# ================================================================ helpers
def make_table(parent, columns):
    """columns = [(heading, width), ...]; returns a Treeview with a scrollbar."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", height=12)
    for name, width in columns:
        tree.heading(name, text=name)
        tree.column(name, width=width, anchor="w")
    sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    frame.pack(fill="both", expand=True, padx=10, pady=8)
    return tree


def fill(tree, rows):
    tree.delete(*tree.get_children())
    for iid, values in rows:
        tree.insert("", "end", iid=str(iid), values=values)


def selected(tree):
    sel = tree.selection()
    if not sel:
        messagebox.showwarning("Select a row", "Please select a row in the table first.")
        return None
    return int(sel[0])


def header(parent, text, on_logout):
    bar = tk.Frame(parent, bg=GREEN)
    bar.pack(fill="x")
    tk.Label(bar, text=text, bg=GREEN, fg="white",
             font=("Segoe UI", 13, "bold")).pack(side="left", padx=12, pady=8)
    tk.Button(bar, text="Logout", command=on_logout).pack(side="right", padx=12)


# ================================================================ login/register
class LoginFrame(ttk.Frame):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        box = ttk.Frame(self)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(box, text="FoodCycle", font=("Segoe UI", 26, "bold"), fg=GREEN).grid(columnspan=2)
        tk.Label(box, text="Surplus Food Sharing Platform",
                 font=("Segoe UI", 11)).grid(columnspan=2, pady=(0, 18))
        ttk.Label(box, text="Email").grid(row=2, column=0, sticky="e", pady=4)
        ttk.Label(box, text="Password").grid(row=3, column=0, sticky="e", pady=4)
        self.email = ttk.Entry(box, width=30)
        self.pw = ttk.Entry(box, width=30, show="*")
        self.email.grid(row=2, column=1, padx=6)
        self.pw.grid(row=3, column=1, padx=6)
        ttk.Button(box, text="Login", command=self.login).grid(row=4, column=0, columnspan=2,
                                                                sticky="ew", pady=(14, 4))
        ttk.Button(box, text="Create new account",
                   command=lambda: RegisterWindow(app)).grid(row=5, column=0, columnspan=2,
                                                            sticky="ew")
        self.pw.bind("<Return>", lambda e: self.login())

    def login(self):
        email, pw = self.email.get().strip().lower(), self.pw.get()
        with connect() as con:
            user = con.execute("SELECT * FROM users WHERE email=? AND password=?",
                               (email, hash_pw(pw))).fetchone()
        if not user:
            messagebox.showerror("Login failed", "Wrong email or password.")
            return
        self.app.open_dashboard(user)


class RegisterWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.title("Register")
        self.resizable(False, False)
        self.grab_set()
        self.fields = {}
        for i, label in enumerate(["Full name", "Email", "Password", "Phone", "City"]):
            ttk.Label(self, text=label).grid(row=i, column=0, sticky="e", padx=8, pady=5)
            e = ttk.Entry(self, width=30, show="*" if label == "Password" else "")
            e.grid(row=i, column=1, padx=8)
            self.fields[label] = e
        ttk.Label(self, text="Register as").grid(row=5, column=0, sticky="e", padx=8, pady=5)
        self.role = ttk.Combobox(self, values=["donor", "receiver"], state="readonly", width=27)
        self.role.current(0)
        self.role.grid(row=5, column=1)
        ttk.Button(self, text="Register", command=self.save).grid(row=6, columnspan=2,
                                                                  pady=12)

    def save(self):
        v = {k: e.get().strip() for k, e in self.fields.items()}
        if not (v["Full name"] and v["Email"] and v["Password"]):
            messagebox.showerror("Error", "Name, email and password are required.", parent=self)
            return
        try:
            with connect() as con:
                con.execute("INSERT INTO users(name,email,password,phone,city,role) "
                            "VALUES(?,?,?,?,?,?)",
                            (v["Full name"], v["Email"].lower(), hash_pw(v["Password"]),
                             v["Phone"], v["City"], self.role.get()))
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "This email is already registered.", parent=self)
            return
        messagebox.showinfo("Success", "Registration successful. You can log in now.",
                            parent=self)
        self.destroy()


# ================================================================ donor
class DonorFrame(ttk.Frame):
    def __init__(self, app, user):
        super().__init__(app)
        self.app, self.user = app, user
        header(self, f"Donor: {user['name']}", app.logout)
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)
        nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh())

        # --- tab 1: post food
        t1 = ttk.Frame(nb)
        nb.add(t1, text="  Post Food  ")
        form = ttk.Frame(t1)
        form.pack(pady=25)
        self.entries = {}
        default_expiry = (datetime.now() + timedelta(hours=6)).strftime(DT_FORMAT)
        for i, (label, default) in enumerate([("Food name", ""), ("Quantity (e.g. 10 plates)", ""),
                                              ("Pickup location", ""),
                                              (f"Best before ({DT_FORMAT})", default_expiry)]):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="e", padx=8, pady=6)
            e = ttk.Entry(form, width=35)
            e.insert(0, default)
            e.grid(row=i, column=1)
            self.entries[i] = e
        ttk.Button(form, text="Post Food", command=self.post_food).grid(row=4, columnspan=2,
                                                                        pady=14)

        # --- tab 2: my food
        t2 = ttk.Frame(nb)
        nb.add(t2, text="  My Food  ")
        self.food_tree = make_table(t2, [("ID", 50), ("Food", 200), ("Quantity", 120),
                                         ("Location", 200), ("Expiry", 140), ("Status", 100)])

        # --- tab 3: requests
        t3 = ttk.Frame(nb)
        nb.add(t3, text="  Requests Received  ")
        self.req_tree = make_table(t3, [("Req ID", 60), ("Food", 160), ("Receiver", 150),
                                        ("Phone", 110), ("Date", 130), ("Status", 90)])
        btns = ttk.Frame(t3)
        btns.pack(pady=4)
        for text, act in [("Approve", "approve"), ("Reject", "reject"),
                          ("Mark Collected", "collected")]:
            ttk.Button(btns, text=text, command=lambda a=act: self.act(a)).pack(side="left", padx=6)

    def post_food(self):
        name, qty, loc, exp = (self.entries[i].get().strip() for i in range(4))
        try:
            when = datetime.strptime(exp, DT_FORMAT)
        except ValueError:
            messagebox.showerror("Error", f"Use date format {DT_FORMAT}")
            return
        if not (name and qty and loc) or when <= datetime.now():
            messagebox.showerror("Error", "Fill all fields and use a future expiry time.")
            return
        with connect() as con:
            con.execute("INSERT INTO food_items(donor_id,food_name,quantity,location,expiry) "
                        "VALUES(?,?,?,?,?)", (self.user["user_id"], name, qty, loc, exp))
        for i in range(4):
            self.entries[i].delete(0, "end")
        # reset default expiry in entry 3
        self.entries[3].insert(0, (datetime.now() + timedelta(hours=6)).strftime(DT_FORMAT))
        messagebox.showinfo("Posted", "Food posted successfully.")

    def refresh(self):
        expire_old_food()
        uid = self.user["user_id"]
        with connect() as con:
            foods = con.execute("SELECT * FROM food_items WHERE donor_id=? ORDER BY food_id DESC",
                                (uid,)).fetchall()
            reqs = con.execute("""
                SELECT r.request_id, f.food_name, u.name, u.phone, r.request_date, r.status
                FROM requests r JOIN food_items f ON f.food_id=r.food_id
                JOIN users u ON u.user_id=r.receiver_id
                WHERE f.donor_id=? ORDER BY r.request_id DESC""", (uid,)).fetchall()
        fill(self.food_tree, [(f["food_id"], (f["food_id"], f["food_name"], f["quantity"],
                                              f["location"], f["expiry"], f["status"]))
                              for f in foods])
        fill(self.req_tree, [(r[0], tuple(r)) for r in reqs])

    def act(self, action):
        rid = selected(self.req_tree)
        if rid is None:
            return
        with connect() as con:
            req = con.execute("""SELECT r.*, f.donor_id FROM requests r
                                 JOIN food_items f ON f.food_id=r.food_id
                                 WHERE r.request_id=?""", (rid,)).fetchone()
            if not req or req["donor_id"] != self.user["user_id"]:
                return
            st = req["status"]
            if action == "approve" and st == "pending":
                con.execute("UPDATE requests SET status='approved' WHERE request_id=?", (rid,))
                con.execute("UPDATE requests SET status='rejected' WHERE food_id=? "
                            "AND request_id<>? AND status='pending'", (req["food_id"], rid))
                con.execute("UPDATE food_items SET status='reserved' WHERE food_id=?",
                            (req["food_id"],))
            elif action == "reject" and st == "pending":
                con.execute("UPDATE requests SET status='rejected' WHERE request_id=?", (rid,))
            elif action == "collected" and st == "approved":
                con.execute("UPDATE requests SET status='collected' WHERE request_id=?", (rid,))
                con.execute("UPDATE food_items SET status='collected' WHERE food_id=?",
                            (req["food_id"],))
            else:
                messagebox.showinfo("Not possible",
                                    f"Cannot {action} a request that is '{st}'.")
                return
        self.refresh()


# ================================================================ receiver
class ReceiverFrame(ttk.Frame):
    def __init__(self, app, user):
        super().__init__(app)
        self.app, self.user = app, user
        header(self, f"Receiver: {user['name']}", app.logout)
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)
        nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh())

        t1 = ttk.Frame(nb)
        nb.add(t1, text="  Available Food  ")
        bar = ttk.Frame(t1)
        bar.pack(fill="x", padx=10, pady=(8, 0))
        ttk.Label(bar, text="Search location:").pack(side="left")
        self.search = ttk.Entry(bar, width=25)
        self.search.pack(side="left", padx=6)
        ttk.Button(bar, text="Search", command=self.refresh).pack(side="left")
        ttk.Button(bar, text="Request Selected Food",
                   command=self.request_food).pack(side="right")
        self.food_tree = make_table(t1, [("ID", 50), ("Food", 200), ("Quantity", 120),
                                         ("Location", 200), ("Best before", 140)])

        t2 = ttk.Frame(nb)
        nb.add(t2, text="  My Requests  ")
        self.req_tree = make_table(t2, [("Req ID", 60), ("Food", 160), ("Location", 170),
                                        ("Status", 90), ("Donor contact", 220)])

    def refresh(self):
        expire_old_food()
        with connect() as con:
            foods = con.execute("SELECT * FROM food_items WHERE status='available' "
                                "AND location LIKE ? ORDER BY expiry",
                                (f"%{self.search.get().strip()}%",)).fetchall()
            reqs = con.execute("""
                SELECT r.request_id, f.food_name, f.location, r.status, u.name, u.phone
                FROM requests r JOIN food_items f ON f.food_id=r.food_id
                JOIN users u ON u.user_id=f.donor_id
                WHERE r.receiver_id=? ORDER BY r.request_id DESC""",
                                (self.user["user_id"],)).fetchall()
        fill(self.food_tree, [(f["food_id"], (f["food_id"], f["food_name"], f["quantity"],
                                              f["location"], f["expiry"])) for f in foods])
        # donor contact is shown only after the request is approved/collected
        fill(self.req_tree, [(r[0], (r[0], r[1], r[2], r[3],
                                     f"{r[4]} - {r[5]}" if r[3] in ("approved", "collected")
                                     else "Hidden until approved")) for r in reqs])

    def request_food(self):
        fid = selected(self.food_tree)
        if fid is None:
            return
        with connect() as con:
            food = con.execute("SELECT 1 FROM food_items WHERE food_id=? AND status='available'",
                               (fid,)).fetchone()
            dup = con.execute("SELECT 1 FROM requests WHERE food_id=? AND receiver_id=? "
                              "AND status IN ('pending','approved')",
                              (fid, self.user["user_id"])).fetchone()
            if not food:
                messagebox.showerror("Error", "This food is no longer available.")
            elif dup:
                messagebox.showinfo("Already requested", "You already requested this item.")
            else:
                con.execute("INSERT INTO requests(food_id,receiver_id,request_date) "
                            "VALUES(?,?,?)", (fid, self.user["user_id"], now()))
                messagebox.showinfo("Sent", "Request sent to the donor.")
        self.refresh()


# ================================================================ admin
class AdminFrame(ttk.Frame):
    def __init__(self, app, user):
        super().__init__(app)
        header(self, "Admin Panel", app.logout)
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)
        nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh())

        t1 = ttk.Frame(nb)
        nb.add(t1, text="  Users  ")
        self.user_tree = make_table(t1, [("ID", 50), ("Name", 180), ("Email", 230),
                                         ("Role", 90), ("City", 130)])
        ttk.Button(t1, text="Remove Selected User", command=self.remove_user).pack(pady=4)

        t2 = ttk.Frame(nb)
        nb.add(t2, text="  All Food Posts  ")
        self.food_tree = make_table(t2, [("ID", 50), ("Food", 180), ("Quantity", 110),
                                         ("Location", 180), ("Expiry", 140), ("Status", 90)])

        t3 = ttk.Frame(nb)
        nb.add(t3, text="  Statistics  ")
        self.stats = tk.Label(t3, font=("Segoe UI", 14), justify="left")
        self.stats.pack(pady=40)

    def refresh(self):
        expire_old_food()
        with connect() as con:
            users = con.execute("SELECT user_id,name,email,role,city FROM users").fetchall()
            foods = con.execute("SELECT * FROM food_items").fetchall()
            n = lambda q: con.execute(q).fetchone()[0]
            text = (
                "Registered users : " + str(n("SELECT COUNT(*) FROM users WHERE role <> 'admin'"))
                + "\nFood posted      : " + str(len(foods))
                + "\nFood shared      : " + str(n("SELECT COUNT(*) FROM food_items WHERE status = 'collected'"))
                + "\nFood expired     : " + str(n("SELECT COUNT(*) FROM food_items WHERE status = 'expired'")))
        fill(self.user_tree, [(u[0], tuple(u)) for u in users])
        fill(self.food_tree, [(f["food_id"], (f["food_id"], f["food_name"], f["quantity"],
                                              f["location"], f["expiry"], f["status"]))
                              for f in foods])
        self.stats.config(text=text)

    def remove_user(self):
        uid = selected(self.user_tree)
        if uid is None or not messagebox.askyesno("Confirm", "Remove this user?"):
            return
        try:
            with connect() as con:
                cur = con.execute("DELETE FROM users WHERE user_id=? AND role<>'admin'", (uid,))
            if not cur.rowcount:
                messagebox.showinfo("Not allowed", "The admin account cannot be removed.")
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "User has food posts or requests linked to them.")
        self.refresh()


# ================================================================ main app
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FoodCycle - Surplus Food Sharing Platform")
        self.geometry("900x560")
        self.minsize(820, 500)
        self.current = None
        self.show(LoginFrame(self))

    def show(self, frame):
        if self.current:
            self.current.destroy()
        self.current = frame
        frame.pack(fill="both", expand=True)

    def open_dashboard(self, user):
        frames = {"donor": DonorFrame, "receiver": ReceiverFrame, "admin": AdminFrame}
        self.show(frames[user["role"]](self, user))

    def logout(self):
        self.show(LoginFrame(self))


if __name__ == "__main__":
    init_db()
    App().mainloop()