#!/usr/bin/env python3
"""Measure a Blender master's studio so that a real-time rig can be calibrated to it, not fitted by eye (Blender, Cycles).

  blender --background COPY.blend --python-exit-code 1 --python studio_probe.py -- inventory [--out lights.json]
  blender --background COPY.blend --python-exit-code 1 --python studio_probe.py -- probe --out DIR --hide NAME [--hide NAME ...]
          [--at X,Y,Z] [--radius 0.02] [--view X,Y,Z] [--exposure EV] [--size 512] [--samples 256]
  blender --background COPY.blend --python-exit-code 1 --python studio_probe.py -- split --out DIR --camera NAME
          [--group NAME=LIGHT,LIGHT ...] [--hide NAME ...] [--exposure EV] [--size 1024] [--samples 256]
  python3 studio_probe.py --self-test
  blender --background --factory-startup --python-exit-code 1 --python studio_probe.py -- --blender-test DIR

Run it on a copy of the master. Nothing is saved: the file's SHA-256 is taken before and after and reported.

inventory  JSON of every light (type, watts, colour, shape, size, world-space area, spread, render visibility, the
           collections it is light-linked to) with the radiance an area light should show by the rule below, of the
           world (every Background node's strength, the environment image, a Mapping node's rotation) and of the view
           transform. Read `light_linking` before anything else: a lamp linked to a few parts lights only those.
probe      Two linear renders with the product hidden (--hide NAME hides that object and its children; a collection
           name hides its objects; a lamp among them stays lit unless named itself): a mirror ball and a white matte
           card (albedo 0.8) at --at, seen along --view by an orthographic camera. probe.json records the camera's
           up and right vectors: seen from above, a rolled camera looks exactly like a turned environment, so the
           real-time capture must use the same two (converted to its own axes). The ball shows what every reflection sees: each lamp's radiance and shape, and which
           way the environment image is turned. The card shows the diffuse light arriving. probe.json records the
           exposure. Render the same two objects in the real-time scene and compare with light_compare.py.
split      The same camera view rendered once per group of light sources, linear: by default each light alone, the
           world alone, and `full`. With --group, the named groups, then `rest` (everything unnamed, world included)
           and `full`. Every Background node is set to 0 for a group without the world; a driven strength is an error.
           In linear values the groups add up to `full`; light_compare.py checks it. A total that matches the master
           can hide two opposite errors, and only the split shows them.
           Each term is written to split_<name>.png and listed in split.json. Two names that give one file name,
           or a light named `full` or `world`, are refused: name the groups with --group.

Linear output: display sRGB, view transform Standard, look None, gamma 1, 16-bit PNG at --exposure EV. A code c in 0..1 is scene
radiance srgb_to_linear(c) / 2**EV. Without --exposure, `probe` picks an EV that keeps the brightest lamp below
clipping, and `split` uses 0; a clipped render measures nothing, so lower the EV and render again. Settings that
would change the pixels behind that formula are switched off in memory and their original values written to the
JSON under `neutralised`: the compositor and sequencer, a render border, a view layer's material override, the
view's curves and white balance, Cycles' film exposure, both sample clamps and denoising. The master's own renders
use its own values: a film exposure of 2 doubles what the master shows against these numbers, and a direct clamp
darkens its highlights.

The radiance rule: a Cycles area light of P watts and world-space area A showed radiance P / (pi A) in the mirror ball,
and added its light to what lies behind it (P includes the lamp's own exposure, P * 2**EV). Measured in Blender 5.2 on
rectangular lamps, normalized, at the default spread (180 degrees), without lamp nodes; --blender-test measures it
again on a generated scene and fails if the installed Blender disagrees. `inventory` says so beside every lamp the
measurement does not cover (another shape, a narrower spread, nodes, a colour temperature, normalize off) and names
the ray types a lamp is hidden from. Treat the rule as a prediction that the ball confirms or corrects for your
master, never as a constant.

Limits: Cycles only. Emissive materials (an LED) stay lit in every group and break the sum; hide them with --hide.
The ball must see the lamps: put --at where the product's reflective parts are, in open air.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys

try:
    import bpy
except ImportError:  # plain Python: helpers and --self-test only
    bpy = None


class ProbeError(RuntimeError):
    """A scene this tool cannot measure; the message says what to change."""


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def radiance_from_code(code: float, exposure: float) -> float:
    """Scene radiance of a Standard-view pixel value in 0..1 rendered at `exposure` EV."""
    return srgb_to_linear(code) / 2.0 ** exposure


def lamp_area(shape: str, size: float, size_y: float, scale=(1.0, 1.0)) -> float:
    """World-space area in m2 of a Blender area light. SQUARE and DISK ignore size_y."""
    a = size * abs(scale[0])
    b = (size if shape in ("SQUARE", "DISK") else size_y) * abs(scale[1])
    return a * b * (math.pi / 4.0 if shape in ("DISK", "ELLIPSE") else 1.0)


def predicted_radiance(watts: float, area: float) -> float | None:
    """P / (pi A): what the mirror ball is expected to show for an area light. None without an area."""
    return watts / (math.pi * area) if area > 0 else None


def exposure_for(peak: float, headroom: float = 0.8) -> int:
    """The largest whole EV at which linear `peak` stays below `headroom` of full scale."""
    return 0 if peak <= 0 else math.floor(math.log2(headroom / peak))


def parse_vector(text: str, n: int = 3) -> tuple:
    parts = text.split(",")
    if len(parts) != n:
        raise ProbeError(f"expected {n} comma-separated numbers, got: {text}")
    try:
        v = tuple(float(p) for p in parts)
    except ValueError:
        raise ProbeError(f"not numbers: {text}") from None
    if not all(math.isfinite(x) for x in v):
        raise ProbeError(f"not finite: {text}")
    return v


def parse_groups(items: list, lights: list) -> dict:
    """{"key": ["Key"], ...} from NAME=LIGHT,LIGHT arguments; every light must exist and belong to one group."""
    groups: dict = {}
    seen: dict = {}
    for item in items:
        name, sep, members = item.partition("=")
        names = [m for m in members.split(",") if m]
        if not sep or not name or not names:
            raise ProbeError(f"--group is NAME=LIGHT[,LIGHT...]: {item}")
        if name in ("full", "rest", "world") or name in groups:
            raise ProbeError(f"group name is reserved or repeated: {name}")
        for m in names:
            if m not in lights:
                raise ProbeError(f"no light named {m!r}; the lights are: {', '.join(sorted(lights)) or 'none'}")
            if m in seen:
                raise ProbeError(f"light {m!r} is in two groups: {seen[m]} and {name}")
            seen[m] = name
        groups[name] = names
    return groups


def split_files(names: list, reserved: tuple = ()) -> dict:
    """{term: file name}. names are the lights or groups; reserved are the terms the tool adds itself. A name that
    is a reserved term, and two terms that give one file name (on a file system that ignores case too), are refused."""
    files: dict = {}
    taken: dict = {}
    for name in names:
        if name.casefold() in reserved:
            raise ProbeError(f"{name!r} is the name of a term this tool writes itself: give that light a group, --group NAME={name}")
    for name in [*names, *reserved]:
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
        if safe.casefold() in taken:
            raise ProbeError(f"{taken[safe.casefold()]!r} and {name!r} would both be written to split_{safe}.png: "
                             "name the groups yourself with --group NAME=LIGHT[,LIGHT...]")
        taken[safe.casefold()] = name
        files[name] = f"split_{safe}.png"
    return files


def file_sha256(path) -> str | None:
    if not path or not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---- Blender ----------------------------------------------------------------------------------------------------

def log(*parts):
    print("STUDIO_PROBE", *parts, flush=True)


def _r(v, n=5):
    return [round(float(x), n) for x in v] if hasattr(v, "__len__") else round(float(v), n)


def _plain_lamp_nodes(tree) -> bool:
    """True for a new lamp's own tree: one Emission at strength 1, white, nothing linked into it."""
    nodes = list(tree.nodes)
    emission = [n for n in nodes if n.type == "EMISSION"]
    if len(emission) != 1 or any(n.type not in ("EMISSION", "OUTPUT_LIGHT") for n in nodes):
        return False
    colour, strength = emission[0].inputs["Color"], emission[0].inputs["Strength"]
    return (not colour.is_linked and not strength.is_linked and abs(strength.default_value - 1.0) < 1e-6
            and all(abs(c - 1.0) < 1e-6 for c in colour.default_value[:3]))


