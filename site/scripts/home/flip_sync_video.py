"""One recorded flip of the cube as a video: top camera, wrist camera and fingertip pressure side by side, on one clock,
with the contact area and the peak pressure below and a line that marks the moment shown.

    python flip_sync_video.py <episode folder> <out.mp4> [--speed 0.25] [--fps 30]

Clock: frame time of a camera = log time of its message in the .mcap (capture time on the recording PC) - start_unix,
the decoder hands pictures out late, each picture takes the oldest queued time (as agent/episode.py frames()).
Pressure: per-taxel baseline = largest reading before the episode start, c = max(raw - baseline - 30, 0); image drawn as
the wrist camera sees the pad (stored image mirrored left-right), fingertip end up; time zero = first touch (start of
the contact that holds the peak, 10 % level of the summed pressure). Same definitions as the figure of the paper.
"""

import argparse
import re
import subprocess
from pathlib import Path

import av
import matplotlib
import numpy as np
from mcap.reader import make_reader
from mcap_protobuf.decoder import DecoderFactory
from PIL import Image, ImageDraw, ImageFont

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

ap = argparse.ArgumentParser()
ap.add_argument('episode')
ap.add_argument('out')
ap.add_argument('--speed', type=float, default=0.25)
ap.add_argument('--fps', type=int, default=30)
ap.add_argument('--pre', type=float, default=0.6, help='seconds shown before the first touch')
ap.add_argument('--post', type=float, default=1.0, help='seconds shown after the first touch')
ap.add_argument('--top-crop', default='1110,300,1550,740', help='x0,y0,x1,y1 in the 1920 x 1440 top picture')
ap.add_argument('--top-rot', type=int, default=270, help='turn the top crop counter-clockwise by this many degrees')
ap.add_argument('--crf', type=int, default=27)
A = ap.parse_args()
EP = Path(A.episode)
INK, GREY, BAND, LINE = '#1F2A37', '#8A93A0', '#EEF1F5', ['#1F53AA', '#0AA99B']
RAMP = ['#E7F9FD', '#C1E4F1', '#99CBE6', '#76B0DD', '#5B8ED2', '#516BBC', '#4B499B', '#422878', '#390D5D', '#2A013D']
PCMAP = LinearSegmentedColormap.from_list('pad', RAMP)
TAXEL_MM2 = 20.0 * 23.56 / 48.0**2

meta = (EP / 'meta.yaml').read_text()
mget = lambda k: re.search(rf'^{k}:\s*(.+)$', meta, re.M).group(1).strip().strip("'")
S0, T1 = float(mget('start_unix')), float(mget('end_unix'))


def frames(cam):
    codec = av.CodecContext.create('h264', 'r')
    times, out, started = [], [], False

    def take(packet):
        for f in codec.decode(packet):
            if times:
                out.append((times.pop(0), f.to_image()))

    with open(EP / f'{cam}.mcap', 'rb') as fh:
        for _, _ch, msg, dec in make_reader(fh, decoder_factories=[DecoderFactory()]).iter_decoded_messages(
            topics=['/rgb']
        ):
            if not (started or dec.keyframe):
                continue
            started = True
            times.append(msg.log_time / 1e9 - S0)
            for p in codec.parse(bytes(dec.data)):
                take(p)
    take(None)
    return np.array([t for t, _ in out]), [im for _, im in out]


# ---- pressure
tz = np.load(EP / 'tactile.npz')
tt_abs = tz['t'] - S0
raw = tz['raw'].astype(np.int32)
c = np.clip(raw - raw[tt_abs < 0].max(0) - 30, 0, None).astype(float)
S = c.sum((1, 2))
ins = np.nonzero((tt_abs >= 0) & (tt_abs <= T1 - S0))[0]
i_sum = int(ins[np.argmax(S[ins])])
lvl = 0.1 * S[i_sum]
a = i_sum
while a > 0 and S[a - 1] >= lvl:
    a -= 1
