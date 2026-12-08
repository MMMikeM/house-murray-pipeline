
"""Hidden-face cleanup for the building fabric.

Every wall, beam, slab and ceiling stays a separate piece. clean_all() removes the parts of faces that can never be seen:
  * faces pressed against another solid (wall end against a column, wall top under a slab),
  * faces buried inside another solid (a beam top inside the slab),
  * the lower-priority copy where two pieces share the same visible surface (beam face flush with a wall face).
That stops the paint's corner rounding (Bevel node) drawing lines at joins, and stops two surfaces fighting over one spot.

Each cleaned object keeps its untouched mesh as '<name> [source]'.
To EDIT structure:  restore_sources()  ->  edit the meshes  ->  clean_all()
clean_all() refuses any object whose cleaned mesh was edited directly (it would lose the edit).
"""
import bpy, bmesh, time
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
D=bpy.data
LAYERS={'Walls - Ground floor':5,'Walls - First floor':5,'Walls - Roof and stair tower':5,
        'Beams GF ceiling (S.S.L +2.90)':4,'Beams Roof (S.S.L +6.20)':4,
        'Slab - Ground floor':3,'Slab - First floor':3,'Slab - Roof':3,'Stairs':2,'Ceilings and bulkheads':1}
# rails, balustrades and guards are thin furniture, not fabric: never let them hide wall faces
SKIP_WORDS=('Handrail','Balustrade','Guard','Rail')
EPS=0.002; TOL=0.0008; MAXCELLS=40000
# Only opaque building finishes take part. Anything with glass etc. is left alone (removing a face behind glass would open a hole).
OPAQUE={'Render White','Ceiling Paint','Porcelain Floor','Outdoor Porcelain','Roof Membrane','Anthracite Aluminium','Oak','Render Neighbour Grey','Entrance Dark Panel'}
DIRS=[Vector((0.5774,0.6131,0.5392)).normalized(),Vector((-0.6213,0.5171,-0.5887)).normalized(),Vector((0.4889,-0.6702,-0.5584)).normalized()]

def OPAQUE_ALL():
    out=set()
    for m in D.materials:
        if any(m.name==k or m.name.startswith(k+' ') or m.name.startswith(k+'.') for k in OPAQUE): out.add(m.name)
    return out
def _sig(me):
    import array
    a=array.array('f',[0.0])*(len(me.vertices)*3); me.vertices.foreach_get('co',a)
    return '%d/%d/%.3f'%(len(me.vertices),len(me.polygons),sum(a))
def targets():
    out=[]; seen=set()
    for cn,rank in LAYERS.items():
        c=D.collections.get(cn)
        if not c: continue
        for o in c.objects:
            mats={m.name for m in o.data.materials if m} if o.type=='MESH' else set()
            if any(w in o.name for w in SKIP_WORDS): continue
            if o.type=='MESH' and not o.hide_render and not o.modifiers and o.name not in seen and mats and mats<=OPAQUE_ALL():
                seen.add(o.name); out.append((o,rank))
    return out
def _base(o):
    n=o.get('clean_src')
    if n and n in D.meshes and o.data.name!=n:
        if o.get('clean_sig')!=_sig(o.data): return None, 'edited after cleaning: run restore_sources() first, then edit'
        return D.meshes[n], None
    return o.data, None

def _gather(tg):
    solids=[]; faces=[]; bases={}; skipped={}
    for o,rank in tg:
        me,err=_base(o)
        if me is None: skipped[o.name]=err; continue
        bases[o.name]=me
        M=o.matrix_world; N=M.inverted().transposed().to_3x3()
        W=[M@v.co for v in me.vertices]
        par=list(range(len(W)))
        def f(i):
            while par[i]!=i: par[i]=par[par[i]]; i=par[i]
            return i
        for e in me.edges:
            a,b=f(e.vertices[0]),f(e.vertices[1])
            if a!=b: par[a]=b
        isl={}
        for p in me.polygons: isl.setdefault(f(p.vertices[0]),[]).append(p)
        for root,ps in isl.items():
            cnt={}
            for p in ps:
                for k in p.edge_keys: cnt[k]=cnt.get(k,0)+1
            closed=all(v==2 for v in cnt.values())
            vids=sorted({vi for p in ps for vi in p.vertices}); pts=[W[i] for i in vids]
            mn=Vector([min(p[i] for p in pts) for i in range(3)]); mx=Vector([max(p[i] for p in pts) for i in range(3)])
            iid=(o.name,root)
            if closed:
                box=len(vids)==8 and len(ps)==6 and all(max(abs(c) for c in (N@p.normal).normalized())>0.9999 for p in ps)
                bvh=None
                if not box:
                    loc={v:i for i,v in enumerate(vids)}
                    bvh=BVHTree.FromPolygons(pts,[[loc[v] for v in p.vertices] for p in ps])
                solids.append({'iid':iid,'mn':mn,'mx':mx,'box':box,'bvh':bvh,'pts':pts})
            for p in ps:
                n=(N@p.normal).normalized(); a=max(range(3),key=lambda i:abs(n[i]))
                if abs(n[a])<0.9999: continue
                ua,va=[i for i in range(3) if i!=a]
                poly=[(W[i][ua],W[i][va]) for i in p.vertices]
                us=[q[0] for q in poly]; vs=[q[1] for q in poly]
                bb2=(min(us),max(us),min(vs),max(vs))
                area=abs(sum(poly[i][0]*poly[i-1][1]-poly[i-1][0]*poly[i][1] for i in range(len(poly))))/2
                rect=len(poly)==4 and abs(area-(bb2[1]-bb2[0])*(bb2[3]-bb2[2]))<1e-7+1e-6*area
                faces.append({'o':o.name,'pi':p.index,'iid':iid,'a':a,'s':1 if n[a]>0 else -1,'c':sum(W[i][a] for i in p.vertices)/len(p.vertices),
                              'ua':ua,'va':va,'poly':poly,'bb2':bb2,'rect':rect,'area':area,'rank':rank,'mi':p.material_index,'sm':p.use_smooth})
    return solids,faces,bases,skipped

