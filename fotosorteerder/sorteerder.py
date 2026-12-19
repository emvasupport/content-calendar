"""Kern van de Fotosorteerder.

Alles gebeurt lokaal op de eigen computer: geen internet, geen AI, geen upload.
Het programma leest alleen de gegevens die al in de bestanden zitten
(opnamedatum, toestel, GPS) en kopieert de foto's naar een nette mappenstructuur.
"""

import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import struct
import sys
from collections import Counter, defaultdict

from PIL import Image

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # zonder HEIC-ondersteuning werkt de rest gewoon
    pass

FOTO_EXT = {".jpg", ".jpeg", ".heic", ".heif", ".png", ".gif", ".webp", ".tif", ".tiff", ".dng", ".bmp"}
VIDEO_EXT = {".mov", ".mp4", ".m4v", ".3gp", ".avi", ".mkv"}
NEGEER_NAMEN = {"thumbs.db", "desktop.ini", ".ds_store"}

MAANDEN = ["Januari", "Februari", "Maart", "April", "Mei", "Juni", "Juli",
           "Augustus", "September", "Oktober", "November", "December"]

LANDEN = {
    "NL": "Nederland", "BE": "België", "DE": "Duitsland", "FR": "Frankrijk", "ES": "Spanje",
    "IT": "Italië", "PT": "Portugal", "GB": "Engeland", "TR": "Turkije", "GR": "Griekenland",
    "AT": "Oostenrijk", "CH": "Zwitserland", "US": "Amerika", "MA": "Marokko", "EG": "Egypte",
    "AE": "Dubai", "HR": "Kroatië", "LU": "Luxemburg", "DK": "Denemarken", "CY": "Cyprus",
}

DATA_MAP = "_Fotosorteerder gegevens"
RAPPORT = "Rapport fotosorteerder.html"

THUIS_KM = 40          # verder dan dit van huis telt als uitje of reis
MIN_BESTANDEN_UITJE = 8


def bron_pad(relatief):
    """Pad naar meegeleverde bestanden, ook binnen het .exe-bestand."""
    basis = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(basis, relatief)


# ---------------------------------------------------------------- gegevens lezen

class Bestand:
    __slots__ = ("pad", "map", "naam", "stam", "ext", "grootte", "mtime", "soort",
                 "datum", "datum_bron", "subsec", "toestel", "gps", "sleutel", "doel", "reden")

    def __init__(self, pad):
        self.pad = pad
        self.map, self.naam = os.path.split(pad)
        self.stam, ext = os.path.splitext(self.naam)
        self.ext = ext.lower()
        st = os.stat(pad)
        self.grootte = st.st_size
        self.mtime = st.st_mtime
        self.soort = "video" if self.ext in VIDEO_EXT else "foto"
        self.datum = None
        self.datum_bron = None
        self.subsec = None
        self.toestel = None
        self.gps = None
        self.sleutel = None
        self.doel = None
        self.reden = None


def _getal(v):
    try:
        return float(v)
    except Exception:
        try:
            return v[0] / v[1]
        except Exception:
            return None


def _gps_uit_exif(g):
    try:
        def graden(waarde, ref):
            d, m, s = (_getal(x) for x in waarde)
            uit = d + m / 60 + s / 3600
            return -uit if ref in ("S", "W") else uit
        lat = graden(g[2], g.get(1, "N"))
        lon = graden(g[4], g.get(3, "E"))
        if abs(lat) < 0.001 and abs(lon) < 0.001:
            return None
        return (lat, lon)
    except Exception:
        return None