def inventory() -> dict:
    scene = bpy.context.scene
    lights = []
    for o in scene.objects:
        if o.type != "LIGHT":
            continue
        d = o.data
        lamp_ev = getattr(d, "exposure", 0.0)
        e = {"name": o.name, "type": d.type, "watts": d.energy, "lamp_exposure_ev": lamp_ev, "colour": _r(d.color),
             "hide_render": o.hide_render, "location": _r(o.matrix_world.translation),
             "direction": _r(o.matrix_world.to_3x3().col[2] * -1.0)}
        notes = []
        # visible_camera is left out: a lamp is hidden from camera rays by default
        hidden_from = [k[8:] for k in ("visible_diffuse", "visible_glossy", "visible_transmission",
                                       "visible_volume_scatter") if not getattr(o, k, True)]
        if hidden_from:
            e["hidden_from_rays"] = hidden_from
            notes.append("hidden from " + ", ".join(hidden_from) + " rays: it lights or reflects only in the others "
                         "(a lamp hidden from glossy rays is absent from the mirror ball; from diffuse rays, from the card)")
        for k in ("diffuse_factor", "specular_factor", "transmission_factor", "volume_factor"):
            if abs(getattr(d, k, 1.0) - 1.0) > 1e-6:
                e[k] = getattr(d, k)
                notes.append(f"{k} is {getattr(d, k):g}: the card and the ball will not show the same lamp strength")
        if getattr(d, "use_nodes", False) and d.node_tree and not _plain_lamp_nodes(d.node_tree):
            e["nodes"] = sorted(n.type for n in d.node_tree.nodes)
            notes.append("the lamp has a node tree: its strength and colour come from the nodes, not from watts and colour")
        if getattr(d, "use_temperature", False):
            e["temperature_k"] = d.temperature
            notes.append("a colour temperature tints the lamp: the grey value changes with it")
        if not getattr(d, "use_shadow", True):
            notes.append("casts no shadow")
        if d.type == "AREA":
            sx, sy, _ = o.matrix_world.to_scale()
            area = lamp_area(d.shape, d.size, d.size_y, (sx, sy))
            e.update(shape=d.shape, size=_r(d.size), size_y=_r(d.size_y), spread_degrees=round(math.degrees(d.spread), 2),
                     area_m2=area, predicted_radiance=predicted_radiance(d.energy * 2.0 ** lamp_ev, area))
            if not getattr(d, "normalize", True):
                e["predicted_radiance"] = None
                notes.append("normalize is off: the strength no longer divides by the area, so the rule does not apply")
            if abs(math.degrees(d.spread) - 180.0) > 0.5:
                notes.append("spread is not 180 degrees: the rule was not measured for this")
            if d.shape not in ("RECTANGLE", "SQUARE"):
                notes.append(f"shape {d.shape}: the rule was measured on rectangles only")
            if any(n.startswith(("the lamp has a node tree", "a colour temperature")) for n in notes):
                notes.append("the predicted radiance ignores the notes above: trust the ball")
        linking = getattr(o, "light_linking", None)
        for kind in ("receiver_collection", "blocker_collection"):
            c = getattr(linking, kind, None) if linking else None
            if c is not None:
                e[kind] = {"name": c.name, "objects": sorted(x.name for x in c.all_objects)}
                if kind == "receiver_collection":
                    notes.append(
                        f"light-linked to {c.name}: it lights only those parts, so it is absent from the mirror ball and "
                        "the card. Measure it on one of those parts with `split`")
        if notes:
            e["notes"] = notes
        lights.append(e)
    world = {"name": scene.world.name if scene.world else None, "backgrounds": [], "environment_images": [], "mapping": []}
    if scene.world and scene.world.use_nodes:
        for n in scene.world.node_tree.nodes:
            if n.type == "BACKGROUND":
                s = n.inputs["Strength"]
                world["backgrounds"].append({"node": n.name, "strength": "driven by a link" if s.is_linked else s.default_value,
                                             "colour_linked": n.inputs["Color"].is_linked})
            elif n.type == "TEX_ENVIRONMENT" and n.image:
                world["environment_images"].append({"node": n.name, "image": n.image.name, "size": list(n.image.size),
                                                    "projection": n.projection})
            elif n.type == "MAPPING":
                world["mapping"].append({"node": n.name, "vector_type": n.vector_type,
                                         "rotation_degrees": _r([math.degrees(a) for a in n.inputs["Rotation"].default_value], 3),
                                         "note": "rotates the lookup vector, so the environment turns the other way: "
                                                 "confirm the direction on the mirror ball"})
    v = scene.view_settings
    cycles = getattr(scene, "cycles", None)
    return {"blender": bpy.app.version_string, "file_sha256": file_sha256(bpy.data.filepath), "engine": scene.render.engine,
            "view": {"view_transform": v.view_transform, "look": v.look, "exposure": v.exposure, "gamma": v.gamma},
            "film_exposure": getattr(cycles, "film_exposure", None),
            "sample_clamp": [getattr(cycles, "sample_clamp_direct", None), getattr(cycles, "sample_clamp_indirect", None)],
            "lights": lights, "world": world,
            "rule": "predicted_radiance = watts / (pi * area_m2); a prediction to confirm on the mirror ball"}