def _inside(S,q):
    mn,mx=S['mn'],S['mx']
    for i in range(3):
        if not (mn[i]+1e-6<q[i]<mx[i]-1e-6): return False
    if S['box']: return True
    votes=0
    for d in DIRS:
        cnt=0; o=q.copy()
        for _ in range(64):
            h=S['bvh'].ray_cast(o,d)
            if h[0] is None: break
            cnt+=1; o=h[0]+d*1e-5
        votes+=cnt%2
    return votes>=2
def _pip(poly,u,v):
    ins=False; n=len(poly)
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[i-1]
        if (y1>v)!=(y2>v) and u<(x2-x1)*(v-y1)/(y2-y1)+x1: ins=not ins
    return ins
def _order(F): return (F['rank'],round(F['area'],6),F['o'],F['pi'])
def _ov(a,b): return a[0]<b[1]-1e-6 and b[0]<a[1]-1e-6 and a[2]<b[3]-1e-6 and b[2]<a[3]-1e-6

def _plan(solids,faces):
    buckets={}
    for F in faces: buckets.setdefault((F['a'],round(F['c']/0.001)),[]).append(F)
    plan={}; stats={'deleted':0,'split':0,'new':0,'nonrect_kept':0,'too_many_cells':0}
    for F in faces:
        a,s,c,ua,va=F['a'],F['s'],F['c'],F['ua'],F['va']; u0,u1,v0,v1=F['bb2']
        qa=c+s*EPS
        Sc=[S for S in solids if S['iid']!=F['iid'] and S['mn'][a]+1e-6<qa<S['mx'][a]-1e-6
            and S['mn'][ua]<u1-1e-6 and S['mx'][ua]>u0+1e-6 and S['mn'][va]<v1-1e-6 and S['mx'][va]>v0+1e-6]
        oF=_order(F); Gc=[]
        for k in (-1,0,1):
            for G in buckets.get((a,round(c/0.001)+k),()):
                if G is F or G['iid']==F['iid'] or G['s']!=s or abs(G['c']-c)>TOL: continue
                if _ov(F['bb2'],G['bb2']) and _order(G)>oF: Gc.append(G)
        if not Sc and not Gc: continue
        def hidden(u,v):
            q=Vector((0.0,0.0,0.0)); q[a]=qa; q[ua]=u; q[va]=v
            return any(_inside(S,q) for S in Sc) or any(_pip(G['poly'],u,v) for G in Gc)
        if not F['rect']:
            cu=sum(p[0] for p in F['poly'])/len(F['poly']); cv=sum(p[1] for p in F['poly'])/len(F['poly'])
            smp=[(cu,cv)]+[(p[0]+(cu-p[0])*0.15,p[1]+(cv-p[1])*0.15) for p in F['poly']]
            if all(hidden(u,v) for u,v in smp): plan.setdefault(F['o'],{'del':[],'add':[]})['del'].append(F['pi']); stats['deleted']+=1
            elif any(hidden(u,v) for u,v in smp): stats['nonrect_kept']+=1
            continue
        us={u0,u1}; vs={v0,v1}
        for S in Sc:
            if S['box']: us|={S['mn'][ua],S['mx'][ua]}; vs|={S['mn'][va],S['mx'][va]}
            else: us|={p[ua] for p in S['pts']}; vs|={p[va] for p in S['pts']}
        for G in Gc:
            us|={p[0] for p in G['poly']}; vs|={p[1] for p in G['poly']}
        def cuts(vals,lo,hi):
            out=[]
            for x in sorted(x for x in vals if lo-1e-7<=x<=hi+1e-7):
                x=min(max(x,lo),hi)
                if not out or x-out[-1]>1e-5: out.append(x)
            out[0]=lo; out[-1]=hi
            return out
        U=cuts(us,u0,u1); V=cuts(vs,v0,v1)
        if (len(U)-1)*(len(V)-1)>MAXCELLS: stats['too_many_cells']+=1; continue
        # a cell only goes if it is hidden all over: centre AND near each corner. A centre-only test let cells that
        # straddle a sloped edge (stair soffits) go, leaving small triangular holes along the slope.
        def cell_hidden(i,j):
            a0,a1,b0,b1=U[i],U[i+1],V[j],V[j+1]; du=(a1-a0)*0.02; dv=(b1-b0)*0.02
            return all(hidden(u,v) for u,v in (((a0+a1)/2,(b0+b1)/2),(a0+du,b0+dv),(a1-du,b0+dv),(a0+du,b1-dv),(a1-du,b1-dv)))
        keep=[[not cell_hidden(i,j) for i in range(len(U)-1)] for j in range(len(V)-1)]
        nk=sum(map(sum,keep))
        if nk==len(U-1 if False else U)*0: pass
        tot=(len(U)-1)*(len(V)-1)
        if nk==tot: continue
        P=plan.setdefault(F['o'],{'del':[],'add':[]}); P['del'].append(F['pi'])
        if nk==0: stats['deleted']+=1; continue
        # merge kept cells: runs along u per row, then stack identical runs over consecutive rows
        rects=[]; open_={}
        for j in range(len(V)-1):
            runs=[]; i=0
            while i<len(U)-1:
                if keep[j][i]:
                    k=i
                    while k+1<len(U)-1 and keep[j][k+1]: k+=1
                    runs.append((i,k+1)); i=k+1
                else: i+=1
            new={}
            for r in runs:
                if r in open_: new[r]=open_.pop(r)
                else: new[r]=j
            for r,j0 in open_.items(): rects.append((U[r[0]],U[r[1]],V[j0],V[j]))
            open_=new
        for r,j0 in open_.items(): rects.append((U[r[0]],U[r[1]],V[j0],V[len(V)-1]))
        P['add']+=[(F,r) for r in rects]; stats['split']+=1; stats['new']+=len(rects)
    return plan,stats

