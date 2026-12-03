# Blender 后台:按 TD 里固定的碎裂顺序(SEED=7),一块砖一块砖地用真物理重算碎块下落
#   先碎的落定后变成"不动的障碍",后碎的压在它上面 -> 不穿模、不悬空;地面 = 最底排砖的底边(y=0)
# 用法: NBREAK=5 blender -b -P sim_rubble.py        坐标直接用 TD 的:x 右,y 上,z 朝镜头(重力沿 -y)
import bpy, bmesh, os, json, math, random, time
import numpy as np
from mathutils import Vector, Quaternion, Matrix

SRC = 'D:/moxing/td_wall64/'
OUT = os.path.dirname(os.path.abspath(__file__)).replace(os.sep, '/') + '/'
NBREAK = int(os.environ.get('NBREAK', '5'))          # 算前几块
RENDER = int(os.environ.get('RENDER', '1'))
SEED = 7
SMALL = {1: 0.95, 2: 0.7, 3: 0.52}                   # 和 TD 里现在一样:小/中/大砖的碎块各是原来的多少
CRACK = 15                                           # 前 15 帧:裂开(TD 里被烟挡着)
NSMAX = 260                                          # 一块砖最多算多少帧
PUSH_V = float(os.environ.get('PUSH_V', '1.0'))      # 碎块被从墙洞里推出来的速度(米/秒)
ZF = 0.34                                            # 整面墙最靠前的砖面;碎块最后都在它前面
FPS = 60; DT = 1.0 / FPS
SPLIT = float(os.environ.get('SPLIT', '0'))            # 大于这个尺寸(米)的碎块再切小;0 = 不切
TAG = os.environ.get('TAG', '')
KEEP = float(os.environ.get('KEEP', '1.0'))             # 每块砖留多少碎块落地(其余在烟里当粉尘消失)
COLLAPSE_AT = int(os.environ.get('COLLAPSE_AT', '25'))   # 碎到第几块以后,剩下的整面墙一起塌(想关掉就给 999)
NSC = int(os.environ.get('NSC', '420'))                  # 整面塌最多算多少帧
CDELAY = int(os.environ.get('CDELAY', '8'))              # 整面塌时:最底排先松,最顶排晚这么多帧
CKEEP = float(os.environ.get('CKEEP', '1.0'))             # 整面塌那一段留多少碎块(墙没了不挡字,默认全留)
CSMALL = float(os.environ.get('CSMALL', '1.0'))           # 整面塌那一段碎块缩到多少;1 = 不缩(体积守恒);0 = 用上面 SMALL 那套
BARZ = 1.54                                          # 桌子前沿:碎石不过这条线

def sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def euler_xyz(q):
    m = q.to_matrix(); sy = -m[2][0]; sy = max(-1.0, min(1.0, sy)); ry = math.asin(sy)
    if abs(sy) < 0.9999: rx = math.atan2(m[2][1], m[2][2]); rz = math.atan2(m[1][0], m[0][0])
    else: rx = math.atan2(-m[1][2], m[1][1]); rz = 0.0
    return math.degrees(rx), math.degrees(ry), math.degrees(rz)

# ---------------- 读墙的数据(和 TD 里 traj_callbacks 同一套算法) ----------------
TR = np.load(SRC + 'traj.npy'); META = json.load(open(SRC + 'wall.json'))
NPIECE = META['npiece']; IB = np.array(META['inst_brick']); BR = META['bricks']; NB = len(BR)
PN = np.array([META['by_piece'][str(k)][0] for k in range(NPIECE)]); PB = IB[PN]
KS = [np.nonzero(PB == b)[0] for b in range(NB)]
ORDER = list(range(NB)); random.Random(SEED).shuffle(ORDER)
CELL = META['cell']; COLS = META['cols']; ROWS = META['rows']
C0 = [int(round((b['x'] - b['s'] / 2 + COLS * CELL / 2) / CELL)) for b in BR]
R0 = [int(round((b['y'] - b['s'] / 2) / CELL)) for b in BR]
NN = [int(b['n']) for b in BR]
DC = np.zeros(NB)
def settle(broken):
    again = True
    while again:
        again = False
        live = [b for b in range(NB) if b not in broken]
        g = [[False] * COLS for _ in range(ROWS + 2)]
        for b in live:
            r = R0[b] - int(DC[b])
            for i in range(NN[b]):
                for j in range(NN[b]): g[r + j][C0[b] + i] = True
        for b in sorted(live, key=lambda b: R0[b] - DC[b]):
            r = R0[b] - int(DC[b])
            if r > 0 and not any(g[r - 1][C0[b] + i] for i in range(NN[b])):
                DC[b] += 1; again = True; break

# ---------------- 场景 ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; root = sc.collection
sc.render.fps = FPS; sc.gravity = (0, -9.8, 0); sc.frame_start = 1; sc.frame_end = 100000
bpy.ops.rigidbody.world_add()
rbw = sc.rigidbody_world
rbc = bpy.data.collections.new('rb'); root.children.link(rbc); rbw.collection = rbc
rbw.substeps_per_frame = 12; rbw.solver_iterations = 24; rbw.time_scale = 1.0

def add_rb(ob, kind, shape, mass=1.0):
    rbc.objects.link(ob)
    if ob.rigid_body is None:
        with bpy.context.temp_override(object=ob, selected_objects=[ob], active_object=ob): bpy.ops.rigidbody.object_add()
    rb = ob.rigid_body; rb.type = kind; rb.collision_shape = shape; rb.mass = mass
    rb.friction = 0.85; rb.restitution = 0.05; rb.use_margin = True; rb.collision_margin = 0.002
    rb.linear_damping = 0.05; rb.angular_damping = 0.25
    rb.use_deactivation = True; rb.deactivate_linear_velocity = 0.08; rb.deactivate_angular_velocity = 0.15
    return rb
