#!/usr/bin/env python3
"""Headless Blender 5.3 asset builder for GirlShooter AAA anime overhaul."""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHINO_VRM = os.path.join(ROOT, "Assets", "Characters", "Shino", "Shino.vrm")
VESPER_GLB = os.path.join(ROOT, "Assets", "Characters", "Vesper", "VesperOutfit.glb")
WEAPONS_DIR = os.path.join(ROOT, "Assets", "Env", "Harbor", "Weapons")
MESHES_DIR = os.path.join(ROOT, "Assets", "Env", "Harbor", "Meshes")

os.makedirs(os.path.dirname(VESPER_GLB), exist_ok=True)
os.makedirs(WEAPONS_DIR, exist_ok=True)
os.makedirs(MESHES_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission is not None:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emission
                bsdf.inputs["Emission Strength"].default_value = emission_strength
            elif "Emission" in bsdf.inputs:
                bsdf.inputs["Emission"].default_value = emission
    return mat


def set_smooth(obj, angle_deg=38.0):
    if obj.type != "MESH":
        return
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()


def auto_uv(obj):
    if obj.type != "MESH" or len(obj.data.polygons) == 0:
        return
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")


def add_bevel(obj, width=0.004, segments=2):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(32.0)
    return mod


def apply_all_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        if mod.type == "ARMATURE":
            continue
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass


def add_box(name, center, size, mat, rot=(0, 0, 0), bevel=0.003, segments=2):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.append(mat)
    if bevel > 0:
        add_bevel(obj, bevel, segments)
        apply_all_modifiers(obj)
    set_smooth(obj)
    return obj


def add_cyl(name, center, radius, depth, mat, rot=(0, 0, 0), verts=24, bevel=0.002, end_fill_type="NGON", solidify=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center, rotation=rot,
                                        end_fill_type=end_fill_type)
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        obj.data.materials.append(mat)
    if solidify > 0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = solidify
        sol.offset = 1.0
        apply_all_modifiers(obj)
    if bevel > 0 and end_fill_type != "NOTHING":
        add_bevel(obj, bevel, 2)
        apply_all_modifiers(obj)
    set_smooth(obj)
    return obj


def cylindrical_uv(obj, z_scale=1.4):
    if obj.type != "MESH" or len(obj.data.polygons) == 0:
        return
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    uv_layer = obj.data.uv_layers.active.data
    verts = obj.data.vertices
    for poly in obj.data.polygons:
        angles = []
        for li in poly.loop_indices:
            co = verts[obj.data.loops[li].vertex_index].co
            ang = math.atan2(co.y, co.x) / (2.0 * math.pi) + 0.5
            angles.append(ang)
        # Prevent seam wrap stretching across 0/1 boundary
        span = max(angles) - min(angles)
        for li, ang in zip(poly.loop_indices, angles):
            co = verts[obj.data.loops[li].vertex_index].co
            u = ang + 1.0 if (span > 0.5 and ang < 0.5) else ang
            uv_layer[li].uv = (u, co.z * z_scale)


def planar_uv(obj, scale_x=2.0, scale_z=1.4):
    if obj.type != "MESH" or len(obj.data.polygons) == 0:
        return
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    uv_layer = obj.data.uv_layers.active.data
    verts = obj.data.vertices
    for poly in obj.data.polygons:
        for li in poly.loop_indices:
            co = verts[obj.data.loops[li].vertex_index].co
            uv_layer[li].uv = (co.x * scale_x + 0.5, co.z * scale_z)


def join_objects(objs, name, skip_uv_mats=None, run_auto_uv=True):
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = name
    if skip_uv_mats:
        # Preserve planar 0..1 UVs on display quads; smart-project only non-display faces
        if not res.data.uv_layers:
            res.data.uv_layers.new(name="UVMap")
        skip_idxs = {i for i, m in enumerate(res.data.materials) if m and m.name in skip_uv_mats}
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        for poly in res.data.polygons:
            poly.select = poly.material_index not in skip_idxs
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01)
        bpy.ops.object.mode_set(mode="OBJECT")
    elif run_auto_uv:
        auto_uv(res)
    set_smooth(res)
    return res


