"""Run with Blender -b --factory-startup -P art/heroes.py."""
import bpy, math, json
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 4
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1050, 460
scene.render.resolution_percentage = 100
scene.world = bpy.data.worlds.new('Midnight')
scene.world.color = (.04,.035,.085)
scene.view_settings.view_transform = 'Standard'
ink, boot, gold, ivory = '151329','32243c','ffb343','fff1ba'
materials, export = {}, {}

def material(hexcode):
    if hexcode not in materials:
        m = bpy.data.materials.new(hexcode)
        m.diffuse_color = [float(int(hexcode[i:i+2],16)/255)**2.2 for i in (0,2,4)]+[1]
        m.use_nodes = True
        shader = m.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = m.diffuse_color
        shader.inputs["Roughness"].default_value = .75
        materials[hexcode] = m
    return materials[hexcode]

# Each ring lists height, depth radius, width radius and optional offsets.
def loft(color, rings, n=8, y=0):
    start = len(verts)
    for j,(z,d,w,*offset) in enumerate(rings):
        for i in range(n):
            a = (i+.5)*math.tau/n
            verts.append(((offset or [0])[0]+d*math.cos(a),y+w*math.sin(a),z))
        if j:
            for i in range(n):
                k = start+(j-1)*n
                u,v = k+i,k+(i+1)%n
                faces.append(([u,v,v+n,u+n],color))
    faces.append((list(reversed(range(start,start+n))),color))
    faces.append((list(range(len(verts)-n,len(verts))),color))

def jewel(x,y,z,r,h,color):
    loft(color,[(z-h,.005,.005,x),(z,r*.65,r,x),(z+h,.005,.005,x)],4,y)

def finish(part,pivot):
    mesh = bpy.data.meshes.new(hero+'_'+part)
    mesh.from_pydata([Vector(v)-Vector(pivot) for v in verts],[],[f for f,c in faces])
    palette = list(dict.fromkeys(c for f,c in faces))
    for c in palette: mesh.materials.append(material(c))
    for poly,(_,c) in zip(mesh.polygons,faces): poly.material_index=palette.index(c)
    mesh.update()
    ob = bpy.data.objects.new(mesh.name,mesh)
    collection.objects.link(ob)
    ob.location = Vector(pivot)+Vector((0,shift,0))
    mesh.calc_loop_triangles()
    def xyz(v): return [round(k,4) for k in (v[0],v[2],-v[1])]
    export[hero][part] = dict(pivot=xyz(pivot),vertices=[xyz(v.co) for v in mesh.vertices],
        triangles=[[*t.vertices,palette[t.material_index]] for t in mesh.loop_triangles])
    verts.clear()
    faces.clear()

