import numpy as np
# 骨片敲碎 v2(不规则 + 带渣):每一帧算出每个碎块、每粒细渣、每个粉点此刻的位置、转角、大小(交给显卡去摆)。
# 敲了几下、什么时候敲的,读的还是原来那套的记录(script2_callbacks 里的 state['hits']);由 p2_drv 负责听敲击、往里记。
DATA = 'D:/MSc/Project2/P2_assets_grind_bone_2026-11-28/bone_data_v2.npz'
T_CRACK = 0.10     # 第 1、2 下:裂缝用多少秒张开
JOLT = 0.02        # 第 1、2 下:敲的瞬间整块弹起多高
G = {}
def sm(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def load():
    d = np.load(DATA)
    for k in d.files: G[k] = d[k]
    G['NP'] = len(G['bone']); G['GAP'] = float(G['gap'])
    G['I'] = [[np.nonzero((G['bone'] == b) & (G['kind'] == k))[0] for k in range(3)] for b in range(3)]      # 每块骨片的:碎块 / 细渣 / 粉点
def pose(hits, now):
    if 'bone' not in G: load()
    out = np.zeros((8, G['NP']), dtype=np.float32)
    for b in range(3):
        h = hits.get(b, []); n = len(h); ox = (b - 1) * G['GAP']
        # ---- 碎块 ----
        I = G['I'][b][0]; C = G['C'][I]; p1 = G['p1'][I]; p2 = G['p2'][I]; p3 = G['p3'][I]; yaw = np.zeros(len(I))
        if n == 0: p = C.copy()
        elif n == 1:
            e = float(sm((now - h[0]) / T_CRACK)); p = C + (p1 - C) * e                       # 第 1 下:布满裂纹,整片还在原位
        elif n == 2:
            e = float(sm((now - h[1]) / T_CRACK)); p = p1 + (p2 - p1) * e; yaw = G['yaw2'][I] * e      # 第 2 下:裂缝变宽,大块松动、略微错位
        else:
            f = G['fly'][I]; e = np.clip((now - h[2] - f[:, 2]) / f[:, 0], 0, 1); e = 1 - (1 - e) ** 3      # 第 3 下:每块各自飞出去,落在桌面上平躺
            p = p2 + (p3 - p2) * e[:, None]; p[:, 2] += f[:, 1] * np.sin(np.pi * e); yaw = G['yaw2'][I] + (G['yaw3'][I] - G['yaw2'][I]) * e
        if 0 < n < 3: p[:, 2] += JOLT * max(0.0, 1 - (now - h[-1]) * 6)
        out[0, I] = p[:, 0] + ox; out[1, I] = p[:, 1]; out[2, I] = p[:, 2]; out[3, I] = 1.0; out[6, I] = yaw
        # ---- 细渣:第 1、2 下从裂缝里蹦出一点点,落在裂缝旁边;第 3 下大批飞出去,撒在碎块之间和周围 ----
        I = G['I'][b][1]
        if n > 0 and len(I):
            rel = G['rel'][I]; on = G['on'][I]; p3 = G['p3'][I]; f = G['fly'][I]; vis = rel <= n; p = on.copy(); s = np.zeros(len(I))
            for k in (1, 2):
                m = (rel == k) & vis
                if m.any():
                    e = float(sm((now - h[k - 1]) / 0.18)); p[m, 2] = on[m, 2] + 0.03 * np.sin(np.pi * e) * (1 if n < 3 else 0); s[m] = e
            if n >= 3:
                e = np.clip((now - h[2] - f[:, 2]) / f[:, 0], 0, 1); e = 1 - (1 - e) ** 2.5
                p = on + (p3 - on) * e[:, None]; p[:, 2] += f[:, 1] * np.sin(np.pi * e); s = np.where(rel == 3, np.minimum(1.0, (now - h[2]) / 0.05), 1.0)
            out[0, I] = p[:, 0] + ox; out[1, I] = p[:, 1]; out[2, I] = p[:, 2]; out[3, I] = s * vis; out[6, I] = G['yaw3'][I]
        # ---- 粉点:第 3 下之后陆续落在桌面上(贴着桌面的浅色小点) ----
        I = G['I'][b][2]
        if n >= 3 and len(I):
            f = G['fly'][I]; p3 = G['p3'][I]
            out[0, I] = p3[:, 0] + ox; out[1, I] = p3[:, 1]; out[2, I] = p3[:, 2]; out[3, I] = sm((now - h[2] - f[:, 2]) / f[:, 0])
    return out
def onCook(scriptOp):
    hits = op('script2_callbacks').module.state.get('hits', {})
    scriptOp.copyNumpyArray(pose(hits, absTime.seconds))
    return
