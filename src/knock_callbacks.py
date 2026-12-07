import random, math

THRESH = 2.5        # 声音超过这个数才算"敲了一下"(太敏感就加大,敲了没反应就减小)
FLOOR = -1.04     # 骨片碎块落到这个高度就停住(画面最下沿附近)
GAP = 2.6         # 三块骨片之间的间距
BONE_Y = 0.0     # 骨片摆多高
BONE_Z = 0.0      # 骨片离墙多远(越大越靠近镜头)
ORDER = (1, 0, 2) # 先敲中间那块,再左,再右
OPEN = 0.05       # 每敲一下,裂缝张开多少
state = {'last': 0, 'hits': {}}

# 每个碎块:(属于第几块骨片, 第一个点的编号, 一共几个点, 碎块中心 x, y, z)  —— 这张表是从 Blender 切好的模型里读出来的
PIECES = [
	(0, 0, 52, 0.134, -0.157, 0.002),
	(0, 52, 60, -0.130, 0.465, -0.004),
	(0, 112, 34, -0.212, -0.257, 0.030),
	(0, 146, 59, 0.221, 0.242, -0.002),
	(0, 205, 38, -0.345, 0.443, 0.006),
	(0, 243, 67, -0.043, -0.530, 0.004),
	(0, 310, 51, 0.091, -0.366, -0.003),
	(0, 361, 14, 0.252, 0.035, -0.039),
	(0, 375, 68, -0.156, -0.010, -0.004),
	(0, 443, 36, 0.182, -0.716, 0.000),
	(1, 479, 52, -0.644, -0.472, 0.023),
	(1, 531, 84, -0.031, -0.316, 0.026),
	(1, 615, 135, 0.297, 0.301, 0.019),
	(1, 750, 14, -0.470, -0.481, 0.042),
	(1, 764, 50, -0.724, -0.065, 0.021),
	(1, 814, 83, -0.338, -0.252, 0.023),
	(1, 897, 51, 0.561, -0.339, 0.024),
	(1, 948, 68, 0.366, -0.375, 0.007),
	(1, 1016, 84, -0.302, 0.414, 0.022),
	(1, 1100, 79, 0.592, -0.027, 0.015),
	(1, 1179, 121, 0.255, 0.093, 0.021),
	(1, 1300, 30, -0.227, -0.556, 0.030),
	(2, 1330, 39, -0.207, 0.327, -0.000),
	(2, 1369, 65, -0.217, 0.048, -0.002),
	(2, 1434, 21, -0.277, 0.300, -0.024),
	(2, 1455, 78, -0.073, -0.446, -0.000),
	(2, 1533, 48, 0.160, 0.352, -0.001),
	(2, 1581, 22, -0.395, -0.391, -0.003),
	(2, 1603, 42, 0.309, -0.070, -0.001),
	(2, 1645, 24, -0.371, -0.525, 0.001),
	(2, 1669, 36, 0.272, -0.443, -0.003),
	(2, 1705, 41, -0.064, 0.345, -0.001)
]
# ---- 开头算一次:每个碎块在"第 1 下""第 2 下"时跟谁抱成一团 ----
TWO_PI = math.pi * 2
FLY = []
GROUP = [[0, 0] for _ in PIECES]      # 每个碎块在第 1 下、第 2 下属于哪一团
GC = {}                               # 每一团的中心
GROT = {}                             # 每一团歪多少角度
for i, pc in enumerate(PIECES):
	r = random.Random(i)
	d = math.hypot(pc[3], pc[4]) or 1.0
	sp = r.uniform(1.2, 2.6)
	FLY.append((pc[3] / d * sp, pc[4] / d * sp + r.uniform(0.6, 1.6), r.uniform(0.2, 1.2), r.uniform(-7, 7)))
for b in range(3):
	rb = random.Random(100 + b)
	a0 = rb.uniform(0, TWO_PI)
	ids = [i for i, pc in enumerate(PIECES) if pc[0] == b]
	for lvl, parts in ((0, 2), (1, 5)):           # 第 1 下裂成 2 大块(小碎),第 2 下裂成 5 块(中碎)
		for i in ids:
			ang = (math.atan2(PIECES[i][4], PIECES[i][3]) - a0) % TWO_PI
			GROUP[i][lvl] = int(ang / (TWO_PI / parts))
		for g in range(parts):
			m = [i for i in ids if GROUP[i][lvl] == g]
			if m:
				GC[(b, lvl, g)] = (sum(PIECES[i][3] for i in m) / len(m), sum(PIECES[i][4] for i in m) / len(m))
				GROT[(b, lvl, g)] = rb.uniform(-0.05, 0.05)

KNOCK_SOURCE = 'board'   # 谁能触发"敲一下":'mic' = 只听电脑麦克风;'board' = 只听板子(OSC 的 /knock);'both' = 两个都算
BOARD_MIN = 0.1         # 板子敲击的力度低于这个数就不算(板子固件里已经有门槛,这里一般不用动)
BOARD_GAP = 0.4         # two board knocks closer than this many seconds count as one (one flick can bounce twice)

SOUND_ON = True        # 声音总开关:False = 全部不响
SND_BRICK_DELAY = 0.25 # 骨片碎掉以后,隔几秒砖的声音才响
SND_WALL_DELAY = 0.15  # 骨片碎掉以后,隔几秒整面墙倒塌的声音才响
SND_LEN = {1: 0.5, 2: 1.0, 3: 1.5, 4: 2.2, 5: 7.2}   # 每个声音放多久以后把它关掉(秒)
def snd_off(i):
	# 这个声音放完了就把它关掉(中途又被触发了一次的话,先不关)
	if absTime.seconds - state.get('snd_%d' % i, 0) >= SND_LEN[i] - 0.05: op('/project1/audiofilein%d' % i).par.play = 0