def box(name, lo, hi):
    lo = Vector(lo); hi = Vector(hi); c = (lo + hi) / 2; h = (hi - lo) / 2
    vs = [(sx * h.x, sy * h.y, sz * h.z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    ob = bpy.data.objects.new(name, me); ob.location = c; ob.hide_render = True
    return ob
def read_obj(path):
    vs = []; vts = []; fs = []; fts = []
    for l in open(path):
        if l.startswith('v '): vs.append(tuple(float(x) for x in l.split()[1:4]))
        elif l.startswith('vt '): vts.append(tuple(float(x) for x in l.split()[1:3]))
        elif l.startswith('f '):
            p = [x.split('/') for x in l.split()[1:]]; fs.append([int(x[0]) - 1 for x in p]); fts.append([int(x[1]) - 1 for x in p])
    me = bpy.data.meshes.new('m'); me.from_pydata(vs, [], fs); uv = me.uv_layers.new(name='uv'); i = 0
    for ft in fts:
        for t in ft: uv.data[i].uv = vts[t]; i += 1
    me.update(); return me

def hull_half(me, cen, nrm, inner):
    b0 = bmesh.new(); b0.from_mesh(me)
    bmesh.ops.bisect_plane(b0, geom=b0.verts[:] + b0.edges[:] + b0.faces[:], plane_co=cen, plane_no=nrm, clear_inner=inner, clear_outer=not inner)
    pts = [v.co.copy() for v in b0.verts]; b0.free()
    if len(pts) < 4: return None, None
    b2 = bmesh.new()
    for p_ in pts: b2.verts.new(p_)
    r_ = bmesh.ops.convex_hull(b2, input=b2.verts[:], use_existing_faces=False)
    junk = [g for g in r_.get('geom_interior', []) + r_.get('geom_unused', []) if isinstance(g, bmesh.types.BMVert)]
    if junk: bmesh.ops.delete(b2, geom=junk, context='VERTS')
    if len(b2.verts) < 4 or not b2.faces: b2.free(); return None, None
    bmesh.ops.triangulate(b2, faces=b2.faces[:]); bmesh.ops.recalc_face_normals(b2, faces=b2.faces[:])
    if abs(b2.calc_volume()) < 1e-7: b2.free(); return None, None
    c2 = sum((v.co for v in b2.verts), Vector()) / len(b2.verts)
    uvl = b2.loops.layers.uv.new('uv'); b2.normal_update()
    for f in b2.faces:
        a_ = max(range(3), key=lambda i_: abs(f.normal[i_])); i1, i2 = [i_ for i_ in range(3) if i_ != a_]
        for l in f.loops:
            u_ = min(0.992, max(0.008, l.vert.co[i1] + 0.5)); w_ = min(0.992, max(0.008, l.vert.co[i2] + 0.5)); l[uvl].uv = (0.5 + u_ * 0.5, w_)
    for v in b2.verts: v.co -= c2
    m2 = bpy.data.meshes.new('h'); b2.to_mesh(m2); b2.free(); return m2, c2

def split_mesh(me, se, rr, depth=0):
    """太大的碎块沿最长的方向再切开,一直切到都小于 SPLIT。返回 [(网格, 相对原来中心的偏移)]"""
    bm = bmesh.new(); bm.from_mesh(me)
    co = np.array([v.co[:] for v in bm.verts]); ext = (co.max(0) - co.min(0)) * se
    if SPLIT <= 0 or ext.max() <= SPLIT or depth > 5: bm.free(); return [(me, Vector((0, 0, 0)))]
    ax = int(np.argmax(ext)); nrm = Vector((rr.uniform(-0.5, 0.5), rr.uniform(-0.5, 0.5), rr.uniform(-0.5, 0.5))); nrm[ax] = 1.0; nrm.normalize()
    cen = Vector((co.max(0) + co.min(0)) / 2) + nrm * rr.uniform(-0.12, 0.12) * ext.max() / se   # 用包围盒中心切(顶点平均会偏向刻字那面,只削下薄片)
    out = []
    for inner in (True, False):
        b2 = bm.copy(); uvl = b2.loops.layers.uv.active
        bmesh.ops.bisect_plane(b2, geom=b2.verts[:] + b2.edges[:] + b2.faces[:], plane_co=cen, plane_no=nrm, clear_inner=inner, clear_outer=not inner)
        before = set(b2.faces); bmesh.ops.holes_fill(b2, edges=[e for e in b2.edges if e.is_boundary], sides=0)
        b2.normal_update()
        for f in b2.faces:
            if f not in before and uvl:
                a_ = max(range(3), key=lambda i_: abs(f.normal[i_])); i1, i2 = [i_ for i_ in range(3) if i_ != a_]
                for l in f.loops:
                    u_ = min(0.992, max(0.008, l.vert.co[i1] + 0.5)); w_ = min(0.992, max(0.008, l.vert.co[i2] + 0.5)); l[uvl].uv = (0.5 + u_ * 0.5, w_)
        bmesh.ops.triangulate(b2, faces=b2.faces[:]); bmesh.ops.recalc_face_normals(b2, faces=b2.faces[:])
        if len(b2.verts) < 4 or abs(b2.calc_volume()) < 1e-7: b2.free(); continue
        c2 = sum((v.co for v in b2.verts), Vector()) / len(b2.verts)
        for v in b2.verts: v.co -= c2
        m2 = bpy.data.meshes.new('s'); b2.to_mesh(m2); b2.free()
        for m3, off in split_mesh(m2, se, rr, depth + 1): out.append((m3, c2 + off))
    bm.free()
    if len(out) < 2:                                   # 有一半没切出来(网格有破边):改用凸包法重切这一刀
        out = []
        for inner in (True, False):
            m2, c2 = hull_half(me, cen, nrm, inner)
            if m2 is None: continue
            for m3, off in split_mesh(m2, se, rr, depth + 1): out.append((m3, c2 + off))
    return out if out else [(me, Vector((0, 0, 0)))]

ground = box('ground', (-40, -2, -40), (40, 0, 40)); add_rb(ground, 'PASSIVE', 'BOX')
bar = box('bar', (-12, 0, BARZ - 0.02), (12, 9, BARZ + 0.3)); add_rb(bar, 'PASSIVE', 'BOX').friction = 0.3      # 看不见的挡
table = box('table', (-4.8, -1.8, 1.54), (4.8, 0.13, 5.46)); add_rb(table, 'PASSIVE', 'BOX')       # 他的桌子(墙的坐标系里):桌面比墙脚高 0.13,离墙面 1.2
pusher = box('pusher', (-20, -7.5, -0.2), (20, 7.5, 0.2)); PZ = -0.2; prb = add_rb(pusher, 'PASSIVE', 'BOX'); prb.kinematic = True; prb.friction = 0.3
pusher.location = (0, 4.5, ZF + PZ)

# ---------------- 一块一块算 ----------------
AL = []; AH = []; LIFT = []
REC = {}                                             # 每块砖:碎块的每帧 位置+朝向
INFO = {}
broken = set(); T0 = time.time(); times = []
rng = random.Random(1234)
SEQ1 = ORDER[:min(NBREAK, COLLAPSE_AT)]
for i, b in enumerate(SEQ1):
    t1 = time.time(); B = BR[b]; s = B['s']; ks = SMALL[int(B['n'])]; se = s * ks
    by = B['y'] - DC[b] * CELL; front = B['z'] + s / 2
    A = Vector((B['x'], by - s / 2, front))          # 缩小以"洞口正面的下沿"为准:碎块坐在洞底、贴着洞口
    base = 1 + i * 400
    rbw.point_cache.frame_start = base; rbw.point_cache.frame_end = base + NSMAX + 10
    sc.frame_set(base)
    cav = []
    # 这块砖的碎块出现在墙面前的哪个高度:原来的高度;要是那里已经堆了碎石,就从碎石堆顶上出来(不会挤进去)
    y0 = by - s / 2; ALn = np.array(AL) if len(AL) else np.zeros((0, 3)); AHn = np.array(AH) if len(AH) else np.zeros((0, 3)); nskip = 0
    A = Vector((B['x'], y0, ZF + 0.02)); 
    objs = []; BUR = []
    for k in KS[b]:
        n = PN[k]; orig0 = Vector(TR[n, 0, :3]); c0 = (orig0 - Vector((B['x'], B['y'], B['z']))) / s
        d = Vector(TR[n, CRACK - 1, :3]) - orig0     # 原来算好的"裂开一点"的方向
        o2 = Vector((d.x, d.y, 0)); o2 = o2.normalized() if o2.length > 1e-6 else Vector((1, 0, 0))
        orig0 = orig0 - Vector((0, DC[b] * CELL, 0)); m0 = read_obj(SRC + 'pc/p%03d.obj' % k)
        for me, off in split_mesh(m0, se, rng):
            c = c0 + off; orig = orig0 + off * s
            P0 = A + Vector((c.x, c.y + 0.5, c.z + 0.5)) * se
            Pr = P0 + d * ks
            if rng.random() > KEEP: nskip += 1; continue                      # 这块当粉尘,不落地
            vs_ = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', vs_); vs_ = vs_.reshape(-1, 3) * se + np.array(Pr)
            lo_ = vs_.min(0) - 0.01; hi_ = vs_.max(0) + 0.01
            if hi_[2] > BARZ - 0.03: nskip += 1; continue
            if len(ALn) and ((AHn > lo_).all(1) & (ALn < hi_).all(1)).any(): nskip += 1; BUR.append((k, n, me, m0, orig, P0, d, o2, lo_, hi_)); continue   # 原地已经被碎石占了(这块砖被埋住了):先不生成,记下来
            v = o2 * rng.uniform(0.1, 0.8) + Vector((rng.uniform(-0.15, 0.15), rng.uniform(0.0, 0.6), rng.uniform(0.2, 0.9)))
            ax = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(); wv = rng.uniform(1.5, 5.0)
            bm = bmesh.new(); bm.from_mesh(me); vol = abs(bm.calc_volume()) * se ** 3; bm.free()
            ob = bpy.data.objects.new('p%04d' % k, me); ob.rotation_mode = 'QUATERNION'; ob.scale = (se, se, se)
            rb = add_rb(ob, 'ACTIVE', 'CONVEX_HULL', max(0.02, vol * 2200))
            ob.location = Pr - v * DT; ob.rotation_quaternion = Quaternion(ax, -wv * DT); rb.kinematic = True
            ob.keyframe_insert('location', frame=base); ob.keyframe_insert('rotation_quaternion', frame=base); ob.keyframe_insert('rigid_body.kinematic', frame=base)
            ob.location = Pr; ob.rotation_quaternion = Quaternion()
            ob.keyframe_insert('location', frame=base + 1); ob.keyframe_insert('rotation_quaternion', frame=base + 1); ob.keyframe_insert('rigid_body.kinematic', frame=base + 1)
            rb.kinematic = False; ob.keyframe_insert('rigid_body.kinematic', frame=base + 2)
            ob['split'] = 0 if me is m0 else 1
            objs.append((k, n, ob, orig, P0, d * ks))
    if not objs and BUR:
        # 这块砖整个被碎石埋住了:碎块不许凭空消失 -> 每片往上抬,抬到碎石堆顶上不和任何东西重叠的地方再放出来
        LO = np.array([x[8] for x in BUR]); HI = np.array([x[9] for x in BUR]); lift = 4.0
        for st in range(1, 80):                       # 整块一起抬同样的高度(保持砖的形状),抬到哪一片都不碰碎石为止
            dy = np.array([0, st * 0.05, 0])
            if not ((AHn[None] > (LO + dy)[:, None]).all(2) & (ALn[None] < (HI + dy)[:, None]).all(2)).any(): lift = st * 0.05; break
        extra_lo = [x[8] + np.array([0, lift, 0]) for x in BUR]
        for (k, n, me, m0, orig, P0, d, o2, lo_, hi_) in BUR:
            nskip -= 1
            P0 = P0 + Vector((0, lift, 0)); Pr = P0 + d * ks
            v = o2 * rng.uniform(0.05, 0.3) + Vector((rng.uniform(-0.1, 0.1), rng.uniform(0.0, 0.2), rng.uniform(0.1, 0.4)))
            ax = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(); wv = rng.uniform(1.0, 3.0)
            bm = bmesh.new(); bm.from_mesh(me); vol = abs(bm.calc_volume()) * se ** 3; bm.free()
            ob = bpy.data.objects.new('p%04d' % k, me); ob.rotation_mode = 'QUATERNION'; ob.scale = (se, se, se)
            rb = add_rb(ob, 'ACTIVE', 'CONVEX_HULL', max(0.02, vol * 2200))
            ob.location = Pr - v * DT; ob.rotation_quaternion = Quaternion(ax, -wv * DT); rb.kinematic = True
            ob.keyframe_insert('location', frame=base); ob.keyframe_insert('rotation_quaternion', frame=base); ob.keyframe_insert('rigid_body.kinematic', frame=base)
            ob.location = Pr; ob.rotation_quaternion = Quaternion()
            ob.keyframe_insert('location', frame=base + 1); ob.keyframe_insert('rotation_quaternion', frame=base + 1); ob.keyframe_insert('rigid_body.kinematic', frame=base + 1)
            rb.kinematic = False; ob.keyframe_insert('rigid_body.kinematic', frame=base + 2)
            ob['split'] = 0 if me is m0 else 1
            objs.append((k, n, ob, orig, P0, d * ks))
        print('BRICK #%d id %d was buried: %d pieces lifted onto the pile (lift %.2f..%.2f m)' % (i + 1, b, len(objs), min(e[1] for e in extra_lo) - min(x[8][1] for x in BUR) if extra_lo else 0, max(e[1] for e in extra_lo) - min(x[8][1] for x in BUR) if extra_lo else 0))
    if not objs:
        REC[b] = np.zeros((0, NSMAX, 7)); INFO[b] = {'by': by, 'se': se, 's': s, 'ns': 1, 'dc': DC.copy(), 'objs': objs}
        broken.add(b); settle(broken); INFO[b]['dc_after'] = DC.copy(); times.append(0.0); print('BRICK #%d id %d fully buried, no pieces' % (i + 1, b)); continue
    sc.frame_set(base)
    rec = np.zeros((len(objs), NSMAX, 7), dtype=np.float64); still = 0; ns = NSMAX
    for f in range(1, NSMAX + 1):
        sc.frame_set(base + f)
        for j, (k, n, ob, orig, P0, dd) in enumerate(objs):
            m = ob.matrix_world; q = m.to_quaternion(); t = m.translation
            rec[j, f - 1] = (t.x, t.y, t.z, q.w, q.x, q.y, q.z)
        if os.environ.get('DBG') and f in (1,2,3,5,10,20,40,80,160): print('DBG f', f, 'p0', [round(x,3) for x in rec[0, f-1, :3]], 'pusher', round(pusher.matrix_world.translation.z,3), 'miny', round(rec[:, f-1, 1].min(),3))
        if f > 40:
            sp = np.abs(rec[:, f - 1, :3] - rec[:, f - 2, :3]).max() * FPS
            still = still + 1 if sp < 0.01 else 0
            if still >= 20: ns = f; break
    rec[:, ns:] = rec[:, ns - 1:ns]
    # 落定:变成不动的障碍,下一块砖的碎块压在它上面
    for j, (k, n, ob, orig, P0, dd) in enumerate(objs):
        ob.animation_data_clear(); rb = ob.rigid_body; rb.kinematic = False; rb.type = 'PASSIVE'
        ob.location = rec[j, -1, :3]; ob.rotation_quaternion = rec[j, -1, 3:]
    for j, (k, n, ob, orig, P0, dd) in enumerate(objs):       # 记下每个落定碎块占的范围
        vs = np.zeros(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get('co', vs); vs = vs.reshape(-1, 3) * se
        R = np.array(Quaternion(rec[j, -1, 3:]).to_matrix()); wv_ = vs @ R.T + rec[j, -1, :3]
        AL.append(wv_.min(0)); AH.append(wv_.max(0))
    REC[b] = rec; INFO[b] = {'by': by, 'se': se, 's': s, 'ns': ns, 'dc': DC.copy(), 'objs': objs}
    broken.add(b); settle(broken); INFO[b]['dc_after'] = DC.copy()
    fall = rec[:, 0, 1].max() - rec[:, -1, 1].min()
    dt = time.time() - t1; times.append(dt)
    vmax = np.abs(np.diff(rec[:, :, :3], axis=0 if False else 1)).max() * FPS
    print('BRICK #%d id %d size %d pieces %d frames %d  skipped %d  min y %.3f  min z %.3f  max z %.2f  vmax %.1f  %.1fs' % (i + 1, b, B['n'], len(objs), ns, nskip, rec[:, -1, 1].min(), rec[:, -1, 2].min(), rec[:, -1, 2].max(), vmax, dt))
print('SIM TOTAL %.1fs for %d bricks; per brick %s' % (time.time() - T0, len(SEQ1), ' '.join('%.1f' % t for t in times)))

# ---------------- 整面塌:剩下的砖在同一段模拟里一起碎 ----------------
CB = list(ORDER[COLLAPSE_AT:NBREAK]); COBJ = []; CDEL = {}; RECC = None; NSCU = 0; CSE = {}; CBY = {}
def ckpt(msg):
    open(OUT + 'ckpt_%s.txt' % (TAG or 'x'), 'a', encoding='utf-8').write('%.0fs %s\n' % (time.time() - T0, msg))
if CB:
    t1 = time.time(); rbc.objects.unlink(pusher)                    # 墙没了,那块"墙面"挡板也撤掉
    zb = min(BR[b]['z'] - BR[b]['s'] / 2 for b in range(NB))
    back = box('back', (-12, 0, zb - 1.5), (12, 9, zb - 1.2)); add_rb(back, 'PASSIVE', 'BOX').friction = 0.3   # 墙后 1.2 米处挡一下,碎石不会无限往后滚
    base = 1 + (len(SEQ1) + 2) * 400
    rbw.point_cache.frame_start = base; rbw.point_cache.frame_end = base + NSC + 10
    sc.frame_set(base)
    ALn = np.array(AL) if len(AL) else np.zeros((0, 3)); AHn = np.array(AH) if len(AH) else np.zeros((0, 3)); nskip = 0
    ys = [BR[b]['y'] - DC[b] * CELL for b in CB]; ylo = min(ys); yhi = max(ys)
    for b in CB:
        B = BR[b]; s = B['s']; ks = CSMALL if CSMALL > 0 else SMALL[int(B['n'])]; se = s * ks; by = B['y'] - DC[b] * CELL; CSE[b] = se; CBY[b] = by
        kd = 0.0 if ks > 0.9 else ks                             # 不缩小时碎块之间没有空隙,就不再往外裂开一点(否则会挤进邻砖)
        dl = int(round((by - ylo) / max(1e-6, yhi - ylo) * CDELAY)) + rng.randint(0, 4); CDEL[b] = dl
        A = Vector((B['x'], by - s / 2, B['z'] + s / 2 - se))       # 碎块就在这块砖自己的位置里(贴着砖的正面和底面),不挪到别处
        for k in KS[b]:
            n = PN[k]; orig0 = Vector(TR[n, 0, :3]); c0 = (orig0 - Vector((B['x'], B['y'], B['z']))) / s
            d = Vector(TR[n, CRACK - 1, :3]) - orig0
            o2 = Vector((d.x, d.y, 0)); o2 = o2.normalized() if o2.length > 1e-6 else Vector((1, 0, 0))
            orig0 = orig0 - Vector((0, DC[b] * CELL, 0)); m0 = read_obj(SRC + 'pc/p%03d.obj' % k)
            for me, off in split_mesh(m0, se, rng):
                c = c0 + off; orig = orig0 + off * s
                P0 = A + Vector((c.x, c.y + 0.5, c.z + 0.5)) * se
                Pr = P0 + d * kd
                if rng.random() > CKEEP: nskip += 1; continue
                vs_ = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', vs_); vs_ = vs_.reshape(-1, 3) * se + np.array(Pr)
                lo_ = vs_.min(0) - 0.01; hi_ = vs_.max(0) + 0.01
                if hi_[2] > BARZ - 0.03 or (len(ALn) and ((AHn > lo_).all(1) & (ALn < hi_).all(1)).any()): nskip += 1; continue
                v = o2 * rng.uniform(0.0, 0.3) + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.2), rng.uniform(-0.15, 0.5)))
                ax = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(); wv = rng.uniform(0.5, 3.0)
                bm = bmesh.new(); bm.from_mesh(me); vol = abs(bm.calc_volume()) * se ** 3; bm.free()
                ob = bpy.data.objects.new('p%04d' % k, me); ob.rotation_mode = 'QUATERNION'; ob.scale = (se, se, se)
                rb = add_rb(ob, 'ACTIVE', 'CONVEX_HULL', max(0.02, vol * 2200))
                ob.location = Pr - v * DT; ob.rotation_quaternion = Quaternion(ax, -wv * DT); rb.kinematic = True
                for fr_ in sorted({base, base + dl}):
                    ob.keyframe_insert('location', frame=fr_); ob.keyframe_insert('rotation_quaternion', frame=fr_); ob.keyframe_insert('rigid_body.kinematic', frame=fr_)
                ob.location = Pr; ob.rotation_quaternion = Quaternion()
                ob.keyframe_insert('location', frame=base + dl + 1); ob.keyframe_insert('rotation_quaternion', frame=base + dl + 1); ob.keyframe_insert('rigid_body.kinematic', frame=base + dl + 1)
                rb.kinematic = False; ob.keyframe_insert('rigid_body.kinematic', frame=base + dl + 2)
                ob['split'] = 0 if me is m0 else 1
                COBJ.append((k, n, ob, orig, P0, d * kd, b))
    ckpt('collapse setup: bricks %d pieces %d skipped %d  %.1fs' % (len(CB), len(COBJ), nskip, time.time() - t1))
    sc.frame_set(base); mdl = max(CDEL.values())
    RECC = np.zeros((len(COBJ), NSC, 7), dtype=np.float64); still = 0; NSCU = NSC; t2 = time.time()
    for f in range(1, NSC + 1):
        sc.frame_set(base + f)
        for j, T_ in enumerate(COBJ):
            m = T_[2].matrix_world; q = m.to_quaternion(); t = m.translation
            RECC[j, f - 1] = (t.x, t.y, t.z, q.w, q.x, q.y, q.z)
        if f % 20 == 0: ckpt('collapse frame %d  %.2fs/frame  maxspeed %.3f' % (f, (time.time() - t2) / f, np.abs(RECC[:, f - 1, :3] - RECC[:, f - 2, :3]).max() * FPS))
        if f > mdl + 60:
            sp = np.abs(RECC[:, f - 1, :3] - RECC[:, f - 2, :3]).max() * FPS
            still = still + 1 if sp < 0.01 else 0
            if still >= 20: NSCU = f; break
    RECC[:, NSCU:] = RECC[:, NSCU - 1:NSCU]
    for j, T_ in enumerate(COBJ):
        ob = T_[2]; ob.animation_data_clear(); rb = ob.rigid_body; rb.kinematic = False; rb.type = 'PASSIVE'
        ob.location = RECC[j, -1, :3]; ob.rotation_quaternion = RECC[j, -1, 3:]
        vs = np.zeros(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get('co', vs); vs = vs.reshape(-1, 3) * CSE[T_[6]]
        R = np.array(Quaternion(RECC[j, -1, 3:]).to_matrix()); wv_ = vs @ R.T + RECC[j, -1, :3]
        AL.append(wv_.min(0)); AH.append(wv_.max(0))
    fin = RECC[:, -1, :3]; lastsp = np.abs(RECC[:, NSCU - 1, :3] - RECC[:, NSCU - 2, :3]).max() * FPS
    bad = int((~np.isfinite(fin).all(1)).sum() + (fin[:, 1] < -0.05).sum() + (np.abs(fin[:, 0]) > 11).sum() + (fin[:, 2] > BARZ + 0.02).sum() + (fin[:, 2] < zb - 1.25).sum())
    msg = 'COLLAPSE bricks %d pieces %d frames %d (cap %d) still-speed %.3f  bad %d  centre y min %.3f  z range %.2f..%.2f  sim %.1fs  %.2fs/frame' % (len(CB), len(COBJ), NSCU, NSC, lastsp, bad, fin[:, 1].min(), fin[:, 2].min(), fin[:, 2].max(), time.time() - t2, (time.time() - t2) / NSCU)
    print(msg); ckpt(msg)
if AH:
    AHa = np.array(AH); ALa = np.array(AL); msg = 'PILE top y %.2f m   max z %.2f   min z %.2f   lowest bottom y %.3f   bodies %d' % (AHa[:, 1].max(), AHa[:, 2].max(), ALa[:, 2].min(), ALa[:, 1].min(), len(AH)); print(msg); ckpt(msg)
    hx = np.linspace(-4.5, 4.5, 9)
    tops = [AHa[(AHa[:, 0] > hx[i]) & (AHa[:, 0] <= hx[i + 1]), 1] for i in range(8)]
    msg = 'PILE top per x-slice: ' + ' '.join('%.2f' % (t.max() if len(t) else 0) for t in tops); print(msg); ckpt(msg)
INFO['final_dc'] = DC.copy()

# ---------------- 存成 TD 用的格式(和 traj.npy 同样的 7 个数:位置3 + 角度3 + 大小) ----------------
print('TOTAL PIECES', sum(len(INFO[b]['objs']) for b in REC))
EXP = OUT + 'td_%s/' % (TAG or 'x'); os.makedirs(EXP + 'pc', exist_ok=True); os.makedirs(EXP + 'rb', exist_ok=True)
def write_mesh(me, path):
    L = ['# piece'] + ['v %.5f %.5f %.5f' % tuple(v.co) for v in me.vertices]; vt = []; vn = []; fl = []
    uv = me.uv_layers.active.data if me.uv_layers.active else None
    for p in me.polygons:
        idx = []
        for li in p.loop_indices:
            t = uv[li].uv if uv else (0.75, 0.5); vt.append('vt %.5f %.5f' % (t[0], t[1])); vn.append('vn %.4f %.4f %.4f' % tuple(p.normal))
            idx.append('%d/%d/%d' % (me.loops[li].vertex_index + 1, len(vt), len(vt)))
        fl.append('f ' + ' '.join(idx))
    open(path, 'w').write('\n'.join(L + vt + vn + fl) + '\n')
def parse_obj(path):
    V = []; T = []; Nn = []; F = []
    for l in open(path):
        if l.startswith('v '): V.append(Vector([float(x) for x in l.split()[1:4]]))
        elif l.startswith('vt '): T.append(l.strip())
        elif l.startswith('vn '): Nn.append(Vector([float(x) for x in l.split()[1:4]]))
        elif l.startswith('f '): F.append([[int(i) for i in x.split('/')] for x in l.split()[1:]])
    return V, T, Nn, F
NFO = CRACK + NSMAX; NP = sum(len(INFO[b]['objs']) for b in REC)
out = np.zeros((NP, NFO, 7), dtype=np.float32); q = 0
piece_brick = []; piece_file = []; lastf = [0] * NB; pv2 = [[0, 0, 0]] * NB
for b in SEQ1:
    I = INFO[b]; rec = REC[b]; Lv = []; Lt = []; Ln = []; Lf = []; vo = 0; to = 0
    for j, (k, n, ob, orig, P0, dd) in enumerate(I['objs']):
        if ob['split']: path = EXP + 'pc/q%05d.obj' % q; write_mesh(ob.data, path)
        else: path = SRC + 'pc/p%03d.obj' % k
        for f in range(CRACK):
            us = min(1.0, f / 6.0); p = orig + (P0 - orig) * us + dd * sm(f / CRACK)
            out[q, f] = (p.x, p.y, p.z, 0, 0, 0, I['s'] * (1 + us * (I['se'] / I['s'] - 1)))
        for f in range(NSMAX):
            x, y, z, qw, qx, qy, qz = rec[j, f]; rx, ry, rz = euler_xyz(Quaternion((qw, qx, qy, qz)))
            out[q, CRACK + f] = (x, y, z, rx, ry, rz, I['se'])
        V, T, Nn, F = parse_obj(path); pf = Vector(rec[j, -1, :3]); qf = Quaternion(rec[j, -1, 3:]); se = I['se']
        for v in V: w = pf + qf @ (v * se); Lv.append('v %.4f %.4f %.4f' % (w.x, w.y, w.z))
        Lt += T
        for nn in Nn: w = qf @ nn; Ln.append('vn %.4f %.4f %.4f' % (w.x, w.y, w.z))
        for f in F: Lf.append('f ' + ' '.join('%d/%d/%d' % (a_ + vo, b_ + to, c_ + to) for a_, b_, c_ in f))
        vo += len(V); to += len(T)
        piece_brick.append(int(b)); piece_file.append(path); q += 1
    open(EXP + 'rb/r%03d.obj' % b, 'w').write('\n'.join(['# rubble'] + Lv + Lt + Ln + Lf) + '\n')
    lastf[b] = int(CRACK + I['ns']); fin = rec[:, -1, :3]; pv2[b] = [float(fin[:, 0].mean()), float(fin[:, 1].min()), float(fin[:, 2].mean())] if len(fin) else [BR[b]['x'], 0.0, 0.6]

# 整面塌那一段单独存:traj_collapse.npy = (碎块数, CRACK + 模拟帧数, 7)。第 0 帧 = 触发整面塌的那一刻;
# 每块砖晚 collapse_delay[砖] 帧才开始裂(这之前碎块停在原位、大小 = 整砖,TD 里这时还显示整砖)
cj = {'collapse_at': COLLAPSE_AT, 'collapse_bricks': [int(b) for b in CB]}
if CB:
    NFC = CRACK + NSCU; outc = np.zeros((len(COBJ), NFC, 7), dtype=np.float32); cpb = []; cpf = []
    acc = {b: [[], [], [], [], 0, 0] for b in CB}
    for j, (k, n, ob, orig, P0, dd, b) in enumerate(COBJ):
        if ob['split']: path = EXP + 'pc/c%05d.obj' % j; write_mesh(ob.data, path)
        else: path = SRC + 'pc/p%03d.obj' % k
        s_ = BR[b]['s']; se = CSE[b]; dl = CDEL[b]
        for f in range(NFC):
            g = f - dl
            if g < 0: outc[j, f] = (orig.x, orig.y, orig.z, 0, 0, 0, s_)
            elif g < CRACK:
                us = min(1.0, g / 6.0); p = orig + (P0 - orig) * us + dd * sm(g / CRACK); outc[j, f] = (p.x, p.y, p.z, 0, 0, 0, s_ * (1 + us * (se / s_ - 1)))
            else:
                x, y, z, qw, qx, qy, qz = RECC[j, min(f - CRACK, NSC - 1)]; rx, ry, rz = euler_xyz(Quaternion((qw, qx, qy, qz))); outc[j, f] = (x, y, z, rx, ry, rz, se)
        V, T, Nn, F = parse_obj(path); pf = Vector(RECC[j, -1, :3]); qf = Quaternion(RECC[j, -1, 3:]); a_c = acc[b]
        for v in V: w = pf + qf @ (v * se); a_c[0].append('v %.4f %.4f %.4f' % (w.x, w.y, w.z))
        a_c[1] += T
        for nn in Nn: w = qf @ nn; a_c[2].append('vn %.4f %.4f %.4f' % (w.x, w.y, w.z))
        for f in F: a_c[3].append('f ' + ' '.join('%d/%d/%d' % (a_ + a_c[4], b_ + a_c[5], c_ + a_c[5]) for a_, b_, c_ in f))
        a_c[4] += len(V); a_c[5] += len(T); cpb.append(int(b)); cpf.append(path)
    for b in CB:
        a_c = acc[b]; open(EXP + 'rb/r%03d.obj' % b, 'w').write('\n'.join(['# rubble'] + a_c[0] + a_c[1] + a_c[2] + a_c[3]) + '\n')
    np.save(EXP + 'traj_collapse.npy', outc)
    cj.update({'collapse_npiece': len(COBJ), 'collapse_nf': int(NFC), 'collapse_sim_frames': int(NSCU), 'collapse_delay': {str(b): int(CDEL[b]) for b in CB}, 'collapse_max_delay': int(max(CDEL.values())),
               'collapse_piece_brick': cpb, 'collapse_piece_file': cpf, 'collapse_piece_type': [BR[b]['type'] for b in cpb], 'collapse_dc': {str(b): int(DC[b]) for b in CB}})
np.save(EXP + 'traj.npy', out)
json.dump({'npiece': NP, 'piece_brick': piece_brick, 'piece_file': piece_file, 'nf': NFO, 'crack': CRACK, 'lastf': lastf, 'pv2': pv2, 'order': list(SEQ1), 'split': SPLIT, 'seed': SEED, **cj,
           'piece_type': [BR[b]['type'] for b in piece_brick]}, open(EXP + 'wall2.json', 'w'))
print('EXPORT', EXP, 'pieces', NP, 'collapse pieces', len(COBJ), 'new obj', sum(1 for p in piece_file if '/q' in p))
if not RENDER: raise SystemExit
# ---------------- 小样图(只为看有没有穿模/悬空;成品在 TD 里) ----------------
for o in list(rbc.objects):
    rbc.objects.unlink(o)
    if (o.name.startswith('p') and o.name != 'pusher') or o.name == 'table': root.objects.link(o); o.hide_render = False
try: bpy.ops.rigidbody.world_remove()
except Exception as e: print('world_remove', e)
mats = {}
def mat(t):
    if t in mats: return mats[t]
    m = bpy.data.materials.new('m%d' % t); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes.get('Principled BSDF'); bs.inputs['Roughness'].default_value = 0.5
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(SRC + 'brick_c_%d.png' % t); nt.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    mats[t] = m; return m
SEQ = list(SEQ1)
for T_ in COBJ: T_[2].data.materials.append(mat(META['piece_type'][T_[0]]))
for b in SEQ:
    for (k, n, ob, orig, P0, dd) in INFO[b]['objs']: ob.data.materials.append(mat(META['piece_type'][k]))
walls = {}
for b in range(NB):
    me = read_obj(SRC + 'br/t%03d.obj' % BR[b]['type']); me.materials.append(mat(BR[b]['type']))
    ob = bpy.data.objects.new('b%03d' % b, me); root.objects.link(ob); s = BR[b]['s']; ob.scale = (s, s, s); walls[b] = ob
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
for n in w.node_tree.nodes:
    if n.type == 'BACKGROUND': n.inputs[0].default_value = (0.02, 0.02, 0.025, 1)
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
try: sc.view_settings.view_transform = 'Standard'
except Exception: pass
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); root.objects.link(cam); sc.camera = cam; cam.rotation_mode = 'QUATERNION'
def aim(pos, tgt):                                   # 这个场景里"上"是 y
    f = (Vector(tgt) - Vector(pos)).normalized(); r = f.cross(Vector((0, 1, 0))).normalized(); u = r.cross(f)
    return Matrix(((r.x, u.x, -f.x), (r.y, u.y, -f.y), (r.z, u.z, -f.z))).to_quaternion()
