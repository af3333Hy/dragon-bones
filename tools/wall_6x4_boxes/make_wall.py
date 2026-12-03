# Blender 后台脚本:韩毅手建的 5 块刻字砖 -> 每块切成 5 档大小的碎块 -> 排成大小不一的墙 -> 导出 OBJ + 崩塌运动数据
# 用法: blender -b -P make_wall.py      坐标按 TD:x 右,y 上,z 朝镜头;砖的刻字面朝 +z
import bpy, bmesh, math, random, json, os
import numpy as np
from mathutils import Vector, Quaternion

OUT = os.path.dirname(os.path.abspath(__file__))
FPS = 60; G = -9.8; DT = 1.0 / FPS; CRACK = 15; NF = 260
CELL = 0.5; COLS = 18; ROWS = 12; BOX = 3      # 6 列 x 4 层纸盒,每个盒子正面 3x3 小格;任何砖都不跨盒子的缝
NEW_GLYPHS = '上下中卜口土大天女子山帝年弓心日月木止死水火牛王生田疾目矢祭禾羊耳虎貞車門雨馬魚鳥鳳鹿龍不之于云井亡京以兄光兒其冬北南占吉告夫宗室宮射巫戶明星春曰有東母無父眉示祖祝福秋立米絲舌舟行衣西見足身邑面風食首高麥黍齒'
DEPTH = 0.17             # 字刻多深(砖边长算 1)。他手刻的大约 0.04,小砖上看不出凹,统一加深      # 脚本照他的刻法新刻的字(真实甲骨文字形,Wikimedia Commons)
ROTATE = False           # 砖可以转 90/180/270 度(同一个字看起来像不同的字);不想要就改 False

def sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

# ---------------- 0. 读他的模型 ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, 'in.fbx'))
objs = [o for o in bpy.data.objects if o.type == 'MESH']
mx = max(max(o.dimensions) for o in objs)
bricks_o = sorted([o for o in objs if max(o.dimensions) < mx / 3], key=lambda o: sum((o.matrix_world @ Vector(c)).x for c in o.bound_box))
table_o = [o for o in objs if o not in bricks_o]
def to_td(v): return Vector((v.x, v.z, -v.y))
def load_bm(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    for v in bm.verts: v.co = to_td(o.matrix_world @ v.co)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm
BASE = []
for o in bricks_o:
    bm = load_bm(o)
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    c = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)); s = 1.0 / max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    for v in bm.verts: v.co = (v.co - c) * s
    if bm.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    fz = {}
    for f in bm.faces:
        if f.normal.z > 0.95: k = round(f.calc_center_median().z, 2); fz[k] = fz.get(k, 0) + f.calc_area()
    frontz = max(fz, key=fz.get) if fz else 0.5
    ngroove = 0
    for v in bm.verts:                                    # 他刻的槽底往下压到统一深度(只动槽底的点,字的轮廓不变)
        if 0.2 < v.co.z < frontz - 0.012 and abs(v.co.x) < 0.46 and abs(v.co.y) < 0.46: v.co.z = frontz - DEPTH; ngroove += 1
    bm.normal_update()
    top = max(fz) if fz else 0.5
    if ngroove == 0 and top > frontz + 0.015 and fz[top] < 0.3:            # 这块的字是凸出来的(他把"文"做成了浮雕):把底面往下压,让字凸得更高
        for v in bm.verts:
            if 0.3 < v.co.z < top - 0.012: v.co.z = top - DEPTH
        bm.normal_update(); print('RAISED glyph brick', o.name)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    print('BRICK', o.name, 'faces', len(bm.faces), 'non-manifold edges', nm, 'vol %.3f' % bm.calc_volume())
    BASE.append(bm)

# ---------------- 0b. 脚本新刻的砖:空白方块(带小缺口)+ 把字刻进正面,深度照他那 5 块 ----------------
deps = []
for bm in BASE:
    zs = [v.co.z for f in bm.faces for v in f.verts if 0.2 < f.calc_center_median().z < 0.488 and abs(f.calc_center_median().x) < 0.45 and abs(f.calc_center_median().y) < 0.45]
    if zs: deps.append(0.5 - min(zs))
