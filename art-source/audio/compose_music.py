"""Compose et synthétise toute la musique du jeu (numpy, aucun échantillon externe, aucun droit d'auteur tiers).
Usage : python art-source/audio/compose_music.py [piste ...]   (pistes : Menu Calme Tension Victoire Defaite)
Sortie : Assets/_Game/Audio/Mus_<Piste>.ogg. Demande numpy, scipy et imageio-ffmpeg.

Boucles : tout est écrit dans un tampon CIRCULAIRE (notes, réverbération, pleurage), donc sans raccord audible.
Calme et Tension ont la même durée, le même tempo et la même tonalité : le jeu superpose Tension à Calme.
Registre volontairement grave et feutré : le téléphone, les alarmes et la voix des joueurs restent au premier plan.
"""
import os, re, subprocess, sys, tempfile, wave
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

SR = 44100
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "Assets", "_Game", "Audio"))
NAMES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
rng = np.random.default_rng(1962)


def hz(note):
    n, o = re.fullmatch(r"([A-G][#b]?)(\d)", note).groups()
    return 440 * 2 ** ((NAMES[n] + 12 * (int(o) + 1) - 69) / 12)


def filt(x, kind, freq, order=2): return sosfilt(butter(order, freq, kind, fs=SR, output="sos"), x)


class Track:
    """Tampon stéréo circulaire, avec un départ séparé vers la réverbération."""
    def __init__(self, seconds): self.n = int(seconds * SR); self.dry = np.zeros((2, self.n)); self.wet = np.zeros((2, self.n))

    def add(self, t, x, gain=1., pan=0., send=.4):
        i = (int(t * SR) + np.arange(len(x))) % self.n
        for c, g in enumerate((np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4))):
            np.add.at(self.dry[c], i, x * gain * g); np.add.at(self.wet[c], i, x * gain * g * send)


# ---------- Instruments ----------

def _table(f, bright):
    """Une période d'onde d'archet, limitée en bande, avec les résonances du corps d'un violoncelle."""
    k = np.arange(1, max(2, int(min(6000, SR / 2.5) / f))); fk = f * k
    a = k ** -1.15 * np.exp(-fk / bright) * (1 + 1.6 * np.exp(-((fk - 220) / 70) ** 2) + 1.1 * np.exp(-((fk - 430) / 110) ** 2) + .6 * np.exp(-((fk - 900) / 200) ** 2))
    ph = np.linspace(0, 2 * np.pi, 2048, endpoint=False); w = (a[:, None] * np.sin(np.outer(k, ph) + (k * k * .7)[:, None])).sum(0)
    return np.append(w, w[0]) / np.sqrt((w ** 2).mean())


def strings(note, dur, attack=1.2, release=1.8, bright=1100., voices=6, vib=.0035, swell=0.):
    """Pupitre de cordes graves : plusieurs archets désaccordés, vibrato et pression d'archet irréguliers."""
    f = hz(note); n = int((dur + release) * SR); t = np.arange(n) / SR; tab = _table(f, bright); grid = np.linspace(0, 1, 2049); out = np.zeros(n)
    for _ in range(voices):
        rate, p0 = rng.uniform(4.4, 5.6), rng.uniform(0, 6.28); late = rng.uniform(0, .09)
        fi = f * 2 ** (rng.normal(0, 5) / 1200) * (1 + vib * np.minimum(1, t / 1.5) * np.sin(2 * np.pi * rate * t + p0) + .0012 * np.sin(2 * np.pi * rng.uniform(.13, .4) * t + p0))
        x = np.interp((np.cumsum(fi) / SR + rng.random()) % 1, grid, tab)
        x *= 1 + .12 * np.sin(2 * np.pi * rng.uniform(.2, .7) * t + p0); out += np.interp(t, [late, late + attack], [0, 1]) ** 1.5 * x
    bow = filt(rng.normal(0, 1, n), "bandpass", (700, 3200)) * .05
    env = np.interp(t, [0, dur, dur + release], [1, 1, 0]) ** 1.7 * (1 + swell * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2)
    return (out / voices ** .5 + bow * np.interp(t, [0, attack], [0, 1])) * env * .2


