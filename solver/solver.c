/* Finds, for every period of a voice, the one to four triangle waves of Pyxel that come closest to it.
   SPDX-License-Identifier: MIT

   A voice as high as this one has few harmonics, and the ear hears them one by one. So the waves are
   added with their phases, and the harmonics of the sum are compared in bands of the ear (42 of them).
   - atoms(): what every wave (pitch and fade) becomes when it starts again with each period
   - period(): chooses one for each channel, one after the other and a few times over
   - sentence(): goes through a sentence, period by period
   A sum that jumps from one period to the next would crackle. So the harmonics have to go on with the
   phase they have (see "clean").
   A note of Pyxel fades in over 0.8 ms from the loudness of the note before it. exact_wave() knows that. The step
   that is under way when a note ends is finished first, so every note is followed by a tiny one that nobody hears
   (see mml.py). Without it, each wave would start up to 1/32 of its length too late, each time differently.
   No libraries are used, so that it also runs in a browser (WebAssembly). */
#define CLOCK 1789773.0f
#define TICK 28
#define INTERP 1431
#define NB 42
#define KMAX 56
#define SHAPES 11              /* as in mml.py */
#define STEP 14
#define MAXDIV 128
#define MAXATOM 1024           /* up to 854 are needed for voices up to 901 Hz */
#define MAXNOISE 160
#define CACHE 96
#define KEEP 48                /* waves that get a second look */
#define FINE 8                 /* and a third */
typedef __UINT32_TYPE__ u32;
#ifdef __wasm__
#define API(name) __attribute__((export_name(#name)))
#else
#define API(name) __attribute__((visibility("default")))
#endif

#define MAXS 1024
static inline float root(float x) { return __builtin_sqrtf(x); }
static float ln(float x) {   /* x > 0 */
    union { float f; u32 i; } u = {x}; int e = (int)(u.i >> 23) - 127; u.i = (u.i & 0x7fffff) | 0x3f800000; float m = u.f;
    if (m > 1.41421356f) { m *= .5f; e++; }
    float t = (m - 1) / (m + 1), t2 = t * t; return 2 * t * (1 + t2 * (1 / 3.f + t2 * (.2f + t2 * (1 / 7.f + t2 / 9)))) + e * .69314718f;
}
static float ex(float x) {
    if (x < -80) return 0; if (x > 80) x = 80;
    int n = (int)(x * 1.44269504f + (x < 0 ? -.5f : .5f)); float r = x - n * .69314718f;
    float y = 1 + r * (1 + r * (.5f + r * (1 / 6.f + r * (1 / 24.f + r * (1 / 120.f + r / 720))))); union { u32 i; float f; } u = {(u32)(n + 127) << 23}; return y * u.f;
}
static void turn(float a, float *c, float *s) {   /* 0 <= a < 2 pi */
    float q = a > 3.14159265f ? a - 6.28318531f : a, h = q * .125f, h2 = h * h;
    float si = h * (1 - h2 / 6 * (1 - h2 / 20)), co = 1 - h2 / 2 * (1 - h2 / 12 * (1 - h2 / 30));
    for (int i = 0; i < 3; i++) { float t = 2 * si * co; co = co * co - si * si; si = t; }
    *c = co; *s = si;
}

static float centres[NB], band_hz[NB], noise[MAXNOISE][NB]; static int noise_key[MAXNOISE][2], noises;
static int low_div[MAXDIV], lows;
static float shape_t[SHAPES][8], shape_v[SHAPES][8]; static int shape_n[SHAPES];
static float gains[16]; static int ngains;
static float erb(float f) { return 21.4f / 2.30258509f * ln(1 + f * .00437f); }
static float ear(float f) {
    if (f < 20) f = 20; float g = f * f; const float a = 12194.f * 12194.f, b = 20.6f * 20.6f, c = 107.7f * 107.7f, d = 737.9f * 737.9f;
    float r = a * g / ((g + b) * (g + a)) * g / root((g + c) * (g + d)); return r * r * 1.585f;
}
static float rolloff(float f) {
    static const float x[] = {0, 2100, 4500, 6900, 8100, 8700, 9300, 11000}, y[] = {0, -.8f, -2, -3.4f, -4.2f, -5.4f, -6.5f, -12};
    int i = 0; while (i < 6 && f > x[i + 1]) i++; return ex((y[i] + (y[i + 1] - y[i]) * (f - x[i]) / (x[i + 1] - x[i])) * .11512925f);
}

typedef struct { int ticks, used, count, K; float f0; int key[MAXATOM][2]; float re[MAXATOM][KMAX], im[MAXATOM][KMAX], own[MAXATOM][NB], sqr[MAXATOM], sum[MAXATOM];
    float W[NB][KMAX]; int k0[NB], k1[NB]; } Atoms;
static Atoms cache[CACHE]; static int stamp;
static const float TRI[32] = {8,9,10,11,12,13,14,15,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0,0,1,2,3,4,5,6,7};

