
from flask import (
    Flask, request, redirect, session,
    jsonify, url_for
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from supabase import create_client
from html import escape
from datetime import datetime, timezone
from functools import wraps
import os
import secrets
import uuid

# ==========================================
# PIXORA 2.0
# ==========================================

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Chybí SUPABASE_URL nebo SUPABASE_KEY.")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

ALLOWED_IMAGES = {"jpg", "jpeg", "png", "gif", "webp"}
ALLOWED_VIDEOS = {"mp4", "webm", "mov"}
ALLOWED_AUDIO = {"mp3", "m4a", "ogg", "wav"}

# ==========================================
# ZÁKLADNÍ FUNKCE
# ==========================================

def esc(value):
    return escape(str(value or ""))

def logged():
    return "user_id" in session

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not logged():
            return redirect("/login")
        return func(*args, **kwargs)
    return wrapper

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]

def check_csrf():
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    return bool(token and secrets.compare_digest(token, csrf_token()))

def csrf_input():
    return f'<input type="hidden" name="csrf_token" value="{esc(csrf_token())}">'

def safe_back(default="/"):
    target = request.form.get("next", default)
    if not target.startswith("/") or target.startswith("//"):
        return default
    return target

def file_extension(filename):
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()

def upload_file(file, bucket, allowed):
    if not file or not file.filename:
        return None

    ext = file_extension(secure_filename(file.filename))
    if ext not in allowed:
        return None

    filename = f"{uuid.uuid4().hex}.{ext}"
    data = file.read()

    if not data:
        return None

    supabase.storage.from_(bucket).upload(
        filename,
        data,
        {"content-type": file.mimetype or "application/octet-stream"}
    )

    return supabase.storage.from_(bucket).get_public_url(filename)

def get_users():
    return supabase.table("users").select("id,username").execute().data or []

def get_profiles():
    rows = supabase.table("profiles").select("*").execute().data or []
    return {row["user_id"]: row for row in rows}

def get_following(user_id):
    rows = supabase.table("follows").select("followed_id").eq(
        "follower_id", user_id
    ).execute().data or []
    return {row["followed_id"] for row in rows}

def get_username(user_id):
    rows = supabase.table("users").select("username").eq(
        "id", user_id
    ).limit(1).execute().data or []
    return rows[0]["username"] if rows else "Neznámý uživatel"

def get_avatar(user_id):
    rows = supabase.table("profiles").select("avatar").eq(
        "user_id", user_id
    ).limit(1).execute().data or []
    return rows[0].get("avatar") if rows else None

# ==========================================
# PIXORA DESIGN SYSTEM
# ==========================================

CSS = """
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Outfit:wght@400;500;600;700;800&display=swap');

:root {
    --bg: #090812;
    --panel: #12101f;
    --panel2: #191629;
    --border: rgba(255,255,255,.075);
    --text: #f7f4ff;
    --muted: #918ca5;
    --purple: #9560ff;
    --pink: #e05cff;
    --gradient: linear-gradient(120deg,#7654ff,#c14fff,#f06bdc);
    --radius: 20px;
}

* {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
}

body {
    background:
        radial-gradient(ellipse at 50% -20%,rgba(119,65,255,.16),transparent 55%),
        var(--bg);
    color: var(--text);
    font-family: 'DM Sans',sans-serif;
    min-height: 100vh;
}

a {
    color: inherit;
    text-decoration: none;
}

button,input,textarea {
    font: inherit;
}

button {
    cursor: pointer;
}

.topbar {
    height: 75px;
    position: sticky;
    top: 0;
    z-index: 100;
    background: rgba(9,8,18,.82);
    backdrop-filter: blur(20px);
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 5%;
}

.logo {
    font-family: 'Outfit',sans-serif;
    font-size: 30px;
    font-weight: 800;
    letter-spacing: -1.5px;
    background: var(--gradient);
    -webkit-background-clip: text;
    color: transparent;
}

.nav-links {
    display: flex;
    align-items: center;
    gap: 30px;
}

.nav-links a {
    color: var(--muted);
    font-weight: 600;
    transition: .2s;
}

.nav-links a:hover {
    color: white;
}

.avatar {
    width: 40px;
    height: 40px;
    border-radius: 50%;
    object-fit: cover;
    background: var(--gradient);
    border: 2px solid rgba(181,115,255,.6);
}

.layout {
    max-width: 1250px;
    margin: 35px auto;
    padding: 0 22px;
    display: grid;
    grid-template-columns: 230px minmax(0,600px) 260px;
    gap: 25px;
}

.sidebar,.card,.post-card,.profile-card,.chat-card {
    background: rgba(20,18,34,.88);
    border: 1px solid var(--border);
    border-radius: var(--radius);
}

.sidebar {
    padding: 20px;
    height: fit-content;
    position: sticky;
    top: 100px;
}

.sidebar a {
    display: flex;
    padding: 13px;
    margin: 5px 0;
    border-radius: 12px;
    color: var(--muted);
    transition: .2s;
    font-weight: 600;
}

.sidebar a:hover,.sidebar a.active {
    background: rgba(146,93,255,.15);
    color: white;
}

.card {
    padding: 22px;
    margin-bottom: 20px;
}

.section-title {
    font-family: 'Outfit',sans-serif;
    font-size: 24px;
    font-weight: 700;
    margin-bottom: 18px;
}

.muted {
    color: var(--muted);
}

.btn {
    border: 0;
    border-radius: 12px;
    padding: 11px 18px;
    color: white;
    background: var(--gradient);
    font-weight: 700;
    transition: .2s;
}

.btn:hover {
    transform: translateY(-2px);
    filter: brightness(1.12);
}

.btn-secondary {
    background: var(--panel2);
    border: 1px solid var(--border);
}

.input {
    width: 100%;
    padding: 14px 16px;
    border-radius: 13px;
    background: #0c0b16;
    border: 1px solid var(--border);
    color: white;
    outline: none;
    margin: 8px 0 15px;
}

.input:focus {
    border-color: var(--purple);
    box-shadow: 0 0 0 3px rgba(149,96,255,.12);
}

.post-card {
    overflow: hidden;
    margin-bottom: 22px;
    transition: .25s;
}

.post-card:hover {
    border-color: rgba(149,96,255,.3);
    transform: translateY(-2px);
}

.post-header {
    padding: 17px;
    display: flex;
    align-items: center;
    gap: 12px;
}

.post-image {
    width: 100%;
    max-height: 650px;
    object-fit: contain;
    background: #05040a;
    display: block;
}

.post-actions {
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 16px;
}

.action {
    color: var(--muted);
    border: 0;
    background: transparent;
    font-size: 15px;
    font-weight: 700;
}

.action:hover {
    color: var(--pink);
}

.comments {
    padding: 0 16px 16px;
}

.comment {
    padding: 5px 0;
    color: #d7d1e5;
}

.stories {
    display: flex;
    gap: 16px;
    overflow-x: auto;
    padding: 10px 0;
}

.story {
    flex-shrink: 0;
    text-align: center;
    width: 70px;
}

.story-ring {
    width: 65px;
    height: 65px;
    padding: 3px;
    border-radius: 50%;
    background: var(--gradient);
    margin: auto auto 7px;
}

.story-ring img {
    width: 100%;
    height: 100%;
    border-radius: 50%;
    border: 3px solid var(--bg);
    object-fit: cover;
}

.story span {
    font-size: 11px;
    color: var(--muted);
}

.profile-cover {
    height: 180px;
    border-radius: 20px 20px 0 0;
    background: var(--gradient);
    opacity: .9;
}

.profile-info {
    padding: 0 25px 25px;
    margin-top: -45px;
    position: relative;
}

.profile-info .avatar {
    width: 100px;
    height: 100px;
    border: 5px solid var(--panel);
}

.profile-stats {
    display: flex;
    gap: 28px;
    margin-top: 20px;
}

.profile-stats strong {
    display: block;
    font-size: 20px;
}

.profile-stats span {
    color: var(--muted);
    font-size: 12px;
}

.reel-video {
    width: 100%;
    max-height: 700px;
    border-radius: 18px;
    background: black;
}

.chat-bubble {
    padding: 12px 16px;
    border-radius: 18px;
    margin: 8px 0;
    max-width: 75%;
    background: var(--panel2);
}

.chat-mine {
    background: var(--gradient);
    margin-left: auto;
}

.mobile-nav {
    display: none;
}

.empty {
    text-align: center;
    padding: 45px 20px;
    color: var(--muted);
}

@media(max-width:1000px) {
    .layout {
        grid-template-columns: 190px minmax(0,1fr);
    }
    .right-sidebar {
        display: none;
    }
}

@media(max-width:700px) {
    .topbar {
        height: 62px;
        padding: 0 16px;
    }
    .logo {
        font-size: 25px;
    }
    .nav-links {
        gap: 12px;
        font-size: 12px;
    }
    .layout {
        display: block;
        margin: 15px auto 90px;
        padding: 0 10px;
    }
    .left-sidebar {
        display: none;
    }
    .mobile-nav {
        display: flex;
        position: fixed;
        bottom: 0;
        left: 0;
        right: 0;
        z-index: 200;
        background: rgba(13,11,24,.95);
        backdrop-filter: blur(20px);
        border-top: 1px solid var(--border);
        justify-content: space-around;
        padding: 14px 5px;
    }
    .mobile-nav a {
        color: var(--muted);
        font-size: 12px;
        font-weight: 700;
    }
    .card {
        padding: 16px;
    }
}
"""