def spiccato(note, accent=1.):
    x = strings(note, .07, attack=.012, release=.2, bright=900 + 900 * accent, voices=4, vib=0); return x * accent


def horn(note, dur, attack=.25, release=.7, bright=1.):
    """Cor lointain : les harmoniques aigus suivent la puissance du souffle."""
    f = hz(note); n = int((dur + release) * SR); t = np.arange(n) / SR; env = np.interp(t, [0, attack, dur * .6, dur, dur + release], [0, 1, .85, .75, 0]) ** 1.3; out = np.zeros(n)
    for d in (-3.5, 0, 4):
        ph = 2 * np.pi * np.cumsum(f * 2 ** (d / 1200) * (1 + .0022 * np.minimum(1, t) * np.sin(2 * np.pi * 4.8 * t + d))) / SR
        for k in range(1, 12): out += np.sin(k * ph + d * k) * np.exp(-((k - 1.6) ** 2) / 14) * env ** (1 + .35 * k / bright) / (1 + .25 * k)
    return filt(out, "lowpass", 1500 * bright) * .11


def vibraphone(note, dur=5.):
    f = hz(note); t = np.arange(int(dur * SR)) / SR; trem = 1 + .28 * np.sin(2 * np.pi * 3.1 * t)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * .9) + .22 * np.sin(2 * np.pi * 3.98 * f * t) * np.exp(-t * 3) + .06 * np.sin(2 * np.pi * 9.9 * f * t) * np.exp(-t * 12)
    return x * trem * np.minimum(1, t / .004) * np.interp(t, [0, dur - .5, dur], [1, 1, 0]) * .3


def timpani(note, hard=.5):
    f = hz(note); t = np.arange(int(3.2 * SR)) / SR; ph = 2 * np.pi * np.cumsum(f * (1 + .05 * np.exp(-t * 28))) / SR
    x = sum(a * np.sin(r * ph + r) * np.exp(-t * d) for r, a, d in ((1, 1, 1.7), (1.5, .55, 2.4), (1.98, .32, 3.2), (2.44, .18, 4.5), (.52, .25, 6)))
    skin = filt(rng.normal(0, 1, len(t)), "lowpass", 300 + 900 * hard) * np.exp(-t * 45) * 1.8 * hard
    return (x + skin) * np.minimum(1, t / .003) * np.interp(t, [0, 2.8, 3.2], [1, 1, 0]) * .45


def tick(high=True):
    """Échappement d'une horloge murale."""
    t = np.arange(int(.09 * SR)) / SR; f = 2300 if high else 1750
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 160) + .7 * np.sin(2 * np.pi * f * 1.52 * t) * np.exp(-t * 260) + .35 * rng.normal(0, 1, len(t)) * np.exp(-t * 500)) * .12


def bell(note, dur=9.):
    f = hz(note); t = np.arange(int(dur * SR)) / SR
    return sum(a * np.sin(2 * np.pi * f * r * t + r) * np.exp(-t * d) for r, a, d in ((.5, .5, .35), (1, .8, .5), (1.19, .5, .7), (1.5, .3, .9), (2, .45, 1.1), (2.74, .25, 1.8), (3.76, .12, 3))) * np.minimum(1, t / .003) * np.interp(t, [0, dur - 1, dur], [1, 1, 0]) * .22


def scrape(f, dur):
    """Métal frotté au loin (tôle, conduite) : partiels inharmoniques qui gonflent puis s'éteignent."""
    t = np.arange(int(dur * SR)) / SR; x = sum(np.sin(2 * np.pi * f * r * t * (1 + .0008 * np.sin(2 * np.pi * .3 * t + r)) + r * 9) / (1 + i) for i, r in enumerate((1, 1.37, 2.09, 2.81, 3.63)))
    return x * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2 * (1 + .5 * np.sin(2 * np.pi * 6.3 * t) * np.sin(np.pi * t / dur)) * .06


