# 砖贴图:实拍石头(Poly Haven CC0: rock_05 旧表面, sandstone_cracks 新断面)。字是模型上真刻的,贴图只负责石头质感 + 把刻槽里涂暗
# 每种砖一张 1280x1280:左下=正面,左上=侧面/背面,右半=新断面
import numpy as np, json
from PIL import Image, ImageFilter, ImageDraw
N = 1280; DL = 'D:/moxing/td_test/dl/'
def load(name, kind): return np.asarray(Image.open(DL + '%s_%s.jpg' % (name, kind)).convert('RGB'), dtype=np.float32) / 255
oldc, oldn = load('rock_05', 'Diffuse'), load('rock_05', 'nor_gl'); newc, newn = load('sandstone_cracks', 'Diffuse'), load('sandstone_cracks', 'nor_gl')
def crop(a, x, y, w, h, ow, oh):
    return np.asarray(Image.fromarray((np.clip(a[y:y + h, x:x + w], 0, 1) * 255).astype(np.uint8)).resize((ow, oh), Image.LANCZOS), dtype=np.float32) / 255
def grade_old(c):
    g = c.mean(-1, keepdims=True)
    lo = np.asarray(Image.fromarray((np.clip(g[..., 0], 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), dtype=np.float32)[..., None] / 255
    g = lo + (g - lo) * 0.6
    c = np.repeat(g, 3, -1); c = c / max(1e-6, float(c.mean())) * 0.62          # 中性灰石头,颜色交给每块砖自己的色调去乘
    return np.clip((c - 0.62) * 1.25 + 0.62, 0, 1)
def grade_new(c):
    g = c.mean(-1, keepdims=True); c = g + (c - g) * 0.6
    c = np.repeat(g, 3, -1); c = c / max(1e-6, float(c.mean())) * 0.8
    return np.clip(c, 0, 1)
GR = json.load(open('groove.json')); rs = np.random.RandomState(11); H = N // 2
for t in range(len(GR)):
    col = np.zeros((N, N, 3), np.float32); nrm = np.zeros((N, N, 3), np.float32)
    x, y = rs.randint(0, 2048 - 1000, 2); fc = grade_old(crop(oldc, x, y, 1000, 1000, H, H)); fn = crop(oldn, x, y, 1000, 1000, H, H)
    m = Image.new('L', (H, H), 0); d = ImageDraw.Draw(m)
    for poly in GR[t]: d.polygon([((px + 0.5) * H, (1 - (py + 0.5)) * H) for px, py in poly], fill=255, outline=255)
    ms = np.asarray(m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255
    fc = fc * (1 - ms)[..., None] + (np.array([1.9, 1.75, 1.45], np.float32) * (0.45 + 0.9 * fc)) * ms[..., None]      # 刻槽里是浅色(像填了白垩/积了灰),黑石头上字才跳出来;数值>1 是为了乘上深色色调后仍然亮
    col[H:, :H] = fc; nrm[H:, :H] = fn                                                                         # 左下:正面
    x, y = rs.randint(0, 2048 - 1000, 2); col[:H, :H] = grade_old(crop(oldc, x, y, 1000, 1000, H, H)) * 0.9; nrm[:H, :H] = crop(oldn, x, y, 1000, 1000, H, H)   # 左上:侧面
    x, y = rs.randint(0, 2048 - 1000), rs.randint(0, 100); col[:, H:] = grade_new(crop(newc, x, y, 1000, 1900, H, N)); nrm[:, H:] = crop(newn, x, y, 1000, 1900, H, N)  # 右半:断面
    Image.fromarray((np.clip(col / 2.6, 0, 1) * 255).astype(np.uint8)).save('brick_c_%d.png' % t); Image.fromarray((np.clip(nrm, 0, 1) * 255).astype(np.uint8)).save('brick_n_%d.png' % t)
print('tex ok', len(GR))