# ==========================================
# SPOLEČNÁ STRÁNKA
# ==========================================

def page(content, title="Pixora", active="home"):
    username = session.get("username", "")
    user_id = session.get("user_id")
    avatar_url = get_avatar(user_id) if user_id else None

    avatar_html = (
        f'<img class="avatar" src="{esc(avatar_url)}">'
        if avatar_url else
        '<div class="avatar"></div>'
    )

    if logged():
        nav = f"""
        <a href="/">Domů</a>
        <a href="/explore">Objevovat</a>
        <a href="/reels">Reels</a>
        <a href="/messages">Zprávy</a>
        <a href="/notifications">Upozornění</a>
        <a href="/profile/{user_id}">{avatar_html}</a>
        """
        side = f"""
        <a href="/">⌂ &nbsp; Domů</a>
        <a href="/explore">⌕ &nbsp; Objevovat</a>
        <a href="/reels">▷ &nbsp; Reels</a>
        <a href="/messages">✉ &nbsp; Zprávy</a>
        <a href="/notifications">♧ &nbsp; Upozornění</a>
        <a href="/profile/{user_id}">◉ &nbsp; Můj profil</a>
        <a href="/logout">↪ &nbsp; Odhlásit se</a>
        """
        mobile = """
        <a href="/">⌂<br>Domů</a>
        <a href="/explore">⌕<br>Hledat</a>
        <a href="/reels">▷<br>Reels</a>
        <a href="/messages">✉<br>Chat</a>
        <a href="/profile/""" + str(user_id) + """">◉<br>Profil</a>
        """
    else:
        nav = '<a href="/login">Přihlásit se</a><a href="/register">Registrace</a>'
        side = '<a href="/login">Přihlášení</a><a href="/register">Vytvořit účet</a>'
        mobile = '<a href="/login">Přihlásit se</a><a href="/register">Registrace</a>'

    return f"""
    <!DOCTYPE html>
    <html lang="cs">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta name="theme-color" content="#090812">
        <title>{esc(title)} | Pixora</title>
        <style>{CSS}</style>
    </head>
    <body data-user-id="{user_id or 0}">
        <header class="topbar">
            <a class="logo" href="/">pixora.</a>
            <nav class="nav-links">{nav}</nav>
        </header>

        <div class="layout">
            <aside class="sidebar left-sidebar">
                <div style="font-weight:800;margin-bottom:15px">MENU</div>
                {side}
            </aside>

            <main>{content}</main>

            <aside class="sidebar right-sidebar">
                <div class="section-title" style="font-size:19px">Pixora</div>
                <p class="muted" style="line-height:1.7">
                    Sdílej svoje momenty.<br>
                    Objevuj nové lidi.<br>
                    Buď součástí komunity.
                </p>
                <div style="height:15px"></div>
                <div class="muted" style="font-size:12px">
                    PIXORA 2.0<br>Made for everyone.
                </div>
            </aside>
        </div>

        <nav class="mobile-nav">{mobile}</nav>

        <script>
        document.querySelectorAll('form[data-ajax]').forEach(form => {{
            form.addEventListener('submit', async event => {{
                event.preventDefault();
                const data = new FormData(form);
                try {{
                    const response = await fetch(form.action, {{
                        method: 'POST',
                        body: data,
                        headers: {{'X-Requested-With': 'XMLHttpRequest'}}
                    }});
                    const result = await response.json();
                    if (result.success) {{
                        location.reload();
                    }} else {{
                        alert(result.error || 'Něco se nepovedlo.');
                    }}
                }} catch (error) {{
                    alert('Nepodařilo se spojit se serverem.');
                }}
            }});
        }});
        </script>
    </body>
    </html>
    """