def snare(gain):
    t = np.arange(int(.16 * SR)) / SR
    return (filt(rng.normal(0, 1, len(t)), "bandpass", (900, 4200)) * np.exp(-t * 34) + .5 * np.sin(2 * np.pi * 175 * t) * np.exp(-t * 40)) * gain * .22


# ---------- Finition ----------

def master(tr, loop, room=2.6, wet=.55, lufs=-20., tone=7500.):
    """Réverbération de salle en béton, chaleur et pleurage de bande magnétique, niveau, export OGG."""
    n = tr.n; m = int(min(n, room * 1.6 * SR)); t = np.arange(m) / SR; f = np.fft.rfftfreq(n, 1 / SR); mix = np.zeros((2, n))
    for c in range(2):
        ir = np.zeros(n); e = filt(rng.normal(0, 1, m), "lowpass", 3800) * np.exp(-t * 6.9 / room); e[:int(.018 * SR)] = 0
        ir[:m] = e / np.sqrt((e ** 2).sum()); mix[c] = tr.dry[c] + wet * np.fft.irfft(np.fft.rfft(tr.wet[c]) * np.fft.rfft(ir), n)
    # Coupe-bas à 32 Hz et adoucissement des aigus, en fréquence donc sans raccord.
    shape = 1 / np.sqrt(1 + (32 / np.maximum(f, 1e-3)) ** 6) / np.sqrt(1 + (f / tone) ** 4); mix = np.fft.irfft(np.fft.rfft(mix) * shape, n)
    if loop:   # pleurage : nombre entier de cycles sur la boucle
        i = np.arange(n); T = n / SR
        pos = i + SR * (.0011 * np.sin(2 * np.pi * round(.55 * T) * i / n) + .0002 * np.sin(2 * np.pi * round(5.1 * T) * i / n)); mix = np.stack([np.interp(pos % n, np.arange(n + 1), np.append(x, x[0])) for x in mix])
    else: mix *= np.interp(np.arange(n), [0, n - 2.5 * SR, n - 1], [1, 1, 0])
    mix /= np.abs(mix).max(); mix = np.tanh(1.25 * mix)
    return mix


def loudness(path):
    err = subprocess.run([FF, "-hide_banner", "-threads", "2", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr.split("Summary:")[-1]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", err)[1]), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", err)[1])


def export(name, mix, lufs):
    os.makedirs(OUT, exist_ok=True); tmp = os.path.join(tempfile.mkdtemp(), "m.wav")
    def write(x):
        with wave.open(tmp, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1).T * 32767 + rng.uniform(-.5, .5, x.T.shape)).astype("<i2").tobytes())
    write(mix * .5); gain = 10 ** ((lufs - loudness(tmp)[0]) / 20) * .5; gain = min(gain, .84 / np.abs(mix).max()); write(mix * gain)
    dst = os.path.join(OUT, f"Mus_{name}.ogg"); subprocess.run([FF, "-y", "-loglevel", "error", "-threads", "2", "-i", tmp, "-c:a", "libvorbis", "-q:a", "6", dst], check=True)
    i, p = loudness(dst); os.remove(tmp); os.rmdir(os.path.dirname(tmp)); print(f"NP_MUSIC {name} {mix.shape[1] / SR:.1f}s {i} LUFS crête {p} dBFS {os.path.getsize(dst) // 1024} Ko")


# ---------- Partitions (ré mineur, 60 à la noire : une seconde = un temps) ----------

