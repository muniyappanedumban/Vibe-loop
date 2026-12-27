"""The shop's starting lists: kinds of stores, kinds of products, and what each kind is asked (owner's yes 16 Dec 2026, "We ask only what your kind of shop needs").

Starting values only. start(db) adds the kinds that aren't there yet; names, questions, papers and GST are then the admin's (desk "kinds"). GST is never filled in here: the
accountant says it. A question: {name, kind: text|number|date|choice, options?, unit?, must?}. `must` is asked again before the product can be sent; nothing is made up."""
from sqlalchemy.orm import Session
from . import models_shop as S

def q(name: str, kind: str = "text", must: bool = False, unit: str = "", options: tuple = ()) -> dict:
    return {"name": name, "kind": kind, **({"must": True} if must else {}), **({"unit": unit} if unit else {}), **({"options": list(options)} if options else {})}

VEG = q("Vegetarian?", "choice", True, options=("Vegetarian", "Not vegetarian", "Egg")); BEST = q("Best before", must=True); ALLERGY = q("Allergy", must=True); MADE = q("Made of"); WARRANTY = q("Warranty")
FOOD = [VEG, BEST, ALLERGY, MADE]; CLOTH = [q("Colour"), q("Cloth"), q("Washing")]; FSSAI = ["FSSAI"]
# id: (name, icon, questions, papers). A dot puts it under another kind.
KINDS: dict[str, tuple[str, str, list, list]] = {
    "food": ("Home food", "flame", FOOD, FSSAI), "food.snacks": ("Snacks and sweets", "flame", FOOD, FSSAI), "food.batter": ("Batter and powders", "flame", FOOD, FSSAI), "food.pickles": ("Pickles", "flame", FOOD, FSSAI),
    "meals": ("Meals", "flame", [VEG, ALLERGY, MADE, q("Ready in", "number", unit="minutes")], FSSAI), "meals.breakfast": ("Breakfast", "flame", [VEG, ALLERGY, q("Ready in", "number", unit="minutes")], FSSAI),
    "grocery": ("Grocery", "shop", [BEST, q("Brand")], FSSAI), "grocery.fruit": ("Fruit and vegetables", "shop", [q("Grown in"), q("Organic?", "choice", options=("Yes, with a certificate", "No"))], []), "grocery.milk": ("Milk and eggs", "shop", [BEST], FSSAI), "grocery.rice": ("Rice, flour, lentils", "shop", [BEST, q("Brand")], FSSAI),
    "fashion": ("Fashion", "shop", CLOTH, []), "fashion.saris": ("Saris", "shop", [q("Length", unit="m"), q("Blouse piece?", "choice", options=("Yes", "No")), *CLOTH], []), "fashion.men": ("Men", "shop", CLOTH, []), "fashion.women": ("Women", "shop", CLOTH, []), "fashion.kids": ("Children", "shop", [q("Age"), *CLOTH], []), "fashion.shoes": ("Shoes", "shop", [q("Colour"), q("Made of")], []),
    "beauty": ("Beauty and care", "spark", [q("Made of", must=True), BEST, q("Skin type")], []),
    "jewellery": ("Jewellery", "spark", [q("Stone", "choice", options=("Diamond", "Ruby", "Emerald", "Sapphire", "Another stone", "No stone")), q("Stone size"), q("Metal"), q("Hallmark number")], []),
    "phones": ("Phones and electronics", "bolt", [q("Brand", must=True), q("Model number", must=True), WARRANTY, q("What is in the box")], []), "phones.parts": ("Covers and chargers", "bolt", [q("Fits which phone", must=True), WARRANTY], []),
    "home": ("Home and kitchen", "home", [q("Size"), q("Made of"), WARRANTY], []), "home.furniture": ("Furniture", "home", [q("Size", must=True), q("Made of"), q("Put together by", "choice", options=("The store", "The buyer")), WARRANTY], []),
    "craft": ("Handmade and art", "palette", [q("Made of"), q("Size"), q("Made by")], []), "books": ("Books and school", "book", [q("Writer"), q("Language"), q("Class")], []), "toys": ("Toys", "spark", [q("From which age", "number", True, "years"), q("Made of"), q("Safety mark", must=True)], []),
    "plants": ("Plants and garden", "spark", [q("Sun or shade", "choice", options=("Sun", "Some shade", "Shade")), q("Height")], []), "pets": ("Pets: food and care", "heart", [q("For which animal", must=True), BEST], []),
    "medicine": ("Medicine", "shield", [q("Made of", must=True), BEST, q("Needs a prescription?", "choice", True, options=("Yes", "No"))], ["Drug licence"]), "service": ("Services", "calendar", [q("How long", "number", unit="minutes"), q("Where", "choice", options=("In the store", "At the buyer's home"))], [])}