def loft_rings(name, rings, mat, closed_loop=True, cap_ends=False, material_per_ring=None, materials=None):
    """Build a smooth quad mesh from a list of rings; each ring is a list of Vector."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    n_rings = len(rings)
    n_pts = len(rings[0])
    verts = [[bm.verts.new(p) for p in ring] for ring in rings]
    for r in range(n_rings - 1):
        count = n_pts if closed_loop else n_pts - 1
        for i in range(count):
            ni = (i + 1) % n_pts
            f = bm.faces.new((verts[r][i], verts[r][ni], verts[r + 1][ni], verts[r + 1][i]))
            if material_per_ring is not None:
                f.material_index = material_per_ring[r]
    if cap_ends and closed_loop:
        bm.faces.new(list(reversed(verts[0])))
        bm.faces.new(verts[-1])
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if materials:
        for m in materials:
            obj.data.materials.append(m)
    elif mat:
        obj.data.materials.append(mat)
    auto_uv(obj)
    set_smooth(obj)
    return obj


# ==============================================================================
# PART A: APLAYBOX / ZZZ-STANDARD VESPER REMODELING (HAIR + HEADSET + OUTFIT)
# ==============================================================================
def extract_skin_reference(body_obj):
    """Duplicate Body mesh keeping ONLY slot 0 (pure skin polygons)."""
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.duplicate()
    skin = bpy.context.active_object
    skin.name = "SkinRef"

    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(skin.data)
    to_del = [f for f in bm.faces if f.material_index != 0]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bmesh.update_edit_mesh(skin.data)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")
    return skin


def extract_bisected_shell(skin_obj, name, z_min, z_max, offset, mat, solidify=0.0018,
                           side_lock=0, x_max=None, y_min=None, subdiv=0, smooth_iters=1,
                           x_min_plane=None, x_max_plane=None):
    """Clone SkinRef, bisect exact planar seams at z_min/z_max (plus optional X planes) for razor-crisp conformal cloth hems."""
    bpy.ops.object.select_all(action="DESELECT")
    skin_obj.select_set(True)
    bpy.context.view_layer.objects.active = skin_obj
    bpy.ops.object.duplicate()
    obj = bpy.context.active_object
    obj.name = name

    obj.modifiers.clear()
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(obj.data)
    margin = 0.055
    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z < z_min - margin or c.z > z_max + margin:
            to_del.append(f)
        elif side_lock < 0 and c.x > 0.001:
            to_del.append(f)
        elif side_lock > 0 and c.x < -0.001:
            to_del.append(f)
        elif x_max is not None and abs(c.x) > x_max + 0.025:
            to_del.append(f)
        elif y_min is not None and c.y < y_min - 0.025:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    def bisect_all(plane_co, plane_no, clear_inner, clear_outer):
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        if geom:
            bmesh.ops.bisect_plane(
                bm, geom=geom, dist=0.0001,
                plane_co=plane_co, plane_no=plane_no,
                clear_inner=clear_inner, clear_outer=clear_outer
            )

    bisect_all((0, 0, z_min), (0, 0, 1), True, False)
    bisect_all((0, 0, z_max), (0, 0, 1), False, True)
    if x_min_plane is not None:
        bisect_all((x_min_plane, 0, 0), (1, 0, 0), True, False)
    if x_max_plane is not None:
        bisect_all((x_max_plane, 0, 0), (1, 0, 0), False, True)
    if x_max is not None and x_min_plane is None and x_max_plane is None:
        bisect_all((-x_max, 0, 0), (1, 0, 0), True, False)
        bisect_all((x_max, 0, 0), (1, 0, 0), False, True)

    bmesh.update_edit_mesh(obj.data)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")

    if len(obj.data.polygons) == 0:
        raise RuntimeError(f"Empty bisected shell for {name}")
    for f in obj.data.polygons:
        f.material_index = 0

    if smooth_iters > 0:
        smod = obj.modifiers.new("Smooth", "SMOOTH")
        smod.factor = 0.25
        smod.iterations = smooth_iters
    dmod = obj.modifiers.new("Displace", "DISPLACE")
    dmod.strength = offset
    dmod.mid_level = 0.0
    if solidify > 0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = solidify
        sol.offset = 1.0
        sol.use_rim = True
    if subdiv > 0:
        sub = obj.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = subdiv
        sub.render_levels = subdiv
    apply_all_modifiers(obj)
    if side_lock != 0:
        lim = -0.003 if side_lock < 0 else 0.003
        for v in obj.data.vertices:
            v.co.x = min(v.co.x, lim) if side_lock < 0 else max(v.co.x, lim)
    auto_uv(obj)
    set_smooth(obj)
    return obj


def extract_shell_from_skin(skin_obj, name, keep_face_fn, offset, mat, solidify=0.003,
                            subdiv=1, smooth_iters=3, hem_height=None):
    """Duplicate faces from SkinRef matching keep_face_fn(center), inflate outward, solidify, subdivide."""
    bpy.ops.object.select_all(action="DESELECT")
    skin_obj.select_set(True)
    bpy.context.view_layer.objects.active = skin_obj
    bpy.ops.object.duplicate()
    obj = bpy.context.active_object
    obj.name = name

    obj.modifiers.clear()
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(obj.data)
    to_del = [f for f in bm.faces if not keep_face_fn(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    if hem_height is not None:
        bmesh.ops.bisect_plane(
            bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
            dist=0.0001, plane_co=(0, 0, hem_height), plane_no=(0, 0, 1),
            clear_inner=True, clear_outer=False)
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")

    if len(obj.data.polygons) == 0:
        raise RuntimeError(f"Empty shell for {name}")

    for f in obj.data.polygons:
        f.material_index = 0

    if smooth_iters > 0:
        smod = obj.modifiers.new("Smooth", "SMOOTH")
        smod.factor = 0.45
        smod.iterations = smooth_iters
    dmod = obj.modifiers.new("Displace", "DISPLACE")
    dmod.strength = offset
    dmod.mid_level = 0.0
    if solidify > 0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = solidify
        sol.offset = 1.0
        sol.use_rim = True
    if subdiv > 0:
        sub = obj.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = subdiv
        sub.render_levels = subdiv
    apply_all_modifiers(obj)
    auto_uv(obj)
    set_smooth(obj)
    return obj


def transfer_weights_only(obj, skin_obj, side_lock=0, smooth_weights=0, enforce_lr_split=False):
    """Transfer bone weights from skin onto a single part and optionally hard-lock all vertices to L (-1) or R (+1)."""
    obj.vertex_groups.clear()
    for vg in skin_obj.vertex_groups:
        obj.vertex_groups.new(name=vg.name)

    dt = obj.modifiers.new("TransferWeights", "DATA_TRANSFER")
    dt.object = skin_obj
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=dt.name)

    if side_lock != 0:
        bad_tag = "_R_" if side_lock < 0 else "_L_"
        bad_vgs = [vg for vg in obj.vertex_groups if bad_tag in vg.name]
        all_idx = [v.index for v in obj.data.vertices]
        if all_idx:
            for vg in bad_vgs:
                vg.remove(all_idx)
    elif enforce_lr_split:
        left_vgs = [vg for vg in obj.vertex_groups if "_L_" in vg.name]
        right_vgs = [vg for vg in obj.vertex_groups if "_R_" in vg.name]
        for v in obj.data.vertices:
            if v.co.x < -0.002:
                for vg in right_vgs:
                    vg.remove([v.index])
            elif v.co.x > 0.002:
                for vg in left_vgs:
                    vg.remove([v.index])

    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    if smooth_weights > 0:
        bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=smooth_weights)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def transfer_weights_and_bind(obj, skin_obj, armature_obj, smooth_weights=0, enforce_lr_split=False, side_lock=0):
    transfer_weights_only(obj, skin_obj, side_lock=side_lock, smooth_weights=smooth_weights, enforce_lr_split=enforce_lr_split)
    obj.parent = armature_obj
    arm_mod = obj.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = armature_obj


def bake_character_ao(obj, occluders=None):
    """Bake 32-ray cross-object crease AO (R) and mesh mean curvature (G) into COLOR_0 for ZZZ 3D sculptural depth."""
    from mathutils.bvhtree import BVHTree
    mesh = obj.data
    if not mesh.vertices or not mesh.polygons:
        return

    all_verts = []
    all_polys = []
    sources = [obj] + [o for o in (occluders or []) if o is not None and o != obj and o.type == "MESH"]
    for src in sources:
        m = src.data
        if not m.vertices or not m.polygons:
            continue
        mw = src.matrix_world
        base_idx = len(all_verts)
        for v in m.vertices:
            all_verts.append(mw @ v.co)
        for p in m.polygons:
            all_polys.append(tuple(base_idx + vi for vi in p.vertices))

    bvh = BVHTree.FromPolygons(all_verts, all_polys, all_triangles=False)
    reach = 0.095
    n_rays = 32
    if "Baked AO" in mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes["Baked AO"])
    layer = mesh.color_attributes.new(name="Baked AO", type="FLOAT_COLOR", domain="POINT")
    mesh.color_attributes.active_color = layer

    nbrs = [[] for _ in range(len(mesh.vertices))]
    for edge in mesh.edges:
        a, b = edge.vertices[0], edge.vertices[1]
        nbrs[a].append(b)
        nbrs[b].append(a)

    mw_obj = obj.matrix_world
    nmat = mw_obj.to_3x3()
    for idx, (v, item) in enumerate(zip(mesh.vertices, layer.data)):
        co = mw_obj @ v.co
        n = (nmat @ v.normal).normalized()
        if n.length_squared == 0:
            item.color = (1.0, 0.5, 1.0, 1.0)
            continue
        t = n.cross(Vector((0, 0, 1) if abs(n.z) < 0.94 else (0, 1, 0))).normalized()
        b = n.cross(t)
        occ = 0.0
        for s in range(n_rays):
            r = math.sqrt((s + 0.5) / n_rays)
            a = s * 2.39996323
            ray = t * (r * math.cos(a)) + b * (r * math.sin(a)) + n * math.sqrt(max(0.0, 1.0 - r * r))
            _, _, _, d = bvh.ray_cast(co + n * 0.0022, ray, reach)
            if d is not None and d > 0.0005:
                occ += 1.0 - d / reach
        ao = max(0.24, 1.0 - 0.70 * min(1.0, occ / 14.0))

        curv = 0.5
        nb = nbrs[idx]
        if nb and v.normal.length_squared > 0:
            lap = sum((mesh.vertices[j].co for j in nb), Vector((0.0, 0.0, 0.0))) / len(nb) - v.co
            concavity = lap.dot(v.normal.normalized())
            curv = max(0.0, min(1.0, 0.5 - concavity * 42.0))

        item.color = (ao, curv, 1.0, 1.0)


def _catmull_rom(points, steps=4):
    """Sample smooth 3D points along control spline."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return pts
    ext = [pts[0] - (pts[1] - pts[0])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n_steps = steps if i < len(ext) - 3 else steps + 1
        for s in range(n_steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            val = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(val)
    return out


def loft_hair_strand(name, ctrl_pts, w_root, w_tip, thick, mat, steps=4, curl_x=0.0):
    """Build a sleek 6-point arched-crescent anime hair lock with fine S-taper & root-to-tip UVs."""
    spine = _catmull_rom(ctrl_pts, steps=steps)
    n = len(spine)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    rings = []
    skull_center = Vector((0.0, 0.010, 1.510))

    for i, p in enumerate(spine):
        u_t = i / max(1, n - 1)
        width_scale = math.sin(min(1.0, 0.25 + u_t * 3.2) * (math.pi * 0.5)) * (1.0 - 0.90 * (u_t ** 1.75))
        w = (w_root * (1.0 - u_t) + w_tip * u_t) * max(0.05, width_scale)
        th = thick * max(0.06, (1.0 - 0.88 * (u_t ** 1.55)))

        tang = (spine[min(n - 1, i + 1)] - spine[max(0, i - 1)]).normalized()
        out_dir = p - skull_center
        out_dir.z *= 0.42
        if out_dir.length_squared < 1e-6:
            out_dir = Vector((0, 1, 0))
        out_dir.normalize()
        side = tang.cross(out_dir)
        if side.length_squared < 1e-6:
            side = Vector((1, 0, 0))
        side.normalize()
        out_dir = side.cross(tang).normalized()
        if out_dir.dot(p - skull_center) < 0:
            out_dir = -out_dir
            side = -side

        # 6-point sleek arched crescent profile (delicate curved outer ridge + hugged concave inner base)
        profile = [
            p + out_dir * th * 0.82,
            p + side * w * 0.62 + out_dir * th * 0.40,
            p + side * w - out_dir * th * 0.18,
            p - out_dir * th * 0.34,
            p - side * w - out_dir * th * 0.18,
            p - side * w * 0.62 + out_dir * th * 0.40,
        ]
        rings.append(([bm.verts.new(pt) for pt in profile], u_t))

    for r in range(n - 1):
        r0, _ = rings[r]
        r1, _ = rings[r + 1]
        for k in range(6):
            nk = (k + 1) % 6
            bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
    tip_pt = spine[-1] + (spine[-1] - spine[-2]).normalized() * 0.016
    v_tip = bm.verts.new(tip_pt)
    last_r, _ = rings[-1]
    for k in range(6):
        bm.faces.new((last_r[k], last_r[(k + 1) % 6], v_tip))
    bm.faces.new(list(reversed(rings[0][0])))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    uv_layer = mesh.uv_layers.new(name="UVMap").data
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            co = mesh.vertices[vi].co
            v_uv = min(1.0, max(0.0, 1.0 - (1.64 - co.z) / 0.55))
            ang = (math.atan2(co.x, -co.y) / math.pi) * 0.5 + 0.5
            uv_layer[li].uv = (ang, v_uv)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def build_zzz_hair_and_headset(armature, face_obj, skin_obj, mat_hair, mat_hair_inner, mat_trim, mat_leather, mat_crimson, mat_cyan):
    """Build ZZZ-grade mature hair with tapered M-bangs, pale icy-periwinkle inner layer, sweeping ahoge & industrial headset."""
    head_bone = "J_Bip_C_Head"
    upper_chest_name = "J_Bip_C_UpperChest" if "J_Bip_C_UpperChest" in armature.data.bones else "J_Bip_C_Chest"

    # 1) Clone Hair001 at full sculpted resolution (no decimation!) and strip old HAIR_02 blue X-clip
    src_hair = bpy.data.objects["Hair001"]
    hair_obj = src_hair.copy()
    hair_obj.data = src_hair.data.copy()
    hair_obj.name = "Vesper_ArtistHair"
    hair_obj.modifiers.clear()
    hair_obj.parent = None
    bpy.context.collection.objects.link(hair_obj)
    hair_mw = src_hair.matrix_world.copy()
    for v in hair_obj.data.vertices:
        v.co = hair_mw @ v.co
    hair_obj.matrix_world.identity()

    bpy.context.view_layer.objects.active = hair_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(hair_obj.data)
    bm.faces.ensure_lookup_table()
    clip_faces = [
        f for f in bm.faces
        if f.material_index != 0 or (
            f.material_index < len(hair_obj.data.materials)
            and hair_obj.data.materials[f.material_index] is not None
            and "HAIR_02" in hair_obj.data.materials[f.material_index].name.upper()
        )
    ]
    if clip_faces:
        bmesh.ops.delete(bm, geom=clip_faces, context="FACES")
    bmesh.update_edit_mesh(hair_obj.data)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")

    hair_obj.data.materials.clear()
    hair_obj.data.materials.append(mat_hair)
    if hair_obj.data.uv_layers:
        hair_obj.data.uv_layers[0].name = "UVMap"

    # Soft natural layered bangs: gentle fine tip feathering only at the lowest fringe tips (no chunky wall)
    for v in hair_obj.data.vertices:
        co = v.co
        if co.y > 0.058 and 1.448 <= co.z <= 1.515 and abs(co.x) < 0.092:
            tip_w = max(0.0, min(1.0, (1.512 - co.z) / 0.048)) ** 1.25
            feather = 0.005 * math.sin(co.x * 72.0 + 0.35) + 0.003 * math.exp(-((co.x - 0.003) / 0.020) ** 2)
            co.z += feather * tip_w
            co.y += 0.0012 * tip_w

    # 2) Extract Body's sculpted HairBack scalp shell (+2.4mm outward push so zero scalp clipping)
    src_body = bpy.data.objects["Body"]
    scalp_obj = src_body.copy()
    scalp_obj.data = src_body.data.copy()
    scalp_obj.name = "Vesper_ScalpBack"
    scalp_obj.modifiers.clear()
    scalp_obj.parent = None
    bpy.context.collection.objects.link(scalp_obj)
    body_mw = src_body.matrix_world.copy()
    for v in scalp_obj.data.vertices:
        v.co = body_mw @ v.co
    scalp_obj.matrix_world.identity()

    bpy.context.view_layer.objects.active = scalp_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bm_s = bmesh.from_edit_mesh(scalp_obj.data)
    bm_s.faces.ensure_lookup_table()
    non_hair_faces = [
        f for f in bm_s.faces
        if f.material_index >= len(scalp_obj.data.materials)
        or scalp_obj.data.materials[f.material_index] is None
        or "HairBack" not in scalp_obj.data.materials[f.material_index].name
    ]
    if non_hair_faces:
        bmesh.ops.delete(bm_s, geom=non_hair_faces, context="FACES")
    bmesh.update_edit_mesh(scalp_obj.data)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")

    skull_pivot = Vector((0.0, 0.0, 1.50))
    for v in scalp_obj.data.vertices:
        out_dir = v.co - skull_pivot
        if out_dir.length_squared > 1e-6:
            v.co += out_dir.normalized() * 0.0024
    scalp_obj.data.materials.clear()
    scalp_obj.data.materials.append(mat_hair)
    if scalp_obj.data.uv_layers:
        scalp_obj.data.uv_layers[0].name = "UVMap"

    # 2b) Two-tone hair framing: dark midnight-indigo front cheek locks + pale icy-periwinkle inner under-dye
    extra_locks = []
    for side in (-1, 1):
        # Shorter, delicate, softly inward-curving anime side-lock hugging the cheek curve (no stiff black chopsticks!)
        extra_locks.append(loft_hair_strand(
            f"CheekLockInner_{side}",
            [
                (side * 0.068, 0.086, 1.560),
                (side * 0.078, 0.084, 1.498),
                (side * 0.068, 0.074, 1.442),
                (side * 0.052, 0.068, 1.392),
            ],
            0.011, 0.0015, 0.0040, mat_hair, steps=4
        ))
        # Shorter, sculpted delicate temple wisp curving cleanly above the stand collar / shoulder epaulette
        extra_locks.append(loft_hair_strand(
            f"TempleWispOuter_{side}",
            [
                (side * 0.090, 0.060, 1.552),
                (side * 0.104, 0.058, 1.472),
                (side * 0.102, 0.052, 1.410),
                (side * 0.092, 0.044, 1.372),
            ],
            0.010, 0.002, 0.0040, mat_hair, steps=4
        ))
        # Two-tone icy-periwinkle inner under-dye drape locks routed behind ear & clear of collar/hood
        extra_locks.append(loft_hair_strand(
            f"InnerUnderDyeLockA_{side}",
            [
                (side * 0.080, -0.008, 1.515),
                (side * 0.096, -0.055, 1.425),
                (side * 0.104, -0.118, 1.320),
                (side * 0.092, -0.148, 1.215),
            ],
            0.019, 0.004, 0.0062, mat_hair_inner, steps=4
        ))
        extra_locks.append(loft_hair_strand(
            f"InnerUnderDyeLockB_{side}",
            [
                (side * 0.068, -0.036, 1.500),
                (side * 0.084, -0.088, 1.410),
                (side * 0.092, -0.142, 1.300),
                (side * 0.078, -0.168, 1.195),
            ],
            0.021, 0.005, 0.0068, mat_hair_inner, steps=4
        ))
    # Sweeping crescent crown ahoge matching Vesper_Avatar_Closeup.png
    extra_locks.append(loft_hair_strand(
        "CrownAhoge",
        [
            (0.000, 0.010, 1.630),
            (0.022, 0.004, 1.682),
            (0.055, -0.010, 1.692),
            (0.072, -0.022, 1.662),
        ],
        0.0120, 0.0020, 0.0055, mat_hair, steps=5
    ))

    hair_mesh = join_objects([hair_obj, scalp_obj] + extra_locks, "Vesper_HairStrands", run_auto_uv=False)
    set_smooth(hair_mesh)

    # Normal Transfer from smooth skull ellipsoid (aplaybox / HoYoverse zero-seam anime hair normals)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.14, location=(0.0, -0.01, 1.48))
    guide = bpy.context.active_object
    guide.name = "HairNormalGuide"
    guide.scale = (1.1, 1.25, 1.8)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    set_smooth(guide)

    nt = hair_mesh.modifiers.new("NormalTransfer", "DATA_TRANSFER")
    nt.object = guide
    nt.use_loop_data = True
    nt.data_types_loops = {"CUSTOM_NORMAL"}
    nt.loop_mapping = "POLYINTERP_NEAREST"
    if hasattr(nt, "mix_factor"):
        nt.mix_factor = 0.72
    bpy.context.view_layer.objects.active = hair_mesh
    bpy.ops.object.modifier_apply(modifier=nt.name)
    bpy.data.objects.remove(guide, do_unlink=True)

    # Weight ZZZ hair cleanly: bangs & upper crown 100% rigid to Head; lower back hair blends onto UpperChest to drape along back
    hair_mesh.vertex_groups.clear()
    vg_head = hair_mesh.vertex_groups.new(name=head_bone)
    vg_chest = hair_mesh.vertex_groups.new(name=upper_chest_name)

    for v in hair_mesh.data.vertices:
        co = v.co
        if co.y > -0.055 or co.z > 1.38:
            vg_head.add([v.index], 1.0, "REPLACE")
        else:
            chest_w = min(0.68, max(0.0, (1.38 - co.z) / 0.30 * 0.68))
            vg_head.add([v.index], 1.0 - chest_w, "REPLACE")
            if chest_w > 0.001:
                vg_chest.add([v.index], chest_w, "ADD")

    # 3) Industrial-Design ZZZ Tactical Over-Ear Comm Headset & Slim Cyber Hairpins (100% rigid to Head)
    acc_parts = []
    hb_inner = []
    hb_outer = []
    for k in range(19):
        a = -0.96 + (k / 18.0) * 1.92
        hb_inner.append((math.sin(a) * 0.122, -0.008, 1.504 + math.cos(a) * 0.135))
        hb_outer.append((math.sin(a) * 0.127, -0.008, 1.507 + math.cos(a) * 0.141))
    acc_parts.append(loft_hair_strand("HeadsetCushionBand", hb_inner, 0.011, 0.011, 0.0042, mat_leather, steps=2))
    acc_parts.append(loft_hair_strand("HeadsetTitaniumBand", hb_outer, 0.007, 0.007, 0.0028, mat_trim, steps=2))

    for side in (-1, 1):
        cx = side * 0.118
        # Soft memory-foam earpad + matte dark inner acoustic ring + brushed titanium housing + crimson accent tab + glowing cyan ring
        acc_parts.append(add_cyl(f"EarCupPad_{side}", (cx, -0.008, 1.484), 0.036, 0.015, mat_leather,
                                 rot=(0, math.radians(90), 0), verts=28, bevel=0.005))
        acc_parts.append(add_cyl(f"EarCupBezel_{side}", (cx + side * 0.009, -0.008, 1.484), 0.033, 0.010, mat_leather,
                                 rot=(0, math.radians(90), 0), verts=28, bevel=0.003))
        acc_parts.append(add_cyl(f"EarCupShell_{side}", (cx + side * 0.015, -0.008, 1.484), 0.029, 0.012, mat_trim,
                                 rot=(0, math.radians(90), 0), verts=28, bevel=0.004))
        acc_parts.append(add_cyl(f"EarCupLED_{side}", (cx + side * 0.021, -0.008, 1.484), 0.018, 0.004, mat_cyan,
                                 rot=(0, math.radians(90), 0), verts=24, bevel=0.001))
        acc_parts.append(add_cyl(f"EarCupCap_{side}", (cx + side * 0.0225, -0.008, 1.484), 0.012, 0.004, mat_leather,
                                 rot=(0, math.radians(90), 0), verts=20, bevel=0.001))
        acc_parts.append(add_box(f"EarCupTab_{side}", (cx + side * 0.016, -0.032, 1.484), (0.008, 0.012, 0.016), mat_crimson, bevel=0.0015))
        pivot = (cx + side * 0.018, -0.006, 1.518)
        acc_parts.append(add_box(f"HeadsetYoke_{side}", (cx + side * 0.013, -0.006, 1.522),
                                 (0.008, 0.016, 0.036), mat_trim,
                                 rot=(math.radians(-10), 0, 0), bevel=0.002))
        acc_parts.append(add_cyl(f"HeadsetPivot_{side}", pivot, 0.0065, 0.009, mat_leather,
                                 rot=(0, math.radians(90), 0), verts=16, bevel=0.001))

    # Slim curved ergonomic comms boom mic on left earcup pointing gracefully toward cheek
    mic_pts = [
        (-0.130, -0.004, 1.472),
        (-0.128, 0.032, 1.454),
        (-0.114, 0.068, 1.442),
        (-0.095, 0.092, 1.438),
    ]
    acc_parts.append(loft_hair_strand("MicBoomCurved", mic_pts, 0.0034, 0.0022, 0.0032, mat_trim, steps=3))
    acc_parts.append(add_cyl("MicFoamTip", (-0.092, 0.096, 1.437), 0.0055, 0.014, mat_leather,
                             rot=(math.radians(82), 0, math.radians(-38)), verts=14, bevel=0.002))

    # Slim chamfered brushed-titanium + vermilion cyber hairpins hugging right temple hair surface
    for idx, dz in enumerate((0.0, -0.012)):
        acc_parts.append(add_box(f"CyberHairpin_{idx}", (0.079, 0.085, 1.546 + dz), (0.025, 0.0038, 0.0042), mat_trim,
                                 rot=(0, math.radians(-26), math.radians(-30)), bevel=0.0012))
    acc_parts.append(add_box("CyberPinCrimson", (0.086, 0.081, 1.540), (0.009, 0.0044, 0.0046), mat_crimson,
                             rot=(0, math.radians(-26), math.radians(-30)), bevel=0.001))

    acc_mesh = join_objects(acc_parts, "Vesper_HeadsetClips", run_auto_uv=True)
    vg_acc = acc_mesh.vertex_groups.new(name=head_bone)
    for v in acc_mesh.data.vertices:
        vg_acc.add([v.index], 1.0, "REPLACE")

    final_hair = join_objects([hair_mesh, acc_mesh], "Vesper_ZZZ_Hair", run_auto_uv=False)
    bpy.context.view_layer.objects.active = final_hair
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    final_hair.parent = armature
    arm_mod = final_hair.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = armature
    return final_hair


def enforce_hair_clothing_clearance(hair_obj, armature, occluders):
    """Push lower/back hair strands outside coat, hood, collar & body, and assign sprint-proof torso skinning."""
    from mathutils.bvhtree import BVHTree

    mesh = hair_obj.data
    all_verts = []
    all_polys = []
    for src in occluders:
        if src is None or src.type != "MESH" or not src.data.vertices:
            continue
        mw = src.matrix_world
        base_idx = len(all_verts)
        for v in src.data.vertices:
            all_verts.append(mw @ v.co)
        for p in src.data.polygons:
            all_polys.append(tuple(base_idx + vi for vi in p.vertices))
    if not all_polys:
        return
    bvh = BVHTree.FromPolygons(all_verts, all_polys, all_triangles=False)

    strand_verts = set()
    mats = mesh.materials
    for p in mesh.polygons:
        if p.material_index < len(mats) and mats[p.material_index] is not None:
            mname = mats[p.material_index].name
            if "Mat_VesperHair" in mname:
                for vi in p.vertices:
                    strand_verts.add(vi)

    nbrs = [[] for _ in range(len(mesh.vertices))]
    for e in mesh.edges:
        a, b = e.vertices[0], e.vertices[1]
        if a in strand_verts and b in strand_verts:
            nbrs[a].append(b)
            nbrs[b].append(a)

    disp = [Vector((0.0, 0.0, 0.0)) for _ in range(len(mesh.vertices))]
    back_floor = {}
    mw_h = hair_obj.matrix_world
    mw_h_inv = mw_h.inverted()

    for vi in strand_verts:
        co = mw_h @ mesh.vertices[vi].co
        if co.z >= 1.445:
            continue
        wz = min(1.0, max(0.0, (1.445 - co.z) / 0.085))
        if co.y < 0.038:
            min_hit_y = None
            for dx, dz in ((-0.014, 0.0), (0.0, 0.0), (0.014, 0.0), (0.0, 0.016)):
                p_hit, _, _, _ = bvh.ray_cast(Vector((co.x + dx, -0.55, co.z + dz)), Vector((0.0, 1.0, 0.0)), 0.72)
                if p_hit is not None:
                    if min_hit_y is None or p_hit.y < min_hit_y:
                        min_hit_y = p_hit.y
            if min_hit_y is not None:
                min_allowed_y = min_hit_y - 0.020 * wz
                back_floor[vi] = min_allowed_y
                if co.y > min_allowed_y:
                    disp[vi] = Vector((0.0, min_allowed_y - co.y, 0.0))
        elif co.z < 1.41 and abs(co.x) > 0.055:
            r_xy = Vector((co.x, co.y, 0.0))
            r_vert = r_xy.length
            if r_vert > 1e-4:
                r_dir = r_xy / r_vert
                p_hit, _, _, _ = bvh.ray_cast(co + r_dir * 0.25, -r_dir, 0.32)
                if p_hit is not None:
                    r_hit = math.hypot(p_hit.x, p_hit.y)
                    min_r = r_hit + 0.014 * wz
                    if r_vert < min_r:
                        disp[vi] = r_dir * (min_r - r_vert)

    # Smooth displacements cleanly along hair topology without drifting bangs
    for _ in range(2):
        nxt = list(disp)
        for vi in strand_verts:
            co = mw_h @ mesh.vertices[vi].co
            if co.z >= 1.455 or not nbrs[vi]:
                continue
            if co.y >= 0.038 and not (co.z < 1.41 and abs(co.x) > 0.055):
                continue
            avg = sum((disp[j] for j in nbrs[vi]), Vector((0.0, 0.0, 0.0))) / len(nbrs[vi])
            nxt[vi] = disp[vi] * 0.55 + avg * 0.45
        disp = nxt

    pushed = 0
    for vi in strand_verts:
        if disp[vi].length_squared > 1e-10:
            pushed += 1
        co = mw_h @ mesh.vertices[vi].co + disp[vi]
        if vi in back_floor and co.y > back_floor[vi]:
            co.y = back_floor[vi]
        mesh.vertices[vi].co = mw_h_inv @ co

    min_clear = 999.0
    for vi, floor_y in back_floor.items():
        co = mw_h @ mesh.vertices[vi].co
        min_clear = min(min_clear, floor_y + 0.020 * min(1.0, max(0.0, (1.445 - co.z) / 0.085)) - co.y)

    set_smooth(hair_obj)

    # Recompute sprint-proof vertex weights (Head for upper crown/bangs/headset, UpperChest/Neck/Chest for drape)
    bone_names = set(b.name for b in armature.data.bones)
    head_bone = "J_Bip_C_Head"
    neck_bone = "J_Bip_C_Neck" if "J_Bip_C_Neck" in bone_names else None
    upper_chest = "J_Bip_C_UpperChest" if "J_Bip_C_UpperChest" in bone_names else "J_Bip_C_Chest"
    chest_bone = "J_Bip_C_Chest" if "J_Bip_C_Chest" in bone_names else upper_chest

    hair_obj.vertex_groups.clear()
    vg_head = hair_obj.vertex_groups.new(name=head_bone)
    vg_neck = hair_obj.vertex_groups.new(name=neck_bone) if neck_bone else None
    vg_uch = hair_obj.vertex_groups.new(name=upper_chest)
    vg_ch = hair_obj.vertex_groups.new(name=chest_bone) if chest_bone != upper_chest else vg_uch

    for vi, v in enumerate(mesh.vertices):
        co = mw_h @ v.co
        if (vi not in strand_verts) or co.z >= 1.445 or (co.y > 0.042 and co.z >= 1.365):
            vg_head.add([vi], 1.0, "REPLACE")
            continue
        t = min(1.0, max(0.0, (1.445 - co.z) / 0.100))
        t = t * t * (3.0 - 2.0 * t)
        w_head = 1.0 - t
        w_neck = (0.30 * math.sin(t * math.pi)) if vg_neck is not None else 0.0
        w_torso = max(0.0, t - w_neck * 0.5)
        chest_frac = min(0.35, max(0.0, (1.30 - co.z) / 0.22)) if vg_ch != vg_uch else 0.0
        w_ch = w_torso * chest_frac
        w_uch = w_torso * (1.0 - chest_frac)
        total = max(1e-6, w_head + w_neck + w_uch + w_ch)
        if w_head > 1e-4:
            vg_head.add([vi], w_head / total, "REPLACE")
        if vg_neck is not None and w_neck > 1e-4:
            vg_neck.add([vi], w_neck / total, "ADD")
        if w_uch > 1e-4:
            vg_uch.add([vi], w_uch / total, "ADD")
        if vg_ch != vg_uch and w_ch > 1e-4:
            vg_ch.add([vi], w_ch / total, "ADD")

    bpy.context.view_layer.objects.active = hair_obj
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"Hair clearance enforced: pushed={pushed} verts, min_back_clearance={min_clear:.4f}m")


def _sample_limb_ring(surface, skin_verts, side_sign, z, offset=0.004, n_seg=32):
    """Raycast radially inward around a single leg/thigh axis at height z so horizontal cuffs have zero zigzag polys."""
    pts = [co for co in skin_verts if abs(co.z - z) < 0.035 and (co.x * side_sign) > 0.015]
    if pts:
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
    else:
        cx = side_sign * 0.095
        cy = 0.0
    origin = Vector((cx, cy, z))
    ring = []
    for i in range(n_seg):
        ang = (i / n_seg) * (2.0 * math.pi)
        ray_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        p, _, _, _ = surface.ray_cast(origin + ray_dir * 0.22, -ray_dir, 0.22)
        if p is not None and (p.x * side_sign) > 0.004:
            pt = p + ray_dir * offset
        else:
            pt = origin + ray_dir * (0.048 + offset)
        if side_sign < 0:
            pt.x = min(pt.x, -0.004)
        else:
            pt.x = max(pt.x, 0.004)
        ring.append(pt)
    return ring


def _make_limb_sleeve(name, surface, skin_verts, side_sign, z_levels, offset, mat, solidify=0.0018, n_seg=32):
    rings = [_sample_limb_ring(surface, skin_verts, side_sign, z, offset, n_seg) for z in z_levels]
    obj = loft_rings(name, rings, mat, closed_loop=True, cap_ends=False)
    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = solidify
        sol.offset = 1.0
        apply_all_modifiers(obj)
    for v in obj.data.vertices:
        if side_lock_check := (-0.003 if side_sign < 0 else 0.003):
            v.co.x = min(v.co.x, side_lock_check) if side_sign < 0 else max(v.co.x, side_lock_check)
    auto_uv(obj)
    return obj


def _sample_skin_ring(surface, z, cx_half=0.145, offset=0.018, n_seg=28, open_front_gap=0.0, front_bias=0.0):
    """Raycast radially outward from torso spine at height z to sculpt a tailored free-draping clothing loop."""
    ring = []
    origin = Vector((0.0, 0.01, z))
    for i in range(n_seg):
        if open_front_gap > 0.0:
            # Open front V/zipper gap centered at +Y (angle = pi/2)
            a0 = math.pi * 0.5 + open_front_gap
            a1 = math.pi * 2.5 - open_front_gap
            ang = a0 + (a1 - a0) * (i / max(1, n_seg - 1))
        else:
            ang = (i / n_seg) * (2.0 * math.pi)
        ray_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        hit_pt = None
        # Cast inward from outside radius to hit outermost body surface at height z
        outer_start = origin + ray_dir * 0.45
        p, n, _, _ = surface.ray_cast(outer_start, -ray_dir, 0.45)
        if p is not None and abs(p.x) <= cx_half + 0.08:
            hit_pt = p + ray_dir * offset
        else:
            hit_pt = origin + ray_dir * (0.115 + offset)
        if ray_dir.y > 0.2:
            hit_pt.y += front_bias
        ring.append(hit_pt)
    return ring


def build_vesper_outfit():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=SHINO_VRM)

    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = bpy.data.objects["Body"]
    face_obj = bpy.data.objects["Face"]
    skin = extract_skin_reference(body)
    skin_verts = [v.co.copy() for v in skin.data.vertices]
    from mathutils.bvhtree import BVHTree
    surface = BVHTree.FromPolygons(skin_verts, [tuple(f.vertices) for f in skin.data.polygons])

    # ZZZ 60/30/10 High-Contrast Techwear Materials mapped in HarborStage.ApplyVesperAnimeHeroSurfaces
    mat_hair = make_mat("Mat_VesperHair", (0.94, 0.96, 1.00, 1.0), metallic=0.02, roughness=0.35)
    mat_hair_inner = make_mat("Mat_VesperHairInner", (0.68, 0.76, 0.96, 1.0), metallic=0.02, roughness=0.35)
    mat_bodysuit = make_mat("Mat_Bodysuit", (0.085, 0.098, 0.135, 1.0), metallic=0.05, roughness=0.44)
    mat_coat = make_mat("Mat_CoatOuter", (0.125, 0.155, 0.220, 1.0), metallic=0.06, roughness=0.38)
    mat_canvas = make_mat("Mat_FieldCanvas", (0.92, 0.905, 0.875, 1.0), metallic=0.02, roughness=0.62)
    mat_graphic = make_mat("Mat_VesperGraphic", (0.95, 0.95, 0.95, 1.0), metallic=0.04, roughness=0.45)
    mat_trim = make_mat("Mat_CoatTrim", (0.86, 0.89, 0.94, 1.0), metallic=0.90, roughness=0.20)
    mat_leather = make_mat("Mat_Leather", (0.055, 0.060, 0.075, 1.0), metallic=0.14, roughness=0.28)
    mat_crimson = make_mat("Mat_CrimsonAccent", (0.92, 0.22, 0.12, 1.0), metallic=0.10, roughness=0.40)
    mat_sole = make_mat("Mat_SoleWhite", (0.88, 0.86, 0.82, 1.0), metallic=0.02, roughness=0.50)
    mat_sneaker = make_mat("Mat_ZZZSneaker", (0.95, 0.95, 0.95, 1.0), metallic=0.04, roughness=0.38)
    mat_cyan = make_mat("Mat_EmissiveCyan", (0.30, 0.90, 1.00, 1.0), metallic=0.10, roughness=0.15,
                        emission=(0.30, 0.90, 1.00, 1.0), emission_strength=3.0)

    # ==========================================================================
    # 1) SCULPTED ZZZ HAIR + CYBER CLIPS + INDUSTRIAL COMM HEADSET
    # ==========================================================================
    zzz_hair = build_zzz_hair_and_headset(armature, face_obj, skin, mat_hair, mat_hair_inner, mat_trim, mat_leather, mat_crimson, mat_cyan)

    # ==========================================================================
    # 2) HIGH-NECK RIBBED COMPRESSION TOP, SHORTS & ASYMMETRICAL LEGWEAR
    # ==========================================================================
    inner_top = extract_bisected_shell(
        skin, "InnerCropTop", 0.985, 1.332, 0.0052, mat_bodysuit,
        solidify=0.0022, side_lock=0, x_max=0.155, subdiv=0, smooth_iters=1
    )
    # High-neck ribbed compression turtleneck closing collarbone cleanly (zero jagged body seam!)
    inner_neck = extract_bisected_shell(
        skin, "InnerTurtleneck", 1.326, 1.366, 0.0064, mat_bodysuit,
        solidify=0.0022, side_lock=0, x_max=0.068, subdiv=0, smooth_iters=1
    )
    for v in inner_neck.data.vertices:
        if 1.330 < v.co.z < 1.364:
            ang = math.atan2(v.co.y, v.co.x)
            rib = 0.0011 * math.sin(ang * 28.0)
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 1e-4:
                v.co.x += (v.co.x / r_xy) * rib
                v.co.y += (v.co.y / r_xy) * rib
    neck_zip = add_box("TurtleneckZip", (0.0, 0.064, 1.346), (0.007, 0.006, 0.030), mat_trim, bevel=0.0012)
    neck_ring = add_cyl("TurtleneckRing", (0.0, 0.068, 1.334), 0.006, 0.003, mat_trim,
                        rot=(math.radians(80), 0, 0), verts=14, bevel=0.0008)

    inner_shorts = extract_bisected_shell(
        skin, "InnerShorts", 0.748, 0.995, 0.0055, mat_bodysuit,
        solidify=0.0020, side_lock=0, x_max=0.165, subdiv=0, smooth_iters=1
    )
    sternum_strap = extract_shell_from_skin(
        skin, "SternumStrap",
        lambda c: (1.23 <= c.z <= 1.325) and (abs(c.x) <= 0.022) and (c.y > 0.03),
        0.0078, mat_leather, solidify=0.0020, subdiv=0, smooth_iters=2
    )
    sternum_clasp = add_box("SternumClasp", (0.0, 0.100, 1.278), (0.024, 0.010, 0.022), mat_trim, bevel=0.003)

    # Asymmetrical Legwear: Left sheer-charcoal thigh-high stocking + leather/vermilion garter buckle;
    # Right scrunched chalk-ivory ribbed tech-sock + vermilion cuff
    left_stocking = extract_bisected_shell(
        skin, "LeftStocking", 0.148, 0.674, 0.0060, mat_bodysuit,
        solidify=0.0018, side_lock=-1, subdiv=0, smooth_iters=0
    )
    left_garter_band = extract_bisected_shell(
        skin, "LeftGarterLeather", 0.652, 0.676, 0.0080, mat_leather,
        solidify=0.0020, side_lock=-1, subdiv=0, smooth_iters=0
    )
    left_garter = extract_bisected_shell(
        skin, "LeftStockingGarter", 0.660, 0.670, 0.0094, mat_crimson,
        solidify=0.0016, side_lock=-1, subdiv=0, smooth_iters=0
    )
    garter_clasp = add_box("LeftGarterBuckle", (-0.112, 0.056, 0.664), (0.018, 0.008, 0.018), mat_trim,
                           rot=(0, 0, math.radians(-22)), bevel=0.0018)

    right_sock = extract_bisected_shell(
        skin, "RightAnkleSock", 0.148, 0.346, 0.0062, mat_canvas,
        solidify=0.0020, side_lock=+1, subdiv=0, smooth_iters=0
    )
    for v in right_sock.data.vertices:
        if 0.165 < v.co.z < 0.335:
            scrunch = 0.0034 * math.sin(v.co.z * 220.0) + 0.0010 * math.cos(v.co.z * 115.0)
            v.co.x += math.copysign(scrunch, v.co.x)
            v.co.y += scrunch * 0.85
    right_sock_band = extract_bisected_shell(
        skin, "RightSockCuff", 0.326, 0.348, 0.0084, mat_crimson,
        solidify=0.0018, side_lock=+1, subdiv=0, smooth_iters=0
    )

    for torso_part in (inner_top, inner_neck, neck_zip, neck_ring, inner_shorts, sternum_strap, sternum_clasp):
        transfer_weights_only(torso_part, skin, side_lock=0, smooth_weights=1, enforce_lr_split=True)
    for left_part in (left_stocking, left_garter_band, left_garter, garter_clasp):
        transfer_weights_only(left_part, skin, side_lock=-1, smooth_weights=1)
    for right_part in (right_sock, right_sock_band):
        transfer_weights_only(right_part, skin, side_lock=+1, smooth_weights=1)

    innerwear = join_objects(
        [inner_top, inner_neck, neck_zip, neck_ring, inner_shorts, sternum_strap, sternum_clasp,
         left_stocking, left_garter_band, left_garter, garter_clasp, right_sock, right_sock_band],
        "Vesper_Innerwear"
    )
    innerwear.parent = armature
    arm_iw = innerwear.modifiers.new("Armature", "ARMATURE")
    arm_iw.object = armature

    # ==========================================================================
    # 3) HIGH-CONTRAST ZZZ BOMBER JACKET + DRAPED HOOD + GRAPHIC PATCH + RADIO
    # ==========================================================================
    coat_parts = []
    jacket_specs = [
        (1.045, 0.022, 0.008, 0.44),
        (1.092, 0.025, 0.012, 0.40),
        (1.135, 0.027, 0.015, 0.36),
        (1.215, 0.024, 0.015, 0.32),
        (1.285, 0.020, 0.013, 0.27),
        (1.338, 0.017, 0.011, 0.24),
    ]
    jacket_rings = [
        _sample_skin_ring(surface, z, cx_half=0.165, offset=off, n_seg=28, open_front_gap=gap, front_bias=fb)
        for z, off, fb, gap in jacket_specs
    ]
    # 60/30/10: Lower ribbed waist hem in Obsidian-Slate (0), upper jacket body in Chalk-Ivory (1)
    jacket_torso = loft_rings("BomberTorso", jacket_rings, None, closed_loop=False, cap_ends=False,
                              material_per_ring=[0, 0, 1, 1, 1], materials=[mat_coat, mat_canvas])
    sol_j = jacket_torso.modifiers.new("Solidify", "SOLIDIFY")
    sol_j.thickness = 0.0044
    sol_j.offset = 1.0
    sub_j = jacket_torso.modifiers.new("Subsurf", "SUBSURF")
    sub_j.levels = 1
    sub_j.render_levels = 1
    apply_all_modifiers(jacket_torso)

    # Sculpt subtle ribbed elastic waistband undulations at bottom hem (z < 1.115) & gentle waist folds
    for v in jacket_torso.data.vertices:
        co = v.co
        if co.z < 1.115:
            ang = math.atan2(co.y, co.x)
            w_rib = max(0.0, (1.115 - co.z) / 0.070)
            rib = 0.0020 * math.sin(ang * 34.0) * w_rib
            r_xy = math.hypot(co.x, co.y)
            if r_xy > 1e-4:
                co.x += (co.x / r_xy) * rib
                co.y += (co.y / r_xy) * rib
        elif co.z < 1.24:
            fold = 0.0038 * math.sin(co.z * 72.0 + co.x * 16.0)
            co.y += fold * (1.0 if co.y > 0 else -1.0) * 0.55
    auto_uv(jacket_torso)
    coat_parts.append(jacket_torso)

    # Raised 3D color-block waist seam piping along jacket_rings[2] (z=1.135)
    waist_seam_pts = [
        tuple(p + Vector((p.x, p.y, 0.0)).normalized() * 0.0048)
        for p in jacket_rings[2][::2]
    ]
    if tuple(jacket_rings[2][-1] + Vector((jacket_rings[2][-1].x, jacket_rings[2][-1].y, 0.0)).normalized() * 0.0048) != waist_seam_pts[-1]:
        p_end = jacket_rings[2][-1]
        waist_seam_pts.append(tuple(p_end + Vector((p_end.x, p_end.y, 0.0)).normalized() * 0.0048))
    coat_parts.append(loft_hair_strand("JacketWaistPiping", waist_seam_pts, 0.0036, 0.0036, 0.0024, mat_leather, steps=2))

    jacket_surface = BVHTree.FromPolygons(
        [v.co for v in jacket_torso.data.vertices],
        [tuple(face.vertices) for face in jacket_torso.data.polygons],
    )

    # UV-mapped ZZZ Graphic Back Patch ("04 // VESPER") conformed to curved upper-back shell
    patch_bm = bmesh.new()
    nx_p, nz_p = 7, 7
    p_verts = []
    for iz in range(nz_p):
        vz = 1.148 + (iz / (nz_p - 1)) * 0.118
        row_v = []
        for ix in range(nx_p):
            vx = -0.066 + (ix / (nx_p - 1)) * 0.132
            pt, nrm, _, _ = jacket_surface.ray_cast(Vector((vx, -0.45, vz)), Vector((0, 1, 0)))
            if pt is None:
                pt = Vector((vx, -0.105, vz))
                nrm = Vector((0, -1, 0))
            row_v.append(patch_bm.verts.new(pt + nrm * 0.0026))
        p_verts.append(row_v)
    for iz in range(nz_p - 1):
        for ix in range(nx_p - 1):
            patch_bm.faces.new((p_verts[iz][ix], p_verts[iz][ix + 1], p_verts[iz + 1][ix + 1], p_verts[iz + 1][ix]))
    patch_bm.normal_update()
    patch_mesh = bpy.data.meshes.new("BackGraphicPanel_mesh")
    patch_bm.to_mesh(patch_mesh)
    patch_bm.free()
    patch_obj = bpy.data.objects.new("BackGraphicPanel", patch_mesh)
    bpy.context.collection.objects.link(patch_obj)
    patch_obj.data.materials.append(mat_graphic)
    sol_p = patch_obj.modifiers.new("Solidify", "SOLIDIFY")
    sol_p.thickness = 0.0022
    sol_p.offset = 1.0
    apply_all_modifiers(patch_obj)
    uv_p = patch_obj.data.uv_layers.new(name="UVMap").data
    for poly in patch_obj.data.polygons:
        for li in poly.loop_indices:
            co = patch_obj.data.vertices[patch_obj.data.loops[li].vertex_index].co
            uv_p[li].uv = (min(1.0, max(0.0, (co.x + 0.066) / 0.132)), min(1.0, max(0.0, (co.z - 1.148) / 0.118)))
    set_smooth(patch_obj)
    coat_parts.append(patch_obj)

    # Tailored front pockets, storm welts, continuous metallic zipper rails & slider pull-tab
    for side in (-1, 1):
        upper = []
        for x, z in ((0.072, 1.162), (0.089, 1.158), (0.105, 1.149), (0.120, 1.136)):
            point, normal, _, _ = jacket_surface.ray_cast(Vector((side * x, 0.31, z)), Vector((0, -1, 0)))
            if point is not None:
                upper.append(point + normal * 0.0025)
        if len(upper) == 4:
            lower = [p - Vector((0.0, 0.002, 0.015)) for p in upper]
            welt = loft_rings(f"PocketWelt_{side}", [[a, b] for a, b in zip(upper, lower)],
                              mat_leather, closed_loop=False)
            solid = welt.modifiers.new("Folded pocket edge", "SOLIDIFY")
            solid.thickness = 0.0026
            apply_all_modifiers(welt)
            auto_uv(welt)
            coat_parts.append(welt)
            coat_parts.append(add_box(f"PocketSnap_{side}", upper[1] - Vector((0, 0, 0.007)),
                                      (0.009, 0.005, 0.009), mat_trim, bevel=0.0018))

        edge = [ring[0 if side < 0 else -1] for ring in jacket_rings]
        path_tape = [(p.x, p.y + 0.0032, p.z) for p in edge]
        path_rail = [(p.x + side * 0.001, p.y + 0.0058, p.z) for p in edge]
        coat_parts.append(loft_hair_strand(f"FrontZipTape_{side}", path_tape, 0.009, 0.007, 0.003, mat_leather, steps=4))
        coat_parts.append(loft_hair_strand(f"FrontZipRail_{side}", path_rail, 0.0042, 0.0036, 0.0022, mat_trim, steps=4))
    # Metallic zipper slider & pull-tab at lower-left lapel
    zip_anchor = jacket_rings[1][0]
    coat_parts.append(add_box("FrontZipSlider", (zip_anchor.x, zip_anchor.y + 0.0075, zip_anchor.z),
                              (0.010, 0.006, 0.014), mat_trim, bevel=0.0016))
    coat_parts.append(add_box("FrontZipPullTab", (zip_anchor.x - 0.002, zip_anchor.y + 0.010, zip_anchor.z - 0.013),
                              (0.007, 0.003, 0.016), mat_crimson, rot=(math.radians(12), 0, 0), bevel=0.001))

    # Tailored Double-Layer Stand Collar (Chalk-Ivory outer + Hazard-Vermilion inner lining + chrome collar snaps)
    collar_rings = []
    for cz, rad, ox, oy in [
        (1.326, 0.072, 0.0, -0.010),
        (1.356, 0.082, 0.0, -0.015),
        (1.384, 0.087, 0.0, -0.020),
        (1.366, 0.077, 0.0, -0.016),
    ]:
        ring = []
        for s in range(22):
            ang = math.pi * 0.72 + (math.pi * 1.56) * (s / 21.0)
            ring.append(Vector((math.cos(ang) * rad, oy + math.sin(ang) * rad * 0.90, cz)))
        collar_rings.append(ring)
    stand_collar = loft_rings("BomberStandCollar", collar_rings, None, closed_loop=False, cap_ends=False,
                              material_per_ring=[0, 0, 1], materials=[mat_canvas, mat_crimson])
    sol_c = stand_collar.modifiers.new("Solidify", "SOLIDIFY")
    sol_c.thickness = 0.0040
    sol_c.offset = 1.0
    sub_c = stand_collar.modifiers.new("Subsurf", "SUBSURF")
    sub_c.levels = 1
    sub_c.render_levels = 1
    apply_all_modifiers(stand_collar)
    auto_uv(stand_collar)
    coat_parts.append(stand_collar)
    for side in (-1, 1):
        coat_parts.append(add_cyl(f"CollarSnap_{side}", (side * 0.068, 0.044, 1.362), 0.005, 0.004, mat_trim,
                                  rot=(math.radians(82), 0, math.radians(-side * 35)), verts=14, bevel=0.001))

    # Sculpted Draped Resting Back Hood (adds crisp AAA silhouette depth behind shoulders!)
    hood_rings = []
    for hz, hy, hw, hd in [
        (1.345, -0.058, 0.090, 0.024),
        (1.318, -0.088, 0.108, 0.036),
        (1.275, -0.104, 0.102, 0.038),
        (1.248, -0.092, 0.082, 0.024),
    ]:
        ring = []
        for s in range(16):
            ang = (s / 15.0) * math.pi
            x = -hw * math.cos(ang)
            y = hy - hd * math.sin(ang)
            z = hz + 0.008 * math.sin(ang * 2.0)
            ring.append(Vector((x, y, z)))
        hood_rings.append(ring)
    draped_hood = loft_rings("BomberDrapedHood", hood_rings, None, closed_loop=False, cap_ends=False,
                             material_per_ring=[1, 0, 0], materials=[mat_canvas, mat_crimson])
    sol_hd = draped_hood.modifiers.new("Solidify", "SOLIDIFY")
    sol_hd.thickness = 0.0045
    sol_hd.offset = 1.0
    sub_hd = draped_hood.modifiers.new("Subsurf", "SUBSURF")
    sub_hd.levels = 1
    sub_hd.render_levels = 1
    apply_all_modifiers(draped_hood)
    auto_uv(draped_hood)
    coat_parts.append(draped_hood)

    # Twin tapered drawstrings + metallic aglets draping cleanly from collar lapel
    for side in (-1, 1):
        cord_pts = [
            (side * 0.054, 0.068, 1.334),
            (side * 0.046, 0.092, 1.280),
            (side * 0.042, 0.102, 1.228),
            (side * 0.040, 0.096, 1.186),
        ]
        cord = loft_hair_strand(f"HoodCord_{side}", cord_pts, 0.0032, 0.0026, 0.0030, mat_canvas, steps=3)
        aglet = add_cyl(f"HoodAglet_{side}", (side * 0.040, 0.095, 1.178), 0.0036, 0.015, mat_trim, verts=12)
        coat_parts.extend([cord, aglet])

    # Bomber Sleeves: Chalk-Ivory upper arm/shoulder + Obsidian-Slate lower sleeve + Leather forearm guard + elbow crease folds
    sleeves = extract_shell_from_skin(
        skin, "BomberSleeves",
        lambda c: (1.16 <= c.z <= 1.40) and (0.145 <= abs(c.x) <= 0.402),
        0.0175, mat_canvas, solidify=0.0042, subdiv=1, smooth_iters=5
    )
    sleeves.data.materials.append(mat_coat)
    sleeves.data.materials.append(mat_leather)
    for f in sleeves.data.polygons:
        x, y, z = f.center
        if abs(x) > 0.365:
            f.material_index = 2
        elif abs(x) >= 0.275:
            f.material_index = 1
    for v in sleeves.data.vertices:
        ax = abs(v.co.x)
        if 0.25 < ax < 0.36:
            fold = 0.0044 * math.sin(ax * 170.0) * math.exp(-((ax - 0.305) / 0.042) ** 2)
            v.co.y += fold
            v.co.z += fold * 0.65
    coat_parts.append(sleeves)

    # Raised shoulder yoke + 3D chamfered shoulder epaulette plates + upper-left sleeve cargo pocket
    yoke = extract_shell_from_skin(
        skin, "HarborShoulderYoke",
        lambda c: c.y < 0.015 and 1.275 <= c.z <= 1.382 and abs(c.x) < 0.171,
        0.0255, mat_canvas, solidify=0.0032, subdiv=1, smooth_iters=4
    )
    arm_band = extract_shell_from_skin(
        skin, "SignalArmband",
        lambda c: (1.225 <= c.z <= 1.355) and (0.215 <= c.x <= 0.285),
        0.0225, mat_crimson, solidify=0.0028, subdiv=1, smooth_iters=3
    )
    coat_parts.extend([yoke, arm_band])
    if arm_band.data.vertices:
        ab_vs = [v.co for v in arm_band.data.vertices]
        ab_cx = sum(p.x for p in ab_vs) / len(ab_vs)
        ab_cy = sum(p.y for p in ab_vs) / len(ab_vs)
        ab_cz = sum(p.z for p in ab_vs) / len(ab_vs)
        front_pt = max(ab_vs, key=lambda p: p.y)
        coat_parts.append(add_box(
            "SignalArmbandClasp",
            (ab_cx, front_pt.y + 0.0025, ab_cz),
            (0.018, 0.008, 0.022), mat_trim,
            rot=(0, math.radians(-16), 0), bevel=0.002
        ))
        coat_parts.append(add_box(
            "SignalArmbandKeeper",
            (ab_cx - 0.012, ab_cy + 0.022, ab_cz + 0.002),
            (0.008, 0.024, 0.024), mat_leather,
            rot=(0, math.radians(-16), 0), bevel=0.0015
        ))

    for side in (-1, 1):
        # 3D beveled shoulder epaulette armor tab
        coat_parts.append(add_box(f"ShoulderEpaulette_{side}", (side * 0.168, 0.002, 1.366),
                                  (0.056, 0.048, 0.010), mat_coat,
                                  rot=(0, math.radians(-side * 18), 0), bevel=0.003))
        coat_parts.append(add_box(f"EpauletteLoop_{side}", (side * 0.144, 0.002, 1.372),
                                  (0.014, 0.024, 0.008), mat_crimson,
                                  rot=(0, math.radians(-side * 18), 0), bevel=0.0015))
        if side < 0:
            coat_parts.append(add_box("ShoulderCyanPip", (-0.184, 0.014, 1.360),
                                      (0.012, 0.006, 0.005), mat_cyan, bevel=0.001))

        piping_path = []
        for x, z in ((0.021, 1.277), (0.055, 1.285), (0.101, 1.302), (0.147, 1.323)):
            point, normal, _, _ = surface.ray_cast(Vector((side * x, -0.55, z)), Vector((0, 1, 0)))
            if point is not None:
                piping_path.append(tuple(point + normal * 0.030))
        if len(piping_path) == 4:
            coat_parts.append(loft_hair_strand(
                f"YokeBinding_{side}", piping_path, 0.0058, 0.0048, 0.0034, mat_crimson, steps=3
            ))

    # Upper-left sleeve conformed tactical utility pocket + vermilion pull tab
    coat_parts.append(add_box("SleeveUtilityPocket", (-0.250, -0.012, 1.278), (0.044, 0.044, 0.056), mat_coat,
                              rot=(0, math.radians(16), 0), bevel=0.005, segments=2))
    coat_parts.append(add_box("SleevePocketFlap", (-0.246, -0.012, 1.298), (0.047, 0.047, 0.018), mat_leather,
                              rot=(0, math.radians(16), 0), bevel=0.003))
    coat_parts.append(add_box("SleevePocketTag", (-0.268, 0.012, 1.286), (0.006, 0.008, 0.022), mat_crimson,
                              rot=(0, math.radians(16), 0), bevel=0.001))

    for side in (-1, 1):
        # Sleeve ribbed wrist cuff + chrome D-ring buckle
        x_levels = [0.392, 0.412, 0.428]
        rings = []
        for xl in x_levels:
            band = [co for co in skin_verts if abs(side * co.x - xl) < 0.025 and 1.15 <= co.z <= 1.40]
            cy = sum(co.y for co in band) / len(band)
            cz = sum(co.z for co in band) / len(band)
            ry = max(abs(co.y - cy) for co in band) + 0.0070
            rz = max(abs(co.z - cz) for co in band) + 0.0070
            rings.append([Vector((side * xl, cy + math.cos(s * TAU_K) * ry, cz + math.sin(s * TAU_K) * rz))
                          for s, TAU_K in [(k, 2.0 * math.pi / 20) for k in range(20)]])
        cuff = loft_rings(f"BomberCuff_{side}", rings, mat_leather, closed_loop=True, cap_ends=False)
        sol_cf = cuff.modifiers.new("Solidify", "SOLIDIFY")
        sol_cf.thickness = 0.0028
        sol_cf.offset = 1.0
        apply_all_modifiers(cuff)
        coat_parts.append(cuff)
        coat_parts.append(add_box(f"CuffSnap_{side}", (side * 0.415, 0.015, 1.335), (0.018, 0.012, 0.014), mat_trim, bevel=0.002))

    # Draped chest-to-waist cross-body sling + metallic release buckle + sculpted mini tactical comms radio
    for side in (-1, 1):
        rings = []
        for row in range(24):
            t = row / 23.0
            z = 1.045 + 0.295 * t
            cx = -0.090 + 0.180 * t
            corners = []
            for dx, rise in ((-0.014, 0.002), (-0.013, 0.006), (0.013, 0.006), (0.014, 0.002)):
                point, normal, _, _ = surface.ray_cast(Vector((cx + dx, side * 0.5, z)), Vector((0, -side, 0)))
                if point is None:
                    point = Vector((cx + dx, side * 0.09, z))
                    normal = Vector((0, side, 0))
                corners.append(point + normal * (0.026 + rise))
            rings.append(corners if side > 0 else corners[::-1])
        sling = loft_rings(f"BomberCrossSling_{side}", rings, None, cap_ends=True,
                           material_per_ring=[1 if i in (4, 5, 18) else 0 for i in range(23)],
                           materials=[mat_leather, mat_trim])
        coat_parts.append(sling)

    # Mini tactical comms radio clipped to front-left chest sling
    r_pt, r_nrm, _, _ = surface.ray_cast(Vector((-0.055, 0.45, 1.245)), Vector((0, -1, 0)))
    if r_pt is None:
        r_pt, r_nrm = Vector((-0.055, 0.095, 1.245)), Vector((0, 1, 0))
    rad_pos = r_pt + r_nrm * 0.036
    coat_parts.append(add_box("ChestCommsRadio", rad_pos, (0.024, 0.016, 0.044), mat_leather,
                              rot=(math.radians(-8), math.radians(18), 0), bevel=0.003))
    coat_parts.append(add_cyl("ChestCommsAntenna", rad_pos + Vector((-0.010, 0.0, 0.036)), 0.0025, 0.036, mat_leather,
                              rot=(0, math.radians(18), 0), verts=10, bevel=0.0005))
    coat_parts.append(add_box("ChestCommsLED", rad_pos + Vector((0.006, 0.009, 0.012)), (0.008, 0.003, 0.004), mat_cyan,
                              rot=(math.radians(-8), math.radians(18), 0), bevel=0.0008))

    coat = join_objects(coat_parts, "Vesper_Coat", skip_uv_mats={"Mat_VesperGraphic"})
    transfer_weights_and_bind(coat, skin, armature, smooth_weights=2)

    # ==========================================================================
    # 4) CLEAN KNIFE-PLEAT WRAP-SKIRT + COBRA BELT + CURVED LANYARD + HOLSTER
    # ==========================================================================
    skirt_parts = []
    # Clean continuous 24-knife-pleat skirt (no broken hem notch!) with crisp Chalk-Ivory lower accent band
    skirt_rings = []
    n_skirt = 72
    skirt_rows = [(0.978, 0.012, 0.000, 0.138, 0.092),
                  (0.900, 0.014, 0.006, 0.148, 0.102),
                  (0.818, 0.016, 0.012, 0.158, 0.112),
                  (0.768, 0.017, 0.015, 0.163, 0.117),
                  (0.742, 0.018, 0.0165, 0.166, 0.120)]
    for sz, base_off, pleat_amp, min_rx, min_ry in skirt_rows:
        ring = []
        for s in range(n_skirt):
            ang = (s / n_skirt) * 2.0 * math.pi
            phase = s % 3
            pleat = pleat_amp * (1.0 if phase == 0 else (-0.85 if phase == 2 else 0.15))
            ray_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            p, _, _, _ = surface.ray_cast(Vector((0, 0, sz)) + ray_dir * 0.45, -ray_dir, 0.45)
            rad_pt = p if p is not None else Vector((ray_dir.x * 0.14, ray_dir.y * 0.09, sz))
            ex, ey = ray_dir.x * min_rx, ray_dir.y * min_ry
            px = max(abs(rad_pt.x), abs(ex)) * (1.0 if ray_dir.x >= 0 else -1.0)
            py = max(abs(rad_pt.y), abs(ey)) * (1.0 if ray_dir.y >= 0 else -1.0)
            pt = Vector((px, py, sz)) + ray_dir * (base_off + pleat)
            ring.append(pt)
        skirt_rings.append(ring)

    skirt = loft_rings("UtilityPleatedSkirt", skirt_rings, None, closed_loop=True, cap_ends=False,
                       material_per_ring=[0, 0, 0, 1], materials=[mat_coat, mat_canvas])
    sol_sk = skirt.modifiers.new("Solidify", "SOLIDIFY")
    sol_sk.thickness = 0.0028
    sol_sk.offset = 1.0
    apply_all_modifiers(skirt)
    auto_uv(skirt)
    skirt_parts.append(skirt)

    # Overlapping front-right wrap panel + twin leather cinch straps with brushed-titanium buckles
    wrap_rings = []
    for sz, off, rx_m, ry_m in [(0.974, 0.022, 0.146, 0.098), (0.865, 0.028, 0.160, 0.112), (0.750, 0.032, 0.172, 0.124)]:
        row_w = []
        for s in range(14):
            ang = math.pi * 0.16 + (math.pi * 0.38) * (s / 13.0)
            ray_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            p, _, _, _ = surface.ray_cast(Vector((0, 0, sz)) + ray_dir * 0.45, -ray_dir, 0.45)
            rad_pt = p if p is not None else Vector((ray_dir.x * 0.14, ray_dir.y * 0.09, sz))
            px = max(abs(rad_pt.x), abs(ray_dir.x * rx_m)) * (1.0 if ray_dir.x >= 0 else -1.0)
            py = max(abs(rad_pt.y), abs(ray_dir.y * ry_m)) * (1.0 if ray_dir.y >= 0 else -1.0)
            row_w.append(Vector((px, py, sz)) + ray_dir * off)
        wrap_rings.append(row_w)
    wrap_panel = loft_rings("SkirtWrapPanel", wrap_rings, mat_coat, closed_loop=False, cap_ends=False)
    sol_wp = wrap_panel.modifiers.new("Solidify", "SOLIDIFY")
    sol_wp.thickness = 0.0030
    sol_wp.offset = 1.0
    apply_all_modifiers(wrap_panel)
    auto_uv(wrap_panel)
    skirt_parts.append(wrap_panel)

    for cinch_z in (0.900, 0.825):
        c_pts = []
        for s in range(7):
            ang = math.pi * 0.04 + (math.pi * 0.16) * (s / 6.0)
            ray_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            p, _, _, _ = surface.ray_cast(Vector((0, 0, cinch_z)) + ray_dir * 0.45, -ray_dir, 0.45)
            base_pt = p if p is not None else Vector((ray_dir.x * 0.15, ray_dir.y * 0.10, cinch_z))
            c_pts.append(tuple(base_pt + ray_dir * 0.032))
        skirt_parts.append(loft_hair_strand(f"SkirtCinchStrap_{cinch_z}", c_pts, 0.0085, 0.0085, 0.0032, mat_leather, steps=2))
        b_pt = Vector(c_pts[3])
        skirt_parts.append(add_box(f"SkirtCinchBuckle_{cinch_z}", b_pt - Vector((0.003, 0.001, 0)),
                                   (0.009, 0.014, 0.018), mat_trim, rot=(0, 0, math.radians(-18)), bevel=0.0018))

    # Heavy Utility Waist Belt + Multi-Part Cutout Cobra Buckle + Contoured Pouches + Curved Flowing Lanyard
    belt = extract_shell_from_skin(
        skin, "UtilityBelt",
        lambda c: (0.955 <= c.z <= 1.005) and (abs(c.x) <= 0.175),
        0.022, mat_leather, solidify=0.0052, subdiv=1, smooth_iters=3
    )
    # Multi-part hollow Cobra buckle (outer chrome bars + dark center lock + twin vermilion tabs)
    cobra_top = add_box("CobraFrameTop", (0.0, 0.123, 0.994), (0.052, 0.014, 0.008), mat_trim, bevel=0.002)
    cobra_bot = add_box("CobraFrameBot", (0.0, 0.123, 0.966), (0.052, 0.014, 0.008), mat_trim, bevel=0.002)
    cobra_mid = add_box("CobraCenterLock", (0.0, 0.121, 0.980), (0.026, 0.012, 0.024), mat_leather, bevel=0.002)
    cobra_latch_l = add_box("CobraTabL", (-0.022, 0.125, 0.980), (0.012, 0.011, 0.016), mat_crimson, bevel=0.002)
    cobra_latch_r = add_box("CobraTabR", (0.022, 0.125, 0.980), (0.012, 0.011, 0.016), mat_crimson, bevel=0.002)

    # Gracefully curving hanging lanyard along left hip with brushed-chrome carabiner + cyan holo ID badge
    lanyard_pts = [
        (-0.148, 0.052, 0.968),
        (-0.172, 0.036, 0.900),
        (-0.180, 0.020, 0.825),
        (-0.174, 0.006, 0.755),
    ]
    hanging_strap = loft_hair_strand("HipFlowingLanyard", lanyard_pts, 0.014, 0.013, 0.0038, mat_crimson, steps=3)
    carabiner = add_cyl("LanyardCarabiner", (-0.154, 0.048, 0.962), 0.010, 0.006, mat_trim,
                        rot=(0, math.radians(78), 0), verts=16, bevel=0.0015)
    id_badge = add_box("HipCyanBadge", (-0.173, 0.005, 0.735), (0.008, 0.030, 0.046), mat_trim,
                       rot=(0, math.radians(10), math.radians(-8)), bevel=0.002)
    id_led = add_box("HipCyanLED", (-0.178, 0.005, 0.742), (0.003, 0.018, 0.012), mat_cyan,
                     rot=(0, math.radians(10), math.radians(-8)), bevel=0.0008)
    skirt_parts.extend([belt, cobra_top, cobra_bot, cobra_mid, cobra_latch_l, cobra_latch_r,
                        hanging_strap, carabiner, id_badge, id_led])

    # Curved metallic streetwear hip chain draped from front-left waist loop to left carabiner
    chain_pts = [
        (-0.072, 0.112, 0.972),
        (-0.108, 0.104, 0.916),
        (-0.144, 0.088, 0.878),
        (-0.162, 0.068, 0.904),
        (-0.154, 0.048, 0.962),
    ]
    skirt_parts.append(loft_hair_strand("HipStreetChain", chain_pts, 0.0036, 0.0034, 0.0032, mat_trim, steps=4))
    for ci, (cx_p, cy_p, cz_p) in enumerate(chain_pts[1:-1]):
        skirt_parts.append(add_cyl(f"HipChainLink_{ci}", (cx_p, cy_p, cz_p), 0.0055, 0.0028, mat_trim,
                                   rot=(math.radians(55), math.radians(-20), math.radians(25 * ci)), verts=10, bevel=0.0008))

    for side in (-1, 1):
        pouch = add_box(f"RearPouch_{side}", (side * 0.098, -0.098, 0.958), (0.046, 0.022, 0.062), mat_leather,
                        rot=(math.radians(8), 0, math.radians(-side * 16)), bevel=0.006, segments=3)
        pouch_lid = add_box(f"RearPouchLid_{side}", (side * 0.099, -0.100, 0.978), (0.048, 0.024, 0.022), mat_coat,
                            rot=(math.radians(8), 0, math.radians(-side * 16)), bevel=0.005, segments=2)
        clasp = add_box(f"PouchClasp_{side}", (side * 0.103, -0.112, 0.968), (0.014, 0.006, 0.016), mat_trim,
                        rot=(math.radians(8), 0, math.radians(-side * 16)), bevel=0.002)
        molle = add_box(f"PouchMolle_{side}", (side * 0.101, -0.109, 0.942), (0.042, 0.004, 0.011), mat_crimson,
                        rot=(math.radians(8), 0, math.radians(-side * 16)), bevel=0.001)
        rivet_l = add_cyl(f"PouchRivetL_{side}", (side * 0.084, -0.111, 0.976), 0.0032, 0.003, mat_trim,
                          rot=(math.radians(90), 0, math.radians(-side * 16)), verts=10, bevel=0.0006)
        rivet_r = add_cyl(f"PouchRivetR_{side}", (side * 0.116, -0.108, 0.976), 0.0032, 0.003, mat_trim,
                          rot=(math.radians(90), 0, math.radians(-side * 16)), verts=10, bevel=0.0006)
        skirt_parts.extend([pouch, pouch_lid, clasp, molle, rivet_l, rivet_r])

    # Right-thigh twin contoured straps + ergonomic sculpted holster shell
    thigh_strap_top = extract_bisected_shell(
        skin, "ThighHolsterStrapTop", 0.654, 0.678, 0.0065, mat_leather,
        solidify=0.0024, side_lock=+1, subdiv=0, smooth_iters=1
    )
    thigh_strap_bot = extract_bisected_shell(
        skin, "ThighHolsterStrapBot", 0.596, 0.616, 0.0065, mat_leather,
        solidify=0.0024, side_lock=+1, subdiv=0, smooth_iters=1
    )
    thigh_trim = extract_bisected_shell(
        skin, "ThighHolsterAccent", 0.662, 0.672, 0.0086, mat_crimson,
        solidify=0.0018, side_lock=+1, subdiv=0, smooth_iters=1
    )
    holster_body = add_box("ThighHolsterBody", (0.131, -0.005, 0.642), (0.019, 0.048, 0.088), mat_leather,
                           rot=(math.radians(4), math.radians(5), 0), bevel=0.007, segments=4)
    holster_cuff = add_box("ThighHolsterCuff", (0.132, -0.003, 0.672), (0.021, 0.052, 0.022), mat_coat,
                           rot=(math.radians(4), math.radians(5), 0), bevel=0.005, segments=3)
    holster_stud = add_box("HolsterLatch", (0.142, 0.002, 0.668), (0.006, 0.016, 0.016), mat_trim, bevel=0.002)
    thigh_parts = [thigh_strap_top, thigh_strap_bot, thigh_trim, holster_body, holster_cuff, holster_stud]
    for tp in thigh_parts:
        transfer_weights_only(tp, skin, side_lock=+1, smooth_weights=1)
    for wp in skirt_parts:
        transfer_weights_only(wp, skin, side_lock=0, smooth_weights=4)
    skirt_parts.extend(thigh_parts)

    skirt_rig = join_objects(skirt_parts, "Vesper_SkirtRig", run_auto_uv=True)
    skirt_rig.parent = armature
    arm_sk = skirt_rig.modifiers.new("Armature", "ARMATURE")
    arm_sk.object = armature

    # ==========================================================================
    # 5) CHUNKY ZZZ HIGH-TOP SNEAKERS (TONGUE + 3D LACES + HEEL LOOP) & GLOVES
    # ==========================================================================
    bg_parts = []
    shoes_slot = next(i for i, m in enumerate(body.data.materials) if m and "Shoes" in m.name)
    body_mw = body.matrix_world.copy()

    for side in (-1, 1):
        shoe = body.copy()
        shoe.data = body.data.copy()
        shoe.name = f"ZZZSneaker_{side}"
        shoe.modifiers.clear()
        shoe.parent = None
        bpy.context.collection.objects.link(shoe)
        for v in shoe.data.vertices:
            v.co = body_mw @ v.co
        shoe.matrix_world.identity()

        bpy.context.view_layer.objects.active = shoe
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(shoe.data)
        to_del = [
            f for f in bm.faces
            if f.material_index != shoes_slot or (f.calc_center_median().x * side) < 0.001
        ]
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="FACES")
        bmesh.update_edit_mesh(shoe.data)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.delete_loose()
        bpy.ops.object.mode_set(mode="OBJECT")

        sub_sh = shoe.modifiers.new("Subsurf", "SUBSURF")
        sub_sh.levels = 1
        sub_sh.render_levels = 1
        apply_all_modifiers(shoe)

        shoe_vs = [v.co for v in shoe.data.vertices]
        fx = sum(v.x for v in shoe_vs) / len(shoe_vs)
        fy = sum(v.y for v in shoe_vs) / len(shoe_vs)
        y_min = min(v.y for v in shoe_vs)
        y_max = max(v.y for v in shoe_vs)
        y_span = max(1e-4, y_max - y_min)
        z_min = min(v.z for v in shoe_vs)
        z_span = max(1e-4, max(v.z for v in shoe_vs) - z_min)

        for v in shoe.data.vertices:
            if 0.006 <= v.co.z <= 0.038:
                dx = v.co.x - fx
                dy = v.co.y - fy
                d2 = math.hypot(dx, dy)
                if d2 > 1e-4:
                    flare = 0.0075 * math.sin(((v.co.z - 0.006) / 0.032) * math.pi)
                    v.co.x += (dx / d2) * flare
                    v.co.y += (dy / d2) * flare * 0.90
            if v.co.z < 0.004:
                v.co.z = 0.000
            v.co.x = min(v.co.x, -0.003) if side < 0 else max(v.co.x, 0.003)

        shoe.data.materials.clear()
        shoe.data.materials.append(mat_sneaker)
        for f in shoe.data.polygons:
            f.material_index = 0
        uv_obj = shoe.data.uv_layers.active or shoe.data.uv_layers.new(name="UVMap")
        uv_obj.name = "UVMap"
        uv_layer = uv_obj.data
        for poly in shoe.data.polygons:
            for li in poly.loop_indices:
                co = shoe.data.vertices[shoe.data.loops[li].vertex_index].co
                u_sh = min(1.0, max(0.0, (co.y - y_min) / y_span))
                v_sh = min(1.0, max(0.0, (co.z - z_min) / z_span))
                uv_layer[li].uv = (u_sh, v_sh)
        set_smooth(shoe)
        transfer_weights_only(shoe, skin, side_lock=side, smooth_weights=1)
        bg_parts.append(shoe)

        # 5b) Sculpted high-top collar, pearl rim, ankle strap + chrome buckle, padded tongue, 3D laces & heel pull-loop
        collar = extract_bisected_shell(
            skin, f"HighTopCollar_{side}", 0.068, 0.160, 0.0072, mat_coat,
            solidify=0.0034, side_lock=side, subdiv=0, smooth_iters=1
        )
        collar_rim = extract_bisected_shell(
            skin, f"HighTopRim_{side}", 0.140, 0.164, 0.0102, mat_canvas,
            solidify=0.0028, side_lock=side, subdiv=0, smooth_iters=1
        )
        ankle_strap = extract_bisected_shell(
            skin, f"AnkleVelcroStrap_{side}", 0.118, 0.136, 0.0114, mat_leather,
            solidify=0.0026, side_lock=side, subdiv=0, smooth_iters=1
        )
        ankle_strap.data.materials.append(mat_trim)
        for f in ankle_strap.data.polygons:
            if (f.center.x * side) > abs(fx) + 0.020 and -0.035 < f.center.y < 0.015:
                f.material_index = 1

        # Raycast onto finished shoe vamp so tongue, laces, and heel pull-loop hug the sneaker cleanly!
        shoe_bvh = BVHTree.FromPolygons(
            [v.co for v in shoe.data.vertices],
            [tuple(f.vertices) for f in shoe.data.polygons],
        )
        t_pt, t_nrm, _, _ = shoe_bvh.ray_cast(Vector((fx, y_min + y_span * 0.42, 0.25)), Vector((0, 0, -1)))
        if t_pt is None:
            t_pt = Vector((fx, y_min + y_span * 0.42, 0.085))
        tongue = add_box(f"SneakerTongue_{side}", t_pt + Vector((0, 0.004, 0.010)), (0.030, 0.007, 0.028), mat_coat,
                         rot=(math.radians(-38), 0, 0), bevel=0.0025, segments=2)
        auto_uv(tongue)
        heel_loop = add_box(f"SneakerHeelLoop_{side}", (fx, y_min - 0.001, 0.148), (0.012, 0.010, 0.022), mat_crimson,
                            rot=(math.radians(10), 0, 0), bevel=0.002)
        auto_uv(heel_loop)
        heel_clip = add_box(f"SneakerHeelClip_{side}", (fx, y_min + 0.006, 0.034), (0.034, 0.012, 0.014), mat_trim,
                            rot=(math.radians(6), 0, 0), bevel=0.003, segments=2)
        auto_uv(heel_clip)
        lace_objs = [tongue, heel_loop, heel_clip]
        for lk in range(3):
            ly = y_min + y_span * (0.48 + lk * 0.10)
            l_pt, _, _, _ = shoe_bvh.ray_cast(Vector((fx, ly, 0.25)), Vector((0, 0, -1)))
            if l_pt is None:
                l_pt = Vector((fx, ly, 0.070 - lk * 0.008))
            for tilt in (-22, 22):
                lace = add_box(f"SneakerLace_{side}_{lk}_{tilt}", l_pt + Vector((0, 0, 0.0025)), (0.032, 0.0038, 0.0038), mat_canvas,
                               rot=(math.radians(-20), math.radians(tilt), 0), bevel=0.0008)
                auto_uv(lace)
                lace_objs.append(lace)

        for sp in [collar, collar_rim, ankle_strap] + lace_objs:
            transfer_weights_only(sp, skin, side_lock=side, smooth_weights=1)
            bg_parts.append(sp)

        # 5c) Layered fingerless tactical gloves + wrist velcro strap + beveled knuckle guard
        glove = extract_bisected_shell(
            skin, f"TacticalGlove_{side}", 1.24, 1.34, 0.0024, mat_leather,
            solidify=0.0016, side_lock=side,
            x_min_plane=(-0.560 if side < 0 else 0.495),
            x_max_plane=(-0.495 if side < 0 else 0.560),
            subdiv=0, smooth_iters=1
        )
        wrist_strap = extract_bisected_shell(
            skin, f"GloveWristStrap_{side}", 1.24, 1.34, 0.0042, mat_coat,
            solidify=0.0020, side_lock=side,
            x_min_plane=(-0.514 if side < 0 else 0.494),
            x_max_plane=(-0.494 if side < 0 else 0.514),
            subdiv=0, smooth_iters=1
        )
        knuckle_guard = add_box(f"GloveKnuckle_{side}", (side * 0.542, -0.016, 1.292), (0.022, 0.010, 0.036), mat_coat,
                                rot=(0, math.radians(-side * 12), 0), bevel=0.003)
        auto_uv(knuckle_guard)
        for gp in (glove, wrist_strap, knuckle_guard):
            transfer_weights_only(gp, skin, side_lock=side, smooth_weights=1)
            bg_parts.append(gp)

    boots_gloves = join_objects(bg_parts, "Vesper_BootsGloves", run_auto_uv=False)
    boots_gloves.parent = armature
    arm_bg = boots_gloves.modifiers.new("Armature", "ARMATURE")
    arm_bg.object = armature

    # Enforce dynamic sprint/run hair clearance against final coat, hood, innerwear & skin
    enforce_hair_clothing_clearance(zzz_hair, armature, [coat, innerwear, skin])

    # Cross-object 32-ray AO bake across all character parts + body/face occluders
    outfit_objs = [zzz_hair, innerwear, coat, skirt_rig, boots_gloves]
    all_occluders = [skin, face_obj] + outfit_objs
    for part in outfit_objs:
        bake_character_ao(part, occluders=all_occluders)

    # Export ONLY Armature + our 5 clean sculpted ZZZ SkinnedMeshRenderers
    for o in list(bpy.data.objects):
        if o != armature and o not in outfit_objs:
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.export_scene.gltf(
        filepath=VESPER_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_animations=False,
        export_vertex_color="ACTIVE",
    )
    print("Exported remodeled aplaybox/ZZZ-grade", VESPER_GLB,
          [(o.name, len(o.data.polygons)) for o in outfit_objs])