print('HIS CARVE DEPTHS', [round(d, 3) for d in deps], 'use', round(DEPTH, 3))
GL = json.load(open(os.path.join(OUT, 'glyphs.json'), encoding='utf-8'))
RAISE = 0.13            # 小砖上凸出来的字有多高
def carve(ch, seed, raised=False):
    rr = random.Random(seed)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    if raised:
        for v in bm.verts:
            if v.co.z > 0: v.co.z = 0.5 - RAISE              # 砖面整体退后,给凸字让出高度
    for k in range(rr.randint(1, 3)):                    # 小缺口:随机削掉一两个角
        cx, cy, cz = rr.choice((-1, 1)), rr.choice((-1, 1)), rr.choice((-1, 1))
        nrm = Vector((cx * rr.uniform(0.5, 1.5), cy * rr.uniform(0.5, 1.5), cz * rr.uniform(0.5, 1.5))).normalized()
        co = Vector((cx, cy, cz)) * 0.5 - nrm * rr.uniform(0.05, 0.14)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=nrm, clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    me = bpy.data.meshes.new('cube'); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new('cube', me); bpy.context.scene.collection.objects.link(ob)
    cu = bpy.data.curves.new('g', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = (RAISE / 2 + 0.02) if raised else DEPTH
    size = rr.uniform(0.66, 0.76); ox, oy = rr.uniform(-0.04, 0.04), rr.uniform(-0.04, 0.04)
    for poly in GL[ch]:
        sp = cu.splines.new('POLY'); sp.points.add(len(poly['pts']) - 1); sp.use_cyclic_u = True
        for p, (x, y) in zip(sp.points, poly['pts']): p.co = (x * size + ox, y * size + oy, 0, 1)
    go = bpy.data.objects.new('g', cu); bpy.context.scene.collection.objects.link(go); gz = (0.5 - RAISE / 2 - 0.02) if raised else 0.5; go.location = (0, 0, gz)
    dg = bpy.context.evaluated_depsgraph_get(); gm = bpy.data.meshes.new_from_object(go.evaluated_get(dg)); gobj = bpy.data.objects.new('gm', gm); bpy.context.scene.collection.objects.link(gobj); gobj.location = (0, 0, gz)
    md = ob.modifiers.new('b', 'BOOLEAN'); md.operation = 'UNION' if raised else 'DIFFERENCE'; md.object = gobj; md.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); res = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    out = bmesh.new(); out.from_mesh(res); bmesh.ops.remove_doubles(out, verts=out.verts[:], dist=1e-5); bmesh.ops.recalc_face_normals(out, faces=out.faces[:])
    for o in (ob, go, gobj): bpy.data.objects.remove(o)
    return out