# papers: what this kind must show; ifHave: shown as "checked" when given, never asked for. closed: the admin opens that kind first (a licence by law).
# What a person opens. asks: the steps of the opening that this kind needs; services, orderWays: what is ticked at the start.
STORES = [
    {"id": "street", "name": "Small or street shop", "note": "People come in, and you can deliver", "icon": "shop", "papers": [], "ifHave": ["GST", "PAN", "Shop licence"], "asks": ["place", "hours", "ways", "site"], "services": ["collect", "standard"], "kinds": ["grocery", "fashion", "home", "phones", "beauty", "books", "toys", "plants", "pets", "jewellery"]},
    {"id": "home_food", "name": "Home food", "note": "Cooked at home, in small amounts", "icon": "flame", "papers": ["FSSAI"], "ifHave": ["GST", "PAN"], "asks": ["place", "hours", "ways"], "services": ["collect"], "kinds": ["food", "meals"], "part": "shopFood"},
    {"id": "kitchen", "name": "Cloud kitchen", "note": "Cooks for delivery, no seats. One kitchen can have many names", "icon": "flame", "papers": ["FSSAI"], "ifHave": ["GST", "PAN"], "asks": ["place", "hours", "ways"], "services": ["quick", "collect"], "kinds": ["meals", "food"], "part": "shopFood"},
    {"id": "restaurant", "name": "Restaurant", "note": "People eat at your tables, take away or order", "icon": "flame", "papers": ["FSSAI"], "ifHave": ["GST", "PAN", "Shop licence"], "asks": ["place", "hours", "ways"], "services": ["collect"], "kinds": ["meals", "food"], "part": "shopDineKinds"},
    {"id": "cafe", "name": "Cafe or tea shop", "note": "Drinks, snacks and small meals, with seats", "icon": "flame", "papers": ["FSSAI"], "ifHave": ["GST", "PAN", "Shop licence"], "asks": ["place", "hours", "ways"], "services": ["collect"], "kinds": ["meals", "food"], "part": "shopDineKinds"},
    {"id": "brand", "name": "Brand or online store", "note": "You have your own website or app", "icon": "globe", "papers": [], "ifHave": ["GST", "PAN", "Trade mark"], "asks": ["site", "place", "ways"], "services": ["courier"], "kinds": []},
    {"id": "creator", "name": "Creator, even one product", "note": "Your own things, shown in your posts", "icon": "palette", "papers": [], "ifHave": ["GST", "PAN"], "asks": ["place", "ways"], "services": ["courier"], "kinds": ["craft", "fashion", "jewellery", "books"]},
    {"id": "service", "name": "Service with bookings", "note": "Salon, repair, table, room", "icon": "calendar", "papers": [], "ifHave": ["GST", "PAN"], "asks": ["place", "hours"], "services": ["collect"], "kinds": ["service"], "part": "shopBookings"},
    {"id": "home_help", "name": "Home helper", "note": "Cleaning, dishes, washing and more, at people's homes", "icon": "home", "papers": [], "ifHave": [], "asks": ["place", "hours"], "services": ["collect"], "kinds": ["service"], "part": "shopHomeHelp"},
    {"id": "home_cook", "name": "Home cook", "note": "You cook at the customer's home", "icon": "flame", "papers": [], "ifHave": ["FSSAI"], "asks": ["place", "hours"], "services": ["collect"], "kinds": ["service"], "part": "shopHomeCook"},
    {"id": "home_guide", "name": "Tour guide", "note": "You show people a city, a temple or nature", "icon": "globe", "papers": [], "ifHave": [], "asks": ["place", "hours"], "services": ["collect"], "kinds": ["service"], "part": "shopHomeGuide"},
    {"id": "medicine", "name": "Medical store", "note": "Needs a drug licence", "icon": "shield", "papers": ["Drug licence"], "ifHave": ["GST", "PAN"], "asks": ["place", "hours", "ways"], "services": ["collect"], "kinds": ["medicine", "beauty"], "closed": True},
    {"id": "wholesale", "name": "Wholesale", "note": "Sells many pieces to other shops", "icon": "shop", "papers": [], "ifHave": ["GST", "PAN"], "asks": ["place", "hours", "ways", "site"], "services": ["standard", "courier"], "kinds": ["grocery", "fashion", "home"]}]

def start(db: Session) -> int:
    """Adds what isn't there; changes nothing the admin has. The caller commits."""
    n = 0
    for i, (k, (name, icon, asks, needs)) in enumerate(KINDS.items()):
        if db.get(S.ShopKind, k): continue
        db.add(S.ShopKind(id=k, parent_id=k.rsplit(".", 1)[0] if "." in k else None, name=name, icon=icon, pos=i, asks=asks, needs=needs)); db.flush(); n += 1
    return n

def asks_of(db: Session, kind_id: str | None) -> list[dict]:
    """The kind's own questions, or those of the kind above it."""
    k = db.get(S.ShopKind, kind_id) if kind_id else None
    while k and not k.asks and k.parent_id: k = db.get(S.ShopKind, k.parent_id)
    return list(k.asks) if k else []

def needs_of(db: Session, kind_id: str | None) -> list[str]:
    k = db.get(S.ShopKind, kind_id) if kind_id else None
    while k and not k.needs and k.parent_id: k = db.get(S.ShopKind, k.parent_id)
    return list(k.needs) if k else []

START = [{"id": k, "parent": k.rsplit(".", 1)[0] if "." in k else None, "name": n, "icon": i, "asks": a, "needs": p} for k, (n, i, a, p) in KINDS.items()]      # for the admin's button "Add the starting list"
