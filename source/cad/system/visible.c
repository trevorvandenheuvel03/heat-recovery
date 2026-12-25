// Visible parts of projected line segments behind a triangle mesh (parallel projection). x, y on the sheet, z towards the viewer.
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { double a, b; } iv;
static int cmp(const void *p, const void *q) { double d = ((iv *)p)->a - ((iv *)q)->a; return d < 0 ? -1 : d > 0; }

// tri: 9 per triangle; seg: 6 per segment. Writes (segment, t0, t1) triples; returns how many, or -1 if out is too small.
long visible(long nt, const double *tri, long ns, const double *seg, const double *eps, double cell, long maxout, double *out) {
  double x0 = 1e30, y0 = 1e30, x1 = -1e30, y1 = -1e30;
  for (long i = 0; i < nt * 3; i++) { double x = tri[3 * i], y = tri[3 * i + 1]; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  long nx = (long)((x1 - x0) / cell) + 1, ny = (long)((y1 - y0) / cell) + 1, nc = nx * ny;
  long *start = calloc(nc + 1, sizeof(long));
  double *pl = malloc(nt * 3 * sizeof(double)); char *ok = calloc((size_t)nt, 1);
  for (long i = 0; i < nt; i++) {
    const double *t = tri + 9 * i;
    double ax = t[3] - t[0], ay = t[4] - t[1], az = t[5] - t[2], bx = t[6] - t[0], by = t[7] - t[1], bz = t[8] - t[2], det = ax * by - ay * bx;
    double la = hypot(ax, ay), lb = hypot(bx, by), lc = hypot(bx - ax, by - ay), m = la > lb ? la : lb; if (lc > m) m = lc;
    if (fabs(det) < 1e-3 * m || m == 0) continue;                    // edge-on triangles hide nothing
    ok[i] = 1; pl[3 * i] = (az * by - ay * bz) / det; pl[3 * i + 1] = (ax * bz - az * bx) / det; pl[3 * i + 2] = t[2] - pl[3 * i] * t[0] - pl[3 * i + 1] * t[1];
  }
#define CELLS(BODY) for (long i = 0; i < nt; i++) { if (!ok[i]) continue; const double *t = tri + 9 * i; \
    double a0 = fmin(t[0], fmin(t[3], t[6])), a1 = fmax(t[0], fmax(t[3], t[6])), b0 = fmin(t[1], fmin(t[4], t[7])), b1 = fmax(t[1], fmax(t[4], t[7])); \
    for (long cx = (long)((a0 - x0) / cell); cx <= (long)((a1 - x0) / cell); cx++) for (long cy = (long)((b0 - y0) / cell); cy <= (long)((b1 - y0) / cell); cy++) { long c = cx * ny + cy; BODY } }
  CELLS(start[c + 1]++;)
  for (long c = 0; c < nc; c++) start[c + 1] += start[c];
  long *fill = malloc(nc * sizeof(long)); memcpy(fill, start, nc * sizeof(long));
  int *list = malloc((start[nc] + 1) * sizeof(int));
  CELLS(list[fill[c]++] = (int)i;)
  long *stamp = malloc(nt * sizeof(long)); for (long i = 0; i < nt; i++) stamp[i] = -1;
  long no = 0, cap = 1024; iv *h = malloc(cap * sizeof(iv));
  for (long s = 0; s < ns; s++) {
    const double *g = seg + 6 * s; double dx = g[3] - g[0], dy = g[4] - g[1], dz = g[5] - g[2], L = hypot(dx, dy); if (L < 1e-6) continue;
    long nh = 0;
    // walk the grid cell by cell along the segment
    double gx = (g[0] - x0) / cell, gy = (g[1] - y0) / cell, ddx = dx / cell, ddy = dy / cell;
    long cx = (long)floor(gx), cy = (long)floor(gy), ex = (long)floor(gx + ddx), ey = (long)floor(gy + ddy), sx = ddx > 0 ? 1 : -1, sy = ddy > 0 ? 1 : -1, left = labs(ex - cx) + labs(ey - cy);
    double tx = fabs(ddx) > 1e-15 ? ((sx > 0 ? cx + 1 : cx) - gx) / ddx : 1e30, ty = fabs(ddy) > 1e-15 ? ((sy > 0 ? cy + 1 : cy) - gy) / ddy : 1e30, ux = fabs(ddx) > 1e-15 ? fabs(1 / ddx) : 1e30, uy = fabs(ddy) > 1e-15 ? fabs(1 / ddy) : 1e30;
    for (;;) {
      if (cx >= 0 && cy >= 0 && cx < nx && cy < ny) {
        long c = cx * ny + cy;
        for (long q = start[c]; q < start[c + 1]; q++) {
          int i = list[q]; if (stamp[i] == s) continue; stamp[i] = s;
          const double *T = tri + 9 * i; double t0 = 0, t1 = 1; int in = 1;
          double ar = (T[3] - T[0]) * (T[7] - T[1]) - (T[4] - T[1]) * (T[6] - T[0]), sg = ar > 0 ? 1 : -1;
          for (int e = 0; e < 3 && in; e++) {
            const double *A = T + 3 * e, *B = T + 3 * ((e + 1) % 3); double hx = B[0] - A[0], hy = B[1] - A[1], el = hypot(hx, hy); if (el < 1e-9) continue;
            double f0 = sg * (hx * (g[1] - A[1]) - hy * (g[0] - A[0])) / el, fd = sg * (hx * dy - hy * dx) / el;     // distance inside this edge
            if (fabs(fd) < 1e-12) { if (f0 < 1e-4) in = 0; } else { double r = -f0 / fd; if (fd > 0) { if (r > t0) t0 = r; } else if (r < t1) t1 = r; }
            if (t0 >= t1) in = 0;
          }
          if (!in) continue;
          double z0 = pl[3 * i] * g[0] + pl[3 * i + 1] * g[1] + pl[3 * i + 2] - g[2] - eps[s], zd = pl[3 * i] * dx + pl[3 * i + 1] * dy - dz;
          double za = z0 + zd * t0, zb = z0 + zd * t1; if (za <= 0 && zb <= 0) continue;
          if (za <= 0) t0 = -z0 / zd; else if (zb <= 0) t1 = -z0 / zd;
          if (t1 - t0 < 1e-9) continue;
          if (nh == cap) { cap *= 2; h = realloc(h, cap * sizeof(iv)); } h[nh].a = t0; h[nh++].b = t1;
        }
      }
      if (left-- <= 0) break;
      if (tx < ty) { cx += sx; tx += ux; } else { cy += sy; ty += uy; }
    }
    if (nh > 1) qsort(h, nh, sizeof(iv), cmp);
    double at = 0, tol = 0.2 / L;                                      // 0.2 mm
    for (long k = 0; k <= nh; k++) {
      double a = k < nh ? h[k].a : 1;
      if (a - at > tol) { if (no == maxout) { no = -1; goto end; } out[3 * no] = s; out[3 * no + 1] = at < tol ? 0 : at; out[3 * no + 2] = a > 1 - tol ? 1 : a; no++; }
      if (k < nh && h[k].b > at) at = h[k].b;
      if (at >= 1 - tol) break;
    }
  }
end:
  free(start); free(fill); free(list); free(stamp); free(pl); free(ok); free(h); return no;
}