def hide(names: list) -> dict:
    """Hide the named objects with their children, or a collection's objects. A lamp is hidden only when named itself:
    lamps parented to the product or filed in its collection are part of the studio being measured."""
    hidden, kept = set(), set()
    for name in names:
        if name in bpy.data.objects:
            o = bpy.data.objects[name]
            hidden.add(o)
            found = o.children_recursive
        elif name in bpy.data.collections:
            found = bpy.data.collections[name].all_objects
        else:
            raise ProbeError(f"--hide: no object or collection named {name!r}")
        hidden |= {x for x in found if x.type != "LIGHT"}
        kept |= {x.name for x in found if x.type == "LIGHT"}
    kept -= {o.name for o in hidden}
    for o in hidden:
        o.hide_render = True
    if kept:
        log("lamps under a hidden name stay lit (name one to hide it):", ", ".join(sorted(kept)))
    return {"objects_hidden": len(hidden), "lamps_kept_lit": sorted(kept)}


NEUTRAL = (("render", "use_compositing", False), ("render", "use_sequencer", False), ("render", "use_border", False),
           ("view_settings", "use_curve_mapping", False), ("view_settings", "use_white_balance", False),
           ("cycles", "film_exposure", 1.0), ("cycles", "sample_clamp_direct", 0.0), ("cycles", "sample_clamp_indirect", 0.0),
           ("cycles", "use_denoising", False))


