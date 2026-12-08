
import bpy, math, json, time, os, bmesh
import numpy as np
from mathutils import Vector
D=bpy.data
TIMES=[(m,d,h) for (m,d) in ((12,21),(3,21),(6,21)) for h in (8,9.5,11,12.5,14,15.5,17)]+[(0,0,0)]
OUT=r"C:\Users\Mike\Documents\renders\archive\_previews"
def _ns(n):
    ns={}; exec(D.texts[n].as_string(),ns); return ns
def _mat():
    m=D.materials.get('DL Sensor Grey')
    if not m:
        m=D.materials.new('DL Sensor Grey'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
        d=nt.nodes.new('ShaderNodeBsdfDiffuse'); d.inputs['Color'].default_value=(0.5,0.5,0.5,1); o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(d.outputs[0],o.inputs['Surface'])
    return m
def _plane(name,x0,x1,y0,y1,z):
    o=D.objects.get(name)
    if o: return o
    me=D.meshes.new(name); me.from_pydata([(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],[],[(0,1,2,3)]); me.materials.append(_mat())
    o=D.objects.new(name,me); bpy.context.scene.collection.objects.link(o); return o
def _cam(name,cx,cy,z,scale):
    o=D.objects.get(name)
    if not o:
        o=D.objects.new(name,D.cameras.new(name)); bpy.context.scene.collection.objects.link(o)
    c=o.data; c.type='ORTHO'; c.ortho_scale=scale; o.location=(cx,cy,z); o.rotation_euler=(0,0,0); c.clip_start=0.01; c.clip_end=50; c.dof.use_dof=False; c.shift_x=0; c.shift_y=0
    return o
def _world():
    w=D.worlds.get('DL World')
    if not w:
        w=D.worlds.new('DL World'); w.use_nodes=True; nt=w.node_tree; nt.nodes.clear()
        s=nt.nodes.new('ShaderNodeTexSky'); s.name='Sky'; s.sky_type='MULTIPLE_SCATTERING'; b=nt.nodes.new('ShaderNodeBackground'); o=nt.nodes.new('ShaderNodeOutputWorld')
        nt.links.new(s.outputs[0],b.inputs[0]); nt.links.new(b.outputs[0],o.inputs[0])
    return w
def _uniform():
    w=D.worlds.get('DL Uniform')
    if not w:
        w=D.worlds.new('DL Uniform'); w.use_nodes=True; nt=w.node_tree; nt.nodes.clear()
        b=nt.nodes.new('ShaderNodeBackground'); b.inputs[0].default_value=(1,1,1,1); b.inputs[1].default_value=1.0; o=nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(b.outputs[0],o.inputs[0])
    return w
def _bb(o):
    c=[o.matrix_world@Vector(v) for v in o.bound_box]
    return [min(v[i] for v in c) for i in range(3)]+[max(v[i] for v in c) for i in range(3)]
def _island(o,b):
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
def _variant(v):
    """temporary geometry for a variant; returns undo list"""
    undo=[]; walls=D.objects['DV2 Walls']; bx=_ns('dv2_helpers.py')['boxes_obj']
    def shrink(b,axis,old,new):
        idx=_island(walls,b); 
        if idx is None: raise Exception('island not found %s'%(b,))
        for i in idx:
            co=walls.data.vertices[i].co
            if abs(co[axis]-old)<0.03: co[axis]=new; undo.append(('v',i,axis,old))
        walls.data.update()
    def hide(pred,names=()):
        for o in D.objects:
            if o.type!='MESH' or o.hide_render: continue
            if o.name in names or (pred and pred(_bb(o))): o.hide_render=True; undo.append(('h',o.name))
    def tmp(name,boxes,mat):
        o=bx(name,boxes,'FF Structure',[mat]); undo.append(('o',name))
        if mat=='Glass': D.objects[name].visible_shadow=False
    if 'N' in v:
        shrink([10.35,4.45,-0.16,13.95,4.7,3.22],0,13.95,12.0)
        tmp('DL tmp N',[(12.0,13.8,4.45,4.7,-0.16,1.0,0),(12.0,13.8,4.45,4.7,2.4,3.22,0),(13.8,13.95,4.45,4.7,-0.16,3.22,0)],'Render White')
        hide(lambda b: b[0]>10.55 and b[3]<14.0 and b[1]>3.9 and b[2]<3.0, ('V4 NE North Render Skin',))
    if 'E' in v:
        shrink([13.95,0.25,-0.16,14.2,4.7,3.22],1,4.7,1.6)
        tmp('DL tmp E',[(13.95,14.2,1.6,3.4,-0.16,1.0,0),(13.95,14.2,1.6,3.4,2.4,3.22,0),(13.95,14.2,3.4,4.7,-0.16,3.22,0)],'Render White')
        hide(lambda b: b[0]>13.3 and b[3]<14.0 and b[1]>0.2 and b[4]<4.1 and b[2]<3.0, ('V4 East Render Skin',))
    return undo
def _undo(undo):
    walls=D.objects['DV2 Walls']
    for u in reversed(undo):
        if u[0]=='v': walls.data.vertices[u[1]].co[u[2]]=u[3]
        elif u[0]=='h': D.objects[u[1]].hide_render=False
        elif u[0]=='o' and u[1] in D.objects: D.objects.remove(D.objects[u[1]],do_unlink=True)
    walls.data.update()
def _read(path,w,h):
    img=D.images.load(path); a=np.empty(w*h*4,'f'); img.pixels.foreach_get(a); D.images.remove(img)
    a=a.reshape(h,w,4); return 0.2126*a[:,:,0]+0.7152*a[:,:,1]+0.0722*a[:,:,2]
def run(variant,budget=95,spp=256,keep_img=False):
    sc=bpy.context.scene; r=sc.render; cy=sc.cycles; t0=time.time()
    T=D.texts.get('v4_daylight_results') or D.texts.new('v4_daylight_results')
    res=json.loads(T.as_string()) if T.as_string().strip() else {}
    res.setdefault('ref',{}); res.setdefault(variant,{})
    sun=_ns('v4_sun.py')
    sensor=_plane('DL Sensor',10.6,13.95,0.25,4.45,0.78); ref=_plane('DL Ref',60,62,80,82,40.0)
    cam=_cam('DL Cam',12.275,2.35,2.9,4.2); rcam=_cam('DL Ref Cam',61,81,41,1.0)
    w=_world(); sky=w.node_tree.nodes['Sky']
    im=r.image_settings
    old=dict(world=sc.world,cam=sc.camera,rx=r.resolution_x,ry=r.resolution_y,pct=r.resolution_percentage,comp=r.use_compositing,fp=r.filepath,ff=im.file_format,cd=im.color_depth,
             spp=cy.samples,den=cy.use_denoising,ad=cy.use_adaptive_sampling,ci=cy.sample_clamp_indirect,cd2=cy.sample_clamp_direct,fe=cy.film_exposure,pd=r.use_persistent_data)
    vis=[(o,o.visible_camera) for o in D.objects]; hid=[]
    undo=[]
    done=0
    try:
        for o,_ in vis: o.visible_camera=False
        sensor.visible_camera=True; ref.visible_camera=True; sensor.hide_render=False; ref.hide_render=False
        for o in D.objects:
            if (o.type=='LIGHT' or o.name.startswith('OF Curtain Linen') or o.name.startswith('OF Curtain Sheer')) and not o.hide_render: o.hide_render=True; hid.append(o)
        _cf={}; exec(bpy.data.texts['v4_clean_faces.py'].as_string(),_cf); _cf['restore_sources']()
        undo=_variant(variant)
        sc.world=w; r.resolution_percentage=100; r.use_compositing=False; im.file_format='OPEN_EXR'; im.color_depth='32'
        cy.use_denoising=False; cy.use_adaptive_sampling=False; cy.sample_clamp_indirect=0; cy.sample_clamp_direct=0; cy.film_exposure=1.0; r.use_persistent_data=True
        for (m,d,h) in TIMES:
            key='%d-%d-%s'%(m,d,h)
            if key in res['ref']: continue
            if m==0: res['ref'][key]=math.pi; continue
            az,el=sun['solar'](m,d,h)
            if el<=0.5: res['ref'][key]=0; continue
            sky.sun_elevation=math.radians(el); sky.sun_rotation=math.radians(sun['model_az'](az))
            sc.camera=rcam; r.resolution_x=4; r.resolution_y=4; cy.samples=64; r.filepath=os.path.join(OUT,'dl_ref.exr'); bpy.ops.render.render(write_still=True)
            res['ref'][key]=float(_read(r.filepath,4,4).mean()*math.pi/0.5)
            if time.time()-t0>budget: break
        for (m,d,h) in TIMES:
            key='%d-%d-%s'%(m,d,h)
            if key in res[variant]: continue
            if time.time()-t0>budget: break
            if m==0:
                az,el=0,90; sc.world=_uniform()
            else:
                az,el=sun['solar'](m,d,h)
                if el<=0.5:
                    res[variant][key]=None; res['ref'][key]=0; continue
                sc.world=w; sky.sun_elevation=math.radians(el); sky.sun_rotation=math.radians(sun['model_az'](az))
            sc.camera=cam; r.resolution_x=67; r.resolution_y=84; cy.samples=spp
            r.filepath=os.path.join(OUT,'dl_%s_%s.exr'%(variant,key)); bpy.ops.render.render(write_still=True)
            E=_read(r.filepath,67,84)*math.pi/0.5; Er=res['ref'][key]
            if not keep_img:
                try: os.remove(r.filepath)
                except Exception: pass
            desk=E[6:37,15:46]; back=E[47:76,:]
            res[variant][key]=dict(desk=float(desk.mean()),deskmed=float(np.median(desk)),room=float(np.median(E)),back=float(back.mean()),
                                   dsun=float((desk>0.25*Er).mean()),rsun=float((E>0.25*Er).mean()),el=round(el,1),az=round(az,1))
            done+=1
    finally:
        _undo(undo)
        try: _cf['clean_all']()
        except NameError: pass
        for o in hid: o.hide_render=False
        for o,v in vis:
            try: o.visible_camera=v
            except Exception: pass
        sensor.hide_render=True; ref.hide_render=True
        sc.world=old['world']; sc.camera=old['cam']; r.resolution_x=old['rx']; r.resolution_y=old['ry']; r.resolution_percentage=old['pct']; r.use_compositing=old['comp']; r.filepath=old['fp']
        im.file_format=old['ff']; im.color_depth=old['cd']; cy.samples=old['spp']; cy.use_denoising=old['den']; cy.use_adaptive_sampling=old['ad']; cy.sample_clamp_indirect=old['ci']; cy.sample_clamp_direct=old['cd2']; cy.film_exposure=old['fe']; r.use_persistent_data=old['pd']
        T.clear(); T.write(json.dumps(res))
    left=len([1 for (m,d,h) in TIMES if '%d-%d-%s'%(m,d,h) not in res[variant]])
    return dict(done=done,left=left,t=round(time.time()-t0))
