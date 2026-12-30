// Router siatkowy 0,1 mm, NL warstw sygnałowych (przelotki na wylot), negocjowanie kolizji (PathFinder). Wywoływany z siatka.py.
// gcc -O3 -march=native -shared -fPIC -o /tmp/siatka.so siatka.c -lm
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
#include <stdint.h>
#define S 0.1
#ifndef NL
#define NL 3
#endif
static int nx, ny; static long N;
static uint8_t *hT[NL], *hV; static int16_t *pT[NL], *pV, *sT[NL], *sV; static float *hist[NL], *histV;
#ifndef BH
#define BH 0.1
#define CLR0 0.2
#endif
static double CLR = CLR0, VR = 0.25;
#define ID(x, y) ((long)(x) * ny + (y))
typedef struct { int net, lay; double x0, y0, x1, y1; } Pad;               // lay: 1 = góra, 2 = dół, 3 = obie
typedef struct { int net, lay; double x0, y0, x1, y1, hw; } Seg;           // lay 0/1 albo 2 = przelotka
static Pad *P; static int nP; static Seg *G; static int nG;
typedef struct { int n, cap; int *v; } Path;                               // węzły: idx*2+warstwa, -1 = koniec odcinka
static Path *R; static double *HW; static int *plane; static uint8_t *pm;

static void rect(int16_t *m, double x0, double y0, double x1, double y1, double d, int s) {
    int i0 = fmax(0, floor((x0 - d) / S)), i1 = fmin(nx - 1, ceil((x1 + d) / S)), j0 = fmax(0, floor((y0 - d) / S)), j1 = fmin(ny - 1, ceil((y1 + d) / S));
    for (int i = i0; i <= i1; i++) for (int j = j0; j <= j1; j++) {
        double dx = fmax(fmax(x0 - i * S, i * S - x1), 0), dy = fmax(fmax(y0 - j * S, j * S - y1), 0);
        if (dx * dx + dy * dy < (d - 1e-4) * (d - 1e-4)) m[ID(i, j)] += s;
    }
}
static void caps(int16_t *m, double x0, double y0, double x1, double y1, double d, int s) {
    int i0 = fmax(0, floor((fmin(x0, x1) - d) / S)), i1 = fmin(nx - 1, ceil((fmax(x0, x1) + d) / S)), j0 = fmax(0, floor((fmin(y0, y1) - d) / S)), j1 = fmin(ny - 1, ceil((fmax(y0, y1) + d) / S));
    double L = (x1 - x0) * (x1 - x0) + (y1 - y0) * (y1 - y0);
    for (int i = i0; i <= i1; i++) for (int j = j0; j <= j1; j++) {
        double t = L == 0 ? 0 : fmin(1, fmax(0, ((i * S - x0) * (x1 - x0) + (j * S - y0) * (y1 - y0)) / L));
        double dx = x0 + t * (x1 - x0) - i * S, dy = y0 + t * (y1 - y0) - j * S;
        if (dx * dx + dy * dy < (d - 1e-4) * (d - 1e-4)) m[ID(i, j)] += s;
    }
}
static void pad(Pad *p, int s) {
    for (int l = 0; l < NL; l++) if (p->lay >> l & 1) rect(pT[l], p->x0, p->y0, p->x1, p->y1, CLR + BH, s);
    rect(pV, p->x0, p->y0, p->x1, p->y1, CLR + VR, s);
}
static void seg(Seg *g, int s) {
    for (int l = 0; l < NL; l++) if (g->lay == 9 || g->lay == l) caps(pT[l], g->x0, g->y0, g->x1, g->y1, g->hw + CLR + BH, s);
    caps(pV, g->x0, g->y0, g->x1, g->y1, g->hw + CLR + VR, s);
}
static void path(int n, int s) {
    Path *q = &R[n];
    for (int i = 0; i < q->n; i++) {
        if (q->v[i] < 0) continue;
        long id = q->v[i] / NL; int l = q->v[i] % NL; double x = (id / ny) * S, y = (id % ny) * S;
        int via = i + 1 < q->n && q->v[i + 1] >= 0 && q->v[i + 1] / NL == id;
        int via2 = i && q->v[i - 1] >= 0 && q->v[i - 1] / NL == id;
        if (via2) continue;
        if (via) { for (int k = 0; k < NL; k++) caps(sT[k], x, y, x, y, VR + CLR + BH, s); caps(sV, x, y, x, y, VR + CLR + VR, s); }
        else { caps(sT[l], x, y, x, y, HW[n] + CLR + BH, s); caps(sV, x, y, x, y, HW[n] + CLR + VR, s); }
    }
}
// kopiec
typedef struct { float f; int k; } H; static H *hp; static long nh, ch;
static void push(float f, int k) { if (nh + 1 >= ch) { ch = ch ? ch * 2 : 1 << 20; hp = realloc(hp, ch * sizeof(H)); } long i = nh++; while (i && hp[(i - 1) / 2].f > f) { hp[i] = hp[(i - 1) / 2]; i = (i - 1) / 2; } hp[i].f = f; hp[i].k = k; }
static H pop(void) { H r = hp[0], x = hp[--nh]; long i = 0; for (;;) { long c = 2 * i + 1; if (c >= nh) break; if (c + 1 < nh && hp[c + 1].f < hp[c].f) c++; if (hp[c].f >= x.f) break; hp[i] = hp[c]; i = c; } hp[i] = x; return r; }
static float *D; static int *Pr; static int *vis; static int stamp = 0; static uint8_t *done;
static int *comp, ncomp; static double (*bb)[4];
static int fnd(int *u, int i) { while (u[i] != i) i = u[i]; return i; }

