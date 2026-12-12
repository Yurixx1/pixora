
from flask import Flask, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from supabase import create_client
from html import escape
from datetime import datetime, timezone
import os
import secrets
import uuid

app = Flask(__name__)

secret_key = os.environ.get("FLASK_SECRET_KEY")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

if not secret_key or not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Chybí nastavení v Renderu.")

app.secret_key = secret_key
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_SECURE"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.permanent_session_lifetime = 60 * 60 * 24 * 30

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

BUCKET = "photos"
ALLOWED = {"jpg", "jpeg", "png", "gif", "webp"}


# -------------------------
# POMOCNÉ FUNKCE
# -------------------------

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def over_csrf():
    return secrets.compare_digest(
        request.form.get("csrf", ""),
        session.get("csrf", "")
    )


def prihlasen():
    return "user_id" in session


def url_fotky(nazev):
    if not nazev:
        return ""
    return supabase.storage.from_(BUCKET).get_public_url(nazev)


def formular_csrf():
    return f'<input type="hidden" name="csrf" value="{csrf_token()}">'


def tlacitko_sledovat(user_id, sleduji):
    text = "Přestat sledovat" if sleduji else "Sledovat"
    return f"""
    <form method="POST" action="/follow/{user_id}">
        {formular_csrf()}
        <button type="submit">{text}</button>
    </form>
    """


def stranka(telo, nadpis="Pixora"):
    jmeno = escape(session.get("username", ""))

    if prihlasen():
        navigace = f"""
        <a href="/">Domů</a>
        <a href="/search">Hledat</a>
        <a href="/chats">Chaty</a>
        <a href="/profile">Profil</a>
        <form method="POST" action="/logout" style="display:inline">
            {formular_csrf()}
            <button type="submit">Odhlásit</button>
        </form>
        """
    else:
        navigace = '<a href="/login">Přihlášení</a>'

    return f"""
    <!DOCTYPE html>
    <html lang="cs">
    <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(nadpis)}</title>

    <style>
    * {{ box-sizing: border-box; }}

    body {{
        margin: 0;
        background: #f5f5fc;
        font-family: Arial, sans-serif;
        color: #25243a;
    }}

    header {{
        background: white;
        padding: 15px 5%;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        box-shadow: 0 3px 20px #25243a12;
    }}

    .logo {{
        font-size: 30px;
        font-weight: bold;
        color: #7555e8;
    }}

    .nav {{
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
    }}

    .nav a {{
        color: #7555e8;
        text-decoration: none;
        font-weight: bold;
    }}

    main {{
        max-width: 700px;
        margin: 30px auto;
        padding: 0 15px;
    }}

    .card, .photo {{
        background: white;
        padding: 16px;
        border-radius: 16px;
        margin-bottom: 20px;
        box-shadow: 0 5px 25px #25243a10;
    }}

    input {{
        display: block;
        width: 100%;
        padding: 12px;
        margin: 12px 0;
        border: 1px solid #ddd;
        border-radius: 9px;
    }}

    button, .button {{
        background: #7555e8;
        color: white;
        border: 0;
        padding: 11px 16px;
        border-radius: 9px;
        cursor: pointer;
        text-decoration: none;
        display: inline-block;
    }}

    .photo img.post-image {{
        width: 100%;
        max-height: 600px;
        object-fit: contain;
        border-radius: 12px;
        display: block;
    }}

    .avatar {{
        width: 48px;
        height: 48px;
        border-radius: 50%;
        object-fit: cover;
        vertical-align: middle;
        margin-right: 8px;
    }}

    .author {{
        display: flex;
        align-items: center;
        margin-bottom: 12px;
    }}

    .like {{
        margin-top: 12px;
        background: #f1edff;
        color: #7555e8;
    }}

    .comment {{
        border-top: 1px solid #eee;
        padding-top: 8px;
        margin-top: 8px;
        overflow-wrap: anywhere;
    }}

    .delete {{
        background: #d33;
        margin-top: 10px;
    }}

    .error {{ color: #d33; }}
    .muted {{ color: #888; }}

    .user-row {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        padding: 12px 0;
        border-bottom: 1px solid #eee;
    }}

    .user-row a {{
        color: #7555e8;
        font-weight: bold;
        text-decoration: none;
    }}

    .gallery {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
    }}

    .gallery img {{
        width: 100%;
        aspect-ratio: 1;
        object-fit: cover;
        border-radius: 8px;
    }}

    .message {{
        padding: 10px 14px;
        border-radius: 14px;
        margin: 8px 0;
        max-width: 80%;
        overflow-wrap: anywhere;
        background: #eee;
    }}

    .mine {{
        background: #e7dfff;
        margin-left: auto;
    }}

    .chat-link {{
        display: block;
        padding: 14px;
        border-bottom: 1px solid #eee;
        color: #25243a;
        text-decoration: none;
    }}
    </style>
    </head>

    <body>
    <header>
        <div class="logo">Pixora.</div>
        <div class="nav">
            {jmeno}
            {navigace}
        </div>
    </header>

    <main>
    {telo}
    </main>
    </body>
    </html>
    """


