"""Headless preview of actual STEP faces/edges; no geometry repair or inference.

python scripts/preview_open_patch.py model.step preview.png --reference-parameters parameters.json
The optional rigid display frame affects the picture only, never the STEP.
"""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
from build123d import import_step


def preview(step_path, output, reference_parameters=None, title="Open CAD"):
    shape = import_step(step_path)
    if not shape.is_valid:
        raise ValueError("Invalid STEP")
    origin, frame = np.zeros(3), np.eye(3)
    if reference_parameters:
        vertices = json.loads(Path(reference_parameters).read_text(encoding="utf-8"))["vertices"]
        origin = np.asarray(vertices["w0"], dtype=float)
        right = np.asarray(vertices["w1"]) - origin
        right /= np.linalg.norm(right)
        up = origin - np.asarray(vertices["w3"])
        up -= right * np.dot(up, right)
        up /= np.linalg.norm(up)
        frame = np.asarray([right, np.cross(up, right), up])
    transform = lambda points: (np.asarray(points) - origin) @ frame.T
    fig = plt.figure(figsize=(9, 7))
    ax = fig.add_subplot(111, projection="3d")
    faces = shape.faces()
    triangles_count = 0
    for i, face in enumerate(faces):
        vertices, triangles = face.tessellate(0.001)
        points = transform([list(v) for v in vertices])
        triangles_count += len(triangles)
        ax.add_collection3d(Poly3DCollection([points[list(t)] for t in triangles],
                           facecolors=["#9bd5df", "#cbb8eb"][i % 2], edgecolors="none",
                           antialiased=False, alpha=0.8))
    hole_edges = [edge for face in faces for wire in face.inner_wires() for edge in wire.edges()]
    for edge in shape.edges():
        points = transform([list(edge.position_at(t)) for t in np.linspace(0, 1, 12)])
        shared = sum(any(edge.is_same(other) for other in face.edges()) for face in faces) > 1
        hole = any(edge.is_same(other) for other in hole_edges)
        color = "#13823c" if shared else "#d67b00" if hole else "#344759" if faces else "#1972c6"
        ax.plot(*points.T, color=color, lw=3.5 if shared else 2.3 if hole else 1.7)
        if not faces:
            ax.scatter(*points[[0, -1]].T, color=color, s=22)
    all_points = transform([list(v.center()) for v in shape.vertices()])
    low, high = all_points.min(axis=0), all_points.max(axis=0)
    spans = np.maximum(high-low, 0.08*max(high-low))
    for setter, a, b, span in zip([ax.set_xlim, ax.set_ylim, ax.set_zlim], low, high, spans):
        setter((a+b)/2-span*.56, (a+b)/2+span*.56)
    ax.set_box_aspect(spans)
    ax.view_init(elev=12, azim=-65)
    # No crowded depth ticks on an almost planar object. The exact display frame
    # is retained in the sidecar; this picture makes no dimensional claim.
    ax.set_axis_off()
    ax.set_title(title + "\nNative STEP geometry; scale unknown", fontsize=12)
    legend = ([Line2D([0], [0], color="#13823c", lw=3, label="shared edge"),
               Line2D([0], [0], color="#d67b00", lw=2, label="hole contour (not confirmed structural opening)")]
              if faces else [Line2D([0], [0], color="#1972c6", marker="o", label="finite native B segments; endpoints retained")])
    ax.legend(handles=legend, loc="lower center", bbox_to_anchor=(.5, .01), fontsize=8)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)
    report = {"step_sha256": hashlib.sha256(Path(step_path).read_bytes()).hexdigest(),
              "faces": len(faces), "edges": len(shape.edges()), "native_tessellation_triangles": triangles_count,
              "display_origin": origin.tolist(), "display_rotation_rows": frame.tolist(),
              "claim": "Rigid display frame only; no STEP coordinate change; no metric accuracy claim"}
    output.with_suffix(".preview.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference-parameters", type=Path)
    parser.add_argument("--title", default="Open CAD")
    args = parser.parse_args()
    print(json.dumps(preview(args.step, args.output, args.reference_parameters, args.title)))
