#!/usr/bin/env python3
"""Family-fit score for every listing (0-100), run from the pre-commit hook
after stamp_first_seen.py. The whole set is rescored on every commit so the
"Highly recommended" cut recalibrates to what is on the market now.

All renovation and operating numbers are ESTIMATES from rules of thumb
(Austria 2026), not quotes. Unknown rooms/garden/cellar score conservatively.

Weights (max points, sum 100; 2026-10-17: move-in readiness added, others scaled ~x0.86;
2026-12-07: owner prefers houses needing little renovation -> move-in readiness 14 -> 25 (~1.8x),
all other components scaled x0.872, full-gut penalty -8 -> -12, and the renovation estimate counts
x1.5 inside the cost component of the score only (displayed renovation/total-cost estimates unchanged)):
  cost 34     effective cost = all-in price + 1.5 x renovation midpoint + 10 years of
              operating costs (BK + heating). <= EUR 420k -> 34, >= EUR 700k -> 0, linear.
  commute 18.3  PT to the 8th district 11.3 (<=55 min full, >=110 min zero)
              car to the 21st district 7 (<=20 min full, >=55 min zero)
  ready 25    move-in readiness (see readiness()): ready/new/renovated 100%, minor updates 75%,
              belagsfertig 45%, condition unknown 35%, partial renovation 30%, renovation needed 10%,
              full gut (Kernsanierung, Abriss, Rohbau, Bastlerhit, 'stark/komplett
              sanierungsbeduerftig') 0% plus a -12 penalty;
              a Generalsanierung already done counts as renovated
  space 13.1  living m2 6.1 (<=90 zero, >=150 full); estimated garden 7
              (plot - footprint; footprint ~ 60% of living m2; <=100 zero, >=600 full)
  storage 3.5 cellar named 3.5; other storage only (Dachboden, Abstellraum, Schuppen, Garage) 1.7
  5th room 3.5  rooms >= 5
  sauna 2.6
2026-12-23: owner favours locations near Bahnhof Tullnerfeld or Bahnhof Tulln an der Donau (friends live
  there; good train connections to Vienna) -> new "tulln_station" component 9, all other components
  scaled x0.91 (full-gut penalty -12 unchanged). Sum of maxima stays 100; cost stays the largest.
  tulln_station 9  straight-line (haversine) km from the listing's lat/lon to the nearer of
              Bahnhof Tullnerfeld (48.2945, 15.9960) and Bahnhof Tulln an der Donau (48.3274, 16.0648),
              OpenStreetMap station positions. Share of 9: <= 3 km 100%; 3-8 km -> 65%; 8-15 km -> 20%;
              15-20 km -> 0% (linear within each band); > 20 km or no coordinates 0%.
  cost 31     effective cost = all-in price + 1.5 x renovation midpoint + 10 years of
              operating costs (BK + heating). <= EUR 420k -> 31, >= EUR 700k -> 0, linear.
  commute 16.7  PT to the 8th district 10.3 (<=55 min full, >=110 min zero)
              car to the 21st district 6.4 (<=20 min full, >=55 min zero)
  ready 22.7  move-in readiness (see readiness())
  space 11.9  living m2 5.5 (<=90 zero, >=150 full); estimated garden 6.4
  storage 3.2 cellar named 3.2; other storage only 1.6
  5th room 3.2  rooms >= 5
  sauna 2.3
2026-12-24: owner adds Bahnhof Stockerau as a third favoured station, and sets the station component
  to 10 points: <= 5 km to the nearer of the three stations = 10; 5-20 km linear down to 0
  (10 x (20 - d) / 15); > 20 km or no coordinates = 0. Other components scaled x(90/91);
  full-gut penalty -12 unchanged. Sum of maxima stays 100; cost stays the largest.
  tulln_station 10  (component key kept for compatibility) km to the nearer of
              Bahnhof Tullnerfeld (48.2945, 15.9960), Bahnhof Tulln an der Donau (48.3274, 16.0648)
              and Bahnhof Stockerau (48.3827, 16.2126), OpenStreetMap station positions.
2026-12-24 (later): owner asked to respect the Danube -> km is now the DRIVING distance (OSRM)
  to the nearest of the three stations, cached in station_drive_cache.json (straight-line only as
  fallback when OSRM is unreachable). Curve and weights unchanged.
  cost 30.6 · commute 16.5 (PT 10.2 + car 6.3) · ready 22.5 · space 11.7 (living 5.4 + garden 6.3)
  storage 3.2 · 5th room 3.2 · sauna 2.3
Previous weights (2026-12-23, Tulln / Tullnerfeld only, 9 points):
  cost 31 · commute 16.7 (PT 10.3 + car 6.4) · ready 22.7 · space 11.9 (living 5.5 + garden 6.4)
  storage 3.2 · 5th room 3.2 · sauna 2.3 · tulln_station 9
Previous weights (2026-12-07 .. 2026-12-23):
  sauna 2.6
Penalties: rooms < 4 -> -25; rooms unknown -> -8; not a family-home type -> -15; full gut -12.
Condition-keyword fixes (2026-12-07): willhaben's "Bautyp Neubau" field is not a condition, so it no
  longer counts as move-in ready; "sehr gut" only counts when it describes the condition (Zustand
  sehr gut/gut, sehr guter Zustand), not e.g. "sehr gute Infrastruktur".

Renovation rule of thumb (EUR per m2 living area, estimate):
  schluesselfertig / turnkey                0 - 10k flat (minor works); 250 - 450 /m2 if the
                                            listing says parts are still roh / to be finished
  belagsfertig (floors, doors, paint, ...)  250 - 450 /m2
  rohbaufertig (interior completion)        1,100 - 1,700 /m2
  sanierungsbedarf (renovation needed)      500 - 1,000 /m2;  700 - 1,400 if "komplett/kernsanierung"
                                            or year built < 1960 or HWB F/G
  unknown finish, by year built / HWB class:
     (worse of year-built and HWB bucket wins)
     >= 2010 or HWB A++..B                   0 - 15k flat
     1990 - 2009 or HWB C                    80 - 250 /m2
     1970 - 1989 or HWB D/E                  250 - 600 /m2
     < 1970 or HWB F/G                       450 - 900 /m2
     nothing known                           150 - 500 /m2
  + oil heating (replacement expected)      15k - 25k
  Living area unknown -> 120 m2 assumed.
Operating costs (estimate): BK from the listing if given, else EUR 150/month assumed
  (Grundsteuer, water, sewage, waste, insurance). Heating kWh/year = HWB x living m2
  (HWB from class midpoint if only the letter is known, 180 if unknown) after
  renovation-free state; EUR 0.12/kWh for gas/oil/pellets/district/unknown,
  EUR 0.07/kWh for heat pumps (electricity / COP ~3.5).
Labels: Highly recommended = rooms >= 4, family home, not a full gut, not renovation-needed and not
  condition-unknown (2026-12-07), total-cost midpoint <= EUR 510k,
  PT <= 80 min or car <= 40 min, ranked by score, score >= 50, at most 8.
  If fewer than 3 qualify, the total-cost cap is relaxed in 20k steps up to 550k.
  Worth a look = score >= 55 (not HR). Not recommended = rest.
"""
import csv, io, json, os, re
import classify_heating as ch

here = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = os.path.join(here, "archive")
research = "/workspace/property-research"
PROPS_RE = re.compile(r"const PROPERTIES = (\[.*?\n\]);\n", re.S)
FAMILY = {"EFH", "DHH", "RH", "Reihenhaus", "Einfamilienhaus", "Bungalow", "Doppelhaushälfte", "Haus", "Villa"}
HWB_MID = {"A++": 15, "A+": 20, "A": 35, "B": 65, "C": 85, "D": 130, "E": 180, "F": 230, "G": 300}
FIELDS = ["fit_score", "fit_label", "fit_components", "rooms_ok", "rec_summary", "rec_strengths",
          "rec_weaknesses", "rec_opportunities", "reno_estimate_low", "reno_estimate_high",
          "total_cost_low", "total_cost_high", "operating_monthly_est", "operating_note",
          "has_cellar", "garden_est_m2", "move_in_readiness", "move_in_note", "fit_scored_at"]
MAX = {"cost": 30.6, "pt": 10.2, "drive": 6.3, "ready": 22.5, "living": 5.4, "garden": 6.3, "storage": 3.2, "room5": 3.2, "sauna": 2.3,
       "tulln_station": 10}
# 2026-12-23: proximity to Bahnhof Tullnerfeld / Bahnhof Tulln an der Donau (OpenStreetMap station coordinates)
# 2026-12-24: Bahnhof Stockerau added (OpenStreetMap station coordinates)
TULLN_STATIONS = {"Tullnerfeld": (48.2945, 15.9960), "Tulln an der Donau": (48.3274, 16.0648), "Stockerau": (48.3827, 16.2126)}
# 2026-12-24: full points within 5 km, linear down to 0 at 20 km
STATION_FULL_KM = 5.0
STATION_ZERO_KM = 20.0

def haversine_km(lat1, lon1, lat2, lon2):
    import math
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))

