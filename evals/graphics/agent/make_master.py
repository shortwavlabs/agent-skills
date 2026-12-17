"""Build the product-neutral Blender master used by agent task 1: a small enclosure with one knob, a toggle, a
button, an LED and a display window, procedural materials, a three-light studio rig and a camera.

    blender -b --factory-startup -P make_master.py -- OUT.blend

Everything is generated: no image, font or asset file is read. Dimensions are in metres. The scene is deliberately
plain; what matters for the task is that its materials are procedural (they must be baked), its hardware is glossy
(its silhouette and normals matter), and its parts are separate, named objects.
"""
import math
import sys

import bpy
from mathutils import Vector

out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.render.resolution_x, scene.render.resolution_y = 960, 720


def material(name, colour, metallic=0.0, roughness=0.5, noise=None, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if noise:                                   # procedural variation: the reason the runtime needs a bake
        tex = nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*[c * 0.7 for c in colour], 1)
        ramp.color_ramp.elements[1].color = (*colour, 1)
        links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.15
        links.new(tex.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = 4.0
    return m


def add(name, mat, kind, location, **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(location=location, **kw)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    if kind != "cube":
        bpy.ops.object.shade_auto_smooth()           # smooth sides, flat caps
    return o


paint = material("paint", (0.62, 0.12, 0.09), roughness=0.55, noise=180.0)
chrome = material("chrome", (0.85, 0.86, 0.88), metallic=1.0, roughness=0.12)
black = material("black", (0.02, 0.02, 0.02), roughness=0.4)
led = material("led", (0.2, 0.0, 0.0), emission=(1.0, 0.08, 0.04))
screen = material("screen", (0.0, 0.0, 0.0), roughness=0.15)

body = add("enclosure", paint, "cube", (0, 0, 0.025), size=1)
body.scale = (0.065, 0.105, 0.05)                 # 65 x 105 x 50 mm, its top face at z = 50 mm, where the controls sit
bevel = body.modifiers.new("bevel", "BEVEL")
bevel.width, bevel.segments = 0.003, 4
add("gain", chrome, "cylinder", (0, 0.02, 0.058), radius=0.011, depth=0.016, vertices=64)
add("gain_mark", black, "cube", (0, 0.027, 0.0665), size=1).scale = (0.0012, 0.004, 0.0005)
add("bypass", chrome, "cylinder", (-0.018, -0.015, 0.058), radius=0.002, depth=0.016, vertices=32).rotation_euler = (math.radians(18), 0, 0)
add("tap", chrome, "cylinder", (0, -0.038, 0.054), radius=0.008, depth=0.008, vertices=64)
add("led", led, "uv_sphere", (0.018, -0.015, 0.052), radius=0.0025)
add("value", screen, "plane", (0, 0.04, 0.0502), size=1).scale = (0.038, 0.014, 1)
for o in scene.objects:                           # scales applied: dimensions are the mesh's own
    o.select_set(o.type == "MESH")
bpy.context.view_layer.objects.active = body
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

world = bpy.data.worlds.new("studio")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.05, 0.055, 1)
scene.world = world
for name, location, energy, size in (("key", (0.25, -0.2, 0.45), 5, 0.3), ("fill", (-0.35, -0.1, 0.3), 1.5, 0.5), ("rim", (0.05, 0.4, 0.25), 3, 0.2)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.size = energy, size
    o = bpy.data.objects.new(name, light)
    o.location = location
    scene.collection.objects.link(o)
    o.rotation_euler = (o.location * -1).to_track_quat("-Z", "Y").to_euler()
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
camera.location = (0.16, -0.26, 0.3)
camera.rotation_euler = ((camera.location * -1) + Vector((0, 0, 0.03))).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 70
scene.collection.objects.link(camera)
scene.camera = camera
bpy.ops.wm.save_as_mainfile(filepath=out)
print("MASTER", out, len(bpy.data.objects), "objects")
