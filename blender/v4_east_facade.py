
import bpy, bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
D=bpy.data
GS=dict(fl='GF',y0=0.7,y1=3.2,z0=1.0,z1=1.9,mull=[1.533,2.367],tran=[])      # ground strip 2.5 x 0.9 at eye level
FS=dict(fl='FF',y0=0.7,y1=3.2,z0=4.85,z1=5.65,mull=[1.533,2.367],tran=[])    # upper strip 2.5 x 0.8 above the headboard
GT=dict(fl='GF',y0=2.95,y1=3.45,z0=0.10,z1=2.70,mull=[],tran=[1.405])         # ground narrow slot 0.5 x 2.6
FT=dict(fl='FF',y0=2.95,y1=3.45,z0=3.40,z1=6.00,mull=[],tran=[4.70])          # upper narrow slot 0.5 x 2.6
PW=dict(fl='GF',y0=2.23,y1=3.63,z0=0.90,z1=2.40,mull=[2.93],tran=[])           # office picture window 1.6 x 1.5, head on the 2.40 door line
PF=dict(fl='FF',y0=2.93,y1=3.63,z0=4.20,z1=5.70,mull=[],tran=[])              # guest room: one pane, same size as the office window's north sash
OPTS={'1':[GS,FS],'2':[GT,FT],'3':[GS,FT],'A2':[PW],'A3':[PW,PF]}
WALL={'GF':('DV2 Walls',[13.95,0.25,-0.16,14.2,4.7,3.22],0.26,(0.26,4.7,-0.16,3.22)),
      'FF':('FF Walls',[13.95,0.0,3.3,14.2,4.7,6.3],0.01,(0.01,4.7,3.3,6.3))}
def _ns(n):
    ns={}; exec(D.texts[n].as_string(),ns); return ns
def _island_idx(o,b):
    bm=bmesh.new(); bm.from_mesh(o.data); seen=set(); hit=None
    for v in bm.verts:
        if v.index in seen: continue
        st=[v]; comp=[]; seen.add(v.index)
        while st:
            a=st.pop(); comp.append(a)
            for e in a.link_edges:
                w=e.other_vert(a)
                if w.index not in seen: seen.add(w.index); st.append(w)
        bb=[min(c.co[i] for c in comp) for i in range(3)]+[max(c.co[i] for c in comp) for i in range(3)]
        if all(abs(bb[i]-b[i])<0.03 for i in range(6)): hit=[c.index for c in comp]; break
    bm.free(); return hit
def _loops(me):
    from collections import defaultdict
    cnt=defaultdict(int)
    for p in me.polygons:
        vs=list(p.vertices)
        for i in range(len(vs)):
            a,b=vs[i],vs[(i+1)%len(vs)]; cnt[(min(a,b),max(a,b))]+=1
    adj=defaultdict(list)
    for (a,b),c in cnt.items():
        if c==1: adj[a].append(b); adj[b].append(a)
    loops=[]; used=set()
    for s in list(adj):
        if s in used: continue
        loop=[s]; used.add(s); prev=None; cur=s
        while True:
            nx=[n for n in adj[cur] if n!=prev and n not in used]
            if not nx: break
            prev,cur=cur,nx[0]; loop.append(cur); used.add(cur)
        loops.append([me.vertices[i].co.copy() for i in loop])
    return loops
def _area(l): return abs(sum(l[i].y*l[(i+1)%len(l)].z-l[(i+1)%len(l)].y*l[i].z for i in range(len(l))))/2
rect=lambda a0,a1,b0,b1:[(a0,b0),(a1,b0),(a1,b1),(a0,b1)]
def _holed_wall(name,x0,x1,outer,holes,mat):
    loops=[[Vector((0,y,z)) for y,z in outer]]+[[Vector((0,y,z)) for y,z in h] for h in holes]
    flat=[v for l in loops for v in l]; tris=tessellate_polygon(loops); n=len(flat)
    verts=[(x0,v.y,v.z) for v in flat]+[(x1,v.y,v.z) for v in flat]
    faces=[tuple(t) for t in tris]+[tuple(i+n for i in reversed(t)) for t in tris]; off=0
    for l in loops:
        m=len(l)
        for i in range(m):
            a=off+i; b=off+(i+1)%m; faces.append((a,b,b+n,a+n))
        off+=m
    me=D.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
    me.materials.append(D.materials[mat]); o=D.objects.new(name,me); D.collections.get('FF Structure') or D.collections['Walls - First floor'].objects.link(o); return o
