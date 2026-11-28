import numpy as np
# 研磨时的细尘:每捣一下,只在杵头压下去的那个位置冒几小团很淡的尘,不到一秒就散。输出和墙那边的烟一样是 7 行(x y z 大小 转角 浓淡 亮度)
PUFFS = 5          # 每捣一下冒几团
ALPHA = 0.28       # 最浓多少(越大越明显。实测 0.1 几乎看不见,0.5 是一小团明显的尘;0.28 是"仔细看能看到")
LIFE = 0.9         # 每团活几秒
RISE = 0.22        # 每秒往上飘多少
SIZE = (0.16, 0.50)  # 刚冒出来多大、散开后多大
NMAX = 24
BONE_PUFFS = 7     # 骨片碎开时每块冒几团扬尘
BONE_ALPHA = 0.16  # 骨片扬尘最浓多少(很淡)
BONE_LIFE = 1.6    # 每团活几秒
BONE_RISE = 0.18   # 每秒往上飘多少
BONE_SIZE = (0.35, 1.10)   # 刚冒出来多大、散开后多大(场景里的实际大小)
RS = np.random.RandomState(3); RND = RS.uniform(-1, 1, (NMAX * PUFFS, 4)); BRND = RS.uniform(-1, 1, (3 * BONE_PUFFS, 4))
def onCook(scriptOp):
    S = op('p2_drv').module.S; now = absTime.seconds; ev = S.get('press_ev', [])[-NMAX:]
    out = np.zeros((7, NMAX * PUFFS + 3 * BONE_PUFFS), dtype=np.float32)
    for j, (t0, x, y, z) in enumerate(ev):
        age = now - t0
        if age < 0 or age > LIFE: continue
        u = age / LIFE
        for q in range(PUFFS):
            i = j * PUFFS + q; r = RND[i]
            out[0, i] = x + 0.10 * r[0] * (0.3 + u); out[1, i] = y + 0.04 + RISE * age + 0.03 * r[1]; out[2, i] = z + 0.10 * r[2] * (0.3 + u)
            out[3, i] = SIZE[0] + (SIZE[1] - SIZE[0]) * (1 - (1 - u) ** 2); out[4, i] = 180 * r[3] + 20 * age
            out[5, i] = ALPHA * min(u / 0.12, 1.0) * (1 - u) ** 1.5; out[6, i] = 0.75
    # 骨片碎开(第 3 下)时,在那块骨片上方冒一小团很淡的扬尘。这团尘借用研磨细尘的这一套,所以位置要换算到臼的坐标里
    try:
        drv = op('p2_drv').module; POS = drv.POS; SC = drv.SC; hits = op('script2_callbacks').module.state.get('hits', {}); g2 = op('geo2')
        for b in range(3):
            h = hits.get(b, [])
            if len(h) < 3: continue
            age = now - h[2]
            if age < 0 or age > BONE_LIFE: continue
            u = age / BONE_LIFE
            for q in range(BONE_PUFFS):
                i = NMAX * PUFFS + b * BONE_PUFFS + q; r = BRND[b * BONE_PUFFS + q]
                wx = g2.par.tx.eval() + (b - 1) * 2.6 + 0.55 * r[0] * (0.35 + u); wy = g2.par.ty.eval() + 0.10 + BONE_RISE * age + 0.06 * r[1]; wz = g2.par.tz.eval() + 0.45 * r[2] * (0.35 + u)
                out[0, i] = (wx - POS[0]) / SC; out[1, i] = (wy - POS[1]) / SC; out[2, i] = (wz - POS[2]) / SC
                out[3, i] = (BONE_SIZE[0] + (BONE_SIZE[1] - BONE_SIZE[0]) * (1 - (1 - u) ** 2)) / SC; out[4, i] = 180 * r[3] + 15 * age
                out[5, i] = BONE_ALPHA * min(u / 0.10, 1.0) * (1 - u) ** 1.6; out[6, i] = 0.8
    except Exception: pass
    scriptOp.copyNumpyArray(out)
    return
