
import numpy as np, json, random
ROOT = 'D:/moxing/td_test2/'
TR = np.load(ROOT + 'traj.npy')                    # 每个碎块每一帧的 位置+角度+大小(Blender 里算好的)
META = json.load(open(ROOT + 'wall.json'))
NPIECE = META['npiece']; IB = np.array(META['inst_brick']); NF = TR.shape[1]
PN = np.array([META['by_piece'][str(k)][0] for k in range(NPIECE)])     # 第 k 种碎块对应运动数据里的第几行
PB = IB[PN]                                                             # 第 k 种碎块属于哪块砖
BR = META['bricks']; NB = len(BR)
SEED = 7                                           # 换一个数 = 换一种随机顺序
ORDER = list(range(NB)); random.Random(SEED).shuffle(ORDER)             # 砖按这个打乱的顺序碎(不再从底下往上)
RANK = np.zeros(NB, dtype=np.int64); RANK[ORDER] = np.arange(NB)        # 每块砖排第几个碎
KS = [np.nonzero(PB == b)[0] for b in range(NB)]   # 每块砖有哪些碎块
MV = np.abs(np.diff(TR[:, :, :3], axis=1)).sum(-1) > 1e-5
LASTI = np.where(MV.any(1), NF - 1 - np.argmax(MV[:, ::-1], axis=1), 0)
LASTF = np.array([LASTI[PN[KS[b]]].max() for b in range(NB)])           # 每块砖的碎块到第几帧就都不动了
FINALY = TR[:, -1, 1]                              # 每个碎块最后落在多高
CELL = META['cell']; COLS = META['cols']; ROWS = META['rows']
C0 = [int(round((b['x'] - b['s'] / 2 + COLS * CELL / 2) / CELL)) for b in BR]   # 每块砖占哪几列
R0 = [int(round((b['y'] - b['s'] / 2) / CELL)) for b in BR]                     # 每块砖最下面在第几行
NN = [int(b['n']) for b in BR]                     # 每块砖边长几格
BY = np.array([b['y'] for b in BR])                # 每块砖原来的高度
# ---- 碎块改小:每块砖的碎块在飞的过程中缩小,并收拢成墙脚下低低的一小堆 ----
SMALL = {1: 0.95, 2: 0.7, 3: 0.52}                 # 小砖 / 中砖 / 大砖的碎块各缩到原来的多少(大砖缩得更狠,不留大板子)
PILE_H = 0.6                                      # 一堆碎块最高多高
PILE_W = 1.5                                       # 一堆碎块从中心往外最多摊多远
FOOT_Y = 0.13                                      # 碎块落在多高(桌面的高度)
FOOT_Z = 0.45                                      # 碎块堆的中心离墙多远(越大越靠近骨片)
PV = np.zeros((NB, 3)); PV2 = np.zeros((NB, 3)); SB = np.ones(NB)
for b in range(NB):
    f = TR[PN[KS[b]], -1, :3]
    PV[b] = (f[:, 0].mean(), f[:, 1].min(), f[:, 2].mean())                    # 原来那一堆的中心(贴地)
    spread = max(1e-3, float(np.abs(f[:, [0, 2]] - PV[b][[0, 2]]).max()))
    SB[b] = min(SMALL[int(BR[b]['n'])], PILE_H / max(1e-3, float(f[:, 1].max() - f[:, 1].min())), PILE_W / spread)
    PV2[b] = (float(np.clip(BR[b]['x'], -4.2, 4.2)), FOOT_Y, FOOT_Z)           # 新的一堆放在这块砖正下方的墙脚
LAY = np.zeros(NB)                                 # 这块砖的碎块落下时,脚下已经有几堆了(越晚碎的堆得越高)
for _i, _b in enumerate(ORDER):
    LAY[_b] = sum(1 for _c in ORDER[:_i] if abs(PV2[_c][0] - PV2[_b][0]) < 0.7)
LAYER_H = 0.06                                     # 每多一层,垫高多少
PV2[:, 1] += np.minimum(LAY, 7) * LAYER_H
PV2[:, 2] += ((LAY % 3) - 1) * 0.14               # 前后错开一点,不排成一条线
SHR0 = 4.0                                         # 碎开后第几帧开始缩
WOB = 0.6                                          # 下落之前先摇晃几秒
FALL = 0.35                                        # 下落用几秒
WAIT = 0.5                                         # 一块砖开始碎之后,过多久检查上面的砖
ST = np.full(NB, -1.0)                             # 每块砖是什么时候开始碎的(-1 = 还完好)
PH = np.zeros(NB, dtype=np.int64)                  # 每块砖现在的样子:0 完好的整块 / 1 正在碎(几十片) / 2 落定的一堆
DC = np.zeros(NB)                                  # 每块砖一共往下掉了几格
DFROM = np.zeros(NB)                               # 这次下落是从第几格开始的
DT0 = np.full(NB, -1.0)                            # 这次下落(含摇晃)是什么时候开始的
BASERZ = {}
ACTIVE = set()                                     # 正在摇晃 / 下落的砖
STATE = {'n': 0, 'pend': []}

