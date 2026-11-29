"""Generate the C09 lightbox maps with system Python, Pillow, NumPy and macOS STHeiti fonts.

Run this file directly. The printed face and glass share a left-to-right front view.
Colour and emission are sRGB. All other channels are linear, with tangent-space +Y normals.
"""
from functools import lru_cache
import math
from pathlib import Path
import random
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ASSET = "C09_damaged_ad_lightbox"
TEXTURES = Path(__file__).resolve().parent / "textures" / ASSET


@lru_cache(maxsize=56)
def _print_face(size, weight='medium'):
    path = '/System/Library/Fonts/STHeiti ' + ('Medium' if weight == 'medium' else 'Light') + '.ttc'
    return ImageFont.truetype(path, size)


def _print_text(draw, xy, words, size, ink, weight='medium', anchor='lt', stroke=0):
    draw.text(xy, words, font=_print_face(size, weight), fill=ink, anchor=anchor,
              stroke_width=stroke, stroke_fill=ink)


def _disk(draw, x, y, radius, color, outline=None, width=1):
    draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                 fill=color, outline=outline, width=width)


def _map_print(paper):
    draw = ImageDraw.Draw(paper)
    ink, faint, field = (43, 58, 55), (119, 125, 108), (209, 205, 174)
    red, blue, ochre = (147, 65, 43), (41, 99, 103), (162, 120, 52)
    draw.rectangle((24, 23, 1244, 1000), outline=ink, width=3)
    draw.rectangle((31, 30, 1237, 993), outline=faint, width=1)
    _print_text(draw, (54, 51), '城市地下铁道管理处     乘客导向资料', 22, ink)
    _print_text(draw, (1214, 52), '图号  B2–07     /     站内揭示用', 20, ink, anchor='rt')
    draw.line((54, 89, 1214, 89), fill=ink, width=2)
    # The line lozenge is reused at each legend entry and terminal.
    draw.rounded_rectangle((56, 109, 188, 211), radius=13, fill=ink)
    _print_text(draw, (121, 159), 'B2', 65, (222, 216, 183), anchor='mm', stroke=1)
    _print_text(draw, (211, 111), '深层地铁线网图', 67, ink, stroke=1)
    _print_text(draw, (216, 187), 'DEEP LEVEL RAILWAY     /     NETWORK DIAGRAM', 21, ink)
    draw.line((856, 111, 856, 210), fill=faint, width=2)
    _print_text(draw, (881, 125), '零号枢纽', 34, ink)
    _print_text(draw, (882, 178), '地下二层   ·   站台层', 21, ink, 'light')

    draw.rectangle((54, 235, 1214, 849), fill=field, outline=faint, width=2)
    # Faint survey blocks and riverbanks form a second, fine-scale lithograph plate.
    rng = np.random.default_rng(9001)
    for row in range(16):
        for col in range(29):
            xx, yy = 60 + col*40 + (row % 3)*3, 241 + row*38
            if rng.random() < .72:
                ww, hh = rng.integers(14, 35), rng.integers(8, 28)
                draw.rectangle((xx, yy, xx+ww, yy+hh), outline=(195, 194, 166), width=1)
    river = [(62,450),(179,508),(232,537),(324,513),(371,535),(421,611),(492,642),
             (562,631),(640,659),(678,701),(706,741),(798,750),(879,817),(998,841)]
    for offset in (-9, -4, 1, 6, 11):
        draw.line([(x, y+offset) for x, y in river], fill=(160, 178, 161), width=2, joint='curve')
    for x in range(112, 1200, 115):
        for y in range(271, 836, 106):
            draw.line((x-6,y,x+6,y), fill=(166,168,146), width=1)
            draw.line((x,y-6,x,y+6), fill=(166,168,146), width=1)
    routes = [
        (ochre, [(87,494),(267,494),(375,386),(572,386),(693,507),(867,507),
                 (900,540),(900,631),(1042,773),(1169,773)]),
        (blue, [(116,282),(246,412),(353,412),(440,499),(653,712),(854,712),
                (950,808),(1169,808)]),
        (red, [(96,698),(185,609),(330,609),(440,499),(624,499),
               (736,387),(918,387),(1031,274),(1169,274)]),
    ]
    for color, points in routes:
        draw.line(points, fill=(221, 213, 177), width=19, joint='curve')
        draw.line(points, fill=color, width=13, joint='curve')
        for x, y in (points[0], points[-1]):
            _disk(draw, x, y, 8, color)
    stops = [
        (185,609,red),(330,609,red),(535,499,red),(736,387,red),(832,387,red),
        (976,329,red),(1104,274,red),(198,364,blue),(302,412,blue),(537,596,blue),
        (720,712,blue),(844,712,blue),(950,808,blue),(1103,808,blue),
        (174,494,ochre),(318,443,ochre),(487,386,ochre),(769,507,ochre),
        (900,631,ochre),(983,714,ochre),(1099,773,ochre),
    ]
    for x, y, color in stops:
        _disk(draw, x, y, 8, field, color, 4)
    _disk(draw, 440,499,13, field, ink, 4)
    _disk(draw, 440,499,6, ink)
    # Parallel punch lines and a ring mark the current stop on the red line.
    _disk(draw, 185,609,16, field, red, 4)
    _disk(draw, 185,609,7, red)
    draw.polygon([(185,588),(175,573),(195,573)], fill=red)
    main_stops = [((169,644),'零号站','STATION ZERO'),((330,637),'暗河','DARK RIVER'),
                  ((427,426),'中央公园','CENTRAL PARK'),((747,316),'大剧院','GRAND THEATRE'),
                  ((942,600),'人民广场','PEOPLE’S SQUARE'),((789,791),'火车站','')]
    draw.line((901,806,930,806),fill=faint,width=2)
    for (x,y), zh, en in main_stops:
        _print_text(draw,(x,y),zh,34, red if zh == '零号站' else ink, stroke=1)
        if en:
            _print_text(draw,(x+1,y+39),en,12,ink)
    small_stops = [((209,323),'西水厂'),((285,372),'东井'),((148,460),'西关'),
                   ((485,350),'档案馆'),((817,405),'书局'),((1065,293),'东车辆段'),
                   ((547,558),'钟楼'),((728,668),'南码头'),((1090,731),'仓库区')]
    for xy, label in small_stops:
        _print_text(draw,xy,label,21,(73,83,70),'light')
    # North arrow and survey coordinates, confined to unused areas of the map.
    draw.polygon(((1148,395),(1136,436),(1148,426),(1160,436)), fill=ink)
    draw.polygon(((1148,400),(1148,423),(1156,430)), fill=field)
    _print_text(draw,(1148,369),'N',16,ink,anchor='mt')
    for x in range(57,1215,13):
        draw.line((x,847,x,841 if (x-57)%65 == 0 else 844),fill=faint,width=1)

    legend = [(red,'01','零号专线'),(blue,'02','暗河支线'),(ochre,'03','环城线')]
    for i,(color,num,title) in enumerate(legend):
        xx=56+i*259
        draw.rounded_rectangle((xx,871,xx+55,910),radius=5,fill=color)
        _print_text(draw,(xx+27,891),num,24,(235,222,184),anchor='mm')
        _print_text(draw,(xx+68,878),title,25,ink)
    _disk(draw,872,889,12,field,ink,3)
    _disk(draw,872,889,5,ink)
    _print_text(draw,(897,878),'换乘站',23,ink)
    _disk(draw,1035,889,13,field,red,3)
    _disk(draw,1035,889,6,red)
    _print_text(draw,(1061,878),'本站位置',23,ink)
    draw.line((54,930,1213,930),fill=faint,width=2)
    _print_text(draw,(55,949),'此图仅示线路及换乘关系，实际运行以车站通告为准。',20,ink,'light')
    _print_text(draw,(1214,951),'运输科制图    /    第三版',18,ink,'light',anchor='rt')


