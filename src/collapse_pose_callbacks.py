import numpy as np
# 整面塌(显卡版):每一帧只把"每片碎块此刻的位置、角度、大小"交出去(3941 行、8 个数),点的位置由显卡自己算
def W(): return op('traj_callbacks').module
G = {}
FORCE_FC = None    # 只给测试用:填一个帧号就定格在那一帧,平时保持 None
def onCook(scriptOp):
    w = W()
    now = scriptOp.inputs[0][0].eval(); ct0 = w.STATE['ct0']
    fc = int(np.clip((now - ct0) * 60.0, 0, w.NFC - 1)) if ct0 >= 0 else 0
    if FORCE_FC is not None: fc = int(FORCE_FC)
    if G.get('fc') != fc or G.get('tc') != id(w.TC) or 'out' not in G:
        a = w.TC[:, fc]                                   # 每片:x y z rx ry rz 大小
        o = np.zeros((8, a.shape[0]), dtype=np.float32)
        o[0:3] = a[:, 0:3].T; o[3] = a[:, 6]; o[4:7] = a[:, 3:6].T
        G['out'] = o; G['fc'] = fc; G['tc'] = id(w.TC)
    scriptOp.copyNumpyArray(G['out'])
    return
