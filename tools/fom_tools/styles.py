"""Art styles of catalogue works: who painted in which style, and `fom tag-styles`.

The style of a work is a judgement, not a field the museums record reliably (the Art Institute of Chicago has
``style_title`` for many works, the Met and the Cleveland Museum have no movement field at all), so the tags are
curated. This table records the judgement per artist, with a few per-work exceptions, so that a new work by a
known artist is tagged the same way. See docs/catalog.md for what each style means.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from . import catalog

# Same order and names as STYLES in custom_components/frame_of_mind/selection.py; a test keeps them equal.
STYLES = (
    "renaissance",
    "baroque",
    "rococo",
    "romanticism",
    "realism",
    "impressionism",
    "post_impressionism",
    "art_nouveau",
    "modern",
    "abstract",
    "japanese_prints",
    "american",
    "folk",
)

BARBIZON = ("romanticism", "realism")
HUDSON = ("american", "romanticism")  # Hudson River School and Luminism
AMERICAN_REALISM = ("american", "realism")

# Artist name as the catalogue writes it (without "Attributed to", "Circle of", "Follower of", "after") -> styles.
ARTIST_STYLES: dict[str, tuple[str, ...]] = {
    "A.A. Lamb": AMERICAN_REALISM,
    "Abraham de Verwer": ("baroque",),
    "Achille-Etna Michallon": ("romanticism",),
    "Aelbert Cuyp": ("baroque",),
    "Aert van der Neer": ("baroque",),
    "Albert Bierstadt": HUDSON,
    "Alexander Helwig Wyant": HUDSON,
    "Alexandre Calame": ("romanticism",),
    "Alfred Sisley": ("impressionism",),
    "Alfred Thompson Bricher": HUDSON,
    "American 19th Century": ("american", "folk"),
    "Annibale Carracci": ("baroque",),
    "Anton Mauve": ("realism",),
    "Auguste Renoir": ("impressionism",),
    "Benjamin Franklin Reinhart": AMERICAN_REALISM,
    "Bernardo Bellotto": ("rococo",),
    "Bernardo Bellotto and Workshop": ("rococo",),
    "Berthe Morisot": ("impressionism",),
    "Camille Pissarro": ("impressionism",),
    "Canaletto": ("rococo",),
    "Charles S. Humphreys": AMERICAN_REALISM,
    "Charles-François Daubigny": BARBIZON,
    "Christopher Pearse Cranch": HUDSON,
    "Claude Monet": ("impressionism",),
    "Claude-Joseph Vernet": ("rococo",),
    "Constant Troyon": BARBIZON,
    "Duccio di Buoninsegna": ("renaissance",),
    "Edgar Degas": ("impressionism",),
    "Edouard Manet": ("impressionism",),
    "Edward Mitchell Bannister": AMERICAN_REALISM,
    "Edward W. Nichols": ("american",),
    "Elizabeth Gilbert Jerome": ("american", "folk"),
    "Emanuel Leutze": HUDSON,
    "Eric Ravilious": ("modern",),
    "Eugène Boudin": ("impressionism",),
    "Eugène Delacroix": ("romanticism",),
    "Eugène Isabey": ("romanticism",),
    "Fede Galizia": ("baroque",),
    "Filippino Lippi": ("renaissance",),
    "Fitz Henry Lane": HUDSON,
    "Fra Filippo Lippi": ("renaissance",),
    "Francesco Guardi": ("rococo",),
    "Francis Alexander": AMERICAN_REALISM,
    "Frederic Edwin Church": HUDSON,
    "Frederik Sødring": ("romanticism",),
    "French 18th Century": ("rococo",),
    "French 19th Century": ("realism",),
    "Frédéric Bazille": ("impressionism",),
    "Georg Emil Libert": ("romanticism",),
    "George A. Hayes": AMERICAN_REALISM,
    "George Inness": HUDSON,
    "George de Forest Brush": AMERICAN_REALISM,
    "Georges Seurat": ("post_impressionism",),
    "Georges de La Tour": ("baroque",),
    "Gerard van Honthorst": ("baroque",),
    "Gerrit van Honthorst": ("baroque",),
    "Gian Antonio Guardi and Francesco Guardi": ("rococo",),
    "Giovanni Segantini": ("post_impressionism",),
    "Giovanni di Paolo": ("renaissance",),
    "Gustave Caillebotte": ("impressionism",),
    "Gustave Courbet": ("realism",),
    "Hendrick Avercamp": ("baroque",),
    "Hendrick Cornelisz Vroom": ("baroque",),
    "Henri Fantin-Latour": ("realism",),
    "Henry Ossawa Tanner": AMERICAN_REALISM,
    "Horace Vernet": ("romanticism",),
    "Hubert Robert": ("rococo",),
    "J. M. W. Turner": ("romanticism",),
    "Jacob Maris": ("realism",),
    "Jacob van Ruisdael": ("baroque",),
    "Jacopo Bassano": ("renaissance",),
    "James Hamilton": HUDSON,
    "James McNeill Whistler": AMERICAN_REALISM,
    "Jan Both": ("baroque",),
    "Jan Brueghel the Elder": ("baroque",),
    "Jan van Kessel the Elder": ("baroque",),
    "Jasper Francis Cropsey": HUDSON,
    "Jean-Baptiste-Camille Corot": BARBIZON,
    "Jean-Charles-Joseph Rémond": ("romanticism",),
    "Jean-Léon Gérôme": ("realism",),
    "Jean-Victor Bertin": ("romanticism",),
    "Johan Barthold Jongkind": ("impressionism", "realism"),
    "John Brett": ("realism",),
    "John Constable": ("romanticism",),
    "John Ferneley": ("realism",),
    "John Frederick Kensett": HUDSON,
    "John Frederick Peto": AMERICAN_REALISM,
    "John Singer Sargent": ("american", "impressionism"),
    "John Trumbull": ("american",),
    "John William Casilear": HUDSON,
    "Joseph Mallord William Turner": ("romanticism",),
    "Joseph Wright of Derby": ("romanticism",),
    "Juan Correa": ("baroque",),
    "Katsushika Hokusai": ("japanese_prints",),
    "Leo von Klenze": ("romanticism",),
    "Louis Vallée": ("baroque",),
    "Louise-Joséphine Sarazin de Belmont": ("romanticism",),
    "Martin Johnson Heade": HUDSON,
    "Master of the Saint Bartholomew Altar": ("renaissance",),
    "Narcisse Diaz de la Peña": BARBIZON,
    "Odilon Redon": ("modern",),
    "Olga Wisinger-Florian": ("impressionism",),
    "Paul Cezanne": ("post_impressionism",),
    "Paul Cézanne": ("post_impressionism",),
    "Paul Gauguin": ("post_impressionism",),
    "Paul Guigou": ("realism", "impressionism"),
    "Paul Huet": ("romanticism",),
    "Paul Nash": ("modern",),
    "Philips Wouwerman": ("baroque",),
    "Pieter Bruegel the Elder": ("renaissance",),
    "Pieter Claesz": ("baroque",),
    "Pieter Jansz Saenredam": ("baroque",),
    "Pieter Molijn": ("baroque",),
    "Rembrandt van Rijn": ("baroque",),
    "Robert Salmon": HUDSON,
    "Roelandt Savery": ("baroque",),
    "Sanford Robinson Gifford": HUDSON,
    "Simon de Vlieger": ("baroque",),
    "Stanislas Lépine": ("realism",),
    "Stefan Popowski": ("modern",),
    "Theodor Philipsen": ("impressionism",),
    "Thomas Cole": HUDSON,
    "Thomas Eakins": AMERICAN_REALISM,
    "Thomas Moran": HUDSON,
    "Théodore Rousseau": BARBIZON,
    "Unknown or Possibly American 19th Century": ("american",),
    "Utagawa Hiroshige": ("japanese_prints",),
    "Venetian 16th Century": ("renaissance",),
    "Viggo Johansen": ("realism",),
    "Vincent van Gogh": ("post_impressionism",),
    "Willem van de Velde II": ("baroque",),
    "Willem van de Velde the Younger and Studio": ("baroque",),
    "William Merritt Chase": ("american", "impressionism"),
    "William Stanley Haseltine": HUDSON,
    "William Trost Richards": AMERICAN_REALISM,
    "Winslow Homer": AMERICAN_REALISM,
    "Worthington Whittredge": HUDSON,
    "Marco Ricci": ("baroque",),
    "Julian Fałat": ("impressionism",),
    "Nicolae Grigorescu": ("impressionism", "realism"),
    "Meindert Hobbema": ("baroque",),
    "Nikolai Alexandrovich Klodt": ("realism",),
    "J. E. H. MacDonald": ("modern",),
    "Adelsteen Normann": ("romanticism",),
    "Julian Onderdonk": ("american", "impressionism"),
    "Gheorghe Petrașcu": ("impressionism",),
}

# Works that differ from their artist's usual style, by id.
WORK_STYLES: dict[str, tuple[str, ...]] = {
    "american-imaginary-regatta-of-america-s-cup": ("american", "folk"),
    "american-new-england-farm-in-winter": ("american", "folk"),
}

# "Circle of X", "Attributed to X", "Follower of X", "after X" and "and Workshop" are styled like X.
_PREFIX = re.compile(r"^(attributed to|circle of|follower of|after|workshop of|studio of)\s+", re.IGNORECASE)


def artist_key(name: str) -> str:
    """The artist name without an attribution prefix."""
    return _PREFIX.sub("", name.strip())


def styles_for(work_id: str, artist_name: str) -> tuple[str, ...] | None:
    """The styles for a work, or None when neither the work nor its artist is in the table."""
    if work_id in WORK_STYLES:
        return WORK_STYLES[work_id]
    return ARTIST_STYLES.get(artist_key(artist_name))


def tag(artworks: Iterable[catalog.Artwork], *, force: bool = False) -> tuple[list[catalog.Artwork], list[str]]:
    """Set ``tags.styles`` on works that have none (all of them with ``force``).

    Returns the works changed and the ids of works that could not be tagged because their artist is unknown.
    """
    changed: list[catalog.Artwork] = []
    unknown: list[str] = []
    for artwork in artworks:
        tags = artwork.data.setdefault("tags", {})
        if tags.get("styles") and not force:
            continue
        found = styles_for(artwork.id, artwork.data["artist"]["name"])
        if found is None:
            unknown.append(artwork.id)
            continue
        if list(found) != tags.get("styles"):
            artwork.data["tags"] = _with_styles(tags, list(found))
            changed.append(artwork)
    return changed, unknown


def _with_styles(tags: dict, styles: list[str]) -> dict:
    """The tags with ``styles`` placed right after ``subjects``, so files keep one order."""
    out: dict = {}
    for key, value in tags.items():
        if key != "styles":
            out[key] = value
        if key == "subjects":
            out["styles"] = styles
    out.setdefault("styles", styles)
    return out
