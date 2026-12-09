import os
import re
from datetime import datetime, date
import json
import requests
from bs4 import BeautifulSoup
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    abort,
    send_from_directory,
    session,
)

from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

# ------------------------------------------------------------------------------
# App / Config
# ------------------------------------------------------------------------------

app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    f"sqlite:///{os.path.join(BASE_DIR, 'burrowowls.db')}",
)
# Hosts hand out "postgres://" / "postgresql://" / "postgresql+psycopg://"; always use the
# psycopg2 driver listed in requirements.txt.
DATABASE_URL = re.sub(r"^postgres(ql)?(\+\w+)?://", "postgresql+psycopg2://", DATABASE_URL)

UPLOAD_ROOT = os.environ.get(
    "UPLOAD_ROOT",
    os.path.join(BASE_DIR, "uploads"),
)

UPLOAD_KEY = os.environ.get("UPLOAD_KEY")  # shared family key
YEAR = 2026

app.config.update(
    SQLALCHEMY_DATABASE_URI=DATABASE_URL,
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SECRET_KEY=os.environ.get("SECRET_KEY", None),
    # Neon suspends idle databases and drops connections; test them before use.
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 280},
)

db = SQLAlchemy(app)

# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

PEOPLE = {
    "richard": "Richard",
    "gillian": "Gillian",
    "felicity": "Felicity",
    "elisabeth": "Elisabeth",
    "penelope": "Penelope",
    "peregrine": "Peregrine",
}


def normalize_person(person: str):
    key = person.lower()
    if key not in PEOPLE:
        abort(404)
    return key, PEOPLE[key]


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def uploads_disabled() -> bool:
    return not bool(UPLOAD_KEY)


def is_unlocked() -> bool:
    return session.get("unlocked", False)


def require_unlock():
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if uploads_disabled():
                abort(403)
            if not is_unlocked():
                abort(403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_site_visits() -> int:
    path = os.path.join(BASE_DIR, "site_visits.txt")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write("0")
    with open(path, "r+") as f:
        count = int(f.read().strip() or "0")
        count += 1
        f.seek(0)
        f.write(str(count))
        f.truncate()
    return count


# ------------------------------------------------------------------------------
# Models
# ------------------------------------------------------------------------------

class WineReview(db.Model):
    __tablename__ = "wine_reviews"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(300), nullable=False)
    vintage = db.Column(db.String(10), nullable=True)
    region = db.Column(db.String(200), nullable=True)
    varietal = db.Column(db.String(200), nullable=True)
    rating = db.Column(db.Integer, nullable=True)  # 1–10
    notes = db.Column(db.Text, nullable=True)
    tasted_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AudiobookReview(db.Model):
    __tablename__ = "audiobook_reviews"

    id = db.Column(db.Integer, primary_key=True)
    person = db.Column(db.String(50), nullable=False, index=True)

    # User input
    audible_url = db.Column(db.String(800), nullable=True)

    listened_date = db.Column(db.Date, nullable=True)
    rating = db.Column(db.Integer, nullable=True)  # 1–10
    review_text = db.Column(db.Text, nullable=True)

    # Auto-fetched metadata (best-effort)
    title = db.Column(db.String(400), nullable=True)
    author = db.Column(db.String(400), nullable=True)
    narrator = db.Column(db.String(400), nullable=True)
    release_date = db.Column(db.String(100), nullable=True)
    synopsis = db.Column(db.Text, nullable=True)
    cover_url = db.Column(db.String(800), nullable=True)

    source = db.Column(db.String(100), nullable=True)  # e.g., "audible"

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def release_date_dt(self):
        if not self.release_date:
            return None
        try:
            return datetime.strptime(str(self.release_date), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            try: 
                 # Handle potential fallback format if scraper saved it weirdly
                 return datetime.strptime(str(self.release_date), "%m-%d-%Y").date()
            except:
                return None


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    person = db.Column(db.String(50), nullable=False, index=True)
    book_slug = db.Column(db.String(200), nullable=False, index=True)

    title = db.Column(db.String(300), nullable=False)
    author = db.Column(db.String(300), nullable=True)

    finished_date = db.Column(db.Date, nullable=True)
    rating = db.Column(db.Integer, nullable=True)  # 1–10
    review_text = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("person", "book_slug", name="uix_person_book"),
    )