def look(pos, tgt, lens=40):
    cam.location = pos; cam.rotation_quaternion = aim(pos, tgt); cam.data.lens = lens
def sun(name, energy, color, direction):
    l = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN')); root.objects.link(l); l.data.energy = energy; l.data.color = color
    l.rotation_mode = 'QUATERNION'; l.rotation_quaternion = aim((0, 0, 0), direction)
sun('s1', 4.5, (1, 0.93, 0.82), (0.5, -0.8, -0.6)); sun('s2', 1.4, (0.8, 0.88, 1), (-0.6, -0.3, -0.7))
fm = bpy.data.materials.new('fl'); fm.use_nodes = True; fm.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.2, 0.15, 0.11, 1)
fl = bpy.data.meshes.new('fl'); fl.from_pydata([(-30, 0, -30), (-30, 0, 30), (30, 0, 30), (30, 0, -30)], [], [(0, 1, 2, 3)]); fl.materials.append(fm); root.objects.link(bpy.data.objects.new('fl', fl))

def pose(nb, f_last=None):
    """前 nb 块已碎;f_last 给了数 = 第 nb 块正飞到第几帧(None = 都落定了)。"""
    if nb == 0: dc = np.zeros(NB)
    elif f_last is None: dc = INFO[SEQ[nb - 1]]['dc_after']
    else: dc = INFO[SEQ[nb - 1]]['dc']
    for b in range(NB):
        B = BR[b]; walls[b].location = (B['x'], B['y'] - dc[b] * CELL, B['z']); walls[b].hide_render = b in SEQ[:nb]
    for idx, b in enumerate(SEQ):
        rec = REC[b]; show = idx < nb
        f = rec.shape[1] - 1 if (idx < nb - 1 or f_last is None) else min(f_last, rec.shape[1] - 1)
        for j, (k, n, ob, orig, P0, dd) in enumerate(INFO[b]['objs']):
            ob.hide_render = not show
            if show: ob.location = rec[j, f, :3]; ob.rotation_quaternion = rec[j, f, 3:]
    for T_ in COBJ: T_[2].hide_render = True