def menu():
    tr = Track(64)
    chords = [("D2", "A2", "F3"), ("D2", "Bb2", "F3"), ("D2", "Bb2", "G3"), ("D2", "A2", "E3"), ("D2", "A2", "F3"), ("C2", "A2", "F3"), ("Bb1", "F2", "D3"), ("A1", "E2", "C#3")]
    for i, ch in enumerate(chords):
        for v, note in enumerate(ch): tr.add(i * 8, strings(note, 7.4, attack=1.7, release=2.4, bright=900, swell=.35), (.95, .55, .42)[v], (-.15, .3, -.4)[v], .6)
    # Motif du poste : quatre notes au vibraphone, comme un signal d'appel qui s'éloigne.
    for start, notes in ((4, ("A4", "F4", "E4", "D4")), (20, ("Bb4", "G4", "F4", "E4")), (36, ("A4", "F4", "E4", "C5")), (52, ("F4", "D4", "E4", "C#4"))):
        for k, note in enumerate(notes): tr.add(start + (0, 1.5, 3, 5)[k], vibraphone(note), .36, .35 - .2 * k, .9)
    for t, note, d in ((32, "D4", 3), (35, "F4", 1), (36, "E4", 3), (39, "C4", 1), (40, "A3", 6), (48, "D4", 2), (50, "C4", 2), (52, "Bb3", 3), (56, "A3", 6)): tr.add(t, horn(note, d * .95), .55, -.35, 1.1)
    for t, g in ((0, .55), (31, .25), (31.5, .35), (32, .6), (56, .3), (62, .2), (63, .3), (63.5, .35)): tr.add(t, timpani("D2" if t != 56 else "A2", .3), g, .15, .8)
    for s in range(64): tr.add(s, tick(s % 2 == 0), .17, .55, .35)
    return master(tr, True), -19


def calme():
    tr = Track(96)
    for i in range(12):   # bourdon qui respire : deux quintes presque accordées
        tr.add(i * 8, strings("D2", 8.5, attack=3, release=3, bright=420, voices=7, swell=.3), .75, -.2, .5); tr.add(i * 8 + 4, strings("A2" if i % 4 != 3 else "Bb2", 7, attack=3, release=3, bright=420, swell=.4), .32, .25, .6)
    for t, note, d in ((8, "F2", 5), (13, "E2", 6), (32, "G2", 5), (37, "F2", 3), (40, "E2", 6), (56, "Bb2", 4), (60, "A2", 7), (76, "F2", 4), (80, "Eb2", 4), (84, "D2", 8)): tr.add(t, strings(note, d, attack=1.1, bright=750, vib=.005, swell=.5), .55, .1, .7)
    for t, f, d in ((18, 311, 7), (45, 233, 9), (68, 277, 8), (90, 207, 7)): tr.add(t, scrape(f, d), .8, rng.uniform(-.8, .8), 1.4)
    for b in range(0, 96, 4): tr.add(b, timpani("D2", .1), .2, 0, .5); tr.add(b + .42, timpani("D2", .1), .11, 0, .5)   # battement de cœur
    for t, note in ((24, "D4"), (26.5, "Eb4"), (50, "A3"), (72, "D4"), (74.5, "C#4")): tr.add(t, vibraphone(note, 6), .16, -.5, 1.4)
    return master(tr, True, room=3.6, wet=.7, tone=5000), -25