def linear_output(scene, exposure: float, size: int, samples: int) -> dict:
    """Set the scene (in memory) so that a pixel is radiance x 2**exposure, sRGB-encoded. Returns what was changed."""
    if scene.render.engine != "CYCLES":
        raise ProbeError(f"the scene renders with {scene.render.engine}: this tool measures Cycles")
    changed = {}
    for owner, name, neutral in NEUTRAL:
        target = getattr(scene, owner)
        if hasattr(target, name):                         # properties differ between Blender versions
            if getattr(target, name) != neutral:
                changed[f"{owner}.{name}"] = getattr(target, name)
            setattr(target, name, neutral)
    for layer in scene.view_layers:                       # an override would replace the ball's mirror and the card's white
        if layer.material_override is not None:
            changed[f"view_layers[{layer.name!r}].material_override"] = layer.material_override.name
            layer.material_override = None
    display = scene.display_settings
    if display.display_device != "sRGB":
        changed["display_settings.display_device"] = display.display_device
        try:
            display.display_device = "sRGB"
        except TypeError:
            raise ProbeError(f"the colour configuration has no sRGB display (it uses {display.display_device!r}): "
                             "the codes cannot be read as sRGB. Render with Blender's own configuration") from None
    v = scene.view_settings
    changed["view_settings"] = {"view_transform": v.view_transform, "look": v.look, "exposure": v.exposure, "gamma": v.gamma}
    v.view_transform, v.look, v.exposure, v.gamma = "Standard", "None", exposure, 1.0
    if hasattr(scene.render.image_settings, "color_management"):
        scene.render.image_settings.color_management = "FOLLOW_SCENE"
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.cycles.samples = samples
    return changed


def render(scene, path: str) -> None:
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    log("rendered", os.path.basename(path))


