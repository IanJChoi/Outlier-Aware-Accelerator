"""Render four standalone SVGs from the sweep CSV using the Python standard library."""
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'figures'
OUT.mkdir(exist_ok=True)
INK, SLATE, BLUE, RED, GREEN = '#102842', '#445e73', '#0069ae', '#bd4909', '#007760'
LIGHT, GRID, WHITE = '#edf3f7', '#ccdbe5', '#ffffff'
TP, ST, WAIT, COST = 'throughput_pairs_per_cycle', 'fifo_stall_cycles', 'token_wait_cycles', 'proxy_score'
DATA = {}
with (ROOT / 'results/sweep_results.csv').open() as source:
    for row in csv.DictReader(source):
        key = (row['mode'], row['distribution'], float(row['target_outlier_ratio'])*100,
               *[int(row[k]) for k in ('num_int8_macs','fifo_depth','group_size','bypass')])
        assert key not in DATA
        DATA[key] = {k: float(v) for k,v in row.items() if k not in ('mode','distribution')}
assert len(DATA) == 3840
svg = []


def text(x,y,value,size=20,color=INK,bold=False,anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
               f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(value))}</text>')


def rect(x,y,w,h,fill=LIGHT,r=8):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')


def line(points,color=GRID,width=2,dash='',arrow=False):
    coords = ' '.join(f'{x},{y}' for x,y in points)
    options = f'stroke-dasharray="{dash}"' if dash else ''
    if arrow:
        options += f' marker-end="url(#a{color[1:]})"'
    svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" '
               f'stroke-width="{width}" stroke-linejoin="round" {options}/>')


def marker(x,y,color,square=False,r=7):
    if square:
        rect(x-r,y-r,2*r,2*r,color,1)
    else:
        svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')


def start(n,section,title,subtitle):
    svg.clear()
    svg.append('<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1680" '
               'viewBox="0 0 1200 840" font-family="Lato, Arial, sans-serif">')
    svg.append(f'<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>')
    for color in (INK,BLUE,RED,GREEN):
        svg.append(f'<marker id="a{color[1:]}" markerWidth="8" markerHeight="8" '
                   f'refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8Z" fill="{color}"/></marker>')
    rect(0,0,1200,840,WHITE,0)
    rect(48,39,28,5,BLUE,0)
    text(90,48,'OUTLIER-AWARE MAC     /     '+section,17,BLUE,True)
    text(1152,48,f'0{n}   /   04',17,SLATE,True,'end')
    text(48,107,title,40,INK,True)
    text(48,149,subtitle,21,SLATE)
    line([(48,777),(1152,777)])
    text(48,814,'Controlled Synthetic Trace',17,SLATE,True)
    text(1152,814,'Analytical Proxy, not post-synthesis',17,SLATE,False,'end')


def save(name):
    path = OUT / (name+'.svg')
    path.write_text('\n'.join(svg+['</svg>']), encoding='utf-8')
    print(path.name)


def architecture():
    start(1,'ARCHITECTURE','One input beat can fill the outlier queue',
          '16 activation–weight pairs arrive together. Both operands determine the precision path.')
    def block(x,y,w,label,sub,color):
        rect(x,y,w,90,color,10)
        text(x+w/2,y+37,label,21,WHITE,True,'middle')
        text(x+w/2,y+66,sub,17,WHITE,False,'middle')
    def arrow(points,color=INK,dash=''):
        line(points,color,3,dash,True)
    block(48,330,210,'(act, wt) × 16','valid / ready',INK)
    block(303,330,220,'Outlier detector','check both codes',INK)
    block(588,196,275,'INT4 MAC array','16 lanes  ·  normal pairs',BLUE)
    block(588,404,190,'Pending beat','retain unissued',RED)
    block(588,550,190,'Outlier FIFO','2–32 pairs',RED)
    block(864,550,288,'INT8 MAC pool','1, 2, 4 or 8 lanes',RED)
    block(914,270,238,'Tag / scale reorder','accumulator  ·  48-bit Y',INK)
    arrow([(258,375),(303,375)])
    arrow([(413,330),(413,241),(588,241)],BLUE)
    text(394,218,'Both in [−7, 7]',18,BLUE,True)
    arrow([(523,375),(554,375),(554,449),(588,449)],RED)
    arrow([(863,241),(1033,241),(1033,270)],BLUE)
    arrow([(683,494),(683,550)],RED)
    arrow([(778,595),(864,595)],RED)
    arrow([(1033,550),(1033,360)],RED)
    arrow([(778,449),(933,449),(933,550)],GREEN,'8 5')
    text(806,427,'Direct bypass',18,GREEN,True)
    text(1051,467,'Tagged',17,RED,True)
    text(1051,489,'products',17,RED,True)
    arrow([(1152,315),(1173,315),(1173,192),(1033,192)],INK)
    text(1021,198,'(token, Y)',18,INK,True,'end')
    arrow([(588,595),(152,595),(152,420)],GREEN,'8 5')
    arrow([(588,478),(545,478),(545,595)],GREEN,'8 5')
    text(184,548,'Backpressure',22,GREEN,True)
    text(184,575,'Hold input until pending lanes drain.',18,SLATE)
    rect(48,675,1104,77)
    text(70,707,'Queue first.  Direct bypass sends pending pairs to idle INT8 lanes.',22,INK,True)
    text(70,735,'The accumulator merges matching tags, aligns group scales and retires groups in order.',19,SLATE)
    save('fig1_architecture')