# 2026-12-24: owner asked for driving distance (respects the Danube: south-bank villages such as
# Hoeflein an der Donau / Altenberg / St. Andrae-Woerdern are ~5-7 km straight-line from Stockerau but
# ~14-24 km by road). Driving km come from the OSRM table API and are cached in station_drive_cache.json
# (key "lat,lon" rounded to 5 decimals -> {"km": driving km to the nearest station, "station": name}).
# Only coordinates missing from the cache are queried (batches of 50); if OSRM is unreachable the
# straight-line (haversine) distance is used for those and nothing is cached.
STATION_DRIVE_CACHE = os.path.join(here, "station_drive_cache.json")
_DRIVE_CACHE = None
_DRIVE_DIRTY = False

def _coord_key(lat, lon):
    return f"{lat:.5f},{lon:.5f}"

def _load_drive_cache():
    global _DRIVE_CACHE
    if _DRIVE_CACHE is None:
        try:
            _DRIVE_CACHE = json.load(open(STATION_DRIVE_CACHE, encoding="utf-8"))
        except (OSError, ValueError):
            _DRIVE_CACHE = {}
    return _DRIVE_CACHE

def _save_drive_cache():
    global _DRIVE_DIRTY
    if _DRIVE_DIRTY and _DRIVE_CACHE is not None:
        tmp = STATION_DRIVE_CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_DRIVE_CACHE, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write("\n")
        os.replace(tmp, STATION_DRIVE_CACHE)
        _DRIVE_DIRTY = False

def _osrm_drive_km(keys):
    """Query OSRM for uncached 'lat,lon' keys; returns {key: (km, station)} or {} on failure."""
    import urllib.request, time
    names = list(TULLN_STATIONS)
    out = {}
    for i in range(0, len(keys), 50):
        batch = keys[i:i + 50]
        coords = [f"{TULLN_STATIONS[n][1]},{TULLN_STATIONS[n][0]}" for n in names]
        coords += [f"{k.split(',')[1]},{k.split(',')[0]}" for k in batch]
        src = ";".join(str(len(names) + j) for j in range(len(batch)))
        url = ("https://router.project-osrm.org/table/v1/driving/" + ";".join(coords) +
               f"?annotations=distance&sources={src}&destinations=" + ";".join(str(j) for j in range(len(names))))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "property-watch-research/1.0"})
            d = json.load(urllib.request.urlopen(req, timeout=60))
            if d.get("code") != "Ok":
                raise ValueError(d.get("code"))
        except Exception as e:  # network error, rate limit, ...
            print(f"score_listings: OSRM unavailable ({e}); straight-line fallback for {len(keys) - len(out)} coordinate(s)")
            return out
        for j, k in enumerate(batch):
            row = d["distances"][j]
            vals = [(row[s], names[s]) for s in range(len(names)) if row[s] is not None]
            if vals:
                m, st = min(vals)
                out[k] = (round(m / 1000, 2), st)
        time.sleep(1.5)
    return out

def prefetch_station_drives(listings):
    """Fill the drive cache for every listing coordinate not cached yet (one OSRM pass)."""
    global _DRIVE_DIRTY
    cache = _load_drive_cache()
    missing = []
    for p in listings:
        try:
            k = _coord_key(float(p.get("lat")), float(p.get("lon")))
        except (TypeError, ValueError):
            continue
        if k not in cache and k not in missing:
            missing.append(k)
    if missing:
        for k, (km, st) in _osrm_drive_km(missing).items():
            cache[k] = {"km": km, "station": st}
            _DRIVE_DIRTY = True
        _save_drive_cache()

def station_distance(p):
    """(driving km to the nearest of the Tullnerfeld / Tulln / Stockerau stations, station name,
    'drive' or 'straight') or (None, None, None). Straight-line only if OSRM could not be reached."""
    try:
        lat, lon = float(p.get("lat")), float(p.get("lon"))
    except (TypeError, ValueError):
        return None, None, None
    cache = _load_drive_cache()
    k = _coord_key(lat, lon)
    if k not in cache:
        global _DRIVE_DIRTY
        got = _osrm_drive_km([k])
        if k in got:
            cache[k] = {"km": got[k][0], "station": got[k][1]}
            _DRIVE_DIRTY = True
            _save_drive_cache()
    if k in cache:
        return float(cache[k]["km"]), cache[k]["station"], "drive"
    best = min((haversine_km(lat, lon, a, b), n) for n, (a, b) in TULLN_STATIONS.items())
    return best[0], best[1], "straight"

def station_frac(km):
    if km is None or km >= STATION_ZERO_KM:
        return 0.0
    if km <= STATION_FULL_KM:
        return 1.0
    return (STATION_ZERO_KM - km) / (STATION_ZERO_KM - STATION_FULL_KM)