NTYPE = len(BASE) + len(NEW_GLYPHS)
rnd = random.Random(2026)
occ = {}; blocks = []
for size, tries in ((3, 8), (2, 16)):                    # 3 格的大砖 = 占满一个盒子;2 格的砖放在一个盒子里面;剩下用 1 格的填
    for _ in range(tries * 12):
        if sum(1 for b in blocks if b[2] == size) >= tries: break
        bc = rnd.randrange(0, COLS // BOX); br = rnd.randrange(0, ROWS // BOX)       # 先挑一个盒子
        c = bc * BOX + rnd.randrange(0, BOX - size + 1); r = br * BOX + rnd.randrange(0, BOX - size + 1)   # 再在盒子里面挑位置
        if size == 2 and any(b[2] == 2 and b[0] // BOX == bc and b[1] // BOX == br for b in blocks): continue   # 一个盒子里最多一块 2 格的
        if any((c + i, r + j) in occ for i in range(size) for j in range(size)): continue
        for i in range(size):
            for j in range(size): occ[(c + i, r + j)] = len(blocks)
        blocks.append((c, r, size))
for r in range(ROWS):
    for c in range(COLS):
        if (c, r) not in occ: occ[(c, r)] = len(blocks); blocks.append((c, r, 1))
bricks = []; DECK = []
for bi, (c, r, n) in enumerate(blocks):
    s = n * CELL                                         # 砖和砖贴紧,不留缝
    near = {occ.get((c + i, r + j)) for i in range(-1, n + 1) for j in range(-1, n + 1)} - {bi, None}
    used = {(bricks[k]['type'], bricks[k]['rot']) for k in near if k < len(bricks)}
    if not DECK: DECK.extend(rnd.sample(range(NTYPE), NTYPE))      # 一副牌发完再洗:49 种字每种都会出现,轮着用
    nt = {bricks[k]['type'] for k in near if k < len(bricks)}
    his_left = [d for d in DECK if d < 5]
    if n > 1 and his_left: pick = his_left[0]              # 他手刻的 5 块优先放在大砖上(小砖上细笔画看不清)
    else: pick = next((d for d in DECK if d not in nt and (d >= 5 or n > 1)), next(d for d in DECK if d >= 5 or n > 1))
    DECK.remove(pick); ty = pick; rot = 0
    bricks.append({"x": (c + n / 2 - COLS / 2) * CELL, "y": (r + n / 2) * CELL, "s": s, "n": n, "type": ty, "rot": rot,
                   "z": -s / 2 + (rnd.choice((0.0, 0.1, 0.18, 0.28)) if n == 1 else rnd.choice((-0.2, -0.1, 0.0, 0.08))) + rnd.uniform(-0.03, 0.03), "tilt": (0, 0, 0), "tint": rnd.random(), "lum": rnd.uniform(0.8, 1.12)})   # 只做前后高低错落,不歪
NAMES = ['his%d' % i for i in range(len(BASE))]
NHIS = len(BASE)
for i, ch in enumerate(NEW_GLYPHS):
    use = [b for b in bricks if b['type'] == NHIS + i]
    if not use: BASE.append(None); NAMES.append(ch); continue          # 这个字这面墙没用到,不用刻
    bm = carve(ch, 900 + i, raised=(use[0]['n'] == 1))                 # 小砖:字凸出来(学他那块"文");大砖:字深深凹进去
    print('CARVED', ch, 'faces', len(bm.faces), 'non-manifold', sum(1 for e in bm.edges if not e.is_manifold), 'vol %.3f' % bm.calc_volume())
    BASE.append(bm); NAMES.append(ch)
NTYPE = len(BASE)

def cut(base, seeds):
    out = []
    for i, pi in enumerate(seeds):
        bm = base.copy(); ok = True
        for j, pj in enumerate(seeds):
            if i == j: continue
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(pi + pj) / 2, plane_no=(pj - pi).normalized(), clear_outer=True)
            if not bm.verts: ok = False; break
            before = set(bm.faces); bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
            for f in bm.faces:
                if f not in before: f.material_index = 1
        if not ok or len(bm.faces) < 4: bm.free(); continue
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        vol = abs(bm.calc_volume())
        if vol < 3e-6: bm.free(); continue
        c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        out.append((bm, c, vol))
    return out

def make_seeds(t):
    """5 档:离敲击点越近越碎。"""
    rr = random.Random(500 + t); h = 0.5
    def inside(p): return Vector((max(-h + 0.03, min(h - 0.03, p.x)), max(-h + 0.03, min(h - 0.03, p.y)), max(-h + 0.03, min(h - 0.03, p.z))))
    imp = Vector((rr.uniform(-0.2, 0.2), rr.uniform(-0.2, 0.2), h)); cen = Vector((imp.x, imp.y, h - 0.1))
    def rdir():
        while True:
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1)))
            if 0.1 < d.length < 1: return d.normalized()
    seeds = []
    for n, r0, r1 in ((9, 0.01, 0.09), (7, 0.11, 0.2), (5, 0.24, 0.36), (4, 0.42, 0.6), (2, 0.7, 0.95)):   # 渣 / 小 / 中 / 大 / 特大
        for k in range(n):
            d = rdir()
            if r0 > 0.1: d.z = -abs(d.z) * 0.9 + 0.15
            seeds.append(inside(cen + d.normalized() * rr.uniform(r0, r1)))
    return imp, seeds