def _clear_raw():
    sc=bpy.context.scene
    for o in [o for o in D.objects if o.name.startswith('V4 East Opt')]: D.objects.remove(o,do_unlink=True)
    for fl,(wn,isl,sh,_) in WALL.items():
        walls=D.objects[wn]; b=list(isl); b[4]=sh; idx=_island_idx(walls,b)
        if idx:
            for i in idx:
                if abs(walls.data.vertices[i].co.y-sh)<0.004: walls.data.vertices[i].co.y=4.7
            walls.data.update()
    sk=D.objects['V4 East Render Skin']
    if sk.get('orig_mesh') and sk['orig_mesh'] in D.meshes: sk.data=D.meshes[sk['orig_mesh']]
    for o in D.objects:
        if o.get('opt_hidden'): o.hide_render=False; del o['opt_hidden']
    sc['east_facade_opt']=''
def _apply_raw(opt):
    _clear_raw(); sc=bpy.context.scene; holes=OPTS[opt]; bx=_ns('dv2_helpers.py')['boxes_obj']
    fr=[]; gl=[]; f=0.05; fx0,fx1=14.07,14.14
    for fl,(wn,isl,sh,outer) in WALL.items():
        hs=[h for h in holes if h['fl']==fl]
        if not hs: continue
        walls=D.objects[wn]; idx=_island_idx(walls,isl)
        for i in idx:
            if abs(walls.data.vertices[i].co.y-4.7)<0.02: walls.data.vertices[i].co.y=sh
        walls.data.update()
        _holed_wall('V4 East Opt Wall '+fl,13.95,14.2,rect(*outer),[rect(h['y0'],h['y1'],h['z0'],h['z1']) for h in hs],'Render White')
    for p in holes:
        y0,y1,z0,z1=p['y0'],p['y1'],p['z0'],p['z1']
        fr+=[(fx0,fx1,y0,y1,z0,z0+f,0),(fx0,fx1,y0,y1,z1-f,z1,0),(fx0,fx1,y0,y0+f,z0,z1,0),(fx0,fx1,y1-f,y1,z0,z1,0)]
        fr+=[(fx0,fx1,m-f/2,m+f/2,z0,z1,0) for m in p['mull']]+[(fx0,fx1,y0,y1,t-f/2,t+f/2,0) for t in p['tran']]
        gl.append((14.10,14.11,y0+f,y1-f,z0+f,z1-f,0))
    sk=D.objects['V4 East Render Skin']
    if not sk.get('orig_mesh'): sk['orig_mesh']=sk.data.name; sk.data.use_fake_user=True
    om=D.meshes[sk['orig_mesh']]; loops=sorted(_loops(om),key=_area,reverse=True); x=om.vertices[0].co.x
    lp=[[Vector((0,v.y,v.z)) for v in l] for l in loops]+[[Vector((0,y,z)) for y,z in rect(h['y0'],h['y1'],h['z0'],h['z1'])] for h in holes]
    flat=[v for l in lp for v in l]; tris=tessellate_polygon(lp)
    me=D.meshes.new('V4 East Render Skin Opt'); me.from_pydata([(x,v.y,v.z) for v in flat],[],[tuple(t) for t in tris]); me.update()
    if me.polygons[0].normal.x<0: me.flip_normals()
    for m in om.materials: me.materials.append(m)
    sk.data=me
    bx('V4 East Opt Frame',fr,'FF Structure',['Anthracite Aluminium'])
    bx('V4 East Opt Glass',gl,'FF Structure',['Glass']); D.objects['V4 East Opt Glass'].visible_shadow=False
    slotFF=any(h is FT for h in holes)
    for o in D.objects:
        if o.hide_render: continue
        hide=False
        if o.name.startswith('OF ') and o.name not in ('OF Corner Column SE','OF Mirror Door 4'):
            if o.type=='MESH':
                c=[o.matrix_world@Vector(v) for v in o.bound_box]
                hide=min(v.x for v in c)>13.3 and max(v.x for v in c)<14.0 and min(v.y for v in c)>0.2 and max(v.y for v in c)<4.1
            else:
                p=o.matrix_world.translation; hide=13.3<p.x<14.0 and 0.2<p.y<4.1
        if slotFF and o.name=='BR Bedroom 1 Feature Wall': hide=True
        if hide: o.hide_render=True; o['opt_hidden']=1
    sc['east_facade_opt']=opt

def clear():
    _cf={}; exec(bpy.data.texts['v4_clean_faces.py'].as_string(),_cf)
    _cf['restore_sources']()
    try: _clear_raw()
    finally: _cf['clean_all']()
def apply(opt):
    _cf={}; exec(bpy.data.texts['v4_clean_faces.py'].as_string(),_cf)
    _cf['restore_sources']()
    try: _apply_raw(opt)
    finally: _cf['clean_all']()