GUT_PENALTY = -12
# 2026-12-07: share of MAX['ready'] per readiness level (before: ready 1.0, minor .75, belagsfertig .5,
# partial .45, renovation .2, gut 0; "unknown" = level inferred only from year built / energy class)
READY_FRAC = {"ready": 1.0, "minor": 0.75, "belagsfertig": 0.45, "unknown": 0.35, "partial": 0.30,
              "renovation": 0.10, "gut": 0.0}
# 2026-12-07: the renovation estimate weighs 1.5x inside the *score's* cost component (not in the displayed estimates)
RENO_COST_MULT = 1.5
# readiness levels that can never be "Highly recommended"
HR_EXCLUDED_READINESS = {"gut", "renovation", "unknown"}

def lin(v, lo, hi, pts, invert=False):
    if v is None:
        return None
    f = (v - lo) / (hi - lo)
    f = max(0.0, min(1.0, f))
    return round(pts * (1 - f if invert else f), 1)

def num(v):
    if v is None or v == "":
        return None
    m = re.search(r"\d{4}", str(v)) if not isinstance(v, (int, float)) else None
    if isinstance(v, (int, float)):
        return v
    return int(m.group()) if m else None

def k(v):
    return f"€{round(v / 1000):,}k".replace(",", ".")

def hwb_letter(p):
    s = str(p.get("energy_hwb_class") or "").upper().replace("HWB", "").strip()
    m = re.match(r"A\+\+|A\+|[A-G]", s)
    return m.group() if m else None

def text_of(p):
    return ch.listing_text(p, ch.load_archive_html(p, ARCHIVE))

def cellar(text):
    t = text.lower()
    if re.search(r"kein(en)? keller|nicht unterkellert|ohne keller|keller: nein", t):
        neg = True
    else:
        neg = False
    if not neg and re.search(r"keller|unterkellert|souterrain", t):
        return "yes"
    if re.search(r"dachboden|abstellraum|schuppen|gerätehaus|geräteraum|lagerraum|garage", t):
        return "storage"
    return "no" if neg else "unknown"

def renovation(p, text):
    m2 = p.get("living_m2") or 120
    fs = p.get("finish_status") or "unknown"
    yb = num(p.get("year_built"))
    cls = hwb_letter(p)
    t = text.lower()
    cn = (str(p.get("condition_note") or "") + " " + str(p.get("finish_status_note") or "")).lower()
    if fs == "schluesselfertig" and re.search(r"\broh\b|fertigstellen|nicht fertig", cn):
        lo, hi, why = 250 * m2, 450 * m2, "turnkey in part, but listing says parts are unfinished (roh): €250–450/m²"
    elif fs == "schluesselfertig":
        lo, hi, why = 0, 10000, "turnkey: minor works only"
    elif fs == "belagsfertig":
        lo, hi, why = 250 * m2, 450 * m2, "belagsfertig: floors, doors, painting, fittings at €250–450/m²"
    elif fs == "rohbaufertig":
        lo, hi, why = 1100 * m2, 1700 * m2, "Rohbau: interior completion at €1,100–1,700/m²"
    elif fs == "sanierungsbedarf":
        heavy = re.search(r"komplett|kernsanier|generalsanier|abbruch", t) or (yb and yb < 1960) or cls in ("F", "G")
        if heavy:
            lo, hi, why = 700 * m2, 1400 * m2, "renovation needed, heavy (old/poor energy/complete): €700–1,400/m²"
        else:
            lo, hi, why = 500 * m2, 1000 * m2, "renovation needed: €500–1,000/m²"
    else:
        sev_y = None if not yb else (0 if yb >= 2010 else 1 if yb >= 1990 else 2 if yb >= 1970 else 3)
        sev_c = {"A++": 0, "A+": 0, "A": 0, "B": 0, "C": 1, "D": 2, "E": 2, "F": 3, "G": 3}.get(cls)
        sevs = [x for x in (sev_y, sev_c) if x is not None]
        sev = max(sevs) if sevs else None
        if sev == 0:
            lo, hi, why = 0, 15000, "recent/efficient: €0–15k"
        elif sev == 1:
            lo, hi, why = 80 * m2, 250 * m2, "1990–2009 or HWB C: refresh €80–250/m²"
        elif sev == 2:
            lo, hi, why = 250 * m2, 600 * m2, "1970–89 or HWB D/E: partial renovation €250–600/m²"
        elif sev == 3:
            lo, hi, why = 450 * m2, 900 * m2, "pre-1970 or HWB F/G: substantial renovation €450–900/m²"
        else:
            lo, hi, why = 150 * m2, 500 * m2, "condition unknown: €150–500/m²"
    if "Oil" in str(p.get("heating_tech") or "") and fs != "schluesselfertig":
        lo, hi, why = lo + 15000, hi + 25000, why + "; + €15–25k oil-heating replacement"
    r = lambda x: int(round(x / 5000.0) * 5000)
    return r(lo), r(hi), why

