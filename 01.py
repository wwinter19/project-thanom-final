# โปรแกรมร้านถนอม Tkinter + Pillow + SQLite
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from tkcalendar import DateEntry
from PIL import Image, ImageTk, ImageDraw, ImageOps, ImageFont
import sqlite3, hashlib, datetime, os

# ใช้สำหรับปฏิทินเลือกวันที่ (ถ้าไม่มีไลบรารีจะ fallback เป็นช่องกรอกธรรมดา)
try:
    from tkcalendar import DateEntry
except ImportError:
    DateEntry = None

APP_W, APP_H = 1200, 700
SHIP_FEE = 50

# Admin bootstrap (ยังคงค่าคงที่เดิมเพื่อ seed เข้า DB)
ADMIN_EMAILS_OR_USERNAMES = {"adminthanomtailor@gmail.com", "admin1234"}
ADMIN_PASSWORD = "Adminthanomtailor1234"
ADMIN_EMP_CODE = "Sirinipa001"

# หมวดหมู่
CATEGORIES = [
    "ทั้งหมด",
    "เสื้อสาธารณสุข",
    "เสื้อพยาบาล",
    "เสื้อแล็ป",
    "เสื้อกาวน์แพทย์",
]

# สินค้า seed
STARTER_PRODUCTS = [
    {"code": "comm_hygiene", "name": "ชุดอนามัยชุมชน",        "price": 350, "img": "comm_hygiene.png", "qty": 1000, "category": "เสื้อสาธารณสุข"},
    {"code": "doc_short",    "name": "เสื้อกาวน์แพทย์ แขนสั้น",  "price": 350, "img": "doc_short.png",    "qty": 1000, "category": "เสื้อกาวน์แพทย์"},
    {"code": "nurse_skirt",  "name": "ชุดพยาบาล กระโปรง",       "price": 450, "img": "nurse_skirt.png",  "qty": 1000, "category": "เสื้อพยาบาล"},
    {"code": "nurse_pants",  "name": "ชุดพยาบาล กางเกง",        "price": 450, "img": "nurse_pants.png",  "qty": 1000, "category": "เสื้อพยาบาล"},
    {"code": "lab_long",     "name": "ชุดแล็บ แขนยาว",           "price": 450, "img": "lab_long.png",     "qty": 1000, "category": "เสื้อแล็ป"},
    {"code": "lab_short",    "name": "ชุดแล็บ แขนสั้น",          "price": 450, "img": "lab_short.png",    "qty": 1000, "category": "เสื้อแล็ป"},
    # หมายเหตุ: SCRUBB ใช้ seed แยกใน db_init() เพื่อกันซ้ำแม้ฐานข้อมูลมีสินค้าเดิมแล้ว
]

# *** แก้ไขชื่อไซส์: La เป็น Lล ***
SIZES   = ["SS", "S", "M3", "Mล", "M", "Lล", "L", "XL"]
FABRICS = ["ลีวาย", "คอตตอน"]

# helper ฟอร์แมตเงิน
def fmt_money(n: float) -> str:
    try:
        return f"฿{float(n):,.0f}"
    except:
        return f"฿{n}"

# เฟรมเลื่อน
class ScrollableFrame(tk.Frame):
    def __init__(self, parent, bg="#ffffff"):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.vbar   = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vbar.pack(side="right", fill="y")
        self.body = tk.Frame(self.canvas, bg=bg)
        self.win  = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        # mouse wheel
        self.body.bind_all("<MouseWheel>", self._wheel)      # Windows
        self.body.bind_all("<Button-4>", self._wheel_lin)    # Linux
        self.body.bind_all("<Button-5>", self._wheel_lin)
    def _wheel(self, e): self.canvas.yview_scroll(int(-e.delta/120), "units")
    def _wheel_lin(self, e): self.canvas.yview_scroll(-1 if e.num==4 else 1, "units")

