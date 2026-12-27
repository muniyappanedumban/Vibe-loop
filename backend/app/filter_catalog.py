"""One filter catalog (features.filterCatalog, OFF): the 71 photo filters and 54 video presets of the owner-approved design preview
(04-UI-UX-DESIGN/review-camera-chats-profile/preview/filters.js, ported value for value), folded together with what already exists, so
there is one list and not a second lens system:
  * Vibe Lenses (mobile Lens.tsx, v2common.LENS_KEYS): the 12 preview names that already were lenses (Raw, Golden Hour, Monsoon, Noir,
    Sparkle, Chai Tone, Mint Haze, Dusk Drive, Snapshot, Film Strip, Cinema Bars, Cinematic) ARE those lenses: same key, same name, same
    look (the app draws them with LensOverlay as today). Every other lens is listed as source "lens" under its own key.
  * Magic filters (magic_filters.FILTERS, baked by FFmpeg): listed as source "magic" under their own ids; turning one off here writes the
    same KV row /admin/magic/filters writes, so both pages agree.
  * Smart filter templates (R50) name a look in style.lens: any key of this catalog works there, nothing else to fold.
  The other preview entries get new keys "fc_p<n>" / "fc_v<n>" (n = place in the preview list, never reused) and are drawn by the phone
  from the numbers below (mobile/src/lib/filterCatalog.ts holds the same rows; tests check both lists match).

Row: [name, category, brightness, contrast, saturate, hueRotateDeg, sepia, grayscale, blurPx, wash "color@alpha@blend" or "",
      vignette 0-1, grain 0-1, frame "" | "film" | "bars" | "polaroid"]

  GET  /filters?kind=photo|video     the app: enabled items with their numbers (404 when the switch is off)
  GET  /admin/filters                every item with on / premium / order, categories        perm config
  PUT  /admin/filters {items: {id: {on?, premium?, order?}}, cats: {Cat: bool}}   merged, audited "filters.catalog"
  GET/PUT /me/filters/hidden {ids}   a person's own hidden filters (KV "filterhide", erased with them and in their download)
Admin choices: KV ns "filtercat" key "cfg" (no migration).

New list (owner 26 Dec 2026, features.trueFilters, OFF): 74 colour looks ("lk…", drawn over the photo or video; 27 Dec: the 11 frames are in no list, Studio and Cinema came) and, with features.artFilters, 44 photo filters
("ar…", a new photo made on the phone) take the place of everything above. data/new_looks.json is the one source, shared with the app (lib/newLooks.data.ts).
  GET /filters?set=new               only an app that knows the new list asks for it; an older app keeps the old one
  GET /admin/filters                 has both: items/cats (old) and looks/lookCats (new); the same PUT changes both. `amt` = where the strength starts, `v` =
                                     where a photo filter's own control starts
Old posts keep their key; the app draws it as the look that data/new_looks.json "old" names."""
import json
import re
from functools import lru_cache
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("filterCatalog", False)
router = APIRouter(tags=["filters"])
NS, KEY, HIDE = "filtercat", "cfg", "filterhide"
CATS = ("Natural", "Cinematic", "Portrait", "Vintage", "Warm", "Cool", "Dreamy", "Dark", "Festival", "Travel", "Food", "Night", "Artistic", "Premium")
FIELDS = ("name", "cat", "b", "c", "s", "h", "sp", "gr", "bl", "wash", "vig", "grain", "frame")
PHOTO = [
    ["Raw","Natural",1,1,1,0,0,0,0,"",0,0,""],
    ["Clear Sky","Natural",1.05,1.05,1.1,0,0,0,0,"",0,0,""],
    ["Banyan Shade","Natural",0.97,1.08,1.05,-6,0.05,0,0,"#2f6b3a@0.08@soft-light",0.15,0,""],
    ["Riverbank","Natural",1.03,0.98,1.15,8,0,0,0,"#5fb0c9@0.07@overlay",0,0,""],
    ["Soft Morning","Natural",1.08,0.94,1.02,0,0.06,0,0,"#ffe9c7@0.12@soft-light",0,0,""],
    ["Cinematic","Cinematic",0.95,1.2,0.9,-8,0.1,0,0,"#0e6f75@0.14@soft-light",0.35,0.1,"bars"],
    ["Cinema Bars","Cinematic",1,1.12,1,0,0,0,0,"",0.2,0,"bars"],
    ["Teal Talkies","Cinematic",0.98,1.25,1.1,-14,0,0,0,"#13868f@0.18@overlay",0.3,0.05,""],
    ["Single Screen","Cinematic",0.92,1.3,0.85,4,0.18,0,0,"#5a3a1a@0.12@multiply",0.45,0.18,"bars"],
    ["Interval","Cinematic",1.02,1.15,0.75,-20,0.05,0,0,"#2a3d6e@0.15@soft-light",0.25,0.06,""],
    ["Kajal","Portrait",1.02,1.18,0.95,0,0.08,0,0,"#3a2030@0.08@soft-light",0.3,0,""],
    ["Haldi Glow","Portrait",1.08,1.02,1.12,-4,0.12,0,0,"#ffcf5a@0.12@soft-light",0.1,0,""],
    ["Mehndi Skin","Portrait",1.04,1.05,1.05,-10,0.2,0,0,"#a8642a@0.1@soft-light",0.15,0,""],
    ["Studio Soft","Portrait",1.1,0.92,0.98,0,0.04,0,0.3,"#ffffff@0.08@screen",0,0,""],
    ["Jasmine","Portrait",1.12,0.95,0.9,0,0.02,0,0,"#fff4e8@0.15@soft-light",0.05,0,""],
    ["Snapshot","Vintage",1.05,0.92,0.85,0,0.3,0,0,"#f6d9a8@0.16@multiply",0.3,0.2,"polaroid"],
    ["Film Strip","Vintage",1,1.08,0.9,0,0.22,0,0,"#c9984f@0.1@soft-light",0.3,0.3,"film"],
    ["Doordarshan","Vintage",1.04,0.85,0.7,10,0.25,0,0.4,"#7fa4a0@0.14@overlay",0.4,0.4,""],
    ["Ambassador","Vintage",0.98,1.05,0.8,-8,0.4,0,0,"#d6a35b@0.12@multiply",0.35,0.22,""],
    ["Old Bazaar","Vintage",1.02,1.12,0.65,0,0.55,0,0,"",0.45,0.28,""],
    ["Cassette","Vintage",1.06,0.9,1.15,16,0.15,0,0,"#e07ab0@0.08@screen",0.25,0.25,""],
    ["Golden Hour","Warm",1.06,1.05,1.2,-10,0.18,0,0,"#ffb347@0.18@soft-light",0.2,0,""],
    ["Chai Tone","Warm",1.02,1.04,0.95,-5,0.35,0,0,"#b57a3c@0.15@multiply",0.2,0.05,""],
    ["Diya Glow","Warm",1,1.1,1.25,-15,0.25,0,0,"#ff8a2a@0.2@overlay",0.45,0,""],
    ["Thar Dusk","Warm",0.98,1.15,1.15,-18,0.3,0,0,"#d9622b@0.16@soft-light",0.3,0.08,""],
    ["Saffron","Warm",1.04,1.06,1.35,-8,0.1,0,0,"#ff9933@0.14@overlay",0.1,0,""],
    ["Monsoon","Cool",0.96,1.08,0.85,12,0,0,0,"#3c6e8f@0.18@soft-light",0.25,0.06,""],
    ["Nilgiri Mist","Cool",1.08,0.88,0.8,18,0,0,0.4,"#c8e3ef@0.2@screen",0.1,0,""],
    ["Mint Haze","Cool",1.06,0.95,0.95,30,0,0,0,"#9be3c4@0.14@soft-light",0.1,0,""],
    ["Marina Dawn","Cool",1.05,1,1.05,22,0,0,0,"#7fb8e6@0.16@overlay",0.15,0,""],
    ["Ladakh Ice","Cool",1.1,1.12,0.75,25,0,0.1,0,"#dff2ff@0.15@soft-light",0.05,0,""],
    ["Sparkle","Dreamy",1.1,0.95,1.2,0,0,0,0.2,"#ffd6f0@0.15@screen",0.1,0.12,""],
    ["Dusk Drift","Dreamy",1.02,0.92,1.1,-25,0.1,0,0.3,"#c77dff@0.16@soft-light",0.25,0,""],
    ["Lotus Pond","Dreamy",1.08,0.9,1.05,-35,0,0,0.5,"#f7b2d9@0.18@screen",0.1,0,""],
    ["Cloud Nine","Dreamy",1.15,0.85,0.9,10,0,0,0.6,"#ffffff@0.18@screen",0,0,""],
    ["Rose Water","Dreamy",1.06,0.95,1,-12,0.08,0,0.2,"#ff9fb8@0.14@soft-light",0.15,0,""],
    ["Noir","Dark",1,1.3,0,0,0,1,0,"",0.4,0.15,""],
    ["Kolam Ink","Dark",1.05,1.5,0,0,0,1,0,"",0.25,0,""],
    ["Amavasya","Dark",0.78,1.25,0.8,6,0,0,0,"#0b1030@0.25@multiply",0.55,0.1,""],
    ["Charcoal","Dark",0.9,1.15,0.4,0,0.1,0.5,0,"",0.4,0.2,""],
    ["Shadow Play","Dark",0.85,1.4,0.9,-6,0,0,0,"#1a0f22@0.2@multiply",0.6,0,""],
    ["Rangoli","Festival",1.05,1.15,1.6,0,0,0,0,"#ff3e8a@0.08@overlay",0.15,0,""],
    ["Holi Splash","Festival",1.08,1.1,1.8,20,0,0,0,"#ffe14a@0.1@overlay",0.05,0,""],
    ["Diwali Night","Festival",0.95,1.2,1.4,-12,0.15,0,0,"#ffae00@0.18@screen",0.45,0,""],
    ["Pongal Sun","Festival",1.1,1.05,1.3,-6,0.12,0,0,"#ffd166@0.15@soft-light",0.1,0,""],
    ["Onam Bloom","Festival",1.05,1.08,1.45,-20,0,0,0,"#ffb703@0.1@overlay",0.12,0,""],
    ["Malabar Green","Travel",1.02,1.08,1.25,-18,0,0,0,"#2f8f4e@0.12@soft-light",0.12,0,""],
    ["Ghat Road","Travel",1,1.12,1.1,-8,0.08,0,0,"#6b8f3a@0.1@soft-light",0.25,0.05,""],
    ["Backwater","Travel",1.04,1,1.15,14,0,0,0,"#3aa38f@0.14@soft-light",0.1,0,""],
    ["Desert Sun","Travel",1.08,1.1,1.05,-14,0.22,0,0,"#e9a75b@0.15@overlay",0.2,0,""],
    ["Hill Station","Travel",1.06,1.02,0.95,10,0,0,0,"#b9d7e8@0.12@screen",0.08,0,""],
    ["Filter Coffee","Food",1,1.15,1.05,-8,0.28,0,0,"#6f4422@0.12@multiply",0.25,0,""],
    ["Masala Pop","Food",1.06,1.12,1.45,-6,0.05,0,0,"#ff7b2a@0.08@overlay",0.1,0,""],
    ["Banana Leaf","Food",1.04,1.08,1.3,-24,0,0,0,"#4caf50@0.08@soft-light",0.1,0,""],
    ["Mithai","Food",1.1,1,1.2,-4,0.1,0,0,"#ffd1a6@0.14@soft-light",0.05,0,""],
    ["Tandoor","Food",0.98,1.18,1.2,-14,0.25,0,0,"#c0392b@0.1@overlay",0.3,0,""],
    ["Neon Gali","Night",0.95,1.25,1.5,-30,0,0,0,"#e0457b@0.15@screen",0.4,0.08,""],
    ["Metro Line","Night",0.9,1.2,1.1,40,0,0,0,"#3b3fb6@0.2@soft-light",0.4,0.1,""],
    ["Street Lamp","Night",0.95,1.15,1.05,-16,0.3,0,0,"#ff9e3d@0.18@overlay",0.5,0.12,""],
    ["Moonlit","Night",0.88,1.1,0.6,24,0,0,0,"#5f74c9@0.22@soft-light",0.45,0.08,""],
    ["Late Show","Night",0.86,1.3,1.2,-40,0,0,0,"#7a2bb5@0.18@screen",0.5,0.15,""],
    ["Madhubani","Artistic",1.05,1.4,1.5,-10,0.2,0,0,"#d4462b@0.1@multiply",0.2,0,""],
    ["Warli","Artistic",1.1,1.6,0.2,0,0.5,0,0,"#8a4b2a@0.18@multiply",0.2,0,""],
    ["Pichwai","Artistic",1.02,1.2,1.3,160,0,0,0,"#1e6b6b@0.12@overlay",0.2,0,""],
    ["Watercolour","Artistic",1.12,0.85,1.3,0,0,0,0.8,"#ffffff@0.12@screen",0,0.2,""],
    ["Pop Poster","Artistic",1.05,1.7,2,0,0,0,0,"",0,0,""],
    ["Royal Velvet","Premium",0.97,1.18,1.1,-22,0.1,0,0,"#5a1846@0.16@soft-light",0.35,0.05,""],
    ["Peacock","Premium",1.02,1.15,1.35,28,0,0,0,"#0b7a75@0.14@overlay",0.25,0,""],
    ["Zari Gold","Premium",1.05,1.12,1.15,-12,0.3,0,0,"#d4af37@0.18@soft-light",0.3,0.04,""],
    ["Indigo Silk","Premium",0.98,1.15,1.05,30,0,0,0,"#3b3fb6@0.18@soft-light",0.3,0,""],
    ["Marble Palace","Premium",1.12,1.05,0.7,0,0.1,0,0,"#fdf6ec@0.16@soft-light",0.15,0.05,""],
]
VIDEO = [
    ["Clean Cut","Natural",1,1.04,1.05,0,0,0,0,"",0,0,""],
    ["True Tone","Natural",1.02,1,1,0,0.03,0,0,"",0,0,""],
    ["Daylight Doc","Natural",1.05,1.08,1.08,4,0,0,0,"",0.1,0,""],
    ["Vlog Bright","Natural",1.1,1.02,1.12,0,0,0,0,"#ffffff@0.06@screen",0,0,""],
    ["Street Doc","Natural",0.98,1.15,0.9,0,0.05,0,0,"",0.25,0.08,""],
    ["Blockbuster","Cinematic",0.95,1.25,1.05,-12,0,0,0,"#138a8f@0.16@overlay",0.35,0.06,"bars"],
    ["Premiere","Cinematic",0.93,1.3,0.9,-6,0.08,0,0,"#22385e@0.14@soft-light",0.4,0.1,"bars"],
    ["Matinee","Cinematic",1,1.12,0.85,4,0.18,0,0,"#a0703a@0.1@soft-light",0.3,0.12,""],
    ["Climax","Cinematic",0.88,1.4,1.1,-18,0,0,0,"#0c4f66@0.2@overlay",0.5,0.08,"bars"],
    ["Flashback","Cinematic",1.05,0.9,0.6,0,0.4,0,0.3,"#f3d19c@0.14@soft-light",0.45,0.3,""],
    ["Title Card","Cinematic",1,1.2,0.75,0,0,0,0,"#283c8c@0.14@soft-light",0.3,0,"bars"],
    ["Wedding Film","Portrait",1.08,0.95,1.05,-6,0.1,0,0.2,"#ffe1c4@0.16@soft-light",0.2,0,""],
    ["Sangeet","Portrait",1.04,1.08,1.3,-14,0.08,0,0,"#ff7aa8@0.1@soft-light",0.2,0,""],
    ["Face Cam","Portrait",1.08,1,1.02,0,0.04,0,0.2,"",0.1,0,""],
    ["Interview","Portrait",1,1.1,0.95,0,0.06,0,0,"#3a2a20@0.06@soft-light",0.3,0,""],
    ["Super 8","Vintage",1.04,0.9,0.85,-6,0.3,0,0.2,"#e9b26a@0.15@multiply",0.45,0.4,"film"],
    ["VHS Shaadi","Vintage",1.06,0.88,1.15,14,0.15,0,0.5,"#d070c0@0.08@screen",0.35,0.35,""],
    ["Newsreel","Vintage",1.02,1.3,0,0,0,1,0,"",0.5,0.45,"film"],
    ["Seventies","Vintage",1,1.05,0.9,-10,0.35,0,0,"#c88a3a@0.12@multiply",0.3,0.25,""],
    ["Sunset Ride","Warm",1.04,1.1,1.25,-14,0.18,0,0,"#ff8a3d@0.16@overlay",0.25,0,""],
    ["Campfire","Warm",0.96,1.15,1.15,-18,0.3,0,0,"#e0622a@0.16@soft-light",0.45,0.06,""],
    ["Masala Chai","Warm",1.02,1.05,1,-6,0.32,0,0,"#a86a33@0.14@multiply",0.25,0.05,""],
    ["Harvest","Warm",1.06,1.06,1.3,-10,0.14,0,0,"#ffb347@0.14@soft-light",0.15,0,""],
    ["Rain Window","Cool",0.95,1.05,0.8,14,0,0,0.3,"#4b7fa0@0.18@soft-light",0.3,0.08,""],
    ["Ocean Drive","Cool",1.04,1.06,1.1,20,0,0,0,"#4aa3df@0.16@overlay",0.15,0,""],
    ["Frost","Cool",1.1,1.1,0.7,28,0,0.1,0,"#e6f4ff@0.16@soft-light",0.1,0,""],
    ["Arctic Teal","Cool",1,1.15,0.95,34,0,0,0,"#14868c@0.16@soft-light",0.25,0,""],
    ["Daydream","Dreamy",1.12,0.88,1.1,-10,0,0,0.5,"#ffd1ec@0.18@screen",0.1,0.1,""],
    ["Lavender Haze","Dreamy",1.06,0.9,1,-30,0.05,0,0.3,"#b48cff@0.16@soft-light",0.2,0,""],
    ["Slow Love","Dreamy",1.08,0.92,1.05,-8,0.1,0,0.4,"#ffb8c8@0.14@screen",0.2,0.08,""],
    ["Thriller","Dark",0.82,1.35,0.7,10,0,0,0,"#0a1a2a@0.25@multiply",0.6,0.12,""],
    ["Mono Drama","Dark",1,1.45,0,0,0,1,0,"",0.5,0.2,""],
    ["Midnight Blue","Dark",0.8,1.2,0.9,20,0,0,0,"#0d1650@0.25@multiply",0.55,0.08,""],
    ["Baraat","Festival",1.06,1.15,1.6,-8,0.05,0,0,"#ffcc33@0.12@overlay",0.15,0,""],
    ["Garba Night","Festival",0.98,1.2,1.5,-30,0,0,0,"#e0457b@0.14@screen",0.35,0,""],
    ["Fireworks","Festival",0.92,1.3,1.4,0,0,0,0,"#ffb000@0.16@screen",0.5,0.05,""],
    ["Utsav","Festival",1.05,1.1,1.45,-12,0.08,0,0,"#ff6f3c@0.1@overlay",0.15,0,""],
    ["Road Trip","Travel",1.04,1.1,1.15,-8,0.06,0,0,"#e9a75b@0.1@soft-light",0.2,0.04,""],
    ["Konkan Coast","Travel",1.05,1.05,1.25,16,0,0,0,"#2bb3a3@0.12@soft-light",0.1,0,""],
    ["Himalayan","Travel",1.08,1.12,0.9,18,0,0,0,"#cfe6ff@0.12@screen",0.15,0,""],
    ["Train Window","Travel",1,1,0.95,-4,0.15,0,0.2,"#c0a070@0.1@soft-light",0.4,0.12,""],
    ["Street Food","Food",1.06,1.15,1.4,-8,0.08,0,0,"#ff7b2a@0.1@overlay",0.15,0,""],
    ["Bakery Warm","Food",1.08,1.02,1.15,-6,0.16,0,0,"#ffd1a6@0.14@soft-light",0.1,0,""],
    ["Kitchen Fresh","Food",1.1,1.08,1.25,-14,0,0,0,"",0.05,0,""],
    ["City Neon","Night",0.92,1.3,1.5,-35,0,0,0,"#e0457b@0.16@screen",0.45,0.1,""],
    ["Night Bus","Night",0.88,1.2,1,36,0,0,0,"#3b3fb6@0.2@soft-light",0.45,0.12,""],
    ["Sodium Light","Night",0.95,1.15,1.1,-18,0.32,0,0,"#ff9e3d@0.2@overlay",0.5,0.14,""],
    ["Comic Pop","Artistic",1.05,1.8,2.1,0,0,0,0,"",0,0,""],
    ["Ink Wash","Artistic",1.12,1.5,0,0,0.2,0.9,0.3,"",0.2,0.1,""],
    ["Pastel Flick","Artistic",1.14,0.82,0.9,-10,0,0,0,"#fbe3f0@0.18@screen",0,0.08,""],
    ["Duotone Loop","Artistic",1,1.3,1,200,0,0,0,"#3b3fb6@0.2@overlay",0.2,0,""],
    ["Velvet Flick","Premium",0.95,1.2,1.15,-24,0.08,0,0,"#5a1846@0.18@soft-light",0.4,0.05,""],
    ["Gold Frame","Premium",1.04,1.15,1.15,-12,0.28,0,0,"#d4af37@0.18@soft-light",0.35,0.05,"bars"],
    ["Indigo Night","Premium",0.92,1.2,1.1,28,0,0,0,"#3b3fb6@0.22@soft-light",0.45,0.05,""],
]
# Preview names that already were Vibe Lenses: the lens key stays the id and the lens keeps its look.
BOUND = {"Raw": "none", "Golden Hour": "warm", "Monsoon": "cool", "Noir": "noir", "Sparkle": "sparkle", "Chai Tone": "chai", "Mint Haze": "mint",
         "Dusk Drift": "dusk", "Snapshot": "polaroid", "Film Strip": "film", "Cinema Bars": "cinema", "Cinematic": "cinematic"}