def _exif_datum(tekst):
    if not tekst:
        return None
    try:
        return dt.datetime.strptime(str(tekst).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        return None


def lees_foto(b):
    try:
        with Image.open(b.pad) as im:
            exif = im.getexif()
            extra = exif.get_ifd(0x8769)
            b.datum = _exif_datum(extra.get(36867) or extra.get(36868) or exif.get(306))
            if b.datum:
                b.datum_bron = "exif"
            b.subsec = extra.get(37521)
            merk, model = exif.get(271), exif.get(272)
            if model:
                b.toestel = f"{merk or ''} {model}".strip()
            b.gps = _gps_uit_exif(exif.get_ifd(0x8825))
            opmerking = extra.get(37510)
            if isinstance(opmerking, bytes):
                opmerking = opmerking.decode("latin-1", "ignore")
            if opmerking and "screenshot" in str(opmerking).lower():
                b.reden = "screenshot"
    except Exception:
        pass


def lees_video(b):
    """Zoekt de opnametijd in het 'mvhd'-blok van MOV/MP4-bestanden."""
    try:
        with open(b.pad, "rb") as f:
            def zoek(start, eind, pad):
                pos = start
                while pos + 8 <= eind:
                    f.seek(pos)
                    kop = f.read(8)
                    if len(kop) < 8:
                        return None
                    grootte, soort = struct.unpack(">I4s", kop)
                    kop_len = 8
                    if grootte == 1:
                        grootte = struct.unpack(">Q", f.read(8))[0]
                        kop_len = 16
                    elif grootte == 0:
                        grootte = eind - pos
                    if grootte < kop_len:
                        return None
                    if soort == pad[0]:
                        if len(pad) == 1:
                            return pos + kop_len
                        return zoek(pos + kop_len, pos + grootte, pad[1:])
                    pos += grootte
                return None

            eind = os.path.getsize(b.pad)
            plek = zoek(0, eind, [b"moov", b"mvhd"])
            if plek is None:
                return
            f.seek(plek)
            versie = f.read(1)[0]
            f.read(3)
            sec = struct.unpack(">Q", f.read(8))[0] if versie == 1 else struct.unpack(">I", f.read(4))[0]
            if sec > 0:
                d = dt.datetime.fromtimestamp(sec - 2082844800)
                if 1990 < d.year <= dt.datetime.now().year + 1:
                    b.datum, b.datum_bron = d, "video"
    except Exception:
        pass


NAAM_DATUM = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d{3})")


def datum_uit_naam(naam):
    m = NAAM_DATUM.search(naam)
    if not m:
        return None
    try:
        d = dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 12, 0)
        return d if d.year <= dt.datetime.now().year else None
    except ValueError:
        return None


def bepaal_soort(b):
    naam = b.naam.lower()
    if re.search(r"-wa\d{3,}", naam) or "whatsapp" in b.pad.lower():
        return "whatsapp"
    if b.reden == "screenshot" or any(w in naam for w in ("screenshot", "schermafbeelding", "screen shot", "schermopname")):
        return "screenshot"
    if b.soort == "video":
        return "video"
    if b.ext == ".png" and not b.toestel:
        return "screenshot"
    return "foto"


def snelle_sleutel(pad, grootte):
    """Vingerafdruk van begin en eind van het bestand plus de grootte."""
    h = hashlib.sha1()
    blok = 1 << 20
    with open(pad, "rb") as f:
        h.update(f.read(blok))
        if grootte > 2 * blok:
            f.seek(-blok, os.SEEK_END)
            h.update(f.read(blok))
    return f"{grootte}-{h.hexdigest()}"


def volle_hash(pad):
    h = hashlib.sha256()
    with open(pad, "rb") as f:
        for stuk in iter(lambda: f.read(1 << 22), b""):
            h.update(stuk)
    return h.hexdigest()


# ---------------------------------------------------------------- plaatsnamen (offline)