class BookMetadata(db.Model):
    __tablename__ = "book_metadata"

    id = db.Column(db.Integer, primary_key=True)
    book_slug = db.Column(db.String(200), nullable=False, unique=True, index=True)

    title = db.Column(db.String(300), nullable=False)
    author = db.Column(db.String(300), nullable=True)
    cover_url = db.Column(db.String(500), nullable=True)
    summary = db.Column(db.Text, nullable=True)
    source = db.Column(db.String(100), nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ------------------------------------------------------------------------------
# Startup
# ------------------------------------------------------------------------------

import music
import music_ingest

music.init_music(
    app, db,
    lambda: dict(person_key=None, year=YEAR, books=[], site_visits=get_site_visits()),
)
music_ingest.register_cli(app, db)

@app.route("/robots.txt")
def robots_txt():
    # Apply crawler and account exclusions on the gallery and legacy domains.
    body = ("User-agent: meta-externalagent\nDisallow: /\n\n"
            "User-agent: PetalBot\nDisallow: /\n\n"
            "User-agent: *\n"
            "Disallow: /api/\nDisallow: /login\nDisallow: /signup\n"
            "Disallow: /account\nDisallow: /logout\nDisallow: /my-gallery\n"
            "Disallow: /fineart/api/\nDisallow: /fineart/login\nDisallow: /fineart/signup\n"
            "Disallow: /fineart/account\nDisallow: /fineart/logout\nDisallow: /fineart/my-gallery\n")
    response = app.response_class(body, mimetype="text/plain")
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response


import fineart

fineart.init_fineart(app)

import fineart_auth

fineart_auth.init_auth(app, db)

import photography
photography.init_photography(app)

import choir
choir.init_choir(app)

import films
films.init_films(app)

import galleryhost

galleryhost.init_gallery_host(app)

with app.app_context():
    db.create_all()


# ------------------------------------------------------------------------------
# Reading List (static for now)
# ------------------------------------------------------------------------------

# ------------------------------------------------------------------------------
# Reading List
# ------------------------------------------------------------------------------

def get_person_books_data(person_key):
    path = os.path.join(BASE_DIR, "data", "reading_lists.json")
    if not os.path.exists(path):
        return {"year": YEAR, "books": []}
    
    with open(path, "r") as f:
        full_data = json.load(f)
    
    return full_data.get(person_key, {"year": YEAR, "books": []})


def get_reading_list_books(person_key):
    # Returns list of books with slugs, for compatibility
    data = get_person_books_data(person_key)
    books = []
    for b in data["books"]:
        # Ensure slug exists
        if "slug" not in b:
            b["slug"] = slugify(b["title"])
        books.append(b)
    return books


# ------------------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------------------

@app.route("/")
def home():
    return redirect("/richard")


@app.route("/<person>")
def person_home(person):
    person_key, person_name = normalize_person(person)
    books = get_reading_list_books(person_key)

    return render_template(
        "person_home.html",
        person_key=person_key,
        person_name=person_name,
        year=YEAR,
        books=books,
        site_visits=get_site_visits(),
    )


@app.get("/<person>/reading-list")
def reading_list(person):
    person_key, person_name = normalize_person(person)
    data = get_person_books_data(person_key)
    
    # Ensure slugs
    books = []
    for b in data["books"]:
        if "slug" not in b:
            b["slug"] = slugify(b["title"])
        books.append(b)

    return render_template(
        "reading_list.html",
        person_key=person_key,
        person_name=person_name,
        year=data["year"],
        books=books,
        unlocked=is_unlocked(),
        uploads_disabled=uploads_disabled(),
        session_ready=bool(app.config.get("SECRET_KEY")),
        site_visits=get_site_visits(),
    )


# ------------------------------------------------------------------------------
# Unlock
# ------------------------------------------------------------------------------

@app.post("/<person>/unlock")
def unlock(person):
    if uploads_disabled():
        abort(403)

    key = request.form.get("upload_key", "")
    if key == UPLOAD_KEY:
        session["unlocked"] = True

    return redirect(request.referrer or f"/{person}")


@app.post("/unlock")
def unlock_global():
    if uploads_disabled():
        abort(403)

    key = request.form.get("upload_key", "")
    if key == UPLOAD_KEY:
        session["unlocked"] = True

    return redirect(request.referrer or "/wine")


# ------------------------------------------------------------------------------
# Wine
# ------------------------------------------------------------------------------

def _wine_ctx():
    return dict(person_key=None, year=YEAR, books=[], site_visits=get_site_visits())


@app.get("/wine")
def wine_list():
    wines = (
        WineReview.query
        .order_by(WineReview.tasted_date.desc().nullslast(), WineReview.created_at.desc())
        .all()
    )
    return render_template(
        "wine_list.html",
        wines=wines,
        unlocked=is_unlocked(),
        uploads_disabled=uploads_disabled(),
        session_ready=bool(app.config.get("SECRET_KEY")),
        **_wine_ctx(),
    )


@app.get("/wine/new")
@require_unlock()
def wine_new():
    return render_template("wine_edit.html", wine=None, is_new=True,
                           unlocked=True, uploads_disabled=uploads_disabled(),
                           session_ready=True, **_wine_ctx())


@app.post("/wine/new")
@require_unlock()
def wine_create():
    w = WineReview(
        name=request.form["name"].strip(),
        vintage=request.form.get("vintage") or None,
        region=request.form.get("region") or None,
        varietal=request.form.get("varietal") or None,
        notes=request.form.get("notes") or None,
    )
    rating = request.form.get("rating")
    if rating and rating.isdigit():
        w.rating = int(rating)
    if request.form.get("tasted_date"):
        w.tasted_date = date.fromisoformat(request.form["tasted_date"])
    db.session.add(w)
    db.session.commit()
    return redirect(f"/wine/{w.id}")


@app.get("/wine/<int:wine_id>")
def wine_view(wine_id):
    w = WineReview.query.get_or_404(wine_id)
    return render_template(
        "wine_view.html", wine=w,
        unlocked=is_unlocked(),
        uploads_disabled=uploads_disabled(),
        session_ready=bool(app.config.get("SECRET_KEY")),
        **_wine_ctx(),
    )


@app.get("/wine/<int:wine_id>/edit")
@require_unlock()
def wine_edit_get(wine_id):
    w = WineReview.query.get_or_404(wine_id)
    return render_template("wine_edit.html", wine=w, is_new=False,
                           unlocked=True, uploads_disabled=uploads_disabled(),
                           session_ready=True, **_wine_ctx())


@app.post("/wine/<int:wine_id>/edit")
@require_unlock()
def wine_save(wine_id):
    w = WineReview.query.get_or_404(wine_id)
    w.name = request.form["name"].strip()
    w.vintage = request.form.get("vintage") or None
    w.region = request.form.get("region") or None
    w.varietal = request.form.get("varietal") or None
    w.notes = request.form.get("notes") or None
    rating = request.form.get("rating")
    w.rating = int(rating) if rating and rating.isdigit() else None
    w.tasted_date = date.fromisoformat(request.form["tasted_date"]) if request.form.get("tasted_date") else None
    w.updated_at = datetime.utcnow()
    db.session.commit()
    return redirect(f"/wine/{w.id}")


@app.post("/wine/<int:wine_id>/delete")
@require_unlock()
def wine_delete(wine_id):
    w = WineReview.query.get_or_404(wine_id)
    db.session.delete(w)
    db.session.commit()
    return redirect("/wine")


# ------------------------------------------------------------------------------
# Audiobooks
# ------------------------------------------------------------------------------

@app.get("/<person>/audiobooks")
def audiobooks_list(person):
    person_key, person_name = normalize_person(person)
    books = get_reading_list_books(person_key)

    items = (
        AudiobookReview.query.filter_by(person=person_key)
        .order_by(AudiobookReview.listened_date.desc().nullslast())
        .all()
    )

    return render_template(
        "audiobooks_list.html",
        person_key=person_key,
        person_name=person_name,
        year=YEAR,
        books=books,
        audiobooks=items,
        unlocked=is_unlocked(),
        uploads_disabled=uploads_disabled(),
        session_ready=bool(app.config.get("SECRET_KEY")),
        site_visits=get_site_visits(),
    )


@app.get("/<person>/audiobooks/new")
@require_unlock()
def audiobook_new(person):
    person_key, person_name = normalize_person(person)
    books = get_reading_list_books(person_key)

    return render_template(
        "audiobook_edit.html",
        person_key=person_key,
        person_name=person_name,
        year=YEAR,
        books=books,
        audiobook=None,
        is_new=True,
        unlocked=True,
        uploads_disabled=uploads_disabled(),
        session_ready=True,
        site_visits=get_site_visits(),
    )


@app.post("/<person>/audiobooks/new")
@require_unlock()
def audiobook_create(person):
    person_key, _ = normalize_person(person)

    title = request.form["title"].strip()
    
    # We use AudiobookReview matching the existing schema
    ab = AudiobookReview(
        person=person_key,
        title=title,
        # slug is not in AudiobookReview
        author=request.form.get("author"),
        narrator=request.form.get("narrator"),
        audible_url=request.form.get("audible_url"),
        review_text=request.form.get("review_text"),
    )
    
    if ab.audible_url:
        ab.source = "audible"

    rating = request.form.get("rating")
    if rating and rating.isdigit():
        ab.rating = int(rating)

    if request.form.get("listened_date"):
        ab.listened_date = date.fromisoformat(
            request.form["listened_date"]
        )

    db.session.add(ab)
    db.session.commit()

    return redirect(f"/{person_key}/audiobooks/{ab.id}")


@app.get("/<person>/audiobooks/<int:audiobook_id>")
def audiobook_view(person, audiobook_id):
    person_key, person_name = normalize_person(person)
    books = get_reading_list_books(person_key)

    ab = AudiobookReview.query.filter_by(
        person=person_key, id=audiobook_id
    ).first_or_404()

    return render_template(
        "audiobook_view.html",
        person_key=person_key,
        person_name=person_name,
        year=YEAR,
        books=books,
        audiobook=ab,
        unlocked=is_unlocked(),
        uploads_disabled=uploads_disabled(),
        session_ready=bool(app.config.get("SECRET_KEY")),
        site_visits=get_site_visits(),
    )


@app.get("/<person>/audiobooks/<int:audiobook_id>/edit")
@require_unlock()
def audiobook_edit(person, audiobook_id):
    person_key, person_name = normalize_person(person)
    books = get_reading_list_books(person_key)

    ab = AudiobookReview.query.filter_by(
        person=person_key, id=audiobook_id
    ).first_or_404()

    return render_template(
        "audiobook_edit.html",
        person_key=person_key,
        person_name=person_name,
        year=YEAR,
        books=books,
        audiobook=ab,
        is_new=False,
        unlocked=True,
        uploads_disabled=uploads_disabled(),
        session_ready=True,
        site_visits=get_site_visits(),
    )


@app.post("/<person>/audiobooks/<int:audiobook_id>/edit")
@require_unlock()
def audiobook_save(person, audiobook_id):
    person_key, _ = normalize_person(person)

    ab = AudiobookReview.query.filter_by(
        person=person_key, id=audiobook_id
    ).first_or_404()

    ab.title = request.form["title"].strip()
    ab.author = request.form.get("author")
    ab.narrator = request.form.get("narrator")
    ab.review_text = request.form.get("review_text")
    ab.audible_url = request.form.get("audible_url")
    
    if ab.audible_url:
        ab.source = "audible"

    rating = request.form.get("rating")
    if rating and rating.isdigit():
        ab.rating = int(rating)

    if request.form.get("listened_date"):
        ab.listened_date = date.fromisoformat(
            request.form["listened_date"]
        )

    ab.updated_at = datetime.utcnow()
    db.session.commit()
    return redirect(f"/{person_key}/audiobooks/{ab.id}")


# ------------------------------------------------------------------------------
# Reviews (Reading List)
# ------------------------------------------------------------------------------

def get_book_by_slug(person_key, slug):
    books = get_reading_list_books(person_key)
    for b in books:
        if b["slug"] == slug:
            return b
    return None


@app.get("/<person>/review/<slug>")
def review_view(person, slug):
    person_key, person_name = normalize_person(person)
    book = get_book_by_slug(person_key, slug)
    if not book:
        abort(404)

    review = Review.query.filter_by(person=person_key, book_slug=slug).first()
    meta = BookMetadata.query.filter_by(book_slug=slug).first()

    return render_template(
        "review_view.html",
        person_key=person_key,
        person_name=person_name,
        book=book,
        review=review,
        meta=meta,
        unlocked=is_unlocked(),
        uploads_disabled=uploads_disabled(),
        session_ready=bool(app.config.get("SECRET_KEY")),
        site_visits=get_site_visits(),
    )


@app.get("/<person>/review/<slug>/edit")
@require_unlock()
def review_edit(person, slug):
    person_key, person_name = normalize_person(person)
    book = get_book_by_slug(person_key, slug)
    if not book:
        abort(404)

    review = Review.query.filter_by(person=person_key, book_slug=slug).first()

    return render_template(
        "review_edit.html",
        person_key=person_key,
        person_name=person_name,
        book=book,
        review=review,
        unlocked=True,
        uploads_disabled=uploads_disabled(),
        session_ready=True,
        site_visits=get_site_visits(),
    )


@app.post("/<person>/review/<slug>/edit")
@require_unlock()
def review_save(person, slug):
    person_key, _ = normalize_person(person)
    book = get_book_by_slug(person_key, slug)
    if not book:
        abort(404)

    review = Review.query.filter_by(person=person_key, book_slug=slug).first()
    if not review:
        review = Review(
            person=person_key,
            book_slug=slug,
            title=book["title"],
            # author could be passed in if reading list had it, but simple dict doesn't have it
        )
        db.session.add(review)

    review.review_text = request.form.get("review_text")
    
    rating = request.form.get("rating")
    if rating and rating.isdigit():
        review.rating = int(rating)
    else:
        review.rating = None

    if request.form.get("finished_date"):
        try:
            review.finished_date = date.fromisoformat(request.form["finished_date"])
        except ValueError:
            pass
    
    review.updated_at = datetime.utcnow()
    db.session.commit()

    return redirect(f"/{person_key}/review/{slug}")


# ------------------------------------------------------------------------------
# API
# ------------------------------------------------------------------------------

@app.get("/api/fetch-metadata")
@require_unlock()
def fetch_metadata():
    url = request.args.get("url")
    if not url:
        return {"error": "Missing URL"}, 400

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
    except Exception as e:
        return {"error": str(e)}, 500

    soup = BeautifulSoup(resp.content, "html.parser")
    data = {}

    # Title
    # <h1 ...>Title</h1>
    h1 = soup.find("h1")
    if h1:
        data["title"] = h1.get_text(strip=True)
        # Optional: remove " Audiobook" suffix if you like, or keep it
        # data["title"] = re.sub(r" Audiobook$", "", data["title"], flags=re.IGNORECASE)

    # Helper to find text by label
    def get_text_by_label(label_text):
        label = soup.find(string=re.compile(label_text))
        if label:
            # Case 1: The value is in the same text element or parent element (e.g. "By: Author Name")
            # label.parent is usually the tag containing the text
            parent = label.parent
            if parent:
                full_text = parent.get_text(" ", strip=True)
                # "By: Matt Dinniman"
                # Check if this text actually contains the label + value
                if ":" in full_text:
                    # check if the part before colon roughly matches label
                    params = full_text.split(":", 1)
                    if len(params) == 2:
                        return params[1].strip()
            
            # Case 2: Value is in a sibling or defined container
            container = label.find_parent(["li", "div", "tr"])
            if container:
                full_text = container.get_text(" ", strip=True)
                if ":" in full_text:
                    _, val = full_text.split(":", 1)
                    return val.strip()
                return full_text
            
            return label.find_next(string=True).strip()
        return None

    # Helper to get links helper
    def get_links_after_label(label_pattern):
        # Find element containing the label (e.g., "By:", "Narrated by:")
        # Then find following <a> tags within a reasonable container
        label = soup.find(string=re.compile(label_pattern))
        if label:
            # Go up to a container (li or div)
            container = label.find_parent(["li", "div"], class_=lambda x: x != "bc-modal-header" if x else True) 
            if container:
                links = container.find_all("a")
                if links:
                    return ", ".join(l.get_text(strip=True) for l in links)
        return None

    # Author
    # Often in <li class="authorLabel">...</li>
    author_li = soup.find("li", class_="authorLabel")
    if author_li:
        data["author"] = ", ".join(t.get_text(strip=True) for t in author_li.find_all("a"))
    else:
        # Fallback: look for "By:" or "Author:"
        # Start with links
        val = get_links_after_label(r"By:|Author:")
        if val:
            data["author"] = val
        else:
            # Try text
            data["author"] = get_text_by_label(r"By:|Author:")

    # Narrator
    # Often in <li class="narratorLabel">...</li>
    narrator_li = soup.find("li", class_="narratorLabel")
    if narrator_li:
        data["narrator"] = ", ".join(t.get_text(strip=True) for t in narrator_li.find_all("a"))
    else:
        val = get_links_after_label(r"Narrated by:")
        if val:
            data["narrator"] = val
        else:
             data["narrator"] = get_text_by_label(r"Narrated by:")

    # Release Date
    # <li class="releaseDateLabel">...</li>
    release_li = soup.find("li", class_="releaseDateLabel")
    if release_li:
        text = release_li.get_text(strip=True)
        if ":" in text:
            date_str = text.split(":", 1)[1].strip()
            try:
                # Try parsing standard US format MM-DD-YY
                dt = datetime.strptime(date_str, "%m-%d-%y")
                data["release_date"] = dt.strftime("%Y-%m-%d")
            except ValueError:
                pass
    else:
        # Fallback
        label = soup.find(string=re.compile(r"Release date:"))
        if label:
            # Often "Release date: 05-18-21"
            full_text = label.find_parent(["li", "div"]).get_text(strip=True) if label.find_parent(["li", "div"]) else label
            # Extract date
            # simple regex for date pattern
            match = re.search(r"(\d{2}-\d{2}-\d{2,4})", full_text)
            if match:
                date_str = match.group(1)
                try:
                    # Fix 2-digit year if needed (though %y does that)
                    dt = datetime.strptime(date_str, "%m-%d-%y" if len(date_str.split("-")[2])==2 else "%m-%d-%Y")
                    data["release_date"] = dt.strftime("%Y-%m-%d")
                except ValueError:
                    pass

    return data


# ------------------------------------------------------------------------------
# Static uploads (art)
# ------------------------------------------------------------------------------

@app.route("/uploads/<path:filename>")
def uploads(filename):
    return send_from_directory(UPLOAD_ROOT, filename)


# ------------------------------------------------------------------------------
# Run
# ------------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