LENS_NAMES = {"none": "Raw", "warm": "Golden Hour", "cool": "Monsoon", "noir": "Noir", "neon": "Neon Edge", "vintage": "Old Film", "festival": "Festival", "city": "City Tint", "mood": "Mood Tint", "sparkle": "Sparkle", "chai": "Chai Tone", "mint": "Mint Haze", "dusk": "Dusk Drive", "blush": "Blush", "arctic": "Arctic", "matcha": "Matcha", "velvet": "Velvet Night", "sunburst": "Sunburst", "citrus": "Citrus Pop", "ocean": "Deep End", "lilac": "Lilac Fog", "ember": "Ember", "slate": "Slate", "peach": "Peach Fuzz", "volt": "Volt", "cocoa": "Cocoa", "aurora": "Aurora", "rosegold": "Rose Gold", "midnight": "Midnight Run", "polaroid": "Snapshot", "film": "Film Strip", "cinema": "Cinema Bars", "cinematic": "Cinematic", "portrait": "Portrait", "natural": "Natural", "hushglow": "Hush & Glow", "lightleak": "Light Leak", "diwali": "Diwali", "holi": "Holi", "pongal": "Pongal", "onam": "Onam", "ugadi": "Ugadi", "eid": "Eid", "grid": "Grid Lines", "vignette": "Vignette", "glitch": "Glitch", "heartframe": "Soft Heart", "movie": "Movie", "zoomin": "Slow Zoom", "softblur": "Soft Blur", "portraitblur": "Portrait Blur"}
# Existing lenses that are not preview rows, with the category they are listed under.
LENS_CAT = {"neon": "Night", "vintage": "Vintage", "festival": "Festival", "city": "Travel", "mood": "Artistic", "blush": "Portrait", "arctic": "Cool",
            "matcha": "Natural", "velvet": "Dark", "sunburst": "Warm", "citrus": "Food", "ocean": "Cool", "lilac": "Dreamy", "ember": "Warm", "slate": "Dark",
            "peach": "Portrait", "volt": "Night", "cocoa": "Food", "aurora": "Dreamy", "rosegold": "Portrait", "midnight": "Night", "portrait": "Portrait",
            "natural": "Natural", "hushglow": "Dreamy", "lightleak": "Vintage", "diwali": "Festival", "holi": "Festival", "pongal": "Festival", "onam": "Festival",
            "ugadi": "Festival", "eid": "Festival", "grid": "Artistic", "vignette": "Cinematic", "glitch": "Artistic", "heartframe": "Artistic", "movie": "Cinematic",
            "zoomin": "Cinematic", "softblur": "Dreamy", "portraitblur": "Portrait"}