/* All values were chosen by ear (few crackles, not muffled) and with measurements */
#define LEVEL 0.45f            /* how loud the loudest moments are */
#define USUAL 0.010f           /* the strongest band in them, as the table of sounds has it */
#define BREATH_DIV 28          /* the fastest breath sounds, from 2000 Hz up: the ones that may join a voice */
typedef struct {
    int waves;                 /* channels */
    int rounds;                /* how often each of them is chosen again, at most */
    int overtones;             /* waves at 1, 2, 3 .. times the pitch of the voice, up to this one */
    int shapes;                /* how many of the fades are used */
    float steady;              /* the price for a change of loudness that the voice does not make */
    float clean;               /* the price for crackling: what does not go on with the phase it had */
    float high_breath;         /* fast breath sounds may join a voice where this share of what lies above 3 kHz is breath. 1: never */
    float mid, mid_db;         /* 500 to 1000 Hz: what a mistake there costs, and how much louder the goal is than the table says */
    float presence, presence_db;   /* the same for 3 to 6.5 kHz. Without it the voice sounds as if through a filter */
    float top_db;              /* the same above 6.5 kHz */
    float turns;               /* the periods take turns: one cares more about what lies below 1.6 kHz, the next about the rest */
    float sharp_from;          /* fades 8 and up only for waves from this pitch (Hz) */
    float fade_low;            /* below 280 Hz, the price for a wave below 550 Hz that fades before the period is over */
} Style;
static const Style STYLES[5] = {
    /*           waves rounds over shapes steady clean  breath  mid          presence     top   turns  sharp   low */
    /* 0: the voice as it was first published (four waves), for comparing */
    {4,  6, 12,  8, .1f,  .3f, 1,     1, 0,        1, 0,        0,    0,    0,    0},
    {1, 10, 20, 11, .06f, .1f, .08f,  .7f, -2,     2.6f, 5.5f,  2,    .65f, 1800, 0},
    {2, 10, 20, 11, .18f, .3f, .1f,   .75f, -1.5f, 2, 3.2f,     1,    0,    1800, .08f},
    {3,  8, 20, 11, .18f, .3f, .1f,   .75f, -1.5f, 2, 3.2f,     1,    0,    1800, .08f},
    {4,  6, 20, 11, .18f, .3f, .1f,   .75f, -1.5f, 2, 3.2f,     1,    0,    1800, .08f},
};
static const struct {
    float kind;                /* the price for breath in place of voice, or voice in place of breath */
    float breathy;             /* breath sounds are used where this share of the loudness is breath */
    float floor;               /* what is weaker is not heard */
} o = {.1f, .5f, LEVEL * 3.1623e-6f};
static Style style;            /* the one in use */
static float weight[NB], more[NB];   /* for each band: what a mistake costs, and how many times stronger the goal is */

/* memory for the numbers that go in and out */
static float in_noise[MAXNOISE * NB]; static int in_ints[1024]; static float in_floats[256];
API(noise_in) float *noise_in(void) { return in_noise; }
API(ints_in) int *ints_in(void) { return in_ints; }
API(floats_in) float *floats_in(void) { return in_floats; }

