"""Render an original stylized 3D background in a fresh headless Blender session."""
import argparse
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

if not bpy.app.background or "--factory-startup" not in sys.argv:
    raise RuntimeError("Run only as a fresh headless Blender --factory-startup process")
p=argparse.ArgumentParser()
p.add_argument("--output",required=True);p.add_argument("--width",type=int,default=640)
p.add_argument("--height",type=int,default=360);p.add_argument("--angle",choices=["wide","low","high"],default="wide")
p.add_argument("--samples",type=int,default=48)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(a.output).resolve()
if out.suffix.lower()!=".png" or out.exists() or not out.parent.is_dir():raise ValueError("Choose a new PNG")
if not 160<=a.width<=1920 or not 90<=a.height<=1080:raise ValueError("Resolution outside safe range")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene

def mat(name,color,metal=0,rough=.5):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    node=m.node_tree.nodes.get("Principled BSDF");node.inputs["Base Color"].default_value=(*color,1)
    node.inputs["Metallic"].default_value=metal;node.inputs["Roughness"].default_value=rough
    return m

stone=mat("Indigo stone",(.10,.12,.20),.08,.62)
gold=mat("Bronze trim",(.48,.22,.065),.66,.32)
floor=mat("Graphite floor",(.055,.075,.11),.21,.42)

def cube(name,loc,scale,material,bevel=.05):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(material)
    if bevel:
        m=o.modifiers.new("Soft edges","BEVEL");m.width=bevel;m.segments=2
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

cube("Ground",(0,2,-.22),(18,28,.4),floor)
for side in (-1,1):
    for i in range(5):
        x=side*3.5;y=i*3.2-3
        cube("Pillar base",(x,y,.25),(1.25,1.25,.5),gold)
        cube("Standing monolith",(x,y,2.65),(.8,.8,4.6),stone,.12)
        cube("Pillar crown",(x,y,5.02),(1.2,1.2,.35),gold)
        cube("Raised walkway",(side*5,y,.16),(2.6,3.15,.32),stone)
cube("Far wall",(0,12,2.5),(10,.42,5),stone)
cube("Portal plinth",(0,10,.28),(4,2,.56),gold)
# Original geometric ring in the distance; no borrowed assets.
bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=10,location=(0,10,2.8),
    rotation=(math.pi/2,0,0),major_radius=1.8,minor_radius=.12)
bpy.context.object.data.materials.append(gold)

def light(name,loc,energy,color,size):
    data=bpy.data.lights.new(name,"AREA");data.energy=energy;data.color=color;data.shape="DISK";data.size=size
    obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj);obj.location=loc
    obj.rotation_euler=(Vector((0,3,0))-obj.location).to_track_quat("-Z","Y").to_euler()

light("Cool key",(-4,-2,7),1700,(.38,.52,1),7)
light("Violet rim",(4,9,5),1800,(.7,.2,1),5)
light("Warm fill",(0,3,7),1100,(1,.57,.24),4)
scene.world=bpy.data.worlds.new("Atmosphere");scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.04,.05,.12,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.3
positions={"wide":(0,-11,3.1),"low":(1.5,-10,1.15),"high":(3,-10,7)}
bpy.ops.object.camera_add(location=positions[a.angle])
cam=bpy.context.object;cam.rotation_euler=(Vector((0,5,2.2))-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.lens=35;scene.camera=cam
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=max(8,min(128,a.samples))
scene.cycles.use_denoising=False
scene.render.resolution_x=a.width;scene.render.resolution_y=a.height;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=str(out)
scene.render.threads_mode="FIXED";scene.render.threads=2
bpy.ops.render.render(write_still=True)
if not out.exists():raise RuntimeError("Render did not produce output")
