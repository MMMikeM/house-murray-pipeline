"""Render booklet (A3 landscape, 4 views per page) built with PIL so the PDF stays small (JPEG pages).
usage: python3 booklet_pil.py <image dir> <out pdf>"""
import sys, os, matplotlib
from PIL import Image, ImageDraw, ImageFont
DATE = '07.12.2026'
FD = os.path.join(matplotlib.get_data_path(), 'fonts', 'ttf')
F = lambda size, bold=False: ImageFont.truetype(os.path.join(FD, 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'), size)
PW, PH = 3307, 2339
SECTIONS = [
    ('Outside', [('x_ne', 'From the north-east (street corner)'), ('x_front', 'Front door, wide'), ('x_porch_ne', 'Porch from the north-east, with the WC window'), ('x_gate', 'Car gate from the north street'), ('x_carport', 'Carport'),
                 ('x_south', 'South side and pool'), ('x_pool', 'Pool'), ('x_study', 'Office garden door and sliders'),
                 ('x_balc_e', 'Balcony, east slat screen'), ('x_aerial', 'Site from above')]),
    ('Kitchen and mudroom', [('k1', 'Kitchen, front'), ('k2', 'Kitchen from the back door'), ('k5', 'Kitchen from the stair'), ('k3', 'Kitchen looking back towards the dining'),
                             ('k6', 'Mudroom nook and back door')]),
    ('Living and dining', [('l1', 'Living from dining'), ('l4', 'Media wall from behind the couch'), ('d1', 'Dining'), ('l3', 'Bulkhead and dining'), ('l2', 'Living towards the kitchen')]),
    ('Hall and WC', [('h1', 'Hall from the front door'), ('h3', 'Hall doors'), ('h2', 'Hall from living'), ('h4', 'Hall from the office door'), ('w1', 'WC from the hall'), ('w2', 'WC, vanity side')]),
    ('Stairs', [('s1', 'Stairs from the ground floor'), ('s2', 'Half landing'), ('s3', 'Stairs at first floor'), ('s4', 'Landing balustrade and glazing')]),
    ('Office', [('o1', 'Office from the north-east'), ('o2', 'Office from the north-west'), ('o3', 'Office from the south-east'), ('o7', 'Gym corner and mirror, from the door'), ('o6', 'Office east wall'), ('o5', 'Curtain recess in the ceiling')]),
    ('First floor: landing, laundry, bedrooms', [('b4', 'Landing'), ('u1', 'Laundry from the door'), ('u2', 'Laundry, sink side'),
                                                 ('b3', "Kids' room"), ('b5', "Kids' room, wardrobe and door"), ('b1', 'Guest room'), ('b2', 'Guest room, wardrobe and door')]),
    ('Master suite', [('m1', 'Master bedroom'), ('m2', 'Walk-in, west run and en-suite doorway'), ('m3', 'Walk-in, east run'), ('m8', 'Walk-in from the window')]),
    ('Bathrooms (layout only, tiling to be decided)', [('m4', 'En-suite from the door'), ('m5', 'En-suite vanity'), ('m6', 'En-suite shower'), ('m7', 'En-suite north wall'),
                                                       ('f1', 'Family bathroom from the door'), ('f2', 'Family bathroom, bath'), ('f3', 'Family bathroom, shower')]),
]
FOOT = ('Views are for design intent. Furniture, planting, neighbours and light fittings are indicative. Bathroom tile colours and layouts are not decided: '
        'bathroom views show the room layout only.')


def main(imgdir, out):
    have = lambda sid: os.path.exists(os.path.join(imgdir, sid + '.jpg'))
    secs = [(n, [s for s in shots if have(s[0])]) for n, shots in SECTIONS]
    missing = [s[0] for n, shots in SECTIONS for s in shots if not have(s[0])]
    secs = [s for s in secs if s[1]]
    n_img = sum(len(s[1]) for s in secs)
    pages = []
    NUM = {}; k = 0
    for _n, _shots in secs:
        for _sid, _cap in _shots:
            k += 1; NUM[_sid] = k
    pg = Image.new('RGB', (PW, PH), 'white'); d = ImageDraw.Draw(pg)
    d.text((200, 230), 'House Murray, Geroskipou', font=F(120, True), fill='black')
    d.text((200, 400), f'Rendered views for M&T Group   |   first issue   |   {DATE}', font=F(46), fill='black')
    y = 600
    d.text((200, y), 'CONTENTS', font=F(40, True), fill='black'); y += 85
    page = 2
    for name, shots in secs:
        d.text((200, y), name, font=F(40), fill='black'); d.text((1700, y), f'page {page}', font=F(40), fill='black'); y += 72
        page += (len(shots) + 3) // 4
    y += 60
    d.text((200, y), f'{n_img} views. Read with: Floor plans (A-101, A-102), Elevations (A-201 to A-204), Joinery drawings (J-01 to J-18).', font=F(36), fill='black')
    import textwrap
    for k, ln in enumerate(textwrap.wrap(FOOT, 150)):
        d.text((200, PH - 190 + k * 45), ln, font=F(30), fill='#333')
    pages.append(pg)
    page = 2
    IW = int(PW * 0.46)
    for name, shots in secs:
        for i in range(0, len(shots), 4):
            pg = Image.new('RGB', (PW, PH), 'white'); d = ImageDraw.Draw(pg)
            d.text((100, 60), name, font=F(60, True), fill='black')
            d.text((PW - 160, 70), str(page), font=F(40), fill='black')
            for j, (sid, cap) in enumerate(shots[i:i + 4]):
                im = Image.open(os.path.join(imgdir, sid + '.jpg')).convert('RGB')
                ih = round(IW * im.height / im.width)
                im = im.resize((IW, ih), Image.LANCZOS)
                x = 100 + (j % 2) * int(PW * 0.48); top = 185 + (j // 2) * 1040
                pg.paste(im, (x, top))
                d.text((x, top + ih + 18), f'{NUM[sid]:02d}   {cap}', font=F(40, True), fill='black')
            d.text((100, PH - 70), FOOT, font=F(24), fill='#333')
            pages.append(pg); page += 1
    pages[0].save(out, save_all=True, append_images=pages[1:], resolution=200.0, quality=88)
    print('pages', len(pages), 'views', n_img, 'missing', missing, os.path.getsize(out) // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
