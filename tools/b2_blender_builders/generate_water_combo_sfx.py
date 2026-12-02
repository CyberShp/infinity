"""Render the six Water-Wave Sword cues as deterministic mono PCM WAVs."""

import io
import wave
from pathlib import Path

import numpy as np


RATE = 44_100
TAU = 2.0 * np.pi
OUTPUT_DIR = Path(__file__).resolve().parents[2] / "godot/assets/audio/water_combo"
PEAK_DBFS = -1.25


def smooth(x):
    u = np.clip(x, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def strike(age, attack, decay):
    """A transient with a rounded attack and a freely decaying tail."""
    return smooth(age / attack) * np.exp(-np.maximum(age, 0.0) / decay)


def oscillator(hz):
    """Integrate instantaneous frequency so a moving pitch stays phase-continuous."""
    return np.sin((TAU / RATE) * np.cumsum(hz))


def band(rng, center_hz, q):
    """White noise through a swept two-pole state-variable bandpass."""
    noise = rng.standard_normal(len(center_hz))
    g = np.tan((np.pi / RATE) * center_hz)
    a1 = 1.0 / (1.0 + g * (g + 1.0 / q))
    a2 = g * a1
    a3 = g * a2
    state_band = state_low = 0.0
    out = np.empty_like(noise)
    for i, sample in enumerate(noise):
        delta = sample - state_low
        bp = a1[i] * state_band + a2[i] * delta
        lp = state_low + a2[i] * state_band + a3[i] * delta
        state_band = 2.0 * bp - state_band
        state_low = 2.0 * lp - state_low
        out[i] = bp
    return out / np.sqrt(np.mean(out * out))


def turbulence(t, rng, knots_per_second):
    """Irregular pressure variations in a continuous jet or sheet of water."""
    knot = t * knots_per_second
    index = knot.astype(int)
    levels = rng.uniform(0.45, 1.0, index[-1] + 2)
    return levels[index] + smooth(knot - index) * (levels[index + 1] - levels[index])


def ring(age, fundamental, modes, attack=0.002):
    """Inharmonic modes, each with its own relative pitch, level and decay."""
    out = np.zeros_like(age)
    for ratio, level, decay in modes:
        out += level * strike(age, attack, decay) * np.sin(TAU * fundamental * ratio * age)
    return out


def droplets(t, rng, start, end, count, pitch_range):
    """Small rising chirps imitate resonating bubbles and scattering droplets."""
    out = np.zeros_like(t)
    for onset in rng.uniform(start, end, count):
        age = np.maximum(t - onset, 0.0)
        f0 = rng.uniform(*pitch_range)
        decay = rng.uniform(0.009, 0.034)
        # Integrated pitch rises from f0 to 1.8*f0 as the bubble closes.
        cycles = f0 * (1.8 * age + 0.8 * decay * np.expm1(-age / decay))
        out += rng.uniform(0.4, 1.0) * np.sin(TAU * cycles) * strike(age, 0.002, decay)
    return out


def crescent_slash(t, rng):
    steel = ring(t, 985, [(1, 0.53, 0.25), (1.018, 0.17, 0.32),
                           (2.71, 0.25, 0.14), (4.42, 0.16, 0.072)])
    zip_hz = 790 + 5900 * np.exp(-t / 0.027)
    steel += 0.26 * oscillator(zip_hz) * strike(t, 0.002, 0.038)

    crest = np.interp(t, [0, 0.12, 0.29, 0.56, 1.05], [320, 820, 2060, 790, 290])
    sheet = band(rng, crest, 1.25) + 0.54 * band(rng, crest * 0.44, 0.84)
    sheet *= strike(t, 0.12, 0.28) * turbulence(t, rng, 30)
    spray = band(rng, 6100 + 2400 * np.exp(-t / 0.21), 1.65)
    spray *= strike(t - 0.12, 0.042, 0.17)
    return steel + 0.80 * sheet + 0.24 * spray


def body_dissolve(t, rng):
    core_hz = 39 + 86 * np.exp(-np.maximum(t - 0.14, 0.0) / 0.078)
    sub = oscillator(core_hz) + 0.20 * oscillator(2 * core_hz)
    sub *= strike(t, 0.14, 0.29)
    swirl = oscillator(6.5 + 14 * np.exp(-((t - 0.34) / 0.22) ** 2))
    throat = 470 + 600 * np.exp(-((t - 0.25) / 0.18) ** 2) + 210 * swirl
    vortex = band(rng, throat, 2.6) * (0.72 + 0.28 * swirl) * strike(t, 0.13, 0.28)
    bubbles = droplets(t, rng, 0.10, 0.72, 29, (220, 700))
    mist = band(rng, 4400 + 1500 * np.exp(-t / 0.65), 0.88)
    mist *= strike(t - 0.32, 0.23, 0.26) * turbulence(t, rng, 13)
    return 1.32 * sub + 0.62 * vortex + 0.26 * bubbles + 0.29 * mist


def twin_pierce(t, rng):
    blades = np.zeros_like(t)
    for onset, pitch in [(0.0, 1.0), (0.14, 1.18)]:
        age = np.maximum(t - onset, 0.0)
        zip_hz = pitch * (680 + 4950 * np.exp(-age / 0.023))
        edge = oscillator(zip_hz) + 0.28 * band(rng, 1.65 * zip_hz, 2.5)
        blades += edge * strike(age, 0.002, 0.030)
        blades += ring(age, 2170 * pitch, [(1, 0.20, 0.063), (1.97, 0.08, 0.039)])

    curtain_hz = 520 + 1650 * np.exp(-((t - 0.27) / 0.14) ** 2)
    curtain = band(rng, curtain_hz, 0.8) * strike(t - 0.15, 0.068, 0.18)
    # Short reflections from both sides of the curtain preserve depth in mono.
    for delay, level in [(0.017, 0.31), (0.031, 0.21)]:
        offset = round(RATE * delay)
        curtain[offset:] += level * curtain[:-offset].copy()
    scatter = droplets(t, rng, 0.23, 0.81, 27, (1350, 3950))
    return blades + 0.63 * curtain + 0.20 * scatter


def crimson_pillars(t, rng):
    bell = ring(t, 78, [(1, 1.0, 0.45), (2.48, 0.58, 0.49), (4.13, 0.35, 0.41),
                        (6.76, 0.19, 0.32), (11.30, 0.15, 0.13)])
    pillars = np.zeros_like(t)
    for onset, root in [(0.08, 87), (0.34, 110), (0.56, 131)]:
        age = np.maximum(t - onset, 0.0)
        hz = root * (1.0 + 1.75 * smooth(age / 0.38))
        hum = oscillator(hz) + 0.25 * oscillator(2.01 * hz)
        roar = band(rng, 330 + 1550 * smooth(age / 0.30), 0.87)
        roar *= turbulence(t, rng, 38)
        pillars += (0.37 * hum + 0.56 * roar) * strike(age, 0.14, 0.24)

    crackle = band(rng, np.full_like(t, 7350), 1.4)
    sparks = np.zeros_like(t)
    for onset in rng.uniform(0.20, 1.23, 38):
        sparks += rng.uniform(0.32, 1.0) * strike(t - onset, 0.0008, rng.uniform(0.002, 0.009))
    return bell + pillars + 0.33 * crackle * sparks


def frost_gather(t, rng):
    cutoff = 1.075
    to_cut = np.maximum(cutoff - t, 0.0)
    chimes = np.zeros_like(t)
    for hz, swell, level in [(698, 0.31, 0.48), (1046, 0.26, 0.37), (1569, 0.19, 0.27),
                             (2243, 0.14, 0.18), (3311, 0.10, 0.14), (4703, 0.07, 0.10)]:
        reverse = np.exp(-to_cut / swell)
        chimes += level * reverse * np.sin(TAU * hz * to_cut + rng.uniform(0, TAU))

    build = smooth(t / cutoff)
    focus = band(rng, 730 * 5.6 ** build, 18) * (0.05 + 0.36 * build ** 2)
    air = band(rng, 450 + 1950 * build, 0.9) * (0.07 + 0.24 * build)
    # Tiny release into a held silence leaves a clean handoff to the finisher.
    return (chimes + focus + air) * smooth((cutoff - t) / 0.008)


def hydro_blade(t, rng):
    sub_hz = 36 + 136 * np.exp(-t / 0.068)
    impact = (oscillator(sub_hz) + 0.24 * oscillator(2 * sub_hz)) * strike(t, 0.004, 0.26)
    shards = np.zeros_like(t)
    for onset in np.minimum(rng.exponential(0.046, 30), 0.24):
        hz = rng.uniform(1450, 5500)
        modes = [(1, 0.19, rng.uniform(0.011, 0.065)), (1.53, 0.07, 0.017)]
        shards += ring(t - onset, hz, modes, attack=0.0009)
    crack = band(rng, np.full_like(t, 6800), 1.1) * strike(t, 0.0015, 0.020)

    rip_hz = 580 + 2750 * np.exp(-np.maximum(t - 0.05, 0) / 0.21)
    tear = band(rng, rip_hz, 1.1) + 0.49 * band(rng, rip_hz * 0.31, 0.85)
    tear *= strike(t - 0.018, 0.050, 0.23) * turbulence(t, rng, 78)
    steel = ring(t - 0.055, 932, [(1, 0.50, 0.39), (1.008, 0.21, 0.43),
                                  (2.69, 0.22, 0.26), (4.21, 0.09, 0.14)])
    return 1.38 * impact + shards + 0.61 * crack + 0.81 * tear + steel


def master(signal):
    """Soft-limit, remove DC, and preserve exact digital silence through quantization."""
    t = np.arange(len(signal)) / RATE
    edges = smooth(t / 0.002) * smooth((t[-1] - t) / 0.014)
    limited = np.tanh(1.45 * signal / np.max(np.abs(signal))) * edges
    # Weight the DC correction by signal energy so silent tails stay silent.
    weights = limited ** 2
    limited -= weights * (limited.sum() / weights.sum())
    # Reconstruct between samples before setting gain. A bright blade zip can
    # peak more than 1 dB above its loudest individual PCM sample.
    spectrum = np.fft.rfft(limited)
    if len(limited) % 2 == 0:
        spectrum[-1] *= 0.5  # The old Nyquist bin now has a negative-frequency partner.
    interpolated = 8 * np.fft.irfft(spectrum, n=8 * len(limited))
    full_scale = 32768 * 10 ** (PEAK_DBFS / 20)
    scaled = limited * (full_scale / np.max(np.abs(interpolated)))
    # Quantize cumulative area: adjacent differences telescope to zero DC in PCM.
    area = np.rint(np.cumsum(scaled)).astype(np.int64)
    return np.diff(area, prepend=0).astype("<i2")


CUES = (
    ("water_01_crescent_slash.wav", 1.05, 1701, crescent_slash),
    ("water_02_body_dissolve.wav", 1.15, 1702, body_dissolve),
    ("water_03_twin_pierce.wav", 0.95, 1703, twin_pierce),
    ("water_04_crimson_pillars.wav", 1.45, 1704, crimson_pillars),
    ("water_05_frost_gather.wav", 1.10, 1705, frost_gather),
    ("water_06_hydro_blade.wav", 1.35, 1706, hydro_blade),
)


def render(filename, duration, seed, synth):
    t = np.arange(round(duration * RATE)) / RATE
    rng = np.random.Generator(np.random.PCG64(seed))
    pcm = master(synth(t, rng))
    encoded = io.BytesIO()
    with wave.open(encoded, "wb") as wav:
        wav.setparams((1, 2, RATE, len(pcm), "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    path = OUTPUT_DIR / filename
    data = encoded.getvalue()
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
    peak = np.max(np.abs(pcm.astype(np.int32))) / 32768
    print(f"{filename}  {len(pcm) / RATE:.2f} s  {20 * np.log10(peak):.3f} dBFS")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for cue in CUES:
        render(*cue)


if __name__ == "__main__":
    main()
