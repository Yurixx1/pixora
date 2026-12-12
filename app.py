
from flask import Flask, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from supabase import create_client
from html import escape
from urllib.parse import urlparse
import os
import secrets
import uuid

# ==========================================
# PIXORA - MODERN SOCIAL NETWORK
# ==========================================

app = Flask(__name__)

SECRET = os.environ.get("FLASK_SECRET_KEY")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

if not SECRET or not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Chybí nastavení v Renderu.")

app.secret_key = SECRET
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_SECURE"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.permanent_session_lifetime = 60 * 60 * 24 * 30

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

BUCKET = "photos"
ALLOWED = {"jpg", "jpeg", "png", "gif", "webp"}


# ==========================================
# POMOCNÉ FUNKCE
# ==========================================

def esc(value):
    return escape(str(value or ""))


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def csrf():
    return f'<input type="hidden" name="csrf" value="{csrf_token()}">'


def valid_csrf():
    return secrets.compare_digest(
        request.form.get("csrf", ""),
        session.get("csrf", "")
    )


def logged():
    return "user_id" in session


def require_login():
    if not logged():
        return redirect("/login")
    return None


def photo_url(filename):
    if not filename:
        return ""
    return supabase.storage.from_(BUCKET).get_public_url(filename)


def get_users():
    return supabase.table("users").select("id,username").execute().data


def get_profiles():
    profiles = supabase.table("profiles").select(
        "user_id,avatar"
    ).execute().data
    return {p["user_id"]: p["avatar"] for p in profiles}


def get_following():
    rows = supabase.table("follows").select(
        "followed_id"
    ).eq("follower_id", session["user_id"]).execute().data
    return {row["followed_id"] for row in rows}


def avatar(user_id, profiles):
    filename = profiles.get(user_id)

    if filename:
        return (
            f'<img class="avatar" '
            f'src="{esc(photo_url(filename))}" alt="Profilová fotka">'
        )

    return '<div class="avatar avatar-empty">P</div>'


def follow_button(user_id, following):
    if user_id == session["user_id"]:
        return '<span class="you-label">TY</span>'

    if user_id in following:
        text = "Sleduješ"
        style = "following"
    else:
        text = "Sledovat"
        style = "follow"

    return f"""
    <form method="POST" action="/follow/{user_id}" class="follow-form">
        {csrf()}
        <button class="follow-btn {style}" type="submit">{text}</button>
    </form>
    """


def safe_back(default="/"):
    ref = request.referrer
    if not ref:
        return redirect(default)

    parsed = urlparse(ref)
    if parsed.netloc and parsed.netloc != request.host:
        return redirect(default)

    return redirect(parsed.path or default)


# ==========================================
# DESIGN
# ==========================================