MAGIC_CAT = {"noir": "Dark", "sepia": "Vintage", "vivid": "Festival", "vintage": "Vintage", "warm": "Warm", "cool": "Cool", "dream": "Dreamy",
             "sketch": "Artistic", "pop": "Festival", "fade": "Vintage"}
ID = re.compile(r"^fc_[pv]\d{1,3}$")


def _row(r: list, kind: str, i: int) -> dict:
    d = dict(zip(FIELDS, r)); w = d["wash"].split("@") if d["wash"] else None
    d["wash"] = {"color": w[0], "alpha": float(w[1]), "blend": w[2]} if w else None
    lens = BOUND.get(d["name"]) if kind == "photo" else None
    if lens: d["name"] = LENS_NAMES[lens]
    return {"id": lens or f"fc_{kind[0]}{i}", "source": "lens" if lens else "vibe", "kind": kind, "lens": lens, **d, "premium": d["cat"] == "Premium", "order": i}


def items() -> list[dict]:
    """Every entry of the one catalog, before admin choices: preview photo + video rows, the other lenses, the magic filters."""
    from .magic_filters import FILTERS
    out = [_row(r, "photo", i) for i, r in enumerate(PHOTO)] + [_row(r, "video", i) for i, r in enumerate(VIDEO)]
    bound = set(BOUND.values())
    out += [{"id": k, "source": "lens", "kind": "both", "lens": k, "name": LENS_NAMES[k], "cat": LENS_CAT.get(k, "Natural"), "premium": False, "order": 1000 + n}
            for n, k in enumerate(LENS_NAMES) if k not in bound]
    out += [{"id": f"magic:{k}", "source": "magic", "kind": "photo", "magic": k, "name": v[0], "cat": MAGIC_CAT.get(k, "Artistic"), "premium": False, "order": 2000 + n}
            for n, (k, v) in enumerate(FILTERS.items())]
    return out