def posec(f):
    # 整面塌的第 f 帧(模拟帧);None = 落定。先调 pose(len(SEQ))
    ff = NSC - 1 if f is None else min(f, NSC - 1)
    for b in CB: walls[b].hide_render = (f is None) or f >= CDEL[b]
    for j, T_ in enumerate(COBJ):
        ob = T_[2]; on = (f is None) or f >= CDEL[T_[6]]; ob.hide_render = not on
        if on: ob.location = RECC[j, ff, :3]; ob.rotation_quaternion = RECC[j, ff, 3:]
def shot(name, rx=1600, ry=900):
    sc.render.resolution_x = rx; sc.render.resolution_y = ry; sc.render.filepath = OUT + name; bpy.ops.render.render(write_still=True)
STAGES = [min(len(SEQ), int(x)) for x in os.environ.get('STAGES', str(len(SEQ))).split(',')]
for nb in STAGES:
    pose(nb); look((0, 3.6, 14.0), (0, 1.93, 0)); shot(TAG + 'pv_%d_wide.jpg' % nb)
    look((-4.2, 1.5, 6.5), (-1.5, 0.5, 0.6), 50); shot(TAG + 'pv_%d_foot_left.jpg' % nb)
    look((4.2, 1.5, 6.5), (1.5, 0.5, 0.6), 50); shot(TAG + 'pv_%d_foot_right.jpg' % nb)
    look((7.5, 0.5, 1.6), (0, 0.5, 1.2), 60); shot(TAG + 'pv_%d_profile.jpg' % nb)      # 贴着地从侧面看:有没有悬空一眼就看出来

