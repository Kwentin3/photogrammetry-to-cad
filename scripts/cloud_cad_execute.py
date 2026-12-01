"""Execute one reviewed CadQuery prediction INSIDE a restricted Linux container.

This source check is deliberately narrow; it is not a security sandbox. The
caller must provide no-network/read-only/non-root Docker isolation and a TTL.
Never run generated source with this helper on the Windows owner account.
"""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import sys


MODELING = set('Workplane Vector Plane Location Assembly box sphere cylinder cone '
               'sketch segment arc assemble push finalize face reset '
               'workplane transformed center move moveTo line lineTo polyline '
               'close rect circle ellipse polygon slot2D hLine vLine hLineTo '
               'vLineTo threePointArc radiusArc tangentArcPoint spline bezier '
               'extrude cutBlind cutThruAll revolve loft sweep shell hole cboreHole '
               'cskHole union cut intersect add mirror mirrorX mirrorY translate '
               'rotate rotateAboutCenter fillet chamfer faces edges vertices '
               'wires solids shells val vals all first last item tag end '
               'pushPoints eachpoint combine clean twistExtrude toPending '
               'sagittaArc polarLine polarLineTo interpPlate'.split())
NODES = (ast.Module, ast.Import, ast.alias, ast.Assign, ast.Expr, ast.Name,
         ast.Load, ast.Store, ast.Call, ast.Attribute, ast.Constant, ast.List,
         ast.Tuple, ast.keyword, ast.UnaryOp, ast.USub, ast.UAdd, ast.BinOp,
         ast.Add, ast.Sub, ast.Mult, ast.Div)


def check_source(source):
    if len(source.encode('utf-8')) > 32768:
        raise ValueError('Prediction exceeds the reviewed source size')
    tree = ast.parse(source)
    assigned = {'cq'}
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            raise ValueError(f'Unreviewed syntax: {type(node).__name__}')
        if isinstance(node, ast.Import):
            if len(node.names) != 1 or node.names[0].name != 'cadquery' or node.names[0].asname != 'cq':
                raise ValueError('Only import cadquery as cq is accepted')
        if isinstance(node, ast.Assign):
            if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
                raise ValueError('Only simple modeling assignments are accepted')
            assigned.add(node.targets[0].id)
        if isinstance(node, ast.Attribute) and node.attr not in MODELING:
            raise ValueError(f'Unreviewed modeling attribute: {node.attr}')
        if isinstance(node, ast.Call) and not isinstance(node.func, ast.Attribute):
            raise ValueError('Direct function calls are not accepted')
        if isinstance(node, ast.Constant):
            value = node.value
            if not isinstance(value, (str, int, float, bool, type(None))):
                raise ValueError('Unsupported constant')
            if isinstance(value, (int, float)) and (not math.isfinite(value) or abs(value) > 1e6):
                raise ValueError('Unbounded coordinate')
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and (node.id not in assigned or node.id.startswith('_')):
            raise ValueError(f'Unreviewed name: {node.id}')
    return tree