# ==============================================================================
# PART B: AAA TACTICAL ASSAULT RIFLE (HBR-30X NOCTURNE)
# ==============================================================================
def build_rifle():
    reset_scene()
    m_dark = make_mat("Gun_Graphite", (0.09, 0.11, 0.15, 1.0), metallic=0.65, roughness=0.38)
    m_steel = make_mat("Gun_Steel", (0.28, 0.33, 0.40, 1.0), metallic=0.85, roughness=0.28)
    m_ivory = make_mat("Gun_Ivory", (0.76, 0.78, 0.83, 1.0), metallic=0.15, roughness=0.32)
    m_rubber = make_mat("Gun_Rubber", (0.04, 0.043, 0.04, 1.0), roughness=0.88)
    m_gold = make_mat("Gun_GoldTrim", (0.82, 0.64, 0.38, 1.0), metallic=0.88, roughness=0.24)
    m_cyan = make_mat("Gun_NeonCyan", (0.20, 0.92, 1.0, 1.0), metallic=0.1, roughness=0.15,
                      emission=(0.25, 0.95, 1.0, 1.0), emission_strength=3.5)

    # Note: In Blender +Y is forward (maps to Unity +Z), +Z is up (maps to Unity +Y).
    parts = []
    def casing(name, sections, material):
        rings = []
        for y, half_width, base, top, chamfer in sections:
            rings.append([
                Vector((x, y, z)) for x, z in (
                    (-half_width + chamfer, base), (half_width - chamfer, base),
                    (half_width, base + chamfer), (half_width, top - chamfer),
                    (half_width - chamfer, top), (-half_width + chamfer, top),
                    (-half_width, top - chamfer), (-half_width, base + chamfer))
            ])
        mesh = loft_rings(name, rings, material, cap_ends=True)
        bm = bmesh.new()
        bm.from_mesh(mesh.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh.data)
        bm.free()
        bevel = mesh.modifiers.new("Machined edges", "BEVEL")
        bevel.width = .0019
        bevel.segments = 2
        bevel.limit_method = "ANGLE"
        weighted = mesh.modifiers.new("Face normals", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
        apply_all_modifiers(mesh)
        parts.append(mesh)

    casing("Faceted receiver and front shroud", [
        (-.088, .018, .004, .032, .004),
        (-.067, .023, -.006, .041, .006),
        (.079, .024, -.007, .041, .007),
        (.130, .027, -.010, .045, .008),
        (.188, .027, -.024, .042, .009),
        (.320, .025, -.025, .033, .008),
        (.380, .019, -.017, .026, .006),
    ], m_ivory)
    casing("Graphite lower action", [
        (-.075, .016, -.022, .008, .004),
        (-.042, .022, -.035, .011, .004),
        (.125, .022, -.037, .01, .005),
        (.174, .018, -.021, .006, .004),
    ], m_dark)
    for side in (-1, 1):
        # Recess-coloured port liners and small fasteners serve the large bevelled silhouette.
        parts.append(add_box("Port liner", (side * .0227, .064, .017),
                             (.004, .084, .014), m_dark, bevel=.0015))
        for index in range(4):
            vy = .210 + index * .031
            parts.append(add_box("Shroud flute", (side * (.0263 - index * .00065), vy, .001),
                                 (.0034, .017, .021), m_dark,
                                 rot=(math.radians(-21), 0, 0), bevel=.0015))
        for vy in (-.051, .146, .326):
            parts.append(add_cyl("Flush pin", (side * .025, vy, .019), .0037, .003,
                                 m_steel, rot=(0, math.pi * .5, 0), verts=12, bevel=.0006))
    for i in range(5):
        vy = 0.21 + i * 0.032
        parts.append(add_box(f"Rail_{i}", (0, vy, 0.038), (0.028, 0.016, 0.008), m_steel, bevel=0.001))
    for i in range(6):
        ry = -0.03 + i * 0.032
        parts.append(add_box(f"TopRail_{i}", (0, ry, 0.047), (0.028, 0.016, 0.007), m_dark, bevel=0.001))
    # Glowing cyan side energy strips + laser module + rear holographic ammo counter
    for side in (-1, 1):
        parts.append(add_box(f"EnergyStrip_{side}", (side * .025, .285, .020), (0.004, 0.13, 0.007), m_cyan, bevel=0.001))
    parts.append(add_box("LaserBox", (0.028, 0.34, 0.010), (0.016, 0.065, 0.020), m_dark, bevel=0.002))
    parts.append(add_box("LaserEmitter", (0.028, 0.375, 0.010), (0.008, 0.006, 0.008), m_cyan, bevel=0.001))
    parts.append(add_box("AmmoHudStrip", (0, -0.055, 0.046), (0.032, 0.005, 0.014), m_cyan, bevel=0.001))
    # Barrel + beveled tactical suppressor/compensator
    parts.append(add_cyl("Barrel", (0, 0.42, 0.010), 0.011, 0.12, m_steel, rot=(math.radians(90), 0, 0), bevel=0.001))
    muzzle_profile = ((.452, .0145), (.459, .018), (.528, .018), (.533, .015),
                      (.533, .0095), (.531, .008), (.494, .008))
    aperture = loft_rings("Recessed muzzle aperture", [
        [Vector((r * math.cos(i * math.tau / 24), y, .010 + r * math.sin(-i * math.tau / 24)))
         for i in range(24)]
        for y, r in muzzle_profile
    ], None, material_per_ring=(0, 0, 0, 1, 1, 2), materials=[m_dark, m_steel, m_rubber])
    parts.append(aperture)
    parts.append(add_cyl("MuzzleCollar", (0, 0.452, 0.010), 0.020, 0.014, m_gold, rot=(math.radians(90), 0, 0), bevel=0.001))

    # Ergonomic pistol grip + trigger guard
    parts.append(add_box("PistolGrip", (0, -0.032, -0.068), (0.030, 0.040, 0.098), m_rubber,
                         rot=(math.radians(-22), 0, 0), bevel=0.006, segments=2))
    parts.append(add_box("TriggerGuard", (0, 0.020, -0.058), (0.018, 0.065, 0.008), m_steel, bevel=0.002))
    # Angled tactical foregrip
    # Oval palm swell with a flared heel and a neck tucked beneath the shroud.
    grip_rings = []
    for z, width, depth in [(-.111,.010,.012),(-.107,.012,.014),
                            (-.093,.011,.013),(-.066,.013,.015),
                            (-.044,.012,.014),(-.027,.010,.012),(-.014,.014,.018)]:
        offset = .245 - (z + .056) * .14
        grip_rings.append([Vector((width * math.cos(i * math.tau / 24),
                                  offset + depth * math.sin(i * math.tau / 24), z))
                           for i in range(24)])
    parts.append(loft_rings("Moulded foregrip", grip_rings, m_rubber, cap_ends=True))

    # Skeletal stock + cheek rest + buttpad
    parts.append(add_box("StockUpper", (0, -0.14, 0.014), (0.026, 0.17, 0.024), m_steel, bevel=0.003))
    parts.append(add_box("StockLower", (0, -0.135, -0.022), (0.020, 0.15, 0.016), m_dark,
                         rot=(math.radians(-12), 0, 0), bevel=0.002))
    parts.append(add_box("CheekRest", (0, -0.145, 0.028), (0.036, 0.085, 0.020), m_ivory, bevel=0.005))
    parts.append(add_box("ButtPad", (0, -0.228, -0.008), (0.034, 0.024, 0.095), m_rubber, bevel=0.005))

    # Sleek low-profile holographic reflex sight
    parts.append(add_box("SightBase", (0, 0.07, 0.048), (0.032, 0.072, 0.012), m_dark, bevel=0.002))
    optic_profile = [(-.017, .056), (.017, .056), (.016, .074), (.011, .081),
                    (-.011, .081), (-.016, .074)]
    optic_inner = [(x * .68, .067 + (z - .067) * .66) for x, z in optic_profile]
    optic = loft_rings("Open reflex optic", [
        [Vector((x, y, z)) for x, z in profile]
        for y, profile in ((.041, optic_inner), (.041, optic_profile),
                           (.092, optic_profile), (.092, optic_inner), (.041, optic_inner))
    ], m_dark)
    parts.append(optic)
    parts.append(add_box("Sight lens", (0, .072, .063), (.022, .004, .009), m_steel, bevel=.001))

    rifle_body = join_objects(parts, "RifleBody")

    # Separate Magazine object for reload animation
    mag_main = add_box("MagMain", (0, 0.105, -0.078), (0.028, 0.052, 0.105), m_dark,
                       rot=(math.radians(12), 0, 0), bevel=0.004)
    mag_pad = add_box("MagPad", (0, 0.117, -0.132), (0.032, 0.058, 0.014), m_gold,
                      rot=(math.radians(12), 0, 0), bevel=0.002)
    magazine = join_objects([mag_main, mag_pad], "Magazine")

    out_path = os.path.join(WEAPONS_DIR, "HBR30X_Nocturne.glb")
    bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", export_yup=True)
    print("Exported", out_path)


# ==============================================================================
# PART C: ANIME NIGHT URBAN PROPS (STREET LAMP, VENDING, ARCH GATE, CANISTER, KIOSK, BARRIER)
# ==============================================================================
def export_prop(objs, filename):
    path = os.path.join(MESHES_DIR, filename)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True)
    print("Exported", path)