@lru_cache(maxsize=1)
def looks_file() -> dict:
    return json.loads((Path(__file__).parent / "data" / "new_looks.json").read_text())


def new_items() -> list[dict]:
    """The list of 26 Dec: the colour looks, then the photo filters. Fresh dicts, so a caller may change them."""
    d = looks_file()
    return [{"id": r[0], "source": "look", "kind": "photo" if r[13] in ("blur", "portrait") else "both", "name": r[1], "cat": r[2], "premium": False, "order": i, "amt": 1.0, "css": look_css(r), "wash": r[9] or ""} for i, r in enumerate(d["rows"]) if r[0] != "none" and r[2] not in d["gone"]] \
        + [{"id": a[0], "source": "art", "kind": "photo", "name": a[1], "cat": a[2], "does": a[3], "own": {"label": a[4], "min": a[5], "max": a[6], "step": a[7]}, "premium": False, "order": 1000 + i, "amt": 1.0, "v": a[8]} for i, a in enumerate(d["arts"])]


def look_css(r: list) -> str:
    """The look as one CSS filter line, so the admin page can show a swatch drawn by the same numbers as the phone."""
    b, c, sat, hue, sep, grey = (float(x) for x in r[3:9])
    parts = [f"brightness({b:g})" if b != 1 else "", f"contrast({c:g})" if c != 1 else "", f"saturate({sat:g})" if sat != 1 else "",
             f"hue-rotate({hue:g}deg)" if hue else "", f"sepia({sep:g})" if sep else "", f"grayscale({grey:g})" if grey else ""]
    return " ".join(p for p in parts if p) or "none"