# ==========================================
# REGISTRACE
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if logged():
        return redirect("/")

    error = ""

    if request.method == "POST":
        if not check_csrf():
            error = "Neplatný bezpečnostní token."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            if len(username) < 3 or len(username) > 24:
                error = "Jméno musí mít 3 až 24 znaků."
            elif not username.replace("_", "").isalnum():
                error = "Použij pouze písmena, čísla a podtržítko."
            elif len(password) < 8:
                error = "Heslo musí mít alespoň 8 znaků."
            else:
                try:
                    existing = supabase.table("users").select("id").eq(
                        "username", username
                    ).execute().data

                    if existing:
                        error = "Toto uživatelské jméno už existuje."
                    else:
                        result = supabase.table("users").insert({
                            "username": username,
                            "password": generate_password_hash(password)
                        }).execute()

                        user = result.data[0]

                        supabase.table("profiles").insert({
                            "user_id": user["id"],
                            "avatar": None
                        }).execute()

                        session.clear()
                        session["user_id"] = user["id"]
                        session["username"] = user["username"]
                        csrf_token()

                        return redirect("/")
                except Exception:
                    error = "Registrace se nepovedla. Zkus to znovu."

    content = f"""
    <div class="card" style="max-width:440px;margin:55px auto">
        <div style="text-align:center;margin-bottom:25px">
            <div class="logo" style="font-size:42px">pixora.</div>
            <h1 class="section-title">Vytvoř si účet</h1>
            <p class="muted">Přidej se do naší komunity.</p>
        </div>

        <form method="POST">
            {csrf_input()}
            <label>Uživatelské jméno</label>
            <input class="input" name="username" maxlength="24"
                   placeholder="např. jirka123" required>

            <label>Heslo</label>
            <input class="input" type="password" name="password"
                   placeholder="Minimálně 8 znaků" required>

            <p style="color:#ff7373;margin-bottom:15px">{esc(error)}</p>

            <button class="btn" style="width:100%">Vytvořit účet</button>
        </form>

        <p class="muted" style="text-align:center;margin-top:20px">
            Už máš účet? <a href="/login" style="color:#bd8aff">Přihlas se</a>
        </p>
    </div>
    """
    return page(content, "Registrace")


# ==========================================
# PŘIHLÁŠENÍ
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if logged():
        return redirect("/")

    error = ""

    if request.method == "POST":
        if not check_csrf():
            error = "Neplatný bezpečnostní token."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            try:
                result = supabase.table("users").select("*").eq(
                    "username", username
                ).limit(1).execute().data

                if result and check_password_hash(
                    result[0]["password"], password
                ):
                    user = result[0]
                    session.clear()
                    session["user_id"] = user["id"]
                    session["username"] = user["username"]
                    csrf_token()
                    return redirect("/")
                else:
                    error = "Nesprávné jméno nebo heslo."
            except Exception:
                error = "Přihlášení se nepovedlo."

    content = f"""
    <div class="card" style="max-width:440px;margin:55px auto">
        <div style="text-align:center;margin-bottom:25px">
            <div class="logo" style="font-size:42px">pixora.</div>
            <h1 class="section-title">Vítej zpět</h1>
            <p class="muted">Přihlas se ke svému účtu.</p>
        </div>

        <form method="POST">
            {csrf_input()}
            <label>Uživatelské jméno</label>
            <input class="input" name="username" required>

            <label>Heslo</label>
            <input class="input" type="password" name="password" required>

            <p style="color:#ff7373;margin-bottom:15px">{esc(error)}</p>

            <button class="btn" style="width:100%">Přihlásit se</button>
        </form>

        <p class="muted" style="text-align:center;margin-top:20px">
            Nemáš účet? <a href="/register" style="color:#bd8aff">Registrace</a>
        </p>
    </div>
    """
    return page(content, "Přihlášení")


# ==========================================
# ODHLÁŠENÍ
# ==========================================

@app.route("/logout")
@login_required
def logout():
    session.clear()
    return redirect("/login")


# ==========================================
# SLEDOVÁNÍ UŽIVATELŮ
# ==========================================

def follow_button(user_id):
    my_id = session.get("user_id")

    if not my_id or my_id == user_id:
        return ""

    following = get_following(my_id)
    is_following = user_id in following

    label = "Sleduješ" if is_following else "Sledovat"
    button_class = "btn btn-secondary" if is_following else "btn"

    return f"""
    <form method="POST" action="/follow/{user_id}" data-ajax>
        {csrf_input()}
        <button class="{button_class}" type="submit">
            {label}
        </button>
    </form>
    """


@app.route("/follow/<int:user_id>", methods=["POST"])
@login_required
def follow(user_id):
    if not check_csrf():
        return jsonify({"success": False, "error": "Neplatný token."}), 403

    my_id = session["user_id"]

    if my_id == user_id:
        return jsonify({"success": False, "error": "Nemůžeš sledovat sám sebe."}), 400

    try:
        target = supabase.table("users").select("id").eq(
            "id", user_id
        ).limit(1).execute().data

        if not target:
            return jsonify({"success": False, "error": "Uživatel neexistuje."}), 404

        existing = supabase.table("follows").select("id").eq(
            "follower_id", my_id
        ).eq("followed_id", user_id).execute().data

        if existing:
            supabase.table("follows").delete().eq(
                "follower_id", my_id
            ).eq("followed_id", user_id).execute()
            following = False
        else:
            supabase.table("follows").insert({
                "follower_id": my_id,
                "followed_id": user_id
            }).execute()
            following = True

            # Upozornění přidáme v další části.

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({
                "success": True,
                "following": following
            })

        return redirect(safe_back("/"))

    except Exception:
        return jsonify({
            "success": False,
            "error": "Sledování se nepovedlo."
        }), 500


# ==========================================
# PROFIL UŽIVATELE
# ==========================================