def page(content, title="Pixora"):
    if logged():
        nav = f"""
        <a href="/" class="nav-link">
            <span>⌂</span> Domů
        </a>
        <a href="/search" class="nav-link">
            <span>⌕</span> Hledat
        </a>
        <a href="/chats" class="nav-link">
            <span>✉</span> Zprávy
        </a>
        <a href="/profile" class="nav-link">
            <span>◉</span> Můj profil
        </a>
        """

        mobile_nav = """
        <a href="/">⌂<small>Domů</small></a>
        <a href="/search">⌕<small>Hledat</small></a>
        <a href="/chats">✉<small>Chaty</small></a>
        <a href="/profile">◉<small>Profil</small></a>
        """

        logout = f"""
        <form method="POST" action="/logout">
            {csrf()}
            <button class="logout-btn" type="submit">Odhlásit se</button>
        </form>
        """
    else:
        nav = """
        <a href="/login" class="nav-link">Přihlášení</a>
        <a href="/register" class="nav-link">Registrace</a>
        """
        mobile_nav = ""
        logout = ""

    return f"""
    <!DOCTYPE html>
    <html lang="cs">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta name="theme-color" content="#11101b">
        <title>{esc(title)} | Pixora</title>

        <style>
        * {{
            box-sizing: border-box;
        }}

        :root {{
            --bg: #11101b;
            --panel: #1b1929;
            --panel2: #242136;
            --purple: #9675ff;
            --purple2: #7654e8;
            --text: #f5f2ff;
            --muted: #a6a0bc;
            --border: #302c43;
        }}

        body {{
            margin: 0;
            background: var(--bg);
            color: var(--text);
            font-family: Inter, Arial, sans-serif;
        }}

        a {{
            color: inherit;
            text-decoration: none;
        }}

        button, input {{
            font: inherit;
        }}

        .topbar {{
            height: 72px;
            position: sticky;
            top: 0;
            z-index: 20;
            background: #171522ee;
            backdrop-filter: blur(16px);
            border-bottom: 1px solid var(--border);
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 5%;
        }}

        .logo {{
            font-size: 30px;
            font-weight: 900;
            letter-spacing: -1.5px;
            color: var(--purple);
        }}

        .logo span {{
            color: white;
        }}

        .top-right {{
            display: flex;
            align-items: center;
            gap: 18px;
        }}

        .top-right a {{
            color: var(--muted);
            font-size: 14px;
            font-weight: bold;
        }}

        .top-right a:hover {{
            color: white;
        }}

        .layout {{
            max-width: 1180px;
            margin: 32px auto;
            padding: 0 20px;
            display: grid;
            grid-template-columns: 220px minmax(0, 680px) 220px;
            gap: 25px;
            align-items: start;
        }}

        .sidebar {{
            position: sticky;
            top: 100px;
        }}

        .side-card, .card, .post, .profile-card {{
            background: var(--panel);
            border: 1px solid var(--border);
            border-radius: 19px;
            padding: 20px;
            margin-bottom: 18px;
        }}

        .side-title {{
            color: var(--muted);
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            font-weight: bold;
            margin: 5px 0 16px;
        }}

        .nav-link {{
            display: flex;
            gap: 12px;
            align-items: center;
            padding: 13px;
            margin: 4px 0;
            color: #c9c4d9;
            border-radius: 12px;
            font-weight: bold;
            transition: .2s;
        }}

        .nav-link span {{
            font-size: 22px;
        }}

        .nav-link:hover {{
            background: var(--panel2);
            color: white;
        }}

        .nav-link.active {{
            background: #34284f;
            color: var(--purple);
        }}

        .main-content {{
            min-width: 0;
        }}

        h1 {{
            font-size: 27px;
            margin: 0 0 8px;
            letter-spacing: -.5px;
        }}

        h2 {{
            font-size: 20px;
        }}

        p {{
            line-height: 1.5;
        }}

        .muted {{
            color: var(--muted);
        }}

        .hero {{
            padding: 25px;
            border-radius: 20px;
            background: linear-gradient(120deg, #33235a, #24203c 65%, #1b1929);
            border: 1px solid #55417d;
            margin-bottom: 22px;
        }}

        .hero h1 {{
            font-size: 30px;
        }}

        .hero p {{
            color: #c7bde4;
            margin-bottom: 0;
        }}

        .upload-box {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
            align-items: center;
        }}

        input {{
            background: #12111d;
            border: 1px solid var(--border);
            color: white;
            border-radius: 11px;
            padding: 13px;
            width: 100%;
            outline: none;
            margin: 8px 0;
        }}

        input:focus {{
            border-color: var(--purple);
        }}

        input[type="file"] {{
            flex: 1;
            min-width: 180px;
        }}

        button, .button {{
            border: 0;
            background: linear-gradient(135deg, var(--purple), var(--purple2));
            color: white;
            border-radius: 11px;
            padding: 11px 17px;
            font-weight: bold;
            cursor: pointer;
            transition: .2s;
            display: inline-block;
        }}

        button:hover, .button:hover {{
            transform: translateY(-2px);
            filter: brightness(1.12);
        }}

        .post {{
            padding: 17px;
            overflow: hidden;
        }}

        .post-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 14px;
        }}

        .author {{
            display: flex;
            align-items: center;
            gap: 10px;
            min-width: 0;
        }}

        .author-info {{
            min-width: 0;
        }}

        .author-name {{
            font-weight: bold;
            display: block;
            overflow-wrap: anywhere;
        }}

        .avatar {{
            width: 43px;
            height: 43px;
            border-radius: 50%;
            object-fit: cover;
            flex-shrink: 0;
            border: 2px solid #7654e8;
        }}

        .avatar-empty {{
            display: grid;
            place-items: center;
            background: linear-gradient(135deg, #9675ff, #4c35a1);
            color: white;
            font-weight: 900;
            font-size: 19px;
        }}

        .post-image {{
            display: block;
            width: 100%;
            max-height: 650px;
            object-fit: contain;
            background: #100f18;
            border-radius: 13px;
        }}

        .post-actions {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 13px;
        }}

        .like-btn {{
            background: #302541;
            color: #e7dfff;
        }}

        .comment {{
            border-top: 1px solid var(--border);
            padding: 10px 0;
            overflow-wrap: anywhere;
            font-size: 14px;
        }}

        .comment-form {{
            display: flex;
            gap: 8px;
            align-items: center;
        }}

        .comment-form input {{
            flex: 1;
            min-width: 0;
        }}

        .follow-form {{
            margin: 0;
        }}

        .follow-btn {{
            padding: 9px 13px;
            font-size: 12px;
            white-space: nowrap;
        }}

        .follow {{
            background: var(--purple2);
        }}

        .following {{
            background: #343044;
            color: #d3c9f5;
            border: 1px solid #51466c;
        }}

        .you-label {{
            font-size: 11px;
            color: var(--muted);
            font-weight: bold;
        }}

        .user-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 13px 0;
            border-bottom: 1px solid var(--border);
        }}

        .user-row:last-child {{
            border-bottom: 0;
        }}

        .profile-top {{
            display: flex;
            align-items: center;
            gap: 18px;
            flex-wrap: wrap;
        }}

        .profile-avatar {{
            width: 95px;
            height: 95px;
            border-radius: 50%;
            object-fit: cover;
            border: 3px solid var(--purple);
        }}

        .stats {{
            display: flex;
            gap: 22px;
            color: var(--muted);
            margin-top: 12px;
            font-size: 13px;
        }}

        .stats b {{
            color: white;
            display: block;
            font-size: 19px;
        }}

        .gallery {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 7px;
        }}

        .gallery img {{
            width: 100%;
            aspect-ratio: 1;
            object-fit: cover;
            border-radius: 10px;
        }}

        .message {{
            background: #29263a;
            border-radius: 15px 15px 15px 4px;
            padding: 12px 15px;
            max-width: 82%;
            width: fit-content;
            margin: 10px 0;
            overflow-wrap: anywhere;
        }}

        .mine {{
            margin-left: auto;
            background: #5d43a8;
            border-radius: 15px 15px 4px 15px;
        }}

        .chat-link {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 13px 0;
            border-bottom: 1px solid var(--border);
        }}

        .logout-btn {{
            background: #302b3e;
            color: #d4cce9;
            padding: 9px 12px;
        }}

        .error {{
            color: #ff7777;
        }}

        .empty {{
            text-align: center;
            padding: 40px 15px;
            color: var(--muted);
        }}

        .mobile-nav {{
            display: none;
        }}

        @media(max-width: 950px) {{
            .layout {{
                grid-template-columns: 190px minmax(0, 1fr);
            }}
            .right-sidebar {{
                display: none;
            }}
        }}

        @media(max-width: 650px) {{
            .topbar {{
                height: 62px;
                padding: 0 16px;
            }}
            .logo {{
                font-size: 25px;
            }}
            .top-right {{
                gap: 10px;
            }}
            .top-right a {{
                font-size: 12px;
            }}
            .layout {{
                display: block;
                margin: 18px auto;
                padding: 0 10px 80px;
            }}
            .left-sidebar {{
                display: none;
            }}
            .hero h1 {{
                font-size: 24px;
            }}
            .post {{
                padding: 12px;
                border-radius: 14px;
            }}
            .mobile-nav {{
                position: fixed;
                bottom: 0;
                left: 0;
                right: 0;
                display: flex;
                justify-content: space-around;
                background: #1b1929f5;
                backdrop-filter: blur(15px);
                border-top: 1px solid var(--border);
                padding: 10px 5px calc(10px + env(safe-area-inset-bottom));
                z-index: 30;
            }}
            .mobile-nav a {{
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 3px;
                color: #c9c4d9;
                font-size: 23px;
            }}
            .mobile-nav small {{
                font-size: 10px;
            }}
        }}
        </style>
    </head>

    <body>
        <header class="topbar">
            <a class="logo" href="/">pixora<span>.</span></a>
            <div class="top-right">
                {logout}
                {('<a href="/profile">' + esc(session.get("username")) + '</a>') if logged() else ''}
                {('<a href="/login">Přihlásit se</a>') if not logged() else ''}
            </div>
        </header>

        <div class="layout">
            <aside class="sidebar left-sidebar">
                <div class="side-card">
                    <div class="side-title">Menu</div>
                    {nav}
                </div>
                <div class="side-card">
                    <div class="side-title">O Pixora</div>
                    <p class="muted" style="font-size:13px">
                        Místo pro tvoje fotky, přátele a příběhy.
                    </p>
                    <b style="color:var(--purple)">pixora.</b>
                </div>
            </aside>

            <main class="main-content">
                {content}
            </main>

            <aside class="sidebar right-sidebar">
                <div class="side-card">
                    <div class="side-title">Pixora tip</div>
                    <b>Sdílej svoje momenty.</b>
                    <p class="muted" style="font-size:13px">
                        Najdi nové lidi a sleduj jejich příspěvky.
                    </p>
                </div>
            </aside>
        </div>

        <nav class="mobile-nav">
            {mobile_nav}
        </nav>
    </body>
    </html>
    """


