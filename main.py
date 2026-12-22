#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =====================================================================
#  MIRAGE MIDI STUDIO  v2
#  Visualizador (estilo Synthesia / Piano From Above) + efectos
#  (estilo SeeMusic / Embers) + exportación de vídeo + Editor piano roll
#  (estilo MIDI Editor).
#
#  Requisitos:   pip install pygame mido
#  Opcionales:   pip install pyfluidsynth   (SoundFonts .sf2 integrados)
#                ffmpeg en el PATH          (exportar vídeo .mp4)
#                fluidsynth (CLI)           (audio dentro del vídeo)
#
#  Uso:  python Mirage_MIDI_Studio.py [archivo.mid]
#
#  ATAJOS GENERALES
#   Ctrl+O abrir · Ctrl+S guardar · Ctrl+Shift+S guardar como · Ctrl+N nuevo
#   ESPACIO play/pausa · Inicio al principio · ←/→ ±3 s (Shift ±10 s)
#   ↑/↓ velocidad · [ y ] marcar bucle A/B · L activar bucle · Tab panel
#   F1 visualizador · F2 editor · F11 pantalla completa · F ocultar interfaz
#  EDITOR
#   1 seleccionar · 2 lápiz · 3 borrar · Q cuantizar · Supr borrar
#   Ctrl+Z/Y deshacer/rehacer · Ctrl+A/C/X/V/D · flechas mover selección
#   Rueda: scroll vertical · Shift+rueda: horizontal · Ctrl+rueda: zoom
#   Clic derecho: borrar nota · Botón central: arrastrar vista
# =====================================================================
from __future__ import annotations

import bisect
import colorsys
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

import pygame

try:
    import pygame.midi
    HAY_PYGAME_MIDI = True
except Exception:  # pragma: no cover
    HAY_PYGAME_MIDI = False

import mido

try:
    import fluidsynth as _fluidsynth  # pyfluidsynth
except Exception:
    _fluidsynth = None

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog
except Exception:  # pragma: no cover
    tk = None

APP_NOMBRE = "Mirage MIDI Studio"
LEAD = 2.0                       # segundos de cuenta previa
FPS_LIMITE = 60
CONFIG_RUTA = os.path.join(os.path.expanduser("~"), ".mirage_midi_studio.json")

# --------------------------- Tema de la interfaz ---------------------
C = dict(
    fondo=(9, 11, 18), panel=(17, 21, 33), panel2=(26, 31, 48), panel3=(36, 43, 66),
    borde=(46, 55, 82), texto=(228, 234, 248), tenue=(128, 140, 170),
    acento=(112, 96, 255), acento2=(0, 214, 190), peligro=(255, 92, 112),
    ok=(72, 224, 142), aviso=(255, 196, 64),
)

NOMBRES_NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTAS_NEGRAS = {1, 3, 6, 8, 10}

GM = ("Acoustic Grand Piano;Bright Acoustic Piano;Electric Grand Piano;Honky-tonk Piano;Electric Piano 1;"
      "Electric Piano 2;Harpsichord;Clavinet;Celesta;Glockenspiel;Music Box;Vibraphone;Marimba;Xylophone;"
      "Tubular Bells;Dulcimer;Drawbar Organ;Percussive Organ;Rock Organ;Church Organ;Reed Organ;Accordion;"
      "Harmonica;Tango Accordion;Nylon Guitar;Steel Guitar;Jazz Guitar;Clean Guitar;Muted Guitar;"
      "Overdriven Guitar;Distortion Guitar;Guitar Harmonics;Acoustic Bass;Finger Bass;Pick Bass;Fretless Bass;"
      "Slap Bass 1;Slap Bass 2;Synth Bass 1;Synth Bass 2;Violin;Viola;Cello;Contrabass;Tremolo Strings;"
      "Pizzicato Strings;Orchestral Harp;Timpani;String Ensemble 1;String Ensemble 2;Synth Strings 1;"
      "Synth Strings 2;Choir Aahs;Voice Oohs;Synth Voice;Orchestra Hit;Trumpet;Trombone;Tuba;Muted Trumpet;"
      "French Horn;Brass Section;Synth Brass 1;Synth Brass 2;Soprano Sax;Alto Sax;Tenor Sax;Baritone Sax;"
      "Oboe;English Horn;Bassoon;Clarinet;Piccolo;Flute;Recorder;Pan Flute;Blown Bottle;Shakuhachi;Whistle;"
      "Ocarina;Square Lead;Saw Lead;Calliope Lead;Chiff Lead;Charang Lead;Voice Lead;Fifths Lead;Bass+Lead;"
      "New Age Pad;Warm Pad;Polysynth Pad;Choir Pad;Bowed Pad;Metallic Pad;Halo Pad;Sweep Pad;Rain FX;"
      "Soundtrack FX;Crystal FX;Atmosphere FX;Brightness FX;Goblins FX;Echoes FX;Sci-Fi FX;Sitar;Banjo;"
      "Shamisen;Koto;Kalimba;Bagpipe;Fiddle;Shanai;Tinkle Bell;Agogo;Steel Drums;Woodblock;Taiko Drum;"
      "Melodic Tom;Synth Drum;Reverse Cymbal;Guitar Fret Noise;Breath Noise;Seashore;Bird Tweet;"
      "Telephone Ring;Helicopter;Applause;Gunshot").split(";")

PALETAS = [
    ("Synthesia", [(98, 214, 64), (46, 148, 255), (255, 150, 40), (232, 72, 150), (160, 100, 255),
                   (255, 214, 60), (0, 210, 200), (255, 90, 80)]),
    ("Neón Cyber", [(0, 235, 160), (0, 175, 255), (255, 65, 140), (255, 195, 40), (175, 90, 255),
                    (255, 110, 60), (90, 255, 90), (60, 120, 255)]),
    ("Fuego Solar", [(255, 70, 30), (255, 140, 20), (255, 215, 50), (255, 45, 95), (255, 110, 60),
                     (255, 175, 90), (230, 60, 60), (255, 235, 120)]),
    ("Océano Ártico", [(0, 245, 220), (30, 160, 255), (90, 110, 255), (140, 230, 255), (0, 200, 170),
                       (70, 190, 255), (120, 150, 255), (40, 235, 190)]),
    ("Aurora Mística", [(80, 255, 140), (190, 80, 255), (255, 90, 210), (60, 210, 255), (140, 255, 190),
                        (220, 130, 255), (110, 240, 255), (255, 140, 230)]),
    ("Oro Real", [(255, 205, 60), (255, 165, 35), (245, 235, 150), (230, 130, 40), (255, 220, 110),
                  (240, 185, 80), (255, 245, 190), (210, 150, 50)]),
    ("Arcoíris Nota", [(255, 75, 75), (255, 165, 45), (245, 230, 55), (65, 235, 120),
                       (45, 195, 255), (130, 105, 255), (235, 85, 220)]),
]
IDX_ARCOIRIS = 6

FORMAS_NOTA = ["Cápsula", "Bloque", "Cristal", "Píldora", "Neón Hueco"]
MATERIALES = ["Estándar", "Vidrio", "Gema", "Metálica", "Mate", "Neón", "Gelatina"]
REFLECTIVOS = {"Vidrio", "Gema", "Metálica", "Gelatina"}
TEXTURAS = ["Ninguna", "Rayas", "Puntos", "Cuadrícula", "Carbono", "Grano", "Estrellas", "Imagen…"]
IDX_TEX_IMG = 7
NIVELES_LUZ = [
    ("Apagada", dict(halo=False, saber=False, haz=False, destello=False)),
    ("Suave", dict(halo=False, saber=True, haz=False, destello=True)),
    ("Intensa", dict(halo=True, saber=True, haz=True, destello=True)),
    ("Ultra", dict(halo=True, saber=True, haz=True, destello=True)),
]
MODOS_PARTICULAS = [
    ("Cometas", dict(cometas=9, polvo=8, destellos=2, ondas=1)),
    ("Chispas+", dict(cometas=16, polvo=6, destellos=1, ondas=0)),
    ("Polvo de luz", dict(cometas=4, polvo=18, destellos=4, ondas=1)),
    ("Pulsos", dict(cometas=6, polvo=5, destellos=2, ondas=2)),
    ("Sin partículas", dict(cometas=0, polvo=0, destellos=0, ondas=0)),
]
FONDOS = [
    ("Medianoche", (8, 10, 20), (18, 22, 44)),
    ("Carbón", (10, 10, 12), (26, 26, 30)),
    ("Violeta", (14, 8, 28), (40, 20, 72)),
    ("Océano", (4, 14, 26), (10, 52, 78)),
    ("Atardecer", (22, 8, 20), (78, 28, 44)),
    ("Negro puro", (0, 0, 0), (6, 6, 8)),
    ("Personalizado", (12, 16, 34), (38, 52, 104)),
]


def colores_fondo(cfg):
    if cfg.fondo == len(FONDOS) - 1:
        return tuple(cfg.fondo_c1), tuple(cfg.fondo_c2)
    return FONDOS[cfg.fondo][1], FONDOS[cfg.fondo][2]
RANGOS = [("88 teclas", 21, 108), ("76 teclas", 28, 103), ("61 teclas", 36, 96),
          ("49 teclas", 36, 84), ("Automático", 0, 0)]
RESOLUCIONES = [("854×480", 854, 480), ("1280×720", 1280, 720), ("1920×1080", 1920, 1080),
                ("2560×1440", 2560, 1440)]
FPS_EXPORT = [30, 60]


# --------------------------- Configuración persistente ---------------
class Config:
    DEF = dict(paleta=0, forma=0, luz=2, particulas=0, vel_caida=240, rango=0, fondo=0,
               dim_fondo=0.35, img_fondo="", barras=True, nombres=True, brillo_vel=True,
               vol=1.0, vel=1.0, panel=True, recientes=[], sf2="", salida="", entrada="",
               export_res=1, export_fps=0, snap=5, mostrar_fps=False, max_part=850, vista3d=False, prof3d=0.55,
               material=0, textura=0, tex_fuerza=0.55, tex_img="", prebrillo=0.7,
               fondo_c1=[12, 16, 34], fondo_c2=[38, 52, 104])

    def __init__(self):
        self.__dict__.update(json.loads(json.dumps(self.DEF)))
        try:
            with open(CONFIG_RUTA, "r", encoding="utf-8") as f:
                datos = json.load(f)
            for k, v in datos.items():
                if k in self.DEF:
                    self.__dict__[k] = v
        except Exception:
            pass

    def guardar(self):
        try:
            with open(CONFIG_RUTA, "w", encoding="utf-8") as f:
                json.dump({k: self.__dict__[k] for k in self.DEF}, f, indent=1, ensure_ascii=False)
        except Exception:
            pass


# --------------------------- Utilidades de color ---------------------
def es_negra(n):
    return (n % 12) in NOTAS_NEGRAS


def nombre_nota(n):
    return f"{NOMBRES_NOTAS[n % 12]}{n // 12 - 1}"


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def aclarar_color(c, k):
    return (min(255, int(c[0] + k)), min(255, int(c[1] + k)), min(255, int(c[2] + k)))


def oscurecer_color(c, k):
    return (max(0, int(c[0] - k)), max(0, int(c[1] - k)), max(0, int(c[2] - k)))


def mezclar(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def escalar_por_velocidad(c, v):
    f = round((0.55 + 0.45 * (v / 127.0)) * 8) / 8
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f))


def atenuar_aditivo(c, f):
    f = clamp(f, 0.0, 1.0)
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f))


def formato_tiempo(s):
    s = max(0, int(s))
    return f"{s // 60:02d}:{s % 60:02d}"


_cache_txt = {}


def texto(surf, fuente, s, pos, color=None, ancla="izq"):
    color = color or C["texto"]
    k = (id(fuente), s, color)
    img = _cache_txt.get(k)
    if img is None:
        if len(_cache_txt) > 2500:
            _cache_txt.clear()
        img = fuente.render(s, True, color)
        _cache_txt[k] = img
    r = img.get_rect()
    if ancla == "izq":
        r.midleft = pos
    elif ancla == "centro":
        r.center = pos
    elif ancla == "der":
        r.midright = pos
    surf.blit(img, r)
    return r


_cache_deg = {}


def degradado(w, h, c1, c2, horizontal=False):
    w, h = max(1, int(w)), max(1, int(h))
    k = (w, h, c1, c2, horizontal)
    s = _cache_deg.get(k)
    if s is None:
        if len(_cache_deg) > 60:
            _cache_deg.clear()
        s = pygame.Surface((w, h))
        n = w if horizontal else h
        for i in range(n):
            col = mezclar(c1, c2, i / max(1, n - 1))
            if horizontal:
                pygame.draw.line(s, col, (i, 0), (i, h))
            else:
                pygame.draw.line(s, col, (0, i), (w, i))
        _cache_deg[k] = s
    return s


def rr(surf, color, rect, r=8, w=0):
    pygame.draw.rect(surf, color, rect, w, border_radius=r)


# --------------------------- Diálogos del sistema --------------------
_raiz_tk = None


def _raiz():
    global _raiz_tk
    if tk is None:
        return None
    if _raiz_tk is None:
        try:
            _raiz_tk = tk.Tk()
            _raiz_tk.withdraw()
        except Exception:
            _raiz_tk = False
    if _raiz_tk:
        try:
            _raiz_tk.attributes("-topmost", True)
        except Exception:
            pass
    return _raiz_tk or None


def dlg_abrir(titulo, tipos):
    r = _raiz()
    if not r:
        return None
    try:
        return filedialog.askopenfilename(title=titulo, filetypes=tipos, parent=r) or None
    except Exception:
        return None


def dlg_guardar(titulo, tipos, ext, inicial=""):
    r = _raiz()
    if not r:
        return None
    try:
        return filedialog.asksaveasfilename(title=titulo, filetypes=tipos, defaultextension=ext,
                                            initialfile=inicial, parent=r) or None
    except Exception:
        return None


def dlg_texto(titulo, msg, ini=""):
    r = _raiz()
    if not r:
        return None
    try:
        return simpledialog.askstring(titulo, msg, initialvalue=ini, parent=r)
    except Exception:
        return None


def dlg_numero(titulo, msg, ini, mn, mx):
    r = _raiz()
    if not r:
        return None
    try:
        return simpledialog.askfloat(titulo, msg, initialvalue=ini, minvalue=mn, maxvalue=mx, parent=r)
    except Exception:
        return None


def dlg_si_no(titulo, msg):
    r = _raiz()
    if not r:
        return True
    try:
        return messagebox.askyesno(titulo, msg, parent=r)
    except Exception:
        return True


# =====================================================================
#  MODELO MIDI (basado en ticks, editable)
# =====================================================================
class Nota:
    __slots__ = ("p", "t", "d", "v", "c", "pista", "ini", "fin", "listo")

    def __init__(self, p, t, d, v=96, c=0):
        self.p, self.t, self.d, self.v, self.c = int(p), int(t), int(d), int(v), int(c)
        self.pista = None
        self.ini = self.fin = 0.0
        self.listo = False


class Pista:
    def __init__(self, nombre="Pista", canal=0, ci=0):
        self.nombre, self.canal, self.ci = nombre, canal, ci
        self.programa = 0
        self.custom = None
        self.color = (98, 214, 64)
        self.visible = canal != 9
        self.mute = self.solo = self.practica = False
        self.notas = []
        self.extras = []        # (tick, mido.Message): CC, pitch bend, program change

    def set_programa(self, p):
        self.extras = [(t, m) for t, m in self.extras if not (m.type == "program_change" and t == 0)]
        self.extras.append((0, mido.Message("program_change", channel=self.canal, program=int(p))))
        self.programa = int(p)

    def set_canal(self, c):
        self.canal = int(c)
        for n in self.notas:
            n.c = self.canal
        self.extras = [(t, m.copy(channel=self.canal)) for t, m in self.extras]