def new_cats() -> list[str]:
    d = looks_file(); return list(dict.fromkeys(a[2] for a in d["arts"])) + [c for c in d["cats"] if c not in d["gone"]]      # "gone": in no list any more (owner 27 Dec), old posts are still drawn


def starts_on(cat: str) -> bool:
    """A group the admin has not touched: on, except the ones that start off."""
    return cat not in looks_file()["off"]


def is_look(key: str | None) -> bool:
    """A new colour look: what a post may carry. (A photo filter is a new photo; its id is never on a post.)"""
    return bool(key) and key != "none" and any(r[0] == key for r in looks_file()["rows"])


def known(key: str | None) -> bool:
    """A look key a post, Blink or edit may carry: an old lens key, a catalog key or a new look."""
    from .v2common import LENS_KEYS
    return bool(key) and (key in LENS_KEYS or is_look(key) or bool(ID.match(key)) and _index(key) is not None)


def _index(key: str):
    n = int(key[4:]); rows = PHOTO if key[3] == "p" else VIDEO
    return n if n < len(rows) else None


def _cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); v = (r.value or {}) if r else {}
    return {"items": dict(v.get("items") or {}), "cats": dict(v.get("cats") or {}), "ncats": dict(v.get("ncats") or {})}


def merged_new(db: Session) -> list[dict]:
    c = _cfg(db); out = []
    for it in new_items():
        o = c["items"].get(it["id"]) or {}
        out.append({**it, "on": o.get("on", True) is not False, "premium": bool(o.get("premium", False)), "order": int(o.get("order", it["order"])), "amt": float(o.get("amt", it["amt"])),
                    **({"v": min(it["own"]["max"], max(it["own"]["min"], float(o.get("v", it["v"]))))} if "own" in it else {}), "catOn": c["ncats"].get(it["cat"], starts_on(it["cat"])) is not False})
    return sorted(out, key=lambda x: (x["order"], x["id"]))