def _locomotive(draw):
    """Draw a two-ink relief illustration with the tracks receding towards the right."""
    dark, mid, light = (48,56,51), (100,106,86), (177,169,134)
    def polygon(points, fill, edge=None):
        draw.polygon(points, fill=fill)
        if edge:
            draw.line([*points,points[0]], fill=edge,width=3,joint='curve')
    def ellipse(box, fill, edge=None, width=2):
        draw.ellipse(box,fill=fill,outline=edge,width=width)
    # Etched smoke and industrial sheds sit behind the sharp silhouette.
    for n in range(14):
        x0 = 1530 + n * 3
        y0 = 543 - n % 3
        pts=[(x0,y0),(x0-16,524-n//2),(x0-36,520-n),
             (x0-67,523-n),(x0-103,511-n//2),(x0-153,513-n//2)]
        draw.line(pts,fill=(146+n,147+n,123+n),width=2)
    for xx, yy in [(1357,634),(1429,638),(1892,598),(1954,603)]:
        polygon([(xx,yy),(xx+30,yy-14),(xx+65,yy),(xx+65,yy+50),(xx,yy+57)],(153,153,126))
        for a in range(6,59,11):
            draw.line((xx+a,yy+8,xx+a,yy+41),fill=(137,140,116),width=2)
    for xx, yy, hh in [(1389,640,51),(1438,643,35),(1942,603,35)]:
        draw.rectangle((xx,yy-hh,xx+7,yy), fill=(142,145,119))
    # Two converging steel rails and transverse sleepers.
    for k in range(22):
        t = k / 21
        x = 1376 + 660 * t
        y = 797 - 144 * t
        draw.line((x-52,y-9,x+26*(1-t)+6,y+9),fill=mid,width=3 if k < 12 else 2)
    for off in (0,34):
        draw.line([(1334,793+off),(1681,719+off*.65),(2006,652+off*.26)],fill=dark,width=4)
    # Tender coal, upper well and its wheel trucks.
    polygon([(1829,615),(1942,590),(1986,594),(1987,635),(1849,673)],dark)
    polygon([(1829,615),(1942,590),(1986,594),(1862,626)],mid,dark)
    polygon([(1847,611),(1857,603),(1868,606),(1881,596),(1897,598),(1911,589),
             (1935,588),(1957,595),(1861,619)],dark)
    for x,y in [(1873,659),(1892,654),(1951,639),(1970,634)]:
        ellipse((x-9,y-10,x+9,y+12),dark,mid)
    draw.line((1864,637,1979,609),fill=light,width=2)
    for k in range(9):
        x,y=1870+12*k,633-3*k
        _disk(draw,x,y,1,light)
    # Driving wheels are foreshortened toward the rear. Repeated spoke angles
    # are clocked independently to avoid one mechanical stencil repeating.
    for i,(cx,cy,r) in enumerate([(1544,724,31),(1611,706,30),(1675,692,29),(1736,678,27),
                                   (1799,663,22),(1832,655,20)]):
        rx=int(.82*r)
        ellipse((cx-rx-2,cy-r-2,cx+rx+2,cy+r+2),dark)
        ellipse((cx-rx+3,cy-r+3,cx+rx-3,cy+r-3),mid)
        ellipse((cx-rx+6,cy-r+6,cx+rx-6,cy+r-6),dark)
        for j in range(10):
            a=j*math.tau/10+i*.13
            draw.line((cx,cy,cx+math.cos(a)*(rx-5),cy+math.sin(a)*(r-5)), fill=light,width=2)
        _disk(draw,cx,cy,5,mid)
    # Far and near walls of the cab, with actual open window silhouettes.
    polygon([(1733,589),(1771,566),(1833,554),(1836,633),(1755,658)],mid,dark)
    polygon([(1776,578),(1828,566),(1827,602),(1777,615)],dark)
    for x0,y0 in [(1781,582),(1806,576)]:
        polygon([(x0,y0),(x0+16,y0-4),(x0+16,y0+19),(x0,y0+24)],light)
    polygon([(1725,565),(1748,550),(1820,534),(1849,547),(1849,556),(1767,579)],dark)
    draw.line((1750,552,1821,537,1841,545),fill=light,width=3)
    # Boiler runs from the full round smokebox door into the firebox at right.
    polygon([(1504,584),(1727,548),(1757,553),(1770,576),(1764,625),
             (1731,646),(1529,701),(1496,675)],dark)
    polygon([(1510,591),(1722,555),(1745,558),(1758,572),(1533,623)],mid)
    for i in range(8):
        draw.line((1560,595+i*3,1740,558+i*2),fill=(128-i*4,130-i*4,109-i*4),width=1)
    for xx,yy in [(1570,580),(1630,568),(1691,557)]:
        draw.line([(xx,yy),(xx+18,yy+5),(xx+29,yy+24),(xx+26,yy+77)],fill=light,width=3)
        draw.line([(xx+5,yy),(xx+22,yy+6),(xx+32,yy+24),(xx+29,yy+75)],fill=dark,width=3)
    # Steam dome, safety valve and tapered chimney.
    polygon([(1620,572),(1623,562),(1623,549),(1628,540),(1639,536),(1651,539),
             (1659,545),(1659,554),(1665,560)],dark)
    draw.line([(1627,554),(1629,546),(1640,541)],fill=light,width=2)
    draw.line((1703,554,1703,541),fill=dark,width=7)
    draw.line((1698,539,1709,538),fill=mid,width=4)
    polygon([(1536,586),(1537,579),(1534,578),(1534,559),(1523,548),
             (1522,540),(1556,535),(1560,541),(1559,548),(1552,557),
             (1554,573),(1560,578)],dark)
    ellipse((1522,534,1558,543),mid,dark)
    draw.line((1540,557,1543,576),fill=mid,width=3)
    # Cast circular front door, dogs, hinges, number plate, and crown lamp.
    ellipse((1463,579,1547,701),dark,mid,4)
    ellipse((1470,587,1541,694),mid,dark,3)
    ellipse((1476,594,1537,687),dark,light,2)
    for i in range(10):
        a=math.tau*i/10
        _disk(draw,1507+29*math.cos(a),640+44*math.sin(a),2,light)
    draw.line((1474,620,1489,618),fill=mid,width=5)
    draw.line((1475,663,1491,660),fill=mid,width=5)
    draw.rounded_rectangle((1488,628,1525,649),radius=3,fill=mid,outline=light)
    _print_text(draw,(1506,639),'07',15,dark,anchor='mm',stroke=1)
    ellipse((1483,567,1504,591),dark,mid,3)
    ellipse((1488,572,1499,586),light)
    # Running board and steel side rods, plus a near guard and slatted pilot.
    polygon([(1482,696),(1767,623),(1837,612),(1845,622),(1508,713)],dark)
    draw.line((1512,700,1834,617),fill=light,width=3)
    for i in range(16):
        x = 1534 + i * 17
        y = 695 - i * 4.4
        _disk(draw,x,y,2,mid)
    draw.line((1543,735,1675,686,1738,685),fill=dark,width=9,joint='curve')
    draw.line((1543,735,1675,686,1738,685),fill=light,width=4,joint='curve')
    for xx,yy in [(1543,735),(1611,710),(1675,686),(1738,685)]:
        _disk(draw,xx,yy,4,mid)
    polygon([(1445,696),(1508,705),(1520,715),(1443,709)],mid,dark)
    polygon([(1446,714),(1506,720),(1510,743),(1412,770)],dark)
    for q in range(1,9):
        draw.line((1444+q*7,713+q,1418+q*10,764-q*2),fill=light,width=2)
    draw.line((1408,771,1517,744),fill=mid,width=4)
    # Dark-handled rails follow the boiler and the buffers have rounded ends.
    draw.line((1537,647,1748,594,1752,605),fill=dark,width=6)
    draw.line((1537,645,1748,592),fill=light,width=2)
    for xx,yy in [(1439,704),(1499,714)]:
        ellipse((xx-7,yy-5,xx+6,yy+7),dark,mid)


def _notice_print(paper):
    draw=ImageDraw.Draw(paper)
    ink = (53, 61, 53)
    red = (138, 60, 40)
    muted = (123, 120, 96)
    draw.rectangle((1280,0,2047,1023),fill=(201,190,152))
    draw.rectangle((1303,24,2020,999),outline=ink,width=4)
    draw.rectangle((1312,33,2011,990),outline=muted,width=1)
    draw.rectangle((1329,51,1993,108),fill=ink)
    _print_text(draw,(1345,67),'站台卫生公约',27,(218,205,167),stroke=1)
    _print_text(draw,(1977,74),'旅客须知    第 04 号',20,(218,205,167),'light',anchor='rt')
    _print_text(draw,(1343,135),'地下铁道  /  公益招贴',24,ink)
    draw.line((1343,178,1978,178),fill=muted,width=2)
    _print_text(draw,(1337,211),'保持站台清洁',100,ink,stroke=2)
    _print_text(draw,(1341,340),'禁止丢弃杂物',76,red,stroke=1)
    draw.line((1344,447,1977,447),fill=ink,width=4)
    _print_text(draw,(1344,466),'公共秩序，人人维护。',23,ink,'light')
    _locomotive(draw)
    _print_text(draw,(1967,769),'图版 07    蒸汽机车',17,ink,'light',anchor='rt')
    draw.line((1343,821,1976,821),fill=ink,width=3)
    draw.rectangle((1342,842,1977,913),outline=red,width=3)
    _print_text(draw,(1659,876),'B2 零号专线 · 暂停运营',47,red,anchor='mm',stroke=1)
    _print_text(draw,(1343,942),'地下铁道运营管理处  宣',20,ink)
    _print_text(draw,(1977,945),'印制  〔七九〕  字 06',16,ink,'light',anchor='rt')


def _paper_noise(rng, cell, width=2048, height=1024):
    rows,cols=max(2,math.ceil(height/cell)),max(2,math.ceil(width/cell))
    coarse=rng.integers(0,256,size=(rows,cols),dtype=np.uint8)
    tex=Image.fromarray(coarse).resize((width,height),Image.Resampling.BICUBIC)
    return np.asarray(tex,dtype=np.float32)/255


def _distress_print(image, rng):
    w,h=image.size
    x=np.arange(w,dtype=np.float32)[None,:]
    y=np.arange(h,dtype=np.float32)[:,None]
    cloud=_paper_noise(rng,166)
    coarse=_paper_noise(rng,39)
    micro=_paper_noise(rng,4)
    speck=rng.standard_normal((h,w),dtype=np.float32)
    # Pigment is missing first on raised fibers. The three lithographic inks
    # share the physical paper grain and all losses reveal the local pulp hue.
    sheet=np.asarray(image,dtype=np.float32)
    pulp=np.where((x<1270)[:,:,None],np.array((216,208,169),dtype=np.float32),
                  np.array((205,193,155),dtype=np.float32))
    pigment=np.clip((170-sheet.mean(axis=2))/107,0,1)
    broken=np.clip((micro-.51)*.39 + .035*speck,0,.29)*pigment
    pin=(speck>2.1)*(.12+.25*(micro>.60))*pigment
    sheet+=(pulp-sheet)*(broken+pin)[:,:,None]

    # Foxing develops around isolated damp spots and along former water levels.
    tide_axis=944+43*np.sin(x*.005)+59*(coarse-.5)+31*(micro-.5)
    d=y-tide_axis
    tide=np.exp(-np.maximum(-d,0)/64)*.40+np.exp(-np.abs(d)/4)*.23
    stain=tide*(.55+.8*cloud)
    for cx,cy,rx,ry,strength in [(38,324,130,109,.62),(741,26,258,71,.74),
                                   (1218,796,189,113,.45),(1612,40,281,86,.65),
                                   (1977,604,117,151,.65),(319,914,168,59,.39)]:
        radius=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)+.28*(coarse-.5)+.08*(micro-.5)
        stain+=strength*(.33*np.clip(1.3-radius,0,1)+.24*np.exp(-np.abs(radius-.80)*23))
    # Brown gravity streaks extend from failing seals. They taper and split.
    for cx,length,wide in [(37,322,7),(184,94,5),(702,114,5),(1182,236,9),
                           (1265,486,8),(1444,125,5),(1830,201,6),(2007,360,12)]:
        chase=cx+3*np.sin(y*.016+cx)+1.2*np.sin(y*.057)
        streak=np.exp(-np.abs(x-chase)/wide)*np.clip(1-y/length,0,1)
        stain+=streak*.37
    mold=np.clip((coarse-.61)*2,0,1)*np.clip((micro-.42)*1.3,0,1)
    stain+=mold*.40
    sheet-=(stain[:,:,None]*np.array([37,45,41],dtype=np.float32))
    grain=(cloud-.5)*15+(coarse-.5)*10+(micro-.5)*9+speck*2.8
    sheet+=grain[:,:,None]

    # Folds have a worn peak between narrow shadow and light bands.
    fold=np.zeros((h,w),dtype=np.float32)
    for pos,slope,width in [(625,.008,1.45),(1715,-.004,1.8)]:
        ridge=x-pos-y*slope-.9*np.sin(y*.017)
        fold+=(-np.exp(-np.abs(ridge+2.4)/width)*13+np.exp(-np.abs(ridge-.5)/width)*15)
    ridge=y-558+x*.002-1.9*np.sin(x*.013)
    fold+=(-np.exp(-np.abs(ridge+2)/1.6)*9+np.exp(-np.abs(ridge-.6)/1.4)*10)
    sheet+=fold[:,:,None]*(.56+.68*micro[:,:,None])

    # Ragged pulp reveals the dark galvanized backing at the paper seam, with
    # thumb-size missing corners and a bright feather of raw cellulose.
    weave=(coarse-.5)*11+(micro-.5)*3+speck*.34
    edge_l=np.minimum(np.minimum(x-6,1268-x),np.minimum(y-6,1017-y))
    edge_l=np.minimum(edge_l,(x-2)*.83+(y-7)-51)
    edge_l=np.minimum(edge_l,(1268-x)*1.12+(y-7)-80)
    edge_l=np.minimum(edge_l,(1268-x)*.64+(1017-y)-95)
    edge_l=np.minimum(edge_l,(x-2)*1.08+(1017-y)-21)
    edge_r=np.minimum(np.minimum(x-1277,2040-x),np.minimum(y-7,1018-y))
    edge_r=np.minimum(edge_r,(2041-x)*.73+(y-7)-55)
    edge_r=np.minimum(edge_r,(2041-x)*.74+(1018-y)-75)
    edge_r=np.minimum(edge_r,(x-1276)*.93+(1018-y)-43)
    edge=np.maximum(edge_l,edge_r)+weave
    worn=np.clip(1-edge/25,0,1)*.3
    sheet=sheet*(1-worn[:,:,None])+np.array([131,111,78])*worn[:,:,None]
    fiber=np.clip((4-np.abs(edge-2.1))/4,0,1)*(.47+.5*micro)
    sheet+=(np.array([216,195,151])-sheet)*fiber[:,:,None]
    backing=38+13*cloud+19*micro+speck*2.5-9*np.exp(-np.abs(edge+4)/5)
    exposed=np.clip(.5-edge,0,1)
    sheet+=(backing[:,:,None]*np.array([.84,.88,.82])-sheet)*exposed[:,:,None]

    albedo=np.uint8(np.clip(sheet,0,255))
    roughness=201+(cloud-.5)*16+(micro-.5)*14+np.maximum(fold,0)*.33
    roughness+=stain*16-pigment*12+speck*2.2
    roughness+=(148+21*coarse-roughness)*exposed
    return albedo,np.uint8(np.clip(roughness,0,255))


def generate_poster(out_dir):
    out_dir=Path(out_dir)
    out_dir.mkdir(parents=True,exist_ok=True)
    paper=Image.new('RGB',(2048,1024),(214,207,175))
    _map_print(paper)
    _notice_print(paper)
    albedo,roughness=_distress_print(paper,np.random.default_rng(90541))
    Image.fromarray(albedo).save(out_dir/'poster_basecolor.png')
    Image.fromarray(roughness).save(out_dir/'poster_roughness.png')

    # A tubular source has a near-uniform centre section, rounded falloff at
    # its ends, and no transmitted light behind the failed right-hand ballast.
    x=np.arange(2048,dtype=np.float32)[None,:]
    y=np.arange(1024,dtype=np.float32)[:,None]
    end=np.maximum(np.maximum(164-x,x-731),0)
    exposure=.62*np.exp(-(end/225)**2-(y/416)**1.24)*np.clip((1024-x)/190,0,1)
    emission=albedo*exposure[:,:,None]*np.array([.97,1,.91],dtype=np.float32)
    Image.fromarray(np.uint8(np.clip(emission,0,255))).save(out_dir/'poster_emission.png')


def _surface_field(rng, shape, cells):
    """Smooth periodic noise, wrapping the samples before cubic interpolation."""
    gy, gx = cells
    h, w = shape
    samples = rng.random((gy, gx), dtype=np.float32)
    padded = Image.fromarray(np.pad(samples, 2, mode="wrap"))
    return np.asarray(padded.resize((w, h), Image.Resampling.BICUBIC,
                                     box=(2, 2, gx + 2, gy + 2)))


def _surface_ramp(values, low, high):
    t = np.clip((values - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def _surface_u8(values):
    return np.rint(np.clip(values, 0, 255)).astype(np.uint8)


def _surface_tint(rgb, color, amount):
    return rgb * (1 - amount[..., None]) + np.asarray(color, dtype=np.float32) * amount[..., None]


def _surface_normal(height):
    # Image rows increase down while tangent V increases up (OpenGL/glTF).
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * -0.5
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5
    unit_z = 127.5 / np.sqrt(1 + dx * dx + dy * dy)
    return Image.fromarray(_surface_u8(np.stack((127.5 + dx * unit_z,
                                                 127.5 + dy * unit_z,
                                                 127.5 + unit_z), axis=-1)))


def _steel_scrapes(size, rng):
    """Small, directional tool scrapes dragged through the blackened finish."""
    field = Image.new("L", (size, size))
    draw = ImageDraw.Draw(field)
    for _ in range(170):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        angle = rng.uniform(-0.85, 0.85)
        stroke_count = rng.choices((1, 2, 4, 6), weights=(0.5, 0.25, 0.18, 0.07))[0]
        spacing = rng.uniform(0.8, 3.1)
        length = rng.uniform(3, 33) * (1 if stroke_count > 1 else rng.uniform(0.6, 2.3))
        for n in range(stroke_count):
            t = length * rng.uniform(0.45, 1)
            xx = x + rng.uniform(-4, 4)
            yy = y + n * spacing
            coords = [(xx, yy),
                      (xx + t * 0.45 * math.cos(angle), yy + t * 0.45 * math.sin(angle) + rng.uniform(-0.65, 0.65)),
                      (xx + t * math.cos(angle), yy + t * math.sin(angle))]
            value = rng.randint(65, 220)
            # Stroke ends that cross a tile seam continue on the opposite edge.
            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    draw.line([(round(px + ox), round(py + oy)) for px, py in coords], fill=value)
    return np.asarray(field, dtype=np.float32) / 255


def _generate_steel(out_dir):
    size = 1024
    rng = np.random.default_rng(90631)
    shape = (size, size)
    broad = _surface_field(rng, shape, (6, 6))
    clouds = _surface_field(rng, shape, (30, 30))
    flecks = _surface_field(rng, shape, (153, 153))
    drag = _surface_field(rng, shape, (256, 14))
    grit = rng.random(shape, dtype=np.float32)
    film = 0.36 * broad + 0.29 * clouds + 0.23 * flecks + 0.12 * grit
    bare_rim = _surface_ramp(film, 0.635, 0.67)
    rust = _surface_ramp(film, 0.672, 0.715)
    scale = _surface_ramp(film, 0.71, 0.82)
    scrapes = _steel_scrapes(size, random.Random(9055))
    polish = _surface_ramp(0.36 * broad + 0.5 * drag + 0.14 * grit, 0.6, 0.82)
    temper = 12 * (broad - 0.5) + 15 * (clouds - 0.5) + 11 * (drag - 0.5) + 8 * (grit - 0.5)

    rgb = np.array([53, 58, 60], dtype=np.float32) + temper[..., None]
    rgb = _surface_tint(rgb, (81, 86, 86), 0.45 * polish)
    rgb = _surface_tint(rgb, (103, 101, 90), 0.71 * bare_rim)
    rgb = _surface_tint(rgb, (79, 54, 42), rust)
    rgb = _surface_tint(rgb, (120, 80, 52), scale * (0.55 * clouds + 0.45 * grit))
    rgb = _surface_tint(rgb, (137, 138, 127), scrapes * (0.34 + 0.58 * flecks))
    roughness = 139 + 26 * clouds + 26 * grit - 28 * polish + 52 * rust - 56 * scrapes
    metallic = 194 + 25 * broad + 30 * bare_rim - 208 * rust + 33 * scrapes
    height = 0.16 * grit + 0.17 * drag + 0.10 * flecks + rust * (0.29 + 1.35 * grit) - 0.80 * scrapes
    Image.fromarray(_surface_u8(rgb)).save(out_dir / "steel_basecolor.png")
    Image.fromarray(_surface_u8(roughness)).save(out_dir / "steel_roughness.png")
    Image.fromarray(_surface_u8(metallic)).save(out_dir / "steel_metallic.png")
    _surface_normal(height).save(out_dir / "steel_normal.png")


def _fracture_mask(w, h, rng):
    """Propagate primary fissures outwards, then join neighbouring spokes along stress rings."""
    ss = 3
    img = Image.new("L", (w * ss, h * ss))
    d = ImageDraw.Draw(img)
    cx, cy = w * 0.827, h * 0.204

    def stroke(points, width, value):
        d.line([(round(x * ss), round(y * ss)) for x, y in points],
               width=max(1, round(width * ss)), fill=value)

    def vector(a):
        return math.cos(a), math.sin(a)

    rays = []
    spoke_count = 14
    for i in range(spoke_count):
        ang = math.tau * (i + rng.uniform(-0.28, 0.28)) / spoke_count
        rings = [(cx, cy)]
        previous = 0
        drift = rng.uniform(-0.13, 0.13)
        for nominal in (7, 20, 41, 76, 120, 180, rng.uniform(235, 410)):
            dist = nominal * rng.uniform(0.87, 1.13)
            dx, dy = vector(ang + drift * math.log1p(dist / 35) + rng.uniform(-0.06, 0.06))
            x, y = cx + dist * dx, cy + dist * dy
            px, py = rings[-1]
            width = min(1.9, max(0.4, 1.9 - previous / 150)) * rng.uniform(0.76, 1.24)
            value = int(rng.uniform(0.77, 1) * (243 - min(115, previous * 0.52)))
            bend = rng.uniform(-0.045, 0.045) * (dist - previous)
            mid = ((px + x) * 0.5 - dy * bend, (py + y) * 0.5 + dx * bend)
            stroke([(px, py), mid, (x, y)], width, value)
            # A short branch occasionally escapes the stress ring.
            if 40 < dist < 220 and rng.random() < 0.42:
                bx, by = vector(ang + rng.choice((-1, 1)) * rng.uniform(0.36, 0.70))
                reach = rng.uniform(12, 47)
                stroke([mid, (mid[0] + reach * bx, mid[1] + reach * by)],
                       0.52, rng.randint(76, 157))
            rings.append((x, y))
            previous = dist
        rays.append(rings)

    for i, points in enumerate(rays):
        adjacent = rays[(i + 1) % spoke_count]
        for level, probability in enumerate((1, 0.94, 0.79, 0.53, 0.31, 0.11), 1):
            if rng.random() > probability:
                continue
            left, right = points[level], adjacent[level]
            mid = tuple((left[k] + right[k]) * 0.5 for k in (0, 1))
            # Slightly inward facets, with offset joints and missing outer arcs.
            a = rng.uniform(0.035, 0.12)
            mid = (mid[0] * (1 - a) + cx * a, mid[1] * (1 - a) + cy * a)
            stroke([left, mid, right], rng.uniform(0.82, 1.52) * (1 - level * 0.05),
                   rng.randint(147, 235) - level * 6)

    # Crumbs of laminated glass surround the bruise; flat facets catch the light
    # in different directions without making a solid white hole.
    for _ in range(105):
        theta = rng.uniform(0, math.tau)
        radius = min(rng.expovariate(1 / 9), 31)
        x = cx + math.cos(theta) * radius
        y = cy + 0.78 * math.sin(theta) * radius
        size = rng.uniform(0.55, 2.0)
        shards = [(x, y), (x + size, y - size * 0.7), (x + size * 2.8, y + size * 0.2)]
        d.polygon([(round(px * ss), round(py * ss)) for px, py in shards], fill=rng.randint(110, 253))
    for _ in range(95):
        a, radius = rng.uniform(0, math.tau), min(rng.expovariate(1 / 6), 29)
        dx, dy = vector(a)
        x, y = cx + dx * radius, cy + dy * radius
        stroke([(x, y), (x + dx * rng.uniform(0.8, 2.7), y + dy * rng.uniform(0.8, 2.7))],
               rng.uniform(0.45, 1.5), rng.randint(120, 252))
    return np.asarray(img.resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32) / 255


def _glass_handling_marks(xx, yy):
    """Partially wiped finger pads near the right service edge, with broken ridges."""
    marks = np.zeros((yy.shape[0], xx.shape[1]), dtype=np.float32)
    for cx, cy, angle, width, length in [(0.917, 0.64, 0.37, 16, 29),
                                        (0.933, 0.596, 0.21, 16, 29),
                                        (0.952, 0.57, 0.04, 15, 27),
                                        (0.972, 0.589, -0.14, 13, 26),
                                        (0.868, 0.72, -0.57, 19, 32)]:
        x, y = xx - cx * xx.shape[1], yy - cy * yy.shape[0]
        dx = (x * math.cos(angle) - y * math.sin(angle)) / width
        dy = (x * math.sin(angle) + y * math.cos(angle)) / length
        envelope = np.exp(-1.4 * (dx**2 + dy**2))
        ridges = np.sqrt((dx * 0.83 + 0.12 * np.sin(dy * 3))**2 + (dy + 0.43)**2)
        marks += envelope * (0.48 + 0.52 * np.sin(35 * ridges))
    return np.minimum(marks, 1)


def _generate_glass(out_dir):
    w, h = 2048, 1024
    shape = (h, w)
    rng = np.random.default_rng(90143)
    xx = np.arange(w, dtype=np.float32)[None, :]
    yy = np.arange(h, dtype=np.float32)[:, None]
    clouds = _surface_field(rng, shape, (10, 20))
    speck = _surface_field(rng, shape, (190, 380))
    trail = _surface_field(rng, shape, (7, 240))
    grit = rng.random(shape, dtype=np.float32)
    distance = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    rim = np.exp(-distance / (11 + 20 * clouds))
    runnels = _surface_ramp(0.80 * trail + 0.20 * speck, 0.64, 0.88) * np.exp(-yy / 258)
    # Broad sweeping arcs break up reflected highlights on the otherwise smooth centre.
    sweep_radius = np.sqrt((xx - 865)**2 + ((yy - 1145) * 0.87)**2)
    sweep = np.exp(-((sweep_radius - 746) / 52)**2)
    wipe = sweep * (0.3 + 0.45 * np.sin(0.18 * sweep_radius + 14 * clouds)**2 + 0.25 * speck)
    touch = _glass_handling_marks(xx, yy) * (0.4 + 0.6 * speck)
    dust = np.clip(0.65 * rim + 0.31 * runnels + 0.12 * wipe + 0.20 * touch, 0, 1)
    crack = _fracture_mask(w, h, random.Random(90307))
    # A faint second, offset dark edge gives individual fissures thickness at grazing light.
    shadow = np.roll(np.roll(crack, 1, axis=0), 1, axis=1) * (1 - crack)
    glass = np.array([90, 106, 102], dtype=np.float32) + (7 * clouds + 3 * speck)[..., None]
    glass = _surface_tint(glass, (80, 76, 62), dust)
    glass = _surface_tint(glass, (38, 47, 46), shadow * 0.86)
    glass = _surface_tint(glass, (225, 228, 214), crack**0.65)
    alpha = 6 + 6 * clouds + 6 * speck + 67 * dust + 12 * touch + 200 * crack + 104 * shadow
    roughness = 27 + 16 * clouds + 8 * speck + 108 * dust + 44 * touch + 33 * wipe + 143 * crack
    height = 0.035 * grit + 0.12 * dust * speck + 0.08 * touch - 1.25 * crack + 0.48 * shadow
    alpha = _surface_u8(alpha)
    Image.fromarray(np.dstack((_surface_u8(glass), alpha))).save(out_dir / "glass_basecolor.png")
    Image.fromarray(alpha).save(out_dir / "glass_alpha.png")
    Image.fromarray(_surface_u8(roughness)).save(out_dir / "glass_roughness.png")
    _surface_normal(height).save(out_dir / "glass_normal.png")


def generate_surfaces(out_dir):
    _generate_steel(out_dir)
    _generate_glass(out_dir)


def verify_maps(directory):
    """Check PNG integrity, then decompress the pixels and verify the material contract."""
    families = {
        "steel": ((1024, 1024), {"basecolor": "RGB", "metallic": "L", "roughness": "L", "normal": "RGB"}),
        "poster": ((2048, 1024), {"basecolor": "RGB", "emission": "RGB", "roughness": "L"}),
        "glass": ((2048, 1024), {"basecolor": "RGBA", "alpha": "L", "roughness": "L", "normal": "RGB"}),
    }
    files = []
    for family, (size, channels) in families.items():
        for channel, mode in channels.items():
            path = directory / f"{family}_{channel}.png"
            with Image.open(path) as png:
                if (png.format, png.size, png.mode) != ("PNG", size, mode):
                    raise ValueError(f"Unexpected format, size or channels in {path}")
                png.verify()
            with Image.open(path) as png:
                png.load()
            files.append(path)
    with Image.open(directory / "glass_basecolor.png") as glass, Image.open(directory / "glass_alpha.png") as alpha:
        if glass.getchannel("A").tobytes() != alpha.tobytes():
            raise ValueError("Glass base colour and opacity mask are out of register")
    with Image.open(directory / "poster_emission.png") as light:
        left = light.crop((0, 0, 1024, 1024))
        right = light.crop((1024, 0, 2048, 1024))
        if left.getbbox() is None or right.getbbox() is not None:
            raise ValueError("Expected emission on the left half only")
    return files


def main():
    TEXTURES.mkdir(parents=True, exist_ok=True)
    # Finish and decode every map before replacing any of the current asset's PNGs.
    with TemporaryDirectory(dir=TEXTURES.parent, prefix=".c09-") as staging:
        directory = Path(staging)
        generate_poster(directory)
        generate_surfaces(directory)
        files = verify_maps(directory)
        for image in files:
            image.replace(TEXTURES / image.name)
    print(f"Generated and decoded {len(files)} PNGs in {TEXTURES}")


if __name__ == "__main__":
    main()