/* channels: 1 to 4, or 0 for the voice as it was first published */
API(set_preset) void set_preset(int channels) {
    style = STYLES[channels < 0 || channels > 4 ? 0 : channels];
    for (int b = 0; b < NB; b++) {
        float f = band_hz[b], db = 0; weight[b] = 1;
        if (f >= 500 && f <= 1000) weight[b] = style.mid, db = style.mid_db; else if (f >= 3000 && f <= 6500) weight[b] = style.presence, db = style.presence_db; else if (f > 6500) db = style.top_db;
        more[b] = db == 0 ? 1 : ex(db * .11512925f * 2);
    }
    /* 1 to 4 share their waves, 0 has fewer */
    static int kept; if (kept != 1 + !channels) { kept = 1 + !channels; for (int i = 0; i < CACHE; i++) cache[i].ticks = cache[i].used = 0; stamp = 0; }
}
/* ints: noises, (divisor, kind) x noises, lows, divisors.., floats: centre, step, gains count.., shapes */
API(setup) void setup(void) {
    int *p = in_ints; noises = *p++; for (int i = 0; i < noises; i++) { noise_key[i][0] = *p++; noise_key[i][1] = *p++; for (int b = 0; b < NB; b++) noise[i][b] = in_noise[i * NB + b]; }
    lows = *p++; for (int i = 0; i < lows; i++) low_div[i] = *p++;
    float *q = in_floats; float first = *q++, step = *q++; for (int b = 0; b < NB; b++) { centres[b] = first + step * b; band_hz[b] = (ex(centres[b] * (2.30258509f / 21.4f)) - 1) / .00437f; }
    ngains = (int)*q++; for (int i = 0; i < ngains; i++) gains[i] = *q++;
    for (int s = 1; s < SHAPES; s++) { shape_n[s] = (int)*q++; for (int i = 0; i < shape_n[s]; i++) { shape_t[s][i] = *q++; shape_v[s][i] = *q++; } }
    set_preset(0);
}
static float level(int s, float clocks) {
    if (!s) return 1; float t = clocks / CLOCK * 1000; int n = shape_n[s]; if (t >= shape_t[s][n - 1]) return shape_v[s][n - 1];
    int i = 0; while (t > shape_t[s][i + 1]) i++; return shape_v[s][i] + (shape_v[s][i + 1] - shape_v[s][i]) * (t - shape_t[s][i]) / (shape_t[s][i + 1] - shape_t[s][i]);
}
static Atoms *atoms(int ticks) {
    Atoms *a = cache; for (int i = 0; i < CACHE; i++) { if (cache[i].ticks == ticks) { cache[i].used = ++stamp; return &cache[i]; } if (cache[i].used < a->used) a = &cache[i]; }
    static float ce[MAXS][KMAX], se[MAXS][KMAX], g[MAXS], ti[MAXS]; int period = ticks * TICK, M = 0;
    a->ticks = ticks; a->used = ++stamp; a->f0 = CLOCK / period; int K = (int)(9500 / a->f0); if (K > KMAX) K = KMAX; a->K = K;
    float w[MAXS];
    for (int t = 0; t < period && M < MAXS; t += STEP, M++) { int e = t + STEP < period ? STEP : period - t; ti[M] = t + e * .5f; w[M] = (float)e / period; }
    float ro[KMAX]; for (int k = 0; k < K; k++) ro[k] = rolloff(a->f0 * (k + 1));
    for (int m = 0; m < M; m++) { float c, s, x = 1, y = 0; turn(6.28318531f * ti[m] / period, &c, &s); for (int k = 0; k < K; k++) { float n = x * c - y * s; y = x * s + y * c; x = n; ce[m][k] = x * w[m] * ro[k]; se[m][k] = -y * w[m] * ro[k]; } }
    for (int b = 0; b < NB; b++) { a->k0[b] = K; a->k1[b] = 0; for (int k = 0; k < K; k++) { float f = a->f0 * (k + 1), d = (erb(f) - centres[b]) / .5f, v = ex(-.5f * d * d) * ear(f) * 2; if (d * d > 24) v = 0; a->W[b][k] = v; if (v > 0) { if (k < a->k0[b]) a->k0[b] = k; a->k1[b] = k + 1; } } }
    int div[MAXDIV], nd = 0; for (int i = 0; i < lows; i++) div[nd++] = low_div[i];
    for (int k = 1; k <= style.overtones; k++) { int n = (int)((float)period / 32 / k + .5f), at = 0; if (n < 5 || nd >= MAXDIV) break; while (at < nd && div[at] < n) at++; if (at < nd && div[at] == n) continue; for (int j = nd; j > at; j--) div[j] = div[j - 1]; div[at] = n; nd++; }
    int c = 0;
    for (int s = 0; s < style.shapes; s++) {
        float last = level(s, period); for (int m = 0; m < M; m++) { float v = level(s, ti[m]); g[m] = ti[m] < INTERP ? (last * (INTERP - ti[m]) + v * ti[m]) / INTERP : v; }
        for (int d = 0; d < nd && c < MAXATOM; d++) {
            if (s >= 8 && CLOCK / 32 / div[d] < style.sharp_from) continue;
            a->key[c][0] = div[d]; a->key[c][1] = s; float *re = a->re[c], *im = a->im[c]; for (int k = 0; k < K; k++) re[k] = im[k] = 0;
            for (int m = 0; m < M; m++) { float x = g[m] * (TRI[((int)ti[m] / div[d]) & 31] / 7.5f - 1); for (int k = 0; k < K; k++) { re[k] += x * ce[m][k]; im[k] += x * se[m][k]; } }
            float q = 0, u = 0; for (int b = 0; b < NB; b++) { float e = 0; for (int k = a->k0[b]; k < a->k1[b]; k++) e += a->W[b][k] * (re[k] * re[k] + im[k] * im[k]); a->own[c][b] = e; q += e * e; u += e; } a->sqr[c] = q + 1e-20f; a->sum[c] = u + 1e-20f; c++;
        }
    }
    a->count = c; return a;
}
static float prev[NB], S0r[KMAX], S0i[KMAX], T0[KMAX]; static int has_S0, K0; static int last_key[4][2]; static float last_v[4]; static int has_last;
static float before[4];        /* how loud each wave was at the end of the last period */
static int turn_of;            /* whose turn it is, see "turns" */
API(restart) void restart(void) { for (int b = 0; b < NB; b++) prev[b] = 0; for (int i = 0; i < 4; i++) before[i] = 0; has_S0 = has_last = turn_of = 0; }

