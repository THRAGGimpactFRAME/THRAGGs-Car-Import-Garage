"""rimthin.py: fewer triangles for a rim: first the project's own mesh_levels.reduce (keeps shading and picture), then, only for what is
still over the budget, edge collapse by quadrics (points may move, shading is made new)."""
import heapq
import numpy as np
import mesh_levels

STEPS = ((.0001, 12, .01, .001), (.0002, 20, .02, .002), (.0003, 25, .03, .003), (.0005, 30, .05, .004), (.0007, 35, .2, .005), (.001, 40, 1, .006), (.0014, 50, 1, .008), (.002, 60, 1, .01),
         (.003, 75, 9, .015), (.004, 90, 9, .02))

def pack(P, N, U, T, M):
    """only the points in use, equal ones once"""
    c = T.ravel(); key = np.c_[np.round(P[c]*1e6), np.round(N[c]*500), np.round(U[c]*1e4)].astype(np.int64)
    _, a, b = np.unique(key, axis=0, return_index=True, return_inverse=True); c = c[a]
    return P[c], N[c], U[c], b.ravel().reshape(-1, 3), M

def shade(P, T, M, angle=42.):
    """new normals: area-weighted over neighbours within `angle`; returns normals per corner (n,3,3)"""
    n = np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]]); size = np.linalg.norm(n, axis=1); u = n/np.maximum(size, 1e-30)[:, None]
    at = T.ravel(); f = np.repeat(np.arange(len(T)), 3); o = np.argsort(at, kind="stable"); at, f = at[o], f[o]; first = np.searchsorted(at, np.arange(len(P)+1)); out = np.empty((len(T)*3, 3)); cos = np.cos(np.radians(angle))
    for i in range(len(P)):
        j = f[first[i]:first[i+1]]
        if len(j): out[o[first[i]:first[i+1]]] = ((u[j]@u[j].T) > cos).astype(float)@n[j]
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-30)[:, None]; return out.reshape(-1, 3, 3)