class Proyecto:
    def __init__(self):
        self.ppq = 480
        self.tempos = [(0, 500000)]
        self.compas = (4, 4)
        self.pistas = []
        self.ruta = None
        self.modificado = False
        self.reconstruir()

    # ---------------- carga / guardado ----------------
    @classmethod
    def nuevo(cls):
        p = cls()
        pi = Pista("Piano", 0, 0)
        pi.set_programa(0)
        p.pistas.append(pi)
        p.reconstruir()
        return p

    @classmethod
    def cargar(cls, ruta):
        mid = mido.MidiFile(ruta)
        pr = cls()
        pr.ppq = mid.ticks_per_beat or 480
        pr.tempos = []
        pr.ruta = ruta
        compas_ok = False
        for i, tr in enumerate(mid.tracks):
            tick, nombre = 0, None
            activos, canales = {}, {}

            def get(ch):
                if ch not in canales:
                    canales[ch] = Pista(nombre or f"Pista {i + 1}", ch, 0)
                return canales[ch]

            for msg in tr:
                tick += msg.time
                tp = msg.type
                if tp == "set_tempo":
                    pr.tempos.append((tick, msg.tempo))
                elif tp == "time_signature" and not compas_ok:
                    pr.compas, compas_ok = (msg.numerator, msg.denominator), True
                elif tp == "track_name":
                    nombre = msg.name.strip() or None
                elif tp == "note_on" and msg.velocity > 0:
                    activos.setdefault((msg.channel, msg.note), []).append((tick, msg.velocity))
                elif tp == "note_off" or (tp == "note_on" and msg.velocity == 0):
                    lst = activos.get((msg.channel, msg.note))
                    if lst:
                        t0, v = lst.pop(0)
                        get(msg.channel).notas.append(Nota(msg.note, t0, max(1, tick - t0), v, msg.channel))
                elif tp in ("control_change", "program_change", "pitchwheel"):
                    pi = get(msg.channel)
                    pi.extras.append((tick, msg.copy(time=0)))
                    if tp == "program_change" and not pi.notas and pi.programa == 0:
                        pi.programa = msg.program
            for (ch, p), lst in activos.items():      # notas sin cerrar
                for t0, v in lst:
                    get(ch).notas.append(Nota(p, t0, max(1, tick - t0), v, ch))
            usadas = [p for p in canales.values() if p.notas]
            for p in usadas:
                p.notas.sort(key=lambda n: (n.t, n.p))
                if len(usadas) > 1 and not nombre:
                    p.nombre = f"Pista {i + 1} · Ch{p.canal + 1}"
                elif len(usadas) > 1:
                    p.nombre = f"{nombre} · Ch{p.canal + 1}"
                pr.pistas.append(p)
        for k, p in enumerate(pr.pistas):
            p.ci = k
            pg = [m.program for t, m in p.extras if m.type == "program_change"]
            p.programa = pg[0] if pg else 0
        pr.reconstruir()
        return pr

    def guardar(self, ruta):
        mid = mido.MidiFile(type=1, ticks_per_beat=self.ppq)
        t0 = mido.MidiTrack()
        t0.append(mido.MetaMessage("track_name", name="Tempo", time=0))
        t0.append(mido.MetaMessage("time_signature", numerator=self.compas[0], denominator=self.compas[1],
                                   clocks_per_click=24, notated_32nd_notes_per_beat=8, time=0))
        prev = 0
        for t, u in sorted(self.tempos):
            t0.append(mido.MetaMessage("set_tempo", tempo=int(u), time=t - prev))
            prev = t
        mid.tracks.append(t0)
        for p in self.pistas:
            ev = [(0, -1, mido.MetaMessage("track_name", name=p.nombre))]
            for n in p.notas:
                ev.append((n.t, 2, mido.Message("note_on", channel=p.canal, note=n.p, velocity=n.v)))
                ev.append((n.t + n.d, 0, mido.Message("note_off", channel=p.canal, note=n.p, velocity=0)))
            for t, m in p.extras:
                ev.append((t, 1, m))
            ev.sort(key=lambda e: (e[0], e[1]))
            tr, prev = mido.MidiTrack(), 0
            for t, _, m in ev:
                tr.append(m.copy(time=int(t - prev)))
                prev = t
            mid.tracks.append(tr)
        mid.save(ruta)
        self.ruta, self.modificado = ruta, False

    # ---------------- snapshots (deshacer) ----------------
    def snapshot(self):
        return dict(tempos=list(self.tempos), compas=self.compas, pistas=[
            (p.nombre, p.canal, p.programa, p.ci, p.visible, p.mute, p.solo, p.practica,
             [(n.p, n.t, n.d, n.v, n.c) for n in p.notas], list(p.extras), p.custom) for p in self.pistas])

    def restaurar(self, s):
        self.tempos, self.compas, self.pistas = list(s["tempos"]), s["compas"], []
        for nom, ch, prog, ci, vis, mu, so, pra, notas, ex, cus in s["pistas"]:
            p = Pista(nom, ch, ci)
            p.programa, p.visible, p.mute, p.solo, p.practica = prog, vis, mu, so, pra
            p.notas = [Nota(*a) for a in notas]
            p.extras, p.custom = list(ex), cus
            self.pistas.append(p)

    # ---------------- tiempos ----------------
    def reconstruir(self):
        ppq = self.ppq
        d = {}
        for t, u in self.tempos:
            d[t] = u
        tem = sorted(d.items())
        if not tem or tem[0][0] > 0:
            tem.insert(0, (0, 500000))
        self.tempos = tem
        self._tt, self._ts, self._tu = [], [], []
        seg = 0.0
        for i, (t, u) in enumerate(tem):
            if i:
                pt, pu = tem[i - 1]
                seg += (t - pt) * pu / (ppq * 1e6)
            self._tt.append(t)
            self._ts.append(seg)
            self._tu.append(u)
        f = self.tick_a_seg
        notas, ev = [], []
        for pi in self.pistas:
            for n in pi.notas:
                n.pista = pi
                n.ini, n.fin = f(n.t), f(n.t + n.d)
                notas.append(n)
                ev.append((n.ini, 2, pi, 0x90 | n.c, n.p, n.v))
                ev.append((n.fin, 0, pi, 0x80 | n.c, n.p, 0))
            for tick, m in pi.extras:
                b = m.bytes()
                ev.append((f(tick), 1, pi, b[0], b[1], b[2] if len(b) > 2 else 0))
        notas.sort(key=lambda n: n.ini)
        ev.sort(key=lambda e: (e[0], e[1]))
        self.notas, self.eventos = notas, ev
        self.inis = [n.ini for n in notas]
        self.ev_t = [e[0] for e in ev]
        self.duracion = max((n.fin for n in notas), default=0.0)
        self.max_dur = min(25.0, max((n.fin - n.ini for n in notas), default=1.0))
        self.rango = (min((n.p for n in notas), default=48), max((n.p for n in notas), default=84))
        bins = [0] * 160
        if self.duracion > 0:
            for n in notas:
                bins[min(159, int(n.ini / self.duracion * 160))] += 1
        m = max(bins) or 1
        self.perfil = [b / m for b in bins]

    def tick_a_seg(self, tick):
        i = max(0, bisect.bisect_right(self._tt, tick) - 1)
        return self._ts[i] + (tick - self._tt[i]) * self._tu[i] / (self.ppq * 1e6)

    def seg_a_tick(self, seg):
        i = max(0, bisect.bisect_right(self._ts, seg) - 1)
        return self._tt[i] + (seg - self._ts[i]) * self.ppq * 1e6 / self._tu[i]

    @property
    def bpm(self):
        return 60e6 / self.tempos[0][1]

    def ticks_compas(self):
        return int(self.ppq * 4 / self.compas[1]) * self.compas[0]

    def nombre(self):
        return os.path.basename(self.ruta) if self.ruta else "Sin título"


# =====================================================================
#  SALIDA DE AUDIO (puerto MIDI del sistema o SoundFont con FluidSynth)
# =====================================================================
class Audio:
    def __init__(self):
        self.out = None
        self.puertos, self.entradas = [], []
        self.idx = -1
        self.nombre = "Sin salida"
        self.activo = False
        self.vol = 1.0
        self.fluid = None
        self.sf2 = ""
        self.entrada = None
        self.idx_entrada = -1
        self.encendidas = set()
        if HAY_PYGAME_MIDI:
            try:
                pygame.midi.init()
            except Exception as e:
                print("[AVISO] pygame.midi:", e)
        self.refrescar()

    @property
    def modo(self):
        return "SoundFont (FluidSynth)" if self.fluid else "Puerto MIDI del sistema"

    def refrescar(self):
        self.puertos, self.entradas = [], []
        if not HAY_PYGAME_MIDI:
            return
        try:
            for i in range(pygame.midi.get_count()):
                _, nom, ent, sal, _ = pygame.midi.get_device_info(i)
                nom = nom.decode("utf-8", "ignore") if isinstance(nom, bytes) else str(nom)
                (self.puertos if sal else self.entradas if ent else []).append((i, nom))
        except Exception:
            pass

    def abrir_salida(self, k):
        self.silenciar()
        self._cerrar_out()
        if not self.puertos:
            self.activo, self.idx, self.nombre = False, -1, "Sin salida"
            return
        self.idx = k % len(self.puertos)
        pid, nom = self.puertos[self.idx]
        try:
            self.out = pygame.midi.Output(pid)
            self.nombre, self.activo = nom, True
        except Exception as e:
            print("[AVISO] No se pudo abrir la salida:", e)
            self.out, self.activo = None, False

    def abrir_por_defecto(self, preferido=""):
        self.refrescar()
        k = 0
        for i, (_, nom) in enumerate(self.puertos):
            if preferido and nom == preferido:
                k = i
                break
            if not preferido and "through" not in nom.lower() and k == 0 and i > 0 and \
                    "through" in self.puertos[0][1].lower():
                k = i
        self.abrir_salida(k)

    def abrir_entrada(self, k):
        if self.entrada is not None:
            try:
                self.entrada.close()
            except Exception:
                pass
            self.entrada = None
        self.idx_entrada = k
        if 0 <= k < len(self.entradas):
            try:
                self.entrada = pygame.midi.Input(self.entradas[k][0])
            except Exception as e:
                print("[AVISO] No se pudo abrir la entrada:", e)

    def leer_entrada(self):
        out = []
        if self.entrada is not None:
            try:
                while self.entrada.poll():
                    for (st, d1, d2, _), _t in self.entrada.read(32):
                        out.append((st, d1, d2))
            except Exception:
                pass
        return out

    def cargar_sf2(self, ruta):
        if _fluidsynth is None:
            return "Instala pyfluidsynth (pip install pyfluidsynth) y FluidSynth para usar SoundFonts."
        try:
            fs = self.fluid or _fluidsynth.Synth(gain=0.7)
            if self.fluid is None:
                fs.start()
            sid = fs.sfload(ruta)
            if sid < 0:
                return "No se pudo cargar el SoundFont."
            for ch in range(16):
                fs.program_select(ch, sid, 128 if ch == 9 else 0, 0)
            self.fluid, self.sf2 = fs, ruta
            return f"SoundFont cargado: {os.path.basename(ruta)}"
        except Exception as e:
            return f"Error FluidSynth: {e}"

    def usar_puerto(self):
        if self.fluid is not None:
            try:
                self.fluid.delete()
            except Exception:
                pass
            self.fluid = None

    def enviar(self, st, d1, d2=0):
        tipo, ch = st & 0xF0, st & 0x0F
        try:
            if self.fluid is not None:
                f = self.fluid
                if tipo == 0x90 and d2 > 0:
                    f.noteon(ch, d1, d2)
                elif tipo in (0x80, 0x90):
                    f.noteoff(ch, d1)
                elif tipo == 0xB0:
                    f.cc(ch, d1, d2)
                elif tipo == 0xC0:
                    f.program_change(ch, d1)
                elif tipo == 0xE0:
                    f.pitch_bend(ch, ((d2 << 7) | d1) - 8192)
            elif self.out is not None:
                if tipo == 0xC0:
                    self.out.write_short(st, d1)
                else:
                    self.out.write_short(st, d1, d2)
            else:
                return
            if tipo == 0x90 and d2 > 0:
                self.encendidas.add((ch, d1))
            elif tipo in (0x80, 0x90):
                self.encendidas.discard((ch, d1))
        except Exception:
            pass

    def nota_on(self, ch, p, v=96):
        self.enviar(0x90 | ch, p, max(1, min(127, int(v * self.vol))))

    def nota_off(self, ch, p):
        self.enviar(0x80 | ch, p, 0)

    def silenciar(self):
        for ch, p in list(self.encendidas):
            self.enviar(0x80 | ch, p, 0)
        self.encendidas.clear()
        for ch in range(16):
            self.enviar(0xB0 | ch, 123, 0)
            self.enviar(0xB0 | ch, 64, 0)

    def _cerrar_out(self):
        if self.out is not None:
            try:
                self.out.close()
            except Exception:
                pass
            self.out = None

    def cerrar(self):
        self.silenciar()
        self._cerrar_out()
        self.usar_puerto()
        if self.entrada is not None:
            try:
                self.entrada.close()
            except Exception:
                pass
        if HAY_PYGAME_MIDI:
            try:
                pygame.midi.quit()
            except Exception:
                pass


