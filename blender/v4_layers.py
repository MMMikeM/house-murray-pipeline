
import bpy, re
from mathutils import Vector
D=bpy.data
# Layer layout: parent -> children (collections). Objects are filed by classify().
LAYOUT={'Building':['Slab - Ground floor','Slab - First floor','Slab - Roof','Walls - Ground floor','Walls - First floor',
                    'Walls - Roof and stair tower','Render skins','Ceilings and bulkheads','Stairs','Skirting','Balcony','Windows and doors']}
ALIAS={'FF Structure':'Walls - First floor','GF Structure':'Walls - Ground floor','DV2 Structure':'Walls - Ground floor','Roof (ΚΑΤΟΨΗ ΟΡΟΦΗΣ)':'Walls - Roof and stair tower'}
HEADS={'V4 Hall Cupboard Head','V4 Living Door Head'}
SLABS={'Floor Slab':'Slab - Ground floor','Floor Slab South Extension':'Slab - Ground floor','FF Slab':'Slab - First floor',
       'V4 Entrance Canopy':'Slab - First floor','Roof Slab':'Slab - Roof','Roof Slab Stair Infill':'Slab - Roof'}
NO_TOUCH=('Removed - site cleanup (hidden)','Retired (hidden)','Helpers (hidden)','Structural Columns (locked)','Structural Beams (locked)')
def _zc(o):
    c=[o.matrix_world@Vector(v) for v in o.bound_box]; return (min(v.z for v in c)+max(v.z for v in c))/2
def _floor_walls(o):
    z=_zc(o); return 'Walls - Ground floor' if z<3.1 else ('Walls - First floor' if z<6.45 else 'Walls - Roof and stair tower')
def classify(o):
    """Which layer an object belongs in, or None to leave it where it is."""
    if o.type not in ('MESH','CURVE'): return None
    n=o.name
    if n.startswith('KL '): return None
    if '(GH7 original)' in n: return 'Retired (hidden)' if o.hide_render else None
    if 'Skin' in n and n.startswith('V4 ') and 'Porch' not in n and 'Door' not in n: return 'Render skins'
    if n in HEADS or 'Bulkhead' in n or re.search(r'\bCeiling\b',n) and 'Light' not in n and 'Lamp' not in n: return 'Ceilings and bulkheads'
    if 'Skirting' in n: return 'Skirting'
    if 'Balcony' in n and ('Balustrade' in n or 'Slat' in n): return 'Balcony'
    if re.match(r'(Alt Tread|Landing (Rail|Riser)|Stair (Balustrade|Handrails)|FF Stair|Stairs$|FF Stairs$)',n): return 'Stairs'
    if n in SLABS: return SLABS[n]
    if n.startswith('Stair CW Band') or 'Build-out' in n or n.startswith('Roof Parapets'): return 'Walls - Roof and stair tower'
    mats=[m.name for m in o.data.materials if m]
    if 'Render White' in mats and re.search(r'\bWalls?\b|Infill',n) and not re.search(r'Porch|Cabinet|Mirror|Boundary|Opt ',n): return _floor_walls(o)
    return None
def ensure_layers():
    sc=bpy.context.scene
    for parent,kids in LAYOUT.items():
        p=D.collections.get(parent) or D.collections.new(parent)
        if p.name not in sc.collection.children: sc.collection.children.link(p)
        for k in kids:
            c=D.collections.get(k) or D.collections.new(k)
            if c.name not in p.children: p.children.link(c)
def layer(n):
    n=ALIAS.get(n,n); c=D.collections.get(n)
    if c is None: ensure_layers(); c=D.collections.get(n) or D.collections['Building']
    return c
def file_object(o):
    """Move o into the layer classify() picks. Keeps the object's own hide flags. Returns layer name or None."""
    t=classify(o)
    if not t: return None
    tc=layer(t)
    if any(c.name in NO_TOUCH for c in o.users_collection) and t!='Retired (hidden)': return None
    if tc.name not in [c.name for c in o.users_collection]: tc.objects.link(o)
    for c in list(o.users_collection):
        if c.name!=tc.name: c.objects.unlink(o)
    return tc.name
DISSOLVE=('GF Structure','FF Structure','DV2 Structure','Roof (ΚΑΤΟΨΗ ΟΡΟΦΗΣ)')
def _coll_visible():
    vis={}
    def walk(lc,ok):
        ok=ok and not lc.exclude and not lc.collection.hide_render
        vis[lc.collection.name]=ok
        for ch in lc.children: walk(ch,ok)
    walk(bpy.context.view_layer.layer_collection,True); return vis
def organise(dry=True):
    ensure_layers() if not dry else None
    moves={}; vis=_coll_visible()
    for o in list(D.objects):
        t=classify(o)
        if not t: continue
        cur=[c.name for c in o.users_collection]
        if t!='Retired (hidden)' and not any(vis.get(c,True) for c in cur): continue   # lives only in hidden/excluded collections: leave it
        if o.hide_render and not any(c in DISSOLVE for c in cur): continue             # hidden spare parts stay put unless their collection is going
        if any(c in NO_TOUCH for c in cur) and t!='Retired (hidden)': continue
        if cur==[ALIAS.get(t,t)]: continue
        moves.setdefault(t,[]).append((o.name,cur[0] if cur else None,o.hide_render))
        if not dry: file_object(o)
    if not dry:
        b=D.collections['Building']; w=D.collections['Windows and doors']
        for cn in ('Structural Columns (locked)','Structural Beams (locked)'):
            c=D.collections.get(cn)
            if c and c.name not in b.children:
                for p in [p for p in D.collections if c.name in p.children]+([bpy.context.scene.collection] if c.name in bpy.context.scene.collection.children else []): p.children.unlink(c)
                b.children.link(c)
        for cn in ('GF Windows & Doors','DV2 Windows & Doors','FF Windows & Doors'):
            c=D.collections.get(cn)
            if c and c.name not in w.children:
                for p in [p for p in D.collections if c.name in p.children]+([bpy.context.scene.collection] if c.name in bpy.context.scene.collection.children else []): p.children.unlink(c)
                w.children.link(c)
        gone=[]
        for cn in DISSOLVE:
            c=D.collections.get(cn)
            if c and not c.objects and not c.children: D.collections.remove(c); gone.append(cn)
        moves['_removed_collections']=gone
    return moves