GUT_RE = re.compile(r"kernsanierung|generalsanierung|totalsanierung|komplettsanierung|abriss|abbruch|abreißen|abzureißen|"
                    r"bastler(hit|objekt|haus|traum)|handwerker(hit|objekt)|"
                    r"(komplett|vollständig|stark|total|grundlegend) (sanierungs|renovierungs)bed|"
                    r"(kern|general)sanierungsbed|desolat|baufällig|unbewohnbar")
# a Generalsanierung etc. that was already DONE is a plus, not a gut job
DONE_RE = re.compile(r"durchgeführt|wurde|wurden|erfolgte|erfolgt|nach (der |einer )?|abgeschlossen|fertiggestellt|"
                     r"\b(19|20)\d\d\b|im jahr|bereits|frisch")

def gut_match(cn, t):
    if re.search(r"\brohbau", cn):
        return "Rohbau (listing notes)"
    for m in GUT_RE.finditer(t):
        g = m.group()
        if re.match(r"(kern|general|total|komplett)sanierung$", g):
            ctx = t[max(0, m.start() - 70):m.end() + 70]
            if DONE_RE.search(ctx) and not re.search(r"potenzial|notwendig|erforderlich|nötig|empfohlen|bed(ü|ue)rftig", ctx):
                continue
        if g in ("abbruch", "abriss") and not re.search(r"abbruch(objekt|reif|haus)|abriss(objekt|reif|haus)|abriss (und|oder|/) ?neubau|"
                                                         r"abbruch (und|oder|/) ?neubau|zum abriss|zum abbruch", t[max(0, m.start() - 30):m.end() + 30]):
            continue
        return g
    return None

RENO_RE = re.compile(r"sanierungsbed|renovierungsbed|sanierungsfall|modernisierungsbed|renovierungsfall|zum renovieren|"
                     r"zum sanieren|sanierungsobjekt|renovierungsobjekt")
MINOR_RE = re.compile(r"neuer anstrich|ausmalen|kosmetisch|leichte(n)? renovierung|kleinere(n)? (arbeiten|renovierung)|"
                      r"bad (und|&) küche (erneuern|modernisieren)|küche (erneuern|modernisieren)|bad (erneuern|modernisieren)|"
                      r"gepflegt|guter zustand|gutem zustand|sehr gut/gut|sehr gute[nmr]? zustand")
# 2026-12-07: "neubau" removed - in archived willhaben pages it is the "Bautyp Neubau" field, not a condition
READY_RE = re.compile(r"neuwertig|erstbezug|schlüsselfertig|schluesselfertig|bezugsfertig|sofort beziehbar|"
                      r"bezugsbereit|einzugsbereit|saniert|renoviert|modernisiert|top[- ]zustand|neu errichtet")
ZUSTAND_GOOD_RE = re.compile(r"zustand (sehr gut/gut|gut)\b")

def readiness(p, text, reno_lo, reno_hi):
    """Move-in readiness level -> (level, fraction of MAX['ready'], short reason).
    Listing condition fields first, then description keywords, then year/HWB-based renovation estimate."""
    fs = str(p.get("finish_status") or "unknown").lower().replace("ü", "ue")
    cn = " ".join(str(p.get(x) or "") for x in ("condition_note", "finish_status_note", "title")).lower()
    t = (cn + " " + text.lower())
    m2 = p.get("living_m2") or 120
    mid_m2 = (reno_lo + reno_hi) / 2 / m2
    yb = num(p.get("year_built"))
    cls = hwb_letter(p)
    if fs == "rohbaufertig":
        return "gut", 0.0, "Rohbau"
    g = gut_match(cn, t)
    if g:
        return "gut", 0.0, g
    if fs.startswith("sanierungsbed"):
        return "renovation", 0.2, "listing: renovation needed"
    if fs in ("schluesselfertig", "bezugsfertig", "move_in_ready"):
        if re.search(r"\broh\b|fertigstellen|nicht fertig", cn):
            return "belagsfertig", 0.5, "turnkey in part, parts unfinished"
        return "ready", 1.0, fs.replace("ue", "ü")
    if fs == "belagsfertig":
        return "belagsfertig", 0.5, "belagsfertig"
    rm = RENO_RE.search(t)
    if rm:
        return "renovation", 0.2, rm.group()
    rd = ready_keyword(cn) or ready_keyword(t)
    if yb and yb >= 2010 or cls in ("A++", "A+", "A", "B"):
        return "ready", 1.0, f"built {yb}" if yb and yb >= 2010 else f"HWB {cls}"
    if rd and mid_m2 < 450:
        return "ready", 1.0, rd
    zg = ZUSTAND_GOOD_RE.search(t)
    mm = MINOR_RE.search(t)
    if mid_m2 < 450 and (zg or mm):
        return "minor", 0.75, "willhaben Zustand sehr gut/gut" if zg else mm.group()
    if rd:
        # says renovated/ready, but year/energy-based estimate is high (>= €450/m²): conflicting -> cautious
        return "unknown", 0.35, f"'{rd}' stated, but est. renovation ~€{round(mid_m2)}/m² (year/energy based)"
    if mid_m2 <= 500:
        return "unknown", 0.35, f"condition not stated (est. renovation ~€{round(mid_m2)}/m², year/energy based)"
    return "renovation", 0.2, f"est. renovation ~€{round(mid_m2)}/m² (old/poor energy; condition not stated)"

