"""Fotosorteerder: venster voor Windows. Start met dubbelklikken op Fotosorteerder.exe."""

import os
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

from sorteerder import Sorteerder

ICLOUD = os.path.join(os.path.expanduser("~"), "Pictures", "iCloud Photos", "Photos")

# rustige kleuren: warm licht, één accentkleur
ACHTER = "#F6F4F0"
KAART = "#FFFFFF"
RAND = "#E7E2D9"
TEKST = "#2B2A28"
ZACHT = "#7C766C"
ACCENT = "#2F6F62"
ACCENT_DONKER = "#24574D"
ACCENT_LICHT = "#E4EFEC"
LIJN = "#EFEBE4"

LETTER = "Segoe UI"


def f(grootte, dik=False):
    return (LETTER, grootte, "bold") if dik else (LETTER, grootte)


def getal(n):
    return f"{n:,}".replace(",", ".")


class Knop(tk.Label):
    """Platte knop met hover, ziet er op elke Windows-versie hetzelfde uit."""

    def __init__(self, ouder, tekst, actie, soort="hoofd", **kw):
        kleuren = {
            "hoofd": (ACCENT, "#FFFFFF", ACCENT_DONKER),
            "tweede": (KAART, ACCENT, ACCENT_LICHT),
            "link": (kw.get("achter", KAART), ACCENT, kw.get("achter", KAART)),
        }[soort]
        self.normaal, self.hover = kleuren[0], kleuren[2]
        kw.pop("achter", None)
        pad = (6, 2) if soort == "link" else (22, 10)
        super().__init__(ouder, text=tekst, bg=kleuren[0], fg=kleuren[1], font=f(10, soort != "link"),
                         padx=pad[0], pady=pad[1], cursor="hand2",
                         highlightthickness=1 if soort == "tweede" else 0,
                         highlightbackground=ACCENT, **kw)
        self.actie = actie
        self.aan = True
        self.bind("<Button-1>", lambda e: self.aan and self.actie())
        self.bind("<Enter>", lambda e: self.aan and self.configure(bg=self.hover))
        self.bind("<Leave>", lambda e: self.configure(bg=self.normaal))


class Kaart(tk.Frame):
    def __init__(self, ouder, nummer, titel, uitleg):
        super().__init__(ouder, bg=KAART, highlightthickness=1, highlightbackground=RAND, padx=20, pady=16)
        kop = tk.Frame(self, bg=KAART)
        kop.pack(fill="x")
        rondje = tk.Canvas(kop, width=26, height=26, bg=KAART, highlightthickness=0)
        rondje.create_oval(1, 1, 25, 25, fill=ACCENT_LICHT, outline="")
        rondje.create_text(13, 13, text=str(nummer), fill=ACCENT, font=f(10, True))
        rondje.pack(side="left", padx=(0, 10))
        tk.Label(kop, text=titel, bg=KAART, fg=TEKST, font=f(12, True)).pack(side="left")
        tk.Label(self, text=uitleg, bg=KAART, fg=ZACHT, font=f(9), justify="left").pack(anchor="w", pady=(4, 10), padx=(36, 0))
        self.inhoud = tk.Frame(self, bg=KAART)
        self.inhoud.pack(fill="x", padx=(36, 0))


class Vinkje(tk.Frame):
    def __init__(self, ouder, tekst, waarde=True):
        super().__init__(ouder, bg=KAART, cursor="hand2")
        self.waarde = waarde
        self.vak = tk.Canvas(self, width=18, height=18, bg=KAART, highlightthickness=0)
        self.vak.pack(side="left", padx=(0, 10))
        self.label = tk.Label(self, text=tekst, bg=KAART, fg=TEKST, font=f(10))
        self.label.pack(side="left")
        for w in (self, self.vak, self.label):
            w.bind("<Button-1>", self.wissel)
        self.teken()

    def wissel(self, _=None):
        self.waarde = not self.waarde
        self.teken()

    def teken(self):
        self.vak.delete("all")
        if self.waarde:
            self.vak.create_rectangle(1, 1, 17, 17, fill=ACCENT, outline=ACCENT)
            self.vak.create_line(5, 9, 8, 12, 13, 5, fill="#FFFFFF", width=2)
        else:
            self.vak.create_rectangle(1, 1, 17, 17, fill=KAART, outline="#BDB6AA")

    def get(self):
        return self.waarde


