import numpy as np, json
# 烟尘:一堆朝镜头的柔边小方片。三种时候冒烟:砖裂开 / 碎块落到墙脚 / 悬空的砖掉下来砸到下面
EV = json.load(open('D:/moxing/td_test2/dust_events.json'))
K1 = 10; K2 = 14; K3 = 6; K4 = 6               # 每块砖:裂开几团 / 落地几团 / 贴地滚的几团 / 砖下落砸实时几团
DENSE = 1.7                                    # 整体浓淡:1 = 现在这样,0.5 = 淡一半
DRAG = 2.2                                     # 空气阻力:数越大,喷出去以后停得越快
G = {}
def W(): return op('zhuanqiang/traj_callbacks').module
def build():
    w = W(); NB = w.NB; rs = np.random.RandomState(5)
    EP = np.zeros((NB, 3)); SZ = np.ones(NB)
    for e in EV: EP[e['brick']] = e['pos']; SZ[e['brick']] = e['size']
    B = []; T0 = []; OFF = []; VEL = []; LIFE = []; S0 = []; S1 = []; AMAX = []; ROT = []; ROTV = []; KIND = []; GRAV = []
    for b in range(NB):
        s = float(SZ[b]); q = 0.35 + 0.45 * s                      # q:落到墙脚那一小堆的大小(碎块已经缩小过,所以烟也小)
        tl = max(30.0, 0.55 * float(w.LASTF[b])) / 60.0 * 0.7      # 碎块大约什么时候落到墙脚
        for k in range(K1):                                        # 1) 裂开:从砖面往外喷,很快被拖慢,然后往下沉
            B.append(b); KIND.append(0); T0.append(rs.uniform(0.0, 0.08))
            OFF.append((rs.uniform(-0.3, 0.3) * s, rs.uniform(-0.3, 0.3) * s, 0.5 * s + 0.05))
            VEL.append((rs.uniform(-0.9, 0.9) * s, rs.uniform(-0.2, 0.7) * s, rs.uniform(0.8, 2.0) * s)); GRAV.append(-0.35)
            LIFE.append(rs.uniform(1.0, 1.7)); S0.append(0.3 * s); S1.append(rs.uniform(1.2, 1.9) * s); AMAX.append(rs.uniform(0.22, 0.34)); ROT.append(rs.uniform(0, 360)); ROTV.append(rs.uniform(-30, 30))
        for k in range(K2):                                        # 2) 落地:碎块落到墙脚的那一刻,往两边和上方炸开一小团
            B.append(b); KIND.append(1); T0.append(tl + rs.uniform(-0.05, 0.15))
            OFF.append((rs.uniform(-0.6, 0.6) * q, 0.05, rs.uniform(-0.2, 0.3)))
            ang = rs.uniform(0, np.pi); sp = rs.uniform(0.6, 1.6) * q
            VEL.append((np.cos(ang) * sp, rs.uniform(0.4, 1.2) * q, abs(np.sin(ang)) * sp * 0.8)); GRAV.append(-0.25)
            LIFE.append(rs.uniform(2.0, 3.2)); S0.append(0.3 * q); S1.append(rs.uniform(1.7, 2.7) * q); AMAX.append(rs.uniform(0.2, 0.32)); ROT.append(rs.uniform(0, 360)); ROTV.append(rs.uniform(-18, 18))
        for k in range(K3):                                        # 3) 贴地的尘:沿桌面往前、往两边慢慢铺开
            B.append(b); KIND.append(2); T0.append(tl + rs.uniform(0.1, 0.5))
            OFF.append((rs.uniform(-0.8, 0.8) * q, 0.02, rs.uniform(0.0, 0.5)))
            VEL.append((rs.uniform(-0.8, 0.8), rs.uniform(0.02, 0.1), rs.uniform(0.4, 1.2))); GRAV.append(0.0)
            LIFE.append(rs.uniform(3.5, 5.5)); S0.append(0.4 * q); S1.append(rs.uniform(2.0, 3.0) * q); AMAX.append(rs.uniform(0.12, 0.2)); ROT.append(rs.uniform(0, 360)); ROTV.append(rs.uniform(-8, 8))
        for k in range(K4):                                        # 4) 悬空的砖掉下来砸实:从砖的底边往两边挤出一小股灰
            B.append(b); KIND.append(3); T0.append(rs.uniform(0.0, 0.06))
            sd = 1.0 if k % 2 else -1.0
            OFF.append((sd * rs.uniform(0.2, 0.5) * s, -0.5 * s, 0.5 * s + 0.05))
            VEL.append((sd * rs.uniform(0.5, 1.3) * s, rs.uniform(0.0, 0.4) * s, rs.uniform(0.3, 0.9) * s)); GRAV.append(-0.2)
            LIFE.append(rs.uniform(0.8, 1.4)); S0.append(0.2 * s); S1.append(rs.uniform(0.9, 1.4) * s); AMAX.append(rs.uniform(0.2, 0.3)); ROT.append(rs.uniform(0, 360)); ROTV.append(rs.uniform(-25, 25))
    for n, v in (('B', B), ('T0', T0), ('OFF', OFF), ('VEL', VEL), ('LIFE', LIFE), ('S0', S0), ('S1', S1), ('AMAX', AMAX), ('ROT', ROT), ('ROTV', ROTV), ('KIND', KIND), ('GRAV', GRAV)): G[n] = np.array(v)
    G['EP'] = EP; G['DCp'] = np.array(w.DC, dtype=float).copy(); G['DROPT'] = np.full(NB, -1.0); G['DROPY'] = np.zeros(NB); G['NB'] = NB