NEG_SANIERT_RE = re.compile(r"(nicht|kaum|wenig|unsaniert)\s+(thermisch\s+)?$|teil-?$")

def ready_keyword(text):
    """First READY_RE hit that is not negated ("nicht saniert", "teilsaniert")."""
    for m in READY_RE.finditer(text):
        before = text[max(0, m.start() - 25):m.start()]
        if m.group() in ("saniert", "renoviert", "modernisiert") and NEG_SANIERT_RE.search(before):
            continue
        return m.group()
    return None

def operating(p):
    m2 = p.get("living_m2") or 120
    cls = hwb_letter(p)
    hwb = p.get("energy_hwb_value") or HWB_MID.get(cls) or 180
    tech = str(p.get("heating_tech") or "")
    rate = 0.07 if "heat pump" in tech.lower() or "Geothermal" in tech else 0.12
    heat = hwb * m2 * rate / 12
    bk = p.get("betriebskosten_monat_eur")
    bk_known = bk is not None
    bkv = bk if bk_known else 150
    total = round(bkv + heat)
    note = (f"Est. ~€{total}/month: BK €{round(bkv)} ({'listing' if bk_known else 'assumed, not in listing'})"
            f" + heating ~€{round(heat)} (HWB {round(hwb)}{'' if p.get('energy_hwb_value') else (' from class ' + cls if cls else ' assumed')},"
            f" {tech or 'heating unknown'}). Estimate.")
    return total, note