# ==========================================
# VYKRESLENÍ PŘÍSPĚVKŮ
# ==========================================

def render_posts(posts, users, profiles, following):
    user_map = {u["id"]: u["username"] for u in users}
    output = ""

    for post in posts:
        post_id = post["id"]
        author_id = post["user_id"]
        author = user_map.get(author_id, "Neznámý uživatel")

        likes = supabase.table("likes").select(
            "id,user_id"
        ).eq("post_id", post_id).execute().data

        comments = supabase.table("comments").select(
            "user_id,content"
        ).eq("post_id", post_id).order(
            "created_at"
        ).execute().data

        liked = any(
            item["user_id"] == session["user_id"] for item in likes
        )

        output += f"""
        <article class="post">
            <div class="post-header">
                <div class="author">
                    <a href="/user/{author_id}">
                        {avatar(author_id, profiles)}
                    </a>
                    <div class="author-info">
                        <a class="author-name" href="/user/{author_id}">
                            {esc(author)}
                        </a>
                        <span class="muted" style="font-size:11px">
                            Na Pixora
                        </span>
                    </div>
                </div>
                {follow_button(author_id, following)}
            </div>

            <img class="post-image"
                 src="{esc(photo_url(post["filename"]))}"
                 alt="Příspěvek uživatele {esc(author)}">

            <div class="post-actions">
                <form method="POST" action="/like/{post_id}">
                    {csrf()}
                    <button class="like-btn" type="submit">
                        {"♥" if liked else "♡"} {len(likes)}
                    </button>
                </form>
            </div>

            <div style="margin-top:14px">
                <b>{esc(author)}</b>
            </div>
        """

        for comment in comments:
            comment_author = user_map.get(
                comment["user_id"], "Neznámý uživatel"
            )
            output += f"""
            <div class="comment">
                <b>{esc(comment_author)}</b>
                {esc(comment["content"])}
            </div>
            """

        output += f"""
            <form method="POST" action="/comment/{post_id}"
                  class="comment-form">
                {csrf()}
                <input name="content" maxlength="300"
                       placeholder="Přidat komentář..." required>
                <button type="submit">Odeslat</button>
            </form>
        """

        if session.get("admin"):
            output += f"""
            <form method="POST" action="/delete/{post_id}">
                {csrf()}
                <button type="submit" style="background:#a33;margin-top:12px">
                    Smazat příspěvek
                </button>
            </form>
            """

        output += "</article>"

    return output