typedef struct { int a; float v; } Pick;
/* The exact spectrum of a wave in this period: what grows with its volume (a), and what is left of the volume before (b) */
static float dc[MAXS][KMAX], ds[MAXS][KMAX]; static int dM, dK, dP;
static void prepare(int ticks, int K, float f0) {
    dP = ticks * TICK; dK = K; dM = 0; float ro[KMAX]; for (int k = 0; k < K; k++) ro[k] = rolloff(f0 * (k + 1));
    for (int t = 0; t < dP && dM < MAXS; t += STEP, dM++) { int e = t + STEP < dP ? STEP : dP - t; float c, q, x = 1, y = 0, w = (float)e / dP; turn(6.28318531f * (t + e * .5f) / dP, &c, &q); for (int k = 0; k < K; k++) { float n = x * c - y * q; y = x * q + y * c; x = n; dc[dM][k] = x * w * ro[k]; ds[dM][k] = -y * w * ro[k]; } }
}
static void exact_wave(int d, int s, float *ar, float *ai, float *br, float *bi) {
    for (int k = 0; k < dK; k++) ar[k] = ai[k] = br[k] = bi[k] = 0;
    for (int m = 0; m < dM; m++) {
        int t = m * STEP + STEP / 2, j = t / d, from = j * d, tick = t / INTERP * INTERP; if (tick > from) from = tick;   /* the loudness changes only when a step begins */
        if (t >= dP - TICK) break;    /* the tiny note is too high to be heard */
        float x = TRI[j & 31] / 7.5f - 1, h = level(s, from); float f = 0; if (from < INTERP) { f = (float)(INTERP - from) / INTERP; h *= 1 - f; }
        float xa = x * h, xb = x * f; const float *c = dc[m], *e = ds[m]; if (f > 0) for (int k = 0; k < dK; k++) { ar[k] += xa * c[k]; ai[k] += xa * e[k]; br[k] += xb * c[k]; bi[k] += xb * e[k]; } else for (int k = 0; k < dK; k++) { ar[k] += xa * c[k]; ai[k] += xa * e[k]; }
    }
}
static inline float price(const float *E0, const float *F0, const float *q, const float *u, const float *A, const float *Lt, const float *w, const float *cost, float v, float f4, float c) {
    float v2 = v * v;
    for (int b = 0; b < NB; b++) {
        float E = E0[b] + v * q[b] + v2 * A[b]; E = E > 0 ? E : 0; float d = root(root(E + o.floor)) - f4 - Lt[b], n = F0[b] + v * u[b] + v2 * A[b]; n = n > 0 ? n : 0;
        c += cost[b] * (d * d + style.steady * (d - prev[b]) * (d - prev[b])) + w[b] * n;
    }
    return c;
}
static int breathy(const float *share, const float *Lt) { float a = 0, t = 1e-9f; for (int b = 0; b < NB; b++) a += Lt[b] * (1 - share[b]), t += Lt[b]; return a / t > o.breathy; }
static int breathy_above(const float *share, const float *Lt) { float a = 0, t = 1e-9f; for (int b = 0; b < NB; b++) if (band_hz[b] >= 3000) a += Lt[b] * (1 - share[b]), t += Lt[b]; return a / t > style.high_breath; }
/* out: divisor and shape (below 0: breath, 99: silent) and volume of the four waves. Those that are not used are silent */
API(period) void period(int ticks, int voiced, const float *th, const float *tn, const float *amp, int *key, float *vol) {
    float T[NB], Lt[NB], f4 = root(root(o.floor)), top = 0, Lmax = 0, w[NB], share[NB], cost[NB];
    float low = 1, high = 1; if (style.turns > 0 && voiced) { low = 1 + style.turns; high = 1 / low; if (turn_of) { float t = low; low = high; high = t; } }
    turn_of = !turn_of;
    for (int b = 0; b < NB; b++) { float g = voiced ? more[b] : 1, voice = th[b] * g; cost[b] = weight[b] * (band_hz[b] < 1600 ? low : high); T[b] = voice + tn[b] * g; if (T[b] > top) top = T[b]; Lt[b] = root(root(T[b] + o.floor)) - f4; if (Lt[b] > Lmax) Lmax = Lt[b]; share[b] = voice / (T[b] + 1e-20f); }
    for (int i = 0; i < 4; i++) { key[2 * i] = 0; key[2 * i + 1] = 99; vol[i] = 0; }
    if (top < o.floor * 2) { restart(); return; }
    Atoms *a = atoms(voiced ? ticks : 160); int nv = voiced ? a->count : 0, nn = 0, K = a->K, waves = style.waves;
    int breath = !voiced || breathy(share, Lt), some = !breath && breathy_above(share, Lt); static int hiss[MAXNOISE];   /* the breath sounds that may be used */
    if (breath || some) for (int i = 0; i < noises; i++) if (breath || noise_key[i][0] <= BREATH_DIV) hiss[nn++] = i;
    int all = nv + nn;
    static float wrong[MAXATOM + MAXNOISE], sizes[MAXATOM + MAXNOISE];
    for (int i = 0; i < all; i++) { const float *A = i < nv ? a->own[i] : noise[hiss[i - nv]]; float s = 0, t = 1e-20f; for (int b = 0; b < NB; b++) { s += A[b] * share[b]; t += A[b]; } s /= t; wrong[i] = (i < nv ? 1 - s : s) * (some && i >= nv ? o.kind * .35f : o.kind) * Lmax * Lmax;
        if (style.fade_low > 0 && i < nv && a->f0 < 280 && a->key[i][1] >= 4 && CLOCK / 32 / a->key[i][0] < 550) wrong[i] += style.fade_low * Lmax * Lmax; }
    float Rr[KMAX], Ri[KMAX]; for (int k = 0; k < K; k++) Rr[k] = Ri[k] = 0;
    float clean = has_S0 && voiced ? style.clean : 0;
    if (clean > 0) for (int k = 0; k < K && k < K0; k++) {
        /* the sound goes on with the phase it has; its strength changes as the voice does */
        float r = amp[k] / T0[k]; if (r > 2) r = 2; Rr[k] = S0r[k] * r; Ri[k] = S0i[k] * r;
    }
    for (int b = 0; b < NB; b++) w[b] = clean * Lt[b] * Lt[b] / (T[b] + o.floor);
    Pick best[4]; float best_score = 1e30f, Br[4][KMAX], Bi[4][KMAX]; prepare(voiced ? ticks : 160, K, a->f0);
    for (int start = has_last ? 0 : 1; start < 2; start++) {
        if (start && has_last) { float s = 0; for (int b = 0; b < NB; b++) s += cost[b] * Lt[b] * Lt[b]; if (best_score < .03f * s) break; }
        Pick st[4]; float Xr[4][KMAX], Xi[4][KMAX]; for (int i = 0; i < 4; i++) { st[i].a = -1, st[i].v = 0; for (int k = 0; k < K; k++) Xr[i][k] = Xi[i][k] = 0; }
        if (!start) for (int i = 0; i < waves; i++) { if (last_key[i][1] == 99) continue; int f = -1; float d = 1e30f; for (int j = 0; j < all; j++) { const int *q = j < nv ? a->key[j] : noise_key[hiss[j - nv]]; if (q[1] != last_key[i][1]) continue; float e = q[0] > last_key[i][0] ? (float)q[0] / last_key[i][0] : (float)last_key[i][0] / q[0]; if (e < d) d = e, f = j; } st[i].a = f; st[i].v = f < 0 ? 0 : last_v[i]; }
        for (int i = 0; i < waves; i++) if (st[i].a >= 0) { int q = st[i].a; if (q < nv) { float ar[KMAX], ai[KMAX], br[KMAX], bi[KMAX]; exact_wave(a->key[q][0], a->key[q][1], ar, ai, br, bi); for (int k = 0; k < K; k++) Xr[i][k] = st[i].v * ar[k] + before[i] * br[k], Xi[i][k] = st[i].v * ai[k] + before[i] * bi[k]; } else for (int k = 0; k < K; k++) Xr[i][k] = Xi[i][k] = 0; }
        float score = 1e30f;
        for (int r = 0; r < style.rounds; r++) {
            float old = score;
            for (int ch = 0; ch < waves; ch++) {
                float Or[KMAX] = {0}, Oi[KMAX] = {0}, On[NB] = {0}, E0[NB], F0[NB], need[NB], zero[NB] = {0}, pw = 0;
                for (int j = 0; j < waves; j++) { if (j == ch) continue; int q = st[j].a; float v = st[j].v; for (int k = 0; k < K; k++) Or[k] += Xr[j][k], Oi[k] += Xi[j][k]; if (q < 0) continue; pw += wrong[q]; if (q >= nv) for (int b = 0; b < NB; b++) On[b] += v * v * noise[hiss[q - nv]][b]; }
                float Dr[KMAX], Di[KMAX]; for (int k = 0; k < K; k++) Dr[k] = Or[k] - Rr[k], Di[k] = Oi[k] - Ri[k];
                for (int b = 0; b < NB; b++) { float e = 0, d = 0; for (int k = a->k0[b]; k < a->k1[b]; k++) e += a->W[b][k] * (Or[k] * Or[k] + Oi[k] * Oi[k]), d += a->W[b][k] * (Dr[k] * Dr[k] + Di[k] * Di[k]); E0[b] = e + On[b]; F0[b] = d + On[b] - tn[b]; float n = T[b] - E0[b]; need[b] = n > .03f * T[b] ? n : .03f * T[b]; }
                int ba = -1, bn = 0; float bv = 0, now, bX[2][KMAX];
                now = price(E0, F0, zero, zero, zero, Lt, w, cost, 0, f4, 0); for (int k = 0; k < K; k++) bX[0][k] = bX[1][k] = 0;
                /* A rough look at every wave: how much would it help, if loudness were a straight line between now and the goal? */
                float Y[NB], Hh[NB], Zr[KMAX], Zi[KMAX], Yd[NB];
                for (int b = 0; b < NB; b++) {
                    float L0 = root(root(E0[b] + o.floor)) - f4, up = T[b] - E0[b], sl = up * up > 1e-4f * T[b] * T[b] ? (Lt[b] - L0) / up : .25f * (L0 + f4) / (E0[b] + o.floor), goal = Lt[b] + prev[b] * style.steady / (1 + style.steady);
                    Hh[b] = cost[b] * sl * sl * (1 + style.steady); Yd[b] = F0[b] > 0 ? w[b] : .3f * w[b]; Y[b] = 2 * cost[b] * sl * (1 + style.steady) * (L0 - goal);
                }
                for (int k = 0; k < K; k++) Zr[k] = Zi[k] = 0;
                for (int b = 0; b < NB; b++) for (int k = a->k0[b]; k < a->k1[b]; k++) { float g = 2 * a->W[b][k]; Zr[k] += g * (Y[b] * Or[k] + Yd[b] * Dr[k]); Zi[k] += g * (Y[b] * Oi[k] + Yd[b] * Di[k]); }
                for (int b = 0; b < NB; b++) Y[b] += Yd[b];
                int pick[KEEP]; float worst[KEEP]; int got = 0;
                #define OFFER(i, c) { if (got < KEEP || (c) < worst[got - 1]) { int n = got < KEEP ? got++ : got - 1; while (n && worst[n - 1] > (c)) { worst[n] = worst[n - 1]; pick[n] = pick[n - 1]; n--; } worst[n] = (c); pick[n] = (i); } }
                for (int i = 0; i < all; i++) {
                    const float *A = i < nv ? a->own[i] : noise[hiss[i - nv]]; float s = 0, t = 1e-20f, y = 0, h = 0, z = 0;
                    for (int b = 0; b < NB; b++) { float q = A[b]; s += cost[b] * q * need[b]; t += cost[b] * q * q; y += q * Y[b]; h += q * q * Hh[b]; }
                    if (i < nv) { const float *re = a->re[i], *im = a->im[i]; for (int k = 0; k < K; k++) z += Zr[k] * re[k] + Zi[k] * im[k]; }
                    float v = root(s / t); if (v > 1) v = 1; sizes[i] = v; float c = 1e30f;
                    static const float tr[4] = {.25f, .5f, .8f, 1.2f};
                    for (int g = 0; g < 4; g++) { float x = v * tr[g], x2 = x * x, e = x * z + x2 * y + x2 * x2 * h; if (e < c) c = e; }
                    c += wrong[i]; if (st[ch].a == i) { sizes[i] = st[ch].v; c = -1e30f; } OFFER(i, c)
                }
                /* then a closer one at the best */
                static float Q[KEEP][NB], U[KEEP][NB]; int fine[FINE]; float fc[FINE]; int nf = 0;
                for (int n = 0; n < got; n++) {
                    int i = pick[n]; const float *A = i < nv ? a->own[i] : noise[hiss[i - nv]], *q = zero, *u = zero;
                    if (i < nv) {
                        float x[KMAX], y[KMAX]; const float *re = a->re[i], *im = a->im[i]; for (int k = 0; k < K; k++) x[k] = 2 * (Or[k] * re[k] + Oi[k] * im[k]), y[k] = 2 * (Dr[k] * re[k] + Di[k] * im[k]);
                        for (int b = 0; b < NB; b++) { float e = 0, d = 0; const float *W = a->W[b]; for (int k = a->k0[b]; k < a->k1[b]; k++) e += W[k] * x[k], d += W[k] * y[k]; Q[n][b] = e; U[n][b] = d; } q = Q[n]; u = U[n];
                    }
                    float v = sizes[i], c1 = price(E0, F0, q, u, A, Lt, w, cost, v, f4, wrong[i]), c2 = price(E0, F0, q, u, A, Lt, w, cost, v * .45f, f4, wrong[i]), c = c1 < c2 ? c1 : c2; if (st[ch].a == i) c = -1;
                    if (nf < FINE || c < fc[nf - 1]) { int m = nf < FINE ? nf++ : nf - 1; while (m && fc[m - 1] > c) { fc[m] = fc[m - 1]; fine[m] = fine[m - 1]; m--; } fc[m] = c; fine[m] = n; }
                }
                /* and the exact sound of the few that are left */
                static float fE[FINE][NB], fF[FINE][NB], fQ[FINE][NB], fU[FINE][NB], fA[FINE][NB], fX[FINE][4][KMAX];
                for (int m = 0; m < nf; m++) {
                    int n = fine[m], i = pick[n];
                    if (i < nv) {
                        float *ar = fX[m][0], *ai = fX[m][1], *br = fX[m][2], *bi = fX[m][3], g0 = before[ch]; exact_wave(a->key[i][0], a->key[i][1], ar, ai, br, bi); for (int k = 0; k < K; k++) br[k] *= g0, bi[k] *= g0;
                        for (int b = 0; b < NB; b++) { float e = 0, d = 0, q = 0, u = 0, l = 0; const float *W = a->W[b]; for (int k = a->k0[b]; k < a->k1[b]; k++) { float x = Or[k] + br[k], y = Oi[k] + bi[k], p = Dr[k] + br[k], z = Di[k] + bi[k]; e += W[k] * (x * x + y * y); d += W[k] * (p * p + z * z); q += W[k] * (x * ar[k] + y * ai[k]); u += W[k] * (p * ar[k] + z * ai[k]); l += W[k] * (ar[k] * ar[k] + ai[k] * ai[k]); }
                            fE[m][b] = e + On[b]; fF[m][b] = d + On[b] - tn[b]; fQ[m][b] = 2 * q; fU[m][b] = 2 * u; fA[m][b] = l; }
                    } else for (int b = 0; b < NB; b++) fE[m][b] = E0[b], fF[m][b] = F0[b], fQ[m][b] = fU[m][b] = 0, fA[m][b] = noise[hiss[i - nv]][b];
                    for (int g = 0; g < ngains; g++) { float v = sizes[i] * gains[g]; if (v > 1) v = 1; float c = price(fE[m], fF[m], fQ[m], fU[m], fA[m], Lt, w, cost, v, f4, wrong[i]); if (c < now) now = c, ba = i, bv = v, bn = m; }
                }
                /* the volume in the steps that Pyxel has (127): a jump of 1 dB from one period to the next sounds rough */
                if (ba >= 0) {
                    int V = (int)(127 * bv + .5f); if (V < 1) V = 1; now = price(fE[bn], fF[bn], fQ[bn], fU[bn], fA[bn], Lt, w, cost, V / 127.f, f4, wrong[ba]);
                    for (int way = -1; way < 2; way += 2) for (int jump = V > 24 ? 4 : 1; jump; jump >>= 1) for (;;) { int to = V + way * jump; if (to < 1 || to > 127) break; float c = price(fE[bn], fF[bn], fQ[bn], fU[bn], fA[bn], Lt, w, cost, to / 127.f, f4, wrong[ba]); if (c >= now) break; now = c; V = to; }
                    bv = V / 127.f; if (ba < nv) for (int k = 0; k < K; k++) bX[0][k] = bv * fX[bn][0][k] + fX[bn][2][k], bX[1][k] = bv * fX[bn][1][k] + fX[bn][3][k]; else for (int k = 0; k < K; k++) bX[0][k] = bX[1][k] = 0;
                }
                for (int k = 0; k < K; k++) Xr[ch][k] = bX[0][k], Xi[ch][k] = bX[1][k];
                st[ch].a = ba; st[ch].v = bv; score = now + pw;
            }
            if (score > old * .99f) break;
        }
        if (score < best_score) { best_score = score; for (int i = 0; i < waves; i++) { best[i] = st[i]; for (int k = 0; k < K; k++) Br[i][k] = Xr[i][k], Bi[i][k] = Xi[i][k]; } }
    }
    float Sr[KMAX] = {0}, Si[KMAX] = {0}, N[NB] = {0};
    for (int i = 0; i < waves; i++) { int q = best[i].a; float v = best[i].v; last_key[i][1] = 99; if (q < 0) continue; const int *kk = q < nv ? a->key[q] : noise_key[hiss[q - nv]]; key[2 * i] = last_key[i][0] = kk[0]; key[2 * i + 1] = last_key[i][1] = kk[1]; vol[i] = last_v[i] = v;
        if (q >= nv) for (int b = 0; b < NB; b++) N[b] += v * v * noise[hiss[q - nv]][b]; }
    for (int i = 0; i < waves; i++) for (int k = 0; k < K; k++) Sr[k] += Br[i][k], Si[k] += Bi[i][k];
    for (int i = 0; i < waves; i++) { int q = best[i].a; before[i] = q < 0 || q >= nv ? 0 : (int)(127 * best[i].v + .5f) / 127.f * level(a->key[q][1], ticks * TICK); }   /* breath ends with a tiny note too */
    for (int b = 0; b < NB; b++) { float e = N[b]; for (int k = a->k0[b]; k < a->k1[b]; k++) e += a->W[b][k] * (Sr[k] * Sr[k] + Si[k] * Si[k]); prev[b] = root(root(e + o.floor)) - f4 - Lt[b]; }
    has_last = 1; has_S0 = voiced; if (voiced) { K0 = K; for (int k = 0; k < K; k++) S0r[k] = Sr[k], S0i[k] = Si[k], T0[k] = amp[k]; }
}