def build_urban_props():
    # 1) StreetLamp_Anime.glb (origin at base z=0, curved gooseneck pointing +X)
    reset_scene()
    m_pole = make_mat("Prop_DarkSteel", (0.14, 0.17, 0.24, 1.0), metallic=0.78, roughness=0.34)
    m_trim = make_mat("Prop_SilverTrim", (0.58, 0.64, 0.74, 1.0), metallic=0.85, roughness=0.25)
    m_bulb = make_mat("Prop_LampGlow", (1.0, 0.78, 0.45, 1.0), emission=(1.0, 0.80, 0.48, 1.0), emission_strength=3.6)
    m_banner = make_mat("Prop_HoloBanner", (0.20, 0.85, 1.0, 1.0), emission=(0.20, 0.85, 1.0, 1.0), emission_strength=1.35)

    p = []
    p.append(add_cyl("PoleFoot", (0, 0, 0.08), 0.20, 0.16, m_pole, bevel=0.012))
    p.append(add_cyl("PoleBase", (0, 0, 0.34), 0.135, 0.40, m_pole, bevel=0.015))
    p.append(add_cyl("PoleBaseCollar", (0, 0, 0.56), 0.115, 0.06, m_trim, bevel=0.006))
    p.append(add_cyl("PoleShaft", (0, 0, 2.40), 0.056, 3.70, m_pole, bevel=0.004))
    p.append(add_cyl("PoleAccentRing", (0, 0, 3.18), 0.068, 0.06, m_bulb, bevel=0.003))
    # Smooth curved gooseneck arm (7 lofted tubular segments from x=0,z=4.22 up & over to x=0.88,z=4.78)
    neck_pts = [
        (0.00, 0.0, 4.20), (0.04, 0.0, 4.46), (0.15, 0.0, 4.70),
        (0.32, 0.0, 4.86), (0.54, 0.0, 4.92), (0.74, 0.0, 4.86), (0.88, 0.0, 4.74)
    ]
    for idx in range(len(neck_pts) - 1):
        p0 = Vector(neck_pts[idx])
        p1 = Vector(neck_pts[idx + 1])
        mid = (p0 + p1) * 0.5
        seg = p1 - p0
        ang_y = math.atan2(seg.x, seg.z)
        p.append(add_cyl(f"NeckSeg_{idx}", tuple(mid), 0.042, seg.length + 0.025, m_pole,
                         rot=(0, ang_y, 0), verts=16, bevel=0.002))
    # Luminaire head with cooling fins + recessed lens
    p.append(add_box("LampHead", (0.94, 0, 4.68), (0.52, 0.28, 0.11), m_pole, rot=(0, math.radians(8), 0), bevel=0.014))
    p.append(add_box("LampHood", (0.94, 0, 4.73), (0.42, 0.22, 0.04), m_trim, rot=(0, math.radians(8), 0), bevel=0.006))
    p.append(add_box("LampLens", (0.94, 0, 4.615), (0.38, 0.19, 0.028), m_bulb, rot=(0, math.radians(8), 0), bevel=0.004))
    # Bolted side banner frame + thin metallic spine + double-sided backlit graphic
    p.append(add_box("BannerTopBar", (0.39, 0, 3.64), (0.68, 0.048, 0.045), m_trim, bevel=0.005))
    p.append(add_box("BannerBotBar", (0.39, 0, 2.36), (0.68, 0.048, 0.045), m_trim, bevel=0.005))
    p.append(add_box("BannerCorePlate", (0.39, 0, 3.00), (0.58, 0.014, 1.20), m_pole, bevel=0.003))
    for offset_y, rot_z in ((-0.012, 0.0), (0.012, math.pi)):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.39, offset_y, 3.00), rotation=(math.radians(90), 0, rot_z))
        banner = bpy.context.active_object
        banner.name = f"BannerPanel_{offset_y}"
        banner.scale = (0.54, 1.16, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        banner.data.materials.append(m_banner)
        p.append(banner)
    join_objects(p, "StreetLamp_Anime", skip_uv_mats={"Prop_HoloBanner"})
    export_prop(p, "StreetLamp_Anime.glb")

    # 2) VendingMachine_Anime.glb (True 3D recessed showcase + 3 shelves + 18 3D drink cans + illuminated header)
    reset_scene()
    m_body = make_mat("Vending_Body", (0.14, 0.18, 0.28, 1.0), metallic=0.38, roughness=0.36)
    m_dark = make_mat("Vending_Dark", (0.07, 0.08, 0.12, 1.0), metallic=0.45, roughness=0.45)
    m_frame = make_mat("Vending_Trim", (0.56, 0.62, 0.72, 1.0), metallic=0.82, roughness=0.24)
    m_header = make_mat("Vending_Header", (0.90, 0.94, 0.98, 1.0), emission=(0.85, 0.92, 0.98, 1.0), emission_strength=1.55)
    m_neon = make_mat("Vending_Neon", (0.35, 0.88, 1.0, 1.0), emission=(0.35, 0.88, 1.0, 1.0), emission_strength=2.8)
    m_can_a = make_mat("Vending_CanCyan", (0.20, 0.75, 0.92, 1.0), metallic=0.55, roughness=0.25)
    m_can_b = make_mat("Vending_CanCoral", (0.86, 0.24, 0.34, 1.0), metallic=0.55, roughness=0.25)
    m_can_c = make_mat("Vending_CanGold", (0.92, 0.68, 0.24, 1.0), metallic=0.65, roughness=0.22)

    v = []
    # Main rear body & lower dispense housing leaving true recessed upper alcove (z=0.86..1.66, y>0.04)
    v.append(add_box("CabinetBack", (0, -0.14, 1.04), (1.10, 0.42, 2.04), m_body, bevel=0.042, segments=4))
    v.append(add_box("LowerHousing", (0, 0.16, 0.45), (1.10, 0.36, 0.86), m_body, bevel=0.040, segments=4))
    v.append(add_box("HeaderHousing", (0, 0.16, 1.86), (1.10, 0.36, 0.38), m_body, bevel=0.040, segments=4))
    v.append(add_box("BaseSkid", (0, 0.0, 0.04), (1.14, 0.74, 0.08), m_frame, bevel=0.008))
    v.append(add_box("SideTrimL", (-0.54, 0.01, 1.05), (0.045, 0.72, 2.02), m_frame, bevel=0.008))
    v.append(add_box("SideTrimR", (0.54, 0.01, 1.05), (0.045, 0.72, 2.02), m_frame, bevel=0.008))
    # Display inner backing + overhead Showcase LED tube
    v.append(add_box("ShowcaseBack", (0, 0.075, 1.27), (0.98, 0.03, 0.78), m_dark, bevel=0.004))
    v.append(add_box("ShowcaseLED", (0, 0.24, 1.64), (0.92, 0.04, 0.03), m_neon, bevel=0.004))
    v.append(add_box("DispenseRecess", (0, 0.33, 0.28), (0.72, 0.05, 0.22), m_dark, bevel=0.006))
    v.append(add_box("DispenseFlap", (0, 0.35, 0.31), (0.64, 0.02, 0.14), m_frame, bevel=0.004))
    v.append(add_box("CoinModule", (0.36, 0.352, 0.70), (0.14, 0.03, 0.22), m_frame, bevel=0.005))
    # 3 Physical shelves + 18 3D cans inside alcove
    can_mats = [m_can_a, m_can_b, m_can_c]
    for s_idx, sz in enumerate((0.92, 1.18, 1.44)):
        v.append(add_box(f"Shelf_{s_idx}", (0, 0.19, sz), (0.96, 0.23, 0.022), m_frame, bevel=0.004))
        for c_idx in range(6):
            cx = -0.375 + c_idx * 0.15
            cm = can_mats[(s_idx + c_idx) % 3]
            v.append(add_cyl(f"Can_{s_idx}_{c_idx}", (cx, 0.21, sz + 0.075), 0.034, 0.125, cm, verts=16, bevel=0.004))
            v.append(add_cyl(f"CanTop_{s_idx}_{c_idx}", (cx, 0.21, sz + 0.138), 0.031, 0.008, m_frame, verts=16, bevel=0.001))
    # Aluminum perimeter bezel framing the recessed display window (without blocking cans)
    v.append(add_box("BezelBot", (0, 0.335, 0.87), (1.00, 0.04, 0.04), m_frame, bevel=0.005))
    v.append(add_box("BezelTop", (0, 0.335, 1.66), (1.00, 0.04, 0.04), m_frame, bevel=0.005))
    # Illuminated upper header marquee panel facing +Y
    v.append(add_box("HeaderBezel", (0, 0.34, 1.86), (1.00, 0.03, 0.30), m_frame, bevel=0.005))
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0.358, 1.86), rotation=(math.radians(-90), 0, math.radians(180)))
    hdr = bpy.context.active_object
    hdr.name = "HeaderPanel"
    hdr.scale = (0.94, 0.25, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    hdr.data.materials.append(m_header)
    v.append(hdr)
    join_objects(v, "VendingMachine_Anime", skip_uv_mats={"Vending_Header"})
    export_prop(v, "VendingMachine_Anime.glb")

    # 3) NeonArchGate.glb (Detailed harbor gantry with Warren lattice trusses, cross-braces & 4 overhead floodlights)
    reset_scene()
    m_steel = make_mat("Gate_Steel", (0.12, 0.14, 0.19, 1.0), metallic=0.74, roughness=0.40)
    m_alloy = make_mat("Gate_Alloy", (0.44, 0.49, 0.56, 1.0), metallic=0.82, roughness=0.32)
    m_cyan = make_mat("Gate_CyanNeon", (0.65, 0.86, 0.98, 1.0), emission=(0.65, 0.86, 0.98, 1.0), emission_strength=1.5)
    m_pink = make_mat("Gate_MagentaNeon", (0.94, 0.62, 0.34, 1.0), emission=(0.94, 0.62, 0.34, 1.0), emission_strength=1.5)
    m_board = make_mat("Gate_SignBoard", (0.9, 0.92, 0.95, 1.0), emission=(0.9, 0.92, 0.95, 1.0), emission_strength=1.0)

    g = []
    for side in (-1, 1):
        lx = side * 5.85
        g.append(add_box(f"Footing_{side}", (lx, 0, 0.45), (1.02, 1.10, 0.90), m_steel, bevel=0.03))
        for fy in (-0.28, 0.28):
            g.append(add_box(f"PillarCol_{side}_{fy}", (lx, fy, 3.85), (0.38, 0.18, 6.80), m_steel, bevel=0.015))
        for h_idx in range(1, 6):
            hz = 1.2 + h_idx * 1.05
            g.append(add_box(f"PillarTie_{side}_{h_idx}", (lx, 0, hz), (0.42, 0.62, 0.10), m_alloy, bevel=0.008))
            g.append(add_box(f"PillarX_{side}_{h_idx}", (lx, 0, hz - 0.50), (0.14, 0.68, 0.08), m_alloy,
                             rot=(math.radians(52 if h_idx % 2 == 0 else -52), 0, 0), bevel=0.006))
        g.append(add_box(f"PillarFlange_{side}", (lx - side * 0.24, 0, 3.85), (0.10, 0.72, 6.60), m_alloy, bevel=0.012))
        g.append(add_box(f"PillarNeonCyan_{side}", (lx - side * 0.28, 0.37, 3.85), (0.055, 0.055, 5.80), m_cyan, bevel=0.006))
        g.append(add_box(f"PillarNeonCyanB_{side}", (lx - side * 0.28, -0.37, 3.85), (0.055, 0.055, 5.80), m_cyan, bevel=0.006))
        g.append(add_box(f"Brace_{side}", (side * 4.75, 0, 6.05), (2.40, 0.32, 0.30), m_alloy,
                         rot=(0, math.radians(-side * 38), 0), bevel=0.015))
    g.append(add_box("TopBeamLower", (0, 0, 6.85), (12.6, 0.75, 0.38), m_steel, bevel=0.02))
    g.append(add_box("TopBeamUpper", (0, 0, 7.68), (12.9, 0.85, 0.34), m_steel, bevel=0.02))
    for i in range(-5, 6):
        g.append(add_box(f"TrussRib_{i}", (i * 1.05, 0, 7.26), (0.12, 0.56, 0.65), m_alloy, bevel=0.008))
        if i < 5:
            ang = 44 if i % 2 == 0 else -44
            g.append(add_box(f"TrussDiag_{i}", (i * 1.05 + 0.525, 0, 7.26), (0.09, 0.42, 0.92), m_alloy,
                             rot=(0, math.radians(ang), 0), bevel=0.006))
    for fx in (-4.0, -1.8, 1.8, 4.0):
        g.append(add_cyl(f"FloodCan_{fx}", (fx, -0.45, 6.55), 0.14, 0.32, m_steel,
                         rot=(math.radians(38), 0, 0), verts=16, bevel=0.01))
        g.append(add_cyl(f"FloodLens_{fx}", (fx, -0.54, 6.42), 0.11, 0.03, m_pink,
                         rot=(math.radians(38), 0, 0), verts=16, bevel=0.003))
    g.append(add_box("TopNeonMagenta", (0, -0.44, 7.68), (11.6, 0.06, 0.07), m_pink, bevel=0.006))
    g.append(add_box("TopNeonMagentaF", (0, 0.44, 7.68), (11.6, 0.06, 0.07), m_pink, bevel=0.006))
    g.append(add_box("LowerNeonCyan", (0, -0.39, 6.64), (11.2, 0.06, 0.06), m_cyan, bevel=0.006))
    g.append(add_box("SignHousing", (0, 0, 6.18), (5.45, 0.34, 2.38), m_steel, bevel=0.02))
    g.append(add_box("SignFrameRim", (0, 0, 6.18), (5.26, 0.36, 2.22), m_alloy, bevel=0.012))
    for side_y, rot_z in ((-0.19, 0.0), (0.19, math.pi)):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, side_y, 6.18), rotation=(math.radians(90), 0, rot_z))
        face = bpy.context.active_object
        face.name = f"SignFace_{side_y}"
        face.scale = (5.05, 2.08, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        face.data.materials.append(m_board)
        g.append(face)
    join_objects(g, "NeonArchGate", skip_uv_mats={"Gate_SignBoard"})
    export_prop(g, "NeonArchGate.glb")

    # 4) ExplosiveCanister.glb (height 1.18m, radius 0.33m, top roll cage + gauge + hazard bands)
    reset_scene()
    m_red = make_mat("Canister_Red", (0.78, 0.11, 0.16, 1.0), metallic=0.45, roughness=0.32)
    m_dark = make_mat("Canister_Dark", (0.14, 0.16, 0.22, 1.0), metallic=0.75, roughness=0.35)
    m_core = make_mat("Canister_GlowCore", (1.0, 0.38, 0.12, 1.0), emission=(1.0, 0.42, 0.12, 1.0), emission_strength=3.8)
    m_brass = make_mat("Canister_Brass", (0.85, 0.65, 0.30, 1.0), metallic=0.80, roughness=0.25)

    c = []
    c.append(add_cyl("DrumBody", (0, 0, 0.54), 0.31, 1.02, m_red, verts=28, bevel=0.015))
    c.append(add_cyl("BottomRim", (0, 0, 0.05), 0.335, 0.10, m_dark, verts=28, bevel=0.008))
    c.append(add_cyl("LowRib", (0, 0, 0.34), 0.335, 0.06, m_dark, verts=28, bevel=0.006))
    c.append(add_cyl("MidRib", (0, 0, 0.56), 0.338, 0.08, m_dark, verts=28, bevel=0.008))
    c.append(add_cyl("GlowBand", (0, 0, 0.78), 0.328, 0.085, m_core, verts=28, bevel=0.004))
    c.append(add_cyl("TopRim", (0, 0, 1.04), 0.335, 0.09, m_dark, verts=28, bevel=0.008))
    c.append(add_cyl("ValveNeck", (0.0, 0.0, 1.11), 0.08, 0.08, m_brass, verts=16, bevel=0.004))
    c.append(add_cyl("GaugeDial", (0.13, 0.0, 1.15), 0.048, 0.03, m_brass, rot=(math.radians(90), 0, 0), verts=16))
    for i in range(4):
        ang = i * (math.pi * 0.5)
        c.append(add_cyl(f"CageStrut_{i}", (math.cos(ang) * 0.24, math.sin(ang) * 0.24, 1.14), 0.018, 0.16, m_dark, verts=10))
    c.append(add_cyl("GuardRing", (0, 0, 1.21), 0.25, 0.032, m_dark, verts=24, end_fill_type="NOTHING", solidify=0.025))
    join_objects(c, "ExplosiveCanister")
    export_prop(c, "ExplosiveCanister.glb")

    # 5) HoloKiosk.glb (Sculpted rounded anime harbor terminal — cylindrical stanchions + curved arch canopy)
    reset_scene()
    m_body = make_mat("Kiosk_Metal", (0.13, 0.16, 0.25, 1.0), metallic=0.72, roughness=0.32)
    m_alloy = make_mat("Kiosk_Alloy", (0.45, 0.50, 0.58, 1.0), metallic=0.80, roughness=0.28)
    m_holo = make_mat("Kiosk_Holo", (0.28, 0.92, 1.0, 1.0), emission=(0.28, 0.92, 1.0, 1.0), emission_strength=2.2)
    m_trim = make_mat("Kiosk_Amber", (1.0, 0.62, 0.22, 1.0), emission=(1.0, 0.62, 0.22, 1.0), emission_strength=2.8)

    k = []
    ped = add_cyl("Pedestal", (0, 0, 0.11), 0.46, 0.22, m_body, verts=28, bevel=0.03)
    ped.scale = (1.0, 0.58, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    k.append(ped)
    k.append(add_box("ConsoleDeck", (0, 0.15, 0.92), (0.72, 0.26, 0.10), m_alloy,
                     rot=(math.radians(24), 0, 0), bevel=0.032, segments=4))
    for side in (-1, 1):
        k.append(add_cyl(f"Col_{side}", (side * 0.36, 0, 1.24), 0.068, 2.08, m_body, verts=20, bevel=0.015))
        k.append(add_cyl(f"ColRing_{side}", (side * 0.36, 0, 0.95), 0.082, 0.06, m_alloy, verts=20, bevel=0.008))
    k.append(add_box("CanopyArch", (0, 0.05, 2.33), (0.94, 0.46, 0.14), m_body,
                     rot=(math.radians(8), 0, 0), bevel=0.055, segments=4))
    k.append(add_cyl("AmberAccent", (-0.43, 0, 1.35), 0.018, 1.56, m_trim, verts=12, bevel=0.004))
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0.02, 1.48), rotation=(math.radians(90), 0, 0))
    holo_plane = bpy.context.active_object
    holo_plane.name = "HoloScreen"
    holo_plane.scale = (0.56, 1.32, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    holo_plane.data.materials.append(m_holo)
    k.append(holo_plane)
    join_objects(k, "HoloKiosk", skip_uv_mats={"Kiosk_Holo"})
    export_prop(k, "HoloKiosk.glb")

    # 6) TacticalBarrier_Beveled.glb (Smoothed Jersey barrier + plump subsurf organic sandbags)
    reset_scene()
    m_conc = make_mat("Barrier_Armor", (0.28, 0.31, 0.36, 1.0), metallic=0.10, roughness=0.68)
    m_steel = make_mat("Barrier_Steel", (0.14, 0.16, 0.21, 1.0), metallic=0.72, roughness=0.36)
    m_bag = make_mat("Barrier_Sandbag", (0.32, 0.30, 0.25, 1.0), metallic=0.04, roughness=0.82)
    m_glow = make_mat("Barrier_Light", (1.0, 0.68, 0.24, 1.0), emission=(1.0, 0.68, 0.24, 1.0), emission_strength=2.6)

    b = []
    jersey_profile = [
        (-0.34, 0.00), (0.34, 0.00), (0.34, 0.14), (0.24, 0.34),
        (0.13, 0.96), (-0.13, 0.96), (-0.24, 0.34), (-0.34, 0.14)
    ]
    rings = []
    for rx in (-0.98, -0.78, 0.78, 0.98):
        rings.append([Vector((rx, py, pz)) for (py, pz) in jersey_profile])
    jersey = loft_rings("JerseyBody", rings, m_conc, closed_loop=True, cap_ends=True)
    add_bevel(jersey, 0.028, 3)
    apply_all_modifiers(jersey)
    set_smooth(jersey)
    b.append(jersey)
    for side in (-1, 1):
        b.append(add_box(f"EndCap_{side}", (side * 0.92, 0, 0.50), (0.16, 0.42, 0.88), m_steel, bevel=0.035, segments=4))
        b.append(add_box(f"Marker_{side}", (0, side * 0.175, 0.78), (1.36, 0.025, 0.055), m_glow, bevel=0.008, segments=2))
    for sx, sy, sz, rz in ((-0.52, -0.34, 0.09, 6), (0.05, -0.35, 0.09, -4), (0.58, -0.34, 0.09, 8), (-0.22, -0.31, 0.24, -5)):
        sb = add_box(f"Sandbag_{sx}_{sz}", (sx, sy, sz), (0.56, 0.32, 0.17), m_bag,
                     rot=(0, 0, math.radians(rz)), bevel=0.045, segments=2)
        sub_sb = sb.modifiers.new("Subsurf", "SUBSURF")
        sub_sb.levels = 2
        sub_sb.render_levels = 2
        apply_all_modifiers(sb)
        set_smooth(sb)
        b.append(sb)
    join_objects(b, "TacticalBarrier_Beveled")
    export_prop(b, "TacticalBarrier_Beveled.glb")

    # 7) PatrolTruck_3D.glb (Sculpted curved anime tactical SUV/van body, cylindrical bullbar, arched fenders & 5-spoke wheels)
    reset_scene()
    m_truck = make_mat("Truck_Body", (0.11, 0.15, 0.23, 1.0), metallic=0.25, roughness=0.48)
    m_cabin = make_mat("Truck_Trim", (0.08, 0.09, 0.13, 1.0), metallic=0.55, roughness=0.42)
    m_glass = make_mat("Truck_Glass", (0.05, 0.08, 0.14, 1.0), metallic=0.88, roughness=0.12)
    m_tire = make_mat("Truck_Tire", (0.04, 0.04, 0.05, 1.0), metallic=0.08, roughness=0.80)
    m_rim = make_mat("Truck_Rim", (0.62, 0.66, 0.74, 1.0), metallic=0.85, roughness=0.25)
    m_head = make_mat("Truck_Headlight", (1.0, 0.90, 0.72, 1.0), emission=(1.0, 0.90, 0.72, 1.0), emission_strength=3.4)
    m_tail = make_mat("Truck_Taillight", (1.0, 0.22, 0.18, 1.0), emission=(1.0, 0.22, 0.18, 1.0), emission_strength=2.8)
    m_bar_c = make_mat("Truck_LightbarCyan", (0.28, 0.90, 1.0, 1.0), emission=(0.28, 0.90, 1.0, 1.0), emission_strength=3.2)
    m_bar_a = make_mat("Truck_LightbarAmber", (1.0, 0.65, 0.24, 1.0), emission=(1.0, 0.65, 0.24, 1.0), emission_strength=3.2)

    t = []
    # 1) Lower Body + Sloped Hood (crisp automotive Bevel silhouette without Subsurf puffing)
    lower_stations = [
        (2.20, 0.82, 0.90, 0.84, 0.44, 0.84, 1.08),
        (1.35, 0.92, 0.98, 0.92, 0.42, 0.88, 1.18),
        (-1.30, 0.92, 0.98, 0.92, 0.42, 0.88, 1.20),
        (-2.22, 0.86, 0.93, 0.88, 0.44, 0.86, 1.18),
    ]
    lower_rings = []
    for y_s, wb, wm, wt, zb, zm, zt in lower_stations:
        lower_rings.append([
            Vector((-wb, y_s, zb)),
            Vector((-wm, y_s, zm)),
            Vector((-wt, y_s, zt)),
            Vector((wt, y_s, zt)),
            Vector((wm, y_s, zm)),
            Vector((wb, y_s, zb)),
        ])
    lower = loft_rings("TruckLowerBody", lower_rings, m_truck, closed_loop=True, cap_ends=True)
    add_bevel(lower, 0.06, 3)
    apply_all_modifiers(lower)
    set_smooth(lower)
    t.append(lower)

    # 2) Tapered Sculpted Greenhouse (clean sloped A-pillar & rear tailgate)
    cabin_stations = [
        (1.26, 0.90, 0.84, 1.14, 1.20),
        (0.76, 0.90, 0.77, 1.14, 1.94),
        (-1.74, 0.90, 0.77, 1.14, 1.96),
        (-2.12, 0.87, 0.82, 1.14, 1.26),
    ]
    cabin_rings = []
    for y_s, wb, wt, zb, zt in cabin_stations:
        cabin_rings.append([
            Vector((-wb, y_s, zb)),
            Vector((-wt, y_s, zt)),
            Vector((wt, y_s, zt)),
            Vector((wb, y_s, zb)),
        ])
    cabin = loft_rings("TruckCabin", cabin_rings, m_truck, closed_loop=True, cap_ends=True)
    add_bevel(cabin, 0.055, 3)
    apply_all_modifiers(cabin)
    set_smooth(cabin)
    t.append(cabin)

    # Rounded bumpers + cylindrical steel bullbar pipes
    t.append(add_box("FrontBumper", (0, 2.24, 0.44), (1.88, 0.24, 0.24), m_cabin, bevel=0.065, segments=4))
    t.append(add_box("RearBumper", (0, -2.28, 0.44), (1.88, 0.22, 0.22), m_cabin, bevel=0.065, segments=4))
    t.append(add_cyl("BullBarTopPipe", (0, 2.38, 0.84), 0.028, 1.48, m_cabin, rot=(0, math.radians(90), 0), verts=16))
    t.append(add_cyl("BullBarMidPipe", (0, 2.38, 0.64), 0.024, 1.48, m_cabin, rot=(0, math.radians(90), 0), verts=16))
    for bx in (-0.42, 0.42):
        t.append(add_cyl(f"BullBarPost_{bx}", (bx, 2.35, 0.66), 0.026, 0.46, m_cabin, verts=16))
    # Flush tapered windshield, side glass & rear tailgate glass
    t.append(add_box("Grille", (0, 2.22, 0.88), (1.28, 0.08, 0.30), m_cabin, bevel=0.025, segments=3))
    t.append(add_box("Windshield", (0, 1.01, 1.56), (1.44, 0.04, 0.74), m_glass, rot=(math.radians(34), 0, 0), bevel=0.012, segments=2))
    t.append(add_box("RearGlass", (0, -1.93, 1.60), (1.36, 0.04, 0.62), m_glass, rot=(math.radians(-28.5), 0, 0), bevel=0.012, segments=2))
    for sx in (-1, 1):
        t.append(add_box(f"SideGlassF_{sx}", (sx * 0.835, 0.20, 1.54), (0.04, 0.92, 0.48), m_glass,
                         rot=(0, -sx * math.radians(9.2), 0), bevel=0.012, segments=2))
        t.append(add_box(f"SideGlassR_{sx}", (sx * 0.835, -0.95, 1.54), (0.04, 1.12, 0.48), m_glass,
                         rot=(0, -sx * math.radians(9.2), 0), bevel=0.012, segments=2))
    for px in (-0.82, 0.82):
        t.append(add_box(f"DoorHandle_{px}", (px * 1.18, 0.52, 1.06), (0.04, 0.16, 0.045), m_cabin, bevel=0.015, segments=3))
    # Sleek curved roof rails + teardrop beveled dual-color tactical lightbar
    for rx in (-0.64, 0.64):
        t.append(add_cyl(f"RoofRail_{rx}", (rx, -0.75, 2.02), 0.025, 2.20, m_cabin, rot=(math.radians(90), 0, 0), verts=14))
    t.append(add_box("LightbarBase", (0, 0.58, 1.99), (1.16, 0.22, 0.045), m_cabin, bevel=0.018, segments=3))
    t.append(add_box("LightbarGlowL", (-0.28, 0.58, 2.035), (0.50, 0.15, 0.052), m_bar_c, bevel=0.020, segments=4))
    t.append(add_box("LightbarGlowR", (0.28, 0.58, 2.035), (0.50, 0.15, 0.052), m_bar_a, bevel=0.020, segments=4))
    # Aerodynamic side mirrors, curved headlights, taillights
    for sx in (-1, 1):
        t.append(add_box(f"Mirror_{sx}", (sx * 1.02, 0.98, 1.38), (0.12, 0.16, 0.18), m_cabin, bevel=0.035, segments=3))
        t.append(add_box(f"Headlight_{sx}", (sx * 0.68, 2.20, 0.94), (0.34, 0.08, 0.12), m_head, bevel=0.03, segments=3))
        t.append(add_box(f"Taillight_{sx}", (sx * 0.78, -2.24, 0.96), (0.26, 0.08, 0.18), m_tail, bevel=0.03, segments=3))
    # 4 recessed wheels + rims + non-occluding upper fender arch lips
    for wx in (-0.90, 0.90):
        for wy in (1.42, -1.28):
            t.append(add_cyl(f"Tire_{wx}_{wy}", (wx, wy, 0.39), 0.39, 0.28, m_tire,
                             rot=(0, math.radians(90), 0), verts=28, bevel=0.04))
            t.append(add_cyl(f"Rim_{wx}_{wy}", (wx + (0.05 if wx > 0 else -0.05), wy, 0.39), 0.23, 0.24, m_rim,
                             rot=(0, math.radians(90), 0), verts=18, bevel=0.015))
            t.append(add_box(f"FenderLip_{wx}_{wy}", (wx * 1.03, wy, 0.85), (0.14, 0.82, 0.09), m_cabin,
                             bevel=0.03, segments=3))
    join_objects(t, "PatrolTruck_3D")
    export_prop(t, "PatrolTruck_3D.glb")

    # 8) CargoContainer_3D.glb (Corrugated 3D ISO Container: 2.56m X, 6.00m Y, 2.56m Z)
    reset_scene()
    m_wall = make_mat("Container_Body", (0.18, 0.24, 0.35, 1.0), metallic=0.45, roughness=0.48)
    m_rail = make_mat("Container_Rail", (0.11, 0.14, 0.20, 1.0), metallic=0.68, roughness=0.38)
    m_latch = make_mat("Container_Latch", (0.64, 0.68, 0.74, 1.0), metallic=0.82, roughness=0.28)
    m_plate = make_mat("Container_Plate", (0.86, 0.88, 0.92, 1.0), metallic=0.20, roughness=0.35)

    c3 = []
    c3.append(add_box("CoreBox", (0, 0, 1.28), (2.44, 5.88, 2.40), m_wall, bevel=0.015))
    # Corner posts & top/bottom longitudinal heavy ISO frame rails
    for sx in (-1.21, 1.21):
        for sy in (-2.93, 2.93):
            c3.append(add_box(f"CornerPost_{sx}_{sy}", (sx, sy, 1.28), (0.18, 0.18, 2.56), m_rail, bevel=0.015))
        c3.append(add_box(f"TopRailX_{sx}", (sx, 0, 2.49), (0.16, 6.00, 0.16), m_rail, bevel=0.012))
        c3.append(add_box(f"BotRailX_{sx}", (sx, 0, 0.08), (0.16, 6.00, 0.16), m_rail, bevel=0.012))
    for sy in (-2.93, 2.93):
        c3.append(add_box(f"TopRailY_{sy}", (0, sy, 2.49), (2.56, 0.16, 0.16), m_rail, bevel=0.012))
        c3.append(add_box(f"BotRailY_{sy}", (0, sy, 0.08), (2.56, 0.16, 0.16), m_rail, bevel=0.012))
    # 16 vertical corrugated ribs along side walls and roof ribs
    for i in range(16):
        ry = -2.62 + i * 0.35
        c3.append(add_box(f"SideRib_{i}", (0, ry, 1.28), (2.56, 0.15, 2.24), m_wall, bevel=0.008))
        c3.append(add_box(f"RoofRib_{i}", (0, ry, 2.50), (2.28, 0.16, 0.08), m_wall, bevel=0.006))
    # Twin rear cargo door locking bars (cam rods)
    for lx in (-0.64, -0.22, 0.22, 0.64):
        c3.append(add_cyl(f"CamRod_{lx}", (lx, 2.98, 1.28), 0.024, 2.34, m_latch, verts=12))
        c3.append(add_box(f"CamLatch_{lx}", (lx, 3.00, 0.65), (0.08, 0.04, 0.18), m_rail, bevel=0.006))
    # Framed placard/stencil plates on both outer walls
    for side_x, rot_z in ((-1.295, -math.pi * 0.5), (1.295, math.pi * 0.5)):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(side_x, 0.0, 1.48), rotation=(math.radians(90), 0, rot_z))
        plate = bpy.context.active_object
        plate.name = f"ContainerPlate_{side_x}"
        plate.scale = (2.60, 0.92, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        plate.data.materials.append(m_plate)
        c3.append(plate)
    join_objects(c3, "CargoContainer_3D", skip_uv_mats={"Container_Plate"})
    export_prop(c3, "CargoContainer_3D.glb")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build_vesper_outfit()
    if "--vesper-only" not in args:
        build_rifle()
        build_urban_props()
    print("All Blender assets built cleanly.")


if __name__ == "__main__":
    main()