def nacti_uzivatele():
    return supabase.table("users").select("id,username").execute().data


def nacti_profily():
    return {
        p["user_id"]: p["avatar"]
        for p in supabase.table("profiles").select(
            "user_id,avatar"
        ).execute().data
    }


def avatar_html(user_id, profily):
    avatar = profily.get(user_id)
    if avatar:
        return f'<img class="avatar" src="{escape(url_fotky(avatar))}">'
    return '<span class="avatar">👤</span>'


def zobraz_prispevky(prispevky, uzivatele, profily):
    uzivatele_map = {u["id"]: u["username"] for u in uzivatele}
    telo = ""

    for post in prispevky:
        post_id = post["id"]
        autor_id = post["user_id"]
        autor = uzivatele_map.get(autor_id, "Neznámý uživatel")

        lajky = supabase.table("likes").select(
            "id,user_id"
        ).eq("post_id", post_id).execute().data

        komentare = supabase.table("comments").select(
            "user_id,content"
        ).eq("post_id", post_id).order("created_at").execute().data

        muj_like = any(
            l["user_id"] == session["user_id"] for l in lajky
        )

        telo += f"""
        <div class="photo">
            <div class="author">
                <a href="/user/{autor_id}">
                    {avatar_html(autor_id, profily)}
                </a>
                <a href="/user/{autor_id}">
                    <b>{escape(autor)}</b>
                </a>
            </div>

            <img class="post-image"
                 src="{escape(url_fotky(post["filename"]))}">

            <form method="POST" action="/like/{post_id}">
                {formular_csrf()}
                <button class="like" type="submit">
                    {"❤️" if muj_like else "🤍"} {len(lajky)}
                </button>
            </form>

            <h3>Komentáře</h3>
        """

        for komentar in komentare:
            jmeno = uzivatele_map.get(
                komentar["user_id"], "Neznámý uživatel"
            )
            telo += f"""
            <div class="comment">
                <b>{escape(jmeno)}</b>: {escape(komentar["content"])}
            </div>
            """

        telo += f"""
            <form method="POST" action="/comment/{post_id}">
                {formular_csrf()}
                <input name="content" maxlength="300"
                       placeholder="Napiš komentář..." required>
                <button type="submit">Odeslat</button>
            </form>
        """

        if session.get("admin"):
            telo += f"""
            <form method="POST" action="/delete/{post_id}">
                {formular_csrf()}
                <button class="delete" type="submit">Smazat příspěvek</button>
            </form>
            """

        telo += "</div>"

    return telo


# -------------------------
# REGISTRACE
# -------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    chyba = ""

    if request.method == "POST":
        if not over_csrf():
            chyba = "Neplatný požadavek."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            if len(username) < 3 or len(username) > 20:
                chyba = "Přezdívka musí mít 3 až 20 znaků."
            elif not username.replace("_", "").isalnum():
                chyba = "Použij jen písmena, čísla a podtržítko."
            elif len(password) < 8:
                chyba = "Heslo musí mít alespoň 8 znaků."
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
                    chyba = "Tato přezdívka už existuje nebo nastala chyba."

    telo = f"""
    <div class="card">
        <h1>Registrace</h1>
        <p class="error">{escape(chyba)}</p>
        <form method="POST">
            {formular_csrf()}
            <input name="username" placeholder="Přezdívka" required>
            <input type="password" name="password"
                   placeholder="Heslo (min. 8 znaků)" required>
            <button type="submit">Vytvořit účet</button>
        </form>
        <p>Už máš účet? <a href="/login">Přihlas se</a></p>
    </div>
    """
    return stranka(telo, "Registrace")


