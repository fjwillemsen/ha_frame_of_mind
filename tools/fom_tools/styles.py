"""Art styles of catalogue works, and `fom tag-styles`, which sets them.

A style is a movement of Western painting. The museums rarely record one, so the styles are a judgement,
kept here per artist, with exceptions per work, so that a new work by a known artist is tagged the same way.
East Asian works and folk art have no style: a work without one is always allowed, whatever the switches.
See docs/catalog.md for what each style covers.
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
    "neoclassicism",
    "romanticism",
    "realism",
    "impressionism",
    "post_impressionism",
    "modern",
    "abstract",
)

RENAISSANCE = ("renaissance",)
BAROQUE = ("baroque",)
ROCOCO = ("rococo",)
NEOCLASSICISM = ("neoclassicism",)
ROMANTICISM = ("romanticism",)
REALISM = ("realism",)
IMPRESSIONISM = ("impressionism",)
POST_IMPRESSIONISM = ("post_impressionism",)
MODERN = ("modern",)
NONE: tuple[str, ...] = ()  # folk art and works outside the Western movements

# Artist name as the catalogue writes it (without "Attributed to", "Circle of", "Follower of", "after",
# "and Workshop") -> styles. The Hudson River School and Luminism count as Romanticism, the Barbizon School,
# Tonalism and American realism as Realism, Symbolism and the Nabis as Post-Impressionism, and academic
# painting of classical subjects as Neoclassicism.
ARTIST_STYLES: dict[str, tuple[str, ...]] = {
    "A.A. Lamb": NONE,  # a self-taught painter
    "Abraham de Verwer": BAROQUE,
    "Achille-Etna Michallon": NEOCLASSICISM,
    "Adelsteen Normann": ROMANTICISM,
    "Adolphe Appian": REALISM,
    "Adolphe Monticelli": ROMANTICISM,
    "Aelbert Cuyp": BAROQUE,
    "Aert van der Neer": BAROQUE,
    "Albert Bierstadt": ROMANTICISM,
    "Alexander H. Wyant": ROMANTICISM,
    "Alexander Helwig Wyant": ROMANTICISM,
    "Alexander Joseph Daiwaille": ROMANTICISM,
    "Alexandre Calame": ROMANTICISM,
    "Alexandre Pau de St. Martin": NEOCLASSICISM,
    "Alexandre-Gabriel Decamps": ROMANTICISM,
    "Alfred Sisley": IMPRESSIONISM,
    "Alfred Thompson Bricher": ROMANTICISM,
    "Alvan Fisher": ROMANTICISM,
    "American 19th Century": NONE,  # folk art
    "Annibale Carracci": BAROQUE,
    "Antoine Chintreuil": REALISM,
    "Anton Mauve": REALISM,
    "Armand Guillaumin": IMPRESSIONISM,
    "Arthur B. Davies": POST_IMPRESSIONISM,
    "Asher B. Durand": ROMANTICISM,
    "Auguste Renoir": IMPRESSIONISM,
    "Augustin Satra": REALISM,
    "Baron Charles de Steuben": ROMANTICISM,
    "Bartolomé Esteban Murillo": BAROQUE,
    "Benjamin Franklin Reinhart": REALISM,
    "Bernardo Bellotto": ROCOCO,
    "Bernardo Strozzi": BAROQUE,
    "Berthe Morisot": IMPRESSIONISM,
    "Camille Flers": REALISM,
    "Camille Pissarro": IMPRESSIONISM,
    "Canaletto": ROCOCO,
    "Carl Gaertner": MODERN,
    "Charles François Daubigny": REALISM,
    "Charles S. Humphreys": REALISM,
    "Charles-François Daubigny": REALISM,
    "Charles-Émile Jacque": REALISM,
    "Christopher Pearse Cranch": ROMANTICISM,
    "Claude Lorrain": BAROQUE,
    "Claude Monet": IMPRESSIONISM,
    "Claude-Joseph Vernet": ROCOCO,
    "Constant Troyon": REALISM,
    "Célestin François Nanteuil": ROMANTICISM,
    "David Teniers": BAROQUE,
    "Duccio di Buoninsegna": RENAISSANCE,  # late Gothic: "Renaissance and earlier"
    "Edgar Degas": IMPRESSIONISM,
    "Edouard Manet": IMPRESSIONISM,
    "Edward B. Butler": IMPRESSIONISM,
    "Edward Bruce": MODERN,
    "Edward H. Potthast": IMPRESSIONISM,
    "Edward Hicks": NONE,  # folk art
    "Edward Mitchell Bannister": REALISM,
    "Edward W. Nichols": ROMANTICISM,
    "Elihu Vedder": ROMANTICISM,
    "Elizabeth Gilbert Jerome": NONE,  # a self-taught painter
    "Emanuel Leutze": ROMANTICISM,
    "Emilie Preyer": REALISM,
    "Eric Ravilious": MODERN,
    "Eugène Boudin": IMPRESSIONISM,
    "Eugène Delacroix": ROMANTICISM,
    "Eugène Isabey": ROMANTICISM,
    "Fede Galizia": BAROQUE,
    "Filippino Lippi": RENAISSANCE,
    "Fitz Henry Lane": ROMANTICISM,
    "Fra Filippo Lippi": RENAISSANCE,
    "Francesco Guardi": ROCOCO,
    "Francis Alexander": REALISM,
    "Francisco de Zurbarán": BAROQUE,
    "Frank K. M. Rehn": REALISM,
    "François Bonvin": REALISM,
    "François Boucher": ROCOCO,
    "François-Auguste Ravier": ROMANTICISM,
    "Frederic Edwin Church": ROMANTICISM,
    "Frederik Sødring": ROMANTICISM,
    "French 18th Century": ROCOCO,
    "French 19th Century": REALISM,
    "Frédéric Bazille": IMPRESSIONISM,
    "Félix Vallotton": POST_IMPRESSIONISM,
    "Georg Emil Libert": ROMANTICISM,
    "George A. Hayes": NONE,  # a self-taught painter
    "George Bellows": REALISM,
    "George Hendrik Breitner": IMPRESSIONISM,
    "George Inness": ROMANTICISM,
    "George de Forest Brush": REALISM,
    "Georges Michel": ROMANTICISM,
    "Georges Seurat": POST_IMPRESSIONISM,
    "Georges de La Tour": BAROQUE,
    "Gerard van Honthorst": BAROQUE,
    "Gerrit van Honthorst": BAROQUE,
    "Gheorghe Petrașcu": POST_IMPRESSIONISM,
    "Gian Antonio Guardi and Francesco Guardi": ROCOCO,
    "Gillis van Coninxloo": RENAISSANCE,
    "Giovanni Battista Piazzetta": ROCOCO,
    "Giovanni Benedetto Castiglione": BAROQUE,
    "Giovanni Girolamo Savoldo": RENAISSANCE,
    "Giovanni Segantini": POST_IMPRESSIONISM,
    "Giovanni di Paolo": RENAISSANCE,
    "Gustave Caillebotte": IMPRESSIONISM,
    "Gustave Courbet": REALISM,
    "Hendrick Avercamp": BAROQUE,
    "Hendrick Cornelisz Vroom": BAROQUE,
    "Hendrik Dirk Kruseman van Elten": ROMANTICISM,
    "Henri Fantin-Latour": REALISM,
    "Henry Golden Dearth": REALISM,
    "Henry Keller": MODERN,
    "Henry Lee McFee": MODERN,
    "Henry Ossawa Tanner": REALISM,
    "Henry Ward Ranger": REALISM,
    "Herri met de Bles": RENAISSANCE,
    "Homer Dodge Martin": ROMANTICISM,
    "Horace Vernet": ROMANTICISM,
    "Hubert Robert": ROCOCO,
    "Hugh Huntington Howard": REALISM,
    "J. C. Arter": REALISM,
    "J. E. H. MacDonald": MODERN,
    "J. M. W. Turner": ROMANTICISM,
    "Jacob Maris": REALISM,
    "Jacob van Hulsdonck": BAROQUE,
    "Jacob van Ruisdael": BAROQUE,
    "Jacopo Bassano": RENAISSANCE,
    "Jacopo Tintoretto": RENAISSANCE,
    "Jacques-Louis David": NEOCLASSICISM,
    "James Hamilton": ROMANTICISM,
    "James M. Hart": ROMANTICISM,
    "James McNeill Whistler": REALISM,
    "Jan Both": BAROQUE,
    "Jan Brueghel the Elder": BAROQUE,
    "Jan Griffier": BAROQUE,
    "Jan van Goyen": BAROQUE,
    "Jan van Kessel the Elder": BAROQUE,
    "Jasper F. Cropsey": ROMANTICISM,
    "Jasper Francis Cropsey": ROMANTICISM,
    "Jean Achille Benouville": NEOCLASSICISM,
    "Jean Baptiste Camille Corot": ("romanticism", "realism"),
    "Jean Bernard Restout": ROCOCO,
    "Jean François de Troy": ROCOCO,
    "Jean Lecomte du Nouÿ": REALISM,
    "Jean-Baptiste-Camille Corot": ("romanticism", "realism"),
    "Jean-Charles Cazin": REALISM,
    "Jean-Charles-Joseph Rémond": NEOCLASSICISM,
    "Jean-Léon Gérôme": REALISM,
    "Jean-Victor Bertin": NEOCLASSICISM,
    "Johan Barthold Jongkind": IMPRESSIONISM,
    "Johan Christian Clausen Dahl": ROMANTICISM,
    "Johann Georg Platzer": ROCOCO,
    "Johann Heinrich Schönfeld": BAROQUE,
    "Johann Zoffany": ROCOCO,
    "John Brett": REALISM,
    "John Constable": ROMANTICISM,
    "John Ferneley": ROMANTICISM,
    "John Frederick Kensett": ROMANTICISM,
    "John Frederick Peto": REALISM,
    "John Henry Twachtman": IMPRESSIONISM,
    "John James Audubon": REALISM,
    "John Linnell": ROMANTICISM,
    "John Singer Sargent": IMPRESSIONISM,
    "John Trumbull": NEOCLASSICISM,
    "John William Casilear": ROMANTICISM,
    "Joseph Mallord William Turner": ROMANTICISM,
    "Joseph Wright of Derby": ROMANTICISM,
    "Juan Correa": BAROQUE,
    "Juan van der Hamen y Léon": BAROQUE,
    "Jules Dupré": REALISM,
    "Julian Alden Weir": IMPRESSIONISM,
    "Julian Fałat": IMPRESSIONISM,
    "Julian Onderdonk": IMPRESSIONISM,
    "Julie H. Beers": ROMANTICISM,
    "Katsushika Hokusai": NONE,
    "Kenyon Cox": NEOCLASSICISM,
    "Károly Markó": ROMANTICISM,
    "Laurent de La Hyre": BAROQUE,
    "Lawrence Alma-Tadema": NEOCLASSICISM,
    "Le Nain": BAROQUE,
    "Le Nain family": BAROQUE,
    "Leo von Klenze": NEOCLASSICISM,
    "Louis Hayet": POST_IMPRESSIONISM,
    "Louis Vallée": BAROQUE,
    "Louise-Joséphine Sarazin de Belmont": NEOCLASSICISM,
    "Lucas Cranach the Elder": RENAISSANCE,
    "Marco Ricci": ROCOCO,
    "Martin Johnson Heade": ROMANTICISM,
    "Master of the Saint Bartholomew Altar": RENAISSANCE,
    "Maurice Prendergast": POST_IMPRESSIONISM,
    "Max Beckmann": MODERN,
    "Meindert Hobbema": BAROQUE,
    "Narcisse Diaz de la Peña": ("romanticism", "realism"),
    "Nicolae Grigorescu": ("realism", "impressionism"),
    "Nicolaes Berchem": BAROQUE,
    "Nicolas Poussin": BAROQUE,
    "Nikolai Alexandrovich Klodt": REALISM,
    "Odilon Redon": POST_IMPRESSIONISM,
    "Olga Wisinger-Florian": IMPRESSIONISM,
    "Orazio Gentileschi": BAROQUE,
    "Otto H. Bacher": REALISM,
    "Paul Cezanne": POST_IMPRESSIONISM,
    "Paul Cézanne": POST_IMPRESSIONISM,
    "Paul Désiré Trouillebert": REALISM,
    "Paul Gauguin": POST_IMPRESSIONISM,
    "Paul Guigou": REALISM,
    "Paul Huet": ROMANTICISM,
    "Paul Nash": MODERN,
    "Peter Wtewael": BAROQUE,
    "Philippe Rousseau": REALISM,
    "Philips Wouwerman": BAROQUE,
    "Pierre Henri de Valenciennes": NEOCLASSICISM,
    "Pierre Puvis de Chavannes": POST_IMPRESSIONISM,
    "Pierre-Auguste Renoir": IMPRESSIONISM,
    "Pieter Bruegel the Elder": RENAISSANCE,
    "Pieter Claesz": BAROQUE,
    "Pieter Jansz Saenredam": BAROQUE,
    "Pieter Molijn": BAROQUE,
    "Rafel Govertsz. Camphuysen": BAROQUE,
    "Ralph A. Blakelock": ROMANTICISM,
    "Rembrandt van Rijn": BAROQUE,
    "René Ménard": POST_IMPRESSIONISM,
    "Robert Loftin Newman": ROMANTICISM,
    "Robert S. Duncanson": ROMANTICISM,
    "Robert Salmon": ROMANTICISM,
    "Roelandt Savery": BAROQUE,
    "Rosa Bonheur": REALISM,
    "Salomon van Ruysdael": BAROQUE,
    "Sanford Robinson Gifford": ROMANTICISM,
    "Simon de Vlieger": BAROQUE,
    "Stanislas Lépine": IMPRESSIONISM,
    "Stefan Popowski": REALISM,
    "Theodor Philipsen": IMPRESSIONISM,
    "Thomas Cole": ROMANTICISM,
    "Thomas Doughty": ROMANTICISM,
    "Thomas Eakins": REALISM,
    "Thomas Moran": ROMANTICISM,
    "Théodore Rousseau": REALISM,
    "Titian": RENAISSANCE,
    "Unknown or Possibly American 19th Century": REALISM,
    "Utagawa Hiroshige": NONE,
    "Venetian 16th Century": RENAISSANCE,
    "Victor de Grailly": ROMANTICISM,
    "Viggo Johansen": REALISM,
    "Vincent van Gogh": POST_IMPRESSIONISM,
    "Walter MacEwen": REALISM,
    "Willem van de Velde II": BAROQUE,
    "Willem van de Velde the Younger": BAROQUE,
    "William Bradford": ROMANTICISM,
    "William L. Picknell": REALISM,
    "William Linton": ROMANTICISM,
    "William Mason Brown": REALISM,
    "William Merritt Chase": IMPRESSIONISM,
    "William Michael Harnett": REALISM,
    "William Stanley Haseltine": ROMANTICISM,
    "William Trost Richards": REALISM,
    "Winslow Homer": REALISM,
    "Worthington Whittredge": ROMANTICISM,
    "Édouard Manet": IMPRESSIONISM,
    "Édouard Vuillard": POST_IMPRESSIONISM,
    "Émile van Marcke": REALISM,
}

# Works that differ from their artist's usual style, or whose artist is unknown, by id.
WORK_STYLES: dict[str, tuple[str, ...]] = {
    "france-banks-of-the-seine": REALISM,
    "france-greek-pirates-attacking-a-turkish-vessel": ROMANTICISM,
    "italy-venus-discovering-the-dead-adonis": BAROQUE,
    "sargent-gassed": REALISM,  # a war painting, not his plein-air manner
}

# "Circle of X", "Attributed to X", "Follower of X", "after X" and "X and Workshop" are styled like X.
_PREFIX = re.compile(r"^(attributed to|circle of|follower of|after|workshop of|studio of)\s+", re.IGNORECASE)
_SUFFIX = re.compile(r"\s+and (workshop|studio)$", re.IGNORECASE)


def artist_key(name: str) -> str:
    """The artist name without an attribution before or a workshop after it."""
    return _SUFFIX.sub("", _PREFIX.sub("", name.strip()))


def styles_for(artwork: catalog.Artwork) -> tuple[str, ...] | None:
    """The styles for a work, empty for none, or None when neither the work nor its artist is known."""
    if artwork.id in WORK_STYLES:
        return WORK_STYLES[artwork.id]
    if (artwork.data.get("tags") or {}).get("region") == "east_asia":
        return NONE  # outside the Western movements
    return ARTIST_STYLES.get(artist_key(artwork.data["artist"]["name"]))


def tag(artworks: Iterable[catalog.Artwork], *, force: bool = False) -> tuple[list[catalog.Artwork], list[str]]:
    """Set ``tags.styles`` on works that have none yet (on every work with ``force``).

    Returns the works changed and the ids of works whose artist is not in the table.
    """
    changed: list[catalog.Artwork] = []
    unknown: list[str] = []
    for artwork in artworks:
        tags = artwork.data.setdefault("tags", {})
        if tags.get("styles") and not force:
            continue
        found = styles_for(artwork)
        if found is None:
            unknown.append(artwork.id)
            continue
        if list(found) != (tags.get("styles") or []):
            artwork.data["tags"] = with_styles(tags, list(found))
            changed.append(artwork)
    return changed, unknown


def with_styles(tags: dict, styles: list[str]) -> dict:
    """The tags with ``styles`` right after ``medium`` (or at the end), so files keep one order."""
    out: dict = {}
    for key, value in tags.items():
        if key != "styles":
            out[key] = value
        if key == "medium":
            out["styles"] = styles
    out.setdefault("styles", styles)
    return out