def merged(db: Session) -> list[dict]:
    from .magic_filters import disabled
    c, off = _cfg(db), disabled(db)
    out = []
    for it in items():
        o = c["items"].get(it["id"]) or {}
        on = (it["magic"] not in off) if it["source"] == "magic" else o.get("on", True) is not False
        out.append({**it, "on": on, "premium": bool(o.get("premium", it["premium"])), "order": int(o.get("order", it["order"])),
                    "catOn": c["cats"].get(it["cat"], True) is not False})
    return sorted(out, key=lambda x: (x["order"], x["id"]))


def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "filterCatalog"): raise HTTPException(404, "Not available")


def usable(db: Session, u: M.User, key: str) -> bool:
    """A catalog key ("fc_…") the admin left on, in a category that is on, while the switch is on."""
    from .realtime import feature
    if is_look(key):      # a look that is in no list any more still goes with a draft made before (owner 27 Dec: the frames)
        d = looks_file(); return bool(feature(db, u, "trueFilters")) and (any(r[0] == key and r[2] in d["gone"] for r in d["rows"]) or any(x["id"] == key and x["on"] and x["catOn"] for x in merged_new(db)))
    if not ID.match(key or "") or _index(key) is None: return False
    if not feature(db, u, "filterCatalog"): return False
    return any(x["id"] == key and x["on"] and x["catOn"] for x in merged(db))