# -------------------------
# PŘIHLÁŠENÍ
# -------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    chyba = ""

    if request.method == "POST":
        if not over_csrf():
            chyba = "Neplatný požadavek."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            try:
                vysledek = supabase.table("users").select(
                    "id,username,password"
                ).eq("username", username).execute()

                if vysledek.data:
                    user = vysledek.data[0]
                    if check_password_hash(user["password"], password):
                        session.clear()
                        session.permanent = True
                        session["user_id"] = user["id"]
                        session["username"] = user["username"]
                        return redirect("/")

                chyba = "Špatná přezdívka nebo heslo."
            except Exception:
                chyba = "Chyba připojení k databázi."

    telo = f"""
    <div class="card">
        <h1>Přihlášení</h1>
        <p class="error">{escape(chyba)}</p>
        <form method="POST">
            {formular_csrf()}
            <input name="username" placeholder="Přezdívka" required>
            <input type="password" name="password" placeholder="Heslo" required>
            <button type="submit">Přihlásit se</button>
        </form>
        <p>Nemáš účet? <a href="/register">Zaregistruj se</a></p>
    </div>
    """
    return stranka(telo, "Přihlášení")


# -------------------------
# ODHLÁŠENÍ
# -------------------------

@app.route("/logout", methods=["POST"])
def logout():
    if not over_csrf():
        return "Neplatný požadavek.", 400
    session.clear()
    return redirect("/login")


# -------------------------
# DOMŮ
# -------------------------

@app.route("/", methods=["GET", "POST"])
def domov():
    if not prihlasen():
        return redirect("/login")

    if request.method == "POST":
        if not over_csrf():
            return "Neplatný požadavek.", 400

        fotka = request.files.get("fotka")

        if fotka and fotka.filename:
            if "." not in fotka.filename:
                return "Neplatný soubor.", 400

            pripona = fotka.filename.rsplit(".", 1)[-1].lower()
            if pripona not in ALLOWED:
                return "Tento typ souboru není povolen.", 400

            nazev = uuid.uuid4().hex + "." + pripona

            try:
                supabase.storage.from_(BUCKET).upload(
                    nazev,
                    fotka.read(),
                    {
                        "content-type": fotka.mimetype or "image/jpeg",
                        "upsert": "false"
                    }
                )
                supabase.table("posts").insert({
                    "filename": nazev,
                    "user_id": session["user_id"]
                }).execute()
            except Exception:
                return "Fotku se nepodařilo nahrát.", 500

        return redirect("/")

    try:
        sledovani = supabase.table("follows").select(
            "followed_id"
        ).eq("follower_id", session["user_id"]).execute().data

        ids = [session["user_id"]] + [
            s["followed_id"] for s in sledovani
        ]

        prispevky = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).in_("user_id", ids).order(
            "created_at", desc=True
        ).execute().data

        uzivatele = nacti_uzivatele()
        profily = nacti_profily()

    except Exception:
        return "Nepodařilo se načíst příspěvky.", 500

    telo = f"""
    <div class="card">
        <h1>Vítej na Pixora!</h1>
        <p class="muted">Objevuj. Sdílej. Bav se.</p>
        <form method="POST" enctype="multipart/form-data">
            {formular_csrf()}
            <input type="file" name="fotka" accept="image/*" required>
            <button type="submit">+ Nahrát fotku</button>
        </form>
    </div>
    <h2>Domů</h2>
    <p class="muted">Příspěvky od lidí, které sleduješ, a tvoje vlastní.</p>
    """

    telo += zobraz_prispevky(prispevky, uzivatele, profily)

    if not prispevky:
        telo += '<p class="muted">Zatím tu nejsou žádné příspěvky. Zkus někoho najít!</p>'

    return stranka(telo)


# -------------------------
# VYHLEDÁVÁNÍ
# -------------------------