class Plaatsen:
    def __init__(self):
        self.raster = defaultdict(list)
        pad = bron_pad("plaatsen.csv")
        if not os.path.exists(pad):
            return
        with open(pad, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                lat, lon = float(r["lat"]), float(r["lon"])
                self.raster[(math.floor(lat), math.floor(lon))].append(
                    (lat, lon, r["name"], r["cc"], int(r.get("pop") or 0)))

    def zoek(self, lat, lon):
        """Dichtstbijzijnde plaats; ligt er een grotere plaats binnen 10 km, dan die
        (zodat je 'Barcelona' krijgt en niet de naam van een wijk)."""
        kandidaten = []
        for dl in (-1, 0, 1):
            for dn in (-1, 0, 1):
                for p in self.raster.get((math.floor(lat) + dl, math.floor(lon) + dn), ()):
                    kandidaten.append((km(lat, lon, p[0], p[1]), p))
        if not kandidaten:
            return (None, None)
        dichtst = min(kandidaten, key=lambda k: k[0])
        straal = max(10, dichtst[0] * 1.5)
        groot = max((k for k in kandidaten if k[0] <= straal), key=lambda k: k[1][4])
        return (groot[1][2], groot[1][3])


def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = 0.5 - math.cos((lat2 - lat1) * p) / 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * (1 - math.cos((lon2 - lon1) * p)) / 2
    return 12742 * math.asin(math.sqrt(max(0.0, a)))


# ---------------------------------------------------------------- het sorteren

def veilige_naam(t):
    return re.sub(r'[<>:"/\\|?*]', "", t).strip(" .")


def maandmap(d):
    return os.path.join(str(d.year), f"{d.month:02d} {MAANDEN[d.month - 1]}")


class Sorteerder:
    def __init__(self, bronnen, doel, opties, melding=print, voortgang=lambda f, t: None, stop=lambda: False):
        self.bronnen = [os.path.abspath(b) for b in bronnen]
        self.doel = os.path.abspath(doel)
        self.opties = opties
        self.melding = melding
        self.voortgang = voortgang
        self.stop = stop
        self.bestanden = []
        self.dubbel = []          # (bestand, origineel, soort)
        self.al_gedaan = 0
        self.fouten = []
        self.uitjes = []

    # stap 1
    def scan(self):
        self.melding("Mappen doorzoeken...")
        data_map = os.path.join(self.doel, "")
        for bron in self.bronnen:
            for wortel, mappen, namen in os.walk(bron):
                if os.path.join(os.path.abspath(wortel), "").startswith(data_map):
                    mappen[:] = []
                    continue
                mappen[:] = [m for m in mappen if not m.startswith(".")]
                for n in namen:
                    if n.lower() in NEGEER_NAMEN or n.startswith("._"):
                        continue
                    ext = os.path.splitext(n)[1].lower()
                    if ext in FOTO_EXT or ext in VIDEO_EXT:
                        try:
                            self.bestanden.append(Bestand(os.path.join(wortel, n)))
                        except OSError as e:
                            self.fouten.append((os.path.join(wortel, n), str(e)))
        self.melding(f"{len(self.bestanden)} foto's en video's gevonden.")

    # stap 2
    def lees(self):
        self.melding("Datums en plekken uitlezen (dit duurt even)...")
        totaal = len(self.bestanden)
        for i, b in enumerate(self.bestanden):
            if self.stop():
                return
            if b.soort == "video":
                lees_video(b)
            else:
                lees_foto(b)
            if not b.datum:
                d = datum_uit_naam(b.naam)
                if d:
                    b.datum, b.datum_bron = d, "naam"
            b.soort = bepaal_soort(b)
            try:
                b.sleutel = snelle_sleutel(b.pad, b.grootte)
            except OSError as e:
                self.fouten.append((b.pad, str(e)))
            if i % 25 == 0:
                self.voortgang(i, totaal)
        self.bestanden = [b for b in self.bestanden if b.sleutel]
        self.voortgang(totaal, totaal)

    # stap 3
    def dubbelen(self):
        self.melding("Dubbele foto's zoeken...")
        index = self._lees_index()
        uniek, per_sleutel = [], {}
        # volgorde: eerst bronnen in de opgegeven volgorde, binnen een bron op pad
        for b in sorted(self.bestanden, key=lambda x: (self._bron_nr(x.pad), x.pad.lower())):
            if b.sleutel in index:
                self.al_gedaan += 1
                continue
            eerder = per_sleutel.get(b.sleutel)
            if eerder and volle_hash(eerder.pad) == volle_hash(b.pad):
                self.dubbel.append((b, eerder, "precies dezelfde foto"))
                continue
            per_sleutel.setdefault(b.sleutel, b)
            uniek.append(b)

        if self.opties.get("formaat_dubbel", True):
            # IMG_1234.HEIC en IMG_1234.JPG van hetzelfde moment: grootste houden
            groepen = defaultdict(list)
            for b in uniek:
                if b.soort == "foto" and b.datum_bron == "exif" and b.subsec and b.toestel:
                    groepen[(b.stam.lower(), b.datum, str(b.subsec), b.toestel)].append(b)
            weg = set()
            for groep in groepen.values():
                if len(groep) > 1 and len({g.ext for g in groep}) > 1:
                    groep.sort(key=lambda g: -g.grootte)
                    for g in groep[1:]:
                        weg.add(id(g))
                        self.dubbel.append((g, groep[0], "zelfde foto in ander formaat"))
            uniek = [b for b in uniek if id(b) not in weg]
        self.bestanden = uniek
        self.melding(f"{len(self.dubbel)} dubbele gevonden, {self.al_gedaan} waren al eerder gesorteerd.")

    def _bron_nr(self, pad):
        for i, b in enumerate(self.bronnen):
            if pad.startswith(os.path.join(b, "")):
                return i
        return 99

    # stap 4
    def uitjes_zoeken(self):
        if not self.opties.get("uitjes", True):
            return {}
        met_gps = [b for b in self.bestanden if b.gps and b.datum and b.soort in ("foto", "video")]
        if len(met_gps) < 5:
            return {}
        self.melding("Uitjes en reizen herkennen...")
        # thuis = de plek waar op de meeste verschillende dagen foto's zijn gemaakt
        dagen_per_vak = defaultdict(set)
        punten_per_vak = defaultdict(list)
        for b in met_gps:
            vak = (round(b.gps[0] * 5), round(b.gps[1] * 5))
            dagen_per_vak[vak].add(b.datum.date())
            punten_per_vak[vak].append(b.gps)
        thuisvak = max(dagen_per_vak, key=lambda v: len(dagen_per_vak[v]))
        pts = punten_per_vak[thuisvak]
        thuis = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

        plaatsen = Plaatsen()
        per_dag = defaultdict(list)
        for b in met_gps:
            per_dag[b.datum.date()].append(b)
        weg_dagen = {}
        for dag, lijst in per_dag.items():
            ver = [b for b in lijst if km(thuis[0], thuis[1], *b.gps) > THUIS_KM]
            if len(ver) * 2 > len(lijst):
                namen = Counter(plaatsen.zoek(*b.gps) for b in ver[:200])
                weg_dagen[dag] = namen
        thuisland = plaatsen.zoek(*thuis)[1]

        # aaneengesloten dagen (max 1 dag gat) worden één reis
        reizen, huidig = [], []
        for dag in sorted(weg_dagen):
            if huidig and (dag - huidig[-1]).days > 2:
                reizen.append(huidig)
                huidig = []
            huidig.append(dag)
        if huidig:
            reizen.append(huidig)

        per_datum = defaultdict(int)
        for b in self.bestanden:
            if b.datum and b.soort in ("foto", "video"):
                per_datum[b.datum.date()] += 1

        dag_naar_map = {}
        for reis in reizen:
            begin, eind = reis[0], reis[-1]
            alle_dagen = [begin + dt.timedelta(days=i) for i in range((eind - begin).days + 1)]
            aantal = sum(per_datum[d] for d in alle_dagen)
            if aantal < MIN_BESTANDEN_UITJE:
                continue
            namen = Counter()
            for d in reis:
                namen.update(weg_dagen[d])
            (plaats, land), _ = namen.most_common(1)[0]
            naam = plaats or "Onderweg"
            if land and land != thuisland:
                landnaam = LANDEN.get(land, land)
                if landnaam not in naam:
                    naam = f"{naam}, {landnaam}"
            duur = len(alle_dagen)
            titel = f"{begin.isoformat()} {naam}" + (f" ({duur} dagen)" if duur > 1 else "")
            map_ = os.path.join(maandmap(dt.datetime.combine(begin, dt.time())), veilige_naam(titel))
            self.uitjes.append((titel, aantal))
            for d in alle_dagen:
                dag_naar_map[d] = map_
        self.melding(f"{len(self.uitjes)} uitjes en reizen herkend.")
        return dag_naar_map

    # stap 5
    def indelen(self):
        dag_naar_map = self.uitjes_zoeken()
        foto_map_per_stam = {}
        live_videos = []
        foto_stammen = {(b.map, b.stam.lower()) for b in self.bestanden if b.soort == "foto"}
        for b in self.bestanden:
            if b.soort == "video" and (b.map, b.stam.lower()) in foto_stammen:
                live_videos.append(b)
                continue
            d = b.datum
            if b.soort in ("screenshot", "whatsapp"):
                d = d or dt.datetime.fromtimestamp(b.mtime)
                hoofd = "Screenshots" if b.soort == "screenshot" else "WhatsApp"
                b.doel = os.path.join(hoofd, str(d.year))
            elif not d:
                b.doel = "Zonder datum"
            elif d.date() in dag_naar_map:
                b.doel = os.path.join("Foto's", dag_naar_map[d.date()])
            elif b.soort == "video":
                b.doel = os.path.join("Video's", maandmap(d))
            else:
                b.doel = os.path.join("Foto's", maandmap(d))
            if b.soort == "foto":
                foto_map_per_stam[(b.map, b.stam.lower())] = b.doel
        # Live Photo-filmpjes blijven naast hun foto
        for b in live_videos:
            b.doel = foto_map_per_stam.get((b.map, b.stam.lower()), "Zonder datum")
            b.soort = "livephoto"

    # stap 6
    def kopieer(self):
        nodig = sum(b.grootte for b in self.bestanden)
        os.makedirs(self.doel, exist_ok=True)
        vrij = shutil.disk_usage(self.doel).free
        if nodig > vrij * 0.95:
            raise RuntimeError(f"Niet genoeg ruimte: nodig {gb(nodig)}, vrij {gb(vrij)}. Kies een andere doelmap of maak ruimte vrij.")
        self.melding(f"Kopiëren: {len(self.bestanden)} bestanden ({gb(nodig)})...")
        index = self._lees_index()
        log_regels = []
        totaal = len(self.bestanden)
        for i, b in enumerate(self.bestanden):
            if self.stop():
                self.melding("Gestopt. Wat al gekopieerd is, blijft staan en wordt de volgende keer overgeslagen.")
                break
            map_ = os.path.join(self.doel, b.doel)
            os.makedirs(map_, exist_ok=True)
            doel = os.path.join(map_, b.naam)
            n = 2
            while os.path.exists(doel):
                doel = os.path.join(map_, f"{b.stam} ({n}){b.ext}")
                n += 1
            try:
                shutil.copy2(b.pad, doel)
                index[b.sleutel] = os.path.relpath(doel, self.doel)
                log_regels.append((b.pad, doel, b.soort))
            except OSError as e:
                self.fouten.append((b.pad, str(e)))
            if i % 20 == 0:
                self.voortgang(i, totaal)
                if i % 500 == 0:
                    self._schrijf_index(index)
        self.voortgang(totaal, totaal)
        # dubbelen onthouden, zodat ze de volgende keer niet alsnog worden gekopieerd
        for b, orig, _ in self.dubbel:
            if orig.sleutel in index:
                index[b.sleutel] = index[orig.sleutel]
        self._schrijf_index(index)
        self._schrijf_log(log_regels)

    # ------------------------------------------------------------ hulpjes

    def _index_pad(self):
        return os.path.join(self.doel, DATA_MAP, "index.json")

    def _lees_index(self):
        try:
            with open(self._index_pad(), encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _schrijf_index(self, index):
        os.makedirs(os.path.dirname(self._index_pad()), exist_ok=True)
        tmp = self._index_pad() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(index, f)
        os.replace(tmp, self._index_pad())

    def _schrijf_log(self, regels):
        stempel = dt.datetime.now().strftime("%Y-%m-%d %H%M")
        pad = os.path.join(self.doel, DATA_MAP, f"logboek {stempel}.csv")
        with open(pad, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["origineel", "kopie", "soort"])
            w.writerows(regels)
            for b, orig, reden in self.dubbel:
                w.writerow([b.pad, f"overgeslagen: {reden} als {orig.pad}", "dubbel"])

    def rapport(self, proef):
        tel = Counter(b.soort for b in self.bestanden)
        zonder = sum(1 for b in self.bestanden if b.doel == "Zonder datum")
        regels = [
            ("Foto's", tel["foto"]), ("Video's", tel["video"]), ("Live Photo-filmpjes", tel["livephoto"]),
            ("Screenshots", tel["screenshot"]), ("WhatsApp", tel["whatsapp"]),
            ("Zonder datum", zonder), ("Dubbel, overgeslagen", len(self.dubbel)),
            ("Al eerder gesorteerd", self.al_gedaan), ("Niet te lezen", len(self.fouten)),
        ]
        def e(t):
            return str(t).replace("&", "&amp;").replace("<", "&lt;")
        kop = "Proefronde: er is nog niets gekopieerd" if proef else "Klaar met sorteren"
        html = [f"""<!DOCTYPE html><html lang="nl"><meta charset="utf-8"><title>Rapport fotosorteerder</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:860px;margin:40px auto;padding:0 20px;color:#222}}
table{{border-collapse:collapse;width:100%;margin:12px 0 28px}}td,th{{padding:6px 10px;border-bottom:1px solid #e4e4e4;text-align:left;font-size:14px}}
td.n{{text-align:right;font-variant-numeric:tabular-nums}}h1{{font-size:24px}}h2{{font-size:18px;margin-top:32px}}small{{color:#777}}</style>
<h1>{kop}</h1><p><small>{dt.datetime.now():%d-%m-%Y %H:%M} · doelmap: {e(self.doel)}</small></p><table>"""]
        html += [f"<tr><td>{a}</td><td class=n>{b}</td></tr>" for a, b in regels]
        html.append("</table>")
        if self.uitjes:
            html.append("<h2>Uitjes en reizen</h2><table>")
            html += [f"<tr><td>{e(t)}</td><td class=n>{n}</td></tr>" for t, n in sorted(self.uitjes)]
            html.append("</table>")
        if self.dubbel:
            html.append(f"<h2>Dubbele foto's (eerste 300)</h2><table><tr><th>Overgeslagen</th><th>Bewaard</th><th>Waarom</th></tr>")
            html += [f"<tr><td>{e(b.pad)}</td><td>{e(o.pad)}</td><td>{r}</td></tr>" for b, o, r in self.dubbel[:300]]
            html.append("</table>")
        if self.fouten:
            html.append("<h2>Niet te lezen</h2><table>")
            html += [f"<tr><td>{e(p)}</td><td>{e(f)}</td></tr>" for p, f in self.fouten[:300]]
            html.append("</table>")
        os.makedirs(self.doel, exist_ok=True)
        pad = os.path.join(self.doel, RAPPORT)
        with open(pad, "w", encoding="utf-8") as f:
            f.write("\n".join(html))
        return pad

    def samenvatting(self):
        tel = Counter(b.soort for b in self.bestanden)
        return {
            "fotos": tel["foto"] + tel["livephoto"],
            "videos": tel["video"],
            "screenshots": tel["screenshot"] + tel["whatsapp"],
            "dubbel": len(self.dubbel),
            "al_gedaan": self.al_gedaan,
            "zonder_datum": sum(1 for b in self.bestanden if b.doel == "Zonder datum"),
            "fouten": len(self.fouten),
            "uitjes": sorted(self.uitjes),
        }

    def draai(self, proef=False):
        self.scan()
        if self.stop():
            return None
        self.lees()
        if self.stop():
            return None
        self.dubbelen()
        self.indelen()
        if not proef:
            self.kopieer()
        return self.rapport(proef)


def gb(n):
    return f"{n / 1e9:.1f} GB"