def clean_all(dry=False):
    t0=time.time(); tg=targets()
    solids,faces,bases,skipped=_gather(tg)
    plan,stats=_plan(solids,faces)
    stats['objects']=len(tg); stats['solids']=len(solids); stats['faces']=len(faces); stats['skipped']=skipped
    stats['per_object']={k:'%d removed, %d new'%(len(v['del']),len(v['add'])) for k,v in plan.items()}
    if dry: stats['t']=round(time.time()-t0,1); return stats
    for o,rank in tg:
        if o.name in skipped: continue
        src=bases[o.name]
        if src.name!=o.get('clean_src'):
            src.name=o.name+' [source]'; src.use_fake_user=True; o['clean_src']=src.name
        old=o.data if o.data.name!=src.name else None
        P=plan.get(o.name)
        me=src.copy(); me.name=o.name+' [clean]'; me.use_fake_user=False
        if P:
            Minv=o.matrix_world.inverted(); bm=bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
            dead=[bm.faces[i] for i in sorted(set(P['del']))]
            for F,(a0,a1,b0,b1) in P['add']:
                a,ua,va,s=F['a'],F['ua'],F['va'],F['s']; pts=[]
                for u,v in ((a0,b0),(a1,b0),(a1,b1),(a0,b1)):
                    q=Vector((0.0,0.0,0.0)); q[a]=F['c']; q[ua]=u; q[va]=v; pts.append(q)
                nrm=(pts[1]-pts[0]).cross(pts[3]-pts[0])
                if nrm[a]*s<0: pts.reverse()
                f=bm.faces.new([bm.verts.new(Minv@q) for q in pts]); f.material_index=F['mi']; f.smooth=F['sm']
            bmesh.ops.delete(bm,geom=dead,context='FACES')
            bm.to_mesh(me); bm.free()
        o.data=me; o['clean_sig']=_sig(me)
        if old is not None and old.users==0: D.meshes.remove(old)
    stats['t']=round(time.time()-t0,1)
    return stats

def restore_sources():
    """Put every cleaned object back on its untouched source mesh so it can be edited."""
    n=0
    for o in D.objects:
        s=o.get('clean_src')
        if not s or s not in D.meshes or o.data.name==s: continue
        old=o.data; o.data=D.meshes[s]; n+=1
        if old.users==0: D.meshes.remove(old)
        if 'clean_sig' in o: del o['clean_sig']
    return n
