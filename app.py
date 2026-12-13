from flask import Flask, request, redirect, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from supabase import create_client
from html import escape
from urllib.parse import urlparse
from datetime import datetime, timezone
import os
import secrets
import uuid

# PIXORA - rozsirena verze
app = Flask(__name__)

SECRET = os.environ.get("FLASK_SECRET_KEY")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

if not SECRET or not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Chybi nastaveni v Renderu.")

app.secret_key = SECRET
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024
app.config["SESSION_COOKIE_SECURE"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.permanent_session_lifetime = 60 * 60 * 24 * 30

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

PHOTO_BUCKET = "photos"
VIDEO_BUCKET = "videos"
MUSIC_BUCKET = "music"
IMAGE_EXT = {"jpg", "jpeg", "png", "gif", "webp"}
VIDEO_EXT = {"mp4", "webm", "mov"}
AUDIO_EXT = {"mp3", "m4a", "ogg", "wav"}


# ---------------- POMOCNE FUNKCE ----------------

def esc(value):
    return escape(str(value or ""))


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def csrf():
    return f'<input type="hidden" name="csrf" value="{csrf_token()}">'


def valid_csrf():
    return secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", ""))


def logged():
    return "user_id" in session


def login_required():
    if not logged():
        return redirect("/login")
    return None


def public_url(bucket, filename):
    if not filename:
        return ""
    return supabase.storage.from_(bucket).get_public_url(filename)


def photo_url(filename):
    return public_url(PHOTO_BUCKET, filename)


def video_url(filename):
    return public_url(VIDEO_BUCKET, filename)


def music_url(filename):
    return public_url(MUSIC_BUCKET, filename)


def upload_to(bucket, file, allowed):
    if not file or not file.filename or "." not in file.filename:
        raise ValueError("Vyber soubor.")
    ext = secure_filename(file.filename).rsplit(".", 1)[-1].lower()
    if ext not in allowed:
        raise ValueError("Nepovoleny typ souboru.")
    name = uuid.uuid4().hex + "." + ext
    mime = file.mimetype or "application/octet-stream"
    supabase.storage.from_(bucket).upload(
        name, file.read(), {"content-type": mime, "upsert": "false"}
    )
    return name


def get_users():
    return supabase.table("users").select("id,username").execute().data


def get_profiles():
    rows = supabase.table("profiles").select("user_id,avatar").execute().data
    return {r["user_id"]: r["avatar"] for r in rows}


def get_following():
    rows = supabase.table("follows").select("followed_id").eq(
        "follower_id", session["user_id"]
    ).execute().data
    return {r["followed_id"] for r in rows}


def avatar(user_id, profiles):
    filename = profiles.get(user_id)
    if filename:
        return f'<img class="avatar" src="{esc(photo_url(filename))}" alt="Profilovka">'
    return '<div class="avatar avatar-empty">P</div>'


def follow_button(user_id, following):
    if user_id == session["user_id"]:
        return '<span class="you-label">TY</span>'

    if user_id in following:
        label, style = "Sleduješ", "following"
    else:
        label, style = "Sledovat", "follow"

    return f"""
    <form method="POST" action="/follow/{user_id}"
    class="inline-form ajax-follow-form">
        {csrf()}
        <button class="follow-btn {style}" type="submit">
            {label}
        </button>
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


# ---------------- SPOLECNY VZHLED ----------------
def render_posts(posts, users, profiles, following):
    user_map = {u["id"]: u["username"] for u in users}
    output = ""

    for post in posts:
        pid, uid = post["id"], post["user_id"]
        author = user_map.get(uid, "Neznámý uživatel")

        likes = supabase.table("likes").select(
            "id,user_id"
        ).eq("post_id", pid).execute().data

        comments = supabase.table("comments").select(
            "user_id,content"
        ).eq("post_id", pid).order("created_at").execute().data

        liked = any(
            x["user_id"] == session["user_id"] for x in likes
        )

        output += f"""
        <article class="post" data-post-id="{pid}">
            <div class="post-header">
                <div class="author">
                    <a href="/user/{uid}">{avatar(uid, profiles)}</a>
                    <div class="author-info">
                        <a class="author-name" href="/user/{uid}">{esc(author)}</a>
                        <span class="muted" style="font-size:11px">Na Pixora</span>
                    </div>
                </div>
                {follow_button(uid, following)}
            </div>

            <img class="post-image"
            src="{esc(photo_url(post['filename']))}" alt="Příspěvek">

            <div class="post-actions">
                <form method="POST" action="/like/{pid}" class="ajax-like-form">
                    {csrf()}
                    <button class="like-btn" type="submit">
                        <span class="like-heart">{"♥" if liked else "♡"}</span>
                        <span class="like-count">{len(likes)}</span>
                    </button>
                </form>
            </div>

            <div style="margin-top:12px"><b>{esc(author)}</b></div>

            <div class="comments-list">
        """

        for c in comments:
            output += (
                f'<div class="comment"><b>'
                f'{esc(user_map.get(c["user_id"], "Uživatel"))}</b> '
                f'{esc(c["content"])}</div>'
            )

        output += f"""
            </div>

            <form method="POST" action="/comment/{pid}"
            class="comment-form ajax-comment-form">
                {csrf()}
                <input name="content" maxlength="300"
                placeholder="Přidat komentář..." required>
                <button>Odeslat</button>
            </form>
        """

        if session.get("admin"):
            output += f"""
            <form method="POST" action="/delete/{pid}">
                {csrf()}
                <button style="background:#a33;margin-top:10px">
                    Smazat příspěvek
                </button>
            </form>
            """

        output += "</article>"

    return output
def page(content, title="Pixora"):
    if logged():
        nav = """
        <a class="nav-link" href="/">⌂　Domů</a>
        <a class="nav-link" href="/search">⌕　Hledat</a>
        <a class="nav-link" href="/reels">▣　Reels</a>
        <a class="nav-link" href="/chats">✉　Zprávy</a>
        <a class="nav-link" href="/notifications">♧　Oznámení</a>
        <a class="nav-link" href="/profile">◉　Můj profil</a>"""
        mobile = """
        <a href="/">⌂<small>Domů</small></a>
        <a href="/search">⌕<small>Hledat</small></a>
        <a href="/reels">▣<small>Reels</small></a>
        <a href="/chats">✉<small>Chaty</small></a>
        <a href="/profile">◉<small>Profil</small></a>"""
        logout = f'<form method="POST" action="/logout">{csrf()}<button class="logout-btn">Odhlásit</button></form>'
        username = f'<a href="/profile">{esc(session.get("username"))}</a>'
    else:
        nav = '<a class="nav-link" href="/login">Přihlášení</a><a class="nav-link" href="/register">Registrace</a>'
        mobile, logout, username = "", "", ""

    return f"""<!doctype html>
<html lang="cs"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#11101b"><title>{esc(title)} | Pixora</title>
<style>
*{{box-sizing:border-box}}:root{{--bg:#11101b;--panel:#1b1929;--panel2:#252137;--purple:#9675ff;--purple2:#7654e8;--text:#f5f2ff;--muted:#a6a0bc;--border:#302c43}}
body{{margin:0;background:var(--bg);color:var(--text);font-family:Inter,Arial,sans-serif}}a{{color:inherit;text-decoration:none}}button,input,textarea,select{{font:inherit}}
.topbar{{height:68px;position:sticky;top:0;z-index:20;background:#171522ee;backdrop-filter:blur(16px);border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;padding:0 5%}}
.logo{{font-size:29px;font-weight:900;letter-spacing:-1.5px;color:var(--purple)}}.logo span{{color:white}}.top-right{{display:flex;align-items:center;gap:15px}}.top-right a{{color:var(--muted);font-size:13px;font-weight:bold}}
.layout{{max-width:1180px;margin:28px auto;padding:0 18px;display:grid;grid-template-columns:205px minmax(0,680px) 205px;gap:22px;align-items:start}}
.sidebar{{position:sticky;top:94px}}.side-card,.card,.post,.profile-card{{background:var(--panel);border:1px solid var(--border);border-radius:18px;padding:18px;margin-bottom:16px}}
.side-title{{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:1.4px;font-weight:bold;margin:4px 0 13px}}
.nav-link{{display:block;padding:12px;border-radius:11px;color:#d0cbe0;font-weight:bold;margin:3px 0}}.nav-link:hover{{background:var(--panel2);color:white}}
.main-content{{min-width:0}}h1{{font-size:26px;margin:0 0 8px}}h2{{font-size:19px}}p{{line-height:1.5}}.muted{{color:var(--muted)}}.error{{color:#ff8585}}
.hero{{padding:24px;border-radius:19px;background:linear-gradient(120deg,#38265f,#24203c 65%,#1b1929);border:1px solid #55417d;margin-bottom:18px}}.hero p{{color:#c7bde4;margin-bottom:0}}
input,textarea,select{{background:#12111d;border:1px solid var(--border);color:white;border-radius:11px;padding:12px;width:100%;margin:7px 0;outline:none}}input:focus,textarea:focus,select:focus{{border-color:var(--purple)}}input[type=file]{{padding:9px}}
button,.button{{border:0;background:linear-gradient(135deg,var(--purple),var(--purple2));color:white;border-radius:10px;padding:11px 15px;font-weight:bold;cursor:pointer;display:inline-block}}button:hover,.button:hover{{filter:brightness(1.12)}}.inline-form{{display:inline;margin:0}}
.upload-row{{display:flex;gap:9px;align-items:center;flex-wrap:wrap}}.upload-row input{{flex:1;min-width:160px}}
.post{{padding:15px;overflow:hidden}}.post-header{{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:13px}}.author{{display:flex;align-items:center;gap:10px;min-width:0}}.author-info{{min-width:0}}.author-name{{font-weight:bold;display:block;overflow-wrap:anywhere}}
.avatar{{width:43px;height:43px;border-radius:50%;object-fit:cover;flex-shrink:0;border:2px solid #7654e8}}.avatar-empty{{display:grid;place-items:center;background:linear-gradient(135deg,#9675ff,#4c35a1);font-weight:900}}
.post-image{{display:block;width:100%;max-height:650px;object-fit:contain;background:#100f18;border-radius:12px}}.post-actions{{display:flex;gap:9px;margin-top:12px}}.like-btn{{background:#302541;color:#e7dfff}}
.comment{{border-top:1px solid var(--border);padding:9px 0;font-size:14px;overflow-wrap:anywhere}}.comment-form{{display:flex;gap:8px;align-items:center}}.comment-form input{{flex:1;min-width:0}}
.follow-btn{{padding:8px 12px;font-size:12px;white-space:nowrap}}.following{{background:#343044;color:#d3c9f5;border:1px solid #51466c}}.you-label{{font-size:11px;color:var(--muted);font-weight:bold}}
.user-row,.chat-link,.notice-row{{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid var(--border)}}.user-row:last-child,.chat-link:last-child,.notice-row:last-child{{border-bottom:0}}
.profile-top{{display:flex;align-items:center;gap:18px;flex-wrap:wrap}}.profile-avatar{{width:94px;height:94px;border-radius:50%;object-fit:cover;border:3px solid var(--purple)}}.stats{{display:flex;gap:18px;color:var(--muted);margin-top:10px;font-size:13px}}.stats b{{display:block;color:white;font-size:18px}}
.gallery{{display:grid;grid-template-columns:repeat(3,1fr);gap:7px}}.gallery img{{width:100%;aspect-ratio:1;object-fit:cover;border-radius:9px}}
.message{{background:#29263a;border-radius:15px 15px 15px 4px;padding:11px 14px;max-width:82%;width:fit-content;margin:9px 0;overflow-wrap:anywhere}}.mine{{margin-left:auto;background:#5d43a8;border-radius:15px 15px 4px 15px}}
.logout-btn{{background:#302b3e;padding:8px 11px;color:#ddd}}.empty{{text-align:center;padding:35px 14px;color:var(--muted)}}
.story-strip{{display:flex;gap:12px;overflow-x:auto;padding:5px 1px 14px}}.story-circle{{width:70px;flex:0 0 70px;text-align:center;font-size:12px;color:var(--muted)}}.story-circle img{{width:64px;height:64px;border-radius:50%;object-fit:cover;padding:3px;border:2px solid var(--purple)}}
.reel{{max-width:420px;margin:0 auto 20px;background:#090810;border-radius:18px;overflow:hidden;border:1px solid var(--border)}}.reel video{{width:100%;max-height:72vh;display:block;background:#000;object-fit:contain}}.reel-info{{padding:14px}}.story-media{{width:100%;max-height:70vh;object-fit:contain;background:#000;border-radius:14px}}
@media(max-width:950px){{.layout{{grid-template-columns:180px minmax(0,1fr)}}.right-sidebar{{display:none}}}}
.mobile-nav{{display:none}}
@media(max-width:650px){{.topbar{{height:60px;padding:0 14px}}.logo{{font-size:25px}}.layout{{display:block;margin:16px auto;padding:0 9px 82px}}.left-sidebar{{display:none}}.hero{{padding:19px}}.hero h1{{font-size:23px}}.post{{padding:11px}}.mobile-nav{{position:fixed;bottom:0;left:0;right:0;display:flex;justify-content:space-around;background:#1b1929f5;backdrop-filter:blur(15px);border-top:1px solid var(--border);padding:9px 3px calc(9px + env(safe-area-inset-bottom));z-index:30}}.mobile-nav a{{display:flex;flex-direction:column;align-items:center;gap:2px;color:#c9c4d9;font-size:21px}}.mobile-nav small{{font-size:9px}}.top-right{{gap:8px}}.top-right a{{font-size:11px}}}}
</style></head><body>
<header class="topbar"><a class="logo" href="/">pixora<span>.</span></a><div class="top-right">{logout}{username}</div></header>
<div class="layout"><aside class="sidebar left-sidebar"><div class="side-card"><div class="side-title">Menu</div>{nav}</div>
<div class="side-card"><div class="side-title">O Pixora</div><p class="muted" style="font-size:13px">Místo pro tvoje fotky, přátele a příběhy.</p><b style="color:var(--purple)">pixora.</b></div></aside>
<main class="main-content">{content}</main><aside class="sidebar right-sidebar"><div class="side-card"><div class="side-title">Pixora tip</div><b>Sdílej svoje momenty.</b><p class="muted" style="font-size:13px">Najdi nové lidi a sleduj jejich příspěvky.</p></div></aside></div>
<nav class="mobile-nav">{mobile}</nav>
document.querySelectorAll(".ajax-comment-form").forEach(form => {{
    form.addEventListener("submit", async function(event) {{
        event.preventDefault();

        const input = form.querySelector('input[name="content"]');
        const button = form.querySelector("button");
        const list = form.closest(".post").querySelector(".comments-list");

        button.disabled = true;

        try {{
            const response = await fetch(form.action, {{
                method: "POST",
                body: new FormData(form),
                headers: {{
                    "X-Requested-With": "XMLHttpRequest"
                }}
            }});

            const data = await response.json();

            if (!response.ok) {{
                throw new Error("Komentář se nepodařilo uložit.");
            }}

            const comment = document.createElement("div");
            comment.className = "comment";

            const username = document.createElement("b");
            username.textContent = data.username + " ";

            const content = document.createTextNode(data.content);

            comment.append(username, content);
            list.appendChild(comment);

            input.value = "";

        }} catch (error) {{
            alert(error.message);
        }}

        button.disabled = false;
    }});
}});
<script>
document.querySelectorAll(".ajax-like-form").forEach(form => {{
    form.addEventListener("submit", async function(event) {{
        event.preventDefault();

        const button = form.querySelector("button");
        const heart = form.querySelector(".like-heart");
        const count = form.querySelector(".like-count");

        button.disabled = true;

        try {{
            const response = await fetch(form.action, {{
                method: "POST",
                body: new FormData(form),
                headers: {{
                    "X-Requested-With": "XMLHttpRequest"
                }}
            }});

            const data = await response.json();

            if (!response.ok) {{
                throw new Error("Lajk se nepodařilo uložit.");
            }}

            heart.textContent = data.liked ? "♥" : "♡";
            count.textContent = data.count;

        }} catch (error) {{
            alert(error.message);
        }}

        button.disabled = false;
    }});
}});
document.querySelectorAll(".ajax-follow-form").forEach(form => {{
    form.addEventListener("submit", async function(event) {{
        event.preventDefault();

        const button = form.querySelector("button");
        button.disabled = true;

        try {{
            const response = await fetch(form.action, {{
                method: "POST",
                body: new FormData(form),
                headers: {{
                    "X-Requested-With": "XMLHttpRequest"
                }}
            }});

            const data = await response.json();

            if (!response.ok) {{
                throw new Error("Sledování se nepodařilo změnit.");
            }}

            button.textContent = data.following ? "Sleduješ" : "Sledovat";
            button.classList.toggle("following", data.following);

        }} catch (error) {{
            alert(error.message);
        }}

        button.disabled = false;
    }});
}});
const chatForm = document.querySelector("#chat-form");

if (chatForm) {{
    const messages = document.querySelector("#chat-messages");
    const input = chatForm.querySelector('input[name="content"]');
    const button = chatForm.querySelector("button");
    const chatUrl = chatForm.action;

    let lastMessages = "";

    function renderMessages(data) {{
        const nearBottom =
            messages.scrollHeight - messages.scrollTop - messages.clientHeight < 100;

        const signature = JSON.stringify(data);

        if (signature === lastMessages) return;
        lastMessages = signature;

        messages.replaceChildren();

        data.forEach(message => {{
            const bubble = document.createElement("div");
            bubble.className = "message" +
                (message.sender_id == {session["user_id"]} ? " mine" : "");
            bubble.textContent = message.content;
            messages.appendChild(bubble);
        }});

        if (nearBottom) {{
            messages.scrollTop = messages.scrollHeight;
        }}
    }}

    async function loadMessages() {{
        try {{
            const response = await fetch(chatUrl + "/messages");
            if (!response.ok) return;

            const data = await response.json();
            renderMessages(data);
        }} catch (error) {{
            console.log("Zprávy se nepodařilo načíst.");
        }}
    }}

    chatForm.addEventListener("submit", async function(event) {{
        event.preventDefault();

        if (!input.value.trim()) return;

        button.disabled = true;

        try {{
            const response = await fetch(chatUrl, {{
                method: "POST",
                body: new FormData(chatForm),
                headers: {{
                    "X-Requested-With": "XMLHttpRequest"
                }}
            }});

            if (!response.ok) throw new Error();

            input.value = "";
            await loadMessages();

        }} catch (error) {{
            alert("Zprávu se nepodařilo odeslat.");
        }}

        button.disabled = false;
    }});

    loadMessages();
    setInterval(loadMessages, 2000);
}}
</script>

</body></html>"""


# ---------------- PRISPEVKY ----------------

def render_posts(posts, users, profiles, following):
    user_map = {u["id"]: u["username"] for u in users}
    output = ""
    for post in posts:
        pid, uid = post["id"], post["user_id"]
        author = user_map.get(uid, "Neznámý uživatel")
        likes = supabase.table("likes").select("id,user_id").eq("post_id", pid).execute().data
        comments = supabase.table("comments").select("user_id,content").eq("post_id", pid).order("created_at").execute().data
        liked = any(x["user_id"] == session["user_id"] for x in likes)
        output += f"""
        <article class="post"><div class="post-header"><div class="author">
        <a href="/user/{uid}">{avatar(uid, profiles)}</a><div class="author-info">
        <a class="author-name" href="/user/{uid}">{esc(author)}</a><span class="muted" style="font-size:11px">Na Pixora</span></div></div>
        {follow_button(uid, following)}</div>
        <img class="post-image" src="{esc(photo_url(post['filename']))}" alt="Příspěvek">
        <div class="post-actions"><form method="POST" action="/like/{pid}">{csrf()}<button class="like-btn">{"♥" if liked else "♡"} {len(likes)}</button></form></div>
        <div style="margin-top:12px"><b>{esc(author)}</b></div>"""
        for c in comments:
            output += f'<div class="comment"><b>{esc(user_map.get(c["user_id"], "Uživatel"))}</b> {esc(c["content"])}</div>'
        output += f"""<form method="POST" action="/comment/{pid}" class="comment-form">{csrf()}
        <input name="content" maxlength="300" placeholder="Přidat komentář..." required><button>Odeslat</button></form>"""
        if session.get("admin"):
            output += f'<form method="POST" action="/delete/{pid}">{csrf()}<button style="background:#a33;margin-top:10px">Smazat příspěvek</button></form>'
        output += "</article>"
    return output


# ---------------- REGISTRACE A PRIHLASENI ----------------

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
                    user = supabase.table("users").insert({"username": username, "password": generate_password_hash(password)}).execute().data[0]
                    session.clear()
                    session.permanent = True
                    session["user_id"], session["username"] = user["id"], username
                    return redirect("/")
                except Exception:
                    error = "Přezdívka už existuje nebo nastala chyba."
    content = f"""<div class="card"><h1>Vytvoř si účet</h1><p class="muted">Přidej se na Pixora.</p><p class="error">{esc(error)}</p>
    <form method="POST">{csrf()}<input name="username" placeholder="Přezdívka" required>
    <input type="password" name="password" placeholder="Heslo (min. 8 znaků)" required><button>Vytvořit účet</button></form>
    <p class="muted">Už máš účet? <a href="/login">Přihlásit se</a></p></div>"""
    return page(content, "Registrace")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            try:
                rows = supabase.table("users").select("id,username,password").eq("username", request.form.get("username", "").strip()).execute().data
                if rows and check_password_hash(rows[0]["password"], request.form.get("password", "")):
                    session.clear()
                    session.permanent = True
                    session["user_id"], session["username"] = rows[0]["id"], rows[0]["username"]
                    return redirect("/")
                error = "Špatná přezdívka nebo heslo."
            except Exception:
                error = "Chyba připojení k databázi."
    content = f"""<div class="card"><h1>Vítej zpět</h1><p class="muted">Přihlas se do Pixory.</p><p class="error">{esc(error)}</p>
    <form method="POST">{csrf()}<input name="username" placeholder="Přezdívka" required>
    <input type="password" name="password" placeholder="Heslo" required><button>Přihlásit se</button></form>
    <p class="muted">Nemáš účet? <a href="/register">Registrace</a></p></div>"""
    return page(content, "Přihlášení")


@app.route("/logout", methods=["POST"])
def logout():
    if not valid_csrf():
        return "Neplatný požadavek.", 400
    session.clear()
    return redirect("/login")


# ---------------- DOMOVSKA STRANKA A STORIES ----------------

def get_active_stories():
    now = datetime.now(timezone.utc).isoformat()
    return supabase.table("stories").select("id,user_id,filename,media_type,created_at,expires_at").gt("expires_at", now).order("created_at", desc=True).execute().data


@app.route("/", methods=["GET", "POST"])
def home():
    if not logged():
        return redirect("/login")
    if request.method == "POST":
        if not valid_csrf():
            return "Neplatný požadavek.", 400
        try:
            filename = upload_to(PHOTO_BUCKET, request.files.get("photo"), IMAGE_EXT)
            supabase.table("posts").insert({"filename": filename, "user_id": session["user_id"]}).execute()
        except ValueError as e:
            return str(e), 400
        except Exception:
            return "Fotku se nepodařilo nahrát.", 500
        return redirect("/")
    try:
        posts = supabase.table("posts").select("id,filename,user_id,created_at").order("created_at", desc=True).execute().data
        users, profiles, following = get_users(), get_profiles(), get_following()
        stories = get_active_stories()
        user_map = {u["id"]: u["username"] for u in users}
    except Exception:
        return "Nepodařilo se načíst domovskou stránku.", 500

    story_html = '<div class="card"><div class="post-header"><h2>Stories</h2><a class="button" href="/stories/new">+ Přidat</a></div><div class="story-strip">'
    own_stories = [s for s in stories if s["user_id"] == session["user_id"]]
    if own_stories:
        story_html += f'<a class="story-circle" href="/story/{own_stories[0]["id"]}"><img src="{esc(story_media_url(own_stories[0]))}"><div>Moje story</div></a>'
    else:
        story_html += '<a class="story-circle" href="/stories/new"><img src="https://placehold.co/64x64/30234f/ffffff?text=%2B"><div>Moje story</div></a>'
    seen_users = set()
    for s in stories:
        if s["user_id"] != session["user_id"] and s["user_id"] not in seen_users:
            seen_users.add(s["user_id"])
            story_html += f'<a class="story-circle" href="/story/{s["id"]}"><img src="{esc(story_media_url(s))}"><div>{esc(user_map.get(s["user_id"], "Uživatel"))}</div></a>'
    story_html += "</div></div>"

    content = story_html + """
    <section class="hero"><h1>Objevuj svět Pixora.</h1><p>Nové fotky, noví lidé, nové momenty.</p></section>
    <section class="card"><h2>Co je nového?</h2><form method="POST" enctype="multipart/form-data">""" + csrf() + """
    <div class="upload-row"><input type="file" name="photo" accept="image/*" required><button>+ Přidat příspěvek</button></div></form></section>
    <h2 style="margin:25px 4px 14px">Příspěvky</h2>"""
    content += render_posts(posts, users, profiles, following)
    if not posts:
        content += '<div class="card empty"><h2>Zatím tu nic není.</h2><p>Buď první, kdo přidá fotku!</p></div>'
    return page(content, "Domů")


def story_media_url(story):
    return video_url(story["filename"]) if story.get("media_type") == "video" else photo_url(story["filename"])


@app.route("/stories/new", methods=["GET", "POST"])
def new_story():
    if not logged():
        return redirect("/login")
    error = ""
    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            media = request.files.get("media")
            kind = request.form.get("media_type", "image")
            try:
                if kind == "video":
                    filename = upload_to(VIDEO_BUCKET, media, VIDEO_EXT)
                else:
                    kind = "image"
                    filename = upload_to(PHOTO_BUCKET, media, IMAGE_EXT)
                supabase.table("stories").insert({"user_id": session["user_id"], "filename": filename, "media_type": kind}).execute()
                return redirect("/")
            except ValueError as e:
                error = str(e)
            except Exception:
                error = "Story se nepodařilo nahrát."
    content = f"""<div class="card"><h1>Nová story</h1><p class="muted">Story zmizí po 24 hodinách.</p><p class="error">{esc(error)}</p>
    <form method="POST" enctype="multipart/form-data">{csrf()}<select name="media_type"><option value="image">Fotka</option><option value="video">Video</option></select>
    <input type="file" name="media" accept="image/*,video/mp4,video/webm,video/quicktime" required><button>Nahrát story</button></form></div>"""
    return page(content, "Nová story")


@app.route("/story/<int:story_id>")
def view_story(story_id):
    if not logged():
        return redirect("/login")
    try:
        rows = supabase.table("stories").select("*").eq("id", story_id).gt("expires_at", datetime.now(timezone.utc).isoformat()).execute().data
        if not rows:
            return "Tato story už není dostupná.", 404
        story = rows[0]
        user = supabase.table("users").select("username").eq("id", story["user_id"]).execute().data
        name = user[0]["username"] if user else "Uživatel"
        if story["user_id"] != session["user_id"]:
            supabase.table("story_views").upsert({"story_id": story_id, "viewer_id": session["user_id"]}, on_conflict="story_id,viewer_id").execute()
        src = story_media_url(story)
        if story["media_type"] == "video":
            media = f'<video class="story-media" src="{esc(src)}" controls autoplay playsinline></video>'
        else:
            media = f'<img class="story-media" src="{esc(src)}" alt="Story">'
    except Exception:
        return "Story se nepodařilo načíst.", 500
    content = f'<div class="card"><h1>Story od {esc(name)}</h1>{media}<p><a class="button" href="/">Zpět na domů</a></p></div>'
    return page(content, "Story")


# ---------------- VYHLEDAVANI A SLEDOVANI ----------------

@app.route("/search")
def search():
    if not logged():
        return redirect("/login")
    q = request.args.get("q", "").strip()
    content = f'<div class="card"><h1>Najdi nové lidi</h1><form><input name="q" value="{esc(q)}" placeholder="Hledat uživatele..." required><button>Vyhledat</button></form></div>'
    if q:
        try:
            users = supabase.table("users").select("id,username").ilike("username", f"%{q}%").limit(30).execute().data
            profiles, following = get_profiles(), get_following()
            for u in users:
                uid = u["id"]
                content += f'<div class="card user-row"><div class="author"><a href="/user/{uid}">{avatar(uid, profiles)}</a><a href="/user/{uid}"><b>{esc(u["username"])}</b></a></div>{follow_button(uid, following)}</div>'
            if not users:
                content += '<div class="card empty">Žádní uživatelé nenalezeni.</div>'
        except Exception:
            return "Vyhledávání se nepodařilo.", 500
    return page(content, "Vyhledávání")


@app.route("/follow/<int:user_id>", methods=["POST"])
def follow(user_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403
    my_id = session["user_id"]
    if user_id == my_id:
        return "Sám sebe sledovat nemůžeš.", 400
    try:
        if not supabase.table("users").select("id").eq("id", user_id).execute().data:
            return "Uživatel neexistuje.", 404
        existing = supabase.table("follows").select("id").eq("follower_id", my_id).eq("followed_id", user_id).execute().data
        if existing:
            supabase.table("follows").delete().eq("follower_id", my_id).eq("followed_id", user_id).execute()
        else:
            supabase.table("follows").insert({"follower_id": my_id, "followed_id": user_id}).execute()
    except Exception:
        return "Sledování se nepodařilo změnit.", 500
    return safe_back("/search")



# ---------------- PROFILY ----------------

def profile_card(user, posts, followers, followed, profile_photo, own=False):
    if profile_photo:
        img = f'<img class="profile-avatar" src="{esc(photo_url(profile_photo))}">'
    else:
        img = '<div class="profile-avatar avatar-empty">P</div>'
    extra = f'<a class="button" href="/chat/{user["id"]}">Napsat zprávu</a>' if not own else ""
    return f"""<div class="profile-card"><div class="profile-top">{img}<div><h1>{esc(user["username"])}</h1>
    <div class="stats"><div><b>{len(posts)}</b> příspěvků</div><div><b>{len(followers)}</b> sledujících</div><div><b>{len(followed)}</b> sleduje</div></div></div></div>
    <div style="margin-top:17px">{extra}</div></div>"""


@app.route("/user/<int:user_id>")
def user_profile(user_id):
    if not logged():
        return redirect("/login")
    try:
        rows = supabase.table("users").select("id,username").eq("id", user_id).execute().data
        if not rows:
            return "Uživatel nebyl nalezen.", 404
        user = rows[0]
        posts = supabase.table("posts").select("id,filename,user_id,created_at").eq("user_id", user_id).order("created_at", desc=True).execute().data
        profiles, following = get_profiles(), get_following()
        followers = supabase.table("follows").select("id").eq("followed_id", user_id).execute().data
        followed = supabase.table("follows").select("id").eq("follower_id", user_id).execute().data
    except Exception:
        return "Profil se nepodařilo načíst.", 500
    content = profile_card(user, posts, followers, followed, profiles.get(user_id)) + follow_button(user_id, following) + "<h2>Příspěvky</h2>"
    content += render_posts(posts, get_users(), profiles, following)
    if not posts:
        content += '<div class="card empty">Tento uživatel zatím nemá žádné příspěvky.</div>'
    return page(content, user["username"])


@app.route("/profile", methods=["GET", "POST"])
def profile():
    if not logged():
        return redirect("/login")
    my_id = session["user_id"]
    error = ""
    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            action = request.form.get("action")
            try:
                if action == "upload":
                    filename = upload_to(PHOTO_BUCKET, request.files.get("avatar_file"), IMAGE_EXT)
                    supabase.table("profiles").upsert({"user_id": my_id, "avatar": filename}).execute()
                    return redirect("/profile")
                if action == "select":
                    selected = request.form.get("avatar", "")
                    own = supabase.table("posts").select("id").eq("filename", selected).eq("user_id", my_id).execute().data
                    if own:
                        supabase.table("profiles").upsert({"user_id": my_id, "avatar": selected}).execute()
                    else:
                        error = "Můžeš vybrat jen vlastní fotku."
                elif action == "remove":
                    supabase.table("profiles").delete().eq("user_id", my_id).execute()
                    return redirect("/profile")
            except ValueError as e:
                error = str(e)
            except Exception:
                error = "Profilovou fotku se nepodařilo uložit."
    try:
        profiles = get_profiles()
        posts = supabase.table("posts").select("id,filename,user_id,created_at").eq("user_id", my_id).order("created_at", desc=True).execute().data
        followers = supabase.table("follows").select("id").eq("followed_id", my_id).execute().data
        followed = supabase.table("follows").select("id").eq("follower_id", my_id).execute().data
        user = {"id": my_id, "username": session["username"]}
    except Exception:
        return "Profil se nepodařilo načíst.", 500
    content = profile_card(user, posts, followers, followed, profiles.get(my_id), True)
    content += f"""<div class="card"><h2>Profilová fotka</h2><p class="error">{esc(error)}</p>
    <form method="POST" enctype="multipart/form-data">{csrf()}<input type="hidden" name="action" value="upload">
    <input type="file" name="avatar_file" accept="image/*" required><button>Nahrát z mobilu nebo PC</button></form>
    <form method="POST">{csrf()}<input type="hidden" name="action" value="select">"""
    if posts:
        content += '<p class="muted">Nebo vyber některý svůj příspěvek:</p>'
        for p in posts:
            fn = p["filename"]
            content += f'<label style="display:inline-block;margin:6px"><input type="radio" name="avatar" value="{esc(fn)}" style="width:auto"><img src="{esc(photo_url(fn))}" style="width:76px;height:76px;object-fit:cover;border-radius:10px;vertical-align:middle"></label>'
        content += '<p><button>Uložit vybranou fotku</button></p>'
    content += '</form><form method="POST">{csrf()}<input type="hidden" name="action" value="remove"><button style="background:#393449">Odebrat profilovku</button></form></div><h2>Moje příspěvky</h2>'
    content += render_posts(posts, get_users(), profiles, get_following())
    if not posts:
        content += '<div class="card empty">Zatím nemáš žádné příspěvky.</div>'
    return page(content, "Můj profil")


# ---------------- CHATY (PUVODNI TABULKA MESSAGES) ----------------

@app.route("/chats")
def chats():
    if not logged():
        return redirect("/login")
    my_id = session["user_id"]
    try:
        msgs = supabase.table("messages").select("sender_id,receiver_id,content,created_at").or_(f"sender_id.eq.{my_id},receiver_id.eq.{my_id}").order("created_at", desc=True).execute().data
        users = {u["id"]: u["username"] for u in get_users()}
        profiles, latest = get_profiles(), {}
        for m in msgs:
            other = m["receiver_id"] if m["sender_id"] == my_id else m["sender_id"]
            if other not in latest:
                latest[other] = m
    except Exception:
        return "Chaty se nepodařilo načíst. Zkontroluj tabulku messages.", 500
    content = '<div class="card"><h1>Zprávy</h1><p class="muted">Tvoje konverzace.</p>'
    for uid, m in latest.items():
        content += f'<a class="chat-link" href="/chat/{uid}">{avatar(uid, profiles)}<div><b>{esc(users.get(uid, "Uživatel"))}</b><div class="muted" style="font-size:13px">{esc(m["content"][:65])}</div></div></a>'
    if not latest:
        content += '<div class="empty">Zatím nemáš žádné zprávy.</div>'
    return page(content + "</div>", "Zprávy")

@app.route("/chat/<int:user_id>/messages")
def chat_messages(user_id):
    if not logged():
        return jsonify({"error": "Nepřihlášen"}), 401

    my_id = session["user_id"]

    if user_id == my_id:
        return jsonify({"error": "Neplatný chat"}), 400

    try:
        rows = supabase.table("users").select("id").eq(
            "id", user_id
        ).execute().data

        if not rows:
            return jsonify({"error": "Uživatel neexistuje"}), 404

        msgs = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).or_(
            f"and(sender_id.eq.{my_id},receiver_id.eq.{user_id}),"
            f"and(sender_id.eq.{user_id},receiver_id.eq.{my_id})"
        ).order("created_at").execute().data

        return jsonify(msgs)

    except Exception:
        return jsonify({"error": "Chyba při načítání zpráv"}), 500
@app.route("/chat/<int:user_id>", methods=["GET", "POST"])
def chat(user_id):
    if not logged():
        return redirect("/login")

    my_id = session["user_id"]

    if user_id == my_id:
        return "Nemůžeš chatovat sám se sebou.", 400

    try:
        rows = supabase.table("users").select(
            "id,username"
        ).eq("id", user_id).execute().data

        if not rows:
            return "Uživatel neexistuje.", 404

        name = rows[0]["username"]

        if request.method == "POST":
            if not valid_csrf():
                return "Neplatný požadavek.", 400

            txt = request.form.get("content", "").strip()

            if not txt or len(txt) > 1000:
                return "Zpráva musí mít 1 až 1000 znaků.", 400

            supabase.table("messages").insert({
                "sender_id": my_id,
                "receiver_id": user_id,
                "content": txt
            }).execute()

            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"success": True})

            return redirect(f"/chat/{user_id}")

        msgs = supabase.table("messages").select(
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

        <div id="chat-messages" style="margin-top:20px">
    """

    for m in msgs:
        mine = "mine" if m["sender_id"] == my_id else ""

        content += f"""
        <div class="message {mine}">
            {esc(m["content"])}
        </div>
        """

    content += f"""
        </div>

        <form method="POST" action="/chat/{user_id}"
        id="chat-form" style="display:flex;gap:8px;align-items:center">
            {csrf()}
            <input name="content" maxlength="1000"
            placeholder="Napiš zprávu..." required>
            <button type="submit">Odeslat</button>
        </form>
    </div>
    """

    return page(content, "Chat")


# ---------------- LAJKY A KOMENTARE ----------------

@app.route("/like/<int:post_id>", methods=["POST"])
def like_post(post_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403
    try:
        exists = supabase.table("likes").select("id").eq("post_id", post_id).eq("user_id", session["user_id"]).execute().data
        if exists:
            supabase.table("likes").delete().eq("post_id", post_id).eq("user_id", session["user_id"]).execute()
        else:
            supabase.table("likes").insert({"post_id": post_id, "user_id": session["user_id"]}).execute()
    except Exception:
        return "Lajk se nepodařilo uložit.", 500
    return safe_back("/")


@app.route("/comment/<int:post_id>", methods=["POST"])
def add_comment(post_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403
    txt = request.form.get("content", "").strip()
    if not txt or len(txt) > 300:
        return "Komentář musí mít 1 až 300 znaků.", 400
    try:
        if not supabase.table("posts").select("id").eq("id", post_id).execute().data:
            return "Příspěvek neexistuje.", 404
        supabase.table("comments").insert({"post_id": post_id, "user_id": session["user_id"], "content": txt}).execute()
    except Exception:
        return "Komentář se nepodařilo uložit.", 500
    return safe_back("/")


# ---------------- REELS ----------------

@app.route("/reels", methods=["GET", "POST"])
def reels():
    if not logged():
        return redirect("/login")
    error = ""
    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            try:
                filename = upload_to(VIDEO_BUCKET, request.files.get("video"), VIDEO_EXT)
                caption = request.form.get("caption", "").strip()[:300]
                music_id = request.form.get("music_track_id") or None
                if music_id:
                    tracks = supabase.table("music_tracks").select("id").eq("id", int(music_id)).execute().data
                    if not tracks:
                        music_id = None
                supabase.table("reels").insert({"user_id": session["user_id"], "filename": filename, "caption": caption, "music_track_id": int(music_id) if music_id else None}).execute()
                return redirect("/reels")
            except ValueError as e:
                error = str(e)
            except Exception:
                error = "Reel se nepodařilo nahrát. Zkontroluj také limit velikosti videa."
    try:
        rows = supabase.table("reels").select("id,user_id,filename,caption,music_track_id,created_at").order("created_at", desc=True).limit(50).execute().data
        users = {u["id"]: u["username"] for u in get_users()}
        profiles = get_profiles()
        tracks = supabase.table("music_tracks").select("id,title,artist,filename").execute().data
        track_map = {t["id"]: t for t in tracks}
    except Exception:
        return "Reels se nepodařilo načíst. Zkontroluj tabulky reels a music_tracks.", 500
    content = f"""<div class="card"><h1>Reels</h1><p class="muted">Krátká videa od lidí na Pixora.</p><p class="error">{esc(error)}</p>
    <form method="POST" enctype="multipart/form-data">{csrf()}<input type="file" name="video" accept="video/mp4,video/webm,video/quicktime" required>
    <input name="caption" maxlength="300" placeholder="Popisek videa..."><select name="music_track_id"><option value="">Bez hudby</option>"""
    for t in tracks:
        content += f'<option value="{t["id"]}">{esc(t["title"])} — {esc(t["artist"])}</option>'
    content += '</select><button>Nahrát Reel</button></form></div>'
    for r in rows:
        uid = r["user_id"]
        likes = supabase.table("reel_likes").select("id,user_id").eq("reel_id", r["id"]).execute().data
        liked = any(x["user_id"] == session["user_id"] for x in likes)
        music = track_map.get(r.get("music_track_id"))
        music_line = f'<p class="muted">♫ {esc(music["title"])} — {esc(music["artist"])}</p>' if music else ""
        audio = f'<audio controls src="{esc(music_url(music["filename"]))}"></audio>' if music else ""
        content += f"""<article class="reel"><video src="{esc(video_url(r["filename"]))}" controls playsinline preload="metadata"></video>
        <div class="reel-info"><b>{esc(users.get(uid, "Uživatel"))}</b><p>{esc(r.get("caption", ""))}</p>{music_line}{audio}
        <form method="POST" action="/reel-like/{r["id"]}">{csrf()}<button class="like-btn">{"♥" if liked else "♡"} {len(likes)}</button></form></div></article>"""
    if not rows:
        content += '<div class="card empty">Zatím tu nejsou žádná Reels. Přidej první!</div>'
    content += '<div class="card"><p class="muted">Hudební knihovnu spravuje správce. Přidávej pouze hudbu, ke které máš právo ji používat.</p><a href="/admin/music">Správa hudby</a></div>'
    return page(content, "Reels")


@app.route("/reel-like/<int:reel_id>", methods=["POST"])
def reel_like(reel_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403
    try:
        existing = supabase.table("reel_likes").select("id").eq("reel_id", reel_id).eq("user_id", session["user_id"]).execute().data
        if existing:
            supabase.table("reel_likes").delete().eq("reel_id", reel_id).eq("user_id", session["user_id"]).execute()
        else:
            supabase.table("reel_likes").insert({"reel_id": reel_id, "user_id": session["user_id"]}).execute()
    except Exception:
        return "Lajk Reelu se nepodařilo uložit.", 500
    return safe_back("/reels")


# ---------------- HUDEBNI KNIHOVNA - ADMIN ----------------

@app.route("/admin/music", methods=["GET", "POST"])
def admin_music():
    if not session.get("admin"):
        return redirect("/admin/login")
    error = ""
    if request.method == "POST":
        if not valid_csrf():
            error = "Neplatný požadavek."
        else:
            try:
                title = request.form.get("title", "").strip()[:100]
                artist = request.form.get("artist", "").strip()[:100]
                if not title or not artist:
                    raise ValueError("Vyplň název i interpreta.")
                filename = upload_to(MUSIC_BUCKET, request.files.get("audio"), AUDIO_EXT)
                supabase.table("music_tracks").insert({"title": title, "artist": artist, "filename": filename}).execute()
                return redirect("/admin/music")
            except ValueError as e:
                error = str(e)
            except Exception:
                error = "Hudbu se nepodařilo přidat."
    try:
        tracks = supabase.table("music_tracks").select("id,title,artist,filename").execute().data
    except Exception:
        tracks = []
    content = f"""<div class="card"><h1>Správa hudby</h1><p class="muted">Přidávej jen vlastní, volně použitelnou nebo řádně licencovanou hudbu.</p>
    <p class="error">{esc(error)}</p><form method="POST" enctype="multipart/form-data">{csrf()}
    <input name="title" placeholder="Název skladby" required><input name="artist" placeholder="Interpret" required>
    <input type="file" name="audio" accept="audio/*" required><button>Přidat do knihovny</button></form></div><div class="card"><h2>Skladby</h2>"""
    for t in tracks:
        content += f'<div class="notice-row"><span>{esc(t["title"])} — {esc(t["artist"])}</span><audio controls src="{esc(music_url(t["filename"]))}"></audio></div>'
    content += "</div>"
    return page(content, "Správa hudby")


# ---------------- OZNAMENI ----------------

@app.route("/notifications")
def notifications():
    if not logged():
        return redirect("/login")
    my_id = session["user_id"]
    notices = []
    try:
        # Noví sledující
        follows = supabase.table("follows").select("follower_id,created_at").eq("followed_id", my_id).order("created_at", desc=True).limit(30).execute().data
        users = {u["id"]: u["username"] for u in get_users()}
        for f in follows:
            notices.append((f.get("created_at", ""), f'Začal tě sledovat uživatel <b>{esc(users.get(f["follower_id"], "Uživatel"))}</b>.'))
        # Lajky a komentáře u vlastních příspěvků
        posts = supabase.table("posts").select("id").eq("user_id", my_id).execute().data
        for p in posts[:50]:
            likes = supabase.table("likes").select("user_id").eq("post_id", p["id"]).neq("user_id", my_id).execute().data
            for like in likes:
                notices.append(("", f'<b>{esc(users.get(like["user_id"], "Uživatel"))}</b> označil tvůj příspěvek jako To se mi líbí.'))
            comments = supabase.table("comments").select("user_id,content,created_at").eq("post_id", p["id"]).neq("user_id", my_id).execute().data
            for c in comments:
                notices.append((c.get("created_at", ""), f'<b>{esc(users.get(c["user_id"], "Uživatel"))}</b> okomentoval tvůj příspěvek: {esc(c["content"][:100])}'))
        # Zpravy od ostatnich
        incoming = supabase.table("messages").select("sender_id,content,created_at").eq("receiver_id", my_id).neq("sender_id", my_id).order("created_at", desc=True).limit(20).execute().data
        for m in incoming:
            notices.append((m.get("created_at", ""), f'<b>{esc(users.get(m["sender_id"], "Uživatel"))}</b> ti poslal zprávu: {esc(m["content"][:90])}'))
    except Exception:
        return "Oznámení se nepodařilo načíst.", 500
    notices.sort(key=lambda x: x[0] or "", reverse=True)
    content = '<div class="card"><h1>Oznámení</h1><p class="muted">Noví sledující, lajky, komentáře a zprávy.</p>'
    for _, n in notices[:100]:
        content += f'<div class="notice-row"><span>{n}</span></div>'
    if not notices:
        content += '<div class="empty">Zatím nemáš žádná oznámení.</div>'
    content += "</div>"
    return page(content, "Oznámení")


# ---------------- ADMIN A MAZANI ----------------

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
    content = f'<div class="card"><h1>Správce</h1><p class="error">{esc(error)}</p><form method="POST">{csrf()}<input type="password" name="heslo" placeholder="Heslo správce" required><button>Přihlásit</button></form></div>'
    return page(content, "Správce")
def like_post(post_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403

    try:
        exists = supabase.table("likes").select("id").eq(
            "post_id", post_id
        ).eq("user_id", session["user_id"]).execute().data

        if exists:
            supabase.table("likes").delete().eq(
                "post_id", post_id
            ).eq("user_id", session["user_id"]).execute()
            liked = False
        else:
            supabase.table("likes").insert({
                "post_id": post_id,
                "user_id": session["user_id"]
            }).execute()
            liked = True

        count = len(supabase.table("likes").select("id").eq(
            "post_id", post_id
        ).execute().data)

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"liked": liked, "count": count})

    except Exception:
        return "Lajk se nepodařilo uložit.", 500

    return safe_back("/")

@app.route("/delete/<int:post_id>", methods=["POST"])
def add_comment(post_id):
    if not logged() or not valid_csrf():
        return "Nemáš oprávnění.", 403

    txt = request.form.get("content", "").strip()

    if not txt or len(txt) > 300:
        return "Komentář musí mít 1 až 300 znaků.", 400

    try:
        if not supabase.table("posts").select("id").eq(
            "id", post_id
        ).execute().data:
            return "Příspěvek neexistuje.", 404

        supabase.table("comments").insert({
            "post_id": post_id,
            "user_id": session["user_id"],
            "content": txt
        }).execute()

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({
                "username": session["username"],
                "content": txt
            })

    except Exception:
        return "Komentář se nepodařilo uložit.", 500

    return safe_back("/")
def delete_photo(post_id):
    if not session.get("admin") or not valid_csrf():
        return "Nemáš oprávnění.", 403
    try:
        rows = supabase.table("posts").select("filename").eq("id", post_id).execute().data
        if rows:
            fn = rows[0]["filename"]
            supabase.table("likes").delete().eq("post_id", post_id).execute()
            supabase.table("comments").delete().eq("post_id", post_id).execute()
            supabase.table("posts").delete().eq("id", post_id).execute()
            supabase.table("profiles").update({"avatar": None}).eq("avatar", fn).execute()
            supabase.storage.from_(PHOTO_BUCKET).remove([fn])
    except Exception:
        return "Příspěvek se nepodařilo smazat.", 500
    return redirect("/")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
