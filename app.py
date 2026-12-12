
from flask import Flask, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from supabase import create_client
from html import escape
import os
import secrets
import uuid

# -------------------------
# NASTAVENÍ
# -------------------------

app = Flask(__name__)

secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Chybí FLASK_SECRET_KEY v Renderu.")

app.secret_key = secret_key
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_SECURE"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.permanent_session_lifetime = 60 * 60 * 24 * 30

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Chybí Supabase údaje v Renderu.")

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


def stranka(telo, nadpis="Pixora"):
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
        box-shadow: 0 3px 20px #25243a12;
    }}

    .logo {{
        font-size: 30px;
        font-weight: bold;
        color: #7555e8;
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

    .photo img {{
        width: 100%;
        max-height: 600px;
        object-fit: contain;
        border-radius: 12px;
        display: block;
    }}

    .avatar {{
        width: 42px !important;
        height: 42px !important;
        border-radius: 50%;
        object-fit: cover !important;
        display: inline-block !important;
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

    .nav a {{
        color: #7555e8;
        text-decoration: none;
        margin-left: 10px;
        font-weight: bold;
    }}
    </style>
    </head>

    <body>
    <header>
        <div class="logo">Pixora.</div>
        <div class="nav">
            {escape(session.get("username", ""))}
            <a href="/">Domů</a>
            <a href="/profile">Profil</a>
        </div>
    </header>

    <main>
    {telo}
    </main>
    </body>
    </html>
    """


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
                    vysledek = supabase.table("users").insert({
                        "username": username,
                        "password": generate_password_hash(password)
                    }).execute()

                    user = vysledek.data[0]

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
            <input type="hidden" name="csrf" value="{csrf_token()}">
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
            <input type="hidden" name="csrf" value="{csrf_token()}">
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
# HLAVNÍ STRÁNKA A FOTKY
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
            nazev = fotka.filename

            if "." not in nazev:
                return "Neplatný soubor.", 400

            pripona = nazev.rsplit(".", 1)[-1].lower()

            if pripona not in ALLOWED:
                return "Tento typ souboru není povolen.", 400

            novy_nazev = uuid.uuid4().hex + "." + pripona

            try:
                obsah = fotka.read()
                supabase.storage.from_(BUCKET).upload(
                    novy_nazev,
                    obsah,
                    {
                        "content-type": fotka.mimetype or "image/jpeg",
                        "upsert": "false"
                    }
                )

                supabase.table("posts").insert({
                    "filename": novy_nazev,
                    "user_id": session["user_id"]
                }).execute()

            except Exception:
                return "Fotku se nepodařilo nahrát.", 500

        return redirect("/")

    try:
        prispevky = supabase.table("posts").select(
            "id,filename,user_id,created_at"
        ).order("created_at", desc=True).execute().data

        uzivatele = supabase.table("users").select(
            "id,username"
        ).execute().data

        profily = supabase.table("profiles").select(
            "user_id,avatar"
        ).execute().data

        uzivatele_map = {u["id"]: u["username"] for u in uzivatele}
        profily_map = {p["user_id"]: p["avatar"] for p in profily}

    except Exception:
        return "Nepodařilo se načíst příspěvky.", 500

    telo = f"""
    <div class="card">
        <h1>Vítej na Pixora!</h1>
        <p class="muted">Objevuj. Sdílej. Bav se.</p>

        <form method="POST" enctype="multipart/form-data">
            <input type="hidden" name="csrf" value="{csrf_token()}">
            <input type="file" name="fotka" accept="image/*" required>
            <button type="submit">+ Nahrát fotku</button>
        </form>

        <form method="POST" action="/logout">
            <input type="hidden" name="csrf" value="{csrf_token()}">
            <button type="submit">Odhlásit se</button>
        </form>
    </div>

    <h2>Galerie</h2>
    """

    for post in prispevky:
        post_id = post["id"]
        fotka = post["filename"]
        autor = uzivatele_map.get(post["user_id"], "Neznámý uživatel")
        avatar = profily_map.get(post["user_id"])

        try:
            lajky = supabase.table("likes").select(
                "id,user_id"
            ).eq("post_id", post_id).execute().data

            komentare = supabase.table("comments").select(
                "user_id,content"
            ).eq("post_id", post_id).order("created_at").execute().data

        except Exception:
            lajky = []
            komentare = []

        pocet_lajku = len(lajky)
        muj_like = any(
            like["user_id"] == session["user_id"] for like in lajky
        )

        avatar_html = ""
        if avatar:
            avatar_html = (
                f'<img class="avatar" src="{escape(url_fotky(avatar))}">'
            )

        telo += f"""
        <div class="photo">
            <div class="author">
                {avatar_html}
                <b>{escape(autor)}</b>
            </div>

            <img src="{escape(url_fotky(fotka))}" alt="Fotka">

            <form method="POST" action="/like/{post_id}">
                <input type="hidden" name="csrf" value="{csrf_token()}">
                <button class="like" type="submit">
                    {"❤️" if muj_like else "🤍"} {pocet_lajku}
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
                <input type="hidden" name="csrf" value="{csrf_token()}">
                <input name="content" maxlength="300"
                       placeholder="Napiš komentář..." required>
                <button type="submit">Odeslat</button>
            </form>
        """

        if session.get("admin"):
            telo += f"""
            <form method="POST" action="/delete/{post_id}">
                <input type="hidden" name="csrf" value="{csrf_token()}">
                <button class="delete" type="submit">Smazat příspěvek</button>
            </form>
            """

        telo += "</div>"

    if not prispevky:
        telo += '<p class="muted">Zatím tu nejsou žádné fotky.</p>'

    return stranka(telo)


# -------------------------
# LAJKY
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

    return redirect("/")


# -------------------------
# KOMENTÁŘE
# -------------------------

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

    return redirect("/")


# -------------------------
# PROFIL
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
            "filename"
        ).eq("user_id", user_id).order(
            "created_at", desc=True
        ).execute().data

    except Exception:
        return "Nepodařilo se načíst profil.", 500

    if avatar:
        avatar_html = (
            f'<img class="avatar" src="{escape(url_fotky(avatar))}">'
        )
    else:
        avatar_html = "<p class='muted'>Zatím nemáš profilovku.</p>"

    telo = f"""
    <div class="card">
        <h1>Můj profil</h1>
        {avatar_html}
        <h2>{escape(session["username"])}</h2>
        <p class="error">{escape(chyba)}</p>
        <h3>Vyber si profilovou fotku</h3>
        <form method="POST">
            <input type="hidden" name="csrf" value="{csrf_token()}">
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
    """

    return stranka(telo, "Můj profil")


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
            <input type="hidden" name="csrf" value="{csrf_token()}">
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


# -------------------------
# SPUŠTĚNÍ
# -------------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
