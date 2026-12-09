"""Richard's classic cinema collection at thegreatgallery.art/films."""
import json
from functools import lru_cache
from pathlib import Path

from flask import Blueprint, render_template

bp = Blueprint("films", __name__)

ERAS = [
    {"id": "1955-1965", "years": "1955–1965", "name": "Civilization, conscience & history"},
    {"id": "1966-1975", "years": "1966–1975", "name": "Revolution, power & disillusionment"},
    {"id": "1976-1985", "years": "1976–1985", "name": "Identity, technology & the individual"},
]


@lru_cache(maxsize=1)
def load_films():
    return json.loads((Path(__file__).parent / "data/films/films.json").read_text(encoding="utf-8"))


def init_films(app):
    app.register_blueprint(bp)


@bp.route("/films", strict_slashes=False)
def index():
    films = load_films()
    by_id = {f["id"]: f for f in films}
    return render_template(
        "films/index.html", films=films, eras=ERAS,
        years=sorted({f["year"] for f in films}),
        categories=sorted({f["category"] for f in films}),
        featured=[by_id[key] for key in ("vertigo-1958", "2001-a-space-odyssey-1968", "amadeus-1984")],
    )