@app.route("/profile/<int:user_id>")
@login_required
def profile(user_id):
    try:
        users = supabase.table("users").select("*").eq(
            "id", user_id
        ).limit(1).execute().data

        if not users:
            return page(
                '<div class="card empty">Tento profil neexistuje.</div>',
                "Profil"
            )

        user = users[0]

        avatar = get_avatar(user_id)

        posts = supabase.table("posts").select("*").eq(
            "user_id", user_id
        ).order("created_at", desc=True).execute().data or []

        followers = supabase.table("follows").select("id").eq(
            "followed_id", user_id
        ).execute().data or []

        following = supabase.table("follows").select("id").eq(
            "follower_id", user_id
        ).execute().data or []

        avatar_html = (
            f'<img class="avatar" src="{esc(avatar)}">'
            if avatar else
            '<div class="avatar"></div>'
        )

        own_profile = session["user_id"] == user_id

        controls = ""

        if own_profile:
            controls = f"""
            <form method="POST" action="/avatar" enctype="multipart/form-data">
                {csrf_input()}
                <label class="muted">Změnit profilovou fotku</label>
                <input class="input" type="file" name="avatar"
                       accept="image/*" required>
                <button class="btn">Nahrát fotku</button>
            </form>

            <form method="POST" action="/avatar/remove" style="margin-top:10px">
                {csrf_input()}
                <button class="btn btn-secondary">Odebrat fotku</button>
            </form>
            """
        else:
            controls = follow_button(user_id)

        post_html = render_posts(posts) if posts else (
            '<div class="card empty">Zatím žádné příspěvky.</div>'
        )

        content = f"""
        <div class="profile-card" style="overflow:hidden">
            <div class="profile-cover"></div>

            <div class="profile-info">
                {avatar_html}

                <div style="margin-top:12px">
                    <h1 class="section-title" style="margin-bottom:3px">
                        {esc(user["username"])}
                    </h1>
                    <p class="muted">@{esc(user["username"])}</p>
                </div>

                <div class="profile-stats">
                    <div>
                        <strong>{len(posts)}</strong>
                        <span>Příspěvky</span>
                    </div>
                    <div>
                        <strong>{len(followers)}</strong>
                        <span>Sledující</span>
                    </div>
                    <div>
                        <strong>{len(following)}</strong>
                        <span>Sleduje</span>
                    </div>
                </div>

                <div style="margin-top:20px">{controls}</div>
            </div>
        </div>

        <h2 class="section-title" style="margin-top:25px">Příspěvky</h2>
        {post_html}
        """

        return page(content, user["username"], "profile")

    except Exception:
        return page(
            '<div class="card empty">Profil se nepodařilo načíst.</div>',
            "Profil"
        )


# ==========================================
# PROFILOVÁ FOTKA
# ==========================================

@app.route("/avatar", methods=["POST"])
@login_required
def upload_avatar():
    if not check_csrf():
        return redirect("/")

    file = request.files.get("avatar")
    avatar_url = upload_file(file, "photos", ALLOWED_IMAGES)

    if not avatar_url:
        return redirect(f'/profile/{session["user_id"]}')

    try:
        existing = supabase.table("profiles").select("user_id").eq(
            "user_id", session["user_id"]
        ).execute().data

        if existing:
            supabase.table("profiles").update({
                "avatar": avatar_url
            }).eq("user_id", session["user_id"]).execute()
        else:
            supabase.table("profiles").insert({
                "user_id": session["user_id"],
                "avatar": avatar_url
            }).execute()

    except Exception:
        pass

    return redirect(f'/profile/{session["user_id"]}')


@app.route("/avatar/remove", methods=["POST"])
@login_required
def remove_avatar():
    if not check_csrf():
        return redirect("/")

    try:
        supabase.table("profiles").update({
            "avatar": None
        }).eq("user_id", session["user_id"]).execute()
    except Exception:
        pass

    return redirect(f'/profile/{session["user_id"]}')

# ==========================================
# VYKRESLENÍ PŘÍSPĚVKŮ
# ==========================================

def render_posts(posts):
    if not posts:
        return '<div class="card empty">Zatím tu nic není.</div>'

    output = ""

    for post in posts:
        post_id = post["id"]
        user_id = post["user_id"]
        filename = post["filename"]

        username = get_username(user_id)
        avatar = get_avatar(user_id)

        avatar_html = (
            f'<img class="avatar" src="{esc(avatar)}">'
            if avatar else
            '<div class="avatar"></div>'
        )

        likes = supabase.table("likes").select("id,user_id").eq(
            "post_id", post_id
        ).execute().data or []

        comments = supabase.table("comments").select("*").eq(
            "post_id", post_id
        ).order("created_at").execute().data or []

        liked = any(
            like["user_id"] == session["user_id"]
            for like in likes
        )

        like_label = "♥ Líbí se ti" if liked else "♡ To se mi líbí"

        comment_html = ""

        for comment in comments:
            comment_user = get_username(comment["user_id"])

            comment_html += f"""
            <div class="comment">
                <strong>{esc(comment_user)}</strong>
                {esc(comment["content"])}
            </div>
            """

        output += f"""
        <article class="post-card">
            <div class="post-header">
                {avatar_html}
                <div>
                    <a href="/profile/{user_id}">
                        <strong>{esc(username)}</strong>
                    </a>
                    <div class="muted" style="font-size:12px">
                        Pixora příspěvek
                    </div>
                </div>
            </div>

            <img class="post-image"
                 src="{esc(filename)}"
                 alt="Příspěvek uživatele {esc(username)}"
                 loading="lazy">

            <div class="post-actions">
                <form method="POST" action="/like/{post_id}" data-ajax>
                    {csrf_input()}
                    <button class="action" type="submit">
                        {like_label} · {len(likes)}
                    </button>
                </form>

                <span class="action">
                    ♧ {len(comments)} komentářů
                </span>
            </div>

            <div class="comments">
                {comment_html}

                <form method="POST"
                      action="/comment/{post_id}"
                      data-ajax
                      style="display:flex;gap:8px;margin-top:12px">
                    {csrf_input()}
                    <input class="input"
                           name="content"
                           placeholder="Napiš komentář..."
                           maxlength="500"
                           required
                           style="margin:0">
                    <button class="btn" type="submit">Odeslat</button>
                </form>
            </div>
        </article>
        """

    return output


# ==========================================
# HLAVNÍ STRÁNKA
# ==========================================

@app.route("/")
@login_required
def home():
    try:
        posts = supabase.table("posts").select("*").order(
            "created_at", desc=True
        ).execute().data or []

        stories = supabase.table("stories").select("*").order(
            "created_at", desc=True
        ).execute().data or []

        now = datetime.now(timezone.utc)

        active_stories = []

        for story in stories:
            try:
                expires = datetime.fromisoformat(
                    story["expires_at"].replace("Z", "+00:00")
                )
                if expires > now:
                    active_stories.append(story)
            except Exception:
                continue

        story_users = {}

        for story in active_stories:
            story_users[story["user_id"]] = story

        story_html = ""

        for story_user_id, story in story_users.items():
            story_username = get_username(story_user_id)
            story_avatar = get_avatar(story_user_id)

            image = story_avatar or story["filename"]

            story_html += f"""
            <a class="story" href="/story/{story['id']}">
                <div class="story-ring">
                    <img src="{esc(image)}">
                </div>
                <span>{esc(story_username[:10])}</span>
            </a>
            """

        if not story_html:
            story_html = '<div class="muted">Zatím žádné příběhy.</div>'

        post_html = render_posts(posts)

        content = f"""
        <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center">
                <div>
                    <h1 class="section-title" style="margin-bottom:4px">
                        Tvůj feed
                    </h1>
                    <p class="muted">Co je u tebe nového?</p>
                </div>
                <span style="font-size:28px">✦</span>
            </div>
        </div>

        <div class="card">
            <h2 class="section-title" style="font-size:19px">
                Stories
            </h2>
            <div class="stories">
                {story_html}
            </div>
            <a href="/stories/upload" class="btn btn-secondary"
               style="display:inline-block;margin-top:12px">
                + Přidat příběh
            </a>
        </div>

        <div class="card">
            <h2 class="section-title" style="font-size:19px">
                Vytvořit příspěvek
            </h2>

            <form method="POST" action="/upload"
                  enctype="multipart/form-data">
                {csrf_input()}
                <input class="input" type="file" name="photo"
                       accept="image/*" required>
                <button class="btn" style="width:100%">
                    + Sdílet příspěvek
                </button>
            </form>
        </div>

        {post_html}
        """

        return page(content, "Domů", "home")

    except Exception:
        return page(
            '<div class="card empty">Feed se nepodařilo načíst. Zkus to později.</div>',
            "Domů"
        )


