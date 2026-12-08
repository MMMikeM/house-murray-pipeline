
import bpy, bmesh, math
from mathutils import Vector, Matrix
RET = bpy.data.collections['Retired GF (designer v2)']
def col(n):
    c=bpy.data.collections.get(n)
    if c: return c
    _l={}; exec(bpy.data.texts['v4_layers.py'].as_string(),_l); return _l['layer'](n)
def _file(o):
    _l={}; exec(bpy.data.texts['v4_layers.py'].as_string(),_l); _l['file_object'](o)
def retire(names):
    out=[]
    for n in names:
        o=bpy.data.objects.get(n)
        if not o: out.append('MISSING '+n); continue
        for c in list(o.users_collection): c.objects.unlink(o)
        RET.objects.link(o); out.append(n)
    return out
def mat(n):
    m=bpy.data.materials.get(n)
    if m is None: raise KeyError(n)
    return m
def boxes_obj(name, boxes, coll, mats):
    """boxes: (x0,x1,y0,y1,z0,z1,mi)"""
    old=bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old, do_unlink=True)
    me=bpy.data.meshes.new(name); bm=bmesh.new()
    for b in boxes:
        x0,x1,y0,y1,z0,z1=b[:6]; mi=b[6] if len(b)>6 else 0
        if x1-x0<1e-5 or y1-y0<1e-5 or z1-z0<1e-5: continue
        vs=[bm.verts.new(p) for p in [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            fc=bm.faces.new([vs[i] for i in f]); fc.material_index=mi
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(mat(m))
    o=bpy.data.objects.new(name, me); col(coll).objects.link(o); _file(o)
    return o
def poly_prism(name, pts, z0, z1, coll, m):
    old=bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old, do_unlink=True)
    me=bpy.data.meshes.new(name); bm=bmesh.new()
    lo=[bm.verts.new((x,y,z0)) for x,y in pts]; hi=[bm.verts.new((x,y,z1)) for x,y in pts]
    bm.faces.new(list(reversed(lo))); bm.faces.new(hi)
    n=len(pts)
    for i in range(n): bm.faces.new([lo[i],lo[(i+1)%n],hi[(i+1)%n],hi[i]])
    bm.normal_update(); bm.to_mesh(me); bm.free(); me.materials.append(mat(m))
    o=bpy.data.objects.new(name, me); col(coll).objects.link(o); return o
def rigid(names, ang, pivot, d):
    """rotate about world Z through pivot by ang, then translate by d (world)."""
    T=Matrix.Translation(Vector((pivot[0]+d[0],pivot[1]+d[1],0)))@Matrix.Rotation(ang,4,'Z')@Matrix.Translation(Vector((-pivot[0],-pivot[1],0)))
    done=[]
    for n in names:
        o=bpy.data.objects.get(n)
        if not o: done.append('MISSING '+n); continue
        if o.parent and o.parent.name in names: continue
        mw=o.matrix_world.copy(); o.matrix_world=T@mw; done.append(n)
    return done
def mirror_x(names, c):
    """mirror objects about world plane x=c; mesh data reflected locally so transforms stay proper."""
    S=Matrix.Translation((c,0,0))@Matrix.Scale(-1,4,(1,0,0))@Matrix.Translation((-c,0,0))
    Sl=Matrix.Scale(-1,4,(1,0,0))
    done=[]; seen=set()
    for n in names:
        o=bpy.data.objects.get(n)
        if not o: done.append('MISSING '+n); continue
        if o.parent and o.parent.name in names: continue
        stack=[o]
        objs=[o]+list(o.children_recursive)
        mws={x.name:x.matrix_world.copy() for x in objs}
        for x in objs:
            if x.type=='MESH':
                if x.data.users>1: x.data=x.data.copy()
                if x.data.name not in seen:
                    x.data.transform(Sl); x.data.flip_normals(); seen.add(x.data.name)
        for x in objs:
            M=mws[x.name]
            if x.type=='MESH':
                x.matrix_world=S@M@Sl
            else:
                x.matrix_world=S@M@Sl  # empties/lights: proper rotation, reflected position
        done.append(n)
    return done
def _guard_clean(o):
    s=o.get('clean_src')
    if s and o.data.name!=s: raise RuntimeError(o.name+" is showing its cleaned mesh. Run restore_sources() from v4_clean_faces.py, edit, then clean_all().")
def islands(o):
    _guard_clean(o)
    bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    seen=set(); out=[]
    for v in bm.verts:
        if v.index in seen: continue
        st=[v]; comp=[]; seen.add(v.index)
        while st:
            a=st.pop(); comp.append(a.index)
            for e in a.link_edges:
                b=e.other_vert(a)
                if b.index not in seen: seen.add(b.index); st.append(b)
        out.append(comp)
    bm.free(); return out
def edit_islands(o, fn):
    _guard_clean(o)
    """fn(bbox(x0,x1,y0,y1,z0,z1)) -> None (keep), 'del', or (dx,dy,dz)"""
    M=o.matrix_world; Mi=M.inverted()
    isl=islands(o)
    bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    dele=[]; log=[]
    for comp in isl:
        ws=[M@bm.verts[i].co for i in comp]
        bb=(min(p.x for p in ws),max(p.x for p in ws),min(p.y for p in ws),max(p.y for p in ws),min(p.z for p in ws),max(p.z for p in ws))
        r=fn(bb)
        if r=='del': dele+= [bm.verts[i] for i in comp]; log.append(('del',[round(v,2) for v in bb]))
        elif r:
            for i in comp:
                w=M@bm.verts[i].co; bm.verts[i].co=Mi@(w+Vector(r))
            log.append(('mv',[round(v,2) for v in bb],r))
    if dele: bmesh.ops.delete(bm, geom=list(set(dele)), context='VERTS')
    bm.to_mesh(o.data); bm.free(); o.data.update(); return log
def set_box(o, x0,x1,y0,y1,z0=None,z1=None):
    _guard_clean(o)
    """re-fit a simple box mesh object to new extents (world, object must be unrotated/unscaled)"""
    M=o.matrix_world; Mi=M.inverted()
    ws=[M@v.co for v in o.data.vertices]
    ox0=min(p.x for p in ws); ox1=max(p.x for p in ws); oy0=min(p.y for p in ws); oy1=max(p.y for p in ws); oz0=min(p.z for p in ws); oz1=max(p.z for p in ws)
    for v in o.data.vertices:
        w=M@v.co
        nx = x0 if abs(w.x-ox0)<abs(w.x-ox1) else x1
        ny = y0 if abs(w.y-oy0)<abs(w.y-oy1) else y1
        nz = w.z
        if z0 is not None: nz = z0 if abs(w.z-oz0)<abs(w.z-oz1) else z1
        v.co=Mi@Vector((nx,ny,nz))
    o.data.update()
def wbb(o):
    xs=[];ys=[];zs=[]
    for ob in [o]+list(o.children_recursive):
        if ob.type in ('MESH','CURVE'):
            for c in ob.bound_box:
                p=ob.matrix_world@Vector(c); xs.append(p.x); ys.append(p.y); zs.append(p.z)
    if not xs: p=o.matrix_world.translation; return [round(p.x,3),round(p.y,3),round(p.z,3)]
    return [round(min(xs),3),round(max(xs),3),round(min(ys),3),round(max(ys),3),round(min(zs),3),round(max(zs),3)]

def worlduv(o):
    me=o.data
    if not me.uv_layers: me.uv_layers.new(name='UVMap')
    uv=me.uv_layers.active.data; M=o.matrix_world
    for p in me.polygons:
        n=p.normal; ax=max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            w=M@me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = (w.y,w.z) if ax==0 else ((w.x,w.z) if ax==1 else (w.x,w.y))