def onCook(scriptOp):
    now = scriptOp.inputs[0][0].eval(); w = W()
    if 'B' not in G or G.get('NB') != w.NB: build()
    g = G; B = g['B']; KIND = g['KIND']; ST = w.ST; DC = np.array(w.DC, dtype=float); EP = g['EP']
    if not (ST >= 0).any(): g['DROPT'][:] = -1.0                  # 墙复原了:掉落的烟也清掉
    for b in np.nonzero(DC > g['DCp'])[0]:                        # 哪块没碎的砖刚开始往下掉:记下它砸实的时间和位置
        t1 = float(w.DT0[b]) + w.WOB + w.FALL
        if w.DT0[b] >= 0 and t1 > now - 0.2: g['DROPT'][b] = t1; g['DROPY'][b] = EP[b, 1] - DC[b] * w.CELL
    g['DCp'] = DC
    t0 = np.where(KIND == 3, g['DROPT'][B], ST[B])
    age = now - t0 - g['T0']
    act = ST >= 0; dens = np.zeros(g['NB'])
    if act.any():
        ta = ST[act]; dens[act] = (np.abs(ta[:, None] - ta[None, :]) < 1.5).sum(1)       # 1.5 秒内有多少块砖一起碎:多 = 大崩塌
    big = np.clip((dens - 4) / 10.0, 0, 1)[B] * (KIND != 3)       # 0 = 单块碎(小烟),1 = 大崩塌(大烟)
    life = g['LIFE'] * (1 + 0.6 * big + 0.5 * big * (KIND == 2))
    on = (t0 >= 0) & (age > 0) & (age < life)
    t = np.clip(age, 0, None)
    base = np.empty((len(B), 3))
    k0 = KIND == 0; k3 = KIND == 3; kl = ~(k0 | k3)
    base[k0] = np.stack([EP[B[k0], 0], EP[B[k0], 1] - DC[B[k0]] * w.CELL, EP[B[k0], 2]], 1)
    base[k3] = np.stack([EP[B[k3], 0], g['DROPY'][B[k3]], EP[B[k3], 2]], 1)
    base[kl] = np.stack([w.PV2[B[kl], 0], w.PV2[B[kl], 1], w.PV2[B[kl], 2]], 1)
    d = (1 - np.exp(-DRAG * t)) / DRAG                             # 有阻力时走过的距离:一开始快,很快就停
    p = base + g['OFF'] + g['VEL'] * (1 + 0.6 * big)[:, None] * d[:, None]
    p[:, 1] += g['GRAV'] * t * t * 0.5 + 0.05 * t * (KIND == 1)
    u = np.clip(age / life, 0, 1)
    sc = g['S0'] + (g['S1'] * (1 + 0.5 * big) - g['S0']) * (1 - (1 - u) ** 2)
    p[:, 1] = np.maximum(p[:, 1], w.FOOT_Y + 0.4 * sc)             # 烟团中心至少离桌面小半个身位:方片不被桌面切出直边
    p[:, 2] = np.maximum(p[:, 2], 0.4 * sc + 0.25)                 # 同理,不让方片插进后面的墙里
    a = g['AMAX'] * np.where(u < 0.06, u / 0.06, (1 - u) ** 1.5 / 0.94 ** 1.5)           # 一出现就浓,然后一路变淡
    a = a / (1 + 0.1 * np.maximum(dens - 2, 0))[B]                # 很多砖一起碎时每团淡一些,不然叠成一堵土墙
    a = a * np.where(big > 0, np.clip(1.3 - 0.3 * p[:, 1], 0.35, 1.3), 1.0) * DENSE
    a = np.where(on, a, 0.0); sc = np.where(on, sc, 0.0)
    lum = 0.8 + 0.2 * np.clip((1 - p[:, 0] / 5.0) / 2, 0, 1)       # 靠近左上那盏灯的一侧亮一点
    out = np.stack([p[:, 0], p[:, 1], p[:, 2], sc, g['ROT'] + g['ROTV'] * age, a, lum], 0).astype(np.float32)
    scriptOp.copyNumpyArray(np.ascontiguousarray(out))
    return