def write_obj(bm, c, path):
    bm.normal_update(); bm.verts.index_update()
    L = ["# piece"]
    for v in bm.verts: L.append("v %.5f %.5f %.5f" % (v.co.x - c.x, v.co.y - c.y, v.co.z - c.z))
    vt = []; vn = []; fl = []
    for f in bm.faces:
        n = f.normal; a = max(range(3), key=lambda i: abs(n[i])); idx = []; fc = f.calc_center_median()
        front = (a == 2 and n.z > 0) or (fc.z > 0.2 and abs(fc.x) < 0.46 and abs(fc.y) < 0.46 and f.material_index != 1)
        for l in f.loops:
            p = l.vert.co
            if front or a == 2: u, w = p.x + 0.5, p.y + 0.5
            elif a == 0: u, w = p.z + 0.5, p.y + 0.5
            else: u, w = p.x + 0.5, p.z + 0.5
            u = min(0.992, max(0.008, u)); w = min(0.992, max(0.008, w))
            if f.material_index == 1: uu = 0.5 + u * 0.5; ww = w; nn = n
            else:
                uu = u * 0.5; ww = w * 0.5 if front else 0.5 + w * 0.5
                acc = Vector()
                for g in l.vert.link_faces:
                    if g.material_index != 1 and g.normal.dot(n) > 0.7: acc += g.normal * g.calc_area()
                nn = acc.normalized() if acc.length > 1e-9 else n
            vt.append("vt %.5f %.5f" % (uu, ww)); vn.append("vn %.4f %.4f %.4f" % (nn.x, nn.y, nn.z))
            k = len(vt); idx.append("%d/%d/%d" % (l.vert.index + 1, k, k))
        fl.append("f " + " ".join(idx))
    open(path, "w").write("\n".join(L + vt + vn + fl) + "\n")
    return len(bm.faces)

# ---------------- 1. 切碎 + 导出 ----------------
os.makedirs(os.path.join(OUT, 'pc'), exist_ok=True)
PIECES = []; GROOVE = []
for t, base in enumerate(BASE):
    if base is None: GROOVE.append([]); continue
    g = []
    fz = {}                                               # 这块砖的正面在哪个高度:朝前的面里,面积最大的那一层
    for f in base.faces:
        if f.normal.z > 0.95: k = round(f.calc_center_median().z, 2); fz[k] = fz.get(k, 0) + f.calc_area()
    frontz = max(fz, key=fz.get) if fz else 0.5
    for f in base.faces:                                  # 刻槽的面(给贴图把槽里涂浅用):比正面低、又不在边上
        fc = f.calc_center_median()
        if 0.2 < fc.z < frontz - 0.012 and abs(fc.x) < 0.47 and abs(fc.y) < 0.47 and (abs(f.normal.z) > 0.95 or abs(f.normal.z) < 0.08): g.append([[round(v.co.x, 4), round(v.co.y, 4)] for v in f.verts])
    if not g:                                             # 浮雕字:把凸起来的顶面涂浅
        for f in base.faces:
            fc = f.calc_center_median()
            if fc.z > frontz + 0.012 and abs(fc.x) < 0.44 and abs(fc.y) < 0.44 and f.normal.z > 0.95: g.append([[round(v.co.x, 4), round(v.co.y, 4)] for v in f.verts])
    GROOVE.append(g)
    whole = base.copy(); bmesh.ops.triangulate(whole, faces=whole.faces[:]); whole.normal_update(); os.makedirs(os.path.join(OUT, 'br'), exist_ok=True)
    write_obj(whole, Vector((0, 0, 0)), os.path.join(OUT, 'br', 't%03d.obj' % t)); whole.free()
    imp, seeds = make_seeds(t); ps = cut(base, seeds); tris = 0
    for i, (bm, c, vol) in enumerate(ps):
        cls = 4 if vol > 0.12 else 3 if vol > 0.03 else 2 if vol > 0.008 else 1 if vol > 0.0015 else 0
        k = len(PIECES)
        PIECES.append({"type": t, "c": [c.x, c.y, c.z], "vol": vol, "rad": max(0.02, vol ** (1 / 3) * 0.5), "cls": cls, "imp": [imp.x, imp.y, imp.z]})
        tris += write_obj(bm, c, os.path.join(OUT, 'pc', 'p%03d.obj' % k)); bm.free()
    cl = [p["cls"] for p in PIECES if p["type"] == t]
    print('TYPE', t, 'pieces', len(cl), 'by class(dust..huge)', [cl.count(i) for i in range(5)], 'tris', tris, 'volsum %.3f' % sum(p['vol'] for p in PIECES if p['type'] == t))