static int route_net(int n, float pres, int *own, int nown, int *owns, int nowns, uint16_t *mark, int *touched, int *nt) {
    // elementy sieci: pola i odcinki stałe; mark[idx*2+l] = numer grupy + 1
    int ne = nown + nowns, *u = malloc(sizeof(int) * (ne + 1)); for (int i = 0; i < ne; i++) u[i] = i;
    for (int i = 0; i < ne; i++) for (int j = 0; j < i; j++) {
        double a[4], b[4]; int la, lb; double ra = 0, rb = 0;
        #define EL(i, a, la, ra) if (i < nown) { Pad *p = &P[own[i]]; a[0] = p->x0; a[1] = p->y0; a[2] = p->x1; a[3] = p->y1; la = p->lay; } else { Seg *g = &G[owns[i - nown]]; a[0] = g->x0; a[1] = g->y0; a[2] = g->x1; a[3] = g->y1; la = g->lay == 9 ? (1 << NL) - 1 : 1 << g->lay; ra = g->hw; }
        EL(i, a, la, ra) EL(j, b, lb, rb)
        if (!(la & lb)) continue;
        int hit = 0;
        for (int e = 0; e < 2 && !hit; e++) {                              // końce odcinków w polu albo na odcinku
            double *s = e ? a : b, *t = e ? b : a; int si = e ? i : j, ti = e ? j : i; double rt = e ? rb : ra;
            double pt[3][2] = {{s[0], s[1]}, {s[2], s[3]}, {(s[0] + s[2]) / 2, (s[1] + s[3]) / 2}};
            for (int q = 0; q < 3; q++) {
                if (si < nown && q < 2) continue;
                double x = pt[q][0], y = pt[q][1], dx, dy;
                if (ti < nown) { dx = fmax(fmax(t[0] - x, x - t[2]), 0); dy = fmax(fmax(t[1] - y, y - t[3]), 0); }
                else { double L = (t[2] - t[0]) * (t[2] - t[0]) + (t[3] - t[1]) * (t[3] - t[1]), k = L == 0 ? 0 : fmin(1, fmax(0, ((x - t[0]) * (t[2] - t[0]) + (y - t[1]) * (t[3] - t[1])) / L)); dx = t[0] + k * (t[2] - t[0]) - x; dy = t[1] + k * (t[3] - t[1]) - y; }
                if (dx * dx + dy * dy <= rt * rt + 1e-6) hit = 1;
            }
        }
        if (hit) u[fnd(u, i)] = fnd(u, j);
    }
    int *gid = malloc(sizeof(int) * (ne + 1)), ng = 0; int *has = calloc(ne + 1, sizeof(int));
    for (int i = 0; i < ne; i++) if (fnd(u, i) == i) { gid[i] = ng++; }
    int *isv = calloc(ng + 1, sizeof(int));
    static double B[4096][4]; for (int g = 0; g < ng && g < 4096; g++) B[g][0] = B[g][1] = 1e9, B[g][2] = B[g][3] = -1e9;
    *nt = 0;
    #define MK(x, y, l, g) { long k_ = ID(x, y) * NL + (l); if (!mark[k_]) touched[(*nt)++] = k_; mark[k_] = (g) + 1; double X_ = (x), Y_ = (y); if (X_ < B[g][0]) B[g][0] = X_; if (Y_ < B[g][1]) B[g][1] = Y_; if (X_ > B[g][2]) B[g][2] = X_; if (Y_ > B[g][3]) B[g][3] = Y_; }
    for (int i = 0; i < ne; i++) {
        int g = gid[fnd(u, i)];
        if (i < nown) { Pad *p = &P[own[i]]; int x = lround((p->x0 + p->x1) / 2 / S), y = lround((p->y0 + p->y1) / 2 / S); for (int l = 0; l < NL; l++) if (p->lay >> l & 1) MK(x, y, l, g) if (p->lay == (1 << NL) - 1) isv[g] = 1; }
        else { Seg *s = &G[owns[i - nown]]; int m = fmax(1, hypot(s->x1 - s->x0, s->y1 - s->y0) / S); for (int k = 0; k <= m; k++) { int x = lround((s->x0 + (s->x1 - s->x0) * k / m) / S), y = lround((s->y0 + (s->y1 - s->y0) * k / m) / S); for (int l = 0; l < NL; l++) if (s->lay == 9 || s->lay == l) MK(x, y, l, g) } if (s->lay == 9) isv[g] = 1; }
    }
    int e = (int)ceil((HW[n] - BH) / S - 0.01), left, ok = 1; int *joined = calloc(ng + 1, sizeof(int));
    Path *q = &R[n]; q->n = 0;
    int todo = 0; for (int g = 0; g < ng; g++) { joined[g] = plane[n] ? isv[g] : 0; if (!joined[g]) todo++; }
    if (!plane[n]) { joined[0] = 1; todo--; }
    while (todo > 0 && ok) {
        // źródło: przy płaszczyźnie pojedyncza grupa, inaczej wszystko, co już połączone
        int src = -1; if (plane[n]) { for (int g = 0; g < ng; g++) if (!joined[g]) { src = g; break; } }
        stamp++; nh = 0; float best = 1e30; int bk = -1;
        #define HEUR(x, y) ({ float h_ = 1e9; if (plane[n]) h_ = 0; else for (int g = 0; g < ng; g++) if (!joined[g]) { float a_ = fmax(fmax(B[g][0] - (x), (x) - B[g][2]), 0), b_ = fmax(fmax(B[g][1] - (y), (y) - B[g][3]), 0); float o_ = a_ > b_ ? a_ + 0.41f * b_ : b_ + 0.41f * a_; if (o_ < h_) h_ = o_; } h_; })
        for (int i = 0; i < *nt; i++) { int g = mark[touched[i]] - 1; if (plane[n] ? g != src : !joined[g]) continue; int k = touched[i]; D[k] = 0; vis[k] = stamp; Pr[k] = -1; done[k] = 0; push(HEUR((int)(k / NL / ny), (int)(k / NL % ny)), k); }
        while (nh) {
            H t = pop(); int k = t.k; if (done[k]) continue; done[k] = 1;
            int id = k / NL, l = k % NL, x = id / ny, y = id % ny;
            if (!plane[n] && mark[k] && !joined[mark[k] - 1]) { bk = k; break; }
            if (plane[n] && mark[k] && joined[mark[k] - 1]) { bk = k; break; }
            int px = 0, py = 0; if (Pr[k] >= 0) { px = x - Pr[k] / NL / ny; py = y - Pr[k] / NL % ny; }
            for (int d = 0; d < 8 + NL - 1; d++) {
                int nxk; float c;
                if (d < 8) {
                    static const int dx[8] = {1, -1, 0, 0, 1, 1, -1, -1}, dy[8] = {0, 0, 1, -1, 1, -1, 1, -1};
                    int a = x + dx[d], b = y + dy[d]; if (a < 0 || b < 0 || a >= nx || b >= ny) continue;
                    long i = ID(a, b); nxk = i * NL + l;
                    int hard = hT[l][i] || pT[l][i] > 0, soft = sT[l][i];
                    if (e > 0 && !mark[nxk]) for (int r = 1; r <= e && !hard; r++) for (int w = 0; w < 8; w++) { int A = a + dx[w] * (w < 4 ? r : lround(r * .71)), Bq = b + dy[w] * (w < 4 ? r : lround(r * .71)); if (A < 0 || Bq < 0 || A >= nx || Bq >= ny) { hard = 1; break; } long j = ID(A, Bq); if (hT[l][j] || pT[l][j] > 0) { hard = 1; break; } if (sT[l][j] > soft) soft = sT[l][j]; }
                    if (hard && !mark[nxk]) continue;
                    c = (d < 4 ? 1.f : 1.4142f) * (1.f + hist[l][i]) * (1.f + pres * soft);
                    if (l == 0 ? dx[d] && !dy[d] : l == NL - 1 ? dy[d] && !dx[d] : 0) c *= 1.15f;
                    if ((px || py) && (px != dx[d] || py != dy[d])) c += 0.15f;
                } else {
                    long i = id; if (hV[i] || pV[i] > 0) continue;
nxk = i * NL + (l + 1 + d - 8) % NL;
                    c = (9.f + histV[i] * 6) * (1.f + pres * sV[i]);
                    if (plane[n] && pm[(n + 1 <= 0 ? 0 : 0) + i] & plane[n]) { if (D[k] + c < best) { best = D[k] + c; bk = -2 - k; } }
                }
                float nd = D[k] + c;
                if (vis[nxk] != stamp || (!done[nxk] && nd < D[nxk])) { vis[nxk] = stamp; done[nxk] = 0; D[nxk] = nd; Pr[nxk] = k; push(nd + HEUR(nxk / NL / ny, nxk / NL % ny), nxk); }
            }
            if (bk <= -2 && nh && hp[0].f >= best) break;
        }
        int via_end = 0; if (bk <= -2) { via_end = 1; bk = -2 - bk; }
        if (bk == -1) { if (pres < 0.41f) printf("    uwieziona siec %d przy %.1f %.1f\n", n, src >= 0 ? B[src][0] * S : -1., src >= 0 ? B[src][1] * S : -1.); ok = 0; break; }
        int tg = !via_end ? mark[bk] - 1 : -1;
        if (q->n + 4 >= q->cap) { q->cap = q->cap * 2 + 65536; q->v = realloc(q->v, q->cap * sizeof(int)); }
        #define ADD(z) { if (q->n + 4 >= q->cap) { q->cap *= 2; q->v = realloc(q->v, q->cap * sizeof(int)); } q->v[q->n++] = (z); }
        if (via_end) ADD((bk / NL) * NL + (bk % NL + 1) % NL)
        int s0 = q->n; for (int k = bk; k >= 0; k = Pr[k]) ADD(k)
        ADD(-1)
        if (plane[n]) { joined[src] = 1; todo--; for (int i = s0; i < q->n - 1; i++) if (!mark[q->v[i]]) { touched[(*nt)++] = q->v[i]; mark[q->v[i]] = src + 1; } }
        else { joined[tg] = 1; todo--; for (int i = s0; i < q->n - 1; i++) if (!mark[q->v[i]]) { touched[(*nt)++] = q->v[i]; mark[q->v[i]] = tg + 1; } }
    }
    for (int i = 0; i < *nt; i++) mark[touched[i]] = 0;
    free(u); free(gid); free(has); free(isv); free(joined);
    return ok;
}