/* ---- a whole sentence: from the colour of the voice in every frame to the waves of every period ---- */
#define FMAX 12000               /* 64 seconds */
#define PMAX 40000
#define HN 56
#define NN 24
#define BINS 257
#define HISS 64                /* ticks between two jumps of a breath sound (1 ms) */
static float f_h[FMAX][HN], f_n[FMAX][NN], f_v[FMAX], f_p[FMAX]; static int o_ticks[PMAX], o_key[PMAX][8]; static float o_vol[PMAX][4];
API(colour_in) float *colour_in(void) { return &f_h[0][0]; }     /* log strength at HN places, evenly spaced for the ear */
API(breath_in) float *breath_in(void) { return &f_n[0][0]; }
API(voiced_in) float *voiced_in(void) { return f_v; }
API(pitch_in) float *pitch_in(void) { return f_p; }              /* Hz */
API(ticks_out) int *ticks_out(void) { return o_ticks; }
API(keys_out) int *keys_out(void) { return &o_key[0][0]; }
API(volumes_out) float *volumes_out(void) { return &o_vol[0][0]; }
API(most_frames) int most_frames(void) { return FMAX; }

static float place_of(float f, int n) {   /* where a pitch lies between the n places (0 Hz, then 90 to 10500 Hz) */
    float lo = erb(90), hi = erb(10500), e = erb(f); if (e <= lo) return e / lo; float x = 1 + (e - lo) / (hi - lo) * (n - 2); return x > n - 1.001f ? n - 1.001f : x;
}
static float bin_w[NB][BINS], bin_at[BINS]; static int bins_ready;
static void row(const float *x, int width, float p, float *out) { int i = (int)p; float f = p - i; const float *a = x + i * width, *b = a + width; for (int k = 0; k < width; k++) out[k] = a[k] * (1 - f) + b[k] * f; }
/* returns the number of periods. ms: length of a frame */
API(sentence) int sentence(int frames, float ms) {
    if (frames < 3 || frames > FMAX) return 0;
    const float per_ms = CLOCK / 1000 / TICK, scale = LEVEL / USUAL; float step = 12000.f / (BINS - 1), debt = 0; int total = (int)(frames * ms * per_ms), place = 0, n = 0;
    if (!bins_ready) { bins_ready = 1; for (int j = 0; j < BINS; j++) { bin_at[j] = place_of(j * step, NN); for (int b = 0; b < NB; b++) { float f = j * step, d = (erb(f) - centres[b]) / .5f; bin_w[b][j] = d * d > 24 ? 0 : ex(-.5f * d * d) * ear(f) * step * 2 / 24000; } } }
    restart();
    while (place < total && n < PMAX) {
        #define FRAME(t) ({ float q = (t) / per_ms / ms; q > frames - 1.01f ? frames - 1.01f : q; })
        int near = (int)(FRAME(place) + .5f), ticks;
        if (f_v[near] > .5f) { float q = FRAME(place + .0012f * 1000 * per_ms); int i = (int)q; float hz = f_p[i] * (1 - q + i) + f_p[i + 1] * (q - i), want = 1000 * per_ms / hz + debt; ticks = (int)(want + .5f); debt = want - ticks; }
        else ticks = HISS * 3;
        float mid = FRAME(place + ticks * .5f); int on = f_v[(int)(mid + .5f)] > .5f; Atoms *a = atoms(on ? ticks : 160);
        float H[HN], N[NN], th[NB], tn[NB], amp[KMAX], e[BINS]; row(&f_h[0][0], HN, mid, H); row(&f_n[0][0], NN, mid, N);
        for (int j = 0; j < BINS; j++) { float p = bin_at[j]; int i = (int)p; e[j] = ex(2 * (N[i] * (1 - p + i) + N[i + 1] * (p - i))); }
        for (int b = 0; b < NB; b++) { float s = 0; for (int j = 0; j < BINS; j++) s += bin_w[b][j] * e[j]; tn[b] = s * scale; th[b] = 0; }
        for (int k = 0; k < a->K; k++) { float p = place_of(a->f0 * (k + 1), HN); int i = (int)p; float x = on ? ex(H[i] * (1 - p + i) + H[i + 1] * (p - i)) : 0, h = x * x * a->f0 / 24000 * scale; amp[k] = root(h / 2) + 1e-7f; for (int b = 0; b < NB; b++) th[b] += a->W[b][k] * h; }
        period(ticks, on, th, tn, amp, o_key[n], o_vol[n]); o_ticks[n++] = ticks; place += ticks;
    }
    return n;
}
#ifdef __wasm__
void *memset(void *d, int c, __SIZE_TYPE__ n) { unsigned char *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, __SIZE_TYPE__ n) { unsigned char *p = d; const unsigned char *q = s; while (n--) *p++ = *q++; return d; }
#endif