# ==========================================
# NAHRÁNÍ PŘÍSPĚVKU
# ==========================================

@app.route("/upload", methods=["POST"])
@login_required
def upload_post():
    if not check_csrf():
        return redirect("/")

    file = request.files.get("photo")
    photo_url = upload_file(file, "photos", ALLOWED_IMAGES)

    if not photo_url:
        return page(
            '<div class="card empty">Fotku se nepodařilo nahrát. Zkontroluj její formát.</div>',
            "Chyba"
        )

    try:
        supabase.table("posts").insert({
            "filename": photo_url,
            "user_id": session["user_id"]
        }).execute()

        return redirect("/")

    except Exception:
        return page(
            '<div class="card empty">Příspěvek se nepodařilo uložit.</div>',
            "Chyba"
        )


# ==========================================
# LAJKOVÁNÍ
# ==========================================

@app.route("/like/<int:post_id>", methods=["POST"])
@login_required
def like_post(post_id):
    if not check_csrf():
        return jsonify({
            "success": False,
            "error": "Neplatný bezpečnostní token."
        }), 403

    my_id = session["user_id"]

    try:
        post = supabase.table("posts").select("id").eq(
            "id", post_id
        ).limit(1).execute().data

        if not post:
            return jsonify({
                "success": False,
                "error": "Příspěvek neexistuje."
            }), 404

        existing = supabase.table("likes").select("id").eq(
            "post_id", post_id
        ).eq("user_id", my_id).execute().data

        if existing:
            supabase.table("likes").delete().eq(
                "post_id", post_id
            ).eq("user_id", my_id).execute()
            liked = False
        else:
            supabase.table("likes").insert({
                "post_id": post_id,
                "user_id": my_id
            }).execute()
            liked = True

        count = supabase.table("likes").select(
            "id"
        ).eq("post_id", post_id).execute().data or []

        return jsonify({
            "success": True,
            "liked": liked,
            "count": len(count)
        })

    except Exception:
        return jsonify({
            "success": False,
            "error": "Lajk se nepodařilo uložit."
        }), 500


# ==========================================
# KOMENTÁŘE
# ==========================================

@app.route("/comment/<int:post_id>", methods=["POST"])
@login_required
def add_comment(post_id):
    if not check_csrf():
        return jsonify({
            "success": False,
            "error": "Neplatný bezpečnostní token."
        }), 403

    content = request.form.get("content", "").strip()

    if not content:
        return jsonify({
            "success": False,
            "error": "Komentář nemůže být prázdný."
        }), 400

    if len(content) > 500:
        return jsonify({
            "success": False,
            "error": "Komentář je příliš dlouhý."
        }), 400

    try:
        post = supabase.table("posts").select("id").eq(
            "id", post_id
        ).limit(1).execute().data

        if not post:
            return jsonify({
                "success": False,
                "error": "Příspěvek neexistuje."
            }), 404

        supabase.table("comments").insert({
            "post_id": post_id,
            "user_id": session["user_id"],
            "content": content
        }).execute()

        return jsonify({
            "success": True
        })

    except Exception:
        return jsonify({
            "success": False,
            "error": "Komentář se nepodařilo uložit."
        }), 500


# ==========================================
# OBJEVOVAT
# ==========================================

@app.route("/explore")
@login_required
def explore():
    query = request.args.get("q", "").strip()

    try:
        users = get_users()

        if query:
            users = [
                user for user in users
                if query.lower() in user["username"].lower()
            ]

        users = [
            user for user in users
            if user["id"] != session["user_id"]
        ]

        users_html = ""

        for user in users[:40]:
            avatar = get_avatar(user["id"])

            avatar_html = (
                f'<img class="avatar" src="{esc(avatar)}">'
                if avatar else
                '<div class="avatar"></div>'
            )

            users_html += f"""
            <div class="card"
                 style="display:flex;align-items:center;gap:12px">
                {avatar_html}
                <div style="flex:1">
                    <strong>{esc(user["username"])}</strong>
                    <div class="muted" style="font-size:12px">
                        Uživatel Pixory
                    </div>
                </div>
                <a class="btn btn-secondary"
                   href="/profile/{user['id']}">
                    Profil
                </a>
            </div>
            """

        if not users_html:
            users_html = '<div class="card empty">Žádní uživatelé nenalezeni.</div>'

        content = f"""
        <div class="card">
            <h1 class="section-title">Objevovat</h1>
            <p class="muted">Najdi nové lidi na Pixore.</p>

            <form method="GET">
                <input class="input" name="q"
                       value="{esc(query)}"
                       placeholder="Hledat uživatele...">
                <button class="btn">Hledat</button>
            </form>
        </div>

        <h2 class="section-title">Uživatelé</h2>
        {users_html}
        """

        return page(content, "Objevovat", "explore")

    except Exception:
        return page(
            '<div class="card empty">Vyhledávání se nepodařilo načíst.</div>',
            "Objevovat"
        )

# ==========================================
# REELS
# ==========================================