# ==========================================
# REGISTRACE
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():
    error = ""

    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            if len(username) < 3 or len(username) > 20:
                error = "Přezdívka musí mít 3 až 20 znaků."
            elif not username.replace("_", "").isalnum():
                error = "Použij jen písmena, čísla a podtržítko."
            elif len(password) < 8:
                error = "Heslo musí mít alespoň 8 znaků."
            else:
                try:
                    user = supabase.table("users").insert({
                        "username": username,
                        "password": generate_password_hash(password)
                    }).execute().data[0]

                    session.clear()
                    session.permanent = True
                    session["user_id"] = user["id"]
                    session["username"] = username
                    return redirect("/")
                except Exception:
                    error = "Přezdívka už existuje nebo nastala chyba."

    content = f"""
    <div class="card">
        <h1>Vytvoř si účet</h1>
        <p class="muted">Přidej se na Pixora.</p>
        <p class="error">{esc(error)}</p>
        <form method="POST">
            {csrf()}
            <input name="username" placeholder="Přezdívka" required>
            <input type="password" name="password"
                   placeholder="Heslo (min. 8 znaků)" required>
            <button type="submit">Vytvořit účet</button>
        </form>
        <p class="muted">Už máš účet? <a href="/login">Přihlásit se</a></p>
    </div>
    """
    return page(content, "Registrace")