# =====================================================================
#  REPRODUCTOR (tiempo, bucle, metrónomo, modo práctica)
# =====================================================================
class Reproductor:
    def __init__(self, pr, audio):
        self.audio = audio
        self.t = -LEAD
        self.tocando = False
        self.vel = 1.0
        self.idx = 0
        self.loop = [None, None]
        self.loop_on = False
        self.metro = False
        self.ult_beat = -1
        self.practica = False
        self.esperando = False
        self.golpes = {}            # pitch -> instante (time.time) de pulsación
        self.set_proyecto(pr)

    def set_proyecto(self, pr):
        self.pr = pr
        self.loop = [None, None]
        self.reconstruido()
        self.buscar(-LEAD)

    def reconstruido(self):
        self.idx = bisect.bisect_left(self.pr.ev_t, self.t)
        self.pn = sorted((n for n in self.pr.notas if n.pista.practica), key=lambda n: n.ini)
        self.pi = 0
        for n in self.pn:
            n.listo = n.ini < self.t - 1e-6
        self.pi = bisect.bisect_left([n.ini for n in self.pn], self.t - 1e-6)

    def hay_solo(self):
        return any(p.solo for p in self.pr.pistas)

    def sonora(self, pista):
        if pista.mute or (self.practica and pista.practica):
            return False
        return not self.hay_solo() or pista.solo

    def buscar(self, t):
        self.audio.silenciar()
        self.t = clamp(t, -LEAD, self.pr.duracion + 1.0)
        self.idx = bisect.bisect_left(self.pr.ev_t, self.t)
        ultimo = {}
        for e in self.pr.eventos[:self.idx]:
            if e[1] == 1:
                ultimo[(e[3], e[4] if (e[3] & 0xF0) == 0xB0 else 0)] = e
        for e in ultimo.values():
            self.audio.enviar(e[3], e[4], e[5])
        self.reconstruido()
        self.ult_beat = int(self.pr.seg_a_tick(self.t) // (self.pr.ppq * 4 / self.pr.compas[1])) if self.t > 0 else -1

    def alternar(self):
        if not self.tocando and self.t >= self.pr.duracion + 0.9:
            self.buscar(-LEAD)
        self.tocando = not self.tocando
        if not self.tocando:
            self.audio.silenciar()

    def requeridas(self):
        if not (self.practica and self.esperando) or self.pi >= len(self.pn):
            return set()
        t0 = self.pn[self.pi].ini
        return {n.p for n in self.pn[self.pi:self.pi + 32] if abs(n.ini - t0) < 0.03 and not n.listo}

    def golpe(self, p):
        self.golpes[p] = time.time()

    def actualizar(self, dt):
        if not self.tocando:
            return
        pr = self.pr
        nuevo = self.t + dt * self.vel
        self.esperando = False
        if self.practica:
            ahora = time.time()
            while self.pi < len(self.pn):
                n = self.pn[self.pi]
                if n.listo:
                    self.pi += 1
                    continue
                if n.ini > nuevo:
                    break
                grupo = [m for m in self.pn[self.pi:self.pi + 32] if abs(m.ini - n.ini) < 0.03 and not m.listo]
                if all(ahora - self.golpes.get(m.p, -9) < 0.4 for m in grupo):
                    for m in grupo:
                        m.listo = True
                    self.pi += 1
                else:
                    nuevo, self.esperando = max(self.t, n.ini), True
                    break
        if self.loop_on and None not in self.loop and nuevo >= self.loop[1]:
            self.buscar(self.loop[0])
            return
        self.t = nuevo
        ev, n_ev = pr.eventos, len(pr.eventos)
        solo = self.hay_solo()
        while self.idx < n_ev and ev[self.idx][0] <= self.t:
            _, _, pista, st, d1, d2 = ev[self.idx]
            self.idx += 1
            tipo = st & 0xF0
            if tipo in (0x80, 0x90):
                if pista.mute or (solo and not pista.solo) or (self.practica and pista.practica):
                    continue
                if tipo == 0x90:
                    d2 = max(1, int(d2 * self.audio.vol))
            self.audio.enviar(st, d1, d2)
        if self.metro and self.t > 0:
            beat = int(pr.seg_a_tick(self.t) // (pr.ppq * 4 / pr.compas[1]))
            if beat != self.ult_beat:
                self.ult_beat = beat
                acento = beat % pr.compas[0] == 0
                self.audio.enviar(0x99, 76 if acento else 77, 100)
        if self.t >= pr.duracion + 1.0:
            self.tocando = False
            self.audio.silenciar()


# =====================================================================
#  PARTÍCULAS (capa aditiva)
# =====================================================================
class CometaLuz:
    def __init__(self, x, y, color):
        self.x, self.y = x + random.uniform(-4, 4), y
        a, v = random.uniform(-math.pi * 0.88, -math.pi * 0.12), random.uniform(130, 340)
        self.vx, self.vy = math.cos(a) * v, math.sin(a) * v
        self.vida = self.vida_max = random.uniform(0.28, 0.58)
        self.color = aclarar_color(color, 110)

    def actualizar(self, dt):
        self.vy += 460 * dt
        self.vx *= 0.985
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vida -= dt

    def dibujar(self, s):
        p = self.vida / self.vida_max
        pygame.draw.line(s, atenuar_aditivo(self.color, p * 0.55),
                         (self.x - self.vx * 0.045, self.y - self.vy * 0.045), (self.x, self.y), 2)
        pygame.draw.line(s, atenuar_aditivo((255, 255, 255), p * 0.85),
                         (self.x - self.vx * 0.012, self.y - self.vy * 0.012), (self.x, self.y), 1)


class PolvoEstelar:
    def __init__(self, x, y, color):
        self.x, self.y = x + random.uniform(-9, 9), y - random.uniform(0, 6)
        self.vx, self.vy = random.uniform(-28, 28), random.uniform(-130, -50)
        self.fase = random.uniform(0, 6.28)
        self.vida = self.vida_max = random.uniform(0.45, 0.95)
        self.color = aclarar_color(color, 120)

    def actualizar(self, dt):
        self.fase += 11 * dt
        self.x += (self.vx + math.sin(self.fase * 0.5) * 24) * dt
        self.y += self.vy * dt
        self.vida -= dt

    def dibujar(self, s):
        c = atenuar_aditivo(self.color, self.vida / self.vida_max * (0.65 + 0.35 * math.sin(self.fase)) * 0.9)
        x, y = int(self.x), int(self.y)
        pygame.draw.line(s, c, (x - 1, y), (x + 1, y))
        pygame.draw.line(s, c, (x, y - 1), (x, y + 1))


class DestelloCruz:
    def __init__(self, x, y, color):
        self.x, self.y = x + random.uniform(-8, 8), y - random.uniform(2, 14)
        self.vy, self.tam = random.uniform(-95, -35), random.uniform(4, 8)
        self.vida = self.vida_max = random.uniform(0.24, 0.45)
        self.color = aclarar_color(color, 130)

    def actualizar(self, dt):
        self.y += self.vy * dt
        self.vida -= dt

    def dibujar(self, s):
        p = self.vida / self.vida_max
        r, c, x, y = max(1, int(self.tam * p)), atenuar_aditivo(self.color, p * 0.85), int(self.x), int(self.y)
        pygame.draw.line(s, c, (x - r, y), (x + r, y))
        pygame.draw.line(s, c, (x, y - r), (x, y + r))


class OndaSuave:
    def __init__(self, x, y, color):
        self.x, self.y, self.radio = x, y, 3.0
        self.vida = self.vida_max = 0.24
        self.color = aclarar_color(color, 100)

    def actualizar(self, dt):
        self.radio += 115 * dt
        self.vida -= dt

    def dibujar(self, s):
        p = self.vida / self.vida_max
        if self.radio > 2:
            pygame.draw.circle(s, atenuar_aditivo(self.color, p ** 1.4 * 0.75), (int(self.x), int(self.y)),
                               int(self.radio), 1)


class DestelloImpacto:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        self.color = aclarar_color(color, 120)
        self.vida = self.vida_max = 0.16

    def actualizar(self, dt):
        self.vida -= dt

    def dibujar(self, s):
        p = self.vida / self.vida_max
        m = int(42 * p)
        if m > 2:
            x, y = int(self.x), int(self.y)
            pygame.draw.line(s, atenuar_aditivo(self.color, p * 0.8), (x - m, y), (x + m, y), 2)
            pygame.draw.line(s, atenuar_aditivo((255, 255, 255), p * 0.9), (x - m // 2, y), (x + m // 2, y), 1)


# =====================================================================
#  GEOMETRÍA DEL TECLADO
# =====================================================================
def calcular_geometria(ini, fin, ancho):
    blancas = [n for n in range(ini, fin + 1) if not es_negra(n)]
    aw = ancho / len(blancas)
    an = aw * 0.62
    geo, x = {}, 0.0
    for n in range(ini, fin + 1):
        if not es_negra(n):
            geo[n] = (x, aw, False)
            x += aw
        else:
            geo[n] = (x - an / 2, an, True)
    return geo


def rango_teclado(cfg, pr):
    nombre, a, b = RANGOS[cfg.rango]
    if a == 0:
        a, b = pr.rango
        a, b = a - 2, b + 2
        while b - a < 47:
            a, b = a - 1, b + 1
    a, b = max(0, a), min(127, b)
    while es_negra(a):
        a -= 1
    while es_negra(b):
        b += 1
    return a, b


def dibujar_nota(surf, r, col, forma, sonando):
    if r.w < 2 or r.h < 2:
        return
    claro = aclarar_color(col, 85)
    brillo = aclarar_color(col, 45)
    rad = {"Bloque": 1, "Cristal": 3, "Píldora": max(4, r.w // 2), "Neón Hueco": 5}.get(forma, 5)
    if forma == "Neón Hueco":
        pygame.draw.rect(surf, claro, r, 2, border_radius=rad)
        if r.w > 8 and r.h > 8:
            pygame.draw.rect(surf, col, r.inflate(-8, -8), 1, border_radius=3)
        return
    pygame.draw.rect(surf, col, r, border_radius=rad)
    if r.w > 6 and r.h > 6:
        if forma == "Bloque":
            pygame.draw.rect(surf, brillo, (r.x + 1, r.y + 1, r.w - 2, max(2, r.h // 4)))
        elif forma == "Cristal":
            pygame.draw.rect(surf, brillo, (r.x + 1, r.y + 1, max(2, r.w // 2), r.h - 2), border_radius=2)
            if r.h > 10:
                pygame.draw.line(surf, (255, 255, 255), (r.x + 2, r.y + 3), (r.right - 3, r.y + 3))
        else:
            pygame.draw.rect(surf, brillo, (r.x + int(r.w * .2), r.y + 2, int(r.w * .6), r.h - 4),
                             border_radius=max(2, rad - 2))
    pygame.draw.rect(surf, claro, r, 1, border_radius=rad)


# =====================================================================
#  SPRITES DE NOTA: forma + material + textura (con caché)
# =====================================================================
_spr_cache, _tile_cache, _img_cache = {}, {}, {}
BLANCO, NEGRO = (255, 255, 255), (0, 0, 0)


def _stops(st, f):
    for i in range(len(st) - 1):
        p0, c0 = st[i]
        p1, c1 = st[i + 1]
        if f <= p1:
            return mezclar(c0, c1, clamp((f - p0) / max(1e-6, p1 - p0), 0, 1))
    return st[-1][1]


def _vgrad(w, h, st):
    s = pygame.Surface((w, h))
    for y in range(h):
        pygame.draw.line(s, _stops(st, y / max(1, h - 1)), (0, y), (w, y))
    return s


def _hgrad(w, h, st):
    s = pygame.Surface((w, h))
    for x in range(w):
        pygame.draw.line(s, _stops(st, x / max(1, w - 1)), (x, 0), (x, h))
    return s


def _mascara(w, h, forma):
    k = 2
    W, H = w * k, h * k
    m = pygame.Surface((W, H), pygame.SRCALPHA)
    if forma == "Cristal":
        c = int(min(w * .34, 10) * k)
        pygame.draw.polygon(m, (255, 255, 255, 255), [(c, 0), (W - c, 0), (W, c), (W, H - c), (W - c, H), (c, H), (0, H - c), (0, c)])
    else:
        rad = {"Bloque": 3, "Cápsula": 7, "Píldora": w // 2}.get(forma, 6) * k
        pygame.draw.rect(m, (255, 255, 255, 255), (0, 0, W, H), border_radius=int(min(rad, W // 2, H // 2)))
    return pygame.transform.smoothscale(m, (w, h))


def _nucleo(w, h, col, forma, mat):
    d = pygame.draw
    rad = {"Bloque": 3, "Cápsula": 7, "Píldora": w // 2, "Cristal": 0}.get(forma, 6)
    rad = min(rad, w // 2, h // 2)
    core = pygame.Surface((w, h), pygame.SRCALPHA)
    mask = _mascara(w, h, forma)
    if forma == "Neón Hueco":
        core.fill((*oscurecer_color(col, 150), 70))
        d.rect(core, (*aclarar_color(col, 70), 255), (0, 0, w, h), 2, border_radius=rad)
        if w > 8 and h > 8:
            d.rect(core, (*col, 170), (3, 3, w - 6, h - 6), 1, border_radius=max(0, rad - 2))
        core.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return core
    vidrio = mat in ("Vidrio", "Gelatina")
    if vidrio:
        base = aclarar_color(col, 25 if mat == "Vidrio" else 8)
        for y in range(h):
            f = y / max(1, h - 1)
            if mat == "Vidrio":
                a = 150 + (60 - 150) * f * 2 if f < .5 else 60 + (125 - 60) * (f * 2 - 1)
            else:
                a = 232 + (205 - 232) * f * 2 if f < .5 else 205 + (228 - 205) * (f * 2 - 1)
            d.line(core, (*base, int(a)), (0, y), (w, y))
    else:
        if mat == "Mate":
            rgb = _vgrad(w, h, [(0, aclarar_color(col, 14)), (1, oscurecer_color(col, 24))])
        elif mat == "Metálica":
            rgb = _hgrad(w, h, [(0, mezclar(col, NEGRO, .55)), (.18, mezclar(col, BLANCO, .55)), (.42, mezclar(col, NEGRO, .15)),
                                (.62, mezclar(col, BLANCO, .75)), (.85, mezclar(col, NEGRO, .5)), (1, mezclar(col, NEGRO, .65))])
            rgb.blit(_vgrad(w, h, [(0, (255,) * 3), (1, (205,) * 3)]), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        elif mat == "Neón":
            rgb = _vgrad(w, h, [(0, oscurecer_color(col, 120)), (1, oscurecer_color(col, 165))])
        elif mat == "Gema":
            rgb = _vgrad(w, h, [(0, mezclar(col, BLANCO, .30)), (.5, col), (1, mezclar(col, NEGRO, .42))])
        else:
            rgb = _vgrad(w, h, [(0, mezclar(col, BLANCO, .28)), (.3, col), (1, mezclar(col, NEGRO, .30))])
        if forma == "Píldora" and mat != "Metálica":
            rgb.blit(_hgrad(w, h, [(0, (130,) * 3), (.28, (255,) * 3), (.65, (238,) * 3), (1, (105,) * 3)]), (0, 0),
                     special_flags=pygame.BLEND_RGB_MULT)
        elif forma == "Cápsula" and mat not in ("Metálica", "Mate"):
            rgb.blit(_hgrad(w, h, [(0, (200,) * 3), (.3, (255,) * 3), (1, (215,) * 3)]), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        core.blit(rgb, (0, 0))
    ov = pygame.Surface((w, h), pygame.SRCALPHA)
    cl = aclarar_color(col, 95)
    if forma == "Bloque":
        d.line(ov, (255, 255, 255, 170), (0, 0), (w, 0), 2)
        d.line(ov, (255, 255, 255, 110), (0, 0), (0, h), 2)
        d.line(ov, (0, 0, 0, 150), (0, h - 1), (w, h - 1), 2)
        d.line(ov, (0, 0, 0, 120), (w - 1, 0), (w - 1, h), 2)
        if w > 9:
            d.rect(ov, (255, 255, 255, 34), (3, 3, w - 6, h - 6))
            d.rect(ov, (255, 255, 255, 60), (3, 3, w - 6, h - 6), 1)
            d.rect(ov, (0, 0, 0, 40), (w - 6, 3, 3, h - 6))
    if forma == "Píldora":
        sx = max(1, int(w * .2))
        d.rect(ov, (255, 255, 255, 115), (sx, w // 4, max(2, int(w * .16)), max(1, h - w // 2)), border_radius=2)
    if mat == "Gema" or forma == "Cristal":
        m = max(2, int(min(w * .38, 14)))
        facetas = [([(0, 0), (w, 0), (w - m, m), (m, m)], (255, 255, 255, 80)),
                   ([(0, h), (w, h), (w - m, h - m), (m, h - m)], (0, 0, 0, 85)),
                   ([(0, 0), (m, m), (m, h - m), (0, h)], (255, 255, 255, 38)),
                   ([(w, 0), (w - m, m), (w - m, h - m), (w, h)], (0, 0, 0, 62))]
        for pts, c in facetas:
            d.polygon(ov, c, pts)
            d.polygon(ov, (255, 255, 255, 70), pts, 1)
        if mat == "Gema":
            cx, cy = int(w * .32), max(3, m // 2 + 1)
            d.line(ov, (255, 255, 255, 230), (cx - 4, cy), (cx + 4, cy))
            d.line(ov, (255, 255, 255, 230), (cx, cy - 4), (cx, cy + 4))
    elif mat in ("Estándar", "Gelatina") and forma != "Bloque":
        d.rect(ov, (255, 255, 255, 70 if mat == "Estándar" else 120), (2, 2, max(2, w - 4), max(3, min(10, w // 3))), border_radius=3)
    if mat == "Metálica":
        d.line(ov, (255, 255, 255, 150), (2, 1), (w - 3, 1))
    if mat == "Neón":
        d.rect(ov, (*aclarar_color(col, 70), 255), (0, 0, w, h), 2, border_radius=rad)
        if w > 8:
            d.rect(ov, (255, 255, 255, 160), (2, 2, w - 4, h - 4), 1, border_radius=max(0, rad - 1))
    elif vidrio:
        d.rect(ov, (*aclarar_color(col, 110), 235), (0, 0, w, h), 2, border_radius=rad)
        d.rect(ov, (255, 255, 255, 100), (max(2, int(w * .16)), 4, max(2, int(w * .2)), max(1, h - 8)), border_radius=2)
        if mat == "Gelatina":
            d.ellipse(ov, (255, 255, 255, 110), (int(w * .1), 3, int(w * .8), max(4, min(14, h // 3))))
    else:
        d.rect(ov, (*cl, 150), (0, 0, w, h), 1, border_radius=rad)
    core.blit(ov, (0, 0))
    core.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return core


def _tile(tex, f):
    k = (tex, round(f, 1))
    if k in _tile_cache:
        return _tile_cache[k]
    v = lambda dd: (max(0, 255 - int(dd * f)),) * 3
    d = pygame.draw
    modo = "mult"
    if tex == 1:
        t = pygame.Surface((8, 8)); t.fill(BLANCO); d.line(t, v(120), (0, 8), (8, 0), 2); d.line(t, v(120), (-4, 8), (4, 0), 2)
    elif tex == 2:
        t = pygame.Surface((8, 8)); t.fill(BLANCO); d.circle(t, v(120), (4, 4), 2)
    elif tex == 3:
        t = pygame.Surface((10, 10)); t.fill(BLANCO); d.line(t, v(130), (0, 0), (10, 0)); d.line(t, v(130), (0, 0), (0, 10))
    elif tex == 4:
        t = pygame.Surface((8, 8)); t.fill(v(90)); d.rect(t, BLANCO, (0, 0, 4, 4)); d.rect(t, BLANCO, (4, 4, 4, 4))
        d.line(t, v(40), (0, 0), (8, 0))
    elif tex == 5:
        rnd = random.Random(5)
        t = pygame.Surface((48, 48))
        for i in range(48):
            for j in range(48):
                t.set_at((i, j), v(rnd.randint(0, 110)))
    else:
        modo = "add"
        t = pygame.Surface((32, 32)); t.fill(NEGRO)
        c = (int(255 * f),) * 3
        for x, y in ((7, 5), (21, 18), (12, 27), (28, 8)):
            d.line(t, c, (x - 2, y), (x + 2, y)); d.line(t, c, (x, y - 2), (x, y + 2))
    _tile_cache[k] = (t, modo)
    return _tile_cache[k]


def _textura(spr, w, h, cfg):
    tex = cfg.textura
    if tex == 0:
        return
    f = cfg.tex_fuerza
    if tex == IDX_TEX_IMG:
        im = _img_cache.get(cfg.tex_img)
        if im is None and cfg.tex_img and os.path.exists(cfg.tex_img):
            try:
                im = _img_cache[cfg.tex_img] = pygame.image.load(cfg.tex_img).convert()
            except Exception:
                return
        if im is None:
            return
        t = pygame.transform.smoothscale(im, (w, max(8, int(im.get_height() * w / im.get_width())))).copy()
        t.fill((int(255 * f),) * 3, special_flags=pygame.BLEND_RGB_MULT)
        t.fill((int(255 * (1 - f)),) * 3, special_flags=pygame.BLEND_RGB_ADD)
        modo = "mult"
    else:
        t, modo = _tile(tex, f)
    ov = pygame.Surface((w, h))
    ov.fill(BLANCO if modo == "mult" else NEGRO)
    for y in range(0, h, t.get_height()):
        for x in range(0, w, t.get_width()):
            ov.blit(t, (x, y))
    spr.blit(ov, (0, 0), special_flags=pygame.BLEND_RGB_MULT if modo == "mult" else pygame.BLEND_RGB_ADD)


def sprite_nota(w, h, col, cfg):
    key = (w, h, col, cfg.forma, cfg.material, cfg.textura, round(cfg.tex_fuerza, 1),
           cfg.tex_img if cfg.textura == IDX_TEX_IMG else "")
    s = _spr_cache.get(key)
    if s is not None:
        return s
    if len(_spr_cache) > 900:
        _spr_cache.clear()
    forma, mat = FORMAS_NOTA[cfg.forma], MATERIALES[cfg.material]
    cap = max(18, w // 2 + 3)
    hc = 2 * cap + 4
    if h <= hc:
        s = _nucleo(w, h, col, forma, mat)
    else:
        core = _nucleo(w, hc, col, forma, mat)
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.blit(core, (0, 0), (0, 0, w, cap), special_flags=pygame.BLEND_RGBA_ADD)
        s.blit(core, (0, h - cap), (0, hc - cap, w, cap), special_flags=pygame.BLEND_RGBA_ADD)
        mid = pygame.transform.scale(core.subsurface((0, cap, w, 1)), (w, h - 2 * cap))
        s.blit(mid, (0, cap), special_flags=pygame.BLEND_RGBA_ADD)
    _textura(s, w, h, cfg)
    _spr_cache[key] = s
    return s


# =====================================================================
#  VISUALIZADOR: dibuja a un Surface propio (sirve para ventana y vídeo)
# =====================================================================
class Visor:
    def __init__(self):
        self.part = []
        self.tam = (0, 0)
        self.lienzo = self.fx = None
        self.ult_t = None
        self._bg = (None, None)
        self._guias = (None, None)
        self._geo = (None, None)
        self.haces = {}
        self.img = (None, None)
        self.ly = self.alto_tec = 0
        self.geo = {}
        self.fuente = None
        self._tabla = (None, [])
        self._niebla = (None, None)

    def asegurar(self, w, h):
        if self.tam != (w, h):
            self.tam = (w, h)
            self.lienzo = pygame.Surface((w, h)).convert()
            self.fx = pygame.Surface((w, h)).convert()
            self.haces.clear()

    def reiniciar(self):
        self.part.clear()
        self.ult_t = None

    def _fondo(self, w, h, cfg):
        k = (w, h, cfg.fondo, cfg.img_fondo, round(cfg.dim_fondo, 2), tuple(cfg.fondo_c1), tuple(cfg.fondo_c2))
        if self._bg[0] != k:
            c1, c2 = colores_fondo(cfg)
            s = degradado(w, h, c1, c2).copy()
            if cfg.img_fondo and os.path.exists(cfg.img_fondo):
                try:
                    if self.img[0] != cfg.img_fondo:
                        self.img = (cfg.img_fondo, pygame.image.load(cfg.img_fondo).convert())
                    im = self.img[1]
                    esc = max(w / im.get_width(), h / im.get_height())
                    im = pygame.transform.smoothscale(im, (int(im.get_width() * esc) + 1, int(im.get_height() * esc) + 1))
                    s.blit(im, ((w - im.get_width()) // 2, (h - im.get_height()) // 2))
                    vel = pygame.Surface((w, h), pygame.SRCALPHA)
                    vel.fill((0, 0, 0, int(255 * cfg.dim_fondo * 1.6)))
                    s.blit(vel, (0, 0))
                except Exception:
                    pass
            self._bg = (k, s)
        return self._bg[1]

    def _capa_guias(self, geo, w, ly, k):
        if self._guias[0] != k:
            s = pygame.Surface((w, ly), pygame.SRCALPHA)
            for n, (x, aw, neg) in geo.items():
                xi, wi = int(x), max(1, int(x + aw) - int(x))
                if neg:
                    pygame.draw.rect(s, (0, 0, 0, 70), (xi, 0, wi, ly))
                else:
                    pygame.draw.line(s, (255, 255, 255, 14), (xi, 0), (xi, ly))
                if n % 12 == 0:
                    pygame.draw.line(s, (255, 255, 255, 46), (xi, 0), (xi, ly))
            self._guias = (k, s)
        return self._guias[1]

    def _haz(self, w, col):
        k = (w, col)
        if k not in self.haces:
            if len(self.haces) > 200:
                self.haces.clear()
            s = pygame.Surface((w, 110))       # sin alfa: se suma con BLEND_ADD
            for x in range(w):
                hx = max(0.0, 1 - (abs(x - (w - 1) / 2) / (w / 2)) ** 2)
                for y in range(110):
                    f = 0.50 * (y / 110) ** 2.2 * hx
                    if f > 0.01:
                        s.set_at((x, y), atenuar_aditivo(col, f))
            self.haces[k] = s
        return self.haces[k]

    def _perspectiva(self, surf, w, ly, prof, cfg):
        k = clamp(1.0 - prof * 0.75, 0.22, 0.95)
        if self._tabla[0] != (w, ly, k):
            K = ly / (1 / k - 1)
            filas = []
            for y in range(0, ly, 2):
                sc = k + (1 - k) * ((y + 1) / ly)
                sy = int(clamp(ly - K * (1 / sc - 1), 0, ly - 1))
                wo = max(1, int(w * sc))
                filas.append((y, sy, wo, (w - wo) // 2))
            self._tabla = ((w, ly, k), filas)
        roll = surf.subsurface((0, 0, w, ly)).copy()
        surf.set_clip(pygame.Rect(0, 0, w, ly))
        surf.blit(self._fondo(w, ly + self.alto_tec, cfg), (0, 0), (0, 0, w, ly))
        esc = pygame.transform.scale
        for y, sy, wo, x in self._tabla[1]:
            surf.blit(esc(roll.subsurface((0, sy, w, 1)), (wo, 2)), (x, y))
        kf = (w, ly, cfg.fondo, tuple(cfg.fondo_c1))
        if self._niebla[0] != kf:
            c = colores_fondo(cfg)[0]
            fh = int(ly * 0.5)
            n = pygame.Surface((w, fh), pygame.SRCALPHA)
            for y in range(fh):
                pygame.draw.line(n, (*c, int(235 * (1 - y / fh) ** 1.6)), (0, y), (w, y))
            self._niebla = (kf, n)
        surf.blit(self._niebla[1], (0, 0))
        xi = int(w * (1 - k) / 2)
        for ancho, col in ((7, mezclar(C["fondo"], C["acento"], .35)), (3, C["acento"]), (1, (210, 200, 255))):
            pygame.draw.line(surf, col, (xi, 0), (0, ly), ancho)
            pygame.draw.line(surf, col, (w - xi, 0), (w, ly), ancho)
        surf.set_clip(None)

    def _nota(self, surf, r, col, cfg):
        if r.h > 2600 or r.w < 5 or r.h < 5:
            dibujar_nota(surf, r, col, FORMAS_NOTA[cfg.forma], False)
        else:
            surf.blit(sprite_nota(r.w, r.h, col, cfg), r.topleft)

    def _explosion(self, x, y, col, cp, luz):
        P = self.part
        if luz["destello"]:
            P.append(DestelloImpacto(x, y, col))
        for cls, k in ((CometaLuz, "cometas"), (PolvoEstelar, "polvo"), (DestelloCruz, "destellos"),
                       (OndaSuave, "ondas")):
            for _ in range(cp[k]):
                P.append(cls(x, y, col))

    def render(self, w, h, t, pr, cfg, dt, tocando, vivas=None, req=(), rango=(21, 108), esc=1.0,
               esperando=False):
        self.asegurar(w, h)
        surf, fx = self.lienzo, self.fx
        vivas = vivas or {}
        ini, fin = rango
        if self._geo[0] != (ini, fin, w):
            self._geo = ((ini, fin, w), calcular_geometria(ini, fin, w))
        geo = self._geo[1]
        alto_tec = int(clamp(h * 0.17, 72, 200))
        ly = h - alto_tec
        self.ly, self.alto_tec, self.geo = ly, alto_tec, geo
        pps = cfg.vel_caida * esc
        nombre_luz, luz = NIVELES_LUZ[cfg.luz]
        cp = MODOS_PARTICULAS[cfg.particulas][1]
        arco = cfg.paleta == IDX_ARCOIRIS
        pal = PALETAS[cfg.paleta][1]
        reflejo = MATERIALES[cfg.material] in REFLECTIVOS
        apr = 210 * esc

        surf.blit(self._fondo(w, h, cfg), (0, 0))
        surf.set_clip(pygame.Rect(0, 0, w, ly))
        surf.blit(self._capa_guias(geo, w, ly, (ini, fin, w, ly)), (0, 0))

        # líneas de compás / pulso
        if cfg.barras:
            beat = pr.ppq * 4 / pr.compas[1]
            t0, t1 = pr.seg_a_tick(t), pr.seg_a_tick(t + ly / pps)
            k0 = int(t0 // beat)
            for k in range(k0, min(k0 + 400, int(t1 // beat) + 2)):
                if k < 0:
                    continue
                y = int(ly - (pr.tick_a_seg(k * beat) - t) * pps)
                comp = k % pr.compas[0] == 0
                pygame.draw.line(surf, (70, 82, 120) if comp else (34, 40, 62), (0, y), (w, y), 2 if comp else 1)

        fx.fill((0, 0, 0))
        prev = self.ult_t if (self.ult_t is not None and 0 <= t - self.ult_t < 0.3) else t
        teclas = {}
        inis = pr.inis
        i0 = bisect.bisect_left(inis, t - pr.max_dur)
        i1 = bisect.bisect_right(inis, t + ly / pps)
        notas = pr.notas
        for i in range(i0, i1):
            n = notas[i]
            if n.fin < t or not n.pista.visible:
                continue
            g = geo.get(n.p)
            if g is None:
                continue
            x, aw, neg = g
            yb = ly - (n.ini - t) * pps
            hn = max(6.0, (n.fin - n.ini) * pps)
            yt = yb - hn
            if yt > ly:
                continue
            col = pal[(n.p % 12) % len(pal)] if arco else n.pista.color
            if cfg.brillo_vel:
                col = escalar_por_velocidad(col, n.v)
            if neg:
                col = oscurecer_color(col, 26)
            d3 = cfg.vista3d
            sonando = n.ini < t - 1e-6 or (n.ini <= t and not esperando)
            cx = x + aw / 2
            r = pygame.Rect(int(x) + 1, int(yt), max(3, int(aw) - 2), int(hn))
            if d3:
                pygame.draw.rect(surf, oscurecer_color(col, 105), r.move(0, 7), border_radius=5)
            if sonando:
                teclas[n.p] = col
                if luz["haz"]:
                    bw = max(6, int(aw * 1.15))
                    surf.blit(self._haz(bw, col), (int(cx - bw / 2), ly - 95), special_flags=pygame.BLEND_ADD)
                if tocando:
                    if prev < n.ini <= t:
                        if len(self.part) < cfg.max_part:
                            self._explosion(cx, ly, col, cp, luz)
                    elif len(self.part) < cfg.max_part and cp["cometas"]:
                        if random.random() < 18 * dt:
                            self.part.append(CometaLuz(cx, ly, col))
                        if random.random() < 21 * dt:
                            self.part.append(PolvoEstelar(cx, ly, col))
                if luz["halo"]:
                    for infl, m in ((12, .10), (7, .17), (3, .28)):
                        pygame.draw.rect(fx, atenuar_aditivo(col, m * (1.4 if nombre_luz == "Ultra" else 1)),
                                         r.inflate(infl, infl), border_radius=8)
                self._nota(surf, r, aclarar_color(col, 55), cfg)
                if luz["saber"] and r.w > 6:
                    nw = max(2, int(r.w * 0.32))
                    pygame.draw.rect(surf, (255, 255, 255), (r.centerx - nw // 2, r.y + 2, nw, max(2, r.h - 4)),
                                     border_radius=2)
            else:
                self._nota(surf, r, col, cfg)
                dist = ly - yb
                if cfg.prebrillo > 0 and 0 < dist < apr:
                    f = (1 - dist / apr) ** 1.7 * cfg.prebrillo
                    zona = pygame.Rect(r.x, r.bottom - min(r.h, 90), r.w, min(r.h, 90))
                    for infl, m in ((14, .07), (7, .13), (2, .22)):
                        pygame.draw.rect(fx, atenuar_aditivo(col, m * f * 2.6), zona.inflate(infl, infl), border_radius=8)
                    pygame.draw.rect(fx, atenuar_aditivo(BLANCO, f * .22), zona.inflate(-2, -2), border_radius=6)
                    pygame.draw.ellipse(fx, atenuar_aditivo(col, f * .45), (cx - aw * .7, ly - 7, aw * 1.4, 14))
            if reflejo and r.h > 16 and r.w > 6:
                gy = int((t * 70 + n.p * 41) % (ly + 160)) - 80
                if r.y + 3 < gy < r.bottom - 3:
                    pygame.draw.line(fx, atenuar_aditivo(BLANCO, .38), (r.x + 2, gy + 3), (r.right - 3, gy - 3), 2)

        for p in self.part:
            if tocando:
                p.actualizar(dt)
            if p.vida > 0:
                p.dibujar(fx)
        self.part = [p for p in self.part if p.vida > 0]
        surf.blit(fx, (0, 0), special_flags=pygame.BLEND_ADD)
        surf.set_clip(None)
        self.ult_t = t
        if cfg.vista3d:
            self._perspectiva(surf, w, ly, cfg.prof3d, cfg)

        self._teclado(surf, geo, w, ly, alto_tec, teclas, vivas, req, cfg)
        return surf

    def _teclado(self, surf, geo, w, ly, alto, teclas, vivas, req, cfg):
        if self.fuente is None:
            self.fuente = pygame.font.SysFont("segoeui,dejavusans,arial", 10, bold=True)
        pygame.draw.rect(surf, (12, 14, 22), (0, ly - 2, w, alto + 2))
        todas = dict(teclas)
        todas.update(vivas)
        for n, (x, aw, neg) in geo.items():
            if neg:
                continue
            xi, wi = int(x), max(1, int(x + aw) - int(x))
            r = pygame.Rect(xi, ly, wi - 1, alto - 2)
            if n in todas:
                c = aclarar_color(todas[n], 40)
                pygame.draw.rect(surf, c, r, border_bottom_left_radius=5, border_bottom_right_radius=5)
                pygame.draw.rect(surf, mezclar(c, (255, 255, 255), .45), (r.x, r.y, r.w, 6))
                pygame.draw.rect(surf, oscurecer_color(c, 70), (r.x, r.bottom - 10, r.w, 10),
                                 border_bottom_left_radius=5, border_bottom_right_radius=5)
            else:
                pygame.draw.rect(surf, (244, 246, 250), r, border_bottom_left_radius=5, border_bottom_right_radius=5)
                pygame.draw.rect(surf, (198, 204, 216), (r.x, r.bottom - 9, r.w, 9),
                                 border_bottom_left_radius=5, border_bottom_right_radius=5)
            if cfg.nombres and (n % 12 == 0 or wi >= 22) and wi >= 13:
                texto(surf, self.fuente, nombre_nota(n) if n % 12 == 0 else NOMBRES_NOTAS[n % 12],
                      (r.centerx, r.bottom - 17), (120, 128, 150) if n not in todas else (20, 24, 34), "centro")
            if n in req:
                pygame.draw.circle(surf, C["acento2"], (r.centerx, r.bottom - 34), max(3, wi // 4))
        for n, (x, aw, neg) in geo.items():
            if not neg:
                continue
            r = pygame.Rect(int(x), ly, int(aw), int((alto - 2) * 0.62))
            if n in todas:
                c = aclarar_color(todas[n], 15)
            else:
                c = (24, 26, 36)
            pygame.draw.rect(surf, c, r, border_bottom_left_radius=4, border_bottom_right_radius=4)
            pygame.draw.rect(surf, aclarar_color(c, 34) if n not in todas else aclarar_color(c, 70),
                             (r.x + 2, r.y, r.w - 4, r.h - 7), border_bottom_left_radius=3, border_bottom_right_radius=3)
            if n in req:
                pygame.draw.circle(surf, C["acento2"], (r.centerx, r.bottom - 10), max(3, r.w // 4))
        pygame.draw.line(surf, (225, 232, 255), (0, ly), (w, ly), 2)
        pygame.draw.line(surf, C["acento"], (0, ly - 2), (w, ly - 2), 2)

    def tecla_en(self, x, y):
        """Devuelve la nota bajo (x, y) en coordenadas del lienzo, o None."""
        if y < self.ly:
            return None
        neg_h = (self.alto_tec - 2) * 0.62
        if y - self.ly <= neg_h:
            for n, (gx, aw, neg) in self.geo.items():
                if neg and gx <= x < gx + aw:
                    return n
        for n, (gx, aw, neg) in self.geo.items():
            if not neg and gx <= x < gx + aw:
                return n
        return None


def crear_icono(S=256):
    """Icono de la app: notas que caen sobre un piano, con brillo."""
    P = lambda v: int(v * S)
    ic = pygame.Surface((S, S), pygame.SRCALPHA)
    ic.blit(degradado(S, S, (66, 36, 150), (6, 8, 22)), (0, 0))
    glow = pygame.Surface((S, S), pygame.SRCALPHA)
    for i in range(16, 0, -1):
        pygame.draw.circle(glow, (0, 220, 200, 4 + (16 - i) * 2), (P(.5), P(.64)), int(P(.045) * i))
    ic.blit(glow, (0, 0))
    x0, kw, kh, ky = P(.11), P(.78) // 7, P(.27), P(.67)
    TEAL, VIO, ROSA = (0, 235, 205), (160, 120, 255), (255, 95, 170)
    notas = [(1, .10, .56, TEAL), (3, .24, .62, VIO), (5, .06, .40, ROSA), (2, .46, .62, ROSA), (6, .30, .62, TEAL)]
    lit = {}
    for ki, a, b, col in notas:
        x = x0 + ki * kw + int(kw * .12)
        r = pygame.Rect(x, P(a), int(kw * .76), P(b - a))
        g = pygame.Surface((S, S), pygame.SRCALPHA)
        pygame.draw.rect(g, (*col, 55), r.inflate(P(.05), P(.05)), border_radius=P(.04))
        pygame.draw.rect(g, (*col, 90), r.inflate(P(.025), P(.025)), border_radius=P(.03))
        ic.blit(g, (0, 0))
        pygame.draw.rect(ic, col, r, border_radius=P(.025))
        pygame.draw.rect(ic, aclarar_color(col, 80), r.inflate(-int(r.w * .5), -P(.03)), border_radius=P(.02))
        if b > .55:
            lit[ki] = col
    for i in range(7):
        c = lit.get(i, (244, 246, 252))
        pygame.draw.rect(ic, c, (x0 + i * kw + 2, ky, kw - 3, kh), border_bottom_left_radius=P(.02),
                         border_bottom_right_radius=P(.02))
    for i in (1, 2, 4, 5, 6):
        pygame.draw.rect(ic, (16, 18, 28), (x0 + i * kw - int(kw * .27), ky, int(kw * .54), int(kh * .62)),
                         border_bottom_left_radius=P(.012), border_bottom_right_radius=P(.012))
    pygame.draw.line(ic, (255, 255, 255), (P(.08), P(.655)), (P(.92), P(.655)), max(2, P(.012)))
    pygame.draw.rect(ic, (255, 255, 255, 60), (0, 0, S, S), max(2, P(.012)), border_radius=P(.22))
    mask = pygame.Surface((S, S), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, S, S), border_radius=P(.22))
    ic.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return ic


# =====================================================================
#  TOOLKIT DE INTERFAZ (modo inmediato, dibujado propio)
# =====================================================================
class Fila:
    """Ayuda para colocar widgets en horizontal."""
    def __init__(self, x, y, h, gap=6):
        self.x, self.y, self.h, self.gap = x, y, h, gap

    def rect(self, w):
        r = pygame.Rect(self.x, self.y, w, self.h)
        self.x += w + self.gap
        return r

    def sep(self, w=10):
        self.x += w


def _icono(nombre, s, c, col):
    x, y = c
    k = 7
    d = pygame.draw
    if nombre == "play":
        d.polygon(s, col, [(x - 5, y - 8), (x - 5, y + 8), (x + 8, y)])
    elif nombre == "pausa":
        d.rect(s, col, (x - 7, y - 8, 5, 16), border_radius=1)
        d.rect(s, col, (x + 2, y - 8, 5, 16), border_radius=1)
    elif nombre == "stop":
        d.rect(s, col, (x - 7, y - 7, 14, 14), border_radius=2)
    elif nombre == "inicio":
        d.rect(s, col, (x - 8, y - 7, 3, 14))
        d.polygon(s, col, [(x + 7, y - 7), (x + 7, y + 7), (x - 4, y)])
    elif nombre == "cursor":
        d.polygon(s, col, [(x - 5, y - 8), (x - 5, y + 6), (x - 1, y + 3), (x + 2, y + 8), (x + 4, y + 7),
                           (x + 1, y + 2), (x + 6, y + 2)])
    elif nombre == "lapiz":
        d.polygon(s, col, [(x + 7, y - 7), (x + 3, y - 8), (x - 7, y + 2), (x - 8, y + 8), (x - 2, y + 7), (x + 8, y - 3)])
    elif nombre == "borrar":
        d.line(s, col, (x - k, y - k), (x + k, y + k), 3)
        d.line(s, col, (x - k, y + k), (x + k, y - k), 3)
    elif nombre in ("undo", "redo"):
        sg = 1 if nombre == "undo" else -1
        d.arc(s, col, (x - 8, y - 6, 16, 14), -0.2 if sg > 0 else 0.34, 2.84 if sg > 0 else 3.34, 2)
        d.polygon(s, col, [(x - sg * 9, y - 1), (x - sg * 2, y - 9), (x - sg * 2, y + 3)])
    elif nombre == "mas":
        d.line(s, col, (x - 6, y), (x + 6, y), 2)
        d.line(s, col, (x, y - 6), (x, y + 6), 2)
    elif nombre == "menos":
        d.line(s, col, (x - 6, y), (x + 6, y), 2)
    elif nombre == "ojo":
        d.ellipse(s, col, (x - 8, y - 5, 16, 10), 2)
        d.circle(s, col, (x, y), 3)
    elif nombre == "menu":
        for dy in (-6, 0, 6):
            d.line(s, col, (x - 7, y + dy), (x + 7, y + dy), 2)
    elif nombre == "loop":
        d.rect(s, col, (x - 8, y - 5, 16, 10), 2, border_radius=5)
        d.polygon(s, col, [(x + 3, y - 9), (x + 3, y - 1), (x + 9, y - 5)])
    elif nombre == "metro":
        d.polygon(s, col, [(x - 6, y + 8), (x + 6, y + 8), (x + 2, y - 8), (x - 2, y - 8)], 2)
        d.line(s, col, (x, y + 4), (x + 5, y - 5), 2)
    elif nombre == "nota":
        d.circle(s, col, (x - 3, y + 5), 4)
        d.line(s, col, (x + 1, y + 5), (x + 1, y - 8), 2)
        d.line(s, col, (x + 1, y - 8), (x + 7, y - 4), 2)


class UI:
    def __init__(self):
        n = "segoeui,inter,helveticaneue,ubuntu,dejavusans,arial"
        self.f_s = pygame.font.SysFont(n, 12)
        self.f_m = pygame.font.SysFont(n, 14)
        self.f_b = pygame.font.SysFont(n, 15, bold=True)
        self.f_t = pygame.font.SysFont(n, 21, bold=True)
        self.abierto = None       # id del desplegable abierto
        self.arrastre = None
        self.clip = None
        self.dd_off = 0
        self.eventos = []
        self.raton = (0, 0)
        self.clic = self.clic_der = None
        self.mantiene = False
        self.rueda = 0
        self.teclas = []
        self.overlays = []
        self.tip = None

    def frame(self, eventos):
        self.eventos = eventos
        self.raton = pygame.mouse.get_pos()
        self.mantiene = pygame.mouse.get_pressed()[0]
        self.clic = self.clic_der = None
        self.rueda = 0
        self.teclas = []
        for e in eventos:
            if e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1:
                    self.clic = e.pos
                elif e.button == 3:
                    self.clic_der = e.pos
            elif e.type == pygame.MOUSEWHEEL:
                self.rueda += e.y
            elif e.type == pygame.KEYDOWN:
                self.teclas.append(e)
        if not self.mantiene:
            self.arrastre = None
        self.overlays, self.tip = [], None

    def ctrl(self):
        return bool(pygame.key.get_mods() & pygame.KMOD_CTRL)

    def shift(self):
        return bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)

    def _en(self, rect, pos):
        if pos is None or self.abierto is not None:
            return False
        if self.clip is not None and not self.clip.collidepoint(pos):
            return False
        return rect.collidepoint(pos)

    # ------------------------------ widgets ------------------------------
    def boton(self, surf, rect, txt="", icono=None, activo=False, estilo="n", tip=None, on=True, fuente=None):
        rect = pygame.Rect(rect)
        sobre = on and self._en(rect, self.raton)
        if sobre and tip:
            self.tip = tip
        if not on:
            bg, fg = C["panel"], C["tenue"]
        elif activo:
            bg, fg = (C["acento"] if estilo != "peligro" else C["peligro"]), (255, 255, 255)
        elif estilo == "acento":
            bg, fg = mezclar(C["acento"], (255, 255, 255), .15 if sobre else 0), (255, 255, 255)
        elif estilo == "peligro":
            bg, fg = (C["peligro"] if sobre else mezclar(C["panel2"], C["peligro"], .25)), C["texto"]
        elif estilo == "plano":
            bg, fg = (C["panel3"] if sobre else C["panel2"]), C["texto"]
        else:
            bg, fg = (C["panel3"] if sobre else C["panel2"]), C["texto"]
        if sobre and self.mantiene:
            bg = oscurecer_color(bg, 14)
        rr(surf, bg, rect, 8)
        if estilo == "n" and not activo:
            rr(surf, C["borde"], rect, 8, 1)
        if icono:
            _icono(icono, surf, (int(rect.centerx - (len(txt) * 3.2 if txt else 0)), rect.centery), fg)
        if txt:
            texto(surf, fuente or self.f_m, txt, (rect.centerx + (12 if icono else 0), rect.centery), fg, "centro")
        return bool(on and self._en(rect, self.clic))

    def casilla(self, surf, rect, txt, valor, tip=None):
        rect = pygame.Rect(rect)
        sobre = self._en(rect, self.raton)
        if sobre and tip:
            self.tip = tip
        caja = pygame.Rect(rect.x, rect.centery - 9, 18, 18)
        rr(surf, C["acento"] if valor else C["panel3"], caja, 5)
        if valor:
            pygame.draw.lines(surf, (255, 255, 255), False,
                              [(caja.x + 4, caja.centery), (caja.x + 8, caja.bottom - 5), (caja.right - 4, caja.y + 5)], 2)
        else:
            rr(surf, C["borde"], caja, 5, 1)
        texto(surf, self.f_m, txt, (rect.x + 28, rect.centery), C["texto"] if sobre else C["texto"])
        if self._en(rect, self.clic):
            return not valor
        return valor

    def deslizador(self, surf, id, rect, v, mn, mx, paso=None, color=None):
        rect = pygame.Rect(rect)
        zona = rect.inflate(0, 10)
        if self.abierto is None and self.clic and self._en(zona, self.clic):
            self.arrastre = id
        if self.arrastre == id and self.mantiene:
            f = clamp((self.raton[0] - rect.x) / max(1, rect.w), 0, 1)
            v = mn + f * (mx - mn)
            if paso:
                v = round(v / paso) * paso
        f = clamp((v - mn) / (mx - mn), 0, 1)
        py = rect.centery
        rr(surf, C["panel3"], (rect.x, py - 3, rect.w, 6), 3)
        if f > 0:
            rr(surf, color or C["acento"], (rect.x, py - 3, max(6, int(rect.w * f)), 6), 3)
        kx = rect.x + int(rect.w * f)
        sobre = self._en(zona, self.raton) or self.arrastre == id
        pygame.draw.circle(surf, (255, 255, 255), (kx, py), 8 if sobre else 6)
        return v

    def desplegable(self, surf, id, rect, opciones, idx):
        rect = pygame.Rect(rect)
        abierto = self.abierto == id
        sobre = (self.abierto is None and self._en(rect, self.raton)) or abierto
        rr(surf, C["panel3"] if sobre else C["panel2"], rect, 8)
        rr(surf, C["acento"] if abierto else C["borde"], rect, 8, 1)
        txt = opciones[idx] if 0 <= idx < len(opciones) else "—"
        while self.f_m.size(txt)[0] > rect.w - 34 and len(txt) > 3:
            txt = txt[:-2]
        texto(surf, self.f_m, txt, (rect.x + 10, rect.centery))
        pygame.draw.polygon(surf, C["tenue"], [(rect.right - 18, rect.centery - 3), (rect.right - 8, rect.centery - 3),
                                               (rect.right - 13, rect.centery + 3)])
        if not abierto:
            if self._en(rect, self.clic):
                self.abierto, self.dd_off = id, 0
            return idx
        ih = 26
        vis = min(len(opciones), 12, max(3, (surf.get_height() - 20) // ih))
        ly = rect.bottom + 2
        if ly + vis * ih > surf.get_height() - 4:
            ly = max(4, rect.y - vis * ih - 2)
        lista = pygame.Rect(rect.x, ly, max(rect.w, 150), vis * ih)
        if lista.collidepoint(self.raton) and self.rueda:
            self.dd_off = clamp(self.dd_off - self.rueda, 0, max(0, len(opciones) - vis))
        off = self.dd_off
        res = idx
        if self.clic:
            if lista.collidepoint(self.clic):
                res = off + (self.clic[1] - lista.y) // ih
            if not rect.collidepoint(self.clic) or lista.collidepoint(self.clic):
                self.abierto = None
            else:
                self.abierto = None
            self.clic = None

        def pintar(s, lista=lista, opciones=opciones, off=off, vis=vis, idx=idx):
            rr(s, (10, 12, 20), lista.inflate(6, 6), 10)
            rr(s, C["borde"], lista.inflate(6, 6), 10, 1)
            for i in range(vis):
                j = off + i
                if j >= len(opciones):
                    break
                r = pygame.Rect(lista.x, lista.y + i * ih, lista.w, ih)
                if r.collidepoint(pygame.mouse.get_pos()):
                    rr(s, C["panel3"], r.inflate(-4, -2), 6)
                if j == idx:
                    rr(s, C["acento"], (r.x + 4, r.y + 7, 4, ih - 14), 2)
                texto(s, self.f_m, opciones[j], (r.x + 16, r.centery))
        self.overlays.append(pintar)
        return res

    def selector_color(self, surf, id, rect, color, tip=None):
        rect = pygame.Rect(rect)
        abierto = self.abierto == id
        sobre = self._en(rect, self.raton) or abierto
        if sobre and tip and not abierto:
            self.tip = tip
        rr(surf, color, rect, 7)
        rr(surf, (255, 255, 255) if sobre else C["borde"], rect, 7, 2 if sobre else 1)
        if not abierto:
            if self._en(rect, self.clic):
                self.abierto = id
                self.cp = list(colorsys.rgb_to_hsv(*(c / 255 for c in color)))
                self.cp_dirty = False
                self.clic = None
            return color
        W, H = 236, 190
        sw, sh = surf.get_size()
        x = rect.x - W - 10
        if x < 6:
            x = min(rect.right + 10, sw - W - 6)
        pop = pygame.Rect(x, clamp(rect.y - 40, 6, sh - H - 6), W, H)
        sv = pygame.Rect(pop.x + 10, pop.y + 10, W - 20, 104)
        hb = pygame.Rect(pop.x + 10, sv.bottom + 10, W - 20, 16)
        pres = [(255, 90, 90), (255, 150, 40), (255, 214, 60), (98, 214, 64), (0, 214, 190), (46, 148, 255),
                (112, 96, 255), (190, 90, 255), (255, 95, 170), (255, 255, 255), (150, 160, 180), (24, 26, 36)]
        pr_rects = [pygame.Rect(pop.x + 10 + i * 18, hb.bottom + 12, 16, 16) for i in range(12)]
        h, s_, v = self.cp
        if self.clic:
            c = self.clic
            if sv.collidepoint(c):
                self.arrastre = "cp_sv"
            elif hb.collidepoint(c):
                self.arrastre = "cp_h"
            else:
                for i, pr in enumerate(pr_rects):
                    if pr.collidepoint(c):
                        h, s_, v = colorsys.rgb_to_hsv(*(q / 255 for q in pres[i]))
                        self.cp_dirty = True
            if not pop.inflate(8, 8).collidepoint(c) and not rect.collidepoint(c):
                self.abierto = None
            elif rect.collidepoint(c):
                self.abierto = None
            self.clic = None
        if self.arrastre == "cp_sv" and self.mantiene:
            self.cp_dirty = True
            s_ = clamp((self.raton[0] - sv.x) / sv.w, 0, 1)
            v = 1 - clamp((self.raton[1] - sv.y) / sv.h, 0, 1)
        elif self.arrastre == "cp_h" and self.mantiene:
            self.cp_dirty = True
            h = clamp((self.raton[0] - hb.x) / hb.w, 0, 0.999)
        self.cp = [h, s_, v]
        res = tuple(int(q * 255) for q in colorsys.hsv_to_rgb(h, s_, v))
        hq = round(h * 48)
        if getattr(self, "_svk", None) != (hq, sv.size):
            t = pygame.Surface((24, 16))
            for i in range(24):
                for j in range(16):
                    t.set_at((i, j), tuple(int(q * 255) for q in colorsys.hsv_to_rgb(hq / 48, i / 23, 1 - j / 15)))
            self._svk = (hq, sv.size)
            self._svs = pygame.transform.smoothscale(t, sv.size)
        if getattr(self, "_hbk", None) != hb.size:
            t = pygame.Surface(hb.size)
            for i in range(hb.w):
                pygame.draw.line(t, tuple(int(q * 255) for q in colorsys.hsv_to_rgb(i / hb.w, 1, 1)), (i, 0), (i, hb.h))
            self._hbk, self._hbs = hb.size, t

        def pintar(sf, pop=pop, sv=sv, hb=hb, h=h, s_=s_, v=v, res=res, pres=pres, pr_rects=pr_rects):
            rr(sf, (10, 12, 20), pop.inflate(6, 6), 12)
            rr(sf, C["acento"], pop.inflate(6, 6), 12, 1)
            sf.blit(self._svs, sv)
            pygame.draw.rect(sf, C["borde"], sv, 1)
            pygame.draw.circle(sf, (255, 255, 255), (int(sv.x + s_ * sv.w), int(sv.y + (1 - v) * sv.h)), 6, 2)
            sf.blit(self._hbs, hb)
            pygame.draw.rect(sf, (255, 255, 255), (hb.x + int(h * hb.w) - 2, hb.y - 2, 4, hb.h + 4), border_radius=2)
            for pr, c in zip(pr_rects, pres):
                rr(sf, c, pr, 4)
                rr(sf, C["borde"], pr, 4, 1)
        self.overlays.append(pintar)
        return res if self.cp_dirty else color

    def pie(self, surf):
        for f in self.overlays:
            f(surf)
        if self.tip:
            t = self.tip
            w = self.f_s.size(t)[0] + 18
            x = clamp(self.raton[0] + 12, 4, surf.get_width() - w - 4)
            y = min(self.raton[1] + 22, surf.get_height() - 30)
            rr(surf, (8, 10, 16), (x, y, w, 24), 6)
            rr(surf, C["borde"], (x, y, w, 24), 6, 1)
            texto(surf, self.f_s, t, (x + 9, y + 12))


# =====================================================================
#  EDITOR MIDI (piano roll)
# =====================================================================
SNAPS = [("Libre", 0), ("1/1", 4), ("1/2", 2), ("1/4", 1), ("1/8", .5), ("1/16", .25), ("1/32", .125),
         ("1/8 tresillo", 1 / 3), ("1/16 tresillo", 1 / 6)]


class Editor:
    ANCHO_TECLAS = 64
    ALTO_TB = 46
    ALTO_REGLA = 26
    ALTO_VEL = 110

    def __init__(self, app):
        self.app = app
        self.x0, self.ppb, self.y0, self.fila = 0.0, 90.0, 90.0, 16.0   # ppb = píxeles por negra
        self.herr = "sel"
        self.sel = set()
        self.accion = None
        self.undo, self.redo, self.clip = [], [], []
        self.mostrar_vel = True
        self.seguir = True
        self.caja = None
        self.cambio = False
        self.r = {}

    # ------------------------------ ayudas ------------------------------
    @property
    def pr(self):
        return self.app.pr

    def ver_proyecto(self):
        lo, hi = self.pr.rango
        self.y0 = min(127.9, hi + 8)
        self.x0, self.sel = 0.0, set()
        self.undo.clear()
        self.redo.clear()

    def tick_x(self, t):
        return self.gx + (t - self.x0) * self.ppb / self.pr.ppq

    def x_tick(self, x):
        return self.x0 + (x - self.gx) * self.pr.ppq / self.ppb

    def p_y(self, p):
        return self.gy + (self.y0 - p - 1) * self.fila

    def y_p(self, y):
        return int(math.floor(self.y0 - (y - self.gy) / self.fila))

    def snap_ticks(self):
        return int(round(SNAPS[self.app.cfg.snap][1] * self.pr.ppq))

    def snap_round(self, t):
        u = self.snap_ticks()
        return int(round(t / u)) * u if u else int(round(t))

    def snap_floor(self, t):
        u = self.snap_ticks()
        return int(math.floor(t / u)) * u if u else int(t)

    def push(self):
        self.undo.append(self.pr.snapshot())
        del self.undo[:-80]
        self.redo.clear()

    def deshacer(self, rehacer=False):
        a, b = (self.redo, self.undo) if rehacer else (self.undo, self.redo)
        if not a:
            return
        b.append(self.pr.snapshot())
        self.pr.restaurar(a.pop())
        self.sel.clear()
        self.app.ip = clamp(self.app.ip, 0, max(0, len(self.pr.pistas) - 1))
        self.app.aplicar_paleta()
        self.app.cambiado()

    # ------------------------------ operaciones ------------------------------
    def _objetivo(self):
        return list(self.sel) if self.sel else list(self.app.pista_activa().notas)

    def todas(self):
        for pi in self.pr.pistas:
            if pi.visible:
                for n in pi.notas:
                    yield n

    def borrar_sel(self):
        if not self.sel:
            return
        self.push()
        for n in list(self.sel):
            if n in n.pista.notas:
                n.pista.notas.remove(n)
        self.sel.clear()
        self.app.cambiado()

    def cuantizar(self):
        self.push()
        u = self.snap_ticks() or self.pr.ppq // 4
        for n in self._objetivo():
            n.t = max(0, int(round(n.t / u)) * u)
        self.app.cambiado()
        self.app.aviso("Notas cuantizadas")

    def transponer(self, semis):
        if not self.sel:
            return
        if any(not 0 <= n.p + semis <= 127 for n in self.sel):
            return
        self.push()
        for n in self.sel:
            n.p += semis
        self.app.cambiado()
        self.app.sonido(next(iter(self.sel)).pista, next(iter(self.sel)).p)

    def desplazar(self, ticks):
        if not self.sel or any(n.t + ticks < 0 for n in self.sel):
            return
        self.push()
        for n in self.sel:
            n.t += ticks
        self.app.cambiado()

    def copiar(self, cortar=False):
        if not self.sel:
            return
        t0 = min(n.t for n in self.sel)
        self.clip = [(n.p, n.t - t0, n.d, n.v) for n in self.sel]
        if cortar:
            self.borrar_sel()
        else:
            self.app.aviso(f"{len(self.clip)} notas copiadas")

    def pegar(self):
        if not self.clip:
            return
        self.push()
        pi = self.app.pista_activa()
        base = self.snap_round(max(0, self.pr.seg_a_tick(max(0.0, self.app.repro.t))))
        self.sel = set()
        for p, t, d, v in self.clip:
            n = Nota(p, base + t, d, v, pi.canal)
            n.pista = pi
            pi.notas.append(n)
            self.sel.add(n)
        self.app.cambiado()

    def duplicar(self):
        if not self.sel:
            return
        self.push()
        t0, t1 = min(n.t for n in self.sel), max(n.t + n.d for n in self.sel)
        nuevo = set()
        for n in self.sel:
            c = Nota(n.p, n.t + (t1 - t0), n.d, n.v, n.c)
            c.pista = n.pista
            n.pista.notas.append(c)
            nuevo.add(c)
        self.sel = nuevo
        self.app.cambiado()

    def velocidad_dialogo(self):
        if not self.sel:
            self.app.aviso("Selecciona notas primero")
            return
        media = sum(n.v for n in self.sel) / len(self.sel)
        v = dlg_numero("Velocidad", "Velocidad (1-127):", int(media), 1, 127)
        if v:
            self.push()
            for n in self.sel:
                n.v = int(v)
            self.app.cambiado()

    def tempo_dialogo(self):
        pr = self.pr
        v = dlg_numero("Tempo", "Tempo en BPM (escala todos los cambios de tempo):", round(pr.bpm, 2), 20, 400)
        if v:
            self.push()
            k = pr.bpm / v
            pr.tempos = [(t, max(1, int(u * k))) for t, u in pr.tempos]
            self.app.cambiado()

    def compas_dialogo(self):
        v = dlg_texto("Compás", "Compás (ej. 4/4, 3/4, 6/8):", f"{self.pr.compas[0]}/{self.pr.compas[1]}")
        try:
            a, b = (int(x) for x in v.split("/"))
            if a > 0 and b in (1, 2, 4, 8, 16, 32):
                self.push()
                self.pr.compas = (a, b)
                self.app.cambiado()
        except Exception:
            pass

    # ------------------------------ interacción ------------------------------
    def nota_en(self, pos):
        p, tk = self.y_p(pos[1]), self.x_tick(pos[0])
        for pi in reversed(self.pr.pistas):
            if not pi.visible:
                continue
            for n in reversed(pi.notas):
                if n.p == p and n.t <= tk <= n.t + n.d:
                    ancho = self.tick_x(n.t + n.d) - self.tick_x(n.t)
                    return n, ("der" if ancho > 12 and self.tick_x(n.t + n.d) - pos[0] < 7 else "cuerpo")
        return None, None

    def borrar_en(self, pos):
        n, _ = self.nota_en(pos)
        if n:
            n.pista.notas.remove(n)
            self.sel.discard(n)
            self.cambio = True

    def press(self, pos, ctrl, shift):
        R = self.r
        app = self.app
        if R["regla"].collidepoint(pos):
            self.accion = dict(tipo="seek")
            app.repro.buscar(self.pr.tick_a_seg(max(0, self.x_tick(pos[0]))))
        elif R["teclas"].collidepoint(pos):
            p = self.y_p(pos[1])
            if 0 <= p <= 127:
                app.sonido(app.pista_activa(), p)
        elif R["vel"].collidepoint(pos) and self.mostrar_vel:
            self.push()
            self.accion = dict(tipo="vel")
            self.editar_vel(pos)
        elif R["grid"].collidepoint(pos):
            if self.herr == "borrar":
                self.push()
                self.accion = dict(tipo="borrar")
                self.borrar_en(pos)
                return
            n, zona = self.nota_en(pos)
            if n:
                if shift:
                    self.sel ^= {n}
                elif n not in self.sel:
                    self.sel = {n}
                self.push()
                if ctrl:
                    copias = {}
                    for m in self.sel:
                        c = Nota(m.p, m.t, m.d, m.v, m.c)
                        c.pista = m.pista
                        m.pista.notas.append(c)
                        copias[m] = c
                    n = copias[n]
                    self.sel = set(copias.values())
                    self.cambio = True
                orig = {m: (m.t, m.d, m.p) for m in self.sel}
                self.accion = dict(tipo="redim" if zona == "der" else "mover", ref=n, orig=orig,
                                   tick0=self.x_tick(pos[0]), p0=self.y_p(pos[1]), dp=0)
                self.app.sonido(n.pista, n.p, n.v)
            elif self.herr == "lapiz":
                self.push()
                pi = app.pista_activa()
                p = clamp(self.y_p(pos[1]), 0, 127)
                t = max(0, self.snap_floor(self.x_tick(pos[0])))
                d = self.snap_ticks() or self.pr.ppq // 4
                n = Nota(p, t, d, 96, pi.canal)
                n.pista = pi
                pi.notas.append(n)
                self.sel = {n}
                self.cambio = True
                self.accion = dict(tipo="crear", n=n)
                app.sonido(pi, p)
            else:
                base = set(self.sel) if shift else set()
                self.sel = set(base)
                self.accion = dict(tipo="caja", pos0=pos, base=base)

    def mover(self, pos):
        a = self.accion
        if not a:
            return
        tp = a["tipo"]
        if tp == "seek":
            self.app.repro.buscar(self.pr.tick_a_seg(max(0, self.x_tick(pos[0]))))
        elif tp == "mover":
            o = a["orig"]
            t0 = o[a["ref"]][0]
            dt = self.snap_round(t0 + self.x_tick(pos[0]) - a["tick0"]) - t0
            dt = max(dt, -min(v[0] for v in o.values()))
            dp = self.y_p(pos[1]) - a["p0"]
            dp = clamp(dp, -min(v[2] for v in o.values()), 127 - max(v[2] for v in o.values()))
            for n, (t, d, p) in o.items():
                n.t, n.p = t + dt, p + dp
            if dp != a["dp"]:
                a["dp"] = dp
                self.app.sonido(a["ref"].pista, a["ref"].p, a["ref"].v)
            self.cambio = self.cambio or dt != 0 or dp != 0
        elif tp == "redim":
            o = a["orig"]
            ref = o[a["ref"]]
            borde = self.snap_round(self.x_tick(pos[0])) - (ref[0] + ref[1])
            mini = self.snap_ticks() or max(1, self.pr.ppq // 16)
            for n, (t, d, p) in o.items():
                n.d = max(mini, d + borde)
            self.cambio = True
        elif tp == "crear":
            n = a["n"]
            mini = self.snap_ticks() or max(1, self.pr.ppq // 16)
            n.d = max(mini, self.snap_round(self.x_tick(pos[0])) - n.t)
        elif tp == "borrar":
            self.borrar_en(pos)
        elif tp == "vel":
            self.editar_vel(pos)
        elif tp == "pan":
            dx, dy = pos[0] - a["p0"][0], pos[1] - a["p0"][1]
            self.x0 = max(0.0, a["x0"] - dx * self.pr.ppq / self.ppb)
            self.y0 = clamp(a["y0"] + dy / self.fila, self.r["grid"].h / self.fila, 127.99)
        elif tp == "caja":
            x0, y0 = a["pos0"]
            r = pygame.Rect(min(x0, pos[0]), min(y0, pos[1]), abs(pos[0] - x0), abs(pos[1] - y0))
            self.caja = r
            sel = set(a["base"])
            for n in self.todas():
                x1, x2 = self.tick_x(n.t), self.tick_x(n.t + n.d)
                if r.colliderect((x1, self.p_y(n.p), max(2, x2 - x1), self.fila)):
                    sel.add(n)
            self.sel = sel

    def soltar(self):
        if self.cambio:
            self.app.cambiado()
            self.cambio = False
        self.accion, self.caja = None, None

    def editar_vel(self, pos):
        vr = self.r["vel"]
        x = pos[0]
        cerca = [n for n in self.todas() if abs(self.tick_x(n.t) - x) <= 4]
        if not cerca:
            return
        v = int(clamp(round((vr.bottom - 6 - pos[1]) / max(1, vr.h - 16) * 127), 1, 127))
        dest = self.sel if any(n in self.sel for n in cerca) else cerca
        for n in dest:
            n.v = v
        self.cambio = True

    def rueda(self, pos, dy, ctrl, shift):
        g = self.r["grid"]
        if ctrl and shift:
            f = 1.12 ** dy
            pm = self.y0 - (pos[1] - self.gy) / self.fila
            self.fila = clamp(self.fila * f, 8, 40)
            self.y0 = pm + (pos[1] - self.gy) / self.fila
        elif ctrl:
            f = 1.15 ** dy
            tm = self.x_tick(pos[0])
            self.ppb = clamp(self.ppb * f, 8, 700)
            self.x0 = max(0.0, tm - (pos[0] - self.gx) * self.pr.ppq / self.ppb)
        elif shift:
            self.x0 = max(0.0, self.x0 - dy * g.w * 0.1 * self.pr.ppq / self.ppb)
        else:
            self.y0 += dy * 3
        self.y0 = clamp(self.y0, g.h / self.fila, 127.99)

    def teclas(self, ui):
        for e in ui.teclas:
            k, ctrl, sh = e.key, bool(e.mod & pygame.KMOD_CTRL), bool(e.mod & pygame.KMOD_SHIFT)
            if ctrl:
                if k == pygame.K_z:
                    self.deshacer(sh)
                elif k == pygame.K_y:
                    self.deshacer(True)
                elif k == pygame.K_a:
                    self.sel = set(self.todas())
                elif k == pygame.K_c:
                    self.copiar()
                elif k == pygame.K_x:
                    self.copiar(True)
                elif k == pygame.K_v:
                    self.pegar()
                elif k == pygame.K_d:
                    self.duplicar()
                continue
            if k in (pygame.K_DELETE, pygame.K_BACKSPACE):
                self.borrar_sel()
            elif k == pygame.K_q:
                self.cuantizar()
            elif k == pygame.K_1:
                self.herr = "sel"
            elif k == pygame.K_2:
                self.herr = "lapiz"
            elif k == pygame.K_3:
                self.herr = "borrar"
            elif k == pygame.K_ESCAPE:
                self.sel.clear()
            elif k == pygame.K_UP:
                self.transponer(12 if sh else 1)
            elif k == pygame.K_DOWN:
                self.transponer(-12 if sh else -1)
            elif k == pygame.K_RIGHT:
                self.desplazar(self.snap_ticks() or self.pr.ppq // 16)
            elif k == pygame.K_LEFT:
                self.desplazar(-(self.snap_ticks() or self.pr.ppq // 16))
            elif k in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                self.rueda((self.gx, self.gy), 1, True, False)
            elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.rueda((self.gx, self.gy), -1, True, False)

    # ------------------------------ dibujo ------------------------------
    def layout(self, rect):
        R = self.r
        R["tb"] = pygame.Rect(rect.x, rect.y, rect.w, self.ALTO_TB)
        vh = self.ALTO_VEL if self.mostrar_vel else 0
        gx = rect.x + self.ANCHO_TECLAS
        gy = rect.y + self.ALTO_TB + self.ALTO_REGLA
        R["regla"] = pygame.Rect(gx, rect.y + self.ALTO_TB, rect.w - self.ANCHO_TECLAS, self.ALTO_REGLA)
        R["grid"] = pygame.Rect(gx, gy, rect.w - self.ANCHO_TECLAS, rect.h - self.ALTO_TB - self.ALTO_REGLA - vh)
        R["teclas"] = pygame.Rect(rect.x, gy, self.ANCHO_TECLAS, R["grid"].h)
        R["vel"] = pygame.Rect(gx, R["grid"].bottom, R["grid"].w, vh)
        R["velcab"] = pygame.Rect(rect.x, R["grid"].bottom, self.ANCHO_TECLAS, vh)
        R["esq"] = pygame.Rect(rect.x, rect.y + self.ALTO_TB, self.ANCHO_TECLAS, self.ALTO_REGLA)
        self.gx, self.gy = gx, gy
        self.y0 = clamp(self.y0, R["grid"].h / self.fila, 127.99)

    def toolbar(self, surf):
        app, ui, pr, cfg = self.app, self.app.ui, self.pr, self.app.cfg
        tb = self.r["tb"]
        pygame.draw.rect(surf, C["panel"], tb)
        pygame.draw.line(surf, C["borde"], tb.bottomleft, tb.bottomright)
        f = Fila(tb.x + 8, tb.y + 6, 34, 5)
        for h, ic, tip in (("sel", "cursor", "Seleccionar (1)"), ("lapiz", "lapiz", "Lápiz: dibuja notas (2)"),
                           ("borrar", "borrar", "Borrar (3) · clic derecho también borra")):
            if ui.boton(surf, f.rect(36), icono=ic, activo=self.herr == h, tip=tip):
                self.herr = h
        f.sep(6)
        cfg.snap = ui.desplegable(surf, "snap", f.rect(120), ["Rejilla: " + n for n, _ in SNAPS], cfg.snap)
        f.sep(6)
        if ui.boton(surf, f.rect(36), icono="undo", on=bool(self.undo), tip="Deshacer (Ctrl+Z)"):
            self.deshacer()
        if ui.boton(surf, f.rect(36), icono="redo", on=bool(self.redo), tip="Rehacer (Ctrl+Y)"):
            self.deshacer(True)
        f.sep(6)

        def cabe(w):
            return f.x + w < tb.right - 6
        for txt, w, fn, tip in (("Cuantizar", 82, self.cuantizar, "Alinea inicios a la rejilla (Q)"),
                                ("Velocidad", 78, self.velocidad_dialogo, "Velocidad de las notas seleccionadas"),
                                (f"♩ {pr.bpm:.0f}".replace("♩", "BPM"), 74, self.tempo_dialogo, "Cambiar tempo"),
                                (f"{pr.compas[0]}/{pr.compas[1]}", 48, self.compas_dialogo, "Cambiar compás")):
            if cabe(w):
                if ui.boton(surf, f.rect(w), txt, tip=tip):
                    fn()
        f.sep(6)
        for txt, tip, fn in (("H−", "Zoom horizontal −", lambda: self.rueda((self.gx, self.gy), -1, True, False)),
                             ("H+", "Zoom horizontal +", lambda: self.rueda((self.gx, self.gy), 1, True, False)),
                             ("V−", "Zoom vertical −", lambda: self.rueda((self.gx, self.gy), -1, True, True)),
                             ("V+", "Zoom vertical +", lambda: self.rueda((self.gx, self.gy), 1, True, True))):
            if cabe(34) and ui.boton(surf, f.rect(34), txt, tip=tip):
                fn()
        f.sep(4)
        if cabe(64) and ui.boton(surf, f.rect(64), "Seguir", activo=self.seguir, tip="La vista sigue al cursor"):
            self.seguir = not self.seguir
        if cabe(60) and ui.boton(surf, f.rect(60), "Vel.", activo=self.mostrar_vel, tip="Carril de velocidad"):
            self.mostrar_vel = not self.mostrar_vel

    def dibujar(self, surf, rect):
        app, ui, pr = self.app, self.app.ui, self.pr
        self.layout(rect)
        self.toolbar(surf)
        R = self.r
        # --- eventos ---
        if ui.abierto is None:
            ctrl, sh = ui.ctrl(), ui.shift()
            for e in ui.eventos:
                if e.type == pygame.MOUSEBUTTONDOWN:
                    if e.button == 1 and ui.clic is not None:
                        self.press(e.pos, ctrl, sh)
                    elif e.button == 3 and R["grid"].collidepoint(e.pos):
                        self.push()
                        self.accion = dict(tipo="borrar")
                        self.borrar_en(e.pos)
                    elif e.button == 2 and R["grid"].collidepoint(e.pos):
                        self.accion = dict(tipo="pan", p0=e.pos, x0=self.x0, y0=self.y0)
                elif e.type == pygame.MOUSEMOTION and self.accion:
                    self.mover(e.pos)
                elif e.type == pygame.MOUSEBUTTONUP and e.button in (1, 2, 3):
                    self.soltar()
                elif e.type == pygame.MOUSEWHEEL:
                    mp = pygame.mouse.get_pos()
                    if any(R[k].collidepoint(mp) for k in ("grid", "regla", "teclas", "vel")):
                        self.rueda(mp, e.y, ctrl, sh)
            self.teclas(ui)
        # --- seguimiento ---
        if app.repro.tocando and self.seguir and not self.accion:
            pt = pr.seg_a_tick(app.repro.t)
            x = self.tick_x(pt)
            if x > R["grid"].right - 30 or x < R["grid"].x:
                self.x0 = max(0.0, pt - 0.08 * R["grid"].w * pr.ppq / self.ppb)
        self._grid(surf)
        self._teclas(surf)
        self._regla(surf)
        self._vel(surf)

    def _grid(self, surf):
        g, pr = self.r["grid"], self.pr
        surf.set_clip(g)
        pygame.draw.rect(surf, (20, 24, 38), g)
        p_top, p_bot = self.y_p(g.y), self.y_p(g.bottom)
        for p in range(min(127, p_top), max(-1, p_bot - 1), -1):
            y = int(self.p_y(p))
            if es_negra(p):
                pygame.draw.rect(surf, (14, 17, 28), (g.x, y, g.w, int(self.fila) + 1))
            if p % 12 == 0:
                pygame.draw.line(surf, (58, 68, 100), (g.x, y + int(self.fila)), (g.right, y + int(self.fila)))
            else:
                pygame.draw.line(surf, (28, 33, 50), (g.x, y + int(self.fila)), (g.right, y + int(self.fila)))
        ppt = self.ppb / pr.ppq
        beat = pr.ppq * 4 / pr.compas[1]
        mt = pr.ticks_compas()
        step = beat
        while step * ppt < 14:
            step *= 2
        su = self.snap_ticks()
        t_ini, t_fin = self.x_tick(g.x), self.x_tick(g.right)
        if su and su < step and su * ppt >= 9:
            k = int(t_ini // su)
            while k * su <= t_fin:
                x = int(self.tick_x(k * su))
                pygame.draw.line(surf, (26, 31, 48), (x, g.y), (x, g.bottom))
                k += 1
        k = max(0, int(t_ini // step))
        while k * step <= t_fin:
            tick = int(k * step)
            x = int(self.tick_x(tick))
            comp = tick % mt == 0
            pygame.draw.line(surf, (70, 82, 120) if comp else (40, 47, 72), (x, g.y), (x, g.bottom))
            k += 1
        # notas
        f = self.app.ui.f_s
        ap = self.app.pista_activa()
        for pi in pr.pistas:
            if not pi.visible:
                continue
            base = pi.color if pi is ap else mezclar(pi.color, (20, 24, 38), 0.35)
            for n in pi.notas:
                x1, x2 = self.tick_x(n.t), self.tick_x(n.t + n.d)
                if x2 < g.x or x1 > g.right:
                    continue
                y = self.p_y(n.p)
                if y + self.fila < g.y or y > g.bottom:
                    continue
                r = pygame.Rect(int(x1), int(y) + 1, max(3, int(x2 - x1) - 1), max(3, int(self.fila) - 1))
                col = escalar_por_velocidad(base, n.v)
                sel = n in self.sel
                rr(surf, aclarar_color(col, 50) if sel else col, r, 3)
                rr(surf, (255, 255, 255) if sel else aclarar_color(col, 70), r, 3, 1)
                if r.w > 30 and self.fila >= 14:
                    texto(surf, f, nombre_nota(n.p), (r.x + 4, r.centery), (12, 14, 22))
        # cursor de reproducción
        x = int(self.tick_x(pr.seg_a_tick(self.app.repro.t)))
        if g.x <= x <= g.right:
            pygame.draw.line(surf, C["acento2"], (x, g.y), (x, g.bottom), 2)
        if self.caja:
            s = pygame.Surface(self.caja.size, pygame.SRCALPHA)
            s.fill((*C["acento"], 50))
            surf.blit(s, self.caja.topleft)
            pygame.draw.rect(surf, C["acento"], self.caja, 1)
        surf.set_clip(None)

    def _teclas(self, surf):
        r = self.r["teclas"]
        surf.set_clip(r)
        pygame.draw.rect(surf, C["panel"], r)
        f = self.app.ui.f_s
        for p in range(min(127, self.y_p(r.y)), max(-1, self.y_p(r.bottom) - 1), -1):
            y = int(self.p_y(p))
            viva = p in self.app.vivas
            if es_negra(p):
                col = aclarar_color(self.app.vivas[p], 0) if viva else (28, 31, 42)
                pygame.draw.rect(surf, col, (r.x, y, r.w - 18, int(self.fila)))
                pygame.draw.rect(surf, (226, 230, 240) if not viva else self.app.vivas[p],
                                 (r.right - 18, y, 18, int(self.fila)))
            else:
                pygame.draw.rect(surf, self.app.vivas[p] if viva else (226, 230, 240), (r.x, y, r.w, int(self.fila)))
            pygame.draw.line(surf, (110, 118, 140), (r.x, y + int(self.fila)), (r.right, y + int(self.fila)))
            if p % 12 == 0:
                texto(surf, f, nombre_nota(p), (r.right - 6, y + self.fila / 2), (60, 68, 90), "der")
        pygame.draw.line(surf, C["borde"], r.topright, r.bottomright)
        surf.set_clip(None)

    def _regla(self, surf):
        r, pr, ui = self.r["regla"], self.pr, self.app.ui
        pygame.draw.rect(surf, C["panel2"], self.r["esq"])
        pygame.draw.rect(surf, C["panel2"], r)
        pygame.draw.line(surf, C["borde"], r.bottomleft, r.bottomright)
        surf.set_clip(r)
        mt, ppt = pr.ticks_compas(), self.ppb / pr.ppq
        step = mt
        while step * ppt < 54:
            step *= 2
        k = max(0, int(self.x_tick(r.x) // step))
        while k * step <= self.x_tick(r.right):
            x = int(self.tick_x(k * step))
            pygame.draw.line(surf, C["tenue"], (x, r.y + 12), (x, r.bottom))
            texto(surf, ui.f_s, str(int(k * step // mt) + 1), (x + 4, r.y + 9), C["tenue"])
            k += 1
        lp = self.app.repro.loop
        if None not in lp:
            xa, xb = self.tick_x(pr.seg_a_tick(lp[0])), self.tick_x(pr.seg_a_tick(lp[1]))
            s = pygame.Surface((max(1, int(xb - xa)), r.h), pygame.SRCALPHA)
            s.fill((*C["acento2"], 70 if self.app.repro.loop_on else 30))
            surf.blit(s, (xa, r.y))
        x = int(self.tick_x(pr.seg_a_tick(self.app.repro.t)))
        pygame.draw.polygon(surf, C["acento2"], [(x - 6, r.y + 2), (x + 6, r.y + 2), (x, r.y + 12)])
        pygame.draw.line(surf, C["acento2"], (x, r.y + 12), (x, r.bottom), 2)
        surf.set_clip(None)

    def _vel(self, surf):
        r, rc = self.r["vel"], self.r["velcab"]
        if not self.mostrar_vel:
            return
        pygame.draw.rect(surf, C["panel"], rc)
        texto(surf, self.app.ui.f_s, "Velocidad", (rc.x + 8, rc.y + 14), C["tenue"])
        pygame.draw.rect(surf, (14, 17, 27), r)
        pygame.draw.line(surf, C["borde"], r.topleft, r.topright)
        surf.set_clip(r)
        h = r.h - 16
        for q in (0.25, 0.5, 0.75, 1.0):
            y = int(r.bottom - 6 - h * q)
            pygame.draw.line(surf, (30, 36, 56), (r.x, y), (r.right, y))
        for n in self.todas():
            x = int(self.tick_x(n.t))
            if x < r.x - 6 or x > r.right + 6:
                continue
            bh = int(h * n.v / 127)
            col = n.pista.color
            sel = n in self.sel
            pygame.draw.line(surf, (255, 255, 255) if sel else mezclar(col, (14, 17, 27), .35),
                             (x, r.bottom - 6), (x, r.bottom - 6 - bh), 2)
            pygame.draw.circle(surf, (255, 255, 255) if sel else col, (x, r.bottom - 6 - bh), 3)
        surf.set_clip(None)


# =====================================================================
#  APLICACIÓN
# =====================================================================
class App:
    ALTO_TOP = 54
    ALTO_TRANS = 64
    ANCHO_PANEL = 330

    def __init__(self, archivo=None):
        pygame.init()
        pygame.display.set_caption(APP_NOMBRE)
        self.icono = crear_icono(256)
        pygame.display.set_icon(pygame.transform.smoothscale(self.icono, (64, 64)))
        self.logo = pygame.transform.smoothscale(self.icono, (38, 38))
        self.pantalla = pygame.display.set_mode((1366, 768), pygame.RESIZABLE)
        pygame.key.set_repeat(350, 40)
        self.cfg = Config()
        self.ui = UI()
        self.audio = Audio()
        self.audio.vol = self.cfg.vol
        self.audio.abrir_por_defecto(self.cfg.salida)
        if self.cfg.sf2 and os.path.exists(self.cfg.sf2) and _fluidsynth:
            self.audio.cargar_sf2(self.cfg.sf2)
        self.audio.refrescar()
        for i, (_, nom) in enumerate(self.audio.entradas):
            if nom == self.cfg.entrada:
                self.audio.abrir_entrada(i)
        self.pr = Proyecto()
        self.repro = Reproductor(self.pr, self.audio)
        self.repro.vel = self.cfg.vel
        self.visor = Visor()
        self.editor = Editor(self)
        self.vista = "visor"
        self.tab = "Pistas"
        self.ip = 0
        self.scroll = 0
        self.alto_panel = 0
        self.vivas = {}
        self.pruebas = []
        self.tecla_raton = None
        self.toasts = []
        self.ocultar_ui = False
        self.reloj = pygame.time.Clock()
        self.fps = 60.0
        self.corriendo = True
        if archivo and os.path.exists(archivo):
            self.abrir_proyecto(archivo)

    # ------------------------------ proyecto ------------------------------
    def aviso(self, txt, seg=3.2):
        self.toasts.append((txt, time.time() + seg))

    def aplicar_paleta(self):
        pal = PALETAS[self.cfg.paleta][1]
        for p in self.pr.pistas:
            p.color = tuple(p.custom) if p.custom else pal[p.ci % len(pal)]

    def cambiado(self):
        self.pr.modificado = True
        self.pr.reconstruir()
        self.repro.reconstruido()

    def pista_activa(self):
        if not self.pr.pistas:
            self.pr.pistas.append(Pista("Pista 1", 0, 0))
            self.aplicar_paleta()
            self.cambiado()
        self.ip = clamp(self.ip, 0, len(self.pr.pistas) - 1)
        return self.pr.pistas[self.ip]

    def _cargar_pr(self, pr):
        self.audio.silenciar()
        self.pr = pr
        self.ip = 0
        self.aplicar_paleta()
        self.repro.set_proyecto(pr)
        self.visor.reiniciar()
        self.editor.ver_proyecto()
        self.scroll = 0

    def _descartar(self):
        return not self.pr.modificado or dlg_si_no("Cambios sin guardar", "¿Descartar los cambios del proyecto actual?")

    def abrir_proyecto(self, ruta):
        try:
            pr = Proyecto.cargar(ruta)
        except Exception as e:
            self.aviso(f"No se pudo abrir el MIDI: {e}", 5)
            return
        self._cargar_pr(pr)
        rec = [r for r in self.cfg.recientes if r != ruta]
        self.cfg.recientes = ([ruta] + rec)[:8]
        self.aviso(f"Abierto: {os.path.basename(ruta)} · {len(pr.notas)} notas · {len(pr.pistas)} pistas")

    def abrir_dialogo(self):
        if not self._descartar():
            return
        self.repro.tocando = False
        self.audio.silenciar()
        r = dlg_abrir("Abrir archivo MIDI", [("Archivos MIDI", "*.mid *.midi *.kar"), ("Todos", "*.*")])
        if r:
            self.abrir_proyecto(r)

    def nuevo(self):
        if self._descartar():
            self._cargar_pr(Proyecto.nuevo())
            self.vista = "editor"

    def guardar(self, como=False):
        ruta = self.pr.ruta
        if como or not ruta:
            ruta = dlg_guardar("Guardar MIDI", [("MIDI", "*.mid")], ".mid", self.pr.nombre())
        if ruta:
            try:
                self.pr.guardar(ruta)
                self.aviso(f"Guardado: {os.path.basename(ruta)}")
            except Exception as e:
                self.aviso(f"Error al guardar: {e}", 5)

    # ------------------------------ sonido en vivo ------------------------------
    def sonido(self, pista, p, v=96, dur=0.35):
        ch = pista.canal
        if ch != 9:
            self.audio.enviar(0xC0 | ch, pista.programa, 0)
        self.audio.nota_on(ch, p, v)
        self.vivas[p] = pista.color
        self.pruebas.append((time.time() + dur, ch, p))

    def tocar(self, p, ch=0):
        self.audio.nota_on(ch, p, 100)
        self.vivas[p] = C["acento2"]
        self.repro.golpe(p)

    def soltar_tecla(self, p, ch=0):
        self.audio.nota_off(ch, p)
        self.vivas.pop(p, None)

    def procesar_vivo(self):
        ahora = time.time()
        for it in list(self.pruebas):
            if ahora >= it[0]:
                self.pruebas.remove(it)
                self.audio.nota_off(it[1], it[2])
                self.vivas.pop(it[2], None)
        for st, d1, d2 in self.audio.leer_entrada():
            tipo = st & 0xF0
            if tipo == 0x90 and d2 > 0:
                self.tocar(d1)
            elif tipo == 0x80 or tipo == 0x90:
                self.soltar_tecla(d1)
            elif tipo in (0xB0, 0xE0):
                self.audio.enviar(st, d1, d2)

    # ------------------------------ eventos globales ------------------------------
    def globales(self, eventos):
        ui, rp = self.ui, self.repro
        for e in eventos:
            if e.type == pygame.QUIT:
                self.corriendo = False
            elif e.type == pygame.DROPFILE:
                if self._descartar():
                    self.abrir_proyecto(e.file)
        for e in ui.teclas:
            k, ctrl, sh = e.key, bool(e.mod & pygame.KMOD_CTRL), bool(e.mod & pygame.KMOD_SHIFT)
            if ctrl:
                if k == pygame.K_o:
                    self.abrir_dialogo()
                elif k == pygame.K_s:
                    self.guardar(sh)
                elif k == pygame.K_n:
                    self.nuevo()
                continue
            if k == pygame.K_SPACE:
                rp.alternar()
            elif k == pygame.K_HOME:
                rp.buscar(-LEAD)
            elif k == pygame.K_TAB:
                self.cfg.panel = not self.cfg.panel
            elif k == pygame.K_F1:
                self.vista = "visor"
            elif k == pygame.K_F2:
                self.vista = "editor"
            elif k == pygame.K_F11:
                pygame.display.toggle_fullscreen()
            elif k == pygame.K_f and self.vista == "visor":
                self.ocultar_ui = not self.ocultar_ui
            elif k == pygame.K_ESCAPE and self.ocultar_ui:
                self.ocultar_ui = False
            elif k == pygame.K_LEFTBRACKET:
                rp.loop[0] = max(0.0, rp.t)
            elif k == pygame.K_RIGHTBRACKET:
                rp.loop[1] = rp.t
            elif k == pygame.K_l and self.vista == "visor":
                rp.loop_on = not rp.loop_on
            elif self.vista == "visor":
                if k == pygame.K_LEFT:
                    rp.buscar(rp.t - (10 if sh else 3))
                elif k == pygame.K_RIGHT:
                    rp.buscar(rp.t + (10 if sh else 3))
                elif k == pygame.K_UP:
                    rp.vel = clamp(round(rp.vel + 0.05, 2), 0.25, 2.0)
                elif k == pygame.K_DOWN:
                    rp.vel = clamp(round(rp.vel - 0.05, 2), 0.25, 2.0)

    # ------------------------------ vista: visualizador ------------------------------
    def vista_visor(self, rect, dt):
        ui, rp, pr, cfg, surf = self.ui, self.repro, self.pr, self.cfg, self.pantalla
        lienzo = self.visor.render(rect.w, rect.h, rp.t, pr, cfg, dt, rp.tocando, self.vivas, rp.requeridas(),
                                   rango_teclado(cfg, pr), esperando=rp.esperando)
        surf.blit(lienzo, rect.topleft)
        if ui.abierto is None and ui.clic and rect.collidepoint(ui.clic) and self.tecla_raton is None:
            p = self.visor.tecla_en(ui.clic[0] - rect.x, ui.clic[1] - rect.y)
            if p is not None:
                self.tecla_raton = p
                self.tocar(p)
        if self.tecla_raton is not None and not ui.mantiene:
            self.soltar_tecla(self.tecla_raton)
            self.tecla_raton = None
        cx, cy = rect.centerx, rect.y + (rect.h - self.visor.alto_tec) // 2
        if not pr.notas:
            rr(surf, (12, 15, 26), (cx - 280, cy - 110, 560, 220), 18)
            rr(surf, C["borde"], (cx - 280, cy - 110, 560, 220), 18, 1)
            texto(surf, ui.f_t, "Suelta un archivo .mid aquí", (cx, cy - 72), C["texto"], "centro")
            texto(surf, ui.f_m, "o usa Abrir (Ctrl+O) · Nuevo crea un proyecto en el editor", (cx, cy - 44), C["tenue"], "centro")
            y = cy - 14
            for r in self.cfg.recientes[:4]:
                if os.path.exists(r):
                    b = pygame.Rect(cx - 250, y, 500, 28)
                    if ui.boton(surf, b, os.path.basename(r), estilo="plano"):
                        if self._descartar():
                            self.abrir_proyecto(r)
                    y += 33
        elif rp.tocando and rp.t < 0:
            texto(surf, ui.f_t, str(int(math.ceil(-rp.t))), (cx, cy), (255, 255, 255), "centro")
        if rp.esperando:
            texto(surf, ui.f_b, "Toca las notas marcadas para continuar", (cx, rect.y + 28), C["acento2"], "centro")
        if cfg.mostrar_fps:
            texto(surf, ui.f_s, f"{self.fps:.0f} FPS · partículas {len(self.visor.part)}", (rect.x + 12, rect.y + 16), C["tenue"])

    # ------------------------------ barras ------------------------------
    def barra_superior(self, W):
        ui, surf = self.ui, self.pantalla
        pygame.draw.rect(surf, C["panel"], (0, 0, W, self.ALTO_TOP))
        pygame.draw.line(surf, C["borde"], (0, self.ALTO_TOP - 1), (W, self.ALTO_TOP - 1))
        surf.blit(self.logo, (12, 8))
        texto(surf, ui.f_b, "Mirage", (58, 20), C["texto"])
        texto(surf, ui.f_s, "MIDI Studio", (58, 37), C["tenue"])
        f = Fila(158, 9, 36, 6)
        for nombre, v, ic in (("Visualizador", "visor", "play"), ("Editor", "editor", "nota")):
            if ui.boton(surf, f.rect(132 if v == "visor" else 104), nombre, icono=ic, activo=self.vista == v,
                        tip="F1" if v == "visor" else "F2"):
                self.vista = v
        nom = self.pr.nombre() + (" •" if self.pr.modificado else "")
        x = W - 8
        botones = []
        for txt, w, fn, tip, ic in (("", 40, lambda: setattr(self.cfg, "panel", not self.cfg.panel), "Panel (Tab)", "menu"),
                                    ("Guardar", 84, self.guardar, "Ctrl+S", None),
                                    ("Abrir", 70, self.abrir_dialogo, "Ctrl+O", None),
                                    ("Nuevo", 70, self.nuevo, "Ctrl+N", None)):
            x -= w
            botones.append((pygame.Rect(x, 9, w, 36), txt, fn, tip, ic))
            x -= 6
        for r, txt, fn, tip, ic in botones:
            if ui.boton(surf, r, txt, icono=ic, tip=tip, activo=(ic == "menu" and self.cfg.panel)):
                fn()
        if f.x + 140 < x:
            texto(surf, ui.f_m, nom[:40], (f.x + 14, 27), C["tenue"])

    def barra_transporte(self, W, H):
        ui, surf, rp, pr, cfg = self.ui, self.pantalla, self.repro, self.pr, self.cfg
        r = pygame.Rect(0, H - self.ALTO_TRANS, W, self.ALTO_TRANS)
        pygame.draw.rect(surf, C["panel"], r)
        pygame.draw.line(surf, C["borde"], r.topleft, r.topright)
        y = r.y + 14
        f = Fila(12, y, 36, 8)
        if ui.boton(surf, f.rect(36), icono="inicio", tip="Al inicio (Inicio)"):
            rp.tocando = False
            rp.buscar(-LEAD)
        if ui.boton(surf, f.rect(46), icono="pausa" if rp.tocando else "play", estilo="acento",
                    tip="Reproducir / Pausa (Espacio)"):
            rp.alternar()
        texto(surf, ui.f_m, f"{formato_tiempo(max(0, rp.t))} / {formato_tiempo(pr.duracion)}", (f.x + 2, r.centery))
        izq = f.x + 112
        # bloque derecho
        x = W - 12
        extra = W >= 1080

        def der(w):
            nonlocal x
            x -= w
            rc = pygame.Rect(x, y, w, 36)
            x -= 6
            return rc
        if ui.boton(surf, der(84), "Práctica", activo=rp.practica, tip="Espera a que toques las notas de las pistas marcadas con P"):
            rp.practica = not rp.practica
            if rp.practica and not any(p.practica for p in pr.pistas):
                for p in pr.pistas:
                    if p.visible and p.canal != 9:
                        p.practica = True
                        break
                self.aviso("Pista marcada para práctica. Toca con un teclado MIDI o con el ratón.")
            rp.reconstruido()
        if ui.boton(surf, der(38), icono="metro", activo=rp.metro, tip="Metrónomo"):
            rp.metro = not rp.metro
        if ui.boton(surf, der(30), "B", tip="Marcar fin del bucle (])"):
            rp.loop[1] = rp.t
        if ui.boton(surf, der(30), "A", tip="Marcar inicio del bucle ([)"):
            rp.loop[0] = max(0.0, rp.t)
        if ui.boton(surf, der(38), icono="loop", activo=rp.loop_on, tip="Bucle A–B (L)"):
            rp.loop_on = not rp.loop_on
            if rp.loop_on and None in rp.loop:
                rp.loop = [0.0, pr.duracion]
        if None not in rp.loop and rp.loop[0] > rp.loop[1]:
            rp.loop.reverse()
        if extra:
            x -= 6
            self.audio.vol = ui.deslizador(surf, "vol", (x - 80, y, 80, 36), self.audio.vol, 0.1, 1.0)
            cfg.vol = self.audio.vol
            x -= 80
            texto(surf, ui.f_s, "Vol", (x - 24, r.centery), C["tenue"])
            x -= 40
            rp.vel = ui.deslizador(surf, "vel", (x - 100, y, 100, 36), rp.vel, 0.25, 2.0, 0.05)
            cfg.vel = rp.vel
            x -= 100
            texto(surf, ui.f_m, f"{int(rp.vel * 100)}%", (x - 44, r.centery), C["texto"])
            x -= 80
        sl = pygame.Rect(izq, y, max(80, x - izq - 12), 36)
        tot = pr.duracion + 1.0 + LEAD
        if pr.duracion > 0:
            x0 = sl.x + LEAD / tot * sl.w
            wd = pr.duracion / tot * sl.w
            for i, b in enumerate(pr.perfil):
                if b > 0:
                    bh = max(2, int(b * 14))
                    pygame.draw.rect(surf, mezclar(C["panel3"], C["acento"], 0.35), (int(x0 + i * wd / 160), sl.centery - 4 - bh, max(1, int(wd / 160)), bh))
        if None not in rp.loop:
            xa = sl.x + (rp.loop[0] + LEAD) / tot * sl.w
            xb = sl.x + (rp.loop[1] + LEAD) / tot * sl.w
            s = pygame.Surface((max(2, int(xb - xa)), 8), pygame.SRCALPHA)
            s.fill((*C["acento2"], 150 if rp.loop_on else 70))
            surf.blit(s, (xa, sl.centery + 6))
        nv = ui.deslizador(surf, "seek", sl, rp.t, -LEAD, pr.duracion + 1.0, color=C["acento2"])
        if ui.arrastre == "seek" and abs(nv - rp.t) > 1e-4:
            rp.buscar(nv)

    # ------------------------------ panel lateral ------------------------------
    def fila_ctrl(self, x, y, w, etiqueta):
        texto(self.pantalla, self.ui.f_m, etiqueta, (x + 12, y + 16), C["tenue"])
        return pygame.Rect(x + 120, y + 2, w - 120 - 14, 30)

    def panel(self, rect):
        ui, surf = self.ui, self.pantalla
        pygame.draw.rect(surf, C["panel"], rect)
        pygame.draw.line(surf, C["borde"], rect.topleft, rect.bottomleft)
        tabs = ["Pistas", "Visual", "Audio", "Exportar"] if self.vista == "visor" else ["Pistas", "Audio"]
        if self.tab not in tabs:
            self.tab = tabs[0]
        f = Fila(rect.x + 8, rect.y + 8, 30, 4)
        ancho = (rect.w - 16 - 4 * (len(tabs) - 1)) // len(tabs)
        for t in tabs:
            if ui.boton(surf, f.rect(ancho), t, activo=self.tab == t, estilo="plano", fuente=ui.f_s):
                self.tab, self.scroll = t, 0
        cont = pygame.Rect(rect.x + 1, rect.y + 46, rect.w - 1, rect.h - 46)
        if ui.abierto is None and cont.collidepoint(ui.raton) and ui.rueda:
            self.scroll = clamp(self.scroll - ui.rueda * 36, 0, max(0, self.alto_panel - cont.h + 20))
        surf.set_clip(cont)
        ui.clip = cont
        y = cont.y + 6 - self.scroll
        fn = {"Pistas": self.tab_pistas, "Visual": self.tab_visual, "Audio": self.tab_audio,
              "Exportar": self.tab_exportar}[self.tab]
        yf = fn(rect.x, y, rect.w)
        self.alto_panel = yf - (cont.y - self.scroll)
        surf.set_clip(None)
        ui.clip = None

    def tab_pistas(self, x, y, w):
        ui, surf, pr = self.ui, self.pantalla, self.pr
        if not pr.pistas:
            texto(surf, ui.f_m, "No hay pistas. Abre un MIDI o crea una.", (x + 14, y + 20), C["tenue"])
        for i, p in enumerate(pr.pistas):
            r = pygame.Rect(x + 8, y, w - 16, 46)
            act = i == self.ip
            rr(surf, C["panel3"] if act else C["panel2"], r, 10)
            if act:
                rr(surf, C["acento"], r, 10, 1)
            usado = False
            sw = pygame.Rect(r.x + 8, r.y + 12, 22, 22)
            if ui.clic_der and ui._en(sw, ui.clic_der):
                p.custom = None
                self.aplicar_paleta()
            nc = ui.selector_color(surf, f"colp{i}", sw, p.color, "Clic: elegir color · clic derecho: restaurar")
            if nc != p.color:
                p.custom = nc
                p.color = nc
            if ui.abierto == f"colp{i}" or ui._en(sw, ui.clic):
                usado = True
            bx = r.right - 6
            for txt, ic, attr, tip in (("P", None, "practica", "Practicar esta pista"), ("S", None, "solo", "Solo"),
                                       ("M", None, "mute", "Silenciar"), ("", "ojo", "visible", "Mostrar / ocultar")):
                bx -= 26
                if ui.boton(surf, (bx, r.y + 10, 24, 26), txt, icono=ic, activo=getattr(p, attr), tip=tip, fuente=ui.f_s):
                    setattr(p, attr, not getattr(p, attr))
                    usado = True
                    self.audio.silenciar()
                    if attr == "practica":
                        self.repro.reconstruido()
                bx -= 2
            nm = p.nombre
            while ui.f_m.size(nm)[0] > bx - r.x - 46 and len(nm) > 3:
                nm = nm[:-2]
            texto(surf, ui.f_m, nm, (r.x + 38, r.y + 14))
            gm = "Batería" if p.canal == 9 else GM[p.programa % 128]
            texto(surf, ui.f_s, f"Ch{p.canal + 1} · {gm[:13]} · {len(p.notas)}", (r.x + 38, r.y + 32), C["tenue"])
            if not usado and ui._en(r, ui.clic):
                self.ip = i
            y += 52
        y += 6
        if pr.pistas:
            p = self.pista_activa()
            texto(surf, ui.f_b, "Pista seleccionada", (x + 14, y + 10))
            y += 26
            if ui.boton(surf, (x + 12, y, w - 24, 30), "Nombre: " + p.nombre[:26]):
                n = dlg_texto("Renombrar pista", "Nombre:", p.nombre)
                if n:
                    p.nombre = n
                    pr.modificado = True
            y += 38
            r = self.fila_ctrl(x, y, w, "Canal MIDI")
            if ui.boton(surf, (r.x, r.y, 30, 30), icono="menos"):
                p.set_canal((p.canal - 1) % 16)
                self.cambiado()
            texto(surf, ui.f_m, str(p.canal + 1), (r.x + 60, r.centery), C["texto"], "centro")
            if ui.boton(surf, (r.x + 90, r.y, 30, 30), icono="mas"):
                p.set_canal((p.canal + 1) % 16)
                self.cambiado()
            y += 38
            r = self.fila_ctrl(x, y, w, "Instrumento")
            nuevo = ui.desplegable(surf, "gm", r, [f"{i + 1:03d} {n}" for i, n in enumerate(GM)], p.programa)
            if nuevo != p.programa:
                p.set_programa(nuevo)
                self.audio.enviar(0xC0 | p.canal, nuevo, 0)
                self.cambiado()
            y += 44
        if ui.boton(surf, (x + 12, y, (w - 30) // 2, 32), "+ Nueva pista"):
            canales = {q.canal for q in pr.pistas}
            ch = next((c for c in range(16) if c not in canales and c != 9), 0)
            q = Pista(f"Pista {len(pr.pistas) + 1}", ch, max([z.ci for z in pr.pistas], default=-1) + 1)
            q.set_programa(0)
            pr.pistas.append(q)
            self.ip = len(pr.pistas) - 1
            self.aplicar_paleta()
            self.cambiado()
        if pr.pistas and ui.boton(surf, (x + 18 + (w - 30) // 2, y, (w - 30) // 2, 32), "Eliminar", estilo="peligro"):
            if dlg_si_no("Eliminar pista", f"¿Eliminar «{self.pista_activa().nombre}» y sus notas?"):
                self.editor.push()
                pr.pistas.pop(self.ip)
                self.editor.sel.clear()
                self.cambiado()
        return y + 50

    def seccion(self, x, y, txt):
        texto(self.pantalla, self.ui.f_s, txt, (x + 14, y + 12), C["acento2"])
        pygame.draw.line(self.pantalla, C["borde"], (x + 14 + self.ui.f_s.size(txt)[0] + 8, y + 12), (x + self.ANCHO_PANEL - 14, y + 12))
        return y + 26

    def tab_visual(self, x, y, w):
        ui, surf, cfg = self.ui, self.pantalla, self.cfg

        def dd(etq, attr, ops, y):
            r = self.fila_ctrl(x, y, w, etq)
            v = ui.desplegable(surf, "v_" + attr, r, ops, getattr(cfg, attr))
            if v != getattr(cfg, attr):
                setattr(cfg, attr, v)
                return True
            return False
        y = self.seccion(x, y, "NOTAS")
        if dd("Paleta", "paleta", [n for n, _ in PALETAS], y):
            self.aplicar_paleta()
        y += 38
        dd("Forma", "forma", FORMAS_NOTA, y)
        y += 38
        dd("Material", "material", MATERIALES, y)
        y += 38
        if dd("Textura", "textura", TEXTURAS, y) and cfg.textura == IDX_TEX_IMG and not (cfg.tex_img and os.path.exists(cfg.tex_img)):
            r = dlg_abrir("Textura para las notas", [("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos", "*.*")])
            if r:
                cfg.tex_img = r
            else:
                cfg.textura = 0
        y += 38
        if cfg.textura:
            r = self.fila_ctrl(x, y, w, "Intensidad")
            cfg.tex_fuerza = ui.deslizador(surf, "texf", r, cfg.tex_fuerza, 0.1, 1.0)
            y += 38
            if cfg.textura == IDX_TEX_IMG and ui.boton(surf, (x + 12, y, w - 24, 30), "Cambiar imagen de textura…"):
                r = dlg_abrir("Textura para las notas", [("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos", "*.*")])
                if r:
                    cfg.tex_img = r
                y += 38
        texto(surf, ui.f_s, "Colores por pista: pestaña Pistas (clic en el cuadro de color)", (x + 14, y + 8), C["tenue"])
        y += 22
        y = self.seccion(x, y + 4, "ILUMINACIÓN")
        dd("Iluminación", "luz", [n for n, _ in NIVELES_LUZ], y)
        y += 38
        dd("Partículas", "particulas", [n for n, _ in MODOS_PARTICULAS], y)
        y += 38
        r = self.fila_ctrl(x, y, w, "Brillo aprox.")
        cfg.prebrillo = ui.deslizador(surf, "prebr", r, cfg.prebrillo, 0.0, 1.0)
        y += 40
        y = self.seccion(x, y, "ESCENA")
        dd("Teclado", "rango", [n for n, _, _ in RANGOS], y)
        y += 38
        dd("Fondo", "fondo", [n for n, _, _ in FONDOS], y)
        y += 38
        if cfg.fondo == len(FONDOS) - 1:
            for etq, attr in (("Color superior", "fondo_c1"), ("Color inferior", "fondo_c2")):
                r = self.fila_ctrl(x, y, w, etq)
                setattr(cfg, attr, list(ui.selector_color(surf, "c_" + attr, (r.x, r.y, 70, 30), tuple(getattr(cfg, attr)))))
                y += 38
        r = self.fila_ctrl(x, y, w, "Vel. caída")
        cfg.vel_caida = int(ui.deslizador(surf, "caida", r, cfg.vel_caida, 80, 700))
        y += 38
        r = self.fila_ctrl(x, y, w, "Oscurecer fondo")
        cfg.dim_fondo = ui.deslizador(surf, "dim", r, cfg.dim_fondo, 0.0, 0.9)
        y += 40
        cfg.vista3d = ui.casilla(surf, (x + 14, y, w - 28, 28), "Vista 3D (perspectiva)", cfg.vista3d)
        y += 32
        if cfg.vista3d:
            r = self.fila_ctrl(x, y, w, "Profundidad 3D")
            cfg.prof3d = ui.deslizador(surf, "prof3d", r, cfg.prof3d, 0.1, 1.0)
            y += 38
        for txt, attr in (("Líneas de compás", "barras"), ("Nombres en las teclas", "nombres"),
                          ("Brillo según velocidad", "brillo_vel"), ("Mostrar FPS", "mostrar_fps")):
            setattr(cfg, attr, ui.casilla(surf, (x + 14, y, w - 28, 28), txt, getattr(cfg, attr)))
            y += 32
        y += 6
        if ui.boton(surf, (x + 12, y, (w - 30) // 2, 32), "Imagen de fondo…"):
            r = dlg_abrir("Imagen de fondo", [("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos", "*.*")])
            if r:
                cfg.img_fondo = r
        if ui.boton(surf, (x + 18 + (w - 30) // 2, y, (w - 30) // 2, 32), "Quitar imagen", on=bool(cfg.img_fondo)):
            cfg.img_fondo = ""
        y += 40
        if ui.boton(surf, (x + 12, y, w - 24, 32), "Pantalla completa (F11)"):
            pygame.display.toggle_fullscreen()
        return y + 44

    def tab_audio(self, x, y, w):
        ui, surf, cfg, au, rp = self.ui, self.pantalla, self.cfg, self.audio, self.repro
        texto(surf, ui.f_s, "Motor: " + au.modo, (x + 14, y + 8), C["acento2"])
        y += 22
        ops = [n for _, n in au.puertos] or ["Sin puertos MIDI"]
        r = self.fila_ctrl(x, y, w, "Salida MIDI")
        k = ui.desplegable(surf, "salida", r, ops, au.idx if au.fluid is None else -1)
        if au.puertos and k != au.idx or (au.fluid is not None and au.puertos and k >= 0):
            au.usar_puerto()
            au.abrir_salida(k)
            cfg.salida = au.nombre
            rp.buscar(rp.t)
        y += 38
        if ui.boton(surf, (x + 12, y, w - 24, 32), "SoundFont: " + (os.path.basename(au.sf2) if au.sf2 else "cargar .sf2…")):
            r = dlg_abrir("SoundFont", [("SoundFont", "*.sf2 *.sf3"), ("Todos", "*.*")])
            if r:
                self.audio.silenciar()
                msg = au.cargar_sf2(r)
                self.aviso(msg, 5)
                if au.fluid:
                    cfg.sf2 = r
                    rp.buscar(rp.t)
        y += 38
        if au.fluid and ui.boton(surf, (x + 12, y, w - 24, 30), "Volver al puerto MIDI del sistema"):
            au.usar_puerto()
            au.abrir_por_defecto(cfg.salida)
            rp.buscar(rp.t)
        y += 38 if au.fluid else 0
        r = self.fila_ctrl(x, y, w, "Entrada MIDI")
        k = ui.desplegable(surf, "entrada", r, ["Ninguna"] + [n for _, n in au.entradas], au.idx_entrada + 1)
        if k - 1 != au.idx_entrada:
            au.abrir_entrada(k - 1)
            cfg.entrada = au.entradas[k - 1][1] if k > 0 else ""
        y += 38
        r = self.fila_ctrl(x, y, w, "Volumen")
        au.vol = ui.deslizador(surf, "vol2", r, au.vol, 0.1, 1.0)
        y += 40
        rp.metro = ui.casilla(surf, (x + 14, y, w - 28, 28), "Metrónomo", rp.metro)
        y += 32
        v = ui.casilla(surf, (x + 14, y, w - 28, 28), "Modo práctica (esperar notas)", rp.practica)
        if v != rp.practica:
            rp.practica = v
            rp.reconstruido()
        y += 38
        if ui.boton(surf, (x + 12, y, (w - 30) // 2, 32), "Refrescar puertos"):
            au.refrescar()
            self.aviso(f"{len(au.puertos)} salidas · {len(au.entradas)} entradas")
        if ui.boton(surf, (x + 18 + (w - 30) // 2, y, (w - 30) // 2, 32), "Pánico", estilo="peligro", tip="Silencia todo"):
            au.silenciar()
        y += 44
        for l in ("En Windows, 'Microsoft GS Wavetable' suena sin", "instalar nada. Para SoundFonts: pyfluidsynth.",
                  "Práctica: marca pistas con «P» y toca con un", "teclado MIDI (o clic en el piano de pantalla)."):
            texto(surf, ui.f_s, l, (x + 14, y + 8), C["tenue"])
            y += 18
        return y + 16

    def tab_exportar(self, x, y, w):
        ui, surf, cfg = self.ui, self.pantalla, self.cfg
        r = self.fila_ctrl(x, y, w, "Resolución")
        cfg.export_res = ui.desplegable(surf, "e_res", r, [n for n, _, _ in RESOLUCIONES], cfg.export_res)
        y += 38
        r = self.fila_ctrl(x, y, w, "Fotogramas/s")
        cfg.export_fps = ui.desplegable(surf, "e_fps", r, [f"{f} fps" for f in FPS_EXPORT], cfg.export_fps)
        y += 46
        if ui.boton(surf, (x + 12, y, w - 24, 38), "Exportar vídeo (.mp4)", estilo="acento"):
            self.exportar_video()
        y += 46
        if ui.boton(surf, (x + 12, y, w - 24, 34), "Guardar captura (.png)"):
            self.captura()
        y += 50
        ff, fs = shutil.which("ffmpeg"), shutil.which("fluidsynth")
        for ok, txt in ((ff, "ffmpeg: " + ("detectado" if ff else "no encontrado → se guardarán PNG")),
                        (fs and cfg.sf2, "Audio en vídeo: " + ("FluidSynth + SF2 listo" if fs and cfg.sf2 else
                                                                 "requiere fluidsynth y un SF2 cargado"))):
            pygame.draw.circle(surf, C["ok"] if ok else C["aviso"], (x + 20, y + 8), 5)
            texto(surf, ui.f_s, txt, (x + 32, y + 8), C["tenue"])
            y += 22
        return y + 16

    # ------------------------------ exportación ------------------------------
    def captura(self):
        if self.visor.lienzo is None:
            return
        ruta = dlg_guardar("Guardar captura", [("PNG", "*.png")], ".png", "captura.png")
        if ruta:
            pygame.image.save(self.visor.lienzo, ruta)
            self.aviso("Captura guardada")

    def _progreso(self, txt, frac, vista=None):
        s = self.pantalla
        W, H = s.get_size()
        s.fill(C["fondo"])
        if vista is not None:
            esc = min(W / vista.get_width(), (H - 160) / vista.get_height())
            v = pygame.transform.smoothscale(vista, (int(vista.get_width() * esc), int(vista.get_height() * esc)))
            s.blit(v, ((W - v.get_width()) // 2, 20))
        rr(s, C["panel3"], (W // 2 - 250, H - 90, 500, 14), 7)
        rr(s, C["acento2"], (W // 2 - 250, H - 90, max(8, int(500 * frac)), 14), 7)
        texto(s, self.ui.f_b, txt, (W // 2, H - 52), C["texto"], "centro")
        texto(s, self.ui.f_s, "Pulsa ESC para cancelar", (W // 2, H - 30), C["tenue"], "centro")
        pygame.display.flip()

    def _cancelado(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                return True
        return False

    def exportar_video(self, ruta=None, headless=False):
        pr, cfg = self.pr, self.cfg
        if not pr.notas:
            self.aviso("No hay notas que exportar")
            return
        ruta = ruta or dlg_guardar("Exportar vídeo", [("MP4", "*.mp4")], ".mp4", os.path.splitext(pr.nombre())[0] + ".mp4")
        if not ruta:
            return
        self.repro.tocando = False
        self.audio.silenciar()
        _, w, h = RESOLUCIONES[cfg.export_res]
        fps = FPS_EXPORT[cfg.export_fps]
        ffmpeg, fluid = shutil.which("ffmpeg"), shutil.which("fluidsynth")
        wav = None
        tmp = tempfile.mkdtemp(prefix="mirage_")
        try:
            if ffmpeg and fluid and cfg.sf2 and os.path.exists(cfg.sf2):
                mid = os.path.join(tmp, "a.mid")
                wav = os.path.join(tmp, "a.wav")
                pr.guardar(mid)
                pr.ruta = ruta if False else pr.ruta
                p = subprocess.Popen([fluid, "-ni", "-F", wav, "-r", "44100", cfg.sf2, mid],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                while p.poll() is None:
                    self._progreso("Renderizando audio con FluidSynth…", 0.0)
                    time.sleep(0.1)
                    if self._cancelado():
                        p.kill()
                        return
                if not os.path.exists(wav):
                    wav = None
            proc, carpeta = None, None
            if ffmpeg:
                cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                       "-r", str(fps), "-i", "-"]
                if wav:
                    cmd += ["-itsoffset", str(LEAD), "-i", wav]
                cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"]
                if wav:
                    cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
                proc = subprocess.Popen(cmd + [ruta], stdin=subprocess.PIPE)
            else:
                carpeta = os.path.splitext(ruta)[0] + "_frames"
                os.makedirs(carpeta, exist_ok=True)
            visor = Visor()
            random.seed(7)
            total = int((pr.duracion + 1.5 + LEAD) * fps)
            esc = h / max(1, self.visor.tam[1] or 720)
            rango = rango_teclado(cfg, pr)
            volcar = getattr(pygame.image, "tobytes", None) or pygame.image.tostring
            cancel = False
            for i in range(total):
                t = -LEAD + i / fps
                fr = visor.render(w, h, t, pr, cfg, 1.0 / fps, True, None, (), rango, esc=esc)
                if proc:
                    try:
                        proc.stdin.write(volcar(fr, "RGB"))
                    except (BrokenPipeError, OSError):
                        break
                else:
                    pygame.image.save(fr, os.path.join(carpeta, f"frame_{i:06d}.png"))
                if i % 6 == 0:
                    self._progreso(f"Exportando… {i * 100 // total}%  ({i}/{total})", i / total, fr)
                    if self._cancelado():
                        cancel = True
                        break
            if proc:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
                proc.wait()
                if cancel and os.path.exists(ruta):
                    os.remove(ruta)
            if cancel:
                self.aviso("Exportación cancelada")
            else:
                msg = f"Vídeo guardado: {os.path.basename(ruta)}" if proc else f"Fotogramas PNG en {carpeta}"
                self.aviso(msg + ("" if wav or not proc else " (sin audio: carga un SF2 y FluidSynth)"), 6)
        except Exception as e:
            self.aviso(f"Error al exportar: {e}", 6)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # ------------------------------ bucle principal ------------------------------
    def frame(self, dt):
        eventos = pygame.event.get()
        self.pantalla = pygame.display.get_surface()
        W, H = self.pantalla.get_size()
        ui = self.ui
        ui.frame(eventos)
        self.globales(eventos)
        self.procesar_vivo()
        self.repro.actualizar(dt)
        top = 0 if self.ocultar_ui else self.ALTO_TOP
        tr = 0 if self.ocultar_ui else self.ALTO_TRANS
        pw = self.ANCHO_PANEL if (self.cfg.panel and not self.ocultar_ui) else 0
        vp = pygame.Rect(0, top, W - pw, H - top - tr)
        self.pantalla.fill(C["fondo"])
        if self.vista == "visor":
            self.vista_visor(vp, dt)
        else:
            self.editor.dibujar(self.pantalla, vp)
        if not self.ocultar_ui:
            if pw:
                self.panel(pygame.Rect(W - pw, top, pw, vp.h))
            self.barra_superior(W)
            self.barra_transporte(W, H)
        ui.pie(self.pantalla)
        ahora = time.time()
        self.toasts = [t for t in self.toasts if t[1] > ahora][-3:]
        for i, (txt, _) in enumerate(reversed(self.toasts)):
            wd = ui.f_m.size(txt)[0] + 36
            r = pygame.Rect((W - pw - wd) // 2, H - tr - 52 - i * 40, wd, 32)
            rr(self.pantalla, (8, 10, 16), r, 16)
            rr(self.pantalla, C["acento"], r, 16, 1)
            texto(self.pantalla, ui.f_m, txt, r.center, C["texto"], "centro")
        pygame.display.flip()

    def ejecutar(self):
        while self.corriendo:
            dt = min(self.reloj.tick(FPS_LIMITE) / 1000.0, 0.05)
            self.fps = self.reloj.get_fps()
            self.frame(dt)
        self.cfg.guardar()
        self.audio.cerrar()
        pygame.quit()


def main():
    archivo = sys.argv[1] if len(sys.argv) > 1 else None
    App(archivo).ejecutar()


if __name__ == "__main__":
    main()
