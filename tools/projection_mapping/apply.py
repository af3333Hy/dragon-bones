out = []
try:
    px = op('/project1/map_boxes_pixel'); px.text = open('D:/moxing/td_proj/map_boxes.frag', encoding='utf-8').read()
    g = op('/project1/map_boxes'); g.cook(force=True)
    op('/perform').par.winop = g.path
    out.append('errors=%s warn=%s res=%sx%s' % (g.errors(), g.warnings(), g.width, g.height))
    g.save('D:/moxing/td_proj/map_out.png')
except Exception as e:
    import traceback; out.append(traceback.format_exc())
f = open('D:/moxing/td_proj/apply.txt','w',encoding='utf-8'); f.write('\n'.join(out)); f.close()