json.dump(GROOVE, open(os.path.join(OUT, 'groove.json'), 'w'))

# 桌子:原样导出(保留他的 UV)
tb = bmesh.new()
for o in table_o:
    b2 = load_bm(o); me = bpy.data.meshes.new('t'); b2.to_mesh(me); tb.from_mesh(me)
xs = [v.co.x for v in tb.verts]; ys = [v.co.y for v in tb.verts]; zs = [v.co.z for v in tb.verts]
tc = Vector(((min(xs) + max(xs)) / 2, min(ys), (min(zs) + max(zs)) / 2)); ts = 1.0 / (max(xs) - min(xs))
for v in tb.verts: v.co = (v.co - tc) * ts                # 宽度 = 1,底面在 y=0
bmesh.ops.triangulate(tb, faces=tb.faces[:]); tb.normal_update(); tb.verts.index_update()
uvl = tb.loops.layers.uv.active
L = ["# table"] + ["v %.5f %.5f %.5f" % tuple(v.co) for v in tb.verts]; vt = []; vn = []; fl = []
for f in tb.faces:
    idx = []
    for l in f.loops:
        uv = l[uvl].uv if uvl else Vector((0, 0)); vt.append("vt %.5f %.5f" % (uv.x, uv.y)); vn.append("vn %.4f %.4f %.4f" % tuple(f.normal)); k = len(vt); idx.append("%d/%d/%d" % (l.vert.index + 1, k, k))
    fl.append("f " + " ".join(idx))
open(os.path.join(OUT, 'table.obj'), 'w').write("\n".join(L + vt + vn + fl) + "\n")
print('TABLE tris', len(tb.faces), 'height %.3f depth %.3f (width=1)' % ((max(ys) - min(ys)) * ts, (max(zs) - min(zs)) * ts))

# ---------------- 2. 排墙 + 算崩塌 ----------------
def euler_xyz(q):
    m = q.to_matrix(); sy = -m[2][0]; sy = max(-1.0, min(1.0, sy)); ry = math.asin(sy)
    if abs(sy) < 0.9999: rx = math.atan2(m[2][1], m[2][2]); rz = math.atan2(m[1][0], m[0][0])
    else: rx = math.atan2(-m[1][2], m[1][1]); rz = 0.0
    return math.degrees(rx), math.degrees(ry), math.degrees(rz)

hit = min(range(len(bricks)), key=lambda i: abs(bricks[i]["x"]) + bricks[i]["y"] * 10)
for b in bricks:
    d = math.hypot((b["x"] - bricks[hit]["x"]) / CELL, (b["y"] - bricks[hit]["y"]) / CELL * 1.4)
    b["delay"] = round(d * 0.08 + rnd.uniform(0, 0.04), 3)