def _material(name: str, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, value in inputs.items():
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value
    return m


def _mesh_object(name: str, verts, faces, material, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    mesh.materials.append(material)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def _sphere(radius: float, segments=128, rings=64):
    verts, faces = [(0.0, 0.0, radius)], []
    for i in range(1, rings):
        t = math.pi * i / rings
        verts += [(radius * math.sin(t) * math.cos(2 * math.pi * j / segments), radius * math.sin(t) * math.sin(2 * math.pi * j / segments),
                   radius * math.cos(t)) for j in range(segments)]
    verts.append((0.0, 0.0, -radius))
    faces += [(0, 1 + j, 1 + (j + 1) % segments) for j in range(segments)]
    for i in range(rings - 2):
        a, b = 1 + i * segments, 1 + (i + 1) * segments
        faces += [(a + j, b + j, b + (j + 1) % segments, a + (j + 1) % segments) for j in range(segments)]
    last, a = len(verts) - 1, 1 + (rings - 2) * segments
    faces += [(last, a + (j + 1) % segments, a + j) for j in range(segments)]
    return verts, faces


def probe(out: str, at, radius: float, view, exposure, size: int, samples: int, hidden: list) -> dict:
    from mathutils import Vector
    scene = bpy.context.scene
    before = file_sha256(bpy.data.filepath)
    n_hidden = hide(hidden)
    info = inventory()
    if exposure is None:
        peak = max([lt.get("predicted_radiance") or 0.0 for lt in info["lights"] if not lt["hide_render"]] + [1.0])
        exposure = exposure_for(peak)
    neutralised = linear_output(scene, exposure, size, samples)
    centre, direction = Vector(at), Vector(view)
    if direction.length == 0:
        raise ProbeError("--view must not be 0,0,0")
    direction.normalize()
    ball = _mesh_object("STUDIO_PROBE_BALL", *_sphere(radius), _material("STUDIO_PROBE_MIRROR", **{
        "Base Color": (1, 1, 1, 1), "Metallic": 1.0, "Roughness": 0.0}), smooth=True)
    ball.location = centre
    r = radius
    card = _mesh_object("STUDIO_PROBE_CARD", [(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [(0, 1, 2, 3)], _material(
        "STUDIO_PROBE_WHITE", **{"Base Color": (0.8, 0.8, 0.8, 1), "Roughness": 1.0, "Specular IOR Level": 0.0, "Metallic": 0.0}))
    card.location = centre
    card.rotation_mode = "QUATERNION"
    card.rotation_quaternion = direction.to_track_quat("Z", "Y")
    cam_data = bpy.data.cameras.new("STUDIO_PROBE_CAM")
    cam_data.type, cam_data.ortho_scale, cam_data.clip_start, cam_data.clip_end = "ORTHO", radius * 2.2, radius * 0.5, radius * 200
    cam = bpy.data.objects.new("STUDIO_PROBE_CAM", cam_data)
    scene.collection.objects.link(cam)
    cam.location = centre + direction * radius * 20
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = direction.to_track_quat("Z", "Y")
    scene.camera = cam
    bpy.context.view_layer.update()
    os.makedirs(out, exist_ok=True)
    for name, shown in (("ball", ball), ("card", card)):
        ball.hide_render, card.hide_render = shown is not ball, shown is not card
        render(scene, os.path.join(out, f"probe_{name}.png"))
    result = {"tool": "studio_probe.py probe", "exposure": exposure, "size": size, "samples": samples, "at": list(at),
              "view": _r(direction), "radius": radius, "card_albedo": 0.8, **n_hidden,
              "camera_up": _r(cam.matrix_world.to_3x3().col[1]), "camera_right": _r(cam.matrix_world.to_3x3().col[0]),
              "radiance": "srgb_to_linear(code) / 2**exposure", "neutralised": neutralised, "inventory": info,
              "file_sha256_before": before, "file_sha256_after": file_sha256(bpy.data.filepath)}
    with open(os.path.join(out, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    if before != result["file_sha256_after"]:
        raise ProbeError("the .blend changed on disk during the run")
    return result


def split(out: str, camera: str, group_args: list, exposure, size: int, samples: int, hidden: list) -> dict:
    scene = bpy.context.scene
    before = file_sha256(bpy.data.filepath)
    n_hidden = hide(hidden)
    if camera not in bpy.data.objects or bpy.data.objects[camera].type != "CAMERA":
        raise ProbeError(f"--camera: no camera named {camera!r}")
    lamps = {o.name: o for o in scene.objects if o.type == "LIGHT" and not o.hide_render}
    if not lamps:
        raise ProbeError("no light is visible to the renderer")
    strengths = []
    if scene.world and scene.world.use_nodes:
        for n in scene.world.node_tree.nodes:
            if n.type == "BACKGROUND":
                s = n.inputs["Strength"]
                if s.is_linked:
                    raise ProbeError(f"world node {n.name!r} has a driven Strength: it cannot be set to 0. Unlink it in the copy first")
                strengths.append((s, s.default_value))
    named = parse_groups(group_args, list(lamps))
    if named:
        rest = [n for n in lamps if not any(n in g for g in named.values())]
        groups = {**{k: (v, False) for k, v in named.items()}, "rest": (rest, True)}
    else:
        groups = {**{n: ([n], False) for n in lamps}, "world": ([], True)}
    groups["full"] = (list(lamps), True)
    files = split_files(list(named) if named else list(lamps), ("rest", "full") if named else ("world", "full"))
    neutralised = linear_output(scene, 0.0 if exposure is None else exposure, size, samples)
    scene.camera = bpy.data.objects[camera]
    os.makedirs(out, exist_ok=True)
    for name, (members, world_on) in groups.items():
        for lamp_name, o in lamps.items():
            o.hide_render = lamp_name not in members
        for strength, value in strengths:
            strength.default_value = value if world_on else 0.0
        render(scene, os.path.join(out, files[name]))
    for o in lamps.values():
        o.hide_render = False
    for strength, value in strengths:
        strength.default_value = value
    result = {"tool": "studio_probe.py split", "camera": camera, "exposure": scene.view_settings.exposure, "size": size,
              "samples": samples, "groups": {k: {"lights": v[0], "world": v[1], "file": files[k]} for k, v in groups.items()},
              "world_backgrounds": len(strengths), **n_hidden, "radiance": "srgb_to_linear(code) / 2**exposure",
              "neutralised": neutralised,
              "file_sha256_before": before, "file_sha256_after": file_sha256(bpy.data.filepath)}
    with open(os.path.join(out, "split.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    if before != result["file_sha256_after"]:
        raise ProbeError("the .blend changed on disk during the run")
    return result


# ---- tests ------------------------------------------------------------------------------------------------------

def self_test() -> int:
    failures = []

    def expect(name, got, want, tol=0.0):
        ok = abs(got - want) <= tol if isinstance(want, float) and got is not None else got == want
        if not ok:
            failures.append(f"{name}: got {got!r}, expected {want!r}")

    def refused(name, fn, *args):
        try:
            fn(*args)
        except ProbeError:
            return
        failures.append(f"{name}: accepted")

    expect("linear 0", srgb_to_linear(0.0), 0.0, 1e-12)
    expect("linear 1", srgb_to_linear(1.0), 1.0, 1e-12)
    expect("linear mid", srgb_to_linear(0.5), 0.21404114, 1e-7)
    expect("radiance at -4 EV", radiance_from_code(1.0, -4.0), 16.0, 1e-9)
    expect("radiance at +1 EV", radiance_from_code(1.0, 1.0), 0.5, 1e-9)
    expect("rectangle area", lamp_area("RECTANGLE", 0.4, 0.25), 0.1, 1e-12)
    expect("square ignores size_y", lamp_area("SQUARE", 0.5, 9.0), 0.25, 1e-12)
    expect("scaled rectangle", lamp_area("RECTANGLE", 0.4, 0.25, (2.0, -2.0)), 0.4, 1e-12)
    expect("disk area", lamp_area("DISK", 1.0, 9.0), math.pi / 4, 1e-12)
    expect("ellipse area", lamp_area("ELLIPSE", 1.0, 0.5), math.pi / 8, 1e-12)
    expect("radiance rule", predicted_radiance(100.0, 0.1), 100.0 / (math.pi * 0.1), 1e-9)
    expect("no area, no prediction", predicted_radiance(100.0, 0.0), None)
    expect("exposure keeps headroom", radiance_from_code(1.0, exposure_for(14.3)) > 14.3 / 0.8, True)
    expect("exposure is the largest such", radiance_from_code(1.0, exposure_for(14.3) + 1) > 14.3 / 0.8, False)
    expect("exposure of nothing", exposure_for(0.0), 0)
    expect("vector", parse_vector("0,0.5,-1"), (0.0, 0.5, -1.0))
    refused("two numbers", parse_vector, "0,1")
    refused("a word", parse_vector, "a,b,c")
    refused("infinity", parse_vector, "0,0,inf")
    expect("groups", parse_groups(["key=Key", "cards=Fill,Rear"], ["Key", "Fill", "Rear", "Top"]), {"key": ["Key"], "cards": ["Fill", "Rear"]})
    refused("unknown light", parse_groups, ["key=Nope"], ["Key"])
    refused("light in two groups", parse_groups, ["a=Key", "b=Key"], ["Key"])
    refused("reserved name", parse_groups, ["full=Key"], ["Key"])
    refused("no members", parse_groups, ["key="], ["Key"])
    refused("no equals sign", parse_groups, ["key"], ["Key"])
    expect("file names", split_files(["Key.L"], ("rest", "full")), {"Key.L": "split_Key_L.png", "rest": "split_rest.png", "full": "split_full.png"})
    refused("two names, one file", split_files, ["Key.L", "Key_L"], ("full",))
    refused("names that differ in case only", split_files, ["Key", "key"], ("full",))
    for lamp in ("full", "world", "World", "FULL"):
        refused(f"a light named {lamp}", split_files, ["Key", lamp], ("world", "full"))
    expect("a light named rest is a term only with --group", list(split_files(["rest"], ("world", "full"))), ["rest", "world", "full"])
    expect("digest of nothing", file_sha256(""), None)
    for line in failures:
        print("FAIL", line)
    print("studio_probe.py self-test: " + ("FAILED" if failures else "ok (plain Python; --blender-test measures in Blender)"))
    return 1 if failures else 0


def blender_test(scratch: str) -> int:
    """A generated studio: one area lamp over the origin and a grey world. Measures the radiance rule and the split."""
    if bpy is None:
        print("studio_probe.py --blender-test runs inside Blender")
        return 2
    failures = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    world = bpy.data.worlds.new("TEST_WORLD")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
    scene.world = world
    # Settings a real master may carry, each of which would falsify the reading if it were left on.
    scene.cycles.film_exposure, scene.cycles.sample_clamp_direct, scene.cycles.sample_clamp_indirect = 2.0, 1.0, 1.0
    scene.cycles.use_denoising = True
    scene.render.use_border, scene.render.border_max_x, scene.render.border_max_y = True, 0.2, 0.2
    bpy.context.view_layer.material_override = _material("TEST_OVERRIDE", **{"Base Color": (0, 0, 0, 1), "Roughness": 1.0})
    try:
        scene.display_settings.display_device = "Display P3"
    except TypeError:
        log("no second display device in this configuration: the display pin is not exercised")
    scene.view_settings.view_transform, scene.view_settings.exposure, scene.view_settings.gamma = "AgX", 1.5, 1.2
    lamps = {}
    for name, watts, sx, sy, location in (("Key", 20.0, 0.4, 0.25, (0, 0, 1.0)), ("Side", 10.0, 0.2, 0.2, (0.9, 0, 0.45))):
        d = bpy.data.lights.new(name, "AREA")
        d.shape, d.size, d.size_y, d.energy = "RECTANGLE", sx, sy, watts
        if name == "Key" and hasattr(d, "exposure"):
            d.exposure = 1.0                                                      # 20 W at +1 EV is 40 W
        elif name == "Key":
            d.energy = 40.0
        o = bpy.data.objects.new(name, d)
        scene.collection.objects.link(o)
        o.location = location
        o.rotation_mode = "QUATERNION"
        from mathutils import Vector
        o.rotation_quaternion = (-Vector(location)).to_track_quat("-Z", "Y")      # each lamp faces the origin
        lamps[name] = o
    floor = _mesh_object("PRODUCT", [(-1, -1, -0.2), (1, -1, -0.2), (1, 1, -0.2), (-1, 1, -0.2)], [(0, 1, 2, 3)], _material(
        "PRODUCT_GREY", **{"Base Color": (0.5, 0.5, 0.5, 1), "Roughness": 1.0, "Specular IOR Level": 0.0}))
    lamps["Key"].parent = floor                                                   # a lamp under the product must stay lit
    cam_data = bpy.data.cameras.new("CAM")
    cam_data.type, cam_data.ortho_scale = "ORTHO", 1.0
    cam = bpy.data.objects.new("CAM", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0, 0, 0.8)
    bpy.context.view_layer.update()

    def read_png16(path):
        img = bpy.data.images.load(path)
        w, h = img.size
        if not img.is_float:
            raise ProbeError(f"expected a 16-bit PNG: {path}")
        px = list(img.pixels)                            # RGBA, scene-linear, bottom row first
        bpy.data.images.remove(img)
        return w, h, px

    def mean(image, cx, cy, half):
        w, h, px = image
        total = n = 0
        for y in range(int(cy * h) - half, int(cy * h) + half + 1):
            for x in range(int(cx * w) - half, int(cx * w) + half + 1):
                total += sum(px[(y * w + x) * 4 + c] for c in range(3)) / 3
                n += 1
        return total / n

    info = inventory()
    key = next(lt for lt in info["lights"] if lt["name"] == "Key")
    if abs(key["predicted_radiance"] / (40.0 / (math.pi * 0.1)) - 1.0) > 1e-5:        # lamp sizes are 32-bit floats
        failures.append(f"inventory: predicted radiance {key['predicted_radiance']}")
    out = os.path.join(scratch, "probe")
    result = probe(out, (0.0, 0.0, 0.0), 0.02, (0.0, 0.0, 1.0), None, 256, 64, ["PRODUCT"])
    ball = read_png16(os.path.join(out, "probe_ball.png"))
    # The ball's centre reflects straight up, into the middle of the key lamp. Blender loads a 16-bit PNG as
    # scene-linear floats, so the pixel is radiance x 2**exposure, and the world behind the lamp adds 0.5.
    seen = mean(ball, 0.5, 0.5, 3) / 2.0 ** result["exposure"]
    rule = key["predicted_radiance"] + 0.5
    log(f"key lamp in the mirror ball: {seen:.3f}; rule P/(pi A) plus the world behind it: {rule:.3f}; exposure {result['exposure']} EV")
    if result["lamps_kept_lit"] != ["Key"] or result["objects_hidden"] != 1:
        failures.append(f"hide: the lamp parented to the product was not kept: {result['lamps_kept_lit']}, {result['objects_hidden']}")
    if [abs(round(x)) for x in result["camera_up"]] != [0, 1, 0] or [abs(round(x)) for x in result["camera_right"]] != [1, 0, 0]:
        failures.append(f"probe: camera up/right not recorded as expected: {result['camera_up']}, {result['camera_right']}")
    if abs(seen / rule - 1.0) > 0.03:
        failures.append(f"radiance rule: the ball shows {seen:.3f}, P/(pi A) + world gives {rule:.3f}. This Blender "
                        "does not follow the documented rule: calibrate from the ball, not from the rule")
    floor.hide_render = False
    out = os.path.join(scratch, "split")
    split_result = split(out, "CAM", ["key=Key"], -3.0, 128, 64, [])
    terms = {k: mean(read_png16(os.path.join(out, v["file"])), 0.5, 0.5, 20) for k, v in split_result["groups"].items()}
    log("split on the floor, linear:", {k: round(v, 4) for k, v in terms.items()})
    for key_name in ("cycles.film_exposure", "cycles.sample_clamp_direct", "cycles.sample_clamp_indirect", "render.use_border"):
        if key_name not in result["neutralised"] or key_name in split_result["neutralised"]:
            failures.append(f"neutralised: {key_name} should be reported by the first run only (the scene stays neutral in memory)")
    if not any("material_override" in k for k in result["neutralised"]):
        failures.append("neutralised: the view layer's material override was not reported")
    if result["neutralised"]["view_settings"]["view_transform"] != "AgX":
        failures.append("neutralised: the original view transform was not recorded")
    lamps["Side"].visible_glossy = False
    lamps["Side"].data.shape = "DISK"
    side = next(lt for lt in inventory()["lights"] if lt["name"] == "Side")
    if side.get("hidden_from_rays") != ["glossy"] or not any("DISK" in n for n in side.get("notes", [])) or "nodes" in side:
        failures.append(f"inventory: ray visibility or shape not reported, or plain lamp nodes reported: {side}")
    if lamps["Side"].data.node_tree:
        lamps["Side"].data.node_tree.nodes["Emission"].inputs["Strength"].default_value = 3.0
        if "nodes" not in next(lt for lt in inventory()["lights"] if lt["name"] == "Side"):
            failures.append("inventory: a lamp whose nodes change its strength was not reported")
    if abs((terms["key"] + terms["rest"]) / terms["full"] - 1.0) > 0.03:
        failures.append(f"split: key + rest = {terms['key'] + terms['rest']:.4f}, full = {terms['full']:.4f}")
    if not terms["key"] > terms["rest"] > 0:
        failures.append(f"split: unexpected terms {terms}")
    if any(o.hide_render for o in lamps.values()) or world.node_tree.nodes["Background"].inputs["Strength"].default_value != 0.5:
        failures.append("split: lights or world strength were not restored")
    for line in failures:
        print("FAIL", line)
    print("studio_probe.py blender-test: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main(argv) -> int:
    parser = argparse.ArgumentParser(prog="studio_probe.py", description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true", help="plain-Python checks")
    parser.add_argument("--blender-test", metavar="DIR", help="measure a generated studio in DIR (inside Blender)")
    sub = parser.add_subparsers(dest="command")
    inv = sub.add_parser("inventory", help="lights, light linking, world and view transform as JSON")
    inv.add_argument("--out", help="write the JSON here instead of printing it")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", required=True, help="output folder")
    common.add_argument("--hide", action="append", default=[], metavar="NAME", help="object (with its children) or collection to hide; repeatable")
    common.add_argument("--exposure", type=float, help="EV of the linear render")
    common.add_argument("--samples", type=int, default=256)
    pr = sub.add_parser("probe", parents=[common], help="mirror ball and white card, product hidden")
    pr.add_argument("--at", default="0,0,0", help="where the product's reflective parts are, in open air (X,Y,Z, metres)")
    pr.add_argument("--radius", type=float, default=0.02)
    pr.add_argument("--view", default="0,0,1", help="direction from the probe towards the camera")
    pr.add_argument("--size", type=int, default=512)
    sp = sub.add_parser("split", parents=[common], help="one linear render per group of light sources")
    sp.add_argument("--camera", required=True)
    sp.add_argument("--group", action="append", default=[], metavar="NAME=LIGHT,LIGHT")
    sp.add_argument("--size", type=int, default=1024)
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.blender_test:
        return blender_test(args.blender_test)
    if args.command is None:
        parser.print_help()
        return 2
    if bpy is None:
        print("studio_probe.py: this command runs inside Blender (see --help)", file=sys.stderr)
        return 2
    if args.command == "inventory":
        text = json.dumps(inventory(), indent=1)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text + "\n")
            log("inventory written:", args.out)
        else:
            print("STUDIO_PROBE_JSON=" + json.dumps(json.loads(text), sort_keys=True))
        return 0
    if args.size < 16 or args.samples < 1:
        raise ProbeError("--size must be at least 16 and --samples at least 1")
    if args.command == "probe":
        if not args.hide:
            raise ProbeError("probe needs --hide: the product must not be in its own studio measurement")
        if args.radius <= 0:
            raise ProbeError("--radius must be positive")
        r = probe(args.out, parse_vector(args.at), args.radius, parse_vector(args.view), args.exposure, args.size, args.samples, args.hide)
        log(f"probe written to {args.out} at {r['exposure']} EV")
    else:
        r = split(args.out, args.camera, args.group, args.exposure, args.size, args.samples, args.hide)
        log(f"split written to {args.out}: {', '.join(r['groups'])}")
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    except ProbeError as error:
        print("STUDIO_PROBE_ERROR", error, file=sys.stderr)
        code = 1
    except Exception:  # Blender exits 0 after an uncaught exception unless --python-exit-code is given
        import traceback
        traceback.print_exc()
        code = 1
    sys.exit(code)
