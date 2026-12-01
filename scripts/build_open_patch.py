"""Explicit scene vertices -> open native CAD surfaces/curves -> verified STEP.

Run: python build_open_patch.py parameters.json output_directory
The copied model.py and parameters.json are the editable model. Coordinates are
scene units; nominal millimetres in STEP do not establish a physical scale.
"""

import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import shutil

import OCP
from build123d import Compound, Edge, Face, Shell, Unit, Wire, export_step, import_step


IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def polygon_area(points):
    """Area vector of a planar polygon; no coordinate projection or repair."""
    cross_sum = [sum(a[(i + 1) % 3] * b[(i + 2) % 3]
                     - a[(i + 2) % 3] * b[(i + 1) % 3]
                     for a, b in zip(points, points[1:] + points[:1])) for i in range(3)]
    return math.sqrt(sum(v * v for v in cross_sum)) / 2


def validate(parameters):
    if parameters.get("format") != "open-patch-v1":
        raise ValueError("Expected open-patch-v1")
    if parameters.get("scale") != {"status": "unknown", "nominal_mm_per_scene_unit": 1}:
        raise ValueError("This pilot requires explicit unknown scale and nominal coefficient 1")
    if parameters.get("scene_transform") != IDENTITY:
        raise ValueError("This pilot preserves the identity scene transform")
    vertices = parameters["vertices"]
    if not vertices:
        raise ValueError("No vertices")
    for name, point in vertices.items():
        if not isinstance(name, str) or not name or len(point) != 3 or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in point):
            raise ValueError(f"Invalid finite 3-D vertex: {name}")
    faces, curves = parameters.get("faces", []), parameters.get("edges", [])
    if not faces and not curves:
        raise ValueError("No faces or partial curves")
    names = [element["id"] for element in faces + curves]
    if len(names) != len(set(names)):
        raise ValueError("Element ids must be unique")

    def points_for(ids, minimum):
        if len(ids) < minimum or len(set(ids)) != len(ids):
            raise ValueError("Use distinct vertex ids; do not repeat the closing vertex")
        points = [tuple(vertices[name]) for name in ids]
        if any(math.dist(a, b) <= 1e-9 for a, b in zip(points, points[1:])):
            raise ValueError("Degenerate edge")
        return points

    for face in faces:
        outer = points_for(face["outer"], 3)
        holes = [points_for(ids, 3) for ids in face.get("holes", [])]
        # A normal taken from the largest triangle avoids assuming axis alignment.
        a = outer[0]
        crosses = []
        for b, c in zip(outer[1:], outer[2:]):
            u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            crosses.append([u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]])
        normal = max(crosses, key=lambda n: sum(v*v for v in n))
        norm = math.sqrt(sum(v*v for v in normal))
        if norm <= 1e-12:
            raise ValueError(f"Degenerate face {face['id']}")
        deviation = max(abs(sum((p[i] - a[i]) * normal[i] for i in range(3))) / norm
                        for loop in [outer] + holes for p in loop)
        if deviation > 1e-7:
            raise ValueError(f"Non-planar face {face['id']}: {deviation} scene units")
    for curve in curves:
        points_for(curve["vertices"], 2)
    return vertices, faces, curves


def make_shape(parameters):
    vertices, specifications, curves = validate(parameters)
    faces = []
    for spec in specifications:
        wire = lambda ids: Wire.make_polygon([tuple(vertices[name]) for name in ids])
        try:
            face = Face(wire(spec["outer"]), [wire(ids) for ids in spec.get("holes", [])])
        except Exception as exc:
            raise ValueError(f"Native face construction failed: {spec['id']}: {exc}") from exc
        expected_area = polygon_area([vertices[name] for name in spec["outer"]]) - sum(
            polygon_area([vertices[name] for name in ids]) for ids in spec.get("holes", []))
        if not face.is_valid or expected_area <= 0 or not math.isclose(
                face.area, expected_area, rel_tol=1e-8, abs_tol=1e-8):
            raise ValueError(f"Invalid native face or holes: {spec['id']}")
        faces.append(face)
    parts = []
    if faces:
        # Native Shell sewing joins coincident supplied edges. It adds no faces.
        try:
            parts.append(Shell(faces))
        except TypeError:
            # Disconnected valid faces sew to a Compound, which cannot be cast
            # to Shell. Keep native connected groups via build123d's public API.
            groups = Face.sew_faces(faces)
            if len(groups) < 2:
                raise
            parts.extend(Shell(group) for group in groups)
    for spec in curves:
        points = [tuple(vertices[name]) for name in spec["vertices"]]
        parts.append(Edge.make_line(*points) if len(points) == 2
                     else Wire.make_polygon(points, close=False))
    shape = parts[0] if len(parts) == 1 else Compound(parts)
    if not shape.is_valid or shape.solids():
        raise ValueError("Expected valid open surfaces/curves with zero solids")
    if len(shape.faces()) != len(faces):
        raise ValueError("Native sewing changed the supplied face count")
    return shape