order = sorted(range(len(bricks)), key=lambda i: bricks[i]["delay"])
inst = [(bi, k) for bi in order for k, p in enumerate(PIECES) if p["type"] == bricks[bi]["type"]]
jobs = []
for bi, k in inst:
    b = bricks[bi]; p = PIECES[k]; tx, ty, tz = b["tilt"]; s = b["s"]
    q0 = Quaternion((0, 0, 1), math.radians(tz + 90 * b["rot"])) @ Quaternion((0, 1, 0), math.radians(ty)) @ Quaternion((1, 0, 0), math.radians(tx))
    c = q0 @ (Vector(p["c"]) * s); imp = q0 @ (Vector(p["imp"]) * s)
    o = Vector((c.x - imp.x, c.y - imp.y, 0)); dist = o.length; o = o.normalized() if dist > 1e-4 else Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)).normalized()
    rad = p["rad"] * s; small = max(0.45, min(1.6, 0.05 / rad))
    v = o * rnd.uniform(0.3, 1.5) * small + Vector((rnd.uniform(-0.3, 0.3), rnd.uniform(-0.2, 1.3) * small, rnd.uniform(0.5, 3.2) * (0.6 + 0.4 * small)))
    ax = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
    jobs.append({"bi": bi, "k": k, "q0": q0, "p0": Vector((b["x"], b["y"], b["z"])) + c, "o": o, "v": v, "ax": ax, "wv": rnd.uniform(2, 9) * small, "s": s, "front": b["z"] + s / 2,
                 "rad": rad, "start": CRACK + int(min(dist / s * 7, 6)), "open": rnd.uniform(0.006, 0.014) * (s / 0.5), "fwd": rnd.uniform(0.004, 0.02)})
def run(j, floor_y, record):
    p = j["p0"].copy(); v = j["v"].copy(); wv = j["wv"]; ang = 0.0; slide = False; rad = j["rad"]; land = None; out = []
    for f in range(NF):
        if f < j["start"]:
            e = sm(f / CRACK); pp = j["p0"] + j["o"] * j["open"] * e + Vector((0, 0, j["fwd"] * e))
            if record: out.append((pp, Quaternion(j["ax"], math.radians(1.5) * e) @ j["q0"]))
            if f == j["start"] - 1: p = pp
            continue
        if not slide:
            v.y += G * DT; p = p + v * DT; ang += wv * DT
            if p.z < j["front"] + rad * 0.6: p.z = j["front"] + rad * 0.6; v.z = abs(v.z) * 0.3
            if p.y < floor_y + rad * 0.7:
                p.y = floor_y + rad * 0.7
                if land is None: land = (f, p.x, p.z)
                if abs(v.y) > 1.2: v = Vector((v.x * 0.55, -v.y * 0.25, v.z * 0.55)); wv *= 0.6
                else: slide = True; v.y = 0
        else:
            v *= 0.86; wv *= 0.84; p = p + v * DT; ang += wv * DT
        if record:
            rl = j.get("roll", (0, 0, 1)); e = sm((f - j["start"]) / max(1, rl[2] - j["start"] + 12))
            out.append((p + Vector((rl[0] * e, 0, rl[1] * e)), Quaternion(j["ax"], ang) @ j["q0"]))
    return land, out
lands = []
for n, j in enumerate(jobs):
    land, _ = run(j, 0.0, False); lands.append((bricks[j["bi"]]["delay"] * FPS + (land[0] if land else NF), n, land))