def score_one(p):
    text = text_of(p)
    rooms = p.get("rooms")
    try:
        rooms = int(float(rooms)) if rooms not in (None, "") else None
    except (TypeError, ValueError):
        rooms = None
    typ = str(p.get("type") or "")
    family = typ in FAMILY
    lo, hi, why = renovation(p, text)
    allin = p.get("all_in_price_eur") or (p.get("price_eur") or 0) * 1.1
    tlo, thi = int(allin + lo), int(allin + hi)
    op, opnote = operating(p)
    reno_mid = (lo + hi) / 2
    eff = allin + reno_mid + op * 120                      # displayed-style effective cost (unchanged)
    eff_score = allin + reno_mid * RENO_COST_MULT + op * 120  # score only: renovation weighs 1.5x (2026-12-07)
    comp = {}
    comp["cost"] = lin(eff_score, 420000, 700000, MAX["cost"], invert=True)
    pt, dr = p.get("pt_lange_gasse_min"), p.get("drive_anton_boeck_min")
    comp["pt"] = lin(pt, 55, 110, MAX["pt"], invert=True) if pt is not None else round(MAX["pt"] * 0.3, 1)
    comp["drive"] = lin(dr, 20, 55, MAX["drive"], invert=True) if dr is not None else round(MAX["drive"] * 0.3, 1)
    lm = p.get("living_m2")
    comp["living"] = lin(lm, 90, 150, MAX["living"]) if lm else 0.0
    plot = p.get("plot_m2")
    garden = None
    if p.get("has_garden") is False:
        garden = 0
    elif plot:
        garden = max(0, int(plot - (lm or 120) * 0.6))
    comp["garden"] = lin(garden, 100, 600, MAX["garden"]) if garden is not None else 1.0
    c = cellar(text)
    comp["storage"] = {"yes": MAX["storage"], "storage": round(MAX["storage"] / 2, 1)}.get(c, 0)
    rlev, rfrac, rwhy = readiness(p, text, lo, hi)
    comp["ready"] = round(MAX["ready"] * READY_FRAC.get(rlev, rfrac), 1)
    comp["room5"] = MAX["room5"] if rooms and rooms >= 5 else 0
    comp["sauna"] = MAX["sauna"] if p.get("has_sauna") else 0
    st_km, st_name, st_kind = station_distance(p)
    comp["tulln_station"] = round(MAX["tulln_station"] * station_frac(st_km), 1)
    pen = 0
    if rooms is None:
        pen -= 8
    elif rooms < 4:
        pen -= 25
    if not family:
        pen -= 15
    if rlev == "gut":
        pen += GUT_PENALTY
    comp["penalty"] = pen
    score = max(0, min(100, round(sum(comp.values()))))
    rooms_ok = None if rooms is None else rooms >= 4

    S, W, O = [], [], []
    if eff <= 520000: S.append(f"Low overall cost (est. {k(tlo)}–{k(thi)} incl. renovation)")
    elif tlo > 550000: W.append(f"High overall cost (est. {k(tlo)}–{k(thi)} incl. renovation)")
    if pt is not None and pt <= 65: S.append(f"Good public transport to the 8th district ({pt} min)")
    elif pt is not None and pt > 90: W.append(f"Long public-transport commute to the 8th district ({pt} min)")
    if dr is not None and dr <= 30: S.append(f"Short drive to the 21st district ({dr} min)")
    elif dr is not None and dr > 45: W.append(f"Long drive to the 21st district ({dr} min)")
    if rooms is None: W.append("Room count unknown — check before viewing")
    elif rooms < 4: W.append(f"Only {rooms} rooms — fails the 4-room need")
    elif rooms >= 5: S.append(f"{rooms} rooms: one spare for guests/office")
    else: S.append("4 rooms: meets the parents/boys/girls need")
    if lm and lm >= 140: S.append(f"Spacious ({round(lm)} m² living)")
    elif lm and lm < 100: W.append(f"Small living area ({round(lm)} m²)")
    elif not lm: W.append("Living area unknown")
    if garden is None: W.append("Garden size unknown")
    elif garden >= 450: S.append(f"Large garden (est. ~{garden} m²)")
    elif garden < 150: W.append(f"Little garden (est. ~{garden} m²)")
    if c == "yes": S.append("Cellar mentioned")
    elif c == "storage": S.append("Some storage (no cellar named)")
    elif c == "no": W.append("No cellar")
    else: W.append("Cellar unknown")
    if p.get("has_sauna"): S.append("Sauna")
    if st_km is not None and st_km <= 5:
        S.append(f"Near Bahnhof {st_name} (~{st_km:.1f} km{' drive' if st_kind == 'drive' else ''})")
    elif st_km is not None and st_km <= 12:
        S.append(f"Short drive to Bahnhof {st_name} (~{st_km:.1f} km{' drive' if st_kind == 'drive' else ''})")
    if not family: W.append(f"Type {typ or 'unknown'} is not a plain family home")
    if rlev == "ready": S.append(f"Move-in ready ({rwhy})")
    elif rlev == "minor": S.append(f"Close to move-in ready: minor updates only ({rwhy})")
    elif rlev == "renovation": W.append(f"Renovation needed before moving in ({rwhy})")
    elif rlev == "gut": W.append(f"Full gut / complete renovation ({rwhy}): long and costly before moving in")
    elif rlev == "belagsfertig": W.append("Belagsfertig: floors, doors and fittings still to do")
    elif rlev == "unknown": W.append(f"Condition not stated — treated cautiously ({rwhy})")
    if "Oil" in str(p.get("heating_tech") or ""): W.append("Oil heating: replacement expected")
    if p.get("seller_type") == "private": O.append("Private seller: no buyer commission")
    if p.get("price_change_eur") is not None and p["price_change_eur"] < 0:
        O.append(f"Price already cut by {k(-p['price_change_eur'])}: seller may negotiate")
    if p.get("finish_status") in ("sanierungsbedarf",) or lo >= 50000:
        O.append("Renovate to own taste; NÖ/federal renovation subsidies (e.g. Sanierungsbonus, heating replacement) may reduce cost")
    if p.get("finish_status") == "belagsfertig": O.append("Choose own floors/finishes")
    if garden and garden >= 600: O.append("Big plot: room for play area, garden shed or extension")
    if c == "yes" and (rooms or 0) == 4: O.append("Cellar could take an office/hobby room")
    if not O: O.append("Negotiate on price; check BK and heating bills")

    return {
        "fit_score": score, "fit_components": comp, "rooms_ok": rooms_ok,
        "rec_strengths": S, "rec_weaknesses": W, "rec_opportunities": O,
        "reno_estimate_low": lo, "reno_estimate_high": hi, "reno_basis": why,
        "total_cost_low": tlo, "total_cost_high": thi,
        "operating_monthly_est": op, "operating_note": opnote,
        "has_cellar": c, "garden_est_m2": garden,
        "move_in_readiness": rlev, "move_in_note": rwhy,
        "_eff": eff, "_family": family, "_pt": pt, "_dr": dr,
    }

