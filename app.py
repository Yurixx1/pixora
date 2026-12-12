
from flask import Flask, request, redirect, session
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import os
import secrets
import uuid
import sqlite3
from html import escape

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

# Nastav si nove heslo spravce!
ADMIN_PASSWORD = "ZMĚŇ_SI_HESLO"

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED = {"jpg", "jpeg", "png", "gif", "webp"}


def databaze():
    return sqlite3.connect("pixora.db")


def vytvor_databazi():
    db = databaze()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            user_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            UNIQUE(post_id, user_id)
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS profiles (
            user_id INTEGER PRIMARY KEY,
            avatar TEXT
        )
    """)

    db.commit()
    db.close()


vytvor_databazi()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def over_csrf():
    return secrets.compare_digest(
        request.form.get("csrf", ""),
        session.get("csrf", "")
    )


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
                db = databaze()
                try:
                    db.execute(
                        "INSERT INTO users (username, password) VALUES (?, ?)",
                        (username, generate_password_hash(password))
                    )
                    db.commit()

                    user = db.execute(
                        "SELECT id FROM users WHERE username = ?",
                        (username,)
                    ).fetchone()

                    session.clear()
                    session["user_id"] = user[0]
                    session["username"] = username
                    return redirect("/")
                except sqlite3.IntegrityError:
                    chyba = "Tato přezdívka už existuje."
                finally:
                    db.close()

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


@app.route("/login", methods=["GET", "POST"])
def login():
    chyba = ""

    if request.method == "POST":
        if not over_csrf():
            chyba = "Neplatný požadavek."
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            db = databaze()
            user = db.execute(
                "SELECT id, username, password FROM users WHERE username = ?",
                (username,)
            ).fetchone()
            db.close()

            if user and check_password_hash(user[2], password):
                session.clear()
                session["user_id"] = user[0]
                session["username"] = user[1]
                return redirect("/")
            else:
                chyba = "Špatná přezdívka nebo heslo."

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


@app.route("/logout", methods=["POST"])
def logout():
    if not over_csrf():
        return "Neplatný požadavek.", 400

    session.clear()
    return redirect("/login")


@app.route("/", methods=["GET", "POST"])
def domov():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        if not over_csrf():
            return "Neplatný požadavek.", 400

        fotka = request.files.get("fotka")

        if fotka and fotka.filename:
            nazev = secure_filename(fotka.filename)

            if "." in nazev:
                pripona = nazev.rsplit(".", 1)[-1].lower()

                if pripona in ALLOWED:
                    novy_nazev = uuid.uuid4().hex + "." + pripona
                    fotka.save(os.path.join(UPLOAD_FOLDER, novy_nazev))

                    db = databaze()
                    db.execute(
                        "INSERT INTO posts (filename, user_id) VALUES (?, ?)",
                        (novy_nazev, session["user_id"])
                    )
                    db.commit()
                    db.close()

        return redirect("/")

    db = databaze()
    prispevky = db.execute("""
        SELECT posts.id, posts.filename, users.username, profiles.avatar
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN profiles ON profiles.user_id = users.id
        ORDER BY posts.id DESC
    """).fetchall()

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

    for post_id, fotka, autor, avatar in prispevky:
        pocet_lajku = db.execute(
            "SELECT COUNT(*) FROM likes WHERE post_id = ?",
            (post_id,)
        ).fetchone()[0]

        muj_like = db.execute(
            "SELECT id FROM likes WHERE post_id = ? AND user_id = ?",
            (post_id, session["user_id"])
        ).fetchone()

        komentare = db.execute("""
            SELECT users.username, comments.content
            FROM comments
            JOIN users ON comments.user_id = users.id
            WHERE comments.post_id = ?
            ORDER BY comments.id ASC
        """, (post_id,)).fetchall()

        if avatar and os.path.isfile(os.path.join(UPLOAD_FOLDER, avatar)):
            avatar_html = (
                f'<img class="avatar" src="/static/uploads/{escape(avatar)}">'
            )
        else:
            avatar_html = ""

        telo += f"""
        <div class="photo">
            <div class="author">
                {avatar_html}
                <b>{escape(autor)}</b>
            </div>

            <img src="/static/uploads/{escape(fotka)}" alt="Fotka">

            <form method="POST" action="/like/{post_id}">
                <input type="hidden" name="csrf" value="{csrf_token()}">
                <button class="like" type="submit">
                    {"❤️" if muj_like else "🤍"} {pocet_lajku}
                </button>
            </form>

            <h3>Komentáře</h3>
        """

        for komentujici, obsah in komentare:
            telo += f"""
            <div class="comment">
                <b>{escape(komentujici)}</b>: {escape(obsah)}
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

    db.close()

    if not prispevky:
        telo += '<p class="muted">Zatím tu nejsou žádné fotky.</p>'

    return stranka(telo)


