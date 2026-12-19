"""Fotosorteerder: venster voor Windows. Start met dubbelklikken op Fotosorteerder.exe."""

import os
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from sorteerder import Sorteerder

ICLOUD = os.path.join(os.path.expanduser("~"), "Pictures", "iCloud Photos", "Photos")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Fotosorteerder")
        self.geometry("720x620")
        self.minsize(600, 520)
        self.berichten = queue.Queue()
        self.bezig = False
        self.stoppen = False

        kader = ttk.Frame(self, padding=16)
        kader.pack(fill="both", expand=True)

        ttk.Label(kader, text="1. Waar staan je foto's nu?", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(kader, text="Voeg alle mappen toe: je iCloud-map, je Afbeeldingen, oude back-ups.").pack(anchor="w")
        lijst_rij = ttk.Frame(kader)
        lijst_rij.pack(fill="x", pady=(6, 4))
        self.lijst = tk.Listbox(lijst_rij, height=5)
        self.lijst.pack(side="left", fill="x", expand=True)
        knoppen = ttk.Frame(lijst_rij)
        knoppen.pack(side="left", padx=(8, 0))
        ttk.Button(knoppen, text="Map toevoegen", command=self.bron_toevoegen).pack(fill="x")
        ttk.Button(knoppen, text="Weghalen", command=self.bron_weg).pack(fill="x", pady=4)
        if os.path.isdir(ICLOUD):
            self.lijst.insert("end", ICLOUD)

        ttk.Label(kader, text="2. Waar moet de nette verzameling komen?", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(12, 0))
        ttk.Label(kader, text="Liefst een lege map, bijvoorbeeld op een externe schijf. Je originelen blijven gewoon staan.").pack(anchor="w")
        doel_rij = ttk.Frame(kader)
        doel_rij.pack(fill="x", pady=6)
        self.doel = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Pictures", "Gesorteerd"))
        ttk.Entry(doel_rij, textvariable=self.doel).pack(side="left", fill="x", expand=True)
        ttk.Button(doel_rij, text="Kiezen", command=self.doel_kiezen).pack(side="left", padx=(8, 0))

        ttk.Label(kader, text="3. Opties", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(12, 0))
        self.uitjes = tk.BooleanVar(value=True)
        self.formaat = tk.BooleanVar(value=True)
        ttk.Checkbutton(kader, text="Uitjes en reizen in een eigen map (op basis van de plek in de foto)", variable=self.uitjes).pack(anchor="w")
        ttk.Checkbutton(kader, text="Dezelfde foto als HEIC en JPG maar één keer bewaren", variable=self.formaat).pack(anchor="w")

        actie = ttk.Frame(kader)
        actie.pack(fill="x", pady=(16, 6))
        self.proef_knop = ttk.Button(actie, text="Proefronde (kopieert nog niks)", command=lambda: self.start(True))
        self.proef_knop.pack(side="left")
        self.start_knop = ttk.Button(actie, text="Sorteren", command=lambda: self.start(False))
        self.start_knop.pack(side="left", padx=8)
        self.stop_knop = ttk.Button(actie, text="Stoppen", command=self.stop, state="disabled")
        self.stop_knop.pack(side="right")

        self.balk = ttk.Progressbar(kader, maximum=100)
        self.balk.pack(fill="x", pady=4)
        self.log = tk.Text(kader, height=8, state="disabled", wrap="word", font=("Segoe UI", 9))
        self.log.pack(fill="both", expand=True)

        self.after(150, self.verwerk)

    def bron_toevoegen(self):
        m = filedialog.askdirectory(title="Kies een map met foto's")
        if m and m not in self.lijst.get(0, "end"):
            self.lijst.insert("end", os.path.normpath(m))

    def bron_weg(self):
        for i in reversed(self.lijst.curselection()):
            self.lijst.delete(i)

    def doel_kiezen(self):
        m = filedialog.askdirectory(title="Kies de doelmap")
        if m:
            self.doel.set(os.path.normpath(m))

    def schrijf(self, tekst):
        self.log.configure(state="normal")
        self.log.insert("end", tekst + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start(self, proef):
        bronnen = list(self.lijst.get(0, "end"))
        doel = self.doel.get().strip()
        if not bronnen:
            messagebox.showinfo("Fotosorteerder", "Voeg eerst minstens één map met foto's toe.")
            return
        if not doel:
            messagebox.showinfo("Fotosorteerder", "Kies eerst een doelmap.")
            return
        if any(os.path.abspath(b) == os.path.abspath(doel) for b in bronnen):
            messagebox.showinfo("Fotosorteerder", "De doelmap mag niet dezelfde zijn als een bronmap.")
            return
        self.bezig, self.stoppen = True, False
        for k in (self.proef_knop, self.start_knop):
            k.configure(state="disabled")
        self.stop_knop.configure(state="normal")
        self.balk["value"] = 0
        opties = {"uitjes": self.uitjes.get(), "formaat_dubbel": self.formaat.get()}

        def werk():
            try:
                s = Sorteerder(bronnen, doel, opties,
                               melding=lambda t: self.berichten.put(("tekst", t)),
                               voortgang=lambda f, t: self.berichten.put(("balk", f * 100 / max(t, 1))),
                               stop=lambda: self.stoppen)
                rapport = s.draai(proef)
                self.berichten.put(("klaar", rapport))
            except Exception as e:
                self.berichten.put(("fout", str(e)))

        threading.Thread(target=werk, daemon=True).start()

    def stop(self):
        self.stoppen = True
        self.schrijf("Stoppen na het huidige bestand...")

    def verwerk(self):
        try:
            while True:
                soort, waarde = self.berichten.get_nowait()
                if soort == "tekst":
                    self.schrijf(waarde)
                elif soort == "balk":
                    self.balk["value"] = waarde
                else:
                    self.bezig = False
                    for k in (self.proef_knop, self.start_knop):
                        k.configure(state="normal")
                    self.stop_knop.configure(state="disabled")
                    if soort == "fout":
                        self.schrijf("Fout: " + waarde)
                        messagebox.showerror("Fotosorteerder", waarde)
                    elif waarde:
                        self.schrijf("Klaar. Het rapport staat open in je browser.")
                        webbrowser.open("file:///" + waarde.replace("\\", "/"))
        except queue.Empty:
            pass
        self.after(150, self.verwerk)


if __name__ == "__main__":
    App().mainloop()