@app.route("/search")
def search():
    if not prihlasen():
        return redirect("/login")

    q = request.args.get("q", "").strip()
    telo = """
    <div class="card">
        <h1>Vyhledávání lidí</h1>
        <form method="GET">
            <input name="q" placeholder="Hledat přezdívku..."
                   value="{q}" required>
            <button type="submit">Hledat</button>
        </form>
    </div>
    """.format(q=escape(q))

    if q:
        try:
            uzivatele = supabase.table("users").select(
                "id,username"
            ).ilike("username", f"%{q}%").limit(30).execute().data

            profily = nacti_profily()

            for user in uzivatele:
                uid = user["id"]
                if uid == session["user_id"]:
                    continue

                sleduji = supabase.table("follows").select(
                    "id"
                ).eq("follower_id", session["user_id"]).eq(
                    "followed_id", uid
                ).execute().data

                telo += f"""
                <div class="card user-row">
                    <div>
                        {avatar_html(uid, profily)}
                        <a href="/user/{uid}">{escape(user["username"])}</a>
                    </div>
                    {tlacitko_sledovat(uid, bool(sleduji))}
                </div>
                """

            if not uzivatele:
                telo += "<p>Nikdo takový nebyl nalezen.</p>"

        except Exception:
            return "Chyba vyhledávání.", 500

    return stranka(telo, "Vyhledávání")


# -------------------------
# SLEDOVÁNÍ
# -------------------------

@app.route("/follow/<int:user_id>", methods=["POST"])
def follow(user_id):
    if not prihlasen() or not over_csrf():
        return "Nemáš oprávnění.", 403

    moje_id = session["user_id"]

    if user_id == moje_id:
        return "Sám sebe sledovat nemůžeš.", 400

    try:
        existuje = supabase.table("users").select(
            "id"
        ).eq("id", user_id).execute().data

        if not existuje:
            return "Uživatel neexistuje.", 404

        sledovani = supabase.table("follows").select(
            "id"
        ).eq("follower_id", moje_id).eq(
            "followed_id", user_id
        ).execute().data

        if sledovani:
            supabase.table("follows").delete().eq(
                "follower_id", moje_id
            ).eq("followed_id", user_id).execute()
        else:
            supabase.table("follows").insert({
                "follower_id": moje_id,
                "followed_id": user_id
            }).execute()

    except Exception:
        return "Sledování se nepodařilo změnit.", 500

    return redirect(request.referrer or "/search")


# -------------------------
# PROFIL JINÉHO UŽIVATELE
# -------------------------

@app.route("/user/<int:user_id>")
def user_profile(user_id):
    if not prihlasen():
        return redirect("/login")

    try:
        vysledek = supabase.table("users").select(
            "id,username"
        ).eq("id", user_id).execute().data

        if not vysledek:
            return "Uživatel nebyl nalezen.", 404

        user = vysledek[0]
        profily = nacti_profily()

        prispevky = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).eq("user_id", user_id).order(
            "created_at", desc=True
        ).execute().data

        sledujici = supabase.table("follows").select(
            "id"
        ).eq("followed_id", user_id).execute().data

        sledovani = supabase.table("follows").select(
            "id"
        ).eq("follower_id", user_id).execute().data

        muj_follow = supabase.table("follows").select(
            "id"
        ).eq("follower_id", session["user_id"]).eq(
            "followed_id", user_id
        ).execute().data

    except Exception:
        return "Profil se nepodařilo načíst.", 500

    telo = f"""
    <div class="card">
        {avatar_html(user_id, profily)}
        <h1>{escape(user["username"])}</h1>
        <p>{len(sledujici)} sledujících · {len(sledovani)} sledovaných</p>
        {"".join([])}
    """

    if user_id != session["user_id"]:
        telo += tlacitko_sledovat(user_id, bool(muj_follow))
        telo += f'<a class="button" href="/chat/{user_id}">Napsat zprávu</a>'

    telo += "</div><h2>Příspěvky</h2>"
    telo += zobraz_prispevky(prispevky, nacti_uzivatele(), profily)

    if not prispevky:
        telo += "<p class='muted'>Tento uživatel zatím nemá žádné příspěvky.</p>"

    return stranka(telo, "Profil")