# ==========================================
# PŘIHLÁŠENÍ
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            try:
                result = supabase.table("users").select(
                    "id,username,password"
                ).eq("username", username).execute()

                if result.data:
                    user = result.data[0]

                    if check_password_hash(user["password"], password):
                        session.clear()
                        session.permanent = True
                        session["user_id"] = user["id"]
                        session["username"] = user["username"]
                        return redirect("/")

                error = "Špatná přezdívka nebo heslo."
            except Exception:
                error = "Chyba připojení k databázi."

    content = f"""
    <div class="card">
        <h1>Vítej zpět</h1>
        <p class="muted">Přihlas se do svého Pixora účtu.</p>
        <p class="error">{esc(error)}</p>
        <form method="POST">
            {csrf()}
            <input name="username" placeholder="Přezdívka" required>
            <input type="password" name="password"
                   placeholder="Heslo" required>
            <button type="submit">Přihlásit se</button>
        </form>
        <p class="muted">Nemáš účet? <a href="/register">Registrace</a></p>
    </div>
    """
    return page(content, "Přihlášení")


# ==========================================
# ODHLÁŠENÍ
# ==========================================

@app.route("/logout", methods=["POST"])
def logout():
    if not valid_csrf():
        return "Neplatný požadavek.", 400
    session.clear()
    return redirect("/login")


# ==========================================
# DOMOVSKÁ STRÁNKA - VŠECHNY PŘÍSPĚVKY
# ==========================================

@app.route("/", methods=["GET", "POST"])
def home():
    if not logged():
        return redirect("/login")

    if request.method == "POST":
        if not valid_csrf():
            return "Neplatný požadavek.", 400

        photo = request.files.get("photo")

        if photo and photo.filename:
            if "." not in photo.filename:
                return "Neplatný soubor.", 400

            extension = photo.filename.rsplit(".", 1)[-1].lower()

            if extension not in ALLOWED:
                return "Tento typ souboru není povolen.", 400

            filename = uuid.uuid4().hex + "." + extension

            try:
                supabase.storage.from_(BUCKET).upload(
                    filename,
                    photo.read(),
                    {
                        "content-type": photo.mimetype or "image/jpeg",
                        "upsert": "false"
                    }
                )

                supabase.table("posts").insert({
                    "filename": filename,
                    "user_id": session["user_id"]
                }).execute()

            except Exception:
                return "Fotku se nepodařilo nahrát.", 500

        return redirect("/")

    try:
        # ZOBRAZUJEME VŠECHNY UŽIVATELE
        posts = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).order("created_at", desc=True).execute().data

        users = get_users()
        profiles = get_profiles()
        following = get_following()

    except Exception:
        return "Nepodařilo se načíst příspěvky.", 500

    content = """
    <section class="hero">
        <h1>Objevuj svět Pixora.</h1>
        <p>Nové fotky, noví lidé, nové momenty.</p>
    </section>

    <section class="card">
        <h2>Co je nového?</h2>
        <form method="POST" enctype="multipart/form-data">
            """ + csrf() + """
            <div class="upload-box">
                <input type="file" name="photo"
                       accept="image/jpeg,image/png,image/gif,image/webp"
                       required>
                <button type="submit">+ Přidat příspěvek</button>
            </div>
        </form>
    </section>

    <h2 style="margin:28px 4px 16px">Příspěvky</h2>
    """

    content += render_posts(posts, users, profiles, following)

    if not posts:
        content += """
        <div class="card empty">
            <h2>Zatím tu nic není.</h2>
            <p>Buď první, kdo přidá fotku!</p>
        </div>
        """

    return page(content, "Domů")


# ==========================================
# VYHLEDÁVÁNÍ
# ==========================================