def tension():
    tr = Track(96); cell = ("D3", "D3", "F3", "D3", "D3", "Eb3", "D3", "D3"); roots = ("D", "D", "Bb", "A") * 3
    for i in range(192):   # ostinato en croches, accent décalé
        t = i / 2; bar = i // 8; phase = (i // 16) % 12; accent = (1., .45, .75, .45, .6, .85, .45, .55)[i % 8]
        note = cell[i % 8] if phase % 4 < 2 else ("Bb2", "Bb2", "D3", "Bb2", "Bb2", "C3", "Bb2", "Bb2")[i % 8] if phase % 4 == 2 else ("A2", "A2", "C#3", "A2", "A2", "Bb2", "A2", "A2")[i % 8]
        grow = .65 + .35 * ((bar % 8) / 7); tr.add(t + rng.normal(0, .004), spiccato(note, accent * grow), 1.5, -.3, .35); tr.add(t + rng.normal(0, .005), spiccato(note[:-1] + str(int(note[-1]) - 1), accent * grow), 1.3, .3, .3)
    for i in range(12):
        r = roots[i]; o = "2" if r == "D" else "1"; tr.add(i * 8, timpani(r + "2" if r != "Bb" else "Bb1", .7), .75, 0, .5); tr.add(i * 8 + 3.5, timpani("D2", .5), .35, 0, .5); tr.add(i * 8 + 4, timpani("D2", .6), .5, 0, .5)
        tr.add(i * 8, strings(r + o, 7.5, attack=.5, bright=700, swell=.5), .6, 0, .5)
    for t, note, d in ((16, "A3", 3.5), (20, "Bb3", 3.5), (24, "A3", 7), (48, "D4", 3.5), (52, "Eb4", 3.5), (56, "D4", 3.5), (60, "C#4", 3.5), (80, "F4", 3.5), (84, "E4", 3.5), (88, "Eb4", 3.5), (92, "C#4", 3)): tr.add(t, horn(note, d, attack=.5, bright=1.2), .6, -.2, .9)
    for i in range(96 * 4):   # caisse claire aux balais, roulement qui monte tous les quatre temps forts
        if i % 32 >= 24: tr.add(i / 4, snare(.25 + .05 * (i % 8)), .5, .2, .5)
        elif i % 8 == 4: tr.add(i / 4, snare(.3), .5, .2, .5)
    return master(tr, True, room=1.9, wet=.4, tone=6500), -23


def victoire():
    tr = Track(17)
    for t, ch, d in ((0, ("Bb2", "F3", "Bb3", "D4"), 1.9), (2, ("C3", "G3", "C4", "E4"), 1.9), (4, ("D3", "A3", "D4", "F#4"), 6.5)):
        for k, note in enumerate(ch): tr.add(t, horn(note, d, attack=.12 if t < 4 else .2, release=1.6, bright=1.5), .75, -.5 + .3 * k, .7)
        tr.add(t, strings(ch[0][:-1] + "2", d, attack=.3, bright=1300), 1., .2, .5); tr.add(t, strings(ch[2], d, attack=.4, bright=1300), .5, -.3, .5)
    for t, note in ((4.5, "D4"), (5, "F#4"), (5.5, "A4"), (6.5, "D5")): tr.add(t, vibraphone(note), .32, .4, .9)
    for t, g in ((0, .7), (2, .7), (3.25, .25), (3.5, .35), (3.75, .5), (4, 1), (10, .4)): tr.add(t, timpani("D2" if t >= 3 else ("Bb1" if t < 1 else "C2"), .7), g, 0, .5)
    return master(tr, False, room=2.8), -18


def defaite():
    tr = Track(19)
    for t, ch, d in ((0, ("D2", "A2", "Eb3"), 3.6), (4, ("C#2", "G2", "D3"), 3.6), (8, ("Bb1", "E2", "A2"), 7)):
        for k, note in enumerate(ch): tr.add(t, strings(note, d, attack=.25 if t == 0 else .9, release=2.6, bright=1000), .8, -.4 + .4 * k, .7); tr.add(t, horn(note, d * .8, attack=.3, bright=.8), .5, .3 - .3 * k, .8)
    for t, g in ((0, 1.1), (4, .7), (8, .9)): tr.add(t, timpani("D2", .9), g, 0, .8)
    for t in (2, 6, 10.5): tr.add(t, bell("D3"), .55, .35, 1.2)
    tr.add(5, scrape(196, 9), 1.2, -.5, 1.2)
    return master(tr, False, room=4.), -19


if __name__ == "__main__":
    import imageio_ffmpeg; FF = imageio_ffmpeg.get_ffmpeg_exe()
    tracks = {"Menu": menu, "Calme": calme, "Tension": tension, "Victoire": victoire, "Defaite": defaite}
    for name in sys.argv[1:] or tracks: export(name, *tracks[name]())