@app.route("/like/<int:post_id>", methods=["POST"])
def like_post(post_id):
    if "user_id" not in session or not over_csrf():
        return "Nemáš oprávnění.", 403

    db = databaze()

    existuje = db.execute(
        "SELECT id FROM likes WHERE post_id = ? AND user_id = ?",
        (post_id, session["user_id"])
    ).fetchone()

    if existuje:
        db.execute(
            "DELETE FROM likes WHERE post_id = ? AND user_id = ?",
            (post_id, session["user_id"])
        )
    else:
        db.execute(
            "INSERT INTO likes (post_id, user_id) VALUES (?, ?)",
            (post_id, session["user_id"])
        )

    db.commit()
    db.close()

    return redirect("/")


@app.route("/comment/<int:post_id>", methods=["POST"])
def add_comment(post_id):
    if "user_id" not in session or not over_csrf():
        return "Nemáš oprávnění.", 403

    obsah = request.form.get("content", "").strip()

    if not obsah or len(obsah) > 300:
        return "Komentář musí mít 1 až 300 znaků.", 400

    db = databaze()
    existuje = db.execute(
        "SELECT id FROM posts WHERE id = ?", (post_id,)
    ).fetchone()

    if not existuje:
        db.close()
        return "Příspěvek neexistuje.", 404

    db.execute(
        "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
        (post_id, session["user_id"], obsah)
    )

    db.commit()
    db.close()

    return redirect("/")


@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect("/login")

    user_id = session["user_id"]
    chyba = ""

    db = databaze()

    if request.method == "POST":
        if not over_csrf():
            chyba = "Neplatný požadavek."
        else:
            avatar = request.form.get("avatar", "")

            if avatar:
                vlastni_fotka = db.execute(
                    "SELECT id FROM posts WHERE filename = ? AND user_id = ?",
                    (avatar, user_id)
                ).fetchone()

                if vlastni_fotka:
                    db.execute("""
                        INSERT INTO profiles (user_id, avatar)
                        VALUES (?, ?)
                        ON CONFLICT(user_id)
                        DO UPDATE SET avatar = excluded.avatar
                    """, (user_id, avatar))
                    db.commit()
                else:
                    chyba = "Můžeš vybrat jen vlastní fotku."
            else:
                db.execute(
                    "DELETE FROM profiles WHERE user_id = ?",
                    (user_id,)
                )
                db.commit()

    aktualni = db.execute(
        "SELECT avatar FROM profiles WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    avatar = aktualni[0] if aktualni else None

    fotky = db.execute(
        "SELECT filename FROM posts WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()

    db.close()

    if avatar and os.path.isfile(os.path.join(UPLOAD_FOLDER, avatar)):
        avatar_html = f'<img class="avatar" src="/static/uploads/{escape(avatar)}">'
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
        for (nazev,) in fotky:
            telo += f"""
            <label>
                <input type="radio" name="avatar"
                       value="{escape(nazev)}"
                       style="display:inline;width:auto">
                <img src="/static/uploads/{escape(nazev)}"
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


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    chyba = ""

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

    db = databaze()

    post = db.execute(
        "SELECT filename FROM posts WHERE id = ?", (post_id,)
    ).fetchone()

    if post:
        filename = post[0]

        db.execute("DELETE FROM likes WHERE post_id = ?", (post_id,))
        db.execute("DELETE FROM comments WHERE post_id = ?", (post_id,))
        db.execute("DELETE FROM posts WHERE id = ?", (post_id,))

        db.execute(
            "UPDATE profiles SET avatar = NULL WHERE avatar = ?",
            (filename,)
        )

        cesta = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.isfile(cesta):
            os.remove(cesta)

    db.commit()
    db.close()

    return redirect("/")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