@app.route("/search")
def search():
    if not logged():
        return redirect("/login")

    q = request.args.get("q", "").strip()

    content = f"""
    <div class="card">
        <h1>Najdi nové lidi</h1>
        <p class="muted">Vyhledej přátele podle přezdívky.</p>
        <form method="GET">
            <input name="q" value="{esc(q)}"
                   placeholder="Hledat uživatele..." required>
            <button type="submit">Vyhledat</button>
        </form>
    </div>
    """

    if q:
        try:
            users = supabase.table("users").select(
                "id,username"
            ).ilike("username", f"%{q}%").limit(30).execute().data

            profiles = get_profiles()
            following = get_following()

            for user in users:
                uid = user["id"]

                content += f"""
                <div class="card user-row">
                    <div class="author">
                        <a href="/user/{uid}">{avatar(uid, profiles)}</a>
                        <a href="/user/{uid}"><b>{esc(user["username"])}</b></a>
                    </div>
                    {follow_button(uid, following)}
                </div>
                """

            if not users:
                content += '<div class="card empty">Žádní uživatelé nenalezeni.</div>'

        except Exception:
            return "Vyhledávání se nepodařilo.", 500

    return page(content, "Vyhledávání")


# ==========================================
# SLEDOVÁNÍ
# ==========================================

@app.route("/follow/<int:user_id>", methods=["POST"])
def follow(user_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403

    my_id = session["user_id"]

    if user_id == my_id:
        return "Sám sebe sledovat nemůžeš.", 400

    try:
        exists_user = supabase.table("users").select(
            "id"
        ).eq("id", user_id).execute().data

        if not exists_user:
            return "Uživatel neexistuje.", 404

        existing = supabase.table("follows").select(
            "id"
        ).eq("follower_id", my_id).eq(
            "followed_id", user_id
        ).execute().data

        if existing:
            supabase.table("follows").delete().eq(
                "follower_id", my_id
            ).eq("followed_id", user_id).execute()
        else:
            supabase.table("follows").insert({
                "follower_id": my_id,
                "followed_id": user_id
            }).execute()

    except Exception:
        return "Sledování se nepodařilo změnit.", 500

    return safe_back("/search")


# ==========================================
# PROFIL UŽIVATELE
# ==========================================

@app.route("/user/<int:user_id>")
def user_profile(user_id):
    if not logged():
        return redirect("/login")

    try:
        result = supabase.table("users").select(
            "id,username"
        ).eq("id", user_id).execute().data

        if not result:
            return "Uživatel nebyl nalezen.", 404

        user = result[0]

        posts = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).eq("user_id", user_id).order(
            "created_at", desc=True
        ).execute().data

        profiles = get_profiles()
        following = get_following()

        followers = supabase.table("follows").select(
            "id"
        ).eq("followed_id", user_id).execute().data

        followed = supabase.table("follows").select(
            "id"
        ).eq("follower_id", user_id).execute().data

    except Exception:
        return "Profil se nepodařilo načíst.", 500

    profile_photo = profiles.get(user_id)

    if profile_photo:
        profile_image = (
            f'<img class="profile-avatar" '
            f'src="{esc(photo_url(profile_photo))}">'
        )
    else:
        profile_image = '<div class="profile-avatar avatar-empty">P</div>'

    content = f"""
    <div class="profile-card">
        <div class="profile-top">
            {profile_image}
            <div>
                <h1>{esc(user["username"])}</h1>
                <div class="stats">
                    <div><b>{len(posts)}</b> příspěvků</div>
                    <div><b>{len(followers)}</b> sledujících</div>
                    <div><b>{len(followed)}</b> sleduje</div>
                </div>
            </div>
        </div>
        <div style="margin-top:20px">
            {follow_button(user_id, following)}
            {('<a class="button" href="/chat/' + str(user_id) + '">Napsat zprávu</a>') if user_id != session["user_id"] else ''}
        </div>
    </div>
    <h2>Příspěvky</h2>
    """

    content += render_posts(posts, get_users(), profiles, following)

    if not posts:
        content += '<div class="card empty">Tento uživatel zatím nemá žádné příspěvky.</div>'

    return page(content, user["username"])