b = i_sum
while b < len(S) - 1 and S[b + 1] >= lvl:
    b += 1
T_ON = float(tt_abs[a])
tt = tt_abs - T_ON
T_REL = float(tt[b])
npx = (c > 0).sum((1, 2)).astype(float)
pk = c.max((1, 2))
PK_REF = float(pk[a : b + 1].max())
AREA_MAX = float(npx[a : b + 1].max())
VMAX = float(np.ceil(np.percentile(c[ins][c[ins] > 0], 99.5) / 1000.0) * 1000.0)

t_top, f_top = frames('top')
t_wr, f_wr = frames('wrist')
t_top, t_wr = t_top - T_ON, t_wr - T_ON
lo = max(-A.pre, t_top[0], t_wr[0], tt[0])
hi = min(A.post, t_top[-1], t_wr[-1], tt[-1])
print(
    f'{EP.name}: {mget("instruction")}, {mget("mass_g")} g; first touch {T_ON:.3f} s after the start, release {T_REL:+.3f} s; '
    f'top {len(f_top)} frames, wrist {len(f_wr)}, pressure {len(tt)}; shown {lo:+.2f}..{hi:+.2f} s at {A.speed} x'
)

# ---- layout (pixels)
H = 384
W_TOP = H
W_WR = int(H * 640 / 480)
W_PAD = H
GAP = 10
M = 24
LAB_H = 40
W = M + W_TOP + GAP + W_WR + GAP + W_PAD + M
W += W % 2
CUR_H = 190
FOOT = 8
TOTAL_H = M // 2 + LAB_H + H + 14 + CUR_H + FOOT
TOTAL_H += TOTAL_H % 2
X_TOP = M
X_WR = X_TOP + W_TOP + GAP
X_PAD = X_WR + W_WR + GAP
Y_IMG = M // 2 + LAB_H
Y_CUR = Y_IMG + H + 14


