
"""Landscape planting: olive trees and scrub scattered over the Terrain by a Geometry Nodes modifier on the
object 'Landscape Scatter'.  Nothing is planted within CLEAR metres of roads, neighbours or our own site.
Change the numbers and run build()."""
import bpy
D = bpy.data
TREE_DENSITY = 0.0025     # per m2 inside clumps
SHRUB_DENSITY = 0.03
CLEAR = 5.0
TREE_SCALE = (0.25, 0.45)   # x the 9 m olive tree asset
SITE_CLEAR_TREES = 22.0     # no trees this close to our own plot, so none loom over the elevations
SITE_CLEAR_SHRUBS = 6.0
SHRUB_SCALE = (0.07, 0.15)  # scrub = the same olive asset, very small
KEEP_OFF = ['Road Asphalt', 'Road Pavement Near', 'Road Pavement Far']
SITE = ['Site Boundary Walls', 'Site Paving', 'Street Pavement']

def build():
    ng = D.node_groups.get('Landscape Scatter') or D.node_groups.new('Landscape Scatter', 'GeometryNodeTree')
    ng.nodes.clear(); ng.interface.clear()
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes.new; L = ng.links.new
    out = N('NodeGroupOutput')
    ter = N('GeometryNodeObjectInfo'); ter.transform_space = 'RELATIVE'; ter.inputs[0].default_value = D.objects['Terrain']
    pos = N('GeometryNodeInputPosition')
    # keep-off geometry
    jn = N('GeometryNodeJoinGeometry')
    for n in KEEP_OFF:
        oi = N('GeometryNodeObjectInfo'); oi.transform_space = 'RELATIVE'; oi.inputs[0].default_value = D.objects[n]; L(oi.outputs['Geometry'], jn.inputs[0])
    sj = N('GeometryNodeJoinGeometry')
    for n in SITE:
        oi = N('GeometryNodeObjectInfo'); oi.transform_space = 'RELATIVE'; oi.inputs[0].default_value = D.objects[n]; L(oi.outputs['Geometry'], sj.inputs[0])
    ci = N('GeometryNodeCollectionInfo'); ci.transform_space = 'RELATIVE'; ci.inputs[0].default_value = D.collections['Neighbours']
    rl = N('GeometryNodeRealizeInstances'); L(ci.outputs[0], rl.inputs[0]); L(rl.outputs[0], jn.inputs[0])
    # clumping field
    nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.02; nz.inputs['Detail'].default_value = 2.0; L(pos.outputs[0], nz.inputs['Vector'])
    mr = N('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.45; mr.inputs['From Max'].default_value = 0.62; L(nz.outputs[0], mr.inputs['Value'])
    join = N('GeometryNodeJoinGeometry')
    def layer(density, seed, inst_socket, smin, smax, site_clear):
        mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = density; L(mr.outputs[0], mul.inputs[0])
        dp = N('GeometryNodeDistributePointsOnFaces'); dp.distribute_method = 'RANDOM'; dp.inputs['Seed'].default_value = seed
        L(ter.outputs['Geometry'], dp.inputs[0]); L(mul.outputs[0], dp.inputs['Density'])
        px = N('GeometryNodeProximity'); px.target_element = 'FACES'; L(jn.outputs[0], px.inputs[0])
        cmp = N('FunctionNodeCompare'); cmp.data_type = 'FLOAT'; cmp.operation = 'LESS_THAN'; cmp.inputs[1].default_value = CLEAR; L(px.outputs['Distance'], cmp.inputs[0])
        px2 = N('GeometryNodeProximity'); px2.target_element = 'FACES'; L(sj.outputs[0], px2.inputs[0])
        cmp2 = N('FunctionNodeCompare'); cmp2.data_type = 'FLOAT'; cmp2.operation = 'LESS_THAN'; cmp2.inputs[1].default_value = site_clear; L(px2.outputs['Distance'], cmp2.inputs[0])
        orr = N('FunctionNodeBooleanMath'); orr.operation = 'OR'; L(cmp.outputs[0], orr.inputs[0]); L(cmp2.outputs[0], orr.inputs[1])
        dl = N('GeometryNodeDeleteGeometry'); dl.domain = 'POINT'; L(dp.outputs['Points'], dl.inputs[0]); L(orr.outputs[0], dl.inputs['Selection'])
        rr = N('FunctionNodeRandomValue'); rr.data_type = 'FLOAT_VECTOR'; vv = [i for i in rr.inputs if i.type == 'VECTOR']; vv[0].default_value = (0, 0, 0); vv[1].default_value = (0, 0, 6.2832); rr.inputs['Seed'].default_value = seed
        rs = N('FunctionNodeRandomValue'); rs.data_type = 'FLOAT'; fl = [i for i in rs.inputs if i.type == 'VALUE' and i.name in ('Min', 'Max')]; fl[0].default_value = smin; fl[1].default_value = smax; rs.inputs['Seed'].default_value = seed + 1
        ip = N('GeometryNodeInstanceOnPoints'); L(dl.outputs[0], ip.inputs['Points']); L(inst_socket, ip.inputs['Instance'])
        L([o_ for o_ in rr.outputs if o_.type == 'VECTOR'][0], ip.inputs['Rotation']); L([o_ for o_ in rs.outputs if o_.type == 'VALUE'][0], ip.inputs['Scale']); L(ip.outputs[0], join.inputs[0])
    tree = N('GeometryNodeCollectionInfo'); tree.transform_space = 'ORIGINAL'; tree.inputs[0].default_value = D.collections['BK Olive Tree']
    bush = N('GeometryNodeObjectInfo'); bush.transform_space = 'ORIGINAL'; bush.inputs[0].default_value = D.objects['BK Olive Potted Plant']; bush.inputs['As Instance'].default_value = True
    layer(TREE_DENSITY, 11, tree.outputs[0], *TREE_SCALE, SITE_CLEAR_TREES)
    layer(SHRUB_DENSITY, 23, tree.outputs[0], *SHRUB_SCALE, SITE_CLEAR_SHRUBS)
    L(join.outputs[0], out.inputs[0])
    o = D.objects.get('Landscape Scatter')
    if not o:
        me = D.meshes.new('Landscape Scatter'); me.from_pydata([(0, 0, 0)], [], [])
        o = D.objects.new('Landscape Scatter', me)
        col = D.collections.get('Landscape Planting') or D.collections.new('Landscape Planting')
        if col.name not in [c.name for c in bpy.context.scene.collection.children]: bpy.context.scene.collection.children.link(col)
        col.objects.link(o)
    md = o.modifiers.get('Scatter') or o.modifiers.new('Scatter', 'NODES'); md.node_group = ng
    o.hide_viewport = True
    return o