def beat_counts(row,mode,dist):
    """Reconstruct the deterministic placement, never infer measured beat activity."""
    n, total = int(row['tokens']), int(row['outlier_pairs'])
    length = (total+int(row['normal_pairs']))//n
    lanes = int(row['num_int4_macs'])
    span = int(row['group_size']) if mode=='intra_group' else length
    bins = [0]*(length//lanes)
    for t in range(n):
        m = (t+1)*total//n - t*total//n
        for i in range(0,length,span):
            count = (i+span)*m//length - i*m//length
            for j in range(count):
                pos = j*span//count if dist=='Distributed' else j
                bins[(i+pos)//lanes] += 1
    assert sum(bins)==total
    return [v/n for v in bins]


def patterns():
    sample = DATA['intra_group','Distributed',10,2,4,128,0]
    total = int(sample['outlier_pairs'])
    start(2,'INPUT PATTERNS',f'{total:,} outliers can arrive in very different bursts',
          '10% target  /  G = 128  /  16 tokens  /  Each cell shows mean outlier pairs at that input beat.')
    shades = ['#e8eff4','#a2d5e3','#58aacd','#266da6','#103960']
    text(48,207,'Mean pairs per beat',18,INK,True)
    for i,label in enumerate(['0','(0, 2]','(2, 4]','(4, 8]','(8, 16]']):
        rect(277+i*150,187,25,25,shades[i],3)
        text(313+i*150,207,label,17)
    for j,mode in enumerate(('intra_group','token_burst')):
        y = 271+j*219
        text(48,y,mode,23,INK,True)
        text(233,y,['Placement restarts every group','Placement spans the full token'][j],19,SLATE)
        for k,dist in enumerate(('Distributed','Clustered')):
            row = DATA[mode,dist,10,2,4,128,0]
            assert row['outlier_pairs']==total
            values = beat_counts(row,mode,dist)
            yy = y+22+61*k
            text(48,yy+33,dist,20,INK,True)
            for i,v in enumerate(values):
                x = 232+14*i+3*(i//8)
                rect(x,yy,13,50,shades[sum(v>z for z in (0,2,4,8))],2)
        for i in range(8):
            text(232+115*i,y+162,f'{8*i+1}–{8*i+8}',16,SLATE)
    rect(48,687,1104,66)
    text(68,714,'Input beat index runs left to right. Wider gaps mark group boundaries.',19,INK,True)
    text(68,739,'Reconstructed from CSV counts and deterministic placement rules. These are input positions, not clock cycles.',17,SLATE)
    save('fig2_outlier_patterns')


def ratio():
    rates = sorted({k[2] for k in DATA})
    def burst(dist,r):
        return DATA['token_burst',dist,r,2,4,128,0]
    drop = 1-burst('Clustered',10)[TP]/burst('Distributed',10)[TP]
    start(3,'PERFORMANCE',f'At 10%, a token burst cuts throughput by {drop:.2%}',
          'token_burst  /  2 INT8 MACs  /  FIFO depth 4  /  G = 128  /  Bypass off  /  16 tokens')
    series = [('Distributed',BLUE),('Clustered',RED)]
    for i,(dist,color) in enumerate(series):
        marker(65+213*i,192,color,i)
        text(83+213*i,199,dist,19,color,True)
    text(1152,199,'Horizontal axis: target outlier ratio (categorical)',18,SLATE,False,'end')
    for j,(metric,title,step) in enumerate([(TP,'Throughput  /  pairs per cycle',4),(ST,'FIFO stall cycles',400)]):
        x = 110+566*j
        text(x-55,250,title,22,INK,True)
        for tick in range(5):
            y = 484-50*tick
            line([(x,y),(x+460,y)],GRID,1.5)
            text(x-12,y+6,f'{tick*step:,}',16,SLATE,False,'end')
        for i,r in enumerate(rates):
            text(x+10+i*88,514,f'{r:g}%',17,INK,r==10,'middle')
        for side,(dist,color) in enumerate(series):
            points = [(x+10+i*88,484-50*burst(dist,r)[metric]/step) for i,r in enumerate(rates)]
            line(points,color,3.5,'9 5' if side else '')
            for xx,yy in points:
                marker(xx,yy,color,side,6)
    a,c = [burst(dist,10) for dist,_ in series]
    text(48,560,f"10%    Distributed → Clustered     |     {a[TP]:.2f} → {c[TP]:.2f} pairs/cycle     |     {a[ST]:.0f} → {c[ST]:.0f} stalls     |     {a[WAIT]:.0f} → {c[WAIT]:.0f} wait cycles",20,INK,True)
    a,c = [DATA['intra_group','Distributed',20,1,d,64,0] for d in (2,32)]
    rect(48,596,1104,157,INK)
    text(72,635,f"16× deeper FIFO, {c[TP]/a[TP]-1:.0%} throughput change",28,WHITE,True)
    text(72,673,'Separate case    /    intra_group    /    Distributed    /    20%    /    1 INT8 MAC    /    G = 64    /    Bypass off',18,'#cbe2f0')
    text(72,719,f"Depth 2 → 32     |     Stalls {a[ST]:,.0f} → {c[ST]:,.0f}     |     Wait {a[WAIT]:.0f} → {c[WAIT]:.0f}     |     {a[TP]:.4f} pairs/cycle in both",21,WHITE,True)
    save('fig3_ratio_vs_stalls')


def pareto():
    variants = [('Baseline',4,2,0,INK),('+ INT8 MACs',8,2,0,RED),('+ FIFO',4,4,0,BLUE),
                ('Direct bypass',4,2,1,GREEN),('+ FIFO',4,8,0,BLUE)]
    rows = [DATA['intra_group','Clustered',5,p,d,128,b] for _,p,d,b,_ in variants]
    gain = rows[3][TP]/rows[0][TP]-1
    start(4,'COST AND THROUGHPUT',f'Bypass gains {gain:.2%}. Doubling INT8 MACs gains {rows[1][TP]/rows[0][TP]-1:.0%}.',
          'intra_group  /  Clustered  /  5% target  /  G = 128  /  Five alternatives with a common baseline')
    text(48,215,'Throughput  /  pairs per cycle',21,INK,True)
    text(618,215,'Higher is better',17,SLATE,False,'end')
    def x(v):
        return 102+(v-4000)*.065
    def y(v):
        return 581-(v-11)*65
    for tick in range(11,17):
        line([(102,y(tick)),(622,y(tick))],GRID,1.5)
        text(84,y(tick)+6,tick,18,SLATE,False,'end')
    for tick in range(4000,12001,2000):
        text(x(tick),611,f'{tick:,}',17,SLATE,False,'middle')
    text(362,649,'Proxy score  /  lower is cheaper',19,INK,True,'middle')
    points = [(x(row[COST]),y(row[TP])) for row in rows]
    frontier = []
    for row, point in zip(rows,points):
        dominated = any(other[COST] <= row[COST] and other[TP] >= row[TP]
                        and (other[COST] < row[COST] or other[TP] > row[TP])
                        for other in rows)
        if not dominated:
            frontier.append(point)
    line(sorted(frontier),SLATE,2.5,'7 6')
    rect(678,197,474,453,LIGHT)
    text(702,237,'Design change',19,INK,True)
    text(1005,237,'Score',18,SLATE,True,'end')
    text(1128,237,'Pairs/cyc',18,SLATE,True,'end')
    for i,((label,p,d,b,color),(xx,yy),row) in enumerate(zip(variants,points,rows)):
        letter = 'ABCDE'[i]
        marker(xx,yy,color,False,17)
        text(xx,yy+6,letter,18,WHITE,True,'middle')
        top = 287+76*i
        text(702,top,letter+'   '+label,19,color,True)
        text(1005,top,f'{row[COST]:,.0f}',19,INK,True,'end')
        text(1128,top,f'{row[TP]:.4f}',19,INK,True,'end')
        text(702,top+26,f'{p} INT8 MACs   /   FIFO {d}   /   bypass '+('on' if b else 'off'),16,SLATE)
    text(48,706,'The dashed line connects the non-dominated choices among these five designs.',21,INK,True)
    text(48,741,'With a two-entry FIFO and bypass off, at most two queued pairs can reach the INT8 pool per cycle.',19,SLATE)
    save('fig4_pareto_tradeoff')


if __name__ == '__main__':
    architecture()
    patterns()
    ratio()
    pareto()