if CB:
    SD = os.environ.get('SAMPLEDIR', OUT + TAG + 'collapse/'); os.makedirs(SD + 'clip', exist_ok=True)
    def shot_abs(path, rx=1600, ry=900):
        sc.render.resolution_x = rx; sc.render.resolution_y = ry; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    def views(name, fc):
        pose(len(SEQ))
        if fc != -1: posec(fc)
        look((0, 3.6, 14.0), (0, 1.93, 0)); shot_abs(SD + name + '_wide.jpg')
        look((-4.2, 1.5, 6.5), (-1.5, 0.5, 0.6), 50); shot_abs(SD + name + '_foot_left.jpg')
    mdl = max(CDEL.values())
    air = [int(((RECC[:, f_, 1] > 1.2) & (np.abs(RECC[:, f_, 1] - RECC[:, max(0, f_ - 1), 1]) * FPS > 0.5)).sum()) for f_ in range(NSCU)]
    fmid = int(np.argmax(air)); print('MID FRAME', fmid, 'in air', air[fmid], 'of', len(COBJ)); ckpt('mid frame %d in air %d' % (fmid, air[fmid]))
    views('1_before', -1); views('2_mid', fmid); views('3_settled', None)
    if int(os.environ.get('CCLIP', '1')):
        fi = 0
        for f in [0] * 8 + list(range(0, NSCU, 2)) + [NSCU - 1] * 12:
            pose(len(SEQ)); posec(f); look((0, 3.6, 14.0), (0, 1.93, 0)); shot_abs(SD + 'clip/f%04d.jpg' % fi, 960, 540); fi += 1
        print('CLIP FRAMES', fi)
CLIPSET = [int(x) for x in os.environ.get('CLIPSET', '').split(',') if x]
if CLIPSET:
    os.makedirs(OUT + TAG + 'clip', exist_ok=True); look((0, 3.6, 14.0), (0, 1.93, 0)); fi = 0
    for nb in CLIPSET:
        for f in range(0, 100, 2):
            pose(nb, f); shot(TAG + 'clip/f%04d.jpg' % fi, 960, 540); fi += 1
print('PV DONE')