@app.route("/reels")
@login_required
def reels():
    try:
        videos = supabase.table("reels").select("*").order(
            "created_at", desc=True
        ).execute().data or []

        output = ""

        for reel in videos:
            username = get_username(reel["user_id"])

            likes = supabase.table("reel_likes").select("id,user_id").eq(
                "reel_id", reel["id"]
            ).execute().data or []

            liked = any(
                like["user_id"] == session["user_id"]
                for like in likes
            )

            music_html = ""

            if reel.get("music_track_id"):
                tracks = supabase.table("music_tracks").select(
                    "title,artist"
                ).eq("id", reel["music_track_id"]).limit(1).execute().data or []

                if tracks:
                    music_html = f"""
                    <p class="muted" style="margin-top:8px">
                        ♪ {esc(tracks[0]["title"])} – {esc(tracks[0]["artist"])}
                    </p>
                    """

            output += f"""
            <article class="card" style="margin-bottom:25px">
                <div style="display:flex;align-items:center;gap:12px;margin-bottom:15px">
                    <a href="/profile/{reel['user_id']}">
                        <strong>{esc(username)}</strong>
                    </a>
                    <span class="muted">· Reel</span>
                </div>

                <video class="reel-video" controls playsinline preload="metadata">
                    <source src="{esc(reel['filename'])}">
                </video>

                <p style="margin-top:12px">{esc(reel.get("caption", ""))}</p>

                {music_html}

                <form method="POST" action="/reel/like/{reel['id']}"
                      style="margin-top:12px">
                    {csrf_input()}
                    <button class="btn btn-secondary">
                        {"♥ Líbí se ti" if liked else "♡ To se mi líbí"}
                        · {len(likes)}
                    </button>
                </form>
            </article>
            """

        if not output:
            output = '<div class="card empty">Zatím žádná Reels videa.</div>'

        content = f"""
        <div class="card">
            <h1 class="section-title">Reels</h1>
            <p class="muted">Krátká videa od lidí na Pixore.</p>
            <a href="/reels/upload" class="btn" style="display:inline-block;margin-top:15px">
                + Přidat Reel
            </a>
        </div>
        {output}
        """

        return page(content, "Reels", "reels")

    except Exception:
        return page(
            '<div class="card empty">Reels se nepodařilo načíst.</div>',
            "Reels"
        )


# ==========================================
# NAHRÁNÍ REELU
# ==========================================

@app.route("/reels/upload", methods=["GET", "POST"])
@login_required
def upload_reel():
    error = ""

    if request.method == "POST":
        if not check_csrf():
            error = "Neplatný bezpečnostní token."
        else:
            file = request.files.get("video")
            caption = request.form.get("caption", "").strip()
            music_id = request.form.get("music_track_id", "").strip()

            if len(caption) > 500:
                error = "Popisek je příliš dlouhý."
            else:
                video_url = upload_file(file, "videos", ALLOWED_VIDEOS)

                if not video_url:
                    error = "Video se nepodařilo nahrát."

                else:
                    try:
                        music_track_id = int(music_id) if music_id else None

                        if music_track_id:
                            track = supabase.table("music_tracks").select(
                                "id"
                            ).eq("id", music_track_id).limit(1).execute().data

                            if not track:
                                music_track_id = None

                        supabase.table("reels").insert({
                            "user_id": session["user_id"],
                            "filename": video_url,
                            "caption": caption,
                            "music_track_id": music_track_id
                        }).execute()

                        return redirect("/reels")

                    except Exception:
                        error = "Reel se nepodařilo uložit."

    try:
        tracks = supabase.table("music_tracks").select(
            "id,title,artist"
        ).order("title").execute().data or []
    except Exception:
        tracks = []

    options = '<option value="">Bez hudby</option>'

    for track in tracks:
        options += f"""
        <option value="{track['id']}">
            {esc(track["title"])} – {esc(track["artist"])}
        </option>
        """

    content = f"""
    <div class="card">
        <h1 class="section-title">Přidat Reel</h1>
        <p class="muted">Nahraj krátké video.</p>

        <form method="POST" enctype="multipart/form-data">
            {csrf_input()}

            <label>Video</label>
            <input class="input" type="file" name="video"
                   accept="video/mp4,video/webm,video/quicktime" required>

            <label>Popisek</label>
            <textarea class="input" name="caption"
                      maxlength="500" rows="3"
                      placeholder="O čem je tvoje video?"></textarea>

            <label>Hudba</label>
            <select class="input" name="music_track_id">
                {options}
            </select>

            <p style="color:#ff7373">{esc(error)}</p>

            <button class="btn" style="width:100%">Zveřejnit Reel</button>
        </form>
    </div>
    """

    return page(content, "Nový Reel")


# ==========================================
# LAJKY REELS
# ==========================================

@app.route("/reel/like/<int:reel_id>", methods=["POST"])
@login_required
def like_reel(reel_id):
    if not check_csrf():
        return redirect("/reels")

    my_id = session["user_id"]

    try:
        reel = supabase.table("reels").select("id").eq(
            "id", reel_id
        ).limit(1).execute().data

        if not reel:
            return redirect("/reels")

        existing = supabase.table("reel_likes").select("id").eq(
            "reel_id", reel_id
        ).eq("user_id", my_id).execute().data

        if existing:
            supabase.table("reel_likes").delete().eq(
                "reel_id", reel_id
            ).eq("user_id", my_id).execute()
        else:
            supabase.table("reel_likes").insert({
                "reel_id": reel_id,
                "user_id": my_id
            }).execute()

    except Exception:
        pass

    return redirect("/reels")


# ==========================================
# STORIES – NAHRÁNÍ
# ==========================================

@app.route("/stories/upload", methods=["GET", "POST"])
@login_required
def upload_story():
    error = ""

    if request.method == "POST":
        if not check_csrf():
            error = "Neplatný bezpečnostní token."
        else:
            file = request.files.get("story")
            ext = file_extension(file.filename) if file and file.filename else ""

            if ext in ALLOWED_IMAGES:
                bucket = "photos"
                media_type = "image"
                allowed = ALLOWED_IMAGES
            elif ext in ALLOWED_VIDEOS:
                bucket = "videos"
                media_type = "video"
                allowed = ALLOWED_VIDEOS
            else:
                bucket = None
                media_type = None
                allowed = set()

            story_url = upload_file(file, bucket, allowed) if bucket else None

            if not story_url:
                error = "Nepodporovaný formát nebo chyba nahrávání."
            else:
                try:
                    supabase.table("stories").insert({
                        "user_id": session["user_id"],
                        "filename": story_url,
                        "media_type": media_type
                    }).execute()

                    return redirect("/")
                except Exception:
                    error = "Story se nepodařilo uložit."

    content = f"""
    <div class="card">
        <h1 class="section-title">Nová Story</h1>
        <p class="muted">Příběh bude dostupný 24 hodin.</p>

        <form method="POST" enctype="multipart/form-data">
            {csrf_input()}

            <input class="input" type="file" name="story"
                   accept="image/*,video/mp4,video/webm,video/quicktime"
                   required>

            <p style="color:#ff7373">{esc(error)}</p>

            <button class="btn" style="width:100%">Sdílet Story</button>
        </form>
    </div>
    """

    return page(content, "Nová Story")


# ==========================================
# ZOBRAZENÍ STORY
# ==========================================

