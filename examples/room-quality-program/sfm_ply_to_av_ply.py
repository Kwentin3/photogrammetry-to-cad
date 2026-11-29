"""Exact frame adapter for the approved Refine PLY, using native Open3D APIs."""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "2"
os.environ["OPENBLAS_NUM_THREADS"] = "2"
import numpy as np
import open3d as o3d

SOURCE_SHA = "0fb5b22e8051a68d9960b80568262f62478b21581c0ce56cdec5e0e3b1ca7c73"
COUNTS = (1190575, 2370066)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    source, output, report = (p.resolve() for p in (args.source, args.output, args.report))
    require(len({source, output, report}) == 3, "Paths must be distinct")
    require(not output.exists() and not report.exists(), "Output/report must be fresh")
    require(output.suffix.lower() == ".ply", "Binary PLY output required")
    require(output.parent.is_dir() and report.parent.is_dir(), "Create task-owned parent directories first")
    require(o3d.__version__ == "0.20.0", "Open3D 0.20.0 required")
    before = sha(source)
    require(before == SOURCE_SHA, "Unapproved Refine source SHA")
    # PLY native reader, no Assimp/OBJ import and no postprocessing operations.
    mesh = o3d.io.read_triangle_mesh(str(source), enable_post_processing=False)
    vertices = np.asarray(mesh.vertices).copy()
    faces = np.asarray(mesh.triangles).copy()
    require((len(vertices), len(faces)) == COUNTS, "Source vertex/face count mismatch")
    require(np.isfinite(vertices).all(), "Nonfinite source coordinates")
    normals = np.asarray(mesh.vertex_normals).copy() if mesh.has_vertex_normals() else None
    colors = np.asarray(mesh.vertex_colors).copy() if mesh.has_vertex_colors() else None
    require(not mesh.has_triangle_uvs(), "PLY adapter does not preserve triangle UVs")
    require(not mesh.has_triangle_normals(), "PLY adapter does not serialize triangle normals")
    if normals is not None:
        require(np.isfinite(normals).all(), "Nonfinite source normals")
    transform = np.diag([1.0, -1.0, -1.0, 1.0])
    expected = vertices * np.array([1.0, -1.0, -1.0])
    mesh.transform(transform)
    require(np.array_equal(np.asarray(mesh.vertices), expected), "Native transform coordinate mismatch")
    require(np.array_equal(np.asarray(mesh.triangles), faces), "Native transform changed faces")
    require(o3d.io.write_triangle_mesh(str(output), mesh, write_ascii=False, compressed=False,
                                     write_vertex_normals=True, write_vertex_colors=True,
                                     write_triangle_uvs=False), "Native PLY writer failed")
    decoded = o3d.io.read_triangle_mesh(str(output), enable_post_processing=False)
    actual = np.asarray(decoded.vertices)
    actual_faces = np.asarray(decoded.triangles)
    require(actual.shape == expected.shape, "Readback vertex count mismatch")
    require(actual_faces.shape == faces.shape, "Readback face count mismatch")
    max_error = float(np.max(np.abs(actual - expected)))
    require(np.array_equal(actual, expected), "Readback XYZ are not exactly D * source")
    require(np.array_equal(actual_faces, faces), "Readback changed face indices/order")
    require(decoded.has_vertex_normals() == (normals is not None), "Normal presence changed")
    if normals is not None:
        require(np.array_equal(np.asarray(decoded.vertex_normals),
                               normals * np.array([1.0, -1.0, -1.0])), "Readback normal mismatch")
    require(decoded.has_vertex_colors() == (colors is not None), "Color presence changed")
    if colors is not None:
        require(np.array_equal(np.asarray(decoded.vertex_colors), colors), "Readback color mismatch")
    after = sha(source)
    require(after == before, "Source changed")
    result = dict(status="PASS_EXACT_FRAME_AND_TOPOLOGY_READBACK", source=str(source),
                  output=str(output), source_sha256_before=before, source_sha256_after=after,
                  output_sha256=sha(output), script_sha256=sha(Path(__file__)),
                  open3d=o3d.__version__, transform_D4x4=transform.tolist(),
                  source_vertices=len(vertices), output_vertices=len(actual),
                  source_faces=len(faces), output_faces=len(actual_faces),
                  max_coordinate_error=max_error, xyz_exact=True,
                  face_indices_and_order_exact=True,
                  vertex_normals_present=normals is not None,
                  vertex_normals_transformed_and_exact=normals is not None,
                  vertex_colors_present=colors is not None,
                  vertex_colors_exact=colors is not None,
                  attributes_limit="Open3D legacy PLY standard XYZ, vertex normals/colors, triangle indices only; arbitrary PLY properties, textures, material metadata are not preserved or audited",
                  native_av_consumer_executed=False, cameras_changed=False)
    with report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