def font(size, bold=False):
    for name in (
        ['DejaVuSans-Bold.ttf', 'LiberationSans-Bold.ttf'] if bold else ['DejaVuSans.ttf', 'LiberationSans-Regular.ttf']
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


F_LAB, F_SMALL = font(19), font(15)

# ---- curve (drawn once; the line of the present moment is added per frame)
dpi = 100
fig = plt.figure(figsize=(W / dpi, CUR_H / dpi), dpi=dpi)
L, R, B, T = 78 / W, 1 - 92 / W, 46 / CUR_H, 1 - 12 / CUR_H
ax = fig.add_axes([L, B, R - L, T - B])
ax2 = ax.twinx()
plt.rcParams.update({'font.size': 11})
m = (tt >= lo) & (tt <= hi)
ax.axvspan(0, min(T_REL, hi), color=BAND, lw=0)
ax.plot(tt[m], npx[m] * TAXEL_MM2, color=LINE[0], lw=2)
ax2.plot(tt[m], pk[m] / PK_REF, color=LINE[1], lw=2)
ax.set_xlim(lo, hi)
ax.set_ylim(0, AREA_MAX * TAXEL_MM2 * 1.1)
ax2.set_ylim(0, 1.1)
ax.set_xlabel(f'time from first touch (s), played at {A.speed:g} × speed', color=INK, fontsize=11, labelpad=2)
ax.set_ylabel('contact area (mm$^2$)', color=LINE[0], fontsize=11)
ax2.set_ylabel('peak pressure\n(normalised)', color=LINE[1], fontsize=11)
ax2.set_yticks([0, 0.5, 1.0])
for s in ('top',):
    ax.spines[s].set_visible(False)
    ax2.spines[s].set_visible(False)
ax.tick_params(axis='y', colors=LINE[0], labelsize=10)
ax2.tick_params(axis='y', colors=LINE[1], labelsize=10)
ax.tick_params(axis='x', colors=INK, labelsize=10)
ax.spines['left'].set_color(LINE[0])
ax2.spines['right'].set_color(LINE[1])
ax2.spines['left'].set_visible(False)
ax.spines['right'].set_visible(False)
fig.canvas.draw()
curve = Image.frombytes('RGBA', fig.canvas.get_width_height(), bytes(fig.canvas.buffer_rgba())).convert('RGB')
x_of = lambda t: ax.transData.transform((t, 0))[0]
y_top, y_bot = CUR_H - ax.transAxes.transform((0, 1))[1], CUR_H - ax.transAxes.transform((0, 0))[1]
plt.close(fig)


def heat(img):
    rgb = (PCMAP(np.clip(img / VMAX, 0, 1))[..., :3] * 255).round().astype(np.uint8)
    return Image.fromarray(rgb).resize((W_PAD, H), Image.NEAREST)


x0, y0, x1, y1 = [int(v) for v in A.top_crop.split(',')]


def top_view(im):
    im = im.crop((x0, y0, x1, y1))
    if A.top_rot:
        im = im.rotate(A.top_rot, expand=True)
    return im.resize((W_TOP, H), Image.LANCZOS)


base = Image.new('RGB', (W, TOTAL_H), 'white')
d = ImageDraw.Draw(base)
for x, w, s in (
    (X_TOP, W_TOP, 'Top camera'),
    (X_WR, W_WR, 'Wrist camera'),
    (X_PAD, W_PAD, 'Fingertip pressure, 48 × 48'),
):
    d.text((x + w / 2, M // 2 + LAB_H / 2 - 2), s, fill=INK, font=F_LAB, anchor='mm')
base.paste(curve, (0, Y_CUR))

n = int(round((hi - lo) / A.speed * A.fps))
ff = subprocess.Popen(
    [
        'ffmpeg',
        '-v',
        'error',
        '-y',
        '-f',
        'rawvideo',
        '-pix_fmt',
        'rgb24',
        '-s',
        f'{W}x{TOTAL_H}',
        '-r',
        str(A.fps),
        '-i',
        '-',
        '-an',
        '-c:v',
        'libx264',
        '-preset',
        'slow',
        '-crf',
        str(A.crf),
        '-pix_fmt',
        'yuv420p',
        '-movflags',
        '+faststart',
        '-map_metadata',
        '-1',
        '-fflags',
        '+bitexact',
        '-flags:v',
        '+bitexact',
        A.out,
    ],
    stdin=subprocess.PIPE,
)
last = lambda ts, t: max(0, int(np.searchsorted(ts, t, side='right')) - 1)
cache = {}
for k in range(n):
    t = lo + k * A.speed / A.fps
    i, j, p = last(t_top, t), last(t_wr, t), last(tt, t)
    fr = base.copy()
    d = ImageDraw.Draw(fr)
    if ('t', i) not in cache:
        cache.clear()
        cache[('t', i)] = top_view(f_top[i])
    fr.paste(cache[('t', i)], (X_TOP, Y_IMG))
    fr.paste(f_wr[j].resize((W_WR, H), Image.LANCZOS), (X_WR, Y_IMG))
    fr.paste(heat(c[p][:, ::-1]), (X_PAD, Y_IMG))
    d.rectangle((X_PAD, Y_IMG, X_PAD + W_PAD - 1, Y_IMG + H - 1), outline=GREY, width=2)
    xc = x_of(t)
    d.line((xc, Y_CUR + y_top, xc, Y_CUR + y_bot), fill=INK, width=2)
    d.rectangle((X_TOP, Y_IMG + H - 30, X_TOP + 86, Y_IMG + H - 1), fill=INK)
    d.text((X_TOP + 43, Y_IMG + H - 15), f'{t:+.2f} s', fill='white', font=F_SMALL, anchor='mm')
    ff.stdin.write(fr.tobytes())
ff.stdin.close()
ff.wait()
print(f'{A.out}: {W} x {TOTAL_H}, {n} frames at {A.fps} fps = {n / A.fps:.1f} s')