int run(int nx_, int ny_, uint8_t *t0, uint8_t *v, int nnet, double *hw, int *pl, uint8_t *pmask, int np, int *pn, double *pr, int ns, int *sn, double *sr, int iters, int *out, int outcap, int *fail) {
    nx = nx_; ny = ny_; N = (long)nx * ny; for (int l = 0; l < NL; l++) hT[l] = t0 + N * l; hV = v; HW = hw; plane = pl; pm = pmask;
    for (int l = 0; l < NL; l++) { pT[l] = calloc(N, 2); sT[l] = calloc(N, 2); hist[l] = calloc(N, 4); } pV = calloc(N, 2); sV = calloc(N, 2); histV = calloc(N, 4);
    D = malloc(N * 4 * NL); Pr = malloc(N * 4 * NL); vis = calloc(N * NL, 4); done = calloc(N * NL, 1); uint16_t *mark = calloc(N * NL, 2); int *tch = malloc(N * 4 * NL), nt;
    nP = np; nG = ns; P = malloc(sizeof(Pad) * (np + 1)); G = malloc(sizeof(Seg) * (ns + 1)); R = calloc(nnet, sizeof(Path));
    for (int i = 0; i < np; i++) { P[i] = (Pad){pn[2 * i], pn[2 * i + 1], pr[4 * i], pr[4 * i + 1], pr[4 * i + 2], pr[4 * i + 3]}; pad(&P[i], 1); }
    for (int i = 0; i < ns; i++) { G[i] = (Seg){sn[2 * i], sn[2 * i + 1], sr[5 * i], sr[5 * i + 1], sr[5 * i + 2], sr[5 * i + 3], sr[5 * i + 4]}; seg(&G[i], 1); }
    int *own = malloc(sizeof(int) * (np + 1)), *ows = malloc(sizeof(int) * (ns + 1)); int *need = malloc(nnet * 4), *ord = malloc(nnet * 4); double *len = malloc(nnet * 8);
    for (int n = 0; n < nnet; n++) { need[n] = 1; ord[n] = n; double a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (int i = 0; i < np; i++) if (P[i].net == n) { a = fmin(a, P[i].x0); b = fmin(b, P[i].y0); c = fmax(c, P[i].x1); d = fmax(d, P[i].y1); } len[n] = pl[n] ? -1 : c - a + d - b; fail[n] = 0; }
    for (int i = 0; i < nnet; i++) for (int j = i; j && len[ord[j]] < len[ord[j - 1]]; j--) { int t = ord[j]; ord[j] = ord[j - 1]; ord[j - 1] = t; }
    float pres = 0.4f; int bad = 0;
    for (int it = 0; it < iters; it++) {
        for (int o = 0; o < nnet; o++) {
            int n = ord[o]; if (!need[n]) continue;
            path(n, -1); int no = 0, ns_ = 0;
            for (int i = 0; i < np; i++) if (P[i].net == n) { own[no++] = i; pad(&P[i], -1); }
            for (int i = 0; i < ns; i++) if (G[i].net == n) { ows[ns_++] = i; seg(&G[i], -1); }
            fail[n] = !route_net(n, pres, own, no, ows, ns_, mark, tch, &nt);
            for (int i = 0; i < no; i++) pad(&P[own[i]], 1);
            for (int i = 0; i < ns_; i++) seg(&G[ows[i]], 1);
            path(n, 1);
        }
        bad = 0; int nf = 0;
        for (int n = 0; n < nnet; n++) {                                   // kolizje: węzeł leży w obszarze innej sieci
            path(n, -1); int c = 0; Path *q = &R[n];
            for (int i = 0; i < q->n; i++) { if (q->v[i] < 0) continue; long id = q->v[i] / NL; int l = q->v[i] % NL;
                int via = (i + 1 < q->n && q->v[i + 1] >= 0 && q->v[i + 1] / NL == id) || (i && q->v[i - 1] >= 0 && q->v[i - 1] / NL == id);
                int hit = sT[l][id] > 0; if (!via && HW[n] > BH + 0.001) { int e = (int)ceil((HW[n] - BH) / S - 0.01); long x = id / ny, y = id % ny; for (int r = 1; r <= e; r++) { if (x + r < nx && sT[l][ID(x + r, y)] > 0) hit = 1; if (x >= r && sT[l][ID(x - r, y)] > 0) hit = 1; if (y + r < ny && sT[l][ID(x, y + r)] > 0) hit = 1; if (y >= r && sT[l][ID(x, y - r)] > 0) hit = 1; } }
                if (hit) { hist[l][id] += 0.4f * (1 + it / 6); c++; } if (via && sV[id] > 0) { histV[id] += 0.6f * (1 + it / 6); c++; } }
            path(n, 1); need[n] = c > 0; fail[n] = fail[n] | (c > 0 ? 2 : 0); bad += c > 0; nf += fail[n] & 1;
        }
        printf("  przebieg %d: kolizji %d, bez drogi %d\n", it + 1, bad, nf); fflush(stdout);
        if (!bad) break;
        if (it % 10 == 9 && bad < 80) { static int hh[40][40]; memset(hh, 0, sizeof hh); for (int n = 0; n < nnet; n++) if (need[n]) { path(n, -1); Path *q = &R[n]; for (int i = 0; i < q->n; i++) if (q->v[i] >= 0) { long id = q->v[i] / NL; if (sT[q->v[i] % NL][id] > 0) hh[(id / ny) / 50][(id % ny) / 50]++; } path(n, 1); } for (int k = 0; k < 8; k++) { int a = 0, c = 0; for (int i = 0; i < 40; i++) for (int j = 0; j < 40; j++) if (hh[i][j] > hh[a][c]) a = i, c = j; if (hh[a][c]) printf("    tlok %d-%d,%d-%d: %d\n", a * 5, a * 5 + 5, c * 5, c * 5 + 5, hh[a][c]); hh[a][c] = 0; } }
        if (it > 190 && nf && bad <= nf) break;
        pres *= 1.3f; if (pres > 10) pres = 10;
        if (it > 8 && it % 6 == 0) for (int n = 0; n < nnet; n++) if (fail[n] & 1) need[n] = 1;
    }
    int m = 0; for (int n = 0; n < nnet; n++) { if (m + R[n].n + 2 > outcap) return -1; out[m++] = -10 - n; for (int i = 0; i < R[n].n; i++) out[m++] = R[n].v[i]; free(R[n].v); }
    for (int l = 0; l < NL; l++) { free(pT[l]); free(sT[l]); free(hist[l]); } free(pV); free(sV); free(histV); free(D); free(Pr); free(vis); free(done); free(mark); free(tch); free(P); free(G); free(R); free(own); free(ows); free(need); free(ord); free(len); free(hp); hp = 0; ch = nh = 0; stamp = 0;
    fail[nnet] = bad; return m;
}