# -------------------------
# MŮJ PROFIL
# -------------------------

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if not prihlasen():
        return redirect("/login")

    user_id = session["user_id"]
    chyba = ""

    try:
        if request.method == "POST":
            if not over_csrf():
                chyba = "Neplatný požadavek."
            else:
                avatar = request.form.get("avatar", "")

                if avatar:
                    vlastni = supabase.table("posts").select(
                        "id"
                    ).eq("filename", avatar).eq(
                        "user_id", user_id
                    ).execute().data

                    if vlastni:
                        supabase.table("profiles").upsert({
                            "user_id": user_id,
                            "avatar": avatar
                        }).execute()
                    else:
                        chyba = "Můžeš vybrat jen vlastní fotku."
                else:
                    supabase.table("profiles").delete().eq(
                        "user_id", user_id
                    ).execute()

        aktualni = supabase.table("profiles").select(
            "avatar"
        ).eq("user_id", user_id).execute().data

        avatar = aktualni[0]["avatar"] if aktualni else None

        fotky = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).eq("user_id", user_id).order(
            "created_at", desc=True
        ).execute().data

        sledujici = supabase.table("follows").select(
            "id"
        ).eq("followed_id", user_id).execute().data

        sledovani = supabase.table("follows").select(
            "id"
        ).eq("follower_id", user_id).execute().data

    except Exception:
        return "Nepodařilo se načíst profil.", 500

    telo = f"""
    <div class="card">
        <h1>Můj profil</h1>
        {avatar_html(user_id, {user_id: avatar})}
        <h2>{escape(session["username"])}</h2>
        <p>{len(sledujici)} sledujících · {len(sledovani)} sledovaných</p>
        <p class="error">{escape(chyba)}</p>
        <h3>Vyber si profilovou fotku</h3>
        <form method="POST">
            {formular_csrf()}
    """

    if fotky:
        for fotka in fotky:
            nazev = fotka["filename"]
            telo += f"""
            <label>
                <input type="radio" name="avatar"
                       value="{escape(nazev)}"
                       style="display:inline;width:auto">
                <img src="{escape(url_fotky(nazev))}"
                     style="width:100px;height:100px;object-fit:cover;
                            border-radius:12px;vertical-align:middle">
            </label>
            <br><br>
            """

        telo += '<button type="submit">Uložit profilovku</button>'
    else:
        telo += "<p>Nejdřív nahraj nějakou fotku.</p>"

    telo += """
            <button type="submit" name="avatar" value="">
                Odebrat profilovku
            </button>
        </form>
    </div>
    <h2>Moje příspěvky</h2>
    """

    telo += zobraz_prispevky(fotky, nacti_uzivatele(), nacti_profily())

    if not fotky:
        telo += "<p>Zatím nemáš žádné příspěvky.</p>"

    return stranka(telo, "Můj profil")


# -------------------------
# CHATY
# -------------------------

@app.route("/chats")
def chats():
    if not prihlasen():
        return redirect("/login")

    moje_id = session["user_id"]

    try:
        zpravy = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).or_(
            f"sender_id.eq.{moje_id},receiver_id.eq.{moje_id}"
        ).order("created_at", desc=True).execute().data

        uzivatele = {u["id"]: u["username"] for u in nacti_uzivatele()}
        posledni = {}

        for z in zpravy:
            jiny = (
                z["receiver_id"]
                if z["sender_id"] == moje_id
                else z["sender_id"]
            )
            if jiny not in posledni:
                posledni[jiny] = z

    except Exception:
        return "Chaty se nepodařilo načíst.", 500

    telo = '<div class="card"><h1>Moje chaty</h1>'

    for uid, zprava in posledni.items():
        jmeno = uzivatele.get(uid, "Neznámý uživatel")
        telo += f"""
        <a class="chat-link" href="/chat/{uid}">
            <b>{escape(jmeno)}</b><br>
            <span class="muted">{escape(zprava["content"][:60])}</span>
        </a>
        """

    telo += "</div>"

    if not posledni:
        telo += "<p>Zatím nemáš žádné chaty. Najdi někoho a napiš mu!</p>"

    return stranka(telo, "Chaty")