def inspect(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    bounds = Bnd_Box()
    # Default CadQuery BoundingBox may use STL's cached triangulation. Compare
    # analytic geometry on both sides of STEP, with no meshing tolerance padding.
    BRepBndLib.AddOptimal_s(shape.wrapped, bounds, False, False)
    return dict(valid=bool(shape.isValid()), faces=len(shape.Faces()),
                edges=len(shape.Edges()), wires=len(shape.Wires()),
                shells=len(shape.Shells()), solids=len(shape.Solids()),
                area=shape.Area(), volume=shape.Volume(),
                bounds=list(bounds.Get()))


def run(args):
    source = args.source.read_text(encoding='utf-8')
    digest = hashlib.sha256(source.encode('utf-8')).hexdigest()
    if digest != args.sha256:
        raise ValueError('Source differs from the reviewed SHA256')
    tree = check_source(source)
    if args.check_only:
        print(json.dumps(dict(source_sha256=digest, source_check='accepted', executed=False)))
        return
    if sys.platform != 'linux':
        raise RuntimeError('Generated CAD execution requires the approved Linux sandbox')
    import cadquery as cq
    parameters = json.loads(args.transform.read_text(encoding='utf-8'))
    args.out.mkdir(parents=True, exist_ok=False)
    namespace = {'__builtins__': {'__import__': __import__}, 'cq': cq}
    exec(compile(tree, '<reviewed-cad-prediction>', 'exec'), namespace)
    if not isinstance(namespace.get('r'), cq.Workplane):
        raise ValueError('Native prediction must expose CadQuery Workplane r')
    shape = namespace['r'].val()
    before = inspect(shape)
    (args.out / 'normalized-inspection.json').write_text(json.dumps(
        dict(source_sha256=digest, cadquery=cq.__version__, shape_wrapper=type(shape).__name__, native=before),
        indent=2), encoding='utf-8')
    if not before['valid'] or not before['faces']:
        # Preserve rejected native geometry for diagnosis, never as accepted STEP.
        diagnostic = dict(accepted=False, label='INVALID native prediction; no repair',
                          source_sha256=digest, native=before, brep_errors=[])
        try:
            from OCP.BRepCheck import BRepCheck_Analyzer
            checker = BRepCheck_Analyzer(shape.wrapped)
            for kind, items in [('face', shape.Faces()), ('wire', shape.Wires()), ('edge', shape.Edges())]:
                for index, item in enumerate(items):
                    statuses = [str(value) for value in checker.Result(item.wrapped).Status()]
                    errors = [value for value in statuses if not value.endswith('BRepCheck_NoError')]
                    if errors:
                        diagnostic['brep_errors'].append(dict(kind=kind, index=index, statuses=errors))
        except Exception as error:
            diagnostic['brep_check_detail_error'] = str(error)
        try:
            scene = shape.scale(parameters['inverse_scene_scale'] / 100.).translate(tuple(parameters['center']))
            cq.exporters.export(scene, str(args.out / 'INVALID-scene.step'))
            cq.exporters.export(scene, str(args.out / 'INVALID-scene.stl'), tolerance=0.001)
            diagnostic['scene'] = inspect(scene)
        except Exception as error:
            diagnostic['diagnostic_export_error'] = str(error)
        (args.out / 'INVALID-diagnostics.json').write_text(json.dumps(diagnostic, indent=2), encoding='utf-8')
        raise ValueError(f'Prediction rejected: native valid={before["valid"]}, faces={before["faces"]}, wrapper={type(shape).__name__}')
    cq.exporters.export(shape, str(args.out / 'normalized.step'))
    # Author demo uses CAD units /100 -> input normalization [-1,1].
    scene = shape.scale(parameters['inverse_scene_scale'] / 100.).translate(tuple(parameters['center']))
    cq.exporters.export(scene, str(args.out / 'scene.step'))
    cq.exporters.export(scene, str(args.out / 'scene.stl'), tolerance=0.001)
    restored = cq.importers.importStep(str(args.out / 'scene.step')).val()
    native, readback = inspect(scene), inspect(restored)
    report = dict(source_sha256=digest, cadquery=cq.__version__,
                  normalized=before, scene=native, step_readback=readback,
                  transform=parameters,
                  claim='Native execution/roundtrip only; observation agreement must be assessed separately')
    (args.out / 'inspection.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    for key in ('valid', 'faces', 'edges', 'solids'):
        if native[key] != readback[key]:
            raise ValueError(f'STEP changed {key}')
    if any(not math.isclose(x, y, abs_tol=1e-6, rel_tol=1e-7)
           for x, y in zip(native['bounds'], readback['bounds'])):
        raise ValueError(f'STEP changed scene bounds: {native["bounds"]} -> {readback["bounds"]}')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--transform', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--check-only', action='store_true')
    run(parser.parse_args())
