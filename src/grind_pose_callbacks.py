import numpy as np
# ★★ 两个最常调的数 ★★
G_START = 0.5      # 研磨从哪个状态开始(0 = 从整块骨片开始;0.5 = 一开始就是一堆小碎块,没有大骨片)。v5c:改它要同时改 gen_grind_v5d.py 里的 G_START 并重跑两遍
N_STROKES = 8      # 从起点状态到全成粉,一共磨几下(每下走 1/N_STROKES)
BURY = 0.85        # 粉越多,越多的碎片被粉盖住(0 = 碎片永远浮在粉面上,要到最后几下才看得见粉;0.85 = 粉占几成,就大约有几成碎片被盖住)
PESTLE_W = (0.80, 0.55)   # 杵头压到、挤开的范围(绕圈方向的弧度宽、里外方向的宽)。杵头半径 0.29(粗头朝下)时用这组;细头朝下时是 (0.5, 0.4)
TILT_K = 0.35      # 碎片躺得有多歪(1 = v5 那样,有的片会立起来;0 = 全部平躺)
# 研磨(第五版 v5):在 v4 上加了"从 G_START 开始、磨 N_STROKES 下";起点那一帧是静止的一堆(G_START 之前碎出来的片都已经落稳)。
# 第四版原说明(v4):真臼是椭圆的,料贴着真臼内表面(高度表)摆;粉堆升多高由"总量不变"的表决定;最小薄片、小颗粒不再先磨小。
# 第三版原说明:每一帧算出每片此刻在臼里的位置、角度、大小(7138 行、8 个数),点的位置交给显卡算。
# 薄片是一棵"切分树":每片碎的时候,它的 2~3 个子片先待在原位(拼起来就是它),再被压开、散到各自的位置。小颗粒、粉、粉堆和第二版一样。
# 输入是 grind_ctl 里的四个数:g = 研磨进度(0~1);phi = 杵转到哪了(弧度);act = 是不是正在磨(0~1);press = 杵这一下压得多实(0~1)
DATA = 'D:/MSc/Project2/P2_assets_grind_bone_2026-11-28/grind_data.npz'
SPREAD = 0.075     # 一片碎开后,子片用进度的这么一小段从"拼在原位"散到各自的位置(约等于捣一下多一点)
GAP = 0.05         # 刚碎开那一刻,子片之间先错开多大的缝(相对子片到父片中心的距离)
HOP = 0.018        # 子片散开的途中被顶起来多高
GROW = 0.02        # 小颗粒冒出来时从"小一号"长到正常大小用多长的进度(和第二版一样)
WEAR = 0.05        # 最小一档薄片、小颗粒在被碾碎之前,用进度的这么一小段先磨小(和第二版一样)
SPAWN = 0.07       # 小颗粒从"被碾碎的那一片的位置"散到自己的位置用多长的进度(和第二版一样)
PUSH = 0.06        # 杵经过时把旁边的碎块往外挤多远
LIFT = 0.035       # 杵经过时把旁边的碎块顶起来多高
KICK = 0.45        # 杵经过时碎块被拨歪多少(0 = 不歪)
MERGE = 0.05       # 落在粉堆上的粉粒,用进度的这么一小段并进粉堆
G = {}
def sm(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def load():
    d = np.load(DATA)
    for k in d.files: G[k] = d[k]
    G['NP'] = len(G['lev']); G['AX'], G['AZ'], G['RCAP'] = [float(v) for v in G['ell']]; G['x0'], G['z0'], G['dx'] = [float(v) for v in G['hgrid']]
    G['HID'] = int(G['heap'][0]); G['HR'] = float(G['heap'][1]); G['HHT'] = float(G['heap'][2])
    G['K'], G['REVPP'], G['PR_'], G['DRAG'] = [float(v) for v in G['pound']]
    pl = G['lev'] == 0
    G['byd'] = [np.nonzero(pl & (G['depth'] == k))[0] for k in range(int(G['depth'][pl].max()) + 1)]      # 薄片按"第几层切出来的"分组:父片一定比子片先算
    G['gi'] = np.nonzero(G['lev'] == 3)[0]; G['qi'] = np.nonzero(G['lev'] == 4)[0]
    # ---- 粉堆升多高(v5b):以"起点时看得见的碎片"为总量。起点粉堆 = 0;之后碎掉多少,粉堆就涨多少;结尾粉堆体积 = 起点碎片体积 ----
    GT = np.linspace(0, 1, 401); lv = G['lev'] <= 4
    loose = np.array([G['pvol'][(G['birth'] <= g) & (g < G['death']) & lv].sum() for g in GT]); base = float(np.interp(G_START, GT, loose))
    need = np.where(GT <= G_START, 0.0, np.maximum.accumulate(np.clip(base - loose, 0, None)))
    fs = np.linspace(0, 1, 201); hv = np.array([heap_volume(f) for f in fs]); G['f_tab'] = np.interp(need, hv, fs); G['f_tab'][GT <= G_START] = 0.0; G['base'] = base; G['F_tab'] = need / max(base, 1e-9); G['GT'] = GT
def Hxz(x, z):                                               # 真臼内表面的高度(查表,双线性插值)
    H = G['Htab']; fx = np.clip((np.asarray(x, dtype=float) - G['x0']) / G['dx'], 0, H.shape[0] - 1.001); fz = np.clip((np.asarray(z, dtype=float) - G['z0']) / G['dx'], 0, H.shape[1] - 1.001)
    i = fx.astype(int); j = fz.astype(int); a = fx - i; b = fz - j
    return H[i, j] * (1 - a) * (1 - b) + H[i + 1, j] * a * (1 - b) + H[i, j + 1] * (1 - a) * b + H[i + 1, j + 1] * a * b
def f_of(g): return float(np.interp(g, np.linspace(0, 1, len(G['f_tab'])), G['f_tab']))      # 粉堆升到多高了(0~1):由"总量不变"反推出来的表
def floor_at(x, z):                                          # 给杵和细尘用:臼里这一处的臼面高度
    if 'lev' not in G: load()
    return float(Hxz(x, z))
def heap_at(rc, th, g):                                      # 给杵用:粉堆此刻在(按圆算的)这一处有多高
    if 'lev' not in G: load()
    return float(max(dome(rc, th) - (1 - f_of(g)) * G['HHT'], 0.0))
def heap_volume(f):                                          # 统计用:粉堆露出臼面的体积
    r = np.linspace(0, 1.0, 101); a = np.linspace(0, 2 * np.pi, 180, endpoint=False); t = np.maximum(G['dome_tab'] - (1 - f) * G['HHT'], 0)
    return float((t * r[:, None]).sum() * (r[1] - r[0]) * (a[1] - a[0]) * G['AX'] * G['AZ'])
def dome(r, a):
    t = G['dome_tab']; i = np.clip((np.asarray(r) * 100).astype(int), 0, 100); j = (np.asarray(a) % (2 * np.pi) / (2 * np.pi) * 180).astype(int) % 180
    return t[i, j]
def m2q(R):                                                  # 旋转矩阵 → 四元数 (w, x, y, z)
    m00, m11, m22 = R[:, 0, 0], R[:, 1, 1], R[:, 2, 2]
    w = np.sqrt(np.maximum(0, 1 + m00 + m11 + m22)) / 2; x = np.sqrt(np.maximum(0, 1 + m00 - m11 - m22)) / 2; y = np.sqrt(np.maximum(0, 1 - m00 + m11 - m22)) / 2; z = np.sqrt(np.maximum(0, 1 - m00 - m11 + m22)) / 2
    x = np.copysign(x, R[:, 2, 1] - R[:, 1, 2]); y = np.copysign(y, R[:, 0, 2] - R[:, 2, 0]); z = np.copysign(z, R[:, 1, 0] - R[:, 0, 1])
    return np.stack([w, x, y, z], 1)
def q2m(q):
    q = q / np.linalg.norm(q, axis=1)[:, None]; w, x, y, z = q.T; R = np.empty((len(q), 3, 3))
    R[:, 0, 0] = 1 - 2 * (y * y + z * z); R[:, 0, 1] = 2 * (x * y - z * w); R[:, 0, 2] = 2 * (x * z + y * w)
    R[:, 1, 0] = 2 * (x * y + z * w); R[:, 1, 1] = 1 - 2 * (x * x + z * z); R[:, 1, 2] = 2 * (y * z - x * w)
    R[:, 2, 0] = 2 * (x * z - y * w); R[:, 2, 1] = 2 * (y * z + x * w); R[:, 2, 2] = 1 - 2 * (x * x + y * y)
    return R
def euler(R):                                                # 旋转矩阵 → 先绕 X 再绕 Y 再绕 Z 的三个角度
    return np.degrees(np.arctan2(R[:, 2, 1], R[:, 2, 2])), np.degrees(-np.arcsin(np.clip(R[:, 2, 0], -1, 1))), np.degrees(np.arctan2(R[:, 1, 0], R[:, 0, 0]))
def home(I, g, phi, act, press, f, extra_up):
    """这几片"平时"待的位置和朝向:贴着臼底那一处的弧面躺,被杵带着慢慢转,杵经过时被挤开、顶起、拨歪"""
    rn = G['rnd'][I]; r0 = G['r0'][I]; w = G['w'][I]
    th = G['th0'][I] + phi * w; dth = (th - phi + np.pi) % (2 * np.pi) - np.pi
    bump = np.exp(-(dth / PESTLE_W[0]) ** 2) * np.exp(-((r0 - G['PR_']) / PESTLE_W[1]) ** 2) * act
    r = np.minimum(r0 + PUSH * bump * (0.4 + 0.6 * G['dfrac'][I]), G['RCAP'])
    heapnow = np.maximum(dome(r, th) - (1 - f) * G['HHT'], 0.0)
    x = G['AX'] * r * np.cos(th); z = G['AZ'] * r * np.sin(th)       # 按圆摆的布局拉成椭圆,落到真臼里
    Fp = float(np.interp(g, G['GT'], G['F_tab']))               # 粉此刻占总量的几成
    bur = sm((BURY * Fp - (rn[:, 7] * 0.5 + 0.5)) / 0.08) * sm(heapnow / 0.010)      # 这片是不是轮到被粉盖住了(只在已经有粉的地方):0 = 浮在上面,1 = 埋在粉面下
    y = Hxz(x, z) + heapnow + extra_up * (1 - bur) - bur * (G['thick'][I] + 0.006) + (LIFT * bump * (1 - press) - 0.012 * bump * press) * (1 - bur)
    pos = np.stack([x, y, z], 1); n1 = len(I); e = 0.05         # 这一处臼面的坡度(隔 0.05 取差,不受模型小面的棱影响)
    n = np.stack([-(Hxz(x + e, z) - Hxz(x - e, z)) / (2 * e), np.ones(n1), -(Hxz(x, z + e) - Hxz(x, z - e)) / (2 * e)], 1)
    n = n + (TILT_K * G['tilt'][I])[:, None] * np.stack([rn[:, 1], np.zeros(n1), rn[:, 3]], 1) + (KICK * bump * (1 - 0.6 * press))[:, None] * np.stack([rn[:, 4], np.zeros(n1), rn[:, 2]], 1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    psi = G['head'][I] - phi * w
    h = np.stack([np.cos(psi), np.zeros(n1), np.sin(psi)], 1); e1 = h - n * (h * n).sum(1)[:, None]; e1 /= np.linalg.norm(e1, axis=1)[:, None]; e2 = np.cross(n, e1)
    return pos, np.stack([e1, e2, n], 2)                     # 三根轴排成矩阵的三列
def pose(g, phi, act, press):
    if 'lev' not in G: load()
    NP = G['NP']; rnd = G['rnd']; birth = G['birth']; death = G['death']; size = G['size']; thick = G['thick']
    bm = np.where(birth <= G_START, -9.0, birth)                 # 算"散开到哪了"用的出生时刻:起点之前碎出来的片当作早就落稳了(起点那一帧没有散到一半的片)
    out = np.zeros((8, NP), dtype=np.float32); pos = np.zeros((NP, 3)); Rm = np.zeros((NP, 3, 3))
    alive = (g >= birth) & (g < death)
    f = f_of(g)                                                  # 粉堆长到多高了(总量不变:碎掉的料有多少,粉堆就涨多少)
    # ---- 薄片(切分树):一层一层算 ----
    for d, I in enumerate(G['byd']):
        I = I[(birth[I] <= g) & (g < death[I] + SPREAD + 1e-6)]      # 只算此刻用得着的片:还在的,以及刚碎、子片还没散开的(子片要跟着它);其余的大小是 0,不用算
        if len(I) == 0: continue
        pH, RH = home(I, g, phi, act, press, f, G['hoff'][I])
        if d == 0: p, R = pH, RH
        else:
            par = G['parent'][I]; e = sm((g - bm[I]) / SPREAD)
            cl = G['cloc'][I] * np.array([1 + GAP * np.minimum(e * 6, 1.0), 1 + GAP * np.minimum(e * 6, 1.0), np.ones(len(I))]).T      # 一碎开就先错出一道缝
            pA = pos[par] + np.einsum('nij,nj->ni', Rm[par], cl)      # 拼在父片上的位置(父片此刻在哪、怎么转,子片就跟着)
            p = pA * (1 - e)[:, None] + pH * e[:, None]; p[:, 1] += HOP * np.sin(np.pi * e)
            qa = m2q(Rm[par]); qb = m2q(RH); qb = np.where((qa * qb).sum(1)[:, None] < 0, -qb, qb)
            R = q2m(qa * (1 - e)[:, None] + qb * e[:, None])
        pos[I] = p; Rm[I] = R
        s = np.where(alive[I], 1.0, 0.0)
        out[0:3, I] = p.T; out[3, I] = s; out[4, I], out[5, I], out[6, I] = euler(R)
    # ---- 小颗粒(和第二版一样:从被碾碎的那一片的位置冒出来,散到自己的位置) ----
    I = G['gi']; I = I[(birth[I] <= g) & (g < death[I] + 0.04)]; rn = rnd[I]
    pH, RH = home(I, g, phi, act, press, f, thick[I] * 0.9 + G['hu'][I] * G['PH'][3] * np.clip(1 - (G['r0'][I] / G['PR'][3]) ** 2, 0, 1))
    par = G['parent'][I]; e = sm((g - bm[I]) / SPAWN)[:, None]
    start = pos[par] + np.stack([rn[:, 5], np.zeros(len(I)), rn[:, 7]], 1) * (size[par] * 0.6)[:, None]
    start[:, 1] = np.maximum(start[:, 1], Hxz(start[:, 0], start[:, 2]) + thick[I] * 0.9)
    p = start * (1 - e) + pH * e; pos[I] = p
    s = np.where(alive[I], 1.0, 0.0)                              # 小颗粒从头到尾一样大(不再"先长大、再磨小")
    out[0:3, I] = p.T; out[3, I] = s; out[4, I], out[5, I], out[6, I] = euler(RH)
    # ---- 粉粒(和第二版一样) ----
    I = G['qi']; I = I[(birth[I] <= g) & ((G['r0'][I] >= G['HR'] * 0.92) | (g < bm[I] + 0.03 + MERGE + 1e-6))]; rn = rnd[I]      # 已经并进粉堆的粉粒不用再算
    pH, RH = home(I, g, phi, act, press, f, thick[I] * 0.9 + 0.004)
    par = G['parent'][I]; e = sm((g - bm[I]) / 0.03)[:, None]
    start = pos[par] + np.stack([rn[:, 5], np.zeros(len(I)), rn[:, 7]], 1) * (size[par] * 0.6)[:, None]
    start[:, 1] = np.maximum(start[:, 1], Hxz(start[:, 0], start[:, 2]) + thick[I] * 0.9)
    p = start * (1 - e) + pH * e
    inside = G['r0'][I] < G['HR'] * 0.92
    s = np.where(alive[I], 1.0, 0.0) * (0.5 + 0.5 * sm((g - bm[I]) / GROW)) * np.where(inside, 1 - sm((g - bm[I] - 0.03) / MERGE), 1.0)
    out[0:3, I] = p.T; out[3, I] = s; out[4, I], out[5, I], out[6, I] = euler(RH)
    h = G['HID']; out[0, h] = 0; out[1, h] = -(1 - f) * G['HHT']; out[2, h] = 0; out[3, h] = 1.0 if f > 0.003 else 0.0; out[4:7, h] = 0
    return out, f
def onCook(scriptOp):
    c = op('p2_drv').module.GS; g = float(c['g']); phi = float(c['phi']); act = float(c['act']); press = float(c['press'])      # 研磨进度等四个数由 p2_drv 给
    key = (round(g, 5), round(phi, 4), round(act, 3), round(press, 3))
    if G.get('key') != key or 'out' not in G:
        G['out'], G['f'] = pose(g, phi, act, press); G['key'] = key
    scriptOp.copyNumpyArray(G['out'])
    return