@app.route("/chat/<int:user_id>", methods=["GET", "POST"])
def chat(user_id):
    if not prihlasen():
        return redirect("/login")

    moje_id = session["user_id"]

    if user_id == moje_id:
        return "Nemůžeš chatovat sám se sebou.", 400

    try:
        vysledek = supabase.table("users").select(
            "id,username"
        ).eq("id", user_id).execute().data

        if not vysledek:
            return "Uživatel neexistuje.", 404

        jmeno = vysledek[0]["username"]

        if request.method == "POST":
            if not over_csrf():
                return "Neplatný požadavek.", 400

            obsah = request.form.get("content", "").strip()

            if not obsah or len(obsah) > 1000:
                return "Zpráva musí mít 1 až 1000 znaků.", 400

            supabase.table("messages").insert({
                "sender_id": moje_id,
                "receiver_id": user_id,
                "content": obsah
            }).execute()

            return redirect(f"/chat/{user_id}")

        zpravy = supabase.table("messages").select(
            "sender_id,receiver_id,content,created_at"
        ).or_(
            f"and(sender_id.eq.{moje_id},receiver_id.eq.{user_id}),"
            f"and(sender_id.eq.{user_id},receiver_id.eq.{moje_id})"
        ).order("created_at").execute().data

    except Exception:
        return "Chat se nepodařilo načíst.", 500

    telo = f"""
    <div class="card">
        <h1>Chat s {escape(jmeno)}</h1>
        <a href="/user/{user_id}">Zobrazit profil</a>
    """

    for z in zpravy:
        moje = z["sender_id"] == moje_id
        telo += f"""
        <div class="message {"mine" if moje else ""}">
            {escape(z["content"])}
        </div>
        """

    telo += f"""
        <form method="POST">
            {formular_csrf()}
            <input name="content" maxlength="1000"
                   placeholder="Napiš zprávu..." required>
            <button type="submit">Odeslat</button>
        </form>
    </div>
    """

    return stranka(telo, "Chat")


# -------------------------
# LAJKY A KOMENTÁŘE
# -------------------------

@app.route("/like/<int:post_id>", methods=["POST"])
def like_post(post_id):
    if not prihlasen() or not over_csrf():
        return "Nemáš oprávnění.", 403

    try:
        existuje = supabase.table("likes").select(
            "id"
        ).eq("post_id", post_id).eq(
            "user_id", session["user_id"]
        ).execute().data

        if existuje:
            supabase.table("likes").delete().eq(
                "post_id", post_id
            ).eq("user_id", session["user_id"]).execute()
        else:
            supabase.table("likes").insert({
                "post_id": post_id,
                "user_id": session["user_id"]
            }).execute()

    except Exception:
        return "Nepodařilo se uložit lajk.", 500

    return redirect(request.referrer or "/")


@app.route("/comment/<int:post_id>", methods=["POST"])
def add_comment(post_id):
    if not prihlasen() or not over_csrf():
        return "Nemáš oprávnění.", 403

    obsah = request.form.get("content", "").strip()

    if not obsah or len(obsah) > 300:
        return "Komentář musí mít 1 až 300 znaků.", 400

    try:
        existuje = supabase.table("posts").select(
            "id"
        ).eq("id", post_id).execute().data

        if not existuje:
            return "Příspěvek neexistuje.", 404

        supabase.table("comments").insert({
            "post_id": post_id,
            "user_id": session["user_id"],
            "content": obsah
        }).execute()

    except Exception:
        return "Komentář se nepodařilo uložit.", 500

    return redirect(request.referrer or "/")


# -------------------------
# SPRÁVCE
# -------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    chyba = ""

    if not ADMIN_PASSWORD:
        return "Heslo správce není nastavené.", 503

    if request.method == "POST":
        if not over_csrf():
            chyba = "Neplatný požadavek."
        elif request.form.get("heslo") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect("/")
        else:
            chyba = "Špatné heslo!"

    telo = f"""
    <div class="card">
        <h2>Přihlášení správce</h2>
        <p class="error">{escape(chyba)}</p>
        <form method="POST">
            {formular_csrf()}
            <input type="password" name="heslo"
                   placeholder="Heslo správce" required>
            <button type="submit">Přihlásit</button>
        </form>
    </div>
    """
    return stranka(telo)


@app.route("/delete/<int:post_id>", methods=["POST"])
def delete_photo(post_id):
    if not session.get("admin") or not over_csrf():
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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