# ==========================================
# MŮJ PROFIL
# ==========================================

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if not logged():
        return redirect("/login")

    my_id = session["user_id"]
    error = ""

    try:
        if request.method == "POST":
            if not valid_csrf():
                error = "Neplatný požadavek."
            else:
                selected = request.form.get("avatar", "")

                if selected:
                    own = supabase.table("posts").select(
                        "id"
                    ).eq("filename", selected).eq(
                        "user_id", my_id
                    ).execute().data

                    if own:
                        supabase.table("profiles").upsert({
                            "user_id": my_id,
                            "avatar": selected
                        }).execute()
                    else:
                        error = "Můžeš vybrat jen vlastní fotku."
                else:
                    supabase.table("profiles").delete().eq(
                        "user_id", my_id
                    ).execute()

        profiles = get_profiles()

        posts = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).eq("user_id", my_id).order(
            "created_at", desc=True
        ).execute().data

        followers = supabase.table("follows").select(
            "id"
        ).eq("followed_id", my_id).execute().data

        followed = supabase.table("follows").select(
            "id"
        ).eq("follower_id", my_id).execute().data

    except Exception:
        return "Profil se nepodařilo načíst.", 500

    profile_photo = profiles.get(my_id)

    if profile_photo:
        profile_image = (
            f'<img class="profile-avatar" '
            f'src="{esc(photo_url(profile_photo))}">'
        )
    else:
        profile_image = '<div class="profile-avatar avatar-empty">P</div>'

    content = f"""
    <div class="profile-card">
        <div class="profile-top">
            {profile_image}
            <div>
                <h1>{esc(session["username"])}</h1>
                <div class="stats">
                    <div><b>{len(posts)}</b> příspěvků</div>
                    <div><b>{len(followers)}</b> sledujících</div>
                    <div><b>{len(followed)}</b> sleduje</div>
                </div>
            </div>
        </div>
    </div>

    <div class="card">
        <h2>Upravit profilovku</h2>
        <p class="error">{esc(error)}</p>
        <form method="POST">
            {csrf()}
    """

    if posts:
        for post in posts:
            filename = post["filename"]
            content += f"""
            <label style="display:inline-block;margin:7px">
                <input type="radio" name="avatar"
                       value="{esc(filename)}"
                       style="width:auto;display:inline">
                <img src="{esc(photo_url(filename))}"
                     style="width:85px;height:85px;object-fit:cover;
                            border-radius:12px;vertical-align:middle">
            </label>
            """

        content += '<p><button type="submit">Uložit profilovku</button></p>'
    else:
        content += '<p class="muted">Nejdřív nahraj nějakou fotku.</p>'

    content += """
            <button type="submit" name="avatar" value=""
                    style="background:#393449">
                Odebrat profilovku
            </button>
        </form>
    </div>

    <h2>Moje příspěvky</h2>
    """

    content += render_posts(posts, get_users(), profiles, get_following())

    if not posts:
        content += '<div class="card empty">Zatím nemáš žádné příspěvky.</div>'

    return page(content, "Můj profil")


# ==========================================
# CHATY
# ==========================================

@app.route("/chats")
def chats():
    if not logged():
        return redirect("/login")

    my_id = session["user_id"]

    try:
        messages = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).or_(
            f"sender_id.eq.{my_id},receiver_id.eq.{my_id}"
        ).order("created_at", desc=True).execute().data

        users = {u["id"]: u["username"] for u in get_users()}
        profiles = get_profiles()
        last_messages = {}

        for message in messages:
            other = (
                message["receiver_id"]
                if message["sender_id"] == my_id
                else message["sender_id"]
            )

            if other not in last_messages:
                last_messages[other] = message

    except Exception:
        return "Chaty se nepodařilo načíst.", 500

    content = '<div class="card"><h1>Zprávy</h1><p class="muted">Tvoje konverzace.</p>'

    for uid, message in last_messages.items():
        name = users.get(uid, "Neznámý uživatel")

        content += f"""
        <a class="chat-link" href="/chat/{uid}">
            {avatar(uid, profiles)}
            <div>
                <b>{esc(name)}</b>
                <div class="muted" style="font-size:13px">
                    {esc(message["content"][:65])}
                </div>
            </div>
        </a>
        """

    if not last_messages:
        content += '<div class="empty">Zatím nemáš žádné zprávy.</div>'

    content += "</div>"
    return page(content, "Zprávy")