# ---------- แอปหลัก ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ร้านถนอม")
        self.geometry(f"{APP_W}x{APP_H}")
        self.resizable(True, True)

        # เริ่ม fullscreen + คีย์ลัด
        self.after(50, lambda: self.state('zoomed'))
        self.attributes('-fullscreen', True)
        self.bind("<F11>", lambda e: self.toggle_fullscreen())
        self.bind("<Escape>", lambda e: self.attributes('-fullscreen', False))

        # สถานะ
        self.current_user = None
        self.current_user_id = None
        self.current_product = None
        self.cart = []
        self.history = []
        self.current_page = None
        self.reset_email = None

        # สถานะแอดมิน
        self.admin_logged = False
        self.admin_id = None     # เก็บ id ของแอดมินจากตาราง admins

        # ตัวกรองหมวดหมู่
        self.current_category = "ทั้งหมด"

        # DB
        self.db_init()

        # พื้นหลัง
        self.bg_auth_src, self.bg_auth = self._load_bg(["auth_bg.jpg", "auth_bg.png"], "#0f5591")
        self.bg_shop_src, self.bg_shop = self._load_bg(["shop_bg.jpg", "shop_bg.png"], "#efe7df", draw_top_bar=True)
        self.bg_label = tk.Label(self)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
        self.bind("<Configure>", self._on_resize_bg)

        # พาแนลซ้าย (หน้า Auth)
        self._build_left_panel()

        # Navbar (หน้า Shop)
        self.navbar = tk.Frame(self, bg="#c6dbea", height=46)
        self._build_top_nav()

        # พื้นที่คอนเทนต์ขวา
        self.right = tk.Frame(self, bg="white")

        # ฝังหน้าทั้งหมด (ประกาศ frame ไว้)
        self.frames = {}
        for F in (
            # Auth
            "LoginFrame", "SignupFrame", "ForgotPasswordFrame", "ResetPasswordFrame",
            # Shop
            "HomeFrame", "ProductFrame", "CartFrame", "CheckoutFrame",
            # Account
            "AccountFrame",
            # Admin
            "AdminLoginFrame", "AdminDashboardFrame",
            "AdminProductsListFrame", "AdminProductAddFrame",
            "AdminOrderHistoryFrame", "AdminOrdersListFrame",
            "AdminSalesReportFrame", "AdminRevenueFrame"
        ):
            pass

    # ---------- Utils พื้นหลัง/เลย์เอาต์ ----------
    def _load_bg(self, names, fallback="#ffffff", draw_top_bar=False):
        from pathlib import Path
        try:
            for n in names:
                if Path(n).exists():
                    pil = Image.open(n).convert("RGB")
                    break
            else:
                raise FileNotFoundError
        except Exception:
            pil = Image.new("RGB", (APP_W, APP_H), fallback)
            if draw_top_bar:
                d = ImageDraw.Draw(pil); d.rectangle([0,0,APP_W,60], fill="#cfe4f6")
        tkimg = ImageTk.PhotoImage(pil.resize((APP_W, APP_H)))
        return pil, tkimg

    def _is_auth(self):
        return self.current_page in ("LoginFrame","SignupFrame","ForgotPasswordFrame","ResetPasswordFrame","AdminLoginFrame")

    def _layout_auth(self):
        if not self._is_auth(): return
        W = max(800, self.winfo_width())
        H = max(600, self.winfo_height())
        left_w, left_h = 520, 560
        gap = 60
        rw = max(520, int(W * 0.33))
        rh = 520
        total_w = left_w + gap + rw
        start_x = max(20, (W - total_w)//2)
        left_x  = start_x
        right_x = start_x + left_w + gap
        top_y   = max(20, (H - left_h)//2)
        right_y = top_y + (left_h - rh)//2
        self.left_card.place(x=left_x, y=top_y, width=left_w, height=left_h)
        self.right.place(x=right_x, y=right_y, width=rw, height=rh)
        self._ensure_fullscreen_fab()

    def _on_resize_bg(self, event):
        w = max(1, self.winfo_width()); h = max(1, self.winfo_height())
        use_shop = not self._is_auth()
        src = self.bg_shop_src if use_shop else self.bg_auth_src
        resized = src.resize((w, h))
        self._bg_current = ImageTk.PhotoImage(resized)
        self.bg_label.config(image=self._bg_current)
        if not use_shop: self._layout_auth()

    def _set_bg(self, mode): self.after(0, lambda: self._on_resize_bg(None))

    # ---------- ปุ่มลอยสำหรับ Fullscreen (หน้า Auth) ----------
    def _ensure_fullscreen_fab(self):
        if getattr(self, "_fab_fullscreen", None) is None:
            self._fab_fullscreen = tk.Label(self, text="⛶ ออกเต็มจอ (Esc)",
                                            bg="#1b4f82", fg="white",
                                            font=("Segoe UI", 10, "bold"),
                                            cursor="hand2", padx=10, pady=5)
            self._fab_fullscreen.bind("<Button-1>", lambda e: self.toggle_fullscreen())
            self._fab_fullscreen.bind("<Enter>", lambda e: self._fab_fullscreen.config(bg="#143a66"))
            self._fab_fullscreen.bind("<Leave>", lambda e: self._fab_fullscreen.config(bg="#1b4f82"))
        self._fab_fullscreen.place(relx=1.0, x=-16, y=12, anchor="ne")

    def _hide_fullscreen_fab(self):
        if getattr(self, "_fab_fullscreen", None) is not None:
            self._fab_fullscreen.place_forget()

    # ---------- พาแนลซ้าย (รูป) ----------
    def _build_left_panel(self):
        self.left_card = tk.Frame(self, bg="#e9f2fb", bd=2, relief="solid")
        bar = tk.Frame(self.left_card, bg="#f25f3a", height=28); bar.pack(fill="x")
        for _ in range(3):
            tk.Label(bar, text="●", fg="white", bg="#f25f3a", font=("Arial", 10, "bold")).pack(side="left", padx=6)
        box = tk.Frame(self.left_card, bg="#cdefff"); box.pack(fill="both", expand=True, padx=16, pady=16)
        try:
            img = Image.open("store.png").resize((480, 480))
        except:
            img = Image.new("RGB", (480, 480), "white")
            d = ImageDraw.Draw(img); d.rectangle([0,0,479,479], outline="#0b3e6c", width=6)
            d.text((120,220), "ใส่ไฟล์ store.png", fill="#0b3e6c")
        self.store_tk = ImageTk.PhotoImage(img)
        tk.Label(box, image=self.store_tk, bg="#cdefff").pack(expand=True)

    # ---------- Navbar ----------
    def _build_top_nav(self):
        bar = tk.Frame(self.navbar, bg="#c6dbea"); bar.pack(side="right", padx=16)

        btn_min = tk.Label(bar, text="🗕 ย่อ", bg="#c6dbea", fg="#0c3f73",
                           font=("Segoe UI",12,"bold"), cursor="hand2")
        btn_min.bind("<Button-1>", lambda e: self.iconify()); btn_min.pack(side="left", padx=(0,10))

        btn_max = tk.Label(bar, text="🗖 ขยาย", bg="#c6dbea", fg="#0c3f73",
                           font=("Segoe UI",12,"bold"), cursor="hand2")
        btn_max.bind("<Button-1>", lambda e: self.state('zoomed') if str(self.state())!="zoomed" else self.state('normal'))
        btn_max.pack(side="left", padx=(0,10))

        btn_full = tk.Label(bar, text="🖵 เต็มหน้าจอ", bg="#c6dbea", fg="#0c3f73",
                            font=("Segoe UI",12,"bold"), cursor="hand2")
        btn_full.bind("<Button-1>", lambda e: self.toggle_fullscreen())
        btn_full.pack(side="left", padx=(0,12))

        def make_link(text, cmd):
            lbl = tk.Label(bar, text=text, bg="#c6dbea", fg="#0c3f73",
                           font=("Segoe UI",12,"bold"), cursor="hand2")
            lbl.bind("<Button-1>", lambda e: cmd()); lbl.pack(side="left"); return lbl

        make_link("หน้าหลัก", lambda: self.show("HomeFrame"))
        tk.Label(bar, text="  |  ", bg="#c6dbea", fg="#435b6d",
                 font=("Segoe UI",12,"bold")).pack(side="left")

        self.cart_label_var = tk.StringVar(value="ตะกร้า (0)")
        cart_lbl = tk.Label(bar, textvariable=self.cart_label_var, bg="#c6dbea",
                            fg="#0c3f73", font=("Segoe UI",12,"bold"),
                            cursor="hand2")
        cart_lbl.bind("<Button-1>", lambda e: self.show("CartFrame"))
        cart_lbl.pack(side="left")

        tk.Label(bar, text="  |  ", bg="#c6dbea", fg="#435b6d",
                 font=("Segoe UI",12,"bold")).pack(side="left")

        acc_lbl = tk.Label(bar, text="บัญชีผู้ใช้", bg="#c6dbea", fg="#0c3f73",
                           font=("Segoe UI",12,"bold"), cursor="hand2")
        acc_lbl.bind("<Button-1>", lambda e: self._account_click())
        acc_lbl.pack(side="left")

        tk.Label(bar, text="  |  ", bg="#c6dbea", fg="#435b6d",
                 font=("Segoe UI",12,"bold")).pack(side="left")

        # ===== ปุ่ม Admin =====
        admin_lbl = tk.Label(bar, text="Admin", bg="#c6dbea", fg="#0c3f73",
                             font=("Segoe UI",12,"bold"), cursor="hand2")
        admin_lbl.bind("<Button-1>", lambda e: self._open_admin_login())
        admin_lbl.pack(side="left")

    def toggle_fullscreen(self):
        self.attributes('-fullscreen', not bool(self.attributes('-fullscreen')))

    def update_cart_badge(self):
        n = sum(it.get("qty", 1) for it in self.cart)
        self.cart_label_var.set(f"ตะกร้า ({n})")

    def _account_click(self):
        if not self.current_user_id:
            self.show("LoginFrame"); return
        self.show("AccountFrame")

    def _open_admin_login(self):
        self.admin_logged = False
        self.admin_id = None
        self.show("AdminLoginFrame")

    # ---------- เปลี่ยนหน้า ----------
    def show(self, name):
        if getattr(self, "current_page", None) and self.current_page != name:
            if name in ("LoginFrame", "SignupFrame", "ForgotPasswordFrame", "ResetPasswordFrame", "AdminLoginFrame"):
                self.history.clear()
            else:
                self.history.append(self.current_page)
        self.current_page = name

        if self._is_auth():
            self._set_bg("auth")
            self.navbar.place_forget()
            self.right.place_forget()
            self._layout_auth()
        else:
            self._set_bg("shop")
            self.left_card.place_forget()
            self.navbar.place(x=0, y=0, relwidth=1, height=46)
            self.right.place_forget()
            self.right.place(x=0, y=46, relwidth=1, relheight=1)
            self._hide_fullscreen_fab()

        fr = self.frames.get(name)
        if fr and hasattr(fr, "refresh"): fr.refresh()
        if fr: fr.tkraise()

    def go_back(self):
        if self.history:
            prev = self.history.pop()
            self.current_page = None
            self.show(prev)

    # ---------- รูปสินค้า ----------
    def product_image(self, path, size=(260,320)):
        try:
            img = Image.open(path).resize(size)
        except:
            img = Image.new("RGB", size, "#d9dde2")
            d = ImageDraw.Draw(img); d.rectangle([0,0,size[0]-1,size[1]-1], outline="#3b5c7d", width=4)
            d.text((size[0]//2-40, size[1]//2-8), "รูปภาพ", fill="#3b5c7d")
        return ImageTk.PhotoImage(img)

    # ---------- Hash ----------
    def _hash(self, s:str)->str:
        return hashlib.sha256(s.encode("utf-8")).hexdigest()

    # ---------- SQLite: INIT ----------
    def db_init(self):
        self.conn = sqlite3.connect("shop.db")
        self.conn.execute("PRAGMA foreign_keys = ON")
        cur = self.conn.cursor()

        # ===== users
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                full_name TEXT,
                phone TEXT,
                avatar_path TEXT
            )
        """)

        # ===== admins
        cur.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username   TEXT UNIQUE,
                email      TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                emp_code   TEXT UNIQUE,
                created_at TEXT NOT NULL,
                full_name  TEXT,
                phone      TEXT
            )
        """)

        # seed admin จากค่าคงที่
        seed_username = next(iter(ADMIN_EMAILS_OR_USERNAMES))
        seed_email = "adminthanomtailor@gmail.com" if "@" in seed_username else "adminthanomtailor@gmail.com"
        seed_user = "admin1234" if seed_username == seed_email else seed_username
        cur.execute("SELECT 1 FROM admins WHERE emp_code=?", (ADMIN_EMP_CODE,))
        if cur.fetchone() is None:
            cur.execute("""
                INSERT INTO admins(username,email,password_hash,emp_code,created_at,full_name,phone)
                VALUES(?,?,?,?,?,?,?)
            """, (seed_user, seed_email, self._hash(ADMIN_PASSWORD), ADMIN_EMP_CODE,
                  datetime.datetime.now().isoformat(), "Default Admin", ""))

        # ===== admin_actions
        cur.execute("""
            CREATE TABLE IF NOT EXISTS admin_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER NOT NULL,
                action   TEXT NOT NULL,
                target   TEXT,
                meta     TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(admin_id) REFERENCES admins(id)
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_admin_actions_time ON admin_actions(created_at)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_admin_actions_admin ON admin_actions(admin_id)")

        # ===== expenses
        cur.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                category   TEXT,
                note       TEXT,
                amount     REAL NOT NULL DEFAULT 0
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_expenses_time ON expenses(created_at)")

        # ===== orders
        cur.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                first_name TEXT, last_name TEXT,
                address TEXT, phone TEXT,
                pay_method TEXT,
                subtotal REAL, ship_fee REAL, total REAL,
                slip_path TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        try:
            cur.execute("ALTER TABLE orders ADD COLUMN slip_path TEXT")
        except sqlite3.OperationalError:
            pass

        cur.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER, name TEXT,
                size TEXT, fabric TEXT,
                qty INTEGER, price REAL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
            )
        """)

        # ===== products
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE,
                name TEXT NOT NULL,
                price REAL NOT NULL DEFAULT 0,
                img TEXT,
                qty INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                category TEXT
            )
        """)
        try:
            cur.execute("ALTER TABLE products ADD COLUMN category TEXT")
        except sqlite3.OperationalError:
            pass

        # seed products
        cur.execute("SELECT COUNT(*) FROM products")
        if cur.fetchone()[0] == 0:
            for p in STARTER_PRODUCTS:
                cur.execute("""
                    INSERT INTO products(code,name,price,img,qty,created_at,category)
                    VALUES(?,?,?,?,?,?,?)
                """, (p["code"], p["name"], p["price"], p["img"], p["qty"],
                      datetime.datetime.now().isoformat(), p.get("category","")))
        else:
            # map หมวดหมู่เก่า -> ใหม่
            RENAME_MAP = {
                "ชุดอนามัยชุมชน": "เสื้อสาธารณสุข",
                "ชุดพยาบาล": "เสื้อพยาบาล",
                "ชุดแล็บ": "เสื้อแล็ป",
            }
            for old, new in RENAME_MAP.items():
                cur.execute("UPDATE products SET category=? WHERE IFNULL(category,'')=?", (new, old))
            cur.execute("SELECT id, code, category FROM products")
            for pid, code, cat in cur.fetchall():
                if not cat:
                    if code and code.startswith("doc_"):
                        newcat = "เสื้อกาวน์แพทย์"
                    elif code and code.startswith("nurse_"):
                        newcat = "เสื้อพยาบาล"
                    elif code and code.startswith("lab_"):
                        newcat = "เสื้อแล็ป"
                    elif code and code.startswith("comm_"):
                        newcat = "เสื้อสาธารณสุข"
                    else:
                        newcat = ""
                    if newcat:
                        cur.execute("UPDATE products SET category=? WHERE id=?", (newcat, pid))

        # --- ensure SCRUBB exists even if DB already had products ---
        cur.execute("SELECT 1 FROM products WHERE code='scrubb'")
        if cur.fetchone() is None:
            cur.execute("""
                INSERT INTO products(code,name,price,img,qty,created_at,category)
                VALUES(?,?,?,?,?,?,?)
            """, ("scrubb", "ชุดSCRUBB", 550, "scrubb.png", 300,
                  datetime.datetime.now().isoformat(), "เสื้อพยาบาล"))

        # ดัชนีเร่งความเร็ว
        cur.execute("CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)")

        self.conn.commit()

    # ---------- Users DB ----------
    def db_create_user(self, email, password):
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO users(email,password_hash,created_at,full_name,phone,avatar_path)
            VALUES(?,?,?,?,?,?)
        """, (email, self._hash(password),
              datetime.datetime.now().isoformat(), "", "", "" ))
        self.conn.commit()
        return cur.lastrowid

    def db_auth(self, email, password):
        cur = self.conn.cursor()
        cur.execute("SELECT id,password_hash FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        if not row: return None
        uid, pwh = row
        return uid if pwh==self._hash(password) else None

    def db_user_exists(self, email: str) -> bool:
        cur = self.conn.cursor()
        cur.execute("SELECT 1 FROM users WHERE email=?", (email,))
        return cur.fetchone() is not None

    def db_set_password(self, email: str, new_password: str):
        cur = self.conn.cursor()
        cur.execute("UPDATE users SET password_hash=? WHERE email=?",
                    (self._hash(new_password), email))
        self.conn.commit()

    def db_get_user_profile(self, user_id:int):
        cur = self.conn.cursor()
        cur.execute("SELECT email, full_name, phone, avatar_path FROM users WHERE id=?", (user_id,))
        row = cur.fetchone()
        if not row: return None
        email, full_name, phone, avatar_path = row
        return {"email": email or "", "full_name": full_name or "", "phone": phone or "", "avatar_path": avatar_path or ""}

    def db_update_user_profile(self, user_id:int, full_name:str, phone:str, avatar_path:str):
        cur = self.conn.cursor()
        cur.execute("""
            UPDATE users
               SET full_name=?, phone=?, avatar_path=?
             WHERE id=?""",
            (full_name, phone, avatar_path, user_id))
        self.conn.commit()

    # ---------- ตรวจรูปแบบรหัสผ่าน ----------
    def is_valid_password(self, pw: str) -> bool:
        if len(pw) < 8 or len(pw) > 20: return False
        if not pw.isalnum(): return False
        has_upper = any(ch.isupper() for ch in pw)
        has_lower = any(ch.islower() for ch in pw)
        has_digit = any(ch.isdigit() for ch in pw)
        return has_upper and has_lower and has_digit

    # ---------- Admin DB ----------
    def db_admin_auth(self, username_or_email: str, password: str, emp_code: str):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT id, password_hash, emp_code
              FROM admins
             WHERE lower(username)=lower(?) OR lower(email)=lower(?)
        """, (username_or_email, username_or_email))
        row = cur.fetchone()
        if not row:
            return None
        aid, pw_hash, emp = row
        if pw_hash == self._hash(password) and emp_code == emp:
            return aid
        return None

    def db_admin_get(self, admin_id: int):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT id, username, email, full_name, phone, emp_code, created_at
              FROM admins WHERE id=?
        """, (admin_id,))
        r = cur.fetchone()
        if not r: return None
        return {
            "id": r[0], "username": r[1], "email": r[2], "full_name": r[3],
            "phone": r[4], "emp_code": r[5], "created_at": r[6]
        }

    def db_log_action(self, action: str, target: str = "", meta: str = ""):
        if not self.admin_id:
            return
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO admin_actions(admin_id, action, target, meta, created_at)
            VALUES(?,?,?,?,?)
        """, (self.admin_id, action, target, meta, datetime.datetime.now().isoformat()))
        self.conn.commit()

    # ---------- Expenses DB ----------
    def db_expense_add(self, amount: float, category: str = "", note: str = "", created_at: str = None):
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO expenses(created_at, category, note, amount)
            VALUES(?,?,?,?)
        """, (created_at or datetime.datetime.now().isoformat(), category, note, amount))
        self.conn.commit()
        return cur.lastrowid

    def db_expense_list(self, limit: int = 200):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT id, created_at, category, note, amount
              FROM expenses
             ORDER BY datetime(created_at) DESC
             LIMIT ?
        """, (limit,))
        rows = cur.fetchall()
        return [{"id":r[0], "created_at":r[1], "category":r[2] or "", "note":r[3] or "", "amount":r[4] or 0.0} for r in rows]

    def db_expense_update(self, exp_id: int, amount: float, category: str, note: str):
        cur = self.conn.cursor()
        cur.execute("""
            UPDATE expenses
               SET amount=?, category=?, note=?
             WHERE id=?
        """, (amount, category, note, exp_id))
        self.conn.commit()

    def db_expense_delete(self, exp_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM expenses WHERE id=?", (exp_id,))
        self.conn.commit()

    # ---------- Products DB Helpers ----------
    def db_products_all(self, category: str = None):
        cur = self.conn.cursor()
        if category and category != "ทั้งหมด":
            cur.execute("SELECT id, code, name, price, img, qty, IFNULL(category,'') FROM products WHERE category=? ORDER BY id ASC", (category,))
        else:
            cur.execute("SELECT id, code, name, price, img, qty, IFNULL(category,'') FROM products ORDER BY id ASC")
        rows = cur.fetchall()
        return [
            {"id": r[0], "code": r[1], "name": r[2], "price": r[3], "img": r[4] or "", "qty": r[5], "category": r[6] or ""}
            for r in rows
        ]

    def db_product_by_id(self, pid:int):
        cur = self.conn.cursor()
        cur.execute("SELECT id, code, name, price, img, qty, IFNULL(category,'') FROM products WHERE id=?", (pid,))
        r = cur.fetchone()
        if not r: return None
        return {"id": r[0], "code": r[1], "name": r[2], "price": r[3], "img": r[4] or "", "qty": r[5], "category": r[6] or ""}

    def db_product_add(self, name:str, price:float, img:str, code:str=None, qty:int=0, category:str=""):
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO products(code,name,price,img,qty,created_at,category)
            VALUES(?,?,?,?,?,?,?)
        """, (code, name, price, img, qty, datetime.datetime.now().isoformat(), category))
        self.conn.commit()
        self.db_log_action("ADD_PRODUCT", target=name, meta=f"qty={qty}, price={price}, category={category}")
        return cur.lastrowid

    def db_product_update_name(self, pid:int, new_name:str):
        cur = self.conn.cursor()
        cur.execute("UPDATE products SET name=? WHERE id=?", (new_name, pid))
        self.conn.commit()
        self.db_log_action("UPDATE_PRODUCT_NAME", target=str(pid), meta=f"new_name={new_name}")

    def db_product_add_qty(self, pid:int, add_qty:int):
        cur = self.conn.cursor()
        cur.execute("UPDATE products SET qty = qty + ? WHERE id=?", (add_qty, pid))
        self.conn.commit()
        self.db_log_action("UPDATE_PRODUCT_QTY", target=str(pid), meta=f"+{add_qty}")

    def db_product_set_qty(self, pid:int, new_qty:int):
        cur = self.conn.cursor()
        cur.execute("UPDATE products SET qty = ? WHERE id=?", (new_qty, pid))
        self.conn.commit()
        self.db_log_action("SET_PRODUCT_QTY", target=str(pid), meta=f"{new_qty}")

    def db_product_update_category(self, pid:int, category:str):
        cur = self.conn.cursor()
        cur.execute("UPDATE products SET category=? WHERE id=?", (category, pid))
        self.conn.commit()
        self.db_log_action("UPDATE_PRODUCT_CATEGORY", target=str(pid), meta=f"{category}")

    # *** แก้ไขข้อมูลสินค้า (ชื่อ / ราคา / คงเหลือ / หมวดหมู่) ***
    def db_product_update_full(self, pid:int, name:str, price:float, qty:int, category:str):
        cur = self.conn.cursor()
        cur.execute("""
            UPDATE products
               SET name = ?,
                   price = ?,
                   qty   = ?,
                   category = ?
             WHERE id = ?
        """, (name, price, qty, category, pid))
        self.conn.commit()
        self.db_log_action("ADMIN_EDIT_PRODUCT", target=str(pid))

    # ---------- Orders DB Helpers (สำหรับ Admin) ----------
    def db_orders_all(self):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT  o.id,
                    o.created_at,
                    u.email,
                    IFNULL(o.first_name,''), IFNULL(o.last_name,''),
                    IFNULL(o.address,''), IFNULL(o.phone,''),
                    IFNULL(o.pay_method,''),
                    IFNULL(o.subtotal,0), IFNULL(o.ship_fee,0), IFNULL(o.total,0),
                    IFNULL(x.items_text,'')
            FROM orders o
            JOIN users u ON u.id = o.user_id
            LEFT JOIN (
                SELECT order_id, GROUP_CONCAT(name || ' x' || qty, ' | ') AS items_text
                FROM order_items GROUP BY order_id
            ) x ON x.order_id = o.id
            ORDER BY o.id DESC
        """)
        rows = cur.fetchall()
        return [{
            "id": r[0], "created_at": r[1], "email": r[2],
            "first_name": r[3], "last_name": r[4],
            "address": r[5], "phone": r[6], "pay_method": r[7],
            "subtotal": r[8], "ship_fee": r[9], "total": r[10],
            "items_text": r[11],
        } for r in rows]

    def db_order_items(self, order_id:int):
        cur = self.conn.cursor()
        cur.execute("SELECT name, qty, price, size, fabric FROM order_items WHERE order_id=?", (order_id,))
        rows = cur.fetchall()
        return [{"name":r[0], "qty":r[1], "price":r[2], "size":r[3], "fabric":r[4]} for r in rows]

    def db_revenue_daily(self):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT DATE(created_at) AS d, COUNT(*) AS cnt, SUM(total) AS rev
            FROM orders GROUP BY DATE(created_at) ORDER BY d DESC
        """)
        return [{"date":r[0], "count":r[1], "revenue":r[2] or 0} for r in cur.fetchall()]

    def db_revenue_monthly(self):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT strftime('%Y-%m', created_at) AS ym, COUNT(*) AS cnt, SUM(total) AS rev
            FROM orders GROUP BY strftime('%Y-%m', created_at) ORDER BY ym DESC
        """)
        return [{"ym":r[0], "count":r[1], "revenue":r[2] or 0} for r in cur.fetchall()]

# ---------- Frames: Auth ----------
class LoginFrame(tk.Frame):
    def __init__(self, parent, c:App):
        super().__init__(parent, bg="white")
        self.c = c

        self.body = tk.Frame(self, bg="white")
        self.body.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(self.body, text="Log in", font=("Segoe UI", 28, "bold"),
                 bg="white", fg="#1b4f82").pack(pady=(0, 10))

        tk.Label(self.body, text="EMAIL", bg="white", anchor="w").pack(fill="x")
        self.email = tk.StringVar()
        tk.Entry(self.body, textvariable=self.email, font=("Segoe UI", 12))\
            .pack(fill="x", pady=(0, 12), ipady=8)

        tk.Label(self.body, text="PASSWORD", bg="white", anchor="w").pack(fill="x")
        self.pwd = tk.StringVar()
        tk.Entry(self.body, textvariable=self.pwd, show="*", font=("Segoe UI", 12))\
            .pack(fill="x", pady=(0, 12), ipady=8)

        row = tk.Frame(self.body, bg="white"); row.pack(pady=6)
        btn = {"bg":"#b9bfc8","fg":"#1f2a36","font":("Segoe UI",11,"bold"),"bd":0}
        tk.Button(row, text="LOG IN", width=12, command=self.do_login, **btn)\
            .pack(side="left", padx=8, ipady=6)
        tk.Button(row, text="SIGN UP", width=12,
                  command=lambda:self.c.show("SignupFrame"), **btn)\
            .pack(side="left", padx=8, ipady=6)

        tk.Button(self.body, text="Forgot your password?", bg="white", fg="#1b4f82",
                  bd=0, font=("Segoe UI", 10, "underline"), cursor="hand2",
                  command=lambda: self.c.show("ForgotPasswordFrame")).pack(pady=(2, 2))

        tk.Button(self.body, text="→ เข้าสู่ระบบแอดมิน", bg="white", fg="#1b4f82",
                  bd=0, font=("Segoe UI", 10, "underline"), cursor="hand2",
                  command=self.c._open_admin_login).pack(pady=(0, 2))

    def do_login(self):
        e = self.email.get().strip()
        p = self.pwd.get().strip()
        if not e or not p:
            messagebox.showwarning("แจ้งเตือน", "กรุณากรอกอีเมลและรหัสผ่าน")
            return
        uid = self.c.db_auth(e, p)
        if uid:
            self.c.current_user = e
            self.c.current_user_id = uid
            messagebox.showinfo("สำเร็จ", f"เข้าสู่ระบบ: {e}")
            self.c.show("HomeFrame")
        else:
            messagebox.showerror("ล้มเหลว", "อีเมลหรือรหัสผ่านไม่ถูกต้อง")

class SignupFrame(tk.Frame):
    def __init__(self, parent, c:App):
        super().__init__(parent, bg="white"); self.c=c
        tk.Label(self, text="Sign up", font=("Segoe UI",28,"bold"),
                 bg="white", fg="#1b4f82").pack(pady=(24,10))

        tk.Label(self, text="EMAIL", bg="white", anchor="w").pack(fill="x", padx=36)
        self.email=tk.StringVar()
        tk.Entry(self, textvariable=self.email, font=("Segoe UI",12))\
            .pack(fill="x", padx=36, pady=(0,14), ipady=8)

        tk.Label(self, text="PASSWORD", bg="white", anchor="w").pack(fill="x", padx=36)
        self.pwd=tk.StringVar()
        tk.Entry(self, textvariable=self.pwd, show="*", font=("Segoe UI",12))\
            .pack(fill="x", padx=36, pady=(0,14), ipady=8)

        tk.Label(self, text="CONFIRM PASSWORD", bg="white", anchor="w").pack(fill="x", padx=36)
        self.cfm=tk.StringVar()
        tk.Entry(self, textvariable=self.cfm, show="*", font=("Segoe UI",12))\
            .pack(fill="x", padx=36, pady=(0,18), ipady=8)

        btn={"bg":"#b9bfc8","fg":"#1f2a36","font":("Segoe UI",11,"bold"),"bd":0}
        tk.Button(self, text="CREATE ACCOUNT", width=18,
                  command=self.create, **btn).pack(pady=6, ipady=8)

        tk.Button(self, text="Already have an account? Log in",
                  bg="white", fg="#1b4f82",
                  bd=0, font=("Segoe UI",10, "underline"), cursor="hand2",
                  command=lambda:self.c.show("LoginFrame")).pack()

    def create(self):
        e = self.email.get().strip()
        p = self.pwd.get().strip()
        c = self.cfm.get().strip()
        if not e or not p or not c:
            messagebox.showwarning("แจ้งเตือน","กรุณากรอกข้อมูลให้ครบ"); return
        if "@" not in e:
            messagebox.showwarning("แจ้งเตือน","อีเมลไม่ถูกต้อง"); return
        if p != c:
            messagebox.showwarning("แจ้งเตือน","ยืนยันรหัสผ่านไม่ตรง"); return
        if not self.c.is_valid_password(p):
            messagebox.showwarning(
                "รูปแบบรหัสผ่านไม่ถูกต้อง",
                "รหัสผ่านต้อง 8-20 ตัว | a-z A-Z 0-9 และมีพิมพ์ใหญ่/เล็ก/ตัวเลข อย่างละอย่างน้อย 1"
            ); return
        try:
            self.c.db_create_user(e,p)
            messagebox.showinfo("สำเร็จ","สมัครสมาชิกสำเร็จ! กรุณาเข้าสู่ระบบ")
            self.c.show("LoginFrame")
        except sqlite3.IntegrityError:
            messagebox.showerror("ซ้ำ","อีเมลนี้ถูกใช้แล้ว")

class ForgotPasswordFrame(tk.Frame):
    def __init__(self, parent, c: 'App'):
        super().__init__(parent, bg="white"); self.c = c
        tk.Label(self, text="Forgot password", font=("Segoe UI", 24, "bold"),
                 bg="white", fg="#1b4f82").pack(pady=(24, 10))
        tk.Label(self, text="กรอกอีเมลที่ใช้สมัคร", bg="white", anchor="w").pack(fill="x", padx=36)
        self.email = tk.StringVar()
        tk.Entry(self, textvariable=self.email, font=("Segoe UI", 12))\
            .pack(fill="x", padx=36, pady=(0, 18), ipady=8)

        row = tk.Frame(self, bg="white"); row.pack(pady=6)
        btn = {"bg": "#b9bfc8", "fg": "#1f2a36", "font": ("Segoe UI", 11, "bold"), "bd": 0}
        tk.Button(row, text="ยืนยันอีเมล", width=14,
                  command=self.submit, **btn)\
            .pack(side="left", padx=8, ipady=6)
        tk.Button(row, text="กลับไป Log in", width=14,
                  command=lambda: self.c.show("LoginFrame"), **btn)\
            .pack(side="left", padx=8, ipady=6)

    def submit(self):
        email = self.email.get().strip()
        if not email:
            messagebox.showwarning("แจ้งเตือน", "กรุณากรอกอีเมล"); return
        if self.c.db_user_exists(email):
            self.c.reset_email = email
            messagebox.showinfo("ยืนยันสำเร็จ", "ยืนยันอีเมลเรียบร้อย กรุณาตั้งรหัสผ่านใหม่")
            self.c.show("ResetPasswordFrame")
        else:
            messagebox.showerror("ไม่พบอีเมล", "ไม่พบอีเมลนี้ในระบบ")

class ResetPasswordFrame(tk.Frame):
    def __init__(self, parent, c: 'App'):
        super().__init__(parent, bg="white"); self.c = c
        tk.Label(self, text="ตั้งรหัสผ่านใหม่", font=("Segoe UI", 24, "bold"),
                 bg="white", fg="#1b4f82").pack(pady=(24, 10))

        tk.Label(self, text="NEW PASSWORD", bg="white", anchor="w").pack(fill="x", padx=36)
        self.pw1 = tk.StringVar()
        tk.Entry(self, textvariable=self.pw1, show="*", font=("Segoe UI", 12))\
            .pack(fill="x", padx=36, pady=(0, 14), ipady=8)

        tk.Label(self, text="CONFIRM PASSWORD", bg="white", anchor="w").pack(fill="x", padx=36)
        self.pw2 = tk.StringVar()
        tk.Entry(self, textvariable=self.pw2, show="*", font=("Segoe UI", 12))\
            .pack(fill="x", padx=36, pady=(0, 20), ipady=8)

        row = tk.Frame(self, bg="white"); row.pack(pady=6)
        btn = {"bg": "#b9bfc8", "fg": "#1f2a36", "font": ("Segoe UI", 11, "bold"), "bd": 0}
        tk.Button(row, text="เปลี่ยนรหัสผ่าน", width=16,
                  command=self.reset, **btn)\
            .pack(side="left", padx=8, ipady=6)
        tk.Button(row, text="ยกเลิก", width=10,
                  command=lambda: self.c.show("LoginFrame"), **btn)\
            .pack(side="left", padx=8, ipady=6)

    def refresh(self):
        self.pw1.set(""); self.pw2.set("")

    def reset(self):
        if not self.c.reset_email:
            messagebox.showwarning("หมดอายุ", "กรุณายืนยันอีเมลใหม่อีกครั้ง")
            self.c.show("ForgotPasswordFrame"); return
        p1 = self.pw1.get().strip(); p2 = self.pw2.get().strip()
        if not p1 or not p2:
            messagebox.showwarning("แจ้งเตือน", "กรุณากรอกรหัสผ่านให้ครบ"); return
        if p1 != p2:
            messagebox.showwarning("ไม่ตรงกัน", "ยืนยันรหัสผ่านไม่ตรง"); return
        if not self.c.is_valid_password(p1):
            messagebox.showwarning("รูปแบบรหัสผ่านไม่ถูกต้อง",
                                   "รหัสผ่านต้อง 8-20 ตัว | a-z A-Z 0-9 และมีพิมพ์ใหญ่/เล็ก/ตัวเลข อย่างละอย่างน้อย 1")
            return
        self.c.db_set_password(self.c.reset_email, p1)
        self.c.reset_email = None
        messagebox.showinfo("สำเร็จ", "เปลี่ยนรหัสผ่านเรียบร้อย กรุณาเข้าสู่ระบบใหม่")
        self.c.show("LoginFrame")

# ---------- Frames: Shop ----------
class HomeFrame(tk.Frame):
    def __init__(self, parent, c:App):
        super().__init__(parent, bg="#e7ded3"); self.c=c

        wrap = tk.Frame(self, bg="#e7ded3"); wrap.pack(fill="both", expand=True, padx=12, pady=12)

        # ซ้าย: สินค้า (Scrollable)
        left = tk.Frame(wrap, bg="#e7ded3"); left.pack(side="left", fill="both", expand=True, padx=(12,8), pady=(8,8))
        self.scroll = ScrollableFrame(left, bg="#e7ded3")
        self.scroll.pack(fill="both", expand=True)
        self.grid_area = self.scroll.body

        # ขวา: แถบ Category
        right = tk.Frame(wrap, bg="#f1ece6", bd=1, relief="solid"); right.pack(side="right", fill="y", padx=(8,12), pady=(8,8))
        tk.Label(right, text="หมวดหมู่สินค้า", bg="#e7ded3", fg="#2d1c15",
                 font=("Segoe UI", 16, "bold")).pack(fill="x", pady=(6,6), padx=10)
        for cat in CATEGORIES:
            b = tk.Button(right, text=cat, anchor="w",
                          bg="#ffffff", fg="#2d1c15", bd=0, cursor="hand2",
                          font=("Segoe UI", 12, "bold"),
                          command=lambda cc=cat: self.set_category(cc))
            b.pack(fill="x", padx=10, pady=6, ipady=6)

        self.badge = tk.Label(left, text="", bg="#e7ded3", fg="#4b2f25", font=("Segoe UI", 12, "bold"))
        self.badge.pack(anchor="w", pady=(0,0))

    def set_category(self, cat):
        self.c.current_category = cat
        self.refresh()

    def refresh(self):
        for w in self.grid_area.winfo_children():
            w.destroy()

        prods = self.c.db_products_all(category=self.c.current_category)
        show_cat = self.c.current_category or "ทั้งหมด"
        self.badge.config(text=f"กำลังแสดง: {show_cat}")

        cols = 4
        PADX, PADY = 22, 18
        IMG_SIZE = (260, 320)

        if not prods:
            tk.Label(self.grid_area, text="(ไม่มีสินค้าในหมวดนี้)", bg="#e7ded3").grid(row=0, column=0, padx=10, pady=10, sticky="w")
            return

        for i, p in enumerate(prods):
            r, c = divmod(i, cols)
            card = tk.Frame(self.grid_area, bg="#e7ded3")
            card.grid(row=r, column=c, padx=PADX, pady=PADY, sticky="n")

            img_tk = self.c.product_image(p["img"], size=IMG_SIZE)
            tk.Label(card, image=img_tk, bg="#e7ded3").pack()
            card.img_tk = img_tk  # กัน GC

            tk.Label(card, text=p["name"], bg="#e7ded3", fg="#2d1c15",
                     font=("Segoe UI", 13, "bold")).pack(pady=6)
            tk.Label(card, text=f"ราคา: {fmt_money(p['price'])}", bg="#e7ded3").pack()
            if p.get("category"):
                tk.Label(card, text=f"หมวดหมู่: {p['category']}", bg="#e7ded3", fg="#5b463c", font=("Segoe UI", 9)).pack(pady=(2,0))

            tk.Button(card, text="ดูรายละเอียด", bg="#7a9cc6", fg="white", bd=0,
                      command=lambda prod=p: self.open_product(prod)).pack(ipady=4, ipadx=8)

    def open_product(self, prod):
        self.c.current_product = prod
        self.c.show("ProductFrame")

class ProductFrame(tk.Frame):
    def __init__(self, parent, c:App):
        super().__init__(parent, bg="#e7ded3"); self.c=c
        nav = tk.Frame(self, bg="#e7ded3"); nav.pack(anchor="w", padx=24, pady=(12,0))
        tk.Button(nav, text="⬅ ย้อนกลับ", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=c.go_back).pack(side="left")
        tk.Button(nav, text="หน้าหลัก", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=lambda:c.show("HomeFrame")).pack(side="left", padx=12)

        wrap = tk.Frame(self, bg="#e7ded3")
        wrap.pack(padx=24, pady=12, fill="both", expand=True)

        self.left = tk.Frame(wrap, bg="#e7ded3")
        self.left.pack(side="left", padx=10, pady=0, anchor="n")

        self.right = tk.Frame(wrap, bg="#e7ded3")
        self.right.pack(side="left", padx=40, fill="y", anchor="n")

        self.title = tk.Label(self.right, text="", bg="#e7ded3", fg="#4b2f25",
                              font=("Segoe UI",20,"bold"))
        self.price = tk.Label(self.right, text="", bg="#e7ded3", fg="#4b2f25",
                              font=("Segoe UI",12))
        self.title.pack(anchor="w"); self.price.pack(anchor="w", pady=(0,12))

        # ===== เลือกไซส์ =====
        tk.Label(self.right, text="เลือกไซส์", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",11,"bold")).pack(anchor="w")
        self.size_var = tk.StringVar(value=SIZES[1])
        self.size_row = tk.Frame(self.right, bg="#e7ded3")
        self.size_row.pack(anchor="w", pady=6)
        for i,s in enumerate(SIZES):
            tk.Radiobutton(self.size_row, text=s, value=s, variable=self.size_var,
                           indicatoron=False, width=4, bg="white")\
                .grid(row=i//3, column=i%3, padx=6, pady=6)

        # ===== กล่อง "เลือกเนื้อผ้า" (สำหรับสินค้าปกติ) =====
        self.fabric_section = tk.Frame(self.right, bg="#e7ded3")
        tk.Label(self.fabric_section, text="เลือกเนื้อผ้า", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",11,"bold")).pack(anchor="w")
        self.fabric_var = tk.StringVar(value=FABRICS[0])
        fab_row = tk.Frame(self.fabric_section, bg="#e7ded3"); fab_row.pack(anchor="w", pady=6)
        for i,f in enumerate(FABRICS):
            tk.Radiobutton(fab_row, text=f, value=f, variable=self.fabric_var,
                           indicatoron=False, width=8, bg="white")\
                .grid(row=0, column=i, padx=6)

        # ===== กล่อง "เลือกสีเสื้อ" (ใช้เฉพาะ scrubb) =====
        self.color_section = tk.Frame(self.right, bg="#e7ded3")
        tk.Label(self.color_section, text="เลือกสีเสื้อ", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",11,"bold")).pack(anchor="w")
        self.color_var = tk.StringVar(value="สีกรมท่า")
        colors = ["สีกรมท่า","สีม่วงเข้ม","สีม่วงอ่อน","สีเขียวเข้ม","สีเขียวอ่อน",
                  "สีฟ้าเข้ม","สีฟ้าอ่อน","สีแดง","สีเทา"]
        color_grid = tk.Frame(self.color_section, bg="#e7ded3"); color_grid.pack(anchor="w", pady=6)
        for i, col in enumerate(colors):
            tk.Radiobutton(color_grid, text=col, value=col, variable=self.color_var,
                           indicatoron=False, width=10, bg="white")\
                .grid(row=i//3, column=i%3, padx=6, pady=6)

        # ===== จำนวน =====
        self.qty_area = tk.Frame(self.right, bg="#e7ded3")
        self.qty = tk.IntVar(value=1)
        tk.Button(self.qty_area, text="-", width=3,
                  command=lambda:self._chg_qty(-1)).pack(side="left", padx=6)
        tk.Label(self.qty_area, textvariable=self.qty, width=3,
                 bg="#e7ded3").pack(side="left")
        tk.Button(self.qty_area, text="+", width=3,
                  command=lambda:self._chg_qty(1)).pack(side="left", padx=6)

        # ===== ปุ่ม ตะกร้า =====
        self.btn_add = tk.Button(self.right, text="เพิ่มลงในตะกร้า",
                                 bg="#637eb4", fg="white", bd=0,
                                 font=("Segoe UI",11,"bold"),
                                 command=self.add_to_cart)
        self.btn_cart = tk.Button(self.right, text="ไปตะกร้า",
                                  bg="#a0aecb", fg="white", bd=0,
                                  font=("Segoe UI",11,"bold"),
                                  command=lambda: self.c.show("CartFrame"))

        self.photo = tk.Label(self.left, bg="#e7ded3")
        self.photo.pack(anchor="n", pady=(0, 10))

    def _chg_qty(self, d):
        self.qty.set(max(1, self.qty.get()+d))

    def refresh(self):
        p = self.c.current_product
        if not p: return
        self.title.config(text=p.get("name",""))
        self.price.config(text=f"{fmt_money(p.get('price',0))}")
        img_tk = self.c.product_image(p.get("img",""), size=(360, 460))
        self.photo.configure(image=img_tk); self.photo.image = img_tk
        self.qty.set(1)

        # จัดลำดับใหม่: ไซส์ → เนื้อผ้า/สี → จำนวน → ปุ่ม
        for w in (self.fabric_section, self.color_section,
                  self.qty_area, self.btn_add, self.btn_cart):
            try:
                w.pack_forget()
            except:
                pass

        is_scrubb = str(p.get("code","")).lower() == "scrubb"
        if is_scrubb:
            self.color_var.set("สีกรมท่า")
            self.color_section.pack(anchor="w", pady=(10,0))
        else:
            self.fabric_var.set(FABRICS[0])
            self.fabric_section.pack(anchor="w", pady=(10,0))

        self.qty_area.pack(anchor="w", pady=10)
        self.btn_add.pack(pady=12, ipadx=10, ipady=4)
        self.btn_cart.pack(ipady=4)

    def add_to_cart(self):
        p = self.c.current_product
        is_scrubb = str(p.get("code","")).lower() == "scrubb"
        fabric_or_color = self.color_var.get() if is_scrubb else self.fabric_var.get()
        self.c.cart.append({
            "id": p["id"], "name": p["name"], "price": p["price"], "img": p["img"],
            "size": self.size_var.get(), "fabric": fabric_or_color, "qty": self.qty.get()
        })
        self.c.update_cart_badge()
        messagebox.showinfo("เพิ่มแล้ว", "เพิ่มสินค้าในตะกร้าเรียบร้อย!")

class CartFrame(tk.Frame):
    def __init__(self, parent, c:App):
        super().__init__(parent, bg="#e7ded3"); self.c=c

        nav_top = tk.Frame(self, bg="#e7ded3")
        nav_top.pack(anchor="w", padx=24, pady=(16, 0))
        tk.Button(nav_top, text="⬅ ย้อนกลับ", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=c.go_back).pack(side="left")
        tk.Button(nav_top, text="หน้าหลัก", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=lambda: c.show("HomeFrame")).pack(side="left", padx=12)

        wrap = tk.Frame(self, bg="#e7ded3"); wrap.pack(padx=24, pady=24, fill="both", expand=True)

        left = tk.Frame(wrap, bg="#e7ded3"); left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="ตะกร้า", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",18,"bold")).pack(anchor="w")

        self.scroll = ScrollableFrame(left, bg="#e7ded3")
        self.scroll.pack(fill="both", expand=True, pady=(6,0), padx=(0,20))
        self.list_area = self.scroll.body

        right = tk.Frame(wrap, bg="#e7ded3"); right.pack(side="left", fill="y", padx=20)
        tk.Label(right, text="สรุป", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",18,"bold")).pack(anchor="w")

        self.subtotal_var = tk.StringVar(value=fmt_money(0))
        self.total_var    = tk.StringVar(value=fmt_money(SHIP_FEE))

        info = tk.Frame(right, bg="#e7ded3"); info.pack(anchor="w", pady=8)
        tk.Label(info, text="ยอดรวมย่อย", bg="#e7ded3")\
            .grid(row=0, column=0, sticky="w", padx=(0,30))
        tk.Label(info, textvariable=self.subtotal_var, bg="#e7ded3")\
            .grid(row=0, column=1, sticky="e")
        tk.Label(info, text=f"ค่าธรรมเนียมการจัดส่งและดำเนินการ\nโดยประมาณ",
                 bg="#e7ded3")\
            .grid(row=1, column=0, sticky="w", pady=(8,0))
        tk.Label(info, text=f"{fmt_money(SHIP_FEE)}", bg="#e7ded3")\
            .grid(row=1, column=1, sticky="e", pady=(8,0))

        tk.Frame(right, bg="#bbb").pack(fill="x", pady=10, ipady=1)

        sum_row = tk.Frame(right, bg="#e7ded3"); sum_row.pack(anchor="w")
        tk.Label(sum_row, text="ยอดรวม (ยังไม่รวม VAT)", bg="#e7ded3",
                 fg="#4b2f25", font=("Segoe UI",12,"bold"))\
            .grid(row=0, column=0, sticky="w", padx=(0,30))
        tk.Label(sum_row, textvariable=self.total_var, bg="#e7ded3",
                 fg="#4b2f25", font=("Segoe UI",12,"bold"))\
            .grid(row=0, column=1, sticky="e")

        tk.Button(right, text="เช็คเอาท์", bg="#6c84c3", fg="white", bd=0,
                  font=("Segoe UI",12,"bold"),
                  command=self.goto_checkout)\
            .pack(pady=16, ipadx=18, ipady=8)

    def refresh(self):
        for w in self.list_area.winfo_children(): w.destroy()
        subtotal = 0
        if not self.c.cart:
            tk.Label(self.list_area, text="(ยังไม่มีสินค้าในตะกร้า)",
                     bg="#e7ded3").pack(anchor="w")
        else:
            for it in self.c.cart:
                row = tk.Frame(self.list_area, bg="#e7ded3"); row.pack(fill="x", pady=8)
                img_tk = self.c.product_image(it["img"], size=(90,110))
                tk.Label(row, image=img_tk, bg="#e7ded3").pack(side="left"); row.img_tk = img_tk
                text = f"{it['name']}\nเนื้อผ้า: {it['fabric']} | ไซส์: {it['size']}\nจำนวน: {it['qty']}"
                tk.Label(row, text=text, bg="#e7ded3", justify="left").pack(side="left", padx=14)
                price = tk.Frame(row, bg="#e7ded3"); price.pack(side="right")
                tk.Label(price, text=f"{fmt_money(it['price']*it['qty'])}",
                         bg="#e7ded3", fg="#4b2f25",
                         font=("Segoe UI",11,"bold")).pack()
                tk.Button(price, text="ลบ",
                          command=lambda _it=it: self.remove(_it)).pack(pady=6)
                subtotal += it["price"]*it["qty"]
        self.subtotal_var.set(fmt_money(subtotal))
        self.total_var.set(fmt_money(subtotal + SHIP_FEE))

    def remove(self, item):
        self.c.cart.remove(item); self.c.update_cart_badge(); self.refresh()

    def goto_checkout(self):
        if not self.c.cart:
            messagebox.showwarning("แจ้งเตือน", "ยังไม่มีสินค้าในตะกร้า"); return
        self.c.show("CheckoutFrame")

# ---------- Checkout ----------
class CheckoutFrame(tk.Frame):
    def __init__(self, parent, c:App):
        super().__init__(parent, bg="#e7ded3"); self.c=c

        # state ของ QR
        self.qr_paid = False
        self.slip_path = ""

        nav_top = tk.Frame(self, bg="#e7ded3"); nav_top.pack(anchor="w", padx=24, pady=(16,0))
        tk.Button(nav_top, text="⬅ กลับตะกร้า", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=lambda:c.show("CartFrame")).pack(side="left")
        tk.Button(nav_top, text="ย้อนกลับ", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=c.go_back).pack(side="left", padx=12)
        tk.Button(nav_top, text="หน้าหลัก", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=lambda:c.show("HomeFrame")).pack(side="left", padx=12)

        wrap = tk.Frame(self, bg="#e7ded3"); wrap.pack(padx=24, pady=12, fill="both", expand=True)

        # ---------------- LEFT ----------------
        left = tk.Frame(wrap, bg="#e7ded3"); left.pack(side="left", fill="both", expand=True, padx=(0,24))
        tk.Label(left, text="การส่งมอบ", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",18,"bold")).pack(anchor="w")

        form = tk.Frame(left, bg="#e7ded3"); form.pack(anchor="w", pady=(8,16), fill="x")
        self.fn = tk.StringVar(); self.ln = tk.StringVar()
        self.addr = tk.StringVar(); self.tel = tk.StringVar()
        def entry(label, var):
            tk.Label(form, text=label, bg="#e7ded3", anchor="w").pack(fill="x")
            tk.Entry(form, textvariable=var, font=("Segoe UI",11))\
                .pack(fill="x", ipady=8, pady=(0,8))
        entry("ชื่อ *", self.fn); entry("นามสกุล *", self.ln)
        entry("ที่อยู่ *", self.addr); entry("หมายเลขโทรศัพท์ *", self.tel)

        tk.Label(left, text="การชำระเงิน", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",18,"bold")).pack(anchor="w", pady=(6,0))
        tk.Label(left, text="คุณต้องการชำระเงินอย่างไร", bg="#e7ded3")\
            .pack(anchor="w")
        pay_row = tk.Frame(left, bg="#e7ded3"); pay_row.pack(anchor="w", pady=8)
        self.pay_method = tk.StringVar(value="cod")
        tk.Radiobutton(pay_row, text="ชำระเงินปลายทาง",
                       variable=self.pay_method, value="cod",
                       indicatoron=False, bg="#c7cbd3", width=18)\
            .pack(side="left", padx=6)
        tk.Radiobutton(pay_row, text="บัตรเครดิตหรือเดบิต",
                       variable=self.pay_method, value="card",
                       indicatoron=False, bg="#c7cbd3", width=20)\
            .pack(side="left", padx=6)
        tk.Radiobutton(pay_row, text="สแกน QR",
                       variable=self.pay_method, value="qr",
                       indicatoron=False, bg="#c7cbd3", width=14)\
            .pack(side="left", padx=6)

        # ----- CARD SECTION -----
        card = tk.Frame(left, bg="#e7ded3"); card.pack(anchor="w", fill="x")
        self.card_name = tk.StringVar(); self.card_no = tk.StringVar()
        self.card_exp  = tk.StringVar(); self.card_cvv = tk.StringVar()
        def card_entry(label, var, w=30):
            row = tk.Frame(card, bg="#e7ded3"); row.pack(fill="x", pady=4)
            tk.Label(row, text=label, bg="#e7ded3", width=15, anchor="w").pack(side="left")
            tk.Entry(row, textvariable=var, font=("Segoe UI",11), width=w).pack(side="left", fill="x", expand=True)
        tk.Label(card, text="ป้อนรายละเอียดการชำระเงินของคุณ:", bg="#e7ded3").pack(anchor="w", pady=(8,0))
        card_entry("ชื่อบนบัตร", self.card_name)
        card_entry("หมายเลขบัตร", self.card_no)
        row = tk.Frame(card, bg="#e7ded3"); row.pack(fill="x", pady=4)
        tk.Label(row, text="MM/YY", bg="#e7ded3", width=15, anchor="w").pack(side="left")
        tk.Entry(row, textvariable=self.card_exp, font=("Segoe UI",11), width=10).pack(side="left")
        tk.Label(row, text="รหัสความปลอดภัย", bg="#e7ded3", width=18, anchor="w").pack(side="left", padx=(12,0))
        tk.Entry(row, textvariable=self.card_cvv, font=("Segoe UI",11), width=10, show="*").pack(side="left")

        # ----- QR SECTION -----
        qr = tk.Frame(left, bg="#e7ded3"); qr.pack(anchor="w", fill="x", pady=(10,0))
        tk.Label(qr, text="ชำระเงินผ่านการสแกน QR (แนบสลิปหลังชำระเงิน)", bg="#e7ded3", fg="#2d1c15").pack(anchor="w")
        self.qr_btn = tk.Button(qr, text="สแกน/ชำระเงินด้วย QR", bg="#5b7fc0", fg="white",
                                bd=0, padx=12, pady=6, cursor="hand2",
                                command=self.open_qr_window)
        self.qr_btn.pack(anchor="w", pady=(6,4))
        slip_row = tk.Frame(qr, bg="#e7ded3"); slip_row.pack(anchor="w", pady=(4,0))
        self.slip_label = tk.Label(slip_row, text="สลิป: (ยังไม่อัปโหลด)", bg="#e7ded3", fg="#6b5e55")
        self.slip_label.pack(side="left")
        tk.Button(slip_row, text="อัปโหลดสลิป...", bg="#9aa9cf", fg="white", bd=0,
                  cursor="hand2", command=self.upload_slip).pack(side="left", padx=8)
        self.qr_status = tk.Label(qr, text="สถานะ: ยังไม่ยืนยันการชำระ", bg="#e7ded3", fg="#a33")
        self.qr_status.pack(anchor="w", pady=(4,0))

        def toggle_sections(*_):
            mode = self.pay_method.get()
            state_card = "normal" if mode=="card" else "disabled"
            for w in card.winfo_children():
                try: w.configure(state=state_card)
                except: pass
            state_qr = "normal" if mode=="qr" else "disabled"
            for w in [self.qr_btn, self.slip_label]:
                try: w.configure(state=state_qr)
                except: pass
            for w in slip_row.winfo_children():
                try: w.configure(state=state_qr)
                except: pass
        self.pay_method.trace_add("write", toggle_sections)
        toggle_sections()

        # ---------------- RIGHT : SUMMARY ----------------
        right = tk.Frame(wrap, bg="#e7ded3"); right.pack(side="left", fill="y")
        tk.Label(right, text="สรุป", bg="#e7ded3", fg="#4b2f25",
                 font=("Segoe UI",18,"bold")).pack(anchor="w")

        self.subtotal_var = tk.StringVar(value=fmt_money(0))
        self.vat_var      = tk.StringVar(value=fmt_money(0))   # แสดง VAT บรรทัดใหม่
        self.total_var    = tk.StringVar(value=fmt_money(SHIP_FEE))

        info = tk.Frame(right, bg="#e7ded3"); info.pack(anchor="w", pady=8)
        tk.Label(info, text="ยอดรวมย่อย", bg="#e7ded3")\
            .grid(row=0, column=0, sticky="w", padx=(0,30))
        tk.Label(info, textvariable=self.subtotal_var, bg="#e7ded3")\
            .grid(row=0, column=1, sticky="e")

        tk.Label(info, text="ค่าธรรมเนียมการจัดส่งและดำเนินการ\nโดยประมาณ",
                 bg="#e7ded3").grid(row=1, column=0, sticky="w", pady=(8,0))
        tk.Label(info, text=f"{fmt_money(SHIP_FEE)}", bg="#e7ded3")\
            .grid(row=1, column=1, sticky="e", pady=(8,0))

        # ===== VAT 7% =====
        tk.Label(info, text="ภาษีมูลค่าเพิ่ม (VAT 7%)", bg="#e7ded3")\
            .grid(row=2, column=0, sticky="w", pady=(8,0))
        tk.Label(info, textvariable=self.vat_var, bg="#e7ded3")\
            .grid(row=2, column=1, sticky="e", pady=(8,0))

        tk.Frame(right, bg="#bbb").pack(fill="x", pady=10, ipady=1)

        sum_row = tk.Frame(right, bg="#e7ded3"); sum_row.pack(anchor="w")
        tk.Label(sum_row, text="ยอดรวม (รวม VAT 7%)", bg="#e7ded3",
                 fg="#4b2f25", font=("Segoe UI",12,"bold"))\
            .grid(row=0, column=0, sticky="w", padx=(0,30))
        tk.Label(sum_row, textvariable=self.total_var, bg="#e7ded3",
                 fg="#4b2f25", font=("Segoe UI",12,"bold"))\
            .grid(row=0, column=1, sticky="e")

        tk.Button(right, text="สั่งซื้อ", bg="#6c84c3", fg="white", bd=0,
                  font=("Segoe UI",12,"bold"),
                  command=self.place_order)\
            .pack(pady=16, ipadx=18, ipady=8)

    def refresh(self):
        # รีเซ็ตสถานะ QR/Slip เมื่อเข้าหน้านี้ใหม่
        self.qr_paid = False
        self.slip_path = ""
        self.slip_label.config(text="สลิป: (ยังไม่อัปโหลด)", fg="#6b5e55")
        self.qr_status.config(text="สถานะ: ยังไม่ยืนยันการชำระ", fg="#a33")

        subtotal = sum(it["price"]*it["qty"] for it in self.c.cart)
        ship_fee = SHIP_FEE
        vat = round((subtotal + ship_fee) * 0.07)   # คิด VAT 7%
        total = subtotal + ship_fee + vat

        self.subtotal_var.set(fmt_money(subtotal))
        self.vat_var.set(fmt_money(vat))
        self.total_var.set(fmt_money(total))

    # ----- QR Window -----
    def open_qr_window(self):
        subtotal = sum(it["price"]*it["qty"] for it in self.c.cart)
        ship_fee = SHIP_FEE
        vat = round((subtotal + ship_fee) * 0.07)
        total = subtotal + ship_fee + vat

        win = tk.Toplevel(self)
        win.title("ชำระเงินด้วย QR")
        win.configure(bg="white")
        win.geometry("460x620+180+120"); win.resizable(False, False)
        win.transient(self); win.grab_set()

        tk.Label(win, text="สแกนเพื่อชำระ", bg="white", fg="#222",
                 font=("Segoe UI",18,"bold")).pack(pady=(16,6))
        tk.Label(win, text=f"ยอดที่ต้องชำระ (รวม VAT): {fmt_money(total)}",
                 bg="white", fg="#333", font=("Segoe UI",12)).pack()

        box = tk.Frame(win, bg="white"); box.pack(pady=16)
        try:
            qr_img = Image.open("qr.png").convert("RGB").resize((320, 320))
        except:
            qr_img = Image.new("RGB", (320,320), "#ffffff")
            d = ImageDraw.Draw(qr_img)
            d.rectangle([0,0,319,319], outline="#222", width=3)
            d.text((88,150), "QR CODE", fill="#444")
        tk_qr = ImageTk.PhotoImage(qr_img)
        lbl_qr = tk.Label(box, image=tk_qr, bg="white"); lbl_qr.image = tk_qr
        lbl_qr.pack()

        tk.Label(win, text="* หลังสแกนแล้ว โปรดกดปุ่มด้านล่าง และแนบสลิปในหน้าหลักการชำระเงิน",
                 bg="white", fg="#666").pack(pady=(6,0))

        def confirm_paid():
            self.qr_paid = True
            self.qr_status.config(text="สถานะ: ยืนยันว่าโอนแล้ว (กรุณาอัปโหลดสลิป)", fg="#2b7a34")
            messagebox.showinfo("ยืนยัน","ทำเครื่องหมายว่าโอนแล้ว\nกรุณาอัปโหลดสลิปก่อนกดสั่งซื้อ")
            try: win.grab_release()
            except: pass
            win.destroy()

        tk.Button(win, text="ชำระเงินเรียบร้อยแล้ว",
                  bg="#2f9150", fg="white", bd=0, font=("Segoe UI",12,"bold"),
                  padx=14, pady=8, cursor="hand2",
                  command=confirm_paid).pack(pady=16)
        tk.Button(win, text="ปิด", bg="#c7ccd4", fg="#1a1a1a", bd=0,
                  padx=10, pady=6, cursor="hand2",
                  command=lambda: (win.grab_release(), win.destroy())).pack()

    def upload_slip(self):
        f = filedialog.askopenfilename(
            title="เลือกไฟล์สลิปโอนเงิน",
            filetypes=[("Image files","*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.webp"), ("All files","*.*")]
        )
        if f:
            self.slip_path = f
            base = os.path.basename(f)
            self.slip_label.config(text=f"สลิป: {base}", fg="#214e2b")

    def place_order(self):
        # ตรวจข้อมูลส่งมอบ
        if not self.fn.get().strip() or not self.ln.get().strip() \
           or not self.addr.get().strip() or not self.tel.get().strip():
            messagebox.showwarning("แจ้งเตือน", "กรุณากรอกข้อมูลการส่งมอบให้ครบ"); return

        mode = self.pay_method.get()
        if mode=="card":
            if not (self.card_name.get().strip() and self.card_no.get().strip()
                    and self.card_exp.get().strip() and self.card_cvv.get().strip()):
                messagebox.showwarning("แจ้งเตือน", "กรุณากรอกข้อมูลบัตรให้ครบ"); return
        elif mode=="qr":
            if not self.qr_paid:
                messagebox.showwarning("ยังไม่ยืนยัน", "กรุณาเปิดหน้าต่าง QR แล้วกด 'ชำระเงินเรียบร้อยแล้ว'"); return
            if not self.slip_path:
                messagebox.showwarning("ไม่มีสลิป", "กรุณาอัปโหลดสลิปการโอนก่อนสั่งซื้อ"); return

        if not self.c.current_user_id:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเข้าสู่ระบบก่อนทำการสั่งซื้อ"); return
        if not self.c.cart:
            messagebox.showwarning("แจ้งเตือน", "ยังไม่มีสินค้าในตะกร้า"); return

        shipping = {"first_name": self.fn.get().strip(), "last_name": self.ln.get().strip(),
                    "address": self.addr.get().strip(), "phone": self.tel.get().strip()}
        pay_method = mode

        subtotal = sum(it["price"]*it["qty"] for it in self.c.cart)
        ship_fee = SHIP_FEE
        vat = int(round((subtotal + ship_fee) * 0.07))
        total = subtotal + ship_fee + vat

        cur = self.c.conn.cursor()
        cur.execute("""
            INSERT INTO orders(user_id, first_name, last_name, address, phone,
                               pay_method, subtotal, ship_fee, total, slip_path, created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """, (self.c.current_user_id,
              shipping["first_name"], shipping["last_name"],
              shipping["address"], shipping["phone"],
              pay_method, subtotal, ship_fee, total,
              (self.slip_path if pay_method=="qr" else None),
              datetime.datetime.now().isoformat()))
        order_id = cur.lastrowid
        for it in self.c.cart:
            cur.execute("""
                INSERT INTO order_items(order_id, product_id, name, size, fabric, qty, price)
                VALUES(?,?,?,?,?,?,?)
            """, (order_id, it["id"], it["name"], it["size"], it["fabric"], it["qty"], it["price"]))
        self.c.conn.commit()

        items_copy = [dict(it) for it in self.c.cart]
        self.c.cart.clear(); self.c.update_cart_badge()
        now = datetime.datetime.now()
        date_str = now.strftime("%d/%m/%Y")
        time_str = now.strftime("%H:%M:%S")

        from __main__ import ReceiptWindow
        ReceiptWindow(self.c, order_id, items_copy,
              subtotal, ship_fee, vat, total,
              date_str, time_str)

# ---------- Frame: บัญชีผู้ใช้ (แสดงรูปโปรไฟล์ + ออเดอร์ของฉัน) ----------
class AccountFrame(tk.Frame):
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#e7ded3"); self.c=c
        self._avatar_path_local = ""   # เก็บไฟล์ที่เพิ่งเลือก (ยังไม่บันทึก)
        self._avatar_tk = None         # กันภาพถูก GC

        nav = tk.Frame(self, bg="#e7ded3"); nav.pack(anchor="w", padx=24, pady=(16,0))
        tk.Button(nav, text="⬅ ย้อนกลับ", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=c.go_back).pack(side="left")
        tk.Button(nav, text="หน้าหลัก", bd=0, bg="#e7ded3", fg="#1f3a5f",
                  command=lambda:c.show("HomeFrame")).pack(side="left", padx=12)

        wrap = tk.Frame(self, bg="#e7ded3"); wrap.pack(fill="both", expand=True, padx=24, pady=16)

        # ------- ซ้าย: การ์ดโปรไฟล์ + รูป -------
        left = tk.Frame(wrap, bg="#f3efe9", bd=1, relief="solid")
        left.pack(side="left", fill="y", padx=(0,16))
        tk.Label(left, text="โปรไฟล์", bg="#f3efe9", fg="#3a2b23",
                 font=("Segoe UI",16,"bold")).pack(anchor="w", padx=16, pady=(12,8))

        # พรีวิวรูปโปรไฟล์
        self.preview = tk.Label(left, bg="#f3efe9")
        self.preview.pack(padx=16, pady=(0,8))

        # ปุ่มเลือกภาพ
        tk.Button(left, text="เลือกภาพ...", bg="#6f89c1", fg="white", bd=0,
                  command=self.pick_avatar).pack(padx=16, pady=(0,10), ipadx=10, ipady=4)

        # ฟอร์มข้อมูล
        self.full = tk.StringVar()
        self.phone = tk.StringVar()
        self.email = tk.StringVar()
        self.avatar_path = tk.StringVar()  # แสดง path ที่จะบันทึก

        def field(lbl, var, readonly=False):
            row = tk.Frame(left, bg="#f3efe9"); row.pack(fill="x", padx=12, pady=6)
            tk.Label(row, text=lbl, bg="#f3efe9", width=12, anchor="w").pack(side="left")
            ent = tk.Entry(row, textvariable=var)
            if readonly: ent.config(state="readonly")
            ent.pack(side="left", fill="x", expand=True)
            return ent

        field("ชื่อ-สกุล", self.full)
        field("โทรศัพท์", self.phone)
        field("อีเมล", self.email, readonly=True)

        rowp = tk.Frame(left, bg="#f3efe9"); rowp.pack(fill="x", padx=12, pady=6)
        tk.Label(rowp, text="รูปโปรไฟล์", bg="#f3efe9", width=12, anchor="w").pack(side="left")
        tk.Entry(rowp, textvariable=self.avatar_path).pack(side="left", fill="x", expand=True)
        tk.Button(rowp, text="บราวซ์...", command=self.pick_avatar).pack(side="left", padx=6)

        tk.Button(left, text="บันทึก", bg="#6f89c1", fg="white", bd=0,
                  command=self.save).pack(padx=12, pady=12, ipadx=8, ipady=4)
        tk.Button(left, text="ออกจากระบบ", bg="#a54747", fg="white", bd=0,
                  command=self.logout).pack(padx=12, pady=(0,12), ipadx=8, ipady=4)

        # ------- ขวา: ออเดอร์ล่าสุด -------
        right = tk.Frame(wrap, bg="#e7ded3"); right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="ออเดอร์ล่าสุดของฉัน", bg="#e7ded3",
                 fg="#3a2b23", font=("Segoe UI",16,"bold")).pack(anchor="w")
        self.tree = ttk.Treeview(
            right,
            columns=("id","date","total","items"),
            show="headings",
            height=14
        )
        self.tree.heading("id", text="Order ID"); self.tree.column("id", width=90, anchor="center")
        self.tree.heading("date", text="วันที่");    self.tree.column("date", width=140, anchor="center")
        self.tree.heading("total", text="ยอดรวม");  self.tree.column("total", width=120, anchor="e")
        self.tree.heading("items", text="รายการ"); self.tree.column("items", width=600, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=(6,0))

    # ---------- utils รูปโปรไฟล์ ----------
    def _default_avatar(self, size=140):
        """สร้างรูป avatar เริ่มต้นแบบเรียบง่าย"""
        img = Image.new("RGBA", (size, size), (0,0,0,0))
        d = ImageDraw.Draw(img)
        d.ellipse((0,0,size,size), fill="#d6d6d6")
        d.ellipse((size*0.28, size*0.18, size*0.72, size*0.62), fill="#efefef")   # หน้า
        d.ellipse((size*0.18, size*0.50, size*0.82, size*0.95), fill="#efefef")   # ไหล่
        return img

    def _load_avatar_preview(self, path:str, size=140):
        """โหลดรูปจาก path ถ้าไม่สำเร็จใช้รูป default แล้วแสดงใน self.preview"""
        try:
            if path and os.path.exists(path):
                img = Image.open(path).convert("RGBA").resize((size,size))
            else:
                img = self._default_avatar(size)
        except Exception:
            img = self._default_avatar(size)
        self._avatar_tk = ImageTk.PhotoImage(img)
        self.preview.config(image=self._avatar_tk)

    # ---------- events ----------
    def pick_avatar(self):
        f = filedialog.askopenfilename(
            title="เลือกภาพโปรไฟล์",
            filetypes=[("Image files","*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.webp"), ("All files","*.*")]
        )
        if f:
            self._avatar_path_local = f
            self.avatar_path.set(f)
            self._load_avatar_preview(f)

    def refresh(self):
        if not self.c.current_user_id:
            self.full.set(""); self.phone.set(""); self.email.set(""); self.avatar_path.set("")
            self._load_avatar_preview("")  # default avatar
            return

        prof = self.c.db_get_user_profile(self.c.current_user_id)
        if prof:
            self.email.set(prof["email"] or "")
            self.full.set(prof["full_name"] or "")
            self.phone.set(prof["phone"] or "")
            self.avatar_path.set(prof["avatar_path"] or "")

        # ถ้าเพิ่งเลือกไฟล์ไว้ ให้ใช้ไฟล์นั้นแสดงก่อน; ไม่งั้นใช้ของที่บันทึกใน DB
        path = self._avatar_path_local or self.avatar_path.get()
        self._load_avatar_preview(path)

        # โหลดออเดอร์ของ user นี้ (แสดงเนื้อผ้า + ไซส์)
        self.tree.delete(*self.tree.get_children())
        cur = self.c.conn.cursor()
        cur.execute("""
            SELECT  o.id, o.created_at, o.total,
                    IFNULL(x.items_text,'')
            FROM orders o
            LEFT JOIN (
                SELECT order_id,
                       GROUP_CONCAT(
                         name || ' (' || fabric || '/' || size || ') x' || qty,
                         ' | '
                       ) AS items_text
                FROM order_items
                GROUP BY order_id
            ) x ON x.order_id = o.id
            WHERE o.user_id=?
            ORDER BY o.id DESC LIMIT 50
        """, (self.c.current_user_id,))
        for oid, ts, tot, items in cur.fetchall():
            self.tree.insert(
                "", "end",
                values=(oid, ts[:19].replace("T"," "), fmt_money(tot), items)
            )

    def save(self):
        if not self.c.current_user_id: return
        # ถ้าเลือกไฟล์ใหม่ ยังไม่กดบันทึก -> ให้บันทึก path ใหม่นี้
        path_to_save = self._avatar_path_local or self.avatar_path.get()
        self.c.db_update_user_profile(
            self.c.current_user_id,
            self.full.get().strip(),
            self.phone.get().strip(),
            path_to_save.strip(),
        )
        self._avatar_path_local = ""   # เคลียร์สถานะเลือกใหม่
        messagebox.showinfo("บันทึกแล้ว","อัปเดตโปรไฟล์สำเร็จ!")

    def logout(self):
        if messagebox.askyesno("ออกจากระบบ", "คุณต้องการออกจากระบบหรือไม่?"):
            # ล้างสถานะผู้ใช้และตะกร้า
            self.c.current_user = None
            self.c.current_user_id = None
            self.c.cart.clear()
            self.c.update_cart_badge()
            self.c.history.clear()
            # กลับไปหน้า Log in
            self.c.show("LoginFrame")

# ---------- ใบเสร็จ / Receipt Window ----------
class ReceiptWindow(tk.Toplevel):
    def __init__(self, c:'App', order_id:int, items:list,
                 subtotal:float, ship_fee:float, vat:int, total:float,
                 date_str:str, time_str:str):
        super().__init__(c); self.c=c
        self.order_id = order_id
        self.items = items
        self.subtotal = subtotal
        self.ship_fee = ship_fee
        self.vat = vat
        self.total = total
        self.date_str = date_str
        self.time_str = time_str

        self.title(f"ใบเสร็จ #{order_id}"); self.configure(bg="white")
        self.geometry("680x620+200+120"); self.resizable(False, False)
        tk.Label(self, text=f"ใบเสร็จรับเงิน / RECEIPT\nOrder #{order_id}", bg="white",
                 font=("Segoe UI", 16, "bold")).pack(pady=(14,6))
        area = tk.Frame(self, bg="white"); area.pack(fill="both", expand=True, padx=16, pady=8)

        cols = ("name","qty","price","sum")
        tree = ttk.Treeview(area, columns=cols, show="headings", height=14)
        for k, txt, w, anc in [
            ("name","สินค้า",360,"w"),
            ("qty","จำนวน",80,"center"),
            ("price","ราคา/หน่วย",100,"e"),
            ("sum","รวม",100,"e")
        ]:
            tree.heading(k, text=txt); tree.column(k, width=w, anchor=anc)
        tree.pack(fill="both", expand=True)
        for it in items:
            s = it["price"]*it["qty"]
            tree.insert(
                "", "end",
                values=(
                    f"{it['name']} ({it['fabric']} / {it['size']})",
                    it["qty"],
                    fmt_money(it["price"]),
                    fmt_money(s)
                )
            )

        sums = tk.Frame(self, bg="white"); sums.pack(fill="x", padx=16, pady=6)
        def row(lbl, val):
            r = tk.Frame(sums, bg="white"); r.pack(anchor="e")
            tk.Label(r, text=lbl, bg="white").pack(side="left")
            tk.Label(r, text=val, bg="white", font=("Segoe UI",10,"bold")).pack(side="left", padx=(8,0))
        row("ยอดรวมย่อย:", fmt_money(subtotal))
        row("ค่าจัดส่ง:", fmt_money(ship_fee))
        row("VAT 7%:", fmt_money(vat))
        row("ยอดสุทธิ:", fmt_money(total))

        # ปุ่มบันทึก/เปิดใบเสร็จเป็น PDF
        tk.Button(self, text="บันทึก/เปิดใบเสร็จ (PDF)",
                  bg="#6c84c3", fg="white", bd=0,
                  command=self.export_pdf).pack(pady=(6,4), ipadx=8, ipady=4)

        tk.Button(self, text="ปิด", bg="#c7ccd4", bd=0, command=self.destroy).pack(pady=10)

    def export_pdf(self):
        # สร้างรูปใบเสร็จด้วย Pillow แล้วเซฟเป็น PDF
        img_w, img_h = 800, 1400
        img = Image.new("RGB", (img_w, img_h), "white")
        d = ImageDraw.Draw(img)

        # helper เลือกฟอนต์
        def get_font(size, bold=False):
            """
            เลือกฟอนต์ที่รองรับภาษาไทย
            ให้ลอง THSarabunNew → Tahoma → Arial ตามลำดับ
            """
            if bold:
                candidates = [
                    "THSarabunNew Bold.ttf",
                    "THSarabunNewBold.ttf",
                    "tahomabd.ttf",        # Tahoma Bold (ถ้ามี)
                    "arialbd.ttf",
                ]
            else:
                candidates = [
                    "THSarabunNew.ttf",
                    "tahoma.ttf",
                    "arial.ttf",
                ]

            for fname in candidates:
                try:
                    return ImageFont.truetype(fname, size)
                except Exception:
                    continue

            return ImageFont.load_default()

        def center_text(text, y, font, fill="black"):
            w = d.textlength(text, font=font)
            x = (img_w - w) // 2
            d.text((x, y), text, font=font, fill=fill)

        def right_text(text, y, font, fill="black", margin=80):
            w = d.textlength(text, font=font)
            x = img_w - margin - w
            d.text((x, y), text, font=font, fill=fill)

        f_title = get_font(48, bold=True)
        f_h1 = get_font(32, bold=True)
        f_h2 = get_font(26, bold=True)
        f_text = get_font(24, bold=False)
        f_bold = get_font(24, bold=True)

        y = 60
        # หัวใบเสร็จ
        center_text("RECEIPT", y, f_title)
        y += 60

        # ==== แทรกรูปโลโก้ เหนือคำว่า "ร้านตัดเสื้อถนอม" ====
        try:
            logo = Image.open("receipt_logo.png").convert("RGBA")  # ชื่อไฟล์รูป
            max_w, max_h = 260, 120   # จำกัดขนาดรูป
            w, h = logo.size
            scale = min(max_w / w, max_h / h, 1.0)
            new_size = (int(w * scale), int(h * scale))
            logo = logo.resize(new_size, Image.LANCZOS)

            lx = (img_w - new_size[0]) // 2  # จัดให้อยู่กึ่งกลาง
            img.paste(logo, (lx, y), logo)
            y += new_size[1] + 20
        except Exception:
            y += 10

        # ชื่อร้านและข้อมูลด้านล่าง
        center_text("ร้านตัดเสื้อถนอม", y, f_h1); y += 34
        center_text("365 หมู่ที่ 12 ตำบล ศิลา อำเภอ เมืองขอนแก่น", y, f_text); y += 26
        center_text("จังหวัด ขอนแก่น รหัสไปรษณีย์ 40000", y, f_text); y += 26
        center_text("open 9.00 - 17.00 น.", y, f_text); y += 26
        center_text("Tel: 089-841-9053", y, f_text); y += 40

        # เส้นคั่น
        d.line((60, y, img_w-60, y), fill="black", width=2); y += 20

        # วันที่ / เวลา / เลขใบเสร็จ
        center_text("รายการสินค้า", y, f_h2); y += 34
        d.text((80, y), f"Date: {self.date_str}", font=f_text, fill="black"); y += 26
        d.text((80, y), f"Time: {self.time_str}", font=f_text, fill="black"); y += 26
        d.text((80, y), f"Receipt order: {self.order_id}", font=f_text, fill="black"); y += 34

        d.line((60, y, img_w-60, y), fill="black", width=2); y += 20

        # สินค้า
        y_items = y
        for it in self.items:
            name = f"{it['name']} ({it['fabric']}/{it['size']})"
            price = fmt_money(it['price'] * it['qty'])
            d.text((80, y_items), name, font=f_text, fill="black")
            right_text(price, y_items, f_text)
            y_items += 28

        y = max(y_items + 30, y_items)

        # Subtotal / ship / VAT / Total
        d.text((80, y), "Subtotal:", font=f_bold, fill="black")
        right_text(fmt_money(self.subtotal), y, f_bold); y += 34

        d.line((60, y, img_w-60, y), fill="black", width=2); y += 16

        d.text((80, y), "การจัดส่ง:", font=f_text, fill="black")
        right_text(fmt_money(self.ship_fee), y, f_text); y += 24

        d.text((80, y), "VAT 7%:", font=f_text, fill="black")
        right_text(fmt_money(self.vat), y, f_text); y += 30

        d.text((80, y), "Total:", font=f_h2, fill="black")
        right_text(fmt_money(self.total), y, f_h2); y += 60

        center_text("Thank you for shopping with us", y, f_text)

        # ให้ผู้ใช้เลือกที่เซฟไฟล์ PDF
        pdf_path = filedialog.asksaveasfilename(
            title="บันทึกใบเสร็จเป็น PDF",
            defaultextension=".pdf",
            filetypes=[("PDF files","*.pdf")],
            initialfile=f"receipt_{self.order_id}.pdf"
        )
        if not pdf_path:
            return

        # เซฟเป็น PDF
        try:
            img.save(pdf_path, "PDF", resolution=100.0)
            messagebox.showinfo("สำเร็จ", f"บันทึกใบเสร็จแล้ว:\n{pdf_path}")
            try:
                os.startfile(pdf_path)
            except Exception:
                pass
        except Exception as e:
            messagebox.showerror("ผิดพลาด", f"ไม่สามารถบันทึก PDF ได้:\n{e}")

# --------------------- ADMIN: LOGIN ---------------------
class AdminLoginFrame(tk.Frame):
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="white"); self.c=c
        box = tk.Frame(self, bg="white"); box.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(box, text="Admin Login", bg="white",
                 font=("Segoe UI", 24, "bold"), fg="#173b65").pack(pady=(0,10))

        self.user_or_email = tk.StringVar(); self.password = tk.StringVar(); self.emp_code = tk.StringVar()

        def entry(lbl, var, show=None):
            tk.Label(box, text=lbl, bg="white", anchor="w").pack(fill="x")
            tk.Entry(box, textvariable=var, show=show, font=("Segoe UI",12)).pack(fill="x", ipady=8, pady=(0,10))
        entry("Username หรือ Email", self.user_or_email)
        entry("Password", self.password, show="*")
        entry("รหัสพนักงาน (Emp code)", self.emp_code)

        tk.Button(box, text="เข้าสู่ระบบแอดมิน", bg="#5f7eb8", fg="white", bd=0,
                  command=self.do_login).pack(ipady=6, pady=4)
        tk.Button(box, text="กลับหน้า Log in ผู้ใช้", bg="white", fg="#173b65", bd=0,
                  command=lambda:self.c.show("LoginFrame")).pack()

    def refresh(self):
        self.user_or_email.set(""); self.password.set(""); self.emp_code.set("")

    def do_login(self):
        u = self.user_or_email.get().strip()
        p = self.password.get().strip()
        emp = self.emp_code.get().strip()
        aid = self.c.db_admin_auth(u, p, emp)
        if aid:
            self.c.admin_logged = True
            self.c.admin_id = aid
            self.c.db_log_action("ADMIN_LOGIN", target=str(aid))
            messagebox.showinfo("สำเร็จ","เข้าสู่ระบบแอดมินเรียบร้อย")
            self.c.show("AdminDashboardFrame")
        else:
            messagebox.showerror("ล้มเหลว","ข้อมูลไม่ถูกต้อง")

# --------------------- ADMIN: DASHBOARD ---------------------
class AdminDashboardFrame(tk.Frame):
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#eef3fb"); self.c=c

        top = tk.Frame(self, bg="#eef3fb"); top.pack(fill="x", pady=(16,4))
        tk.Label(top, text="Admin Dashboard", bg="#eef3fb", fg="#123a63",
                 font=("Segoe UI", 20, "bold")).pack(side="left", padx=18)

        bar = tk.Frame(self, bg="#eef3fb"); bar.pack(fill="x", padx=18, pady=(6,10))
        def make_btn(text, page):
            tk.Button(bar, text=text, bg="#5b7fc0", fg="white", bd=0,
                      command=lambda:self.c.show(page)).pack(side="left", padx=6, ipadx=10, ipady=6)
        make_btn("จัดการสินค้า", "AdminProductsListFrame")
        make_btn("ประวัติการสั่งซื้อ", "AdminOrderHistoryFrame")
        make_btn("รายการออเดอร์", "AdminOrdersListFrame")
        make_btn("รายงานยอดขาย", "AdminSalesReportFrame")
        make_btn("รายรับ/รายจ่าย", "AdminRevenueFrame")

        # สรุปภาพรวม
        cards = tk.Frame(self, bg="#eef3fb"); cards.pack(fill="both", expand=True, padx=18, pady=10)
        self.lb_orders = tk.Label(cards, text="ออเดอร์วันนี้: -", bg="#dfe9fb", font=("Segoe UI",14,"bold"))
        self.lb_rev    = tk.Label(cards, text="รายได้วันนี้: -", bg="#dfe9fb", font=("Segoe UI",14,"bold"))
        self.lb_orders.pack(fill="x", pady=6); self.lb_rev.pack(fill="x", pady=6)

        tk.Button(self, text="ออกจากระบบแอดมิน", bg="#c94949", fg="white", bd=0,
                  command=self.logout).pack(pady=10, ipadx=10, ipady=6)

    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame"); return
        # คำนวนยอดวันนี้
        cur = self.c.conn.cursor()
        cur.execute("SELECT DATE('now')"); today = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*), IFNULL(SUM(total),0) FROM orders WHERE DATE(created_at)=DATE('now')")
        cnt, rev = cur.fetchone()
        self.lb_orders.config(text=f"ออเดอร์วันนี้ ({today}): {cnt} รายการ")
        self.lb_rev.config(text=f"รายได้วันนี้: {fmt_money(rev)}")

    def logout(self):
        self.c.db_log_action("ADMIN_LOGOUT")
        self.c.admin_logged=False; self.c.admin_id=None
        self.c.show("LoginFrame")

# --------------------- ADMIN: PRODUCTS (แก้ไขชื่อ/ราคา/สต็อก/หมวดหมู่) ---------------------
class AdminProductsListFrame(tk.Frame):
    """
    หน้าจัดการสินค้า (Admin) – สามารถเลือกสินค้าแล้วแก้ไข
    ชื่อสินค้า, ราคา, ยอดคงเหลือในสต็อก และหมวดหมู่ ได้จากกล่องด้านบน
    """
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#f6f8fc"); self.c=c

        top = tk.Frame(self, bg="#f6f8fc"); top.pack(fill="x", pady=(12,6))
        tk.Label(top, text="จัดการสินค้า", bg="#f6f8fc", fg="#223e6a",
                 font=("Segoe UI",18,"bold")).pack(side="left", padx=16)
        tk.Button(top, text="➕ เพิ่มสินค้า", bg="#5a7ec0", fg="white", bd=0,
                  command=lambda:self.c.show("AdminProductAddFrame")).pack(side="right", padx=16, ipadx=10, ipady=6)
        tk.Button(top, text="← กลับแดชบอร์ด", bg="#d1d8e8", bd=0,
                  command=lambda:self.c.show("AdminDashboardFrame")).pack(side="right", padx=6, ipadx=10, ipady=6)

        # ---------- แถบแก้ไขข้อมูลสินค้า (อยู่ด้านบนตาราง) ----------
        edit = tk.Frame(self, bg="#eef2ff", bd=1, relief="solid")
        edit.pack(fill="x", padx=16, pady=(4,6))

        tk.Label(edit, text="แก้ไขข้อมูลสินค้า (เลือกแถวจากตารางด้านล่างแล้วแก้ไขได้เลย)",
                 bg="#eef2ff", fg="#1f3260", font=("Segoe UI",10,"bold"))\
            .grid(row=0, column=0, columnspan=10, sticky="w", padx=8, pady=(4,2))

        self.ed_id   = tk.StringVar()
        self.ed_name = tk.StringVar()
        self.ed_price= tk.StringVar()
        self.ed_qty  = tk.StringVar()
        self.ed_cat  = tk.StringVar(value="")

        # ID (อ่านอย่างเดียว)
        tk.Label(edit, text="ID:", bg="#eef2ff").grid(row=1, column=0, sticky="e", padx=(8,2), pady=4)
        tk.Entry(edit, textvariable=self.ed_id, width=5, state="readonly")\
            .grid(row=1, column=1, sticky="w", padx=(0,8))

        # ชื่อสินค้า
        tk.Label(edit, text="ชื่อสินค้า:", bg="#eef2ff").grid(row=1, column=2, sticky="e", padx=(4,2))
        tk.Entry(edit, textvariable=self.ed_name, width=30)\
            .grid(row=1, column=3, sticky="w", padx=(0,8))

        # ราคา
        tk.Label(edit, text="ราคา:", bg="#eef2ff").grid(row=1, column=4, sticky="e", padx=(4,2))
        tk.Entry(edit, textvariable=self.ed_price, width=10)\
            .grid(row=1, column=5, sticky="w", padx=(0,8))

        # คงเหลือ
        tk.Label(edit, text="คงเหลือ:", bg="#eef2ff").grid(row=1, column=6, sticky="e", padx=(4,2))
        tk.Entry(edit, textvariable=self.ed_qty, width=8)\
            .grid(row=1, column=7, sticky="w", padx=(0,8))

        # หมวดหมู่
        tk.Label(edit, text="หมวดหมู่:", bg="#eef2ff").grid(row=1, column=8, sticky="e", padx=(4,2))
        self.ed_cat_combo = ttk.Combobox(
            edit, values=CATEGORIES, textvariable=self.ed_cat,
            width=18, state="readonly"
        )
        self.ed_cat_combo.grid(row=1, column=9, sticky="w", padx=(0,8))

        # ปุ่มบันทึก
        tk.Button(edit, text="บันทึกการแก้ไข", bg="#5a7ec0", fg="white", bd=0,
                  command=self.save_edit)\
            .grid(row=1, column=10, sticky="w", padx=(4,8), pady=4, ipadx=10, ipady=2)

        # ปุ่มล้างค่า
        tk.Button(edit, text="ล้างค่า", bg="#d1d8e8", bd=0,
                  command=self.clear_edit)\
            .grid(row=1, column=11, sticky="w", padx=(2,8), pady=4, ipadx=8, ipady=2)

        # ---------- ตารางสินค้า ----------
        self.tree = ttk.Treeview(
            self,
            columns=("id","code","name","price","qty","category"),
            show="headings"
        )
        for k, txt, w, anc in [
            ("id","ID",60,"center"),
            ("code","โค้ด",120,"w"),
            ("name","ชื่อสินค้า",340,"w"),
            ("price","ราคา",100,"e"),
            ("qty","คงเหลือ",80,"center"),
            ("category","หมวดหมู่",160,"w"),
        ]:
            self.tree.heading(k, text=txt); self.tree.column(k, width=w, anchor=anc)
        self.tree.pack(fill="both", expand=True, padx=16, pady=(0,10))

        # เมื่อเลือกแถว -> นำข้อมูลไปใส่ในกล่องแก้ไขด้านบน
        self.tree.bind("<<TreeviewSelect>>", self.on_select_row)

    # ---------- helper ----------
    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame"); return
        self.tree.delete(*self.tree.get_children())
        for p in self.c.db_products_all():
            self.tree.insert(
                "", "end",
                values=(
                    p["id"], p["code"], p["name"],
                    fmt_money(p["price"]), p["qty"], p["category"]
                )
            )
        self.clear_edit()

    def on_select_row(self, *_):
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0], "values")
        pid, code, name, price_txt, qty, cat = vals
        self.ed_id.set(str(pid))
        self.ed_name.set(name)
        # ตัด "฿" และ comma ออก
        try:
            price_clean = str(price_txt).replace("฿","").replace(",","").strip()
        except:
            price_clean = "0"
        self.ed_price.set(price_clean)
        self.ed_qty.set(str(qty))
        self.ed_cat.set(cat if cat else "")

    def clear_edit(self):
        self.ed_id.set(""); self.ed_name.set(""); self.ed_price.set("")
        self.ed_qty.set(""); self.ed_cat.set("")

    def save_edit(self):
        if not self.ed_id.get():
            messagebox.showwarning("ยังไม่เลือกสินค้า","กรุณาเลือกสินค้าที่ต้องการแก้ไขจากตารางก่อน"); return
        try:
            pid = int(self.ed_id.get())
        except ValueError:
            messagebox.showerror("รูปแบบผิด","ID สินค้าไม่ถูกต้อง"); return

        name = self.ed_name.get().strip()
        if not name:
            messagebox.showwarning("ชื่อว่าง","กรุณากรอกชื่อสินค้า"); return
        try:
            price = float(self.ed_price.get().replace(",",""))
        except ValueError:
            messagebox.showwarning("ราคาไม่ถูกต้อง","กรุณากรอกราคาเป็นตัวเลข"); return
        try:
            qty = int(self.ed_qty.get())
        except ValueError:
            messagebox.showwarning("จำนวนไม่ถูกต้อง","กรุณากรอกจำนวนคงเหลือเป็นตัวเลข"); return

        cat = self.ed_cat.get().strip()
        if cat == "ทั้งหมด":
            cat = ""

        self.c.db_product_update_full(pid, name, price, qty, cat)
        messagebox.showinfo("บันทึกแล้ว","แก้ไขข้อมูลสินค้าเรียบร้อย")
        self.refresh()

class AdminProductAddFrame(tk.Frame):
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#f6f8fc"); self.c=c

        top = tk.Frame(self, bg="#f6f8fc"); top.pack(fill="x", pady=(12,6))
        tk.Label(top, text="เพิ่มสินค้าใหม่", bg="#f6f8fc", fg="#223e6a",
                 font=("Segoe UI",18,"bold")).pack(side="left", padx=16)
        tk.Button(top, text="← กลับรายการสินค้า", bg="#d1d8e8", bd=0,
                  command=lambda:self.c.show("AdminProductsListFrame")).pack(
            side="right", padx=16, ipadx=10, ipady=6)

        # ---------- พื้นที่กลาง: ซ้าย = ฟอร์ม, ขวา = พรีวิวรูป ----------
        mid = tk.Frame(self, bg="#f6f8fc")
        mid.pack(fill="both", expand=True, padx=20, pady=20)

        # ===== ซ้าย : ฟอร์ม =====
        form = tk.Frame(mid, bg="#f6f8fc")
        form.pack(side="left", fill="y", padx=(20,40))

        self.name  = tk.StringVar()
        self.code  = tk.StringVar()
        self.price = tk.DoubleVar(value=0.0)
        self.qty   = tk.IntVar(value=0)
        self.img   = tk.StringVar()
        self.cat   = tk.StringVar(value=CATEGORIES[0])

        def row(label_text, widget):
            r = tk.Frame(form, bg="#f6f8fc")
            r.pack(fill="x", pady=2)
            tk.Label(r, text=label_text, bg="#f6f8fc", anchor="w",
                    font=("Segoe UI", 11)).pack(fill="x", pady=(0,1))
            widget.pack(fill="x", ipady=3, pady=(0,6))
            return r

        row("ชื่อสินค้า *", tk.Entry(form, textvariable=self.name))
        row("โค้ด (ถ้ามี)", tk.Entry(form, textvariable=self.code))
        row("ราคา *", tk.Entry(form, textvariable=self.price))
        row("จำนวนเริ่มต้น", tk.Entry(form, textvariable=self.qty))

        rimg = row("รูปภาพ", tk.Entry(form, textvariable=self.img))
        tk.Button(rimg, text="เลือก...", command=self.pick_img).pack(side="right", padx=6)

        row("หมวดหมู่",
            ttk.Combobox(form, values=CATEGORIES,
                         textvariable=self.cat, width=20))

        tk.Button(form, text="เพิ่มสินค้า", bg="#5a7ec0", fg="white", bd=0,
                  command=self.save).pack(pady=16, ipadx=12, ipady=6)

        # ===== ขวา : พรีวิวรูปสินค้า =====
        right = tk.Frame(mid, bg="#f6f8fc")
        right.pack(side="left", fill="y", padx=(0,0))

        tk.Label(right, text="พรีวิวรูปสินค้า", bg="#f6f8fc",
                 fg="#223e6a", font=("Segoe UI",14,"bold")).pack(
            anchor="w", pady=(0,8))

        self.preview_label = tk.Label(right, bg="#f6f8fc")
        self.preview_label.pack(pady=4)

        # แสดง placeholder เริ่มต้น
        self.update_preview()

    # ---------- อัปเดตรูปพรีวิว ----------
    def update_preview(self):
        path = self.img.get().strip()

        if path:
            try:
                img_tk = self.c.product_image(path, size=(260, 260))
            except Exception:
                img_tk = None
        else:
            img_tk = None

        if not img_tk:
            size = (260, 260)
            img = Image.new("RGB", size, "#e0e0e0")
            d = ImageDraw.Draw(img)
            d.rectangle([10,10,size[0]-10,size[1]-10],
                        outline="#888", width=3)
            d.text((80,120), "ไม่มีรูปภาพ", fill="#555")
            img_tk = ImageTk.PhotoImage(img)

        self.preview_label.configure(image=img_tk)
        self.preview_label.image = img_tk  # กัน GC

    def pick_img(self):
        f = filedialog.askopenfilename(
            title="เลือกรูปสินค้า",
            filetypes=[("Images","*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.webp"),
                       ("All files","*.*")]
        )
        if f:
            self.img.set(f)
            self.update_preview()  # อัปเดตพรีวิวทันที

    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame"); return
        self.name.set("")
        self.code.set("")
        self.price.set(0.0)
        self.qty.set(0)
        self.img.set("")
        self.cat.set(CATEGORIES[0])
        self.update_preview()  # เคลียร์พรีวิวเป็น placeholder

    def save(self):
        n = self.name.get().strip()
        if not n:
            messagebox.showwarning("แจ้งเตือน","กรุณากรอกชื่อสินค้า"); return
        price = float(self.price.get() or 0)
        qty = int(self.qty.get() or 0)
        cat = self.cat.get()
        if cat=="ทั้งหมด": cat=""
        self.c.db_product_add(
            name=n,
            price=price,
            img=self.img.get().strip(),
            code=(self.code.get().strip() or None),
            qty=qty,
            category=cat
        )
        messagebox.showinfo("สำเร็จ","เพิ่มสินค้าเรียบร้อย")
        self.c.show("AdminProductsListFrame")

# --------------------- ADMIN: ORDER HISTORY ---------------------
class AdminOrderHistoryFrame(tk.Frame):
    """
    ประวัติการสั่งซื้อสินค้า (ทั้งหมด) – แสดงเนื้อผ้าและไซส์ด้วย
    """
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#ffffff"); self.c=c
        top = tk.Frame(self, bg="#ffffff"); top.pack(fill="x", pady=(12,4))
        tk.Label(top, text="ประวัติการสั่งซื้อสินค้า (ทั้งหมด)", bg="#ffffff",
                 fg="#1f3f67", font=("Segoe UI",18,"bold")).pack(side="left", padx=16)
        tk.Button(top, text="← กลับแดชบอร์ด", bg="#d1d8e8", bd=0,
                  command=lambda:self.c.show("AdminDashboardFrame")).pack(side="right", padx=16, ipadx=10, ipady=6)

        cols=("id","date","email","total","method","items")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        heads = [
            ("id","ID",70,"center"),
            ("date","วันที่",150,"center"),
            ("email","อีเมลผู้สั่ง",190,"w"),
            ("total","ยอดรวม",110,"e"),
            ("method","ชำระเงิน",110,"center"),
            ("items","รายการ",640,"w"),
        ]
        for k, t, w, a in heads:
            self.tree.heading(k, text=t); self.tree.column(k, width=w, anchor=a)
        self.tree.pack(fill="both", expand=True, padx=16, pady=8)

        self.tree.bind("<Double-1>", self.open_items)

    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame"); return
        self.tree.delete(*self.tree.get_children())
        cur = self.c.conn.cursor()
        cur.execute("""
            SELECT  o.id,
                    o.created_at,
                    u.email,
                    IFNULL(o.total,0),
                    IFNULL(o.pay_method,''),
                    IFNULL(x.items_text,'')
            FROM orders o
            JOIN users u ON u.id = o.user_id
            LEFT JOIN (
                SELECT order_id,
                       GROUP_CONCAT(
                         name || ' (' || fabric || '/' || size || ') x' || qty,
                         ' | '
                       ) AS items_text
                FROM order_items
                GROUP BY order_id
            ) x ON x.order_id = o.id
            ORDER BY o.id DESC
        """)
        for oid, ts, email, total, method, items in cur.fetchall():
            self.tree.insert(
                "", "end",
                values=(oid, ts[:19].replace("T"," "), email,
                        fmt_money(total), method, items)
            )
        self.c.db_log_action("VIEW_ORDER_HISTORY")

    def open_items(self, *_):
        sel = self.tree.selection()
        if not sel: return
        oid = int(self.tree.item(sel[0], "values")[0])
        items = self.c.db_order_items(oid)
        txt = "\n".join(
            [f"- {x['name']} ({x['fabric']}/{x['size']}) x{x['qty']} = {fmt_money(x['price']*x['qty'])}"
             for x in items]
        )
        messagebox.showinfo(f"Order #{oid}", txt if txt else "(ไม่มี items)")

# --------------------- ADMIN: ORDERS LIST (ค้นหา + กรองวันที่/เดือน) ---------------------
class AdminOrdersListFrame(tk.Frame):
    """
    รายการออเดอร์ (Admin) – ค้นหาผู้รับ + กรองวัน/เดือน
    แสดงรายละเอียดสินค้าแบบรวม (ชื่อ + เนื้อผ้า + ไซส์)
    """
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#ffffff"); self.c = c

        # แถวบนสุด: หัวข้อ + ปุ่มกลับ
        top = tk.Frame(self, bg="#ffffff"); top.pack(fill="x", pady=(12,4))
        tk.Label(
            top, text="รายการออเดอร์", bg="#ffffff", fg="#1f3f67",
            font=("Segoe UI", 18, "bold")
        ).pack(side="left", padx=16)

        tk.Button(
            top, text="← กลับแดชบอร์ด", bg="#d1d8e8", bd=0,
            command=lambda: self.c.show("AdminDashboardFrame")
        ).pack(side="right", padx=16, ipadx=10, ipady=6)

        # ---------- แถวตัวกรอง ----------
        filters = tk.Frame(self, bg="#ffffff"); filters.pack(fill="x", padx=16, pady=(0,6))

        # ค้นหาชื่อผู้รับ
        tk.Label(filters, text="ค้นหาชื่อผู้รับ:", bg="#ffffff").pack(side="left")
        self.search_name = tk.StringVar()
        tk.Entry(filters, textvariable=self.search_name, width=18).pack(side="left", padx=(4,12))

        # เลือกวันที่ / เดือน
        tk.Label(filters, text="เลือกวันที่ / เดือน:", bg="#ffffff").pack(side="left")

        if DateEntry:
            self.filter_date = DateEntry(
                filters, date_pattern="yyyy-mm-dd", width=12
            )
        else:
            self.filter_date = tk.Entry(filters, width=12)
        self.filter_date.pack(side="left", padx=(4,8))

        # โหมดตัวกรอง: ทั้งหมด / ตามวัน / ตามเดือน
        self.filter_type = tk.StringVar(value="all")
        tk.Radiobutton(
            filters, text="ทั้งหมด", bg="#ffffff",
            variable=self.filter_type, value="all"
        ).pack(side="left", padx=2)
        tk.Radiobutton(
            filters, text="วันที่", bg="#ffffff",
            variable=self.filter_type, value="day"
        ).pack(side="left", padx=2)
        tk.Radiobutton(
            filters, text="เดือน", bg="#ffffff",
            variable=self.filter_type, value="month"
        ).pack(side="left", padx=2)

        tk.Button(filters, text="แสดงผล", command=self.apply_filters)\
            .pack(side="left", padx=(10,4))
        tk.Button(filters, text="ล้างตัวกรอง", command=self.clear_filters)\
            .pack(side="left")

        # ---------- ตาราง + สกรอลล์ ----------
        table_frame = tk.Frame(self, bg="#ffffff")
        table_frame.pack(fill="both", expand=True, padx=16, pady=8)

        cols = (
            "id", "date", "name", "items",
            "address", "phone", "method",
            "subtotal", "ship", "vat", "total"
        )

        xscroll = tk.Scrollbar(table_frame, orient="horizontal")
        yscroll = tk.Scrollbar(table_frame, orient="vertical")

        self.tree = ttk.Treeview(
            table_frame, columns=cols, show="headings",
            xscrollcommand=xscroll.set, yscrollcommand=yscroll.set
        )

        xscroll.config(command=self.tree.xview)
        yscroll.config(command=self.tree.yview)
        yscroll.pack(side="right", fill="y")
        xscroll.pack(side="bottom", fill="x")
        self.tree.pack(side="left", fill="both", expand=True)

        # ตั้งหัวตาราง + ความกว้าง
        heads = [
            ("id",      "ID",          60,  "center"),
            ("date",    "วันที่ / เวลา",       150, "center"),
            ("name",    "ชื่อผู้รับ",    160, "w"),
            ("items",   "รายการสั่งซื้อ", 320, "w"),
            ("address", "ที่อยู่",       260, "w"),
            ("phone",   "เบอร์โทรศัพท์",         110, "center"),
            ("method",  "ชำระเงิน",     80,  "center"),
            ("subtotal","Subtotal",   110, "e"),
            ("ship",    "ค่าจัดส่ง",    90,  "e"),
            ("vat",     "VAT 7%",      90,  "e"),
            ("total",   "ยอดรวมทั้งหมด", 120, "e"),
        ]
        for k, t, w, a in heads:
            self.tree.heading(k, text=t)
            self.tree.column(k, width=w, anchor=a)

    # ---------- ฟังก์ชันกดปุ่มตัวกรอง ----------
    def apply_filters(self):
        self.refresh()

    def clear_filters(self):
        self.search_name.set("")
        if DateEntry:
            self.filter_type.set("all")
        else:
            self.filter_date.delete(0, "end")
            self.filter_type.set("all")
        self.refresh()

    # ---------- โหลดข้อมูลออเดอร์ ----------
    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame"); return

        self.tree.delete(*self.tree.get_children())

        cur = self.c.conn.cursor()

        base_sql = """
            SELECT  o.id,
                    o.created_at,
                    IFNULL(o.first_name,'') || ' ' || IFNULL(o.last_name,'') AS recv_name,
                    IFNULL(x.items_text,'') AS items_text,
                    IFNULL(o.address,''), IFNULL(o.phone,''), IFNULL(o.pay_method,''),
                    IFNULL(o.subtotal,0), IFNULL(o.ship_fee,0), IFNULL(o.total,0)
            FROM orders o
            LEFT JOIN (
                SELECT order_id,
                       GROUP_CONCAT(
                         name || ' (' || fabric || '/' || size || ') x' || qty,
                         ' | '
                       ) AS items_text
                FROM order_items
                GROUP BY order_id
            ) x ON x.order_id = o.id
        """

        conds = []
        params = []

        # ---- ค้นหาจากชื่อผู้รับ ----
        name_kw = self.search_name.get().strip()
        if name_kw:
            conds.append(
                "(IFNULL(o.first_name,'') || ' ' || IFNULL(o.last_name,'')) LIKE ?"
            )
            params.append(f"%{name_kw}%")

        # ---- กรองตามวัน / เดือน ----
        ftype = self.filter_type.get()
        date_str = None

        if DateEntry:
            try:
                d = self.filter_date.get_date()
                date_str = d.strftime("%Y-%m-%d")
            except Exception:
                date_str = None
        else:
            raw = self.filter_date.get().strip()
            if raw:
                date_str = raw  # รูปแบบ YYYY-MM-DD

        if date_str and ftype == "day":
            conds.append("DATE(o.created_at) = ?")
            params.append(date_str)
        elif date_str and ftype == "month":
            ym = date_str[:7]  # YYYY-MM
            conds.append("strftime('%Y-%m', o.created_at) = ?")
            params.append(ym)

        # ประกอบ SQL
        if conds:
            sql = base_sql + " WHERE " + " AND ".join(conds) + " ORDER BY o.id DESC"
        else:
            sql = base_sql + " ORDER BY o.id DESC"

        cur.execute(sql, params)

        for oid, ts, recv, items_text, addr, phone, method, sub, ship, total in cur.fetchall():
            # คำนวณ VAT 7% จาก subtotal + ค่าจัดส่ง
            vat = round((sub + ship) * 0.07)
            self.tree.insert(
                "", "end",
                values=(
                    oid,
                    ts[:19].replace("T", " "),
                    recv,
                    items_text,
                    addr,
                    phone,
                    method,
                    fmt_money(sub),
                    fmt_money(ship),
                    fmt_money(vat),
                    fmt_money(total),
                )
            )
        # log action
        self.c.db_log_action("VIEW_ORDERS_FILTERED")

# --------------------- ADMIN: SALES REPORT (ดูยอดขาย) ---------------------
class AdminSalesReportFrame(tk.Frame):
    """
    รายงานยอดขาย: สรุปยอดขายช่วงวันที่ / ช่วงเดือน / ช่วงปี
    ใช้ tkcalendar.DateEntry สำหรับเลือกวันที่จากปฏิทิน
    """
    def __init__(self, parent, c: 'App'):
        super().__init__(parent, bg="#f7fbff")
        self.c = c

        # ------ แถบด้านบน ------
        top = tk.Frame(self, bg="#f7fbff")
        top.pack(fill="x", pady=(12, 4))

        tk.Label(
            top, text="รายงานยอดขาย",
            bg="#f7fbff", fg="#164067",
            font=("Segoe UI", 18, "bold")
        ).pack(side="left", padx=16)

        tk.Button(
            top, text="← กลับแดชบอร์ด",
            bg="#d1d8e8", bd=0,
            command=lambda: self.c.show("AdminDashboardFrame")
        ).pack(side="right", padx=16, ipadx=10, ipady=6)

        # ------ Notebook 3 แท็บ ------
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tab_day = tk.Frame(self.nb, bg="#f7fbff")
        self.tab_month = tk.Frame(self.nb, bg="#f7fbff")
        self.tab_year = tk.Frame(self.nb, bg="#f7fbff")

        self.nb.add(self.tab_day, text="รายวัน (วันที่)")
        self.nb.add(self.tab_month, text="รายเดือน (ช่วงเดือน)")
        self.nb.add(self.tab_year, text="รายปี (ช่วงปี)")

        # สร้าง UI แต่ละแท็บ
        self._build_day_tab()
        self._build_month_tab()
        self._build_year_tab()

    # -------------------- แท็บรายวัน --------------------
    def _build_day_tab(self):
        frm = tk.Frame(self.tab_day, bg="#f7fbff")
        frm.pack(fill="x", pady=(6, 4))

        tk.Label(frm, text="เริ่มวันที่", bg="#f7fbff").grid(row=0, column=0, sticky="w")
        tk.Label(frm, text="ถึงวันที่",  bg="#f7fbff").grid(row=0, column=2, sticky="w", padx=(12, 0))

        self.day_start = tk.StringVar()
        self.day_end   = tk.StringVar()

        self.day_start_picker = DateEntry(
            frm,
            textvariable=self.day_start,
            width=12,
            date_pattern="yyyy-MM-dd"
        )
        self.day_start_picker.grid(row=0, column=1, sticky="w", padx=(4, 0))

        self.day_end_picker = DateEntry(
            frm,
            textvariable=self.day_end,
            width=12,
            date_pattern="yyyy-MM-dd"
        )
        self.day_end_picker.grid(row=0, column=3, sticky="w", padx=(4, 0))

        tk.Button(
            frm, text="แสดงผล",
            bg="#5f7eb8", fg="white", bd=0,
            command=self.run_day_report
        ).grid(row=0, column=4, padx=(12, 0), ipadx=8, ipady=2)

        self.day_sum_label = tk.Label(
            self.tab_day, text="",
            bg="#f7fbff", fg="#164067",
            font=("Segoe UI", 11, "bold")
        )
        self.day_sum_label.pack(anchor="w", padx=16, pady=(4, 0))

        cols = ("d", "cnt", "rev")
        self.day_tree = ttk.Treeview(self.tab_day, columns=cols, show="headings")
        self.day_tree.heading("d",   text="วันที่ (YYYY-MM-DD)")
        self.day_tree.heading("cnt", text="จำนวนออเดอร์")
        self.day_tree.heading("rev", text="ยอดขายรวม")
        self.day_tree.column("d",   width=140, anchor="center")
        self.day_tree.column("cnt", width=120, anchor="center")
        self.day_tree.column("rev", width=160, anchor="e")
        self.day_tree.pack(fill="both", expand=True, padx=16, pady=6)

    def run_day_report(self):
        s = self.day_start.get().strip()
        e = self.day_end.get().strip()
        if not s or not e:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเลือกวันที่เริ่มต้นและสิ้นสุด"); return

        cur = self.c.conn.cursor()
        cur.execute("""
            SELECT DATE(created_at) AS d,
                   COUNT(*) AS cnt,
                   IFNULL(SUM(total),0) AS rev
              FROM orders
             WHERE DATE(created_at) BETWEEN ? AND ?
             GROUP BY DATE(created_at)
             ORDER BY d
        """, (s, e))

        self.day_tree.delete(*self.day_tree.get_children())
        total_cnt = 0
        total_rev = 0
        for d, cnt, rev in cur.fetchall():
            total_cnt += cnt
            total_rev += rev or 0
            self.day_tree.insert("", "end", values=(d, cnt, fmt_money(rev or 0)))

        self.day_sum_label.config(
            text=f"ช่วง {s} ถึง {e} : {total_cnt} ออเดอร์, ยอดขายรวม {fmt_money(total_rev)}"
        )
        self.c.db_log_action("VIEW_SALES_DAY", meta=f"{s}..{e}")

    # -------------------- แท็บรายเดือน --------------------
    def _build_month_tab(self):
        frm = tk.Frame(self.tab_month, bg="#f7fbff")
        frm.pack(fill="x", pady=(6, 4))

        tk.Label(frm, text="เริ่มวันที่", bg="#f7fbff").grid(row=0, column=0, sticky="w")
        tk.Label(frm, text="ถึงวันที่",  bg="#f7fbff").grid(row=0, column=2, sticky="w", padx=(12, 0))

        self.month_start = tk.StringVar()
        self.month_end   = tk.StringVar()

        self.month_start_picker = DateEntry(
            frm,
            textvariable=self.month_start,
            width=12,
            date_pattern="yyyy-MM-dd"
        )
        self.month_start_picker.grid(row=0, column=1, sticky="w", padx=(4, 0))

        self.month_end_picker = DateEntry(
            frm,
            textvariable=self.month_end,
            width=12,
            date_pattern="yyyy-MM-dd"
        )
        self.month_end_picker.grid(row=0, column=3, sticky="w", padx=(4, 0))

        tk.Button(
            frm, text="แสดงผล",
            bg="#5f7eb8", fg="white", bd=0,
            command=self.run_month_report
        ).grid(row=0, column=4, padx=(12, 0), ipadx=8, ipady=2)

        self.month_sum_label = tk.Label(
            self.tab_month, text="",
            bg="#f7fbff", fg="#164067",
            font=("Segoe UI", 11, "bold")
        )
        self.month_sum_label.pack(anchor="w", padx=16, pady=(4, 0))

        cols = ("ym", "cnt", "rev")
        self.month_tree = ttk.Treeview(self.tab_month, columns=cols, show="headings")
        self.month_tree.heading("ym",  text="เดือน (YYYY-MM)")
        self.month_tree.heading("cnt", text="จำนวนออเดอร์")
        self.month_tree.heading("rev", text="ยอดขายรวม")
        self.month_tree.column("ym",  width=140, anchor="center")
        self.month_tree.column("cnt", width=120, anchor="center")
        self.month_tree.column("rev", width=160, anchor="e")
        self.month_tree.pack(fill="both", expand=True, padx=16, pady=6)

    def run_month_report(self):
        s = self.month_start.get().strip()
        e = self.month_end.get().strip()
        if not s or not e:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเลือกช่วงวันที่สำหรับรายเดือน"); return

        cur = self.c.conn.cursor()
        cur.execute("""
            SELECT strftime('%Y-%m', created_at) AS ym,
                   COUNT(*) AS cnt,
                   IFNULL(SUM(total),0) AS rev
              FROM orders
             WHERE DATE(created_at) BETWEEN ? AND ?
             GROUP BY ym
             ORDER BY ym
        """, (s, e))

        self.month_tree.delete(*self.month_tree.get_children())
        total_cnt = 0
        total_rev = 0
        for ym, cnt, rev in cur.fetchall():
            total_cnt += cnt
            total_rev += rev or 0
            self.month_tree.insert("", "end", values=(ym, cnt, fmt_money(rev or 0)))

        self.month_sum_label.config(
            text=f"ช่วง {s} ถึง {e} : {total_cnt} ออเดอร์, ยอดขายรวม {fmt_money(total_rev)}"
        )
        self.c.db_log_action("VIEW_SALES_MONTH", meta=f"{s}..{e}")

    # -------------------- แท็บรายปี --------------------
    def _build_year_tab(self):
        frm = tk.Frame(self.tab_year, bg="#f7fbff")
        frm.pack(fill="x", pady=(6, 4))

        tk.Label(frm, text="เริ่มวันที่", bg="#f7fbff").grid(row=0, column=0, sticky="w")
        tk.Label(frm, text="ถึงวันที่",  bg="#f7fbff").grid(row=0, column=2, sticky="w", padx=(12, 0))

        self.year_start = tk.StringVar()
        self.year_end   = tk.StringVar()

        self.year_start_picker = DateEntry(
            frm,
            textvariable=self.year_start,
            width=12,
            date_pattern="yyyy-MM-dd"
        )
        self.year_start_picker.grid(row=0, column=1, sticky="w", padx=(4, 0))

        self.year_end_picker = DateEntry(
            frm,
            textvariable=self.year_end,
            width=12,
            date_pattern="yyyy-MM-dd"
        )
        self.year_end_picker.grid(row=0, column=3, sticky="w", padx=(4, 0))

        tk.Button(
            frm, text="แสดงผล",
            bg="#5f7eb8", fg="white", bd=0,
            command=self.run_year_report
        ).grid(row=0, column=4, padx=(12, 0), ipadx=8, ipady=2)

        self.year_sum_label = tk.Label(
            self.tab_year, text="",
            bg="#f7fbff", fg="#164067",
            font=("Segoe UI", 11, "bold")
        )
        self.year_sum_label.pack(anchor="w", padx=16, pady=(4, 0))

        cols = ("y", "cnt", "rev")
        self.year_tree = ttk.Treeview(self.tab_year, columns=cols, show="headings")
        self.year_tree.heading("y",   text="ปี (YYYY)")
        self.year_tree.heading("cnt", text="จำนวนออเดอร์")
        self.year_tree.heading("rev", text="ยอดขายรวม")
        self.year_tree.column("y",   width=120, anchor="center")
        self.year_tree.column("cnt", width=120, anchor="center")
        self.year_tree.column("rev", width=160, anchor="e")
        self.year_tree.pack(fill="both", expand=True, padx=16, pady=6)

    def run_year_report(self):
        s = self.year_start.get().strip()
        e = self.year_end.get().strip()
        if not s or not e:
            messagebox.showwarning("แจ้งเตือน", "กรุณาเลือกช่วงวันที่สำหรับรายปี"); return

        cur = self.c.conn.cursor()
        cur.execute("""
            SELECT strftime('%Y', created_at) AS y,
                   COUNT(*) AS cnt,
                   IFNULL(SUM(total),0) AS rev
              FROM orders
             WHERE DATE(created_at) BETWEEN ? AND ?
             GROUP BY y
             ORDER BY y
        """, (s, e))

        self.year_tree.delete(*self.year_tree.get_children())
        total_cnt = 0
        total_rev = 0
        for y, cnt, rev in cur.fetchall():
            total_cnt += cnt
            total_rev += rev or 0
            self.year_tree.insert("", "end", values=(y, cnt, fmt_money(rev or 0)))

        self.year_sum_label.config(
            text=f"ช่วง {s} ถึง {e} : {total_cnt} ออเดอร์, ยอดขายรวม {fmt_money(total_rev)}"
        )
        self.c.db_log_action("VIEW_SALES_YEAR", meta=f"{s}..{e}")

    # -------------------- refresh --------------------
    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame")
            return

        # เคลียร์ข้อมูลเก่า
        for tree in (self.day_tree, self.month_tree, self.year_tree):
            tree.delete(*tree.get_children())
        self.day_sum_label.config(text="")
        self.month_sum_label.config(text="")
        self.year_sum_label.config(text="")

# --------------------- ADMIN: REVENUE (รายรับ/รายจ่าย) ---------------------
class AdminRevenueFrame(tk.Frame):
    def __init__(self, parent, c:'App'):
        super().__init__(parent, bg="#f7fbff"); self.c=c
        top = tk.Frame(self, bg="#f7fbff"); top.pack(fill="x", pady=(12,4))
        tk.Label(top, text="รายรับ/รายจ่าย", bg="#f7fbff", fg="#164067",
                 font=("Segoe UI",18,"bold")).pack(side="left", padx=16)
        tk.Button(top, text="← กลับแดชบอร์ด", bg="#d1d8e8", bd=0,
                  command=lambda:self.c.show("AdminDashboardFrame")).pack(side="right", padx=16, ipadx=10, ipady=6)

        mid = tk.Frame(self, bg="#f7fbff"); mid.pack(fill="both", expand=True, padx=16, pady=8)

        # ---------- ซ้าย: สรุปรายได้จากออเดอร์ ----------
        left = tk.Frame(mid, bg="#eef5ff", bd=1, relief="solid"); left.pack(side="left", fill="both", expand=True, padx=(0,8))
        tk.Label(left, text="รายได้จากออเดอร์ (Daily / Monthly)", bg="#eef5ff",
                 font=("Segoe UI",14,"bold")).pack(anchor="w", padx=12, pady=8)

        self.tree_daily = ttk.Treeview(left, columns=("d","cnt","rev"), show="headings", height=10)
        for k, t, w, a in [
            ("d","วันที่",140,"center"),
            ("cnt","จำนวนออเดอร์",120,"center"),
            ("rev","รายได้",140,"e")
        ]:
            self.tree_daily.heading(k, text=t); self.tree_daily.column(k, width=w, anchor=a)
        self.tree_daily.pack(fill="x", padx=12, pady=(0,8))

        self.tree_month = ttk.Treeview(left, columns=("ym","cnt","rev"), show="headings", height=8)
        for k, t, w, a in [
            ("ym","เดือน",120,"center"),
            ("cnt","จำนวนออเดอร์",120,"center"),
            ("rev","รายได้",140,"e")
        ]:
            self.tree_month.heading(k, text=t); self.tree_month.column(k, width=w, anchor=a)
        self.tree_month.pack(fill="x", padx=12, pady=(0,8))

        # ป้ายสรุปรายรับรวมทั้งหมด
        self.lb_income_total = tk.Label(
            left, text="รายรับรวมทั้งหมด: -",
            bg="#eef5ff", fg="#16324f",
            font=("Segoe UI",11,"bold")
        )
        self.lb_income_total.pack(anchor="w", padx=12, pady=(0,10))

        # ---------- ขวา: บันทึกรายจ่าย (expenses) ----------
        right = tk.Frame(mid, bg="#f7fbff"); right.pack(side="left", fill="both", expand=True, padx=(8,0))
        box = tk.Frame(right, bg="#f7fbff"); box.pack(fill="x")
        tk.Label(box, text="บันทึกรายจ่าย", bg="#f7fbff", font=("Segoe UI",14,"bold")).pack(anchor="w", pady=8)

        frm = tk.Frame(right, bg="#f7fbff"); frm.pack(fill="x")
        self.exp_amt = tk.DoubleVar(value=0.0)
        self.exp_cat = tk.StringVar(value="อื่นๆ")
        self.exp_note = tk.StringVar()
        tk.Label(frm, text="จำนวนเงิน (+ รายจ่าย)", bg="#f7fbff").grid(row=0, column=0, sticky="w")
        tk.Entry(frm, textvariable=self.exp_amt, width=12).grid(row=0, column=1, sticky="w", padx=(6,0))
        tk.Label(frm, text="หมวดหมู่", bg="#f7fbff").grid(row=0, column=2, sticky="w", padx=(12,0))
        tk.Entry(frm, textvariable=self.exp_cat, width=18).grid(row=0, column=3, sticky="w", padx=(6,0))
        tk.Label(frm, text="หมายเหตุ", bg="#f7fbff").grid(row=1, column=0, sticky="w", pady=(6,0))
        tk.Entry(frm, textvariable=self.exp_note, width=40).grid(row=1, column=1, columnspan=3, sticky="w", padx=(6,0), pady=(6,0))

        rowbtn = tk.Frame(right, bg="#f7fbff"); rowbtn.pack(anchor="w", pady=8)
        tk.Button(rowbtn, text="➕ เพิ่มรายจ่าย", bg="#5f7eb8", fg="white", bd=0,
                  command=self.add_expense).pack(side="left", padx=(0,8), ipadx=8, ipady=4)

        self.tree_exp = ttk.Treeview(right, columns=("id","at","cat","note","amt"), show="headings")
        for k, t, w, a in [
            ("id","ID",60,"center"),
            ("at","วันที่",150,"center"),
            ("cat","หมวดหมู่",140,"w"),
            ("note","หมายเหตุ",320,"w"),
            ("amt","จำนวนเงิน",120,"e"),
        ]:
            self.tree_exp.heading(k, text=t); self.tree_exp.column(k, width=w, anchor=a)
        self.tree_exp.pack(fill="both", expand=True)

        # แถวปุ่มแก้ไข/ลบรายการค่าใช้จ่าย
        tools = tk.Frame(right, bg="#f7fbff"); tools.pack(anchor="e", pady=6)
        self.exp_new_amt = tk.DoubleVar(value=0.0); self.exp_new_cat = tk.StringVar(); self.exp_new_note = tk.StringVar()
        tk.Entry(tools, textvariable=self.exp_new_amt, width=12).pack(side="left", padx=4)
        tk.Entry(tools, textvariable=self.exp_new_cat, width=14).pack(side="left", padx=4)
        tk.Entry(tools, textvariable=self.exp_new_note, width=30).pack(side="left", padx=4)
        tk.Button(tools, text="แก้ไข", command=self.update_expense).pack(side="left", padx=4)
        tk.Button(tools, text="ลบ", command=self.delete_expense).pack(side="left", padx=4)

        # ป้ายสรุปรายจ่ายรวมทั้งหมด
        self.lb_exp_total = tk.Label(
            right, text="รายจ่ายรวมทั้งหมด: -",
            bg="#f7fbff", fg="#8b1b1b",
            font=("Segoe UI",11,"bold")
        )
        self.lb_exp_total.pack(anchor="e", pady=(2,8), padx=4)

    def refresh(self):
        if not self.c.admin_logged:
            self.c.show("AdminLoginFrame"); return

        # ----- รายได้ orders: daily -----
        self.tree_daily.delete(*self.tree_daily.get_children())
        daily_list = self.c.db_revenue_daily()
        for r in daily_list:
            self.tree_daily.insert(
                "", "end",
                values=(r["date"], r["count"], fmt_money(r["revenue"]))
            )

        # ----- รายได้ orders: monthly -----
        self.tree_month.delete(*self.tree_month.get_children())
        month_list = self.c.db_revenue_monthly()
        for r in month_list:
            self.tree_month.insert(
                "", "end",
                values=(r["ym"], r["count"], fmt_money(r["revenue"]))
            )

        # คำนวณ “รายรับรวมทั้งหมด” จากทุกออเดอร์
        cur = self.c.conn.cursor()
        cur.execute("SELECT IFNULL(SUM(total),0) FROM orders")
        income_total = cur.fetchone()[0] or 0
        self.lb_income_total.config(text=f"รายรับรวมทั้งหมด: {fmt_money(income_total)}")

        # ----- รายจ่าย -----
        self.tree_exp.delete(*self.tree_exp.get_children())
        exp_list = self.c.db_expense_list(limit=300)
        for e in exp_list:
            self.tree_exp.insert(
                "", "end",
                values=(
                    e["id"],
                    e["created_at"][:19].replace("T", " "),
                    e["category"], e["note"],
                    fmt_money(e["amount"])
                )
            )

        # คำนวณ “รายจ่ายรวมทั้งหมด”
        cur.execute("SELECT IFNULL(SUM(amount),0) FROM expenses")
        exp_total = cur.fetchone()[0] or 0
        self.lb_exp_total.config(text=f"รายจ่ายรวมทั้งหมด: {fmt_money(exp_total)}")

        self.c.db_log_action("VIEW_REVENUE")

    # ---------- helpers เลือก row ----------
    def _sel_exp_id(self):
        sel = self.tree_exp.selection()
        if not sel: return None
        return int(self.tree_exp.item(sel[0], "values")[0])

    # ---------- CRUD รายจ่าย ----------
    def add_expense(self):
        amt = float(self.exp_amt.get() or 0)
        cat = self.exp_cat.get().strip(); note = self.exp_note.get().strip()
        if amt <= 0:
            messagebox.showwarning("รูปแบบ","จำนวนเงินต้องมากกว่า 0"); return
        self.c.db_expense_add(amount=amt, category=cat, note=note)
        self.exp_amt.set(0.0); self.exp_note.set("")
        self.refresh()

    def update_expense(self):
        eid = self._sel_exp_id()
        if not eid: return
        amt = float(self.exp_new_amt.get() or 0)
        cat = self.exp_new_cat.get().strip()
        note = self.exp_new_note.get().strip()
        if amt <= 0:
            messagebox.showwarning("รูปแบบ","จำนวนเงินต้องมากกว่า 0"); return
        self.c.db_expense_update(eid, amt, cat, note)
        self.refresh()

    def delete_expense(self):
        eid = self._sel_exp_id()
        if not eid: return
        if messagebox.askyesno("ยืนยัน","ต้องการลบรายการนี้หรือไม่?"):
            self.c.db_expense_delete(eid)
            self.refresh()

# --------------------- MAIN ---------------------
if __name__ == "__main__":
    app = App()

    # สร้าง instance ของทุก Frame แล้วเก็บใน app.frames
    container = app.right  # ใช้พื้นที่ขวาของ App สำหรับทุกหน้า

    def add_frame(cls):
        fr = cls(container, app)
        name = cls.__name__
        app.frames[name] = fr
        fr.place(relx=0, rely=0, relwidth=1, relheight=1)

    # Auth
    add_frame(LoginFrame)
    add_frame(SignupFrame)
    add_frame(ForgotPasswordFrame)
    add_frame(ResetPasswordFrame)

    # Shop / User
    add_frame(HomeFrame)
    add_frame(ProductFrame)
    add_frame(CartFrame)
    add_frame(CheckoutFrame)
    add_frame(AccountFrame)

    # Admin
    add_frame(AdminLoginFrame)
    add_frame(AdminDashboardFrame)
    add_frame(AdminProductsListFrame)
    add_frame(AdminProductAddFrame)
    add_frame(AdminOrderHistoryFrame)
    add_frame(AdminOrdersListFrame)
    add_frame(AdminSalesReportFrame)
    add_frame(AdminRevenueFrame)

    # เริ่มต้นที่หน้า Login
    app.show("LoginFrame")
    app.mainloop()