def collapse(P, N, U, T, M, goal, gain=None):
    """edge collapse down to `goal` triangles; gain: function of points (n,3) -> weight of a place (the lip must stay round)"""
    first, place = mesh_levels.weld(P, 5e-5); V = P[first].copy(); F = place[T]; ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2]); F, T, M = F[ok], T[ok], M[ok]
    nv = len(V); n = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); A = np.linalg.norm(n, axis=1); n /= np.maximum(A, 1e-30)[:, None]
    g = np.ones(len(F)) if gain is None else gain(V[F].mean(1)); p4 = np.c_[n, -(n*V[F[:, 0]]).sum(1)]; K = p4[:, :, None]*p4[:, None, :]*(A*g)[:, None, None]; Q = np.zeros((nv, 4, 4))
    for k in range(3): np.add.at(Q, F[:, k], K)
    a, b = F.ravel(), F[:, [1, 2, 0]].ravel(); f = np.repeat(np.arange(len(F)), 3); lo, hi = np.minimum(a, b), np.maximum(a, b); key = lo*nv+hi
    _, inv, cnt = np.unique(key*64+M[f], return_inverse=True, return_counts=True)[0:3]; lone = np.flatnonzero(cnt[inv.ravel()] == 1)   # border of a part or a material
    e = V[b[lone]]-V[a[lone]]; m = np.cross(n[f[lone]], e); L = np.linalg.norm(m, axis=1); good = L > 1e-12; lone, m, L = lone[good], m[good]/L[good][:, None], L[good]
    q4 = np.c_[m, -(m*V[a[lone]]).sum(1)]; K = q4[:, :, None]*q4[:, None, :]*(L*L*2*g[f[lone]])[:, None, None]; np.add.at(Q, a[lone], K); np.add.at(Q, b[lone], K)
    faces = [tuple(x) for x in F.tolist()]; uvc = U[T].tolist(); live = np.ones(len(F), bool); around = [set() for _ in range(nv)]
    for i, t in enumerate(faces):
        for v in t: around[v].add(i)
    faces = [list(t) for t in faces]; stamp = [0]*nv; heap = []; V = V.astype(float)
    def best(u, v):
        q = Q[u]+Q[v]; c = [V[u], V[v], (V[u]+V[v])/2]
        try:
            x = np.linalg.solve(q[:3, :3]+np.eye(3)*1e-9*np.trace(q[:3, :3]), -q[:3, 3]); 
            if np.linalg.norm(x-c[2]) < np.linalg.norm(V[u]-V[v]): c.append(x)
        except np.linalg.LinAlgError: pass
        C = np.c_[np.array(c), np.ones(len(c))]; w = np.einsum("ij,jk,ik->i", C, q, C); i = int(w.argmin()); return max(w[i], 0)+1e-9*float(((V[u]-V[v])**2).sum()), c[i]
    def push(u, v):
        w, x = best(u, v); heapq.heappush(heap, (w, u, v, stamp[u], stamp[v], x.tolist()))
    for k in np.unique(key).tolist(): push(k//nv, k % nv)
    left = len(F)
    def turns(u, v, x):
        for i in around[u] | around[v]:
            t = faces[i]
            if u in t and v in t: continue
            old = [V[j] for j in t]; new = [x if j in (u, v) else V[j] for j in t]
            a0, a1, a2 = old; o = cross(a1-a0, a2-a0); a0, a1, a2 = new; w = cross(a1-a0, a2-a0); so, sw = (o@o)**.5, (w@w)**.5
            if sw < 1e-12 and so > 1e-12: return True
            if so > 1e-12 and o@w < .2*so*sw: return True
        return False
    while heap and left > goal:
        w, u, v, su, sv, x = heapq.heappop(heap)
        if stamp[u] != su or stamp[v] != sv: continue
        x = np.array(x); nu = {j for i in around[u] for j in faces[i]}; nw = {j for i in around[v] for j in faces[i]}; both = around[u] & around[v]
        if len((nu & nw)-{u, v}) > len({j for i in both for j in faces[i]}-{u, v}) or turns(u, v, x): continue
        for i in both:
            live[i] = False; left -= 1
            for j in faces[i]:
                if j != u and j != v: around[j].discard(i)
        d = V[u]-V[v]; around[v] -= both; around[u] -= both
        for i in around[v]: faces[i] = [u if j == v else j for j in faces[i]]
        around[u] |= around[v]; around[v] = set(); V[u] = x; Q[u] += Q[v]; stamp[u] += 1; stamp[v] = -1
        for j in {j for i in around[u] for j in faces[i]}-{u}: push(min(u, j), max(u, j))
    F = np.array([faces[i] for i in np.flatnonzero(live)]); uv = np.array(uvc)[live]; M = M[live]
    n = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); s = np.linalg.norm(n, axis=1) > 1e-11; F, uv, M = F[s], uv[s], M[s]
    ns = shade(V, F, M, 50.); return pack(V[F].reshape(-1, 3), ns.reshape(-1, 3), uv.reshape(-1, 2), np.arange(3*len(F)).reshape(-1, 3), M)

def cross(a, b): return np.array((a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]))

def thin(P, N, U, T, M, goal, most, gain=None):
    """most: the largest shape error (m) mesh_levels may make before the collapse takes over. returns mesh, how"""
    if len(T) <= goal: return pack(P, N, U, T, M), "as it is"
    N = N/np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; last = None
    for h, turn, slide, tiny in STEPS:
        if h > most: break
        n = len(T); F, ids = mesh_levels.reduce(P, N, U, T, M, np.full(n, h), np.full(n, h), np.full(n, float(turn)), np.full(n, float(slide)), np.full(n, tiny)); 
        if last is None or len(F) < len(last[0]): last = (F, ids, h)
        if len(F) <= goal: break
    F, ids, h = last; out = pack(P, N, U, F, M[ids])
    if len(F) <= goal: return out, f"mesh_levels {h*1000:.1f} mm, {len(F)}"
    k = len(F); out = collapse(*out, goal, gain); return out, f"mesh_levels {h*1000:.1f} mm to {k}, collapse to {len(out[3])}"

def careful(P, N, U, T, M, cap):
    """for logos: mesh_levels only, the picture may move by 0.02 of itself at most; None when it stays over `cap`"""
    N = N/np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; n = len(T); out = pack(P, N, U, T, M)
    for h, turn, _, tiny in STEPS[1:6]:
        if len(out[3]) <= cap//4: break
        F, ids = mesh_levels.reduce(P, N, U, T, M, np.full(n, h), np.full(n, h), np.full(n, float(turn)), np.full(n, .02), np.full(n, min(tiny, .001))); out = pack(P, N, U, F, M[ids])
    return out if len(out[3]) <= cap else None