def inspect_shape(shape):
    faces = shape.faces()
    shared = sum(sum(any(edge.is_same(other) for other in face.edges()) for face in faces) > 1
                 for edge in shape.edges())
    bounds = shape.bounding_box()
    return {"valid": bool(shape.is_valid), "faces": len(faces), "edges": len(shape.edges()),
            "wires": len(shape.wires()), "shells": len(shape.shells()), "solids": len(shape.solids()),
            "holes": sum(len(face.inner_wires()) for face in faces), "shared_edges": shared,
            "area_nominal_mm2": sum(face.area for face in faces),
            "bounds_min_nominal_mm": list(bounds.min), "bounds_max_nominal_mm": list(bounds.max),
            "extents_nominal_mm": list(bounds.size)}


def build(parameters_path, output_dir):
    parameters_path, output_dir = Path(parameters_path), Path(output_dir)
    raw = parameters_path.read_bytes()
    parameters = json.loads(raw)
    shape = make_shape(parameters)
    before = inspect_shape(shape)
    # A repeated undirected vertex-id pair is the explicit adjacency contract.
    occurrences = {}
    for face in parameters.get("faces", []):
        for ids in [face["outer"]] + face.get("holes", []):
            for a, b in zip(ids, ids[1:] + ids[:1]):
                key = tuple(sorted((a, b)))
                occurrences[key] = occurrences.get(key, 0) + 1
    declared_shared = sum(count > 1 for count in occurrences.values())
    if before["shared_edges"] != declared_shared:
        raise ValueError("Native adjacency differs from explicit shared vertex-id edges")
    output_dir.mkdir(parents=True, exist_ok=True)
    step_path = output_dir / "model.step"
    if not export_step(shape, step_path, unit=Unit.MM):
        raise ValueError("STEP export failed")
    after = inspect_shape(import_step(step_path))
    for key in ("valid", "faces", "edges", "solids", "holes", "shared_edges"):
        if after[key] != before[key]:
            raise ValueError(f"STEP round-trip changed {key}: {before[key]} -> {after[key]}")
    for key in ("bounds_min_nominal_mm", "bounds_max_nominal_mm"):
        if any(not math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6)
               for a, b in zip(before[key], after[key])):
            raise ValueError(f"STEP changed {key}")
    if not math.isclose(before["area_nominal_mm2"], after["area_nominal_mm2"], rel_tol=1e-8, abs_tol=1e-8):
        raise ValueError("STEP changed surface area")
    model_path = output_dir / "model.py"
    if Path(__file__).resolve() != model_path.resolve():
        shutil.copyfile(__file__, model_path)
    (output_dir / "parameters.json").write_bytes(raw)
    report = {"format": "open-patch-v1", "parameters_sha256": hashlib.sha256(raw).hexdigest(),
              "step_sha256": hashlib.sha256(step_path.read_bytes()).hexdigest(),
              "build123d": importlib.metadata.version("build123d"), "OCP": OCP.__version__,
              "scale": parameters["scale"], "scene_transform": parameters["scene_transform"],
              "before": before, "step_readback": after,
              "claim": "Open CAD representation only; physical scale, hidden boundaries and thickness unresolved"}
    (output_dir / "inspection.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parameters", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.parameters, args.output_dir)))


if __name__ == "__main__":
    main()