for hero,shift,base,light,dark in [
    ('exile',2.25,'137a79','55ffdd','163451'),
    ('vanguard',0,'ad3335','ff7140','423753'),
    ('arcanist',-2.25,'7138bd','e0abff','33216c')]:
    collection=bpy.data.collections.new(hero)
    scene.collection.children.link(collection)
    export[hero]={}
    verts,faces=[],[]
    knight=hero=='vanguard'
    mage=hero=='arcanist'
    for s,part in [(-1,'right'),(1,'left')]:
        y=s*.205
        loft(boot,[(.02,.245,.18,.055),(.15,.26,.19,.055),(.24,.16,.145),(.63,.155,.15)],6,y)
        loft(dark,[(.2,.17,.16),(.4,.2,.185),(.45,.18,.16)],6,y)
        loft(gold if knight else base,[(.36,.205,.19),(.42,.21,.19)],6,y)
        finish(part,(0,y,.56))
    # Tunic, flared hem, belt and pendant
    hem=.22 if mage else .49
    loft(base,[(hem,.39,.51,-.07),(.74,.275,.33),(1.13,.355,.49),(1.27,.25,.31)])
    loft(gold if mage else dark,[(hem,.4,.52,-.07),(hem+.055,.4,.52,-.065)])
    loft(boot,[(.65,.33,.41),(.78,.315,.39)])
    jewel(.316,0,.715,.15,.115,gold)
    jewel(.369,0,.715,.08,.067,light)
    loft(dark,[(.39,.12,.49,-.48),(.58,.15,.52,-.46),(1.29,.14,.31,-.215)])
    for s in [-1,1]:
        y=s*.47
        loft(dark,[(.81,.155,.15,.165),(1.17,.19,.16,-.02)],6,y)
        loft(boot,[(.75,.13,.125,.29),(.83,.171,.16,.295),(.98,.17,.155,.25),(1.05,.12,.135,.18)],6,y)
        loft(gold,[(.98,.181,.17,.245),(1.03,.163,.16,.215)],6,y)
        r=.31 if knight else .19
        loft(base,[(1.02,r*.9,r*.85),(1.2,r,r),(1.36,r*.63,r*.64)],7,y)
        loft(gold if knight or mage else light,[(1.07,r,r*.96),(1.126,r*1.02,r*.98)],7,y)
    # Recessed midnight mask with luminous eyes
    loft(ink,[(1.26,.32,.32,.065),(1.49,.45,.45,.06),(1.85,.45,.45,.06),(2,.31,.32)])
    for s in [-1,1]:
        jewel(.484,s*.176,1.636,.077,.107,ivory if knight else light)
    if knight:
        loft(dark,[(1.29,.421,.5,-.06),(1.8,.47,.51,-.055),(2,.4,.42,-.06),(2.11,.21,.25,-.07)])
        loft(gold,[(1.77,.554,.55),(1.85,.555,.55),(1.96,.48,.49)])
        loft(gold,[(1.38,.05,.045,.49),(1.78,.063,.092,.493),(1.97,.062,.11,.428)],6)
        for s in [-1,1]:
            loft(gold,[(1.52,.14,.095),(1.84,.22,.146),(2.12,.022,.024,-.23)],5,s*.45)
        loft(base,[(2.01,.14,.09),(2.24,.245,.11,-.08),(2.34,.235,.09,-.235),(2.37,.02,.012,-.55)],7)
        jewel(.559,0,1.86,.084,.091,light)
    elif mage:
        loft(base,[(1.8,.76,.79),(1.9,.81,.83),(1.99,.47,.49),(2.24,.32,.34,-.09),(2.43,.15,.16,-.26),(2.35,.012,.015,-.58)],10)
        loft(gold,[(1.84,.805,.824),(1.89,.826,.845)],10)
        loft(dark,[(1.966,.53,.55),(2.08,.436,.464,-.03)],10)
        jewel(.507,0,2.01,.16,.155,light)
        jewel(-.57,0,2.27,.065,.085,gold)
    else:
        loft(base,[(1.27,.4,.49,-.115),(1.68,.5,.55,-.095),(1.9,.52,.54,-.06),(2.12,.35,.39,-.115),(2.24,.045,.05,-.33)])
        loft(light,[(1.774,.542,.55),(1.824,.553,.56)])
        loft(base,[(1.818,.572,.58),(2.025,.43,.45,-.04),(2.17,.245,.3,-.15)])
        for s in [-1,1]:
            loft(base,[(1.86,.2,.15,-.1),(2.25,.014,.018,-.26)],5,s*.355)
        jewel(.53,0,1.84,.092,.112,gold)
        loft(light,[(1.2,.38,.465),(1.35,.515,.51),(1.49,.544,.49)])
        loft(light,[(.93,.037,.073,-.97),(1.17,.15,.15,-.68),(1.43,.12,.16,-.32)],5,.18)
    loft(dark,[(1.15,.35,.41),(1.29,.447,.49),(1.36,.438,.465)])
    jewel(.408,0,1.226,.142,.148,gold)
    jewel(.466,0,1.23,.085,.09,light)
    finish('body',(0,0,0))
    print(hero,sum(len(p['triangles']) for p in export[hero].values()),flush=True)

(root.parent/'src/game/heroes.mesh.json').write_text(json.dumps(export,separators=(',',':')))
bpy.ops.mesh.primitive_plane_add(size=100)
bpy.context.object.data.materials.append(material('363054'))
for pos,energy in [((4,-3,6),290),((1,5,4),190),((-4,0,5),365)]:
    bpy.ops.object.light_add(type='AREA',location=pos)
    lamp=bpy.context.object
    lamp.data.energy=energy
    lamp.data.shape='DISK'
    lamp.data.size=4
    lamp.rotation_euler=(-lamp.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(10,-3.2,4.3))
cam=scene.camera=bpy.context.object
cam.rotation_euler=(Vector((0,0,1.18))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=7.65
scene.render.filepath=str(root/'heroes.png')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'heroes.blend'))
bpy.ops.render.render(write_still=True)