class Balk(tk.Canvas):
    def __init__(self, ouder):
        super().__init__(ouder, height=10, bg=KAART, highlightthickness=0)
        self.waarde = 0
        self.bind("<Configure>", lambda e: self.teken())

    def zet(self, w):
        self.waarde = max(0, min(100, w))
        self.teken()

    def teken(self):
        self.delete("all")
        b = self.winfo_width()
        self.create_rectangle(0, 0, b, 10, fill=LIJN, outline="")
        if self.waarde:
            self.create_rectangle(0, 0, b * self.waarde / 100, 10, fill=ACCENT, outline="")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Fotosorteerder")
        self.geometry("760x760")
        self.minsize(640, 680)
        self.configure(bg=ACHTER)
        self.berichten = queue.Queue()
        self.stoppen = False
        self.bronnen = []
        self.doel = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Pictures", "Gesorteerd"))
        if os.path.isdir(ICLOUD):
            self.bronnen.append(ICLOUD)

        self.scherm = None
        self.toon_start()
        self.after(150, self.verwerk)

    # ---------------------------------------------------------- schermen

    def nieuw_scherm(self, titel, ondertitel):
        if self.scherm:
            self.scherm.destroy()
        self.scherm = tk.Frame(self, bg=ACHTER, padx=32, pady=26)
        self.scherm.pack(fill="both", expand=True)
        tk.Label(self.scherm, text=titel, bg=ACHTER, fg=TEKST, font=f(20, True)).pack(anchor="w")
        tk.Label(self.scherm, text=ondertitel, bg=ACHTER, fg=ZACHT, font=f(10)).pack(anchor="w", pady=(2, 18))
        return self.scherm

    def toon_start(self):
        s = self.nieuw_scherm("Fotosorteerder", "Al je foto's netjes op één plek. Alles blijft op je eigen laptop.")

        k1 = Kaart(s, 1, "Waar staan je foto's nu?", "Voeg alle mappen toe: je iCloud-map, je Afbeeldingen, oude back-ups.")
        k1.pack(fill="x")
        self.bron_lijst = tk.Frame(k1.inhoud, bg=KAART)
        self.bron_lijst.pack(fill="x")
        Knop(k1.inhoud, "+  Map toevoegen", self.bron_toevoegen, soort="link").pack(anchor="w", pady=(6, 0))
        self.teken_bronnen()

        k2 = Kaart(s, 2, "Waar moet de nette verzameling komen?",
                   "Liefst een lege map, bijvoorbeeld op een externe schijf. Je originelen blijven gewoon staan.")
        k2.pack(fill="x", pady=12)
        rij = tk.Frame(k2.inhoud, bg=KAART)
        rij.pack(fill="x")
        veld = tk.Frame(rij, bg=ACHTER, highlightthickness=1, highlightbackground=RAND)
        veld.pack(side="left", fill="x", expand=True)
        tk.Entry(veld, textvariable=self.doel, bg=ACHTER, fg=TEKST, relief="flat", font=f(10), bd=0,
                 highlightthickness=0, insertbackground=TEKST).pack(fill="x", padx=10, pady=7)
        Knop(rij, "Kiezen", self.doel_kiezen, soort="link").pack(side="left", padx=(8, 0))

        k3 = Kaart(s, 3, "Hoe wil je het hebben?", "Screenshots, WhatsApp en video's krijgen altijd een eigen map.")
        k3.pack(fill="x")
        self.uitjes = Vinkje(k3.inhoud, "Uitjes en reizen in een eigen map, met plaatsnaam")
        self.uitjes.pack(anchor="w", pady=3)
        self.formaat = Vinkje(k3.inhoud, "Dezelfde foto als HEIC én JPG maar één keer bewaren")
        self.formaat.pack(anchor="w", pady=3)

        onder = tk.Frame(s, bg=ACHTER)
        onder.pack(fill="x", side="bottom")
        Knop(onder, "Sorteren", lambda: self.start(False)).pack(side="right")
        Knop(onder, "Eerst een proefronde", lambda: self.start(True), soort="tweede").pack(side="right", padx=10)
        tk.Label(onder, text="De proefronde kopieert nog niks.", bg=ACHTER, fg=ZACHT, font=f(9)).pack(side="left")

    def teken_bronnen(self):
        for w in self.bron_lijst.winfo_children():
            w.destroy()
        if not self.bronnen:
            tk.Label(self.bron_lijst, text="Nog geen mappen gekozen", bg=KAART, fg=ZACHT, font=f(10, False)).pack(anchor="w")
        for pad in self.bronnen:
            rij = tk.Frame(self.bron_lijst, bg=ACHTER)
            rij.pack(fill="x", pady=2)
            tk.Label(rij, text=pad, bg=ACHTER, fg=TEKST, font=f(10), anchor="w").pack(side="left", fill="x", expand=True, padx=12, pady=7)
            weg = tk.Label(rij, text="✕", bg=ACHTER, fg=ZACHT, font=f(10), cursor="hand2", padx=10)
            weg.pack(side="right")
            weg.bind("<Button-1>", lambda e, p=pad: self.bron_weg(p))

    def toon_bezig(self, proef):
        s = self.nieuw_scherm("Proefronde" if proef else "Bezig met sorteren",
                              "Je kunt gewoon doorwerken. Bij veel foto's kan dit een tijdje duren.")
        kaart = tk.Frame(s, bg=KAART, highlightthickness=1, highlightbackground=RAND, padx=24, pady=24)
        kaart.pack(fill="x")
        self.stap = tk.Label(kaart, text="Even opstarten...", bg=KAART, fg=TEKST, font=f(13, True), anchor="w")
        self.stap.pack(fill="x")
        self.balk = Balk(kaart)
        self.balk.pack(fill="x", pady=(14, 8))
        self.procent = tk.Label(kaart, text="", bg=KAART, fg=ZACHT, font=f(9), anchor="w")
        self.procent.pack(fill="x")

        stappen = ["Mappen doorzoeken", "Datums en plekken uitlezen", "Dubbele foto's zoeken", "Indelen in mappen"]
        if not proef:
            stappen.append("Kopiëren naar je nieuwe map")
        lijst = tk.Frame(s, bg=ACHTER)
        lijst.pack(fill="x", pady=(22, 0), padx=4)
        self.stap_regels = []
        for naam in stappen:
            rij = tk.Frame(lijst, bg=ACHTER)
            rij.pack(fill="x", pady=5)
            teken = tk.Canvas(rij, width=20, height=20, bg=ACHTER, highlightthickness=0)
            teken.pack(side="left", padx=(0, 12))
            label = tk.Label(rij, text=naam, bg=ACHTER, fg=ZACHT, font=f(10))
            label.pack(side="left")
            self.stap_regels.append((teken, label))
        self.huidige_stap = -1
        self.zet_stap(0)

        onder = tk.Frame(s, bg=ACHTER)
        onder.pack(fill="x", side="bottom", pady=(12, 0))
        self.stop_knop = Knop(onder, "Stoppen", self.stop, soort="tweede")
        self.stop_knop.pack(side="right")

    def toon_klaar(self, proef, rapport, sam):
        s = self.nieuw_scherm("Zo gaat het eruitzien" if proef else "Klaar!",
                              "Er is nog niets gekopieerd. Klopt dit? Klik dan op Sorteren." if proef
                              else "Je foto's staan netjes in je nieuwe map. Je originelen zijn niet aangeraakt.")
        tegels = tk.Frame(s, bg=ACHTER)
        tegels.pack(fill="x")
        cijfers = [("Foto's", sam["fotos"]), ("Video's", sam["videos"]),
                   ("Uitjes en reizen", len(sam["uitjes"])), ("Dubbel, overgeslagen", sam["dubbel"])]
        for i, (naam, n) in enumerate(cijfers):
            t = tk.Frame(tegels, bg=KAART, highlightthickness=1, highlightbackground=RAND, padx=16, pady=14)
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            tegels.columnconfigure(i, weight=1, uniform="t")
            tk.Label(t, text=getal(n), bg=KAART, fg=ACCENT if i == 2 else TEKST, font=f(22, True)).pack(anchor="w")
            tk.Label(t, text=naam, bg=KAART, fg=ZACHT, font=f(9)).pack(anchor="w")

        extra = []
        if sam["screenshots"]:
            extra.append(f"{getal(sam['screenshots'])} screenshots en WhatsApp-plaatjes apart gezet")
        if sam["al_gedaan"]:
            extra.append(f"{getal(sam['al_gedaan'])} waren al eerder gesorteerd")
        if sam["zonder_datum"]:
            extra.append(f"{getal(sam['zonder_datum'])} zonder datum, die staan in de map Zonder datum")
        if sam["fouten"]:
            extra.append(f"{getal(sam['fouten'])} bestanden konden niet gelezen worden (zie het rapport)")
        if extra:
            tk.Label(s, text="  ·  ".join(extra), bg=ACHTER, fg=ZACHT, font=f(9), justify="left",
                     wraplength=690).pack(anchor="w", pady=(12, 0))

        kaart = tk.Frame(s, bg=KAART, highlightthickness=1, highlightbackground=RAND, padx=20, pady=14)
        kaart.pack(fill="x", pady=(16, 0))
        tk.Label(kaart, text="Uitjes en reizen", bg=KAART, fg=TEKST, font=f(12, True)).pack(anchor="w", pady=(0, 6))
        if not sam["uitjes"]:
            tk.Label(kaart, text="Geen gevonden. Daarvoor moeten foto's een plek bevatten (Locatie aan op je iPhone).",
                     bg=KAART, fg=ZACHT, font=f(10)).pack(anchor="w")
        lijst = tk.Frame(kaart, bg=KAART)
        lijst.pack(fill="both", expand=True)
        for titel, n in sam["uitjes"][-9:][::-1]:
            rij = tk.Frame(lijst, bg=KAART)
            rij.pack(fill="x")
            tk.Frame(lijst, bg=LIJN, height=1).pack(fill="x")
            tk.Label(rij, text=titel, bg=KAART, fg=TEKST, font=f(10), anchor="w").pack(side="left", pady=6)
            tk.Label(rij, text=f"{getal(n)} foto's", bg=KAART, fg=ZACHT, font=f(9)).pack(side="right")
        if len(sam["uitjes"]) > 9:
            tk.Label(kaart, text=f"en nog {len(sam['uitjes']) - 9} meer in het rapport", bg=KAART, fg=ZACHT,
                     font=f(9)).pack(anchor="w", pady=(6, 0))

        onder = tk.Frame(s, bg=ACHTER)
        onder.pack(fill="x", side="bottom", pady=(14, 0))
        if proef:
            Knop(onder, "Sorteren", lambda: self.start(False)).pack(side="right")
        else:
            Knop(onder, "Open je foto's", lambda: self.open_map(self.doel.get())).pack(side="right")
        Knop(onder, "Rapport bekijken", lambda: webbrowser.open("file:///" + rapport.replace("\\", "/")),
             soort="tweede").pack(side="right", padx=10)
        Knop(onder, "‹  Terug", self.toon_start, soort="link", achter=ACHTER).pack(side="left")

    # ---------------------------------------------------------- acties

    def bron_toevoegen(self):
        m = filedialog.askdirectory(title="Kies een map met foto's")
        if m:
            m = os.path.normpath(m)
            if m not in self.bronnen:
                self.bronnen.append(m)
            self.teken_bronnen()

    def bron_weg(self, pad):
        self.bronnen.remove(pad)
        self.teken_bronnen()

    def doel_kiezen(self):
        m = filedialog.askdirectory(title="Kies de doelmap")
        if m:
            self.doel.set(os.path.normpath(m))

    @staticmethod
    def open_map(pad):
        try:
            os.startfile(pad)
        except Exception:
            webbrowser.open("file:///" + pad.replace("\\", "/"))

    STAP_WOORDEN = ["Mappen", "Datums", "Dubbele", "Uitjes", "Kopi"]

    def zet_stap(self, nr):
        nr = min(nr, len(self.stap_regels) - 1)
        if nr <= self.huidige_stap:
            return
        self.huidige_stap = nr
        for i, (teken, label) in enumerate(self.stap_regels):
            teken.delete("all")
            if i < nr:
                teken.create_oval(1, 1, 19, 19, fill=ACCENT, outline="")
                teken.create_line(6, 10, 9, 13, 14, 7, fill="#FFFFFF", width=2)
                label.configure(fg=TEKST, font=f(10))
            elif i == nr:
                teken.create_oval(2, 2, 18, 18, outline=ACCENT, width=2)
                teken.create_oval(7, 7, 13, 13, fill=ACCENT, outline="")
                label.configure(fg=TEKST, font=f(10, True))
            else:
                teken.create_oval(2, 2, 18, 18, outline="#C9C2B6", width=1)
                label.configure(fg=ZACHT, font=f(10))

    def schrijf(self, tekst):
        for i, woord in enumerate(self.STAP_WOORDEN):
            if tekst.startswith(woord):
                self.zet_stap(min(i, 3) if i == 3 else i)
                self.balk.zet(0)
                self.procent.configure(text="")
        self.stap.configure(text=tekst)

    def start(self, proef):
        doel = self.doel.get().strip()
        if not self.bronnen:
            messagebox.showinfo("Fotosorteerder", "Voeg eerst minstens één map met foto's toe.")
            return
        if not doel:
            messagebox.showinfo("Fotosorteerder", "Kies eerst een doelmap.")
            return
        if any(os.path.abspath(b) == os.path.abspath(doel) for b in self.bronnen):
            messagebox.showinfo("Fotosorteerder", "De doelmap mag niet dezelfde zijn als een bronmap.")
            return
        # keuzes bewaren voordat het startscherm verdwijnt
        self.opties = {"uitjes": self.uitjes.get(), "formaat_dubbel": self.formaat.get()} \
            if self.scherm and hasattr(self, "uitjes") and self.uitjes.winfo_exists() else getattr(self, "opties", {})
        self.stoppen = False
        self.proef = proef
        bronnen, opties = list(self.bronnen), dict(self.opties)
        self.toon_bezig(proef)

        def werk():
            try:
                s = Sorteerder(bronnen, doel, opties,
                               melding=lambda t: self.berichten.put(("tekst", t)),
                               voortgang=lambda a, t: self.berichten.put(("balk", a * 100 / max(t, 1))),
                               stop=lambda: self.stoppen)
                rapport = s.draai(proef)
                self.berichten.put(("klaar", (rapport, s.samenvatting())))
            except Exception as e:
                self.berichten.put(("fout", str(e)))

        threading.Thread(target=werk, daemon=True).start()

    def stop(self):
        self.stoppen = True
        self.stop_knop.aan = False
        self.stop_knop.configure(text="Stoppen...", fg=ZACHT)

    def verwerk(self):
        try:
            while True:
                soort, waarde = self.berichten.get_nowait()
                if soort == "tekst":
                    self.schrijf(waarde)
                elif soort == "balk":
                    self.balk.zet(waarde)
                    self.procent.configure(text=f"{waarde:.0f}%")
                elif soort == "fout":
                    messagebox.showerror("Fotosorteerder", waarde)
                    self.toon_start()
                elif soort == "klaar":
                    rapport, sam = waarde
                    if rapport:
                        self.toon_klaar(self.proef, rapport, sam)
                    else:
                        self.toon_start()
        except queue.Empty:
            pass
        self.after(150, self.verwerk)


if __name__ == "__main__":
    App().mainloop()
