
import numpy as np, json, random
ROOT = 'D:/moxing/td_test2/'
PHYS = 'D:/moxing/td_test4/td_c25c/'                # Blender 里用真物理重算的碎块下落(后落的压在先落的上,不穿模不悬空)
TC = np.load(PHYS + 'traj_collapse.npy')           # 整面墙一起塌的那些碎块(第 0 帧 = 开始塌的那一刻)
TR = np.load(PHYS + 'traj.npy')                    # 每个碎块每一帧的 位置+角度+大小
META = json.load(open(ROOT + 'wall.json')); M2 = json.load(open(PHYS + 'wall2.json'))
NPIECE = M2['npiece']; PB = np.array(M2['piece_brick']); NF = TR.shape[1]   # 第 k 个碎块属于哪块砖
BR = META['bricks']; NB = len(BR)
SEED = 7                                           # 碎的顺序;碎块的落点是按这个顺序算好的,改了这个数就要回 Blender 重算
ORDER = list(range(NB)); random.Random(SEED).shuffle(ORDER)             # 砖按这个打乱的顺序碎
CAT = int(M2['collapse_at'])                       # 碎到第几块时,剩下的整面墙一起塌(改这个数要回 Blender 重算)
CB = [int(b) for b in M2['collapse_bricks']]       # 一起塌的是哪些砖
CDEL = np.zeros(NB); CDEL[CB] = [M2['collapse_delay'][str(b)] for b in CB]   # 每块砖比开始塌晚几帧才裂
ISC = np.zeros(NB, dtype=bool); ISC[CB] = True
NPC = int(M2['collapse_npiece']); PBC = np.array(M2['collapse_piece_brick']); NFC = TC.shape[1]
KC = [np.nonzero(PBC == b)[0] for b in range(NB)]  # 一起塌的时候,每块砖有哪些碎块
IDXC = np.arange(NPC)
RANK = np.zeros(NB, dtype=np.int64); RANK[ORDER] = np.arange(NB)        # 每块砖排第几个碎
KS = [np.nonzero(PB == b)[0] for b in range(NB)]   # 每块砖有哪些碎块
LASTF = np.array(M2['lastf'], dtype=np.float64)    # 每块砖的碎块到第几帧就都不动了
CELL = META['cell']; COLS = META['cols']; ROWS = META['rows']
C0 = [int(round((b['x'] - b['s'] / 2 + COLS * CELL / 2) / CELL)) for b in BR]   # 每块砖占哪几列
R0 = [int(round((b['y'] - b['s'] / 2) / CELL)) for b in BR]                     # 每块砖最下面在第几行
NN = [int(b['n']) for b in BR]                     # 每块砖边长几格
BY = np.array([b['y'] for b in BR])                # 每块砖原来的高度
FOOT_Y = 0.0                                       # 地面的高度(最底排砖的底边)
PV2 = np.array(M2['pv2'], dtype=np.float64)        # 每块砖的碎块最后落成的那一堆在哪(给烟用)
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
STATE = {'n': 0, 'pend': [], 'ct0': -1.0}        # ct0 = 整面墙是什么时候开始塌的(-1 = 还没塌)
IDX = np.arange(NPIECE)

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

def apply(changes):
    for b, ph in changes:
        op('b%03d' % b).render = (ph == 0)
        for k in KS[b]: op('pc%04d' % k).render = (ph == 1)
        q = op('qb%03d' % b)                       # 整面塌的碎片:每块砖合并成一个物体(qb),比一片一个物体快
        if q: q.render = (ph == 1)
        op('r%03d' % b).render = (ph == 2)

def move(items):
    for b, ty, rz in items:
        c = op('b%03d' % b); c.par.ty = ty; c.par.rz = rz

def onCook(scriptOp):
    now = scriptOp.inputs[0][0].eval()
    t = op('trigger'); v = t[0].eval() if t.numChans else 0.0
    nv = int(max(0, min(NB, round(v))))
    boom = nv >= CAT                               # 到了第 CAT 块:剩下的一起塌
    n = min(nv, CAT)             # 输入的数字是几,就碎几块砖
    n0 = STATE['n']
    if n > n0:                                     # 数字变大:新增的那几块依次开始碎
        new = (RANK >= n0) & (RANK < n); ST[new] = now + 0.22 * (RANK[new] - n0)
        STATE['pend'] += [float(s) + WAIT for s in ST[new]]
    elif n < n0:                                   # 数字变小:整面墙先复原,再把前 n 块直接算成已经碎完
        ST[:] = -1.0; DC[:] = 0; DFROM[:] = 0; DT0[:] = -1.0; STATE['pend'] = []; STATE['ct0'] = -1.0
        ACTIVE.update(range(NB))
        if n > 0:
            ST[RANK < n] = now - 1000.0; settle(now, True)
            if boom: STATE['ct0'] = now - 1000.0; ST[ISC] = now - 1000.0
    STATE['n'] = n
    if not boom and STATE['ct0'] >= 0:             # 数字退回到 CAT 以下:把塌掉的墙立回来
        STATE['ct0'] = -1.0; ST[ISC] = -1.0; ACTIVE.update(CB)
    if boom and STATE['ct0'] < 0:                  # 开始整面塌:每块砖按自己的延迟依次裂开
        last = float(ST[~ISC].max()) if n > 0 else now
        STATE['ct0'] = max(now, last) + 0.25; ST[ISC] = STATE['ct0'] + CDEL[ISC] / 60.0; STATE['pend'] = []
    if not STATE.get('init'):                      # 刚打开文件时:把每块砖的显示状态和高度对一遍(存盘时留下的旧样子不算数)
        STATE['init'] = True; PH[:] = -1; ACTIVE.update(range(NB))
    if STATE['pend'] and STATE['ct0'] < 0 and now >= min(STATE['pend']):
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
    endf = np.where(ISC, NFC - CDEL + 20, LASTF + 20)   # 每块砖的碎块到第几帧换成落定的那一堆
    ph = np.where((ST < 0) | (el < 0), 0, np.where(el < endf, 1, 2))
    ch = np.nonzero(ph != PH)[0]
    if len(ch):
        run('args[0](args[1])', apply, [(int(b), int(ph[b])) for b in ch], delayFrames=1)
        PH[ch] = ph[ch]
    fr = np.clip(el, 0, NF - 1).astype(np.int64)[PB]
    arr = TR[IDX, fr]                              # 位置、角度、大小全部直接用 Blender 算好的(下落的格数、堆在哪都已经算在里面)
    fc = int(np.clip((now - STATE['ct0']) * 60.0, 0, NFC - 1)) if STATE['ct0'] >= 0 else 0
    arc = TC[IDXC, fc]                             # 整面塌的碎块:大家用同一个时钟
    out = arr.reshape(-1)                          # 整面塌的碎片不走这里了,由 qtraj 直接算每个点的位置
    scriptOp.copyNumpyArray(np.ascontiguousarray(out.reshape(-1, 1)).astype(np.float32))
    return