@app.route("/story/<int:story_id>")
@login_required
def view_story(story_id):
    try:
        stories = supabase.table("stories").select("*").eq(
            "id", story_id
        ).limit(1).execute().data or []

        if not stories:
            return redirect("/")

        story = stories[0]

        expires = datetime.fromisoformat(
            story["expires_at"].replace("Z", "+00:00")
        )

        if expires <= datetime.now(timezone.utc):
            return redirect("/")

        username = get_username(story["user_id"])

        supabase.table("story_views").upsert({
            "story_id": story_id,
            "viewer_id": session["user_id"]
        }, on_conflict="story_id,viewer_id").execute()

        if story["media_type"] == "video":
            media = f"""
            <video controls autoplay playsinline class="reel-video">
                <source src="{esc(story["filename"])}">
            </video>
            """
        else:
            media = f"""
            <img src="{esc(story["filename"])}"
                 style="width:100%;max-height:75vh;object-fit:contain">
            """

        content = f"""
        <div class="card">
            <div style="display:flex;justify-content:space-between;margin-bottom:15px">
                <strong>{esc(username)}</strong>
                <a href="/" class="muted">Zavřít ×</a>
            </div>

            {media}

            <p class="muted" style="margin-top:15px">
                Tento příběh po 24 hodinách zmizí.
            </p>
        </div>
        """

        return page(content, "Story")

    except Exception:
        return redirect("/")


# ==========================================
# HUDEBNÍ KNIHOVNA
# ==========================================

@app.route("/music")
@login_required
def music_library():
    try:
        tracks = supabase.table("music_tracks").select(
            "*"
        ).order("title").execute().data or []

        output = ""

        for track in tracks:
            audio_url = supabase.storage.from_(
                "music"
            ).get_public_url(track["filename"])

            output += f"""
            <div class="card">
                <strong>{esc(track["title"])}</strong>
                <p class="muted">{esc(track["artist"])}</p>

                <audio controls style="width:100%;margin-top:12px">
                    <source src="{esc(audio_url)}">
                </audio>
            </div>
            """

        if not output:
            output = '<div class="card empty">Hudební knihovna je zatím prázdná.</div>'

        content = f"""
        <div class="card">
            <h1 class="section-title">Hudební knihovna</h1>
            <p class="muted">
                Hudba dostupná pro Reels.
            </p>
        </div>
        {output}
        """

        return page(content, "Hudba")

    except Exception:
        return page(
            '<div class="card empty">Hudbu se nepodařilo načíst.</div>',
            "Hudba"
        )


# ==========================================
# ADMIN – PŘIDÁNÍ HUDBY
# ==========================================

@app.route("/admin/music", methods=["GET", "POST"])
@login_required
def admin_music():
    if not ADMIN_PASSWORD:
        return page('<div class="card empty">Admin není nastaven.</div>')

    if not session.get("is_admin"):
        return redirect("/admin")

    error = ""

    if request.method == "POST":
        if not check_csrf():
            error = "Neplatný bezpečnostní token."
        else:
            title = request.form.get("title", "").strip()
            artist = request.form.get("artist", "").strip()
            file = request.files.get("music")

            if not title or not artist:
                error = "Vyplň název a interpreta."
            else:
                music_url = upload_file(file, "music", ALLOWED_AUDIO)

                if not music_url:
                    error = "Hudbu se nepodařilo nahrát."
                else:
                    try:
                        filename = music_url.rsplit("/", 1)[-1]

                        supabase.table("music_tracks").insert({
                            "title": title,
                            "artist": artist,
                            "filename": filename
                        }).execute()

                        return redirect("/music")

                    except Exception:
                        error = "Hudbu se nepodařilo uložit."

    content = f"""
    <div class="card">
        <h1 class="section-title">Přidat hudbu</h1>

        <form method="POST" enctype="multipart/form-data">
            {csrf_input()}

            <input class="input" name="title"
                   placeholder="Název skladby" required>

            <input class="input" name="artist"
                   placeholder="Interpret" required>

            <input class="input" type="file" name="music"
                   accept="audio/*" required>

            <p style="color:#ff7373">{esc(error)}</p>

            <button class="btn">Nahrát hudbu</button>
        </form>
    </div>
    """

    return page(content, "Admin – hudba")


# ==========================================
# ADMIN PŘIHLÁŠENÍ
# ==========================================

@app.route("/admin", methods=["GET", "POST"])
@login_required
def admin_login():
    error = ""

    if request.method == "POST":
        if not check_csrf():
            error = "Neplatný bezpečnostní token."
        elif ADMIN_PASSWORD and secrets.compare_digest(
            request.form.get("password", ""),
            ADMIN_PASSWORD
        ):
            session["is_admin"] = True
            return redirect("/admin/music")
        else:
            error = "Nesprávné heslo."

    content = f"""
    <div class="card">
        <h1 class="section-title">Admin přihlášení</h1>

        <form method="POST">
            {csrf_input()}
            <input class="input" type="password"
                   name="password" placeholder="Admin heslo" required>
            <p style="color:#ff7373">{esc(error)}</p>
            <button class="btn">Přihlásit jako admin</button>
        </form>
    </div>
    """

    return page(content, "Admin")

# ==========================================
# CHAT – SEZNAM KONVERZACÍ
# ==========================================

@app.route("/messages")
@login_required
def messages():
    my_id = session["user_id"]

    try:
        sent = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).eq("sender_id", my_id).execute().data or []

        received = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).eq("receiver_id", my_id).execute().data or []

        conversations = set()

        for msg in sent + received:
            other_id = (
                msg["receiver_id"]
                if msg["sender_id"] == my_id
                else msg["sender_id"]
            )
            conversations.add(other_id)

        output = ""

        for user_id in conversations:
            username = get_username(user_id)
            avatar = get_avatar(user_id)

            avatar_html = (
                f'<img class="avatar" src="{esc(avatar)}">'
                if avatar else
                '<div class="avatar"></div>'
            )

            output += f"""
            <a href="/chat/{user_id}" class="card"
               style="display:flex;align-items:center;gap:14px">
                {avatar_html}
                <div>
                    <strong>{esc(username)}</strong>
                    <p class="muted" style="font-size:12px">
                        Otevřít konverzaci
                    </p>
                </div>
            </a>
            """

        if not output:
            output = """
            <div class="card empty">
                Zatím nemáš žádné konverzace.
                <br><br>
                Najdi někoho na stránce Objevovat.
            </div>
            """

        content = f"""
        <div class="card">
            <h1 class="section-title">Zprávy</h1>
            <p class="muted">Tvoje soukromé konverzace.</p>
        </div>

        {output}
        """

        return page(content, "Zprávy")

    except Exception:
        return page(
            '<div class="card empty">Zprávy se nepodařilo načíst. Zkontroluj tabulku messages.</div>',
            "Zprávy"
        )


# ==========================================
# CHAT – KONKRÉTNÍ KONVERZACE
# ==========================================