def label_all(arr):
    prefetch_station_drives(arr)
    res = {}
    for p in arr:
        if (p.get("listing_status") or "active") == "active" and p.get("category") != "sold":
            res[p["id"]] = score_one(p)
    def eligible(r, cap):
        mid = (r["total_cost_low"] + r["total_cost_high"]) / 2
        com = (r["_pt"] is not None and r["_pt"] <= 80) or (r["_dr"] is not None and r["_dr"] <= 40)
        return (r["rooms_ok"] is True and r["_family"] and mid <= cap and com and r["fit_score"] >= 50
                and r["move_in_readiness"] not in HR_EXCLUDED_READINESS)
    cap = 510000
    while True:
        hr = sorted([i for i, r in res.items() if eligible(r, cap)], key=lambda i: -res[i]["fit_score"])[:8]
        if len(hr) >= 3 or cap >= 550000:
            break
        cap += 20000
    for i, r in res.items():
        r["fit_label"] = "Highly recommended" if i in hr else ("Worth a look" if r["fit_score"] >= 55 else "Not recommended")
        lab = r["fit_label"]
        lead = {"Highly recommended": "Top family fit", "Worth a look": "Possible fit", "Not recommended": "Weak fit"}[lab]
        why = "; ".join((r["rec_strengths"][:2] + r["rec_weaknesses"][:1])) or "limited data"
        r["rec_summary"] = f"{lead} ({r['fit_score']}/100): {why}."
        r["rec_basis_cap"] = cap
    return res

def apply(arr, res):
    stamp = None
    for p in arr:
        r = res.get(p.get("id"))
        for f in FIELDS + ["reno_basis"]:
            p.pop(f, None)
        if not r:
            continue
        for f in FIELDS + ["reno_basis"]:
            if f in r:
                p[f] = r[f]

def do_html(path, res):
    if not os.path.exists(path):
        return None
    s = open(path, encoding="utf-8").read()
    m = PROPS_RE.search(s)
    if not m:
        raise SystemExit(f"{path}: const PROPERTIES not found")
    arr = json.loads(m.group(1))
    apply(arr, res)
    out = s[:m.start(1)] + json.dumps(arr, indent=2, ensure_ascii=False) + s[m.end(1):]
    if not re.search(r"\n\];\nconst BUDGET = 450000;", out):
        raise SystemExit(f"{path}: refusing to write – const BUDGET must follow PROPERTIES")
    open(path, "w", encoding="utf-8").write(out)
    return arr

def do_json(path, res):
    if not os.path.exists(path):
        return
    raw = open(path, encoding="utf-8").read()
    data = json.loads(raw)
    lst = data if isinstance(data, list) else data.get("properties", [])
    apply(lst, res)
    open(path, "w", encoding="utf-8").write(json.dumps(data, indent=2, ensure_ascii=False) + ("\n" if raw.endswith("\n") else ""))

def cell(v):
    if v is None: return ""
    if isinstance(v, list): return " | ".join(v)
    if isinstance(v, dict): return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    return str(v)

def do_csv(path, res):
    if not os.path.exists(path):
        return
    raw = open(path, encoding="utf-8", newline="").read()
    rd = csv.DictReader(io.StringIO(raw))
    rows = list(rd)
    cols = [c for c in rd.fieldnames if c not in FIELDS + ["reno_basis"]] + FIELDS + ["reno_basis"]
    for r in rows:
        x = res.get(r.get("id")) or {}
        for f in FIELDS + ["reno_basis"]:
            r[f] = cell(x.get(f))
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=cols, lineterminator="\r\n" if "\r\n" in raw else "\n")
    w.writeheader(); w.writerows(rows)
    open(path, "w", encoding="utf-8", newline="").write(out.getvalue())

def main():
    s = open(os.path.join(here, "index.html"), encoding="utf-8").read()
    arr = json.loads(PROPS_RE.search(s).group(1))
    res = label_all(arr)
    from datetime import datetime
    from zoneinfo import ZoneInfo
    day = datetime.now(ZoneInfo("Europe/Vienna")).strftime("%Y-%m-%d")
    for r in res.values():
        r["fit_scored_at"] = day
    do_html(os.path.join(here, "index.html"), res)
    do_html(os.path.join(research, "dashboard.html"), res)
    do_json(os.path.join(here, "properties.json"), res)
    do_json(os.path.join(research, "properties.json"), res)
    do_csv(os.path.join(here, "properties.csv"), res)
    do_csv(os.path.join(research, "properties.csv"), res)
    from collections import Counter
    print("score_listings:", dict(Counter(r["fit_label"] for r in res.values())), "cap", next(iter(res.values()))["rec_basis_cap"] if res else None)

if __name__ == "__main__":
    main()