def snd(i, delay=0.0):
	# 放第 i 个声音:1 骨片裂开 2 骨片碎掉 3 一块砖碎裂掉落 4 墙塌之前的轰隆声 5 整面墙倒塌(对应 audiofilein1..5)
	if not SOUND_ON: return
	fps = project.cookRate
	run("a = op('/project1/audiofilein%d'); a.par.play = 1; a.par.cuepulse.pulse()" % i, delayFrames=max(1, int(delay * fps)))
	state['snd_%d' % i] = absTime.seconds + delay
	run("op('/project1/script2_callbacks').module.snd_off(%d)" % i, delayFrames=int((delay + SND_LEN[i]) * fps) + 2)

def hit(now):
	# 敲了一下:骨片记一下,每 3 下碎一块砖。麦克风和板子都走这里
	left = [b for b in ORDER if len(state['hits'].get(b, [])) < 3]
	if left:
		state['hits'].setdefault(left[0], []).append(now)    # 这块骨片又挨了一下,记下时间
	else:
		state['hits'] = {}        # all three are broken: this knock only puts them back, it does not count as a hit
		return
	state['total'] = state.get('total', 0) + 1          # 一共敲了几下(骨片和砖共用这一个数)
	if state['total'] > 104 * 3:
		state['total'] = 1                               # 104 块砖全碎完了,再敲 = 墙复原,从头来
	run("op('/project1/zhuan_n').par.value0 = %d" % (state['total'] // 3), delayFrames=1)   # 每 3 下(= 一片骨片碎完)碎一块砖
	# ---- 声音 ----
	n = len(state['hits'].get(left[0], [])); nb = state['total'] // 3
	try: cat = op('/project1/zhuanqiang/traj_callbacks').module.CAT
	except Exception: cat = 10 ** 9
	if n < 3: snd(1)                                  # 第 1、2 下:骨片裂开
	else:
		snd(2)                                         # 第 3 下:骨片碎掉
		if nb == cat: snd(5, SND_WALL_DELAY)           # 碎到这一块时整面墙塌
		elif nb < cat: snd(3, SND_BRICK_DELAY)         # 平时:一块砖碎裂掉落
	if state['total'] == cat * 3 - 1: snd(4)          # 墙塌之前的最后一下:先来一阵轰隆声

def board_knock(strength=1.0):
	# 板子发来一条 /knock 时,OSC 那个框会调用这里
	if KNOCK_SOURCE in ('board', 'both') and strength >= BOARD_MIN and absTime.seconds - state.get('bk', -9) >= BOARD_GAP:
		state['bk'] = absTime.seconds
		hit(absTime.seconds)

def onCook(scriptOp: scriptSOP):
	scriptOp.copy(scriptOp.inputs[0])
	amt = op('vol')[0].eval()
	now = absTime.seconds
	if KNOCK_SOURCE in ('mic', 'both') and amt > THRESH and state['last'] <= THRESH:
		hit(now)
	state['last'] = amt
	pts = scriptOp.points
	for i, pc in enumerate(PIECES):
		b, v0, nv, cx, cy, cz = pc
		hits = state['hits'].get(b, [])
		n = len(hits)
		ox = (b - 1) * GAP
		oy = BONE_Y
		oz = BONE_Z
		if n == 0:
			# 完好:整块搬到位置上就行
			for k in range(v0, v0 + nv):
				p = pts[k]
				p.x += ox
				p.y += oy
				p.z += oz
			continue
		ca = 1.0
		sa = 0.0
		gx = gy = 0.0
		cr = 1.0
		sr = 0.0
		if n < 3:
			# 小碎 / 中碎:碎块抱成几团,每团顺着自己的方向挪开一点、歪一点,挨敲的瞬间弹一下
			key = (b, n - 1, GROUP[i][n - 1])
			gx, gy = GC[key]
			d = math.hypot(gx, gy) or 1.0
			jolt = max(0.0, 1 - (now - hits[-1]) * 6)
			k2 = OPEN * n + 0.04 * jolt
			ox += gx / d * k2
			oy += gy / d * k2
			oz += 0.06 * jolt
			cr = math.cos(GROT[key] * n)
			sr = math.sin(GROT[key] * n)
		else:
			# 大碎:每一片各飞各的,落地
			vx, vy, vz, spin = FLY[i]
			e = min(1.0, (now - hits[2]) / 0.5)
			e = 1 - (1 - e) ** 3                 # 半秒内散开,越来越慢,然后停在桌面上(不再往下掉)
			ox += vx * 0.16 * e
			oy += (vy - 1.1) * 0.16 * e
			oz += 0.10 * math.sin(math.pi * e)  # 轻轻弹起一下又落回桌面
			a = spin * 0.06 * e
			ca = math.cos(a)
			sa = math.sin(a)
		for k in range(v0, v0 + nv):
			p = pts[k]
			dx = p.x - cx
			dy = p.y - cy
			dz = p.z - cz
			x1 = dx * ca - dy * sa
			y1 = dx * sa + dy * ca
			y2 = y1                         # 只在平面里转,正面一直朝着镜头,不会变黑
			z2 = dz
			X = cx + x1 - gx
			Y = cy + y2 - gy
			p.x = gx + X * cr - Y * sr + ox
			p.y = gy + X * sr + Y * cr + oy
			p.z = cz + z2 + oz
	return