@app.route("/chat/<int:user_id>", methods=["GET", "POST"])
@login_required
def chat(user_id):
    my_id = session["user_id"]

    if user_id == my_id:
        return redirect("/messages")

    target = supabase.table("users").select("id,username").eq(
        "id", user_id
    ).limit(1).execute().data

    if not target:
        return redirect("/messages")

    username = target[0]["username"]

    if request.method == "POST":
        if not check_csrf():
            return jsonify({
                "success": False,
                "error": "Neplatný bezpečnostní token."
            }), 403

        content = request.form.get("content", "").strip()

        if not content:
            return jsonify({
                "success": False,
                "error": "Zpráva nemůže být prázdná."
            }), 400

        if len(content) > 2000:
            return jsonify({
                "success": False,
                "error": "Zpráva je příliš dlouhá."
            }), 400

        try:
            supabase.table("messages").insert({
                "sender_id": my_id,
                "receiver_id": user_id,
                "content": content
            }).execute()

            return jsonify({"success": True})

        except Exception:
            return jsonify({
                "success": False,
                "error": "Zprávu se nepodařilo odeslat."
            }), 500

    content = f"""
    <div class="card">
        <div style="display:flex;align-items:center;gap:12px">
            <a href="/messages" class="btn btn-secondary">←</a>
            <div>
                <h2>{esc(username)}</h2>
                <p class="muted">Pixora chat</p>
            </div>
        </div>
    </div>

    <div class="card">
        <div id="chat-messages"
             style="height:420px;overflow-y:auto;display:flex;flex-direction:column">
            <div class="empty">Načítám zprávy...</div>
        </div>

        <form id="chat-form" method="POST"
              action="/chat/{user_id}"
              style="display:flex;gap:8px;margin-top:15px">
            {csrf_input()}
            <input class="input" name="content"
                   id="chat-input"
                   maxlength="2000"
                   placeholder="Napiš zprávu..."
                   required style="margin:0">
            <button class="btn">Odeslat</button>
        </form>
    </div>

    <script>
    (() => {{
        const box = document.getElementById("chat-messages");
        const form = document.getElementById("chat-form");
        const input = document.getElementById("chat-input");
        const currentUser = Number(document.body.dataset.userId);

        function addBubble(message) {{
            const bubble = document.createElement("div");
            bubble.className = "chat-bubble " +
                (Number(message.sender_id) === currentUser ? "chat-mine" : "");

            const text = document.createElement("div");
            text.textContent = message.content || "";
            bubble.appendChild(text);

            box.appendChild(bubble);
        }}

        async function loadMessages() {{
            try {{
                const response = await fetch(
                    "/chat/{user_id}/messages",
                    {{cache: "no-store"}}
                );

                if (!response.ok) return;

                const messages = await response.json();
                box.replaceChildren();

                if (!messages.length) {{
                    const empty = document.createElement("div");
                    empty.className = "empty";
                    empty.textContent = "Začni konverzaci!";
                    box.appendChild(empty);
                }} else {{
                    messages.forEach(addBubble);
                }}

                box.scrollTop = box.scrollHeight;

            }} catch (error) {{
                console.error("Chat se nepodařilo načíst.");
            }}
        }}

        form.addEventListener("submit", async event => {{
            event.preventDefault();

            const data = new FormData(form);

            try {{
                const response = await fetch(form.action, {{
                    method: "POST",
                    body: data,
                    headers: {{
                        "X-Requested-With": "XMLHttpRequest"
                    }}
                }});

                const result = await response.json();

                if (result.success) {{
                    input.value = "";
                    await loadMessages();
                }} else {{
                    alert(result.error || "Zprávu se nepodařilo odeslat.");
                }}

            }} catch (error) {{
                alert("Nepodařilo se spojit se serverem.");
            }}
        }});

        loadMessages();
        setInterval(loadMessages, 3000);
    }})();
    </script>
    """

    return page(content, f"Chat – {username}")


# ==========================================
# CHAT – NAČÍTÁNÍ ZPRÁV
# ==========================================

@app.route("/chat/<int:user_id>/messages")
@login_required
def chat_messages(user_id):
    my_id = session["user_id"]

    if user_id == my_id:
        return jsonify({"error": "Neplatný chat"}), 400

    try:
        target = supabase.table("users").select("id").eq(
            "id", user_id
        ).limit(1).execute().data

        if not target:
            return jsonify({"error": "Uživatel neexistuje"}), 404

        msgs = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).or_(
            f"and(sender_id.eq.{my_id},receiver_id.eq.{user_id}),"
            f"and(sender_id.eq.{user_id},receiver_id.eq.{my_id})"
        ).order("created_at").execute().data or []

        return jsonify(msgs)

    except Exception:
        return jsonify({
            "error": "Chyba při načítání zpráv"
        }), 500


# ==========================================
# UPOZORNĚNÍ
# ==========================================

@app.route("/notifications")
@login_required
def notifications():
    my_id = session["user_id"]

    try:
        rows = supabase.table("notifications").select(
            "*"
        ).eq("user_id", my_id).order(
            "created_at", desc=True
        ).limit(50).execute().data or []

        output = ""

        for item in rows:
            text = item.get("content") or item.get("message") or "Nové upozornění"

            output += f"""
            <div class="card">
                <p>{esc(text)}</p>
                <span class="muted" style="font-size:12px">
                    {esc(item.get("created_at", ""))}
                </span>
            </div>
            """

        if not output:
            output = """
            <div class="card empty">
                Zatím nemáš žádná upozornění.
            </div>
            """

        return page(
            f'<h1 class="section-title">Upozornění</h1>{output}',
            "Upozornění"
        )

    except Exception:
        return page(
            '<div class="card empty">Upozornění zatím nejsou dostupná. Je potřeba ověřit strukturu tabulky notifications.</div>',
            "Upozornění"
        )


# ==========================================
# MAZÁNÍ PŘÍSPĚVKŮ
# ==========================================

@app.route("/delete/<int:post_id>", methods=["POST"])
@login_required
def delete_photo(post_id):
    if not check_csrf():
        return redirect("/")

    my_id = session["user_id"]

    try:
        post = supabase.table("posts").select("*").eq(
            "id", post_id
        ).limit(1).execute().data

        if not post:
            return redirect("/")

        if post[0]["user_id"] != my_id and not session.get("is_admin"):
            return redirect("/")

        supabase.table("likes").delete().eq(
            "post_id", post_id
        ).execute()

        supabase.table("comments").delete().eq(
            "post_id", post_id
        ).execute()

        supabase.table("posts").delete().eq(
            "id", post_id
        ).execute()

    except Exception:
        pass

    return redirect("/")


# ==========================================
# CHYBA – PŘÍLIŠ VELKÝ SOUBOR
# ==========================================

@app.errorhandler(413)
def too_large(error):
    return page(
        '<div class="card empty">Soubor je příliš velký. Maximální velikost je 100 MB.</div>',
        "Soubor je příliš velký"
    ), 413


# ==========================================
# SPUŠTĚNÍ APLIKACE
# ==========================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