HC = 0.16; hm = {}; floor = [0.0] * len(jobs)
for tt, n, land in sorted(lands, key=lambda a: (a[0], a[1])):
    if land is None: continue
    j = jobs[n]; key = (math.floor(land[1] / HC), math.floor(land[2] / HC)); key0 = key
    for _ in range(160):
        best = min(((hm.get((key[0] + dx, key[1] + dz), 0.0), rnd.random(), (key[0] + dx, key[1] + dz)) for dx in (-1, 0, 1) for dz in (0, 1) if (dx or dz)))
        if hm.get(key, 0.0) > best[0] + 0.05: key = best[2]
        else: break
    j["roll"] = ((key[0] - key0[0]) * HC, (key[1] - key0[1]) * HC, land[0]); floor[n] = hm.get(key, 0.0)
    add = PIECES[j["k"]]["vol"] * j["s"] ** 3 / (HC * HC * 3.8) * 0.3
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            kk = (key[0] + dx, key[1] + dz); hm[kk] = hm.get(kk, 0.0) + add * (1.0 if (dx == 0 and dz == 0) else 0.35)
traj = np.zeros((len(jobs), NF, 7), dtype=np.float32); last = 0; FIN = []
for n, j in enumerate(jobs):
    _, out = run(j, floor[n], True); FIN.append(out[-1])
    for f, (p, q) in enumerate(out):
        rx, ry, rz = euler_xyz(q); traj[n, f] = (p.x, p.y, p.z, rx, ry, rz, j["s"])
    mv = np.abs(np.diff(traj[n, :, :3], axis=0)).sum(axis=1); nz = np.nonzero(mv > 1e-5)[0]
    if len(nz): last = max(last, int(nz[-1]))
np.save(os.path.join(OUT, "traj.npy"), traj)
os.makedirs(os.path.join(OUT, 'rb'), exist_ok=True)
def read_obj(path):
    V = []; T = []; Nn = []; F = []
    for l in open(path):
        if l.startswith('v '): V.append(Vector([float(x) for x in l.split()[1:4]]))
        elif l.startswith('vt '): T.append(l.strip())
        elif l.startswith('vn '): Nn.append(Vector([float(x) for x in l.split()[1:4]]))
        elif l.startswith('f '): F.append([[int(i) for i in x.split('/')] for x in l.split()[1:]])
    return V, T, Nn, F
OBJC = {}
for bi in range(len(bricks)):                             # 每块砖一个文件:它的全部碎块按落定后的位置合在一起(墙的坐标系)
    Lv = []; Lt = []; Ln = []; Lf = []; vo = 0; to = 0
    for n, (b2, k) in enumerate(inst):
        if b2 != bi: continue
        if k not in OBJC: OBJC[k] = read_obj(os.path.join(OUT, 'pc', 'p%03d.obj' % k))
        V, T, Nn, F = OBJC[k]; p, q = FIN[n]; sc = jobs[n]["s"]
        for v in V: w = p + q @ (v * sc); Lv.append("v %.4f %.4f %.4f" % (w.x, w.y, w.z))
        Lt += T
        for nn in Nn: w = q @ nn; Ln.append("vn %.4f %.4f %.4f" % (w.x, w.y, w.z))
        for f in F: Lf.append("f " + " ".join("%d/%d/%d" % (a + vo, b + to, c + to) for a, b, c in f))
        vo += len(V); to += len(T)
    open(os.path.join(OUT, 'rb', 'r%03d.obj' % bi), 'w').write(chr(10).join(["# rubble"] + Lv + Lt + Ln + Lf) + chr(10))
by_piece = {}
for n, (bi, k) in enumerate(inst): by_piece.setdefault(k, []).append(n)
meta = {"cols": COLS, "rows": ROWS, "cell": CELL, "nbricks": len(bricks), "ninst": len(inst), "npiece": len(PIECES), "ntype": NTYPE, "names": NAMES, "piece_type": [p["type"] for p in PIECES], "nf": NF, "last_moving_frame": last,
        "brick_delay": [b["delay"] for b in bricks], "inst_brick": [bi for bi, k in inst], "by_piece": {str(k): v for k, v in by_piece.items()}, "max_pile": max(hm.values()) if hm else 0,
        "bricks": [{k: b[k] for k in ("x", "y", "z", "s", "n", "type", "rot", "tint", "lum")} for b in bricks]}
json.dump(meta, open(os.path.join(OUT, "wall.json"), "w"))
print('WALL bricks', len(bricks), 'sizes', [sum(1 for b in bricks if b['n'] == i) for i in (1, 2, 3)], 'instances', len(inst), 'pieces', len(PIECES), 'last frame', last, 'pile %.2f' % meta["max_pile"])
print('DONE')
