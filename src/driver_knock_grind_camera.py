import math
# p2_drv:每帧做三件事 —— ① 听敲击(从原来的 script2 里搬过来的那几行,规则一点没变)② 推进研磨 ③ 切镜头
# ---- 可调的数 ----
STROKE = 0.75      # 研磨:磨一下用几秒
VIEW_SEC = 0.8     # 切镜头:用几秒从一个画面化到另一个画面
PESTLE_R = 0.29    # 杵头(粗的那头朝下)的半径,按臼的尺寸算
TILT = 9.0         # 研磨时杵歪多少度(粗头朝下以后不能歪太多,否则杵头的边会扎进臼底)
REST_XZ = (-0.55, 0.0); REST_TILT = 45.0      # 不磨的时候:杵头放在臼里靠左的位置,杵身往左斜靠在臼沿上(细头朝上当手柄),不挡臼中间的料
REST_WAIT = 1.2    # 停手多少秒以后,杵才放回去斜靠着(连着磨的时候杵不来回跑)
PREWARM = 40       # 开场先让臼的镜头在后台画这么多帧(把贴图、模型、着色器先装进显卡),之后第一次切镜头就不会卡一下;0 = 不预热
REVPP = 0.8; K16 = 16; R = 0.40; AX = 1.45; AZ = 0.80      # 杵头怎么走(要和生成研磨数据时用的一样,不要改)
POS = (-1.3, -1.0695, 3.0); SC = 0.32                                  # 臼摆在哪、多大(由部署脚本填进来;要改请改部署脚本最上面的数再跑一次)
GS = {'g': 0.5, 'phi': 0.0, 'act': 0.0, 'press': 0.0}       # 研磨此刻的四个数:进度、杵转到哪、是不是正在磨、压得多实(grind_pose 读这个)
S = {'n': 0, 't0': -1.0, 'view': 0.0, 'view_to': 0, 'press_ev': [], 'last_k': -1, 'kg': 0.0, 'kv': 0.0, 'warm': 0}
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def knock(now):
    """敲了一下(和原来 script2 里的规则完全一样):先中间那块、再左、再右,每块 3 下;三块都碎完再敲 = 骨片复原;每满 3 下碎一块砖"""
    m2 = op('script2_callbacks').module; state = m2.state
    left = [b for b in m2.ORDER if len(state['hits'].get(b, [])) < 3]
    if left: state['hits'].setdefault(left[0], []).append(now)
    else: state['hits'] = {m2.ORDER[0]: [now]}
    state['total'] = state.get('total', 0) + 1
    if state['total'] > 104 * 3: state['total'] = 1
    run("op('/project1/zhuan_n').par.value0 = %d" % (state['total'] // 3), delayFrames=1)
def grind_hit(now):
    """磨一下。★ 以后改成读板子:板子认出"磨了一下"的时候调用这个函数(现在是按键盘 G 键时调用,见下面标 ★ 的那一行)"""
    K = op('grind_pose').par.callbacks.eval().module.N_STROKES
    if S['n'] >= K: S['n'] = 0; S['t0'] = -1.0; S['press_ev'] = []; S['last_k'] = -1; return      # 已经磨完:再来一下 = 回到起点重新磨
    if S['t0'] < 0: S['t0'] = now
    S['view_to'] = 1                                         # 一开始磨就切到臼的镜头
GRIND_HI = 1000     # 研磨:板子麦克风的音量超过这个数 = 磨了一下(12-07 实测:安静 30-60,说话 100-600,磨一下 1300-4300)
GRIND_LO = 300      # 音量降回这个数以下,才能算下一下
GRIND_KNOCK_GAP = 0.45   # 这一声的前后这么多秒里板子发过"敲击",就当它是敲桌子,不算研磨
GRIND_WAIT = 0.2    # 听到一声以后等这么多秒再认(敲击消息有时比音量晚到一点)
GRIND_STAGE = True  # True = 墙塌了以后(或者已经切到臼的镜头)才听研磨;False = 随时都听
def board_knock_time():
    # 板子发来一条敲击消息时调用:记下时间,研磨用它来分清"敲"和"磨"
    S['kt'] = absTime.seconds
def board_mic(v):
    # 板子每发来一次麦克风音量就调用一次
    if v < GRIND_LO: S['garm'] = True
    elif v > GRIND_HI and S.get('garm', True):
        S['garm'] = False; S['gpend'] = absTime.seconds
def reset_all():
    """R 键:全部回到开场 —— 砖墙复原、骨片复原、研磨回到起点、镜头回主画面"""
    m2 = op('script2_callbacks').module
    m2.state['hits'] = {}; m2.state['total'] = 0
    op('zhuan_n').par.value0 = 0
    S['n'] = 0; S['t0'] = -1.0; S['press_ev'] = []; S['last_k'] = -1; S['view_to'] = 0
def onFrameStart(frame):
    now = absTime.seconds
    # ---- ① 听敲击 ----
    m2 = op('script2_callbacks').module; state = m2.state; amt = op('vol')[0].eval()
    if m2.KNOCK_SOURCE in ('mic', 'both') and amt > m2.THRESH and state['last'] <= m2.THRESH: m2.hit(now)      # mic knock: only when KNOCK_SOURCE allows it; same rule as the board (script2_callbacks.hit)
    state['last'] = amt
    # ---- 键盘:G = 磨一下;V = 在"主画面 / 臼的镜头"之间切;R = 一键恢复开场 ----
    kc = op('grind_key'); kg = float(kc['kg']) if kc is not None and kc.numChans and kc['kg'] is not None else 0.0; kv = float(kc['kv']) if kc is not None and kc.numChans and kc['kv'] is not None else 0.0
    if kg > 0.5 and S['kg'] <= 0.5: grind_hit(now)           # ★ 以后读板子:把这一行的条件换成"板子认出磨了一下"
    if kv > 0.5 and S['kv'] <= 0.5: S['view_to'] = 1 - S['view_to']
    kr = float(kc['kr']) if kc is not None and kc.numChans and kc['kr'] is not None else 0.0
    if kr > 0.5 and S.get('kr', 0.0) <= 0.5: reset_all()      # R = 一键恢复开场
    S['kg'] = kg; S['kv'] = kv; S['kr'] = kr
    gp = S.get('gpend', -1.0)
    if gp >= 0 and now - gp >= GRIND_WAIT:                   # 板子听到一声:不是敲桌子,而且到了研磨阶段,才算磨一下
        S['gpend'] = -1.0
        try: cat = op('zhuanqiang/traj_callbacks').module.CAT
        except Exception: cat = 0
        stage_ok = (not GRIND_STAGE) or S['view_to'] == 1 or m2.state.get('total', 0) // 3 >= cat
        if abs(S.get('kt', -9.0) - gp) > GRIND_KNOCK_GAP and stage_ok: grind_hit(now)
    # ---- ② 研磨 ----
    M = op('grind_pose').par.callbacks.eval().module; G0 = M.G_START; K = M.N_STROKES; u = 0.0; act = GS['act']; press = 0.0
    if S['t0'] >= 0:
        u = (now - S['t0']) / STROKE
        if u >= 1.0: S['n'] += 1; S['t0'] = -1.0; u = 0.0; S['tend'] = now
    k = S['n']; x = min(k + u, float(K))
    if S['t0'] >= 0:
        act += (1.0 - act) * min(1.0, absTime.stepSeconds * 10.0); press = sm((u - 0.10) / 0.14) * (1 - sm((u - 0.90) / 0.10)); x = k + sm((u - 0.12) / 0.84)      # 一下里几乎全程都压着碾,进度匀着走
        xphi = k + u
    else:
        if now - S.get('tend', -99.0) > REST_WAIT: act += (0.0 - act) * min(1.0, absTime.stepSeconds * 3.0)
        xphi = float(k)
    g = G0 + (1 - G0) * min(x, float(K)) / K; phi = 2 * math.pi * REVPP * K16 * (G0 + (1 - G0) * xphi / K)
    px = AX * R * math.cos(phi); pz = AZ * R * math.sin(phi); fl = M.floor_at(px, pz)
    if S['t0'] >= 0 and u >= 0.30 and S['last_k'] != k:      # 压实的那一刻:记下位置,给细尘用
        S['last_k'] = k; S['press_ev'].append((now, px, fl + 0.12, pz))
    GS['g'] = g; GS['phi'] = phi; GS['act'] = act; GS['press'] = press
    ch = op('grind_chu')
    if ch is not None:
        top = max(0.30 - 0.20 * g, M.heap_at(R, phi, g) + 0.03)
        hop = 0.10 * math.sin(math.pi * min(u / 0.14, 1.0)) if S['t0'] >= 0 else 0.0
        ay = fl + top + hop * (1 - press) - 0.035 * press + PESTLE_R * math.sin(math.radians(TILT))      # 磨的时候:杵头压在料上(歪着的那一边不扎进臼底)
        rx_, rz_ = REST_XZ; rth = math.atan2(rz_ / AZ, rx_ / AX); rrc = math.hypot(rx_ / AX, rz_ / AZ)
        ry_ = M.floor_at(rx_, rz_) + max(0.30 - 0.20 * g, M.heap_at(rrc, rth, g) + 0.03) + PESTLE_R * math.sin(math.radians(REST_TILT))      # 不磨的时候:斜靠在臼里
        a_ = sm(act)
        ch.par.tx = POS[0] + SC * (rx_ + (px - rx_) * a_); ch.par.tz = POS[2] + SC * (rz_ + (pz - rz_) * a_); ch.par.ty = POS[1] + SC * (ry_ + (ay - ry_) * a_)
        ch.par.rz = REST_TILT * (1 - a_) - TILT * math.cos(phi) * a_; ch.par.rx = TILT * math.sin(phi) * a_
    # ---- ③ 切镜头 ----
    S['view'] += (S['view_to'] - S['view']) * min(1.0, absTime.stepSeconds / max(VIEW_SEC, 0.05) * 3.0)
    if abs(S['view_to'] - S['view']) < 0.0005: S['view'] = float(S['view_to'])      # snap to the target: otherwise the value shrinks forever into a number so tiny that the Cross TOP reads it wrongly and shows the (switched-off) mortar camera = empty picture
    q = op('qiehuan')
    warming = S['warm'] < PREWARM
    if q is not None: q.par.cross = max(S['view'], 0.002) if warming else S['view']      # 预热的那几帧让臼的镜头以 0.2% 的比例混进画面(肉眼看不出),它就会被真的画出来
    rw = op('render_wan')
    if rw is not None:
        off = S['view'] < 0.002 and S['view_to'] == 0 and not warming      # 完全在主画面时,臼的镜头不用画(省帧率);一要切过去就打开
        if rw.bypass != off: rw.bypass = off
        if warming: S['warm'] += 1                               # 预热:开场这几帧臼的镜头开着(不在这里强行让它重画——那样会报"循环依赖"的警告)
    return