def allowed(db: Session, u: M.User, key: str) -> bool:
    """Every look key a post, Blink, edit or signature carries (old lens keys included). Switch OFF: True (today's behaviour; validity
    is checked by the caller). Switch ON: the item and its category must be on. A premium item is refused (400) to everyone but staff
    until a paid path exists. A key that is not in the catalog is left to the caller's validity check."""
    from .realtime import feature
    if not key or key == "none" or not feature(db, u, "filterCatalog"): return True      # "Raw" (no look) can never be refused
    it = next((x for x in (merged_new(db) if is_look(key) else merged(db)) if x["id"] == key), None)
    if it is None: return True
    if not (it["on"] and it["catOn"]): return False
    from .perms import is_staff
    if it["premium"] and not is_staff(u): raise HTTPException(400, "This look is premium")
    return True


@router.get("/filters")
def app_list(kind: str = Query("photo", pattern="^(photo|video)$"), set: str = Query("old", pattern="^(old|new)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if set == "new": return _new_list(kind, u, db)
    live = [x for x in merged(db) if x["on"] and x["catOn"] and x["kind"] in (kind, "both")]
    if kind == "video": live = [x for x in live if x["source"] != "magic"]
    from .perms import is_staff
    staff = is_staff(u)      # premium: shown with a lock (no purchase flow yet); only staff may use one
    return {"kind": kind, "categories": [c for c in CATS if any(x["cat"] == c for x in live)],
            "items": [{**{k: v for k, v in x.items() if k not in ("on", "catOn")}, "locked": x["premium"] and not staff} for x in live], "hidden": _hidden(db, u)}


def _new_list(kind: str, u: M.User, db: Session) -> dict:
    from .perms import is_staff
    from .realtime import feature
    if not feature(db, u, "trueFilters"): raise HTTPException(404, "Not available")
    art = bool(feature(db, u, "artFilters")) and kind == "photo"; staff = is_staff(u)
    live = [x for x in merged_new(db) if x["on"] and x["catOn"] and x["kind"] in (kind, "both") and (art or x["source"] != "art")]
    return {"kind": kind, "categories": [c for c in new_cats() if any(x["cat"] == c for x in live)],
            "items": [{**{k: v for k, v in x.items() if k not in ("on", "catOn", "own", "does")}, "locked": x["premium"] and not staff} for x in live], "hidden": _hidden(db, u)}


@router.get("/admin/filters")
def admin_list(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    c = _cfg(db)
    return {"items": merged(db), "cats": [{"name": k, "on": c["cats"].get(k, True) is not False} for k in CATS],
            "looks": merged_new(db), "lookCats": [{"name": k, "on": c["ncats"].get(k, starts_on(k)) is not False} for k in new_cats()]}


class ItemIn(BaseModel):
    on: bool | None = None; premium: bool | None = None; order: int | None = Field(default=None, ge=0, le=100000)
    amt: float | None = Field(default=None, ge=0.2, le=1, allow_inf_nan=False); v: float | None = Field(default=None, ge=-1000, le=1000, allow_inf_nan=False)
class AdminIn(BaseModel):
    items: dict[str, ItemIn] = Field(default_factory=dict, max_length=400); cats: dict[str, bool] = Field(default_factory=dict, max_length=len(CATS)); lookCats: dict[str, bool] = Field(default_factory=dict, max_length=40)


@router.put("/admin/filters")
def admin_put(b: AdminIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    ids = {x["id"]: x for x in items() + new_items()}; ncats = new_cats()
    bad = [k for k in b.items if k not in ids] + [k for k in b.cats if k not in CATS] + [k for k in b.lookCats if k not in ncats]
    if bad: raise HTTPException(400, f"Unknown filter or category {bad[0]}")
    from .kvutil import kv_lock
    row, mrow = kv_lock(db, NS, KEY), kv_lock(db, "magic_filters", "off")      # both rows locked before merging: no lost update
    v = row.value or {}; c = {"items": dict(v.get("items") or {}), "cats": dict(v.get("cats") or {}), "ncats": dict(v.get("ncats") or {})}
    moff = set((mrow.value or {}).get("off", [])); moff0 = set(moff)
    for k, v in b.items.items():
        o = dict(c["items"].get(k) or {})
        for f in ("on", "premium", "order", *(("amt",) if ids[k]["source"] in ("look", "art") else ()), *(("v",) if "own" in ids[k] else ())):
            if getattr(v, f) is not None: o[f] = getattr(v, f)
        if ids[k]["source"] == "magic" and v.on is not None:
            (moff.discard if v.on else moff.add)(ids[k]["magic"]); o.pop("on", None)
        c["items"][k] = o
    c["cats"].update(b.cats); c["ncats"].update(b.lookCats)
    row.value = c
    if moff != moff0: mrow.value = {"off": sorted(moff)}
    audit(db, a.handle, "filters.catalog", (",".join(sorted(b.items)) + ";" + ",".join(f"{k}={v}" for k, v in sorted({**b.cats, **b.lookCats}.items())))[:500]); db.commit()
    return admin_list(a, db)


def _hidden(db: Session, u: M.User) -> list[str]:
    r = db.get(M.KV, (HIDE, u.id)); return list((r.value or {}).get("ids", [])) if r else []


class HiddenIn(BaseModel): ids: list[str] = Field(default_factory=list, max_length=400)


@router.get("/me/filters/hidden")
def my_hidden(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"ids": _hidden(db, u)}


@router.put("/me/filters/hidden")
def set_hidden(b: HiddenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); ids = {x["id"] for x in items() + new_items()}
    bad = [k for k in b.ids if k not in ids]
    if bad: raise HTTPException(400, f"Unknown filter {bad[0]}")
    clean = sorted(set(b.ids))
    if clean: db.merge(M.KV(ns=HIDE, key=u.id, value={"ids": clean}))
    elif (r := db.get(M.KV, (HIDE, u.id))): db.delete(r)
    db.commit(); return {"ids": clean}