def settle(now, instant=False):
    # 没碎的砖里,谁的正下方一格都没有东西,谁就往下掉一格;一直重复到没有悬空的砖
    moved = {}
    again = True
    while again:
        again = False
        live = [b for b in range(NB) if ST[b] < 0 or ST[b] > now]
        g = [[False] * COLS for _ in range(ROWS + 2)]
        for b in live:
            r = R0[b] - int(DC[b])
            for i in range(NN[b]):
                for j in range(NN[b]): g[r + j][C0[b] + i] = True
        for b in sorted(live, key=lambda b: R0[b] - DC[b]):
            r = R0[b] - int(DC[b])
            if r > 0 and not any(g[r - 1][C0[b] + i] for i in range(NN[b])):
                if b not in moved: moved[b] = DC[b]
                DC[b] += 1; again = True; break
    for b, d0 in moved.items():
        DFROM[b] = DC[b] if instant else d0
        DT0[b] = now - (WOB + FALL if instant else 0.0)
        ACTIVE.add(b)

def cur_drop(now):
    t = now - DT0
    p = np.clip((t - WOB) / FALL, 0, 1)
    return np.where(DT0 < 0, DC, DFROM + (DC - DFROM) * p * p) * CELL

def place_rubble():
    for b in range(NB):
        c = op('r%03d' % b)
        c.par.px, c.par.py, c.par.pz = [float(v) for v in PV[b]]
        c.par.sx = c.par.sy = c.par.sz = float(SB[b])
        c.par.tx, c.par.ty, c.par.tz = [float(v) for v in PV2[b] - PV[b]]

def apply(changes):
    for b, ph in changes:
        op('b%03d' % b).render = (ph == 0)
        for k in KS[b]: op('pc%04d' % k).render = (ph == 1)
        op('r%03d' % b).render = (ph == 2)

def move(items):
    for b, ty, rz in items:
        c = op('b%03d' % b); c.par.ty = ty; c.par.rz = rz

def onCook(scriptOp):
    now = scriptOp.inputs[0][0].eval()
    t = op('trigger'); v = t[0].eval() if t.numChans else 0.0
    n = int(max(0, min(NB, round(v))))             # 输入的数字是几,就碎几块砖
    n0 = STATE['n']
    if n > n0:                                     # 数字变大:新增的那几块依次开始碎
        new = (RANK >= n0) & (RANK < n); ST[new] = now + 0.22 * (RANK[new] - n0)
        STATE['pend'] += [float(s) + WAIT for s in ST[new]]
    elif n < n0:                                   # 数字变小:整面墙先复原,再把前 n 块直接算成已经碎完
        ST[:] = -1.0; DC[:] = 0; DFROM[:] = 0; DT0[:] = -1.0; STATE['pend'] = []
        ACTIVE.update(range(NB))
        if n > 0:
            ST[RANK < n] = now - 1000.0; settle(now, True)
    STATE['n'] = n
    if not STATE.get('init'):                      # 刚打开文件时:把每块砖的显示状态和高度对一遍(存盘时留下的旧样子不算数)
        STATE['init'] = True; PH[:] = -1; ACTIVE.update(range(NB))
        run('args[0]()', place_rubble, delayFrames=1)
    if STATE['pend'] and now >= min(STATE['pend']):
        STATE['pend'] = [p for p in STATE['pend'] if p > now]; settle(now)
    drop = cur_drop(now)
    if ACTIVE:                                     # 把还完好的砖挪到它现在该在的高度(摇晃时左右歪一点)
        items = []
        for b in list(ACTIVE):
            if b not in BASERZ: BASERZ[b] = op('b%03d' % b).par.rz.eval()
            tt = now - DT0[b]
            w = float(np.sin(tt * 42.0) * 2.2) if (DT0[b] >= 0 and 0 <= tt < WOB) else 0.0
            items.append((b, float(BY[b] - drop[b]), BASERZ[b] + w))
            if DT0[b] < 0 or tt > WOB + FALL + 0.1: ACTIVE.discard(b); DT0[b] = -1.0
        run('args[0](args[1])', move, items, delayFrames=1)
    el = (now - ST) * 60.0
    ph = np.where((ST < 0) | (el < 0), 0, np.where(el < LASTF + 20, 1, 2))
    ch = np.nonzero(ph != PH)[0]
    if len(ch):
        run('args[0](args[1])', apply, [(int(b), int(ph[b])) for b in ch], delayFrames=1)
        PH[ch] = ph[ch]
    fr = np.clip(el, 0, NF - 1).astype(np.int64)[PB]
    arr = TR[PN, fr].copy()
    d = drop[PB]                                   # 掉下来过的砖,碎的时候碎块也从掉下来之后的高度开始(不低于它最后落地的高度)
    arr[:, 1] = np.maximum(arr[:, 1] - d, np.minimum(arr[:, 1], FINALY[PN]))
    shr1 = np.maximum(30.0, 0.55 * LASTF)
    u = np.clip((el - SHR0) / (shr1 - SHR0), 0, 1); u = (u * u * (3 - 2 * u))[PB]          # 0 = 还是原样,1 = 已经缩好
    sb = SB[PB]
    tgt = PV2[PB] + (arr[:, :3] - PV[PB]) * sb[:, None]
    arr[:, :3] += (tgt - arr[:, :3]) * u[:, None]
    us = np.clip(el / 6.0, 0, 1)[PB]               # 大小在裂开的头几帧就定下来(被烟挡着),之后一路不再变
    arr[:, 6] *= 1 + us * (sb - 1)
    scriptOp.copyNumpyArray(np.ascontiguousarray(arr.reshape(NPIECE * 7, 1)).astype(np.float32))
    return