@app.route("/chat/<int:user_id>", methods=["GET", "POST"])
def chat(user_id):
    if not logged():
        return redirect("/login")

    my_id = session["user_id"]

    if user_id == my_id:
        return "Nemůžeš chatovat sám se sebou.", 400

    try:
        user = supabase.table("users").select(
            "id,username"
        ).eq("id", user_id).execute().data

        if not user:
            return "Uživatel neexistuje.", 404

        name = user[0]["username"]

        if request.method == "POST":
            if not valid_csrf():
                return "Neplatný požadavek.", 400

            content_text = request.form.get("content", "").strip()

            if not content_text or len(content_text) > 1000:
                return "Zpráva musí mít 1 až 1000 znaků.", 400

            supabase.table("messages").insert({
                "sender_id": my_id,
                "receiver_id": user_id,
                "content": content_text
            }).execute()

            return redirect(f"/chat/{user_id}")

        messages = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).or_(
            f"and(sender_id.eq.{my_id},receiver_id.eq.{user_id}),"
            f"and(sender_id.eq.{user_id},receiver_id.eq.{my_id})"
        ).order("created_at").execute().data

    except Exception:
        return "Chat se nepodařilo načíst.", 500

    content = f"""
    <div class="card">
        <h1>{esc(name)}</h1>
        <a class="muted" href="/user/{user_id}">Zobrazit profil</a>
        <div style="margin-top:20px">
    """

    for message in messages:
        mine = message["sender_id"] == my_id
        content += f"""
        <div class="message {"mine" if mine else ""}">
            {esc(message["content"])}
        </div>
        """

    content += f"""
        </div>
        <form method="POST" style="display:flex;gap:8px;align-items:center">
            {csrf()}
            <input name="content" maxlength="1000"
                   placeholder="Napiš zprávu..." required>
            <button type="submit">Odeslat</button>
        </form>
    </div>
    """

    return page(content, "Chat")


# ==========================================
# LAJKY
# ==========================================

@app.route("/like/<int:post_id>", methods=["POST"])
def like_post(post_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403

    try:
        existing = supabase.table("likes").select(
            "id"
        ).eq("post_id", post_id).eq(
            "user_id", session["user_id"]
        ).execute().data

        if existing:
            supabase.table("likes").delete().eq(
                "post_id", post_id
            ).eq("user_id", session["user_id"]).execute()
        else:
            supabase.table("likes").insert({
                "post_id": post_id,
                "user_id": session["user_id"]
            }).execute()

    except Exception:
        return "Lajk se nepodařilo uložit.", 500

    return safe_back("/")


# ==========================================
# KOMENTÁŘE
# ==========================================

@app.route("/comment/<int:post_id>", methods=["POST"])
def add_comment(post_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403

    content_text = request.form.get("content", "").strip()

    if not content_text or len(content_text) > 300:
        return "Komentář musí mít 1 až 300 znaků.", 400

    try:
        post = supabase.table("posts").select(
            "id"
        ).eq("id", post_id).execute().data

        if not post:
            return "Příspěvek neexistuje.", 404

        supabase.table("comments").insert({
            "post_id": post_id,
            "user_id": session["user_id"],
            "content": content_text
        }).execute()

    except Exception:
        return "Komentář se nepodařilo uložit.", 500

    return safe_back("/")


# ==========================================
# SPRÁVCE
# ==========================================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = ""

    if not ADMIN_PASSWORD:
        return "Heslo správce není nastavené.", 503

    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        elif request.form.get("heslo") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect("/")
        else:
            error = "Špatné heslo."

    content = f"""
    <div class="card">
        <h1>Správce</h1>
        <p class="error">{esc(error)}</p>
        <form method="POST">
            {csrf()}
            <input type="password" name="heslo"
                   placeholder="Heslo správce" required>
            <button type="submit">Přihlásit</button>
        </form>
    </div>
    """
    return page(content, "Správce")


@app.route("/delete/<int:post_id>", methods=["POST"])
def delete_photo(post_id):
    if not session.get("admin") or not valid_csrf():
        return "Nemáš oprávnění.", 403

    try:
        post = supabase.table("posts").select(
            "filename"
        ).eq("id", post_id).execute().data

        if post:
            filename = post[0]["filename"]

            supabase.table("likes").delete().eq(
                "post_id", post_id
            ).execute()

            supabase.table("comments").delete().eq(
                "post_id", post_id
            ).execute()

            supabase.table("posts").delete().eq(
                "id", post_id
            ).execute()

            supabase.table("profiles").update({
                "avatar": None
            }).eq("avatar", filename).execute()

            supabase.storage.from_(BUCKET).remove([filename])

    except Exception:
        return "Příspěvek se nepodařilo smazat.", 500

    return redirect("/")


# ==========================================
# SPUŠTĚNÍ
# ==========================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
