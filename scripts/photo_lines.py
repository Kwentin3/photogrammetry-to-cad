"""Bounded manual-semantic LSD -> native LIMAP line triangulation pilot.

Input camera poses are read by pycolmap; native undistortion keeps each K with
its image. Annotations select detections, never supply segment endpoints.
Only the training entries of selection.json are opened.
"""
import argparse
import copy
import itertools
import json
import time
import shutil
import hashlib
import math
from pathlib import Path

import cv2
import limap
import limap.estimators.triangulation as triangulation
import numpy as np
import pycolmap
import pytlsd


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def segment_dist(points, segment):
    a, b = np.asarray(segment)
    t = ((points-a) @ (b-a))/np.sum((b-a)**2)
    foot = a+np.clip(t, 0, 1)[:, None]*(b-a)
    return np.linalg.norm(points-foot, axis=1)


def cross2(a, b):
    return a[..., 0]*b[..., 1]-a[..., 1]*b[..., 0]


def project(points, image, cam):
    local = image.cam_from_world() * points
    return cam.img_from_cam(local), local[:, 2]


def targets(row):
    if 'target_segments' in row:
        return {label:np.asarray(segment,dtype=float)*4 for label,segment in row['target_segments'].items()}
    c = np.asarray(row['window_corners'], dtype=float)*4
    return dict(window_top=c[[0, 1]], window_right=c[[1, 2]],
                window_bottom=c[[2, 3]], window_left=c[[3, 0]],
                wall_corner=np.asarray(row['corner_segment'], dtype=float)*4)


def select_segments(detections, target, corridor=12, angle_deg=12, pixel_scale=1):
    direction = target[1]-target[0]
    length = np.linalg.norm(direction)
    direction /= length
    candidates = []
    for index, seg in enumerate(detections):
        seg = seg[:4].reshape(2, 2).astype(float)
        delta = seg[1]-seg[0]
        size = np.linalg.norm(delta)
        if size < 15*pixel_scale:
            continue
        angle = np.degrees(np.arccos(np.clip(abs(delta @ direction)/size, 0, 1)))
        across = np.abs(cross2(direction, seg-target[0]))
        along = (seg-target[0]) @ direction
        overlap = max(0, min(along.max(), length)-max(along.min(), 0))
        if angle > angle_deg or across.max() > corridor*pixel_scale or overlap < 15*pixel_scale:
            continue
        score = float(across.mean()+angle*0.2*pixel_scale-0.02*overlap)
        if delta @ direction < 0:
            seg = seg[::-1]
        candidates.append(dict(index=index, segment=seg.tolist(), score=score,
                               angle_deg=float(angle), offset_px=float(across.mean()),
                               annotation_overlap_fraction=float(overlap/length),
                               length_px=float(size)))
    return sorted(candidates, key=lambda c: c['score'])


def select_verified_pair(pairs):
    """One eligibility owner for fresh runs and frozen-result revalidation."""
    for pair in pairs:
        diagnostics=list(pair['training'].values())
        third=[d for d in diagnostics if d['role']=='third_training']
        for d in diagnostics:
            metrics=['infinite_median_px','infinite_p95_px','finite_median_px','finite_p95_px']
            valid=bool(d['positive_depth']) and all(d.get(k) is not None and math.isfinite(d[k]) for k in metrics)
            d['projection_valid']=valid
            for k in metrics:
                if d.get(k) is None or not math.isfinite(d[k]):
                    d[k]=None
        eligible=bool(third) and all(d['projection_valid'] for d in diagnostics)
        pair['eligible']=eligible
        pair['third_view_score']=max(d['infinite_p95_px'] for d in third) if eligible else None
        pair['rejection_reason']=None if eligible else 'Missing detector third-view reference or invalid/negative-depth projection'
    pairs.sort(key=lambda p:p['third_view_score'] if p['eligible'] else float('inf'))
    eligible=[p for p in pairs if p['eligible']]
    return dict(candidates=pairs,selected=eligible[0] if eligible else None)


def revalidate_result(args):
    source=Path(args.revalidate_result)
    result=json.loads(source.read_text(encoding='utf-8'))
    old={label:value.get('selected',{}).get('pair') if value.get('selected') else None
         for label,value in result['targets'].items()}
    result['targets']={label:select_verified_pair(value['candidates']) for label,value in result['targets'].items()}
    result['eligibility_revalidation']=dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        rule='Require actual detector third-training reference and finite positive-depth projections; no model inference or geometric coordinates changed',
        previous_selected_pairs=old)
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    write_json(out/'photo-lines-result.json',result)
    print(json.dumps({label:value['selected']['pair'] if value['selected'] else None for label,value in result['targets'].items()},indent=2))


def corner_diagnostics(views, sensitivity_samples=200):
    """Direct annotation control; no detector, endpoint correspondence or A."""
    rng = np.random.default_rng(52)
    pairs = []
    for (name1, v1), (name2, v2) in itertools.combinations(views.items(), 2):
        seg1, seg2 = [np.array(v['detections']['wall_corner']['annotation_undistorted']) for v in [v1,v2]]
        line = triangulation.triangulate_line(limap.geometry.Line2d(seg1), v1['image'],
                                             limap.geometry.Line2d(seg2), v2['image'])
        normals = [np.asarray(triangulation.get_normal_direction(limap.geometry.Line2d(s), v['image']))
                   for s,v in [(seg1,v1),(seg2,v2)]]
        c = np.clip(abs(normals[0]@normals[1]), 0, 1)
        record = dict(pair=[name1,name2], plane_angle_deg=float(np.degrees(np.arccos(c))),
                      plane_normals_condition=float(np.sqrt((1+c)/max(1-c,1e-16))))
        if line is None:
            record['failure']='native cheirality rejection'
            pairs.append(record)
            continue
        xyz=np.array([line.start,line.end]); direction=xyz[1]-xyz[0]; direction/=np.linalg.norm(direction)
        reference=xyz.mean(axis=0)
        samples=xyz[0]+np.linspace(0,1,101)[:,None]*(xyz[1]-xyz[0])
        record.update(endpoints=xyz.tolist(), length_scene_units=float(np.linalg.norm(xyz[1]-xyz[0])))
        diagnostics={}
        for name,v in views.items():
            projected,depth=project(samples,v['image'],v['original_camera'])
            target=v['annotation_original']['wall_corner']; delta=target[1]-target[0]
            infinite=abs(cross2(delta,projected-target[0]))/np.linalg.norm(delta)
            finite=segment_dist(projected,target)
            diagnostics[name]=dict(infinite_median_original_px=float(np.median(infinite)),
                infinite_p95_original_px=float(np.percentile(infinite,95)),
                finite_p95_original_px=float(np.percentile(finite,95)),
                role='pair' if name in [name1,name2] else 'third_training',positive_depth=bool(np.all(depth>0)))
        shifts=[]; angles=[]; rejected=0
        for _ in range(sensitivity_samples):
            perturbed=[]
            for v in [v1,v2]:
                pixels=v['annotation_original']['wall_corner']+rng.uniform(-12,12,(2,2))
                rays=v['original_camera'].cam_from_img(pixels)
                perturbed.append(v['camera'].img_from_cam(np.c_[rays,np.ones(2)]))
            trial=triangulation.triangulate_line(limap.geometry.Line2d(perturbed[0]),v1['image'],
                                                limap.geometry.Line2d(perturbed[1]),v2['image'])
            if trial is None:
                rejected+=1; continue
            ends=np.array([trial.start,trial.end]); d=ends[1]-ends[0]; d/=np.linalg.norm(d)
            if not np.isfinite(ends).all():
                rejected+=1; continue
            shifts.append(float(np.linalg.norm(np.cross(d,reference-ends[0]))))
            angles.append(float(np.degrees(np.arccos(np.clip(abs(d@direction),0,1)))))
        record.update(training=diagnostics,sensitivity=dict(seed=52,samples=sensitivity_samples,
            endpoint_pixel_uncertainty='independent uniform +/-12 original px per coordinate',rejected=rejected,
            line_shift_median_scene_units=float(np.median(shifts)),line_shift_p95_scene_units=float(np.percentile(shifts,95)),
            direction_change_p95_deg=float(np.percentile(angles,95))))
        pairs.append(record)
    return dict(method='native LIMAP triangulate_line of annotation supporting lines; finite endpoints are first-view support only',pairs=pairs)


def mapping(args):
    """Native model slicing and native LIMAP mapping; no semantic annotations."""
    if args.deeplsd_checkpoint!='md':
        raise ValueError('Official WF checkpoint override is detector-control only; native automatic wrapper retains MD')
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    names=json.loads(Path(args.view_list).read_text(encoding='utf-8'))
    source=pycolmap.Reconstruction(args.model)
    subset=pycolmap.Reconstruction()
    selected={i.image_id:i for i in source.images.values() if i.name in names}
    if len(selected)!=len(names):
        raise ValueError('Mapping names are missing or duplicated')
    input_dir=out/'input'
    image_dir=input_dir/'images'; model_dir=input_dir/'sparse'
    image_dir.mkdir(parents=True,exist_ok=True); model_dir.mkdir(parents=True,exist_ok=True)
    for camera_id in {i.camera_id for i in selected.values()}:
        subset.add_camera_with_trivial_rig(copy.deepcopy(source.cameras[camera_id]))
    for image_id,image in selected.items():
        new=pycolmap.Image(name=image.name,keypoints=np.array([p.xy for p in image.points2D]),
                          camera_id=image.camera_id,image_id=image_id)
        subset.add_image_with_trivial_frame(new,copy.deepcopy(image.cam_from_world()))
        shutil.copyfile(Path(args.images)/image.name,image_dir/image.name)
    for point in source.points3D.values():
        track=[pycolmap.TrackElement(t.image_id,t.point2D_idx) for t in point.track.elements if t.image_id in selected]
        if len(track)>=2:
            subset.add_point3D(point.xyz,pycolmap.Track(track),point.color)
    subset.write_text(model_dir)
    checked=pycolmap.Reconstruction(model_dir)
    error=max(float(np.max(abs(checked.images[i].cam_from_world().matrix()-source.images[i].cam_from_world().matrix()))) for i in selected)
    receipt=dict(images=names,cameras=checked.num_cameras(),sparse_points=checked.num_points3D(),
                 max_pose_matrix_difference=error,semantic_annotations_used=False)
    if error>1e-12:
        raise ValueError('Model slice changed camera poses')
    write_json(out/'mapping-input-receipt.json',receipt)
    if args.prepare_only:
        print(json.dumps(receipt,indent=2)); return
    import limap.runners
    from limap.image.line.register_detector import get_uncertainty2d
    options=limap.runners.AutomaticStructureTriangulationOptions()
    options.max_image_dim=args.max_dim
    options.use_groups=False
    options.run_bundle_adjustment=False
    options.use_exhaustive_line_matching=args.mapping=='exhaustive'
    options.cleanup_frontend_workspace=False
    if args.weights:
        options.weight_path=Path(args.weights)
    options.metainfo.point_triangulation.point_detection.method='sift'
    options.metainfo.point_triangulation.point_matcher.method='NN-ratio'
    description=options.image_description
    description.point_detection.method='sift'
    description.line_detection.detector_method=args.detector
    description.line_detection.extractor_method=None if options.use_exhaustive_line_matching else 'wireframe'
    options.image_description=description
    association=options.image_association
    association.point_matcher.method='NN-ratio'
    association.line_matcher.method='gluestick'
    options.image_association=association
    # v2.0.0 property expects .method, while LineDetectionOptions calls it
    # .detector_method. Explicit official uncertainty avoids that unused lookup.
    options.line_triangulation.var2d=get_uncertainty2d(args.detector)
    options.point_triangulation=pycolmap.IncrementalPipelineOptions()
    options.point_triangulation.num_threads=2
    options.point_triangulation.fix_existing_frames=True
    options.point_triangulation.ba_refine_focal_length=False
    options.point_triangulation.ba_refine_principal_point=False
    options.point_triangulation.ba_refine_extra_params=False
    options.point_triangulation.ba_refine_sensor_from_rig=False
    config=dict(detector=args.detector,matcher=args.mapping,max_image_dim=args.max_dim,
                use_groups=False,run_bundle_adjustment=False,point_detector='sift',point_matcher='NN-ratio',
                line_uncertainty2d=options.line_triangulation.var2d,input=receipt)
    write_json(out/'mapping-run-config.json',config)
    final=limap.runners.automatic_structure_triangulation(options,image_dir,model_dir,out/'mapping')
    from limap.scene import HolisticReconstruction
    result=HolisticReconstruction(str(final))
    tracks=[]
    for line_id,line in result.structure_recon.lines3D.items():
        track=[dict(image_id=e.image_id,line_index=e.point2D_idx) for e in line.track.elements]
        tracks.append(dict(line_id=line_id,endpoints=np.array([line.start,line.end]).tolist(),
                           length_scene_units=float(np.linalg.norm(line.end-line.start)),
                           supporting_images=len({e['image_id'] for e in track}),track=track))
    pose_error=max(float(np.max(abs(result.point_recon.images[i].cam_from_world().matrix()-source.images[i].cam_from_world().matrix()))) for i in selected)
    write_json(out/'mapping-lines.json',dict(semantic_annotations_used=False,lines=tracks,
        line_count=len(tracks),max_pose_matrix_difference=pose_error,
        image_names={i:source.images[i].name for i in selected},
        note='All native 3D tracks exported; target association and false-track audit occur only after inference.'))
    if pose_error>1e-8:
        raise ValueError('Native mapping changed fixed poses; retain outputs for diagnosis')
    print('FINAL_MODEL',str(final))


def associate_mapping(args):
    """Post-inference benchmark naming; these annotations never reach mapping."""
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    raw=json.loads(Path(args.associate_lines).read_text(encoding='utf-8'))
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    recon=pycolmap.Reconstruction(args.model)
    views=[]
    for row in selection['training']:
        image=next(i for i in recon.images.values() if i.name==row['image'])
        views.append((image,targets(row)))
    result={}
    for label in selection['target_edges']:
        candidates=[]
        for native in raw['lines']:
            xyz=np.array(native['endpoints'])
            sampled=np.linspace(xyz[0],xyz[1],101)
            diagnostics={}; scores=[]; passes=[]
            for image,annotations in views:
                pixels,depth=project(sampled,image,image.camera)
                target=annotations[label]; delta=target[1]-target[0]; length=np.linalg.norm(delta)
                if not np.isfinite(pixels).all() or np.any(depth<=0):
                    diagnostics[image.name]=dict(gate=False,positive_depth=False)
                    passes.append(False);continue
                offset=np.abs(cross2(delta,pixels-target[0]))/length
                projected_delta=pixels[-1]-pixels[0]
                denominator=np.linalg.norm(projected_delta)*length
                angle=float(np.degrees(np.arccos(np.clip(abs(projected_delta@delta)/max(denominator,1e-15),0,1))))
                along=(pixels-target[0])@delta/length
                overlap=float(max(0,min(along.max(),length)-max(along.min(),0)))
                gate=bool(offset.max()<=48 and angle<=12 and overlap>=60)
                score=float(offset.mean()/4+angle*.2-.02*overlap/4)
                diagnostics[image.name]=dict(gate=gate,positive_depth=True,angle_deg=angle,
                    offset_mean_original_px=float(offset.mean()),offset_p95_original_px=float(np.percentile(offset,95)),
                    overlap_original_px=overlap,annotation_overlap_fraction=overlap/length,score=score)
                passes.append(gate);scores.append(score)
            if any(passes):
                candidates.append(dict(line_id=native['line_id'],endpoints=native['endpoints'],
                    supporting_images=native['supporting_images'],length_scene_units=native['length_scene_units'],
                    gate_all_training=all(passes),score=float(np.mean(scores)),training=diagnostics))
        candidates.sort(key=lambda c:c['score'])
        accepted=[c for c in candidates if c['gate_all_training']]
        result[label]=dict(candidates=candidates,selected=accepted[0] if accepted else None)
    if args.images:
        for image,annotations in views:
            canvas=cv2.imread(str(Path(args.images)/image.name))
            canvas=cv2.resize(canvas,(1040,780))
            for label,data in result.items():
                target=annotations[label]/4
                cv2.line(canvas,*[tuple(np.round(p).astype(int)) for p in target],(0,255,255),2)
                for candidate in data['candidates']:
                    xyz=np.array(candidate['endpoints'])
                    pixels,depth=project(np.linspace(xyz[0],xyz[1],101),image,image.camera)
                    if not np.isfinite(pixels).all() or np.any(depth<=0):
                        continue
                    chosen=data['selected'] is not None and candidate['line_id']==data['selected']['line_id']
                    color=(0,0,255) if chosen else (255,100,0)
                    points=np.clip(pixels/4,-100000,100000).round().astype(np.int32)
                    cv2.polylines(canvas,[points],False,color,3 if chosen else 1)
                    cv2.putText(canvas,str(candidate['line_id']),tuple(points[len(points)//2]),
                                cv2.FONT_HERSHEY_SIMPLEX,.4,color,1)
            cv2.putText(canvas,'selected red; near alternatives blue; frozen target yellow',(10,22),
                        cv2.FONT_HERSHEY_SIMPLEX,.45,(255,255,255),1)
            cv2.imwrite(str(out/(image.name+'.mapping.png')),canvas)
    write_json(out/'photo-lines-result.json',dict(method='Post-inference association of unchanged native 3D mapping tracks',
        targets=result,native_line_count=raw['line_count'],
        rule='All3training: max perpendicular offset<=48 originalpx; acute angle<=12deg; finite overlap>=60originalpx. Rank mean(offset/4 + .2*angle - .02*overlap/4). Alternatives with any training gate retained.',
        manual_input='Inherited target annotations used only for post-inference benchmark naming. No target input to native mapping; no new clicks or pair correspondences.',
        limitations=['All background tracks remain in raw mapping-lines.json, not automatically classified as false.',
                     'Near alternatives are candidates/duplicates to inspect, not automatically labelled false.',
                     'No segment extensions, topology assignment or CAD modifications.']))
    print(json.dumps({label:dict(line_id=d['selected']['line_id'] if d['selected'] else None,
                                alternatives=len(d['candidates'])) for label,d in result.items()},indent=2))


def run(args):
    started=time.monotonic()
    cv2.setNumThreads(1)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    selection = json.loads(Path(args.selection).read_text(encoding='utf-8'))
    recon = pycolmap.Reconstruction(args.model)
    original_cameras = {i: copy.deepcopy(c) for i, c in recon.cameras.items()}
    detector=None
    checkpoint_identity=None
    if args.detector == 'deeplsd':
        from limap.image.line.register_detector import get_detector, DetectorOptions
        from limap.util.model_weights import download_weights,resolve_weight_path
        import torch
        options=DetectorOptions()
        options.base_options.weight_path=Path(args.weights) if args.weights else None
        detector=get_detector('deeplsd',options)
        checkpoint_name='deeplsd_'+args.deeplsd_checkpoint+'.tar'
        checkpoint_url='https://cvg-data.inf.ethz.ch/DeepLSD/'+checkpoint_name
        checkpoint_path=resolve_weight_path(options.base_options.weight_path,'line2d','DeepLSD',checkpoint_name)
        if args.deeplsd_checkpoint!='md':
            # Native v2.0 wrapper hardcodes MD. Explicit official state_dict
            # replacement keeps its same model, device, detect and postprocess.
            download_weights(checkpoint_url,checkpoint_path)
            checkpoint=torch.load(checkpoint_path,map_location='cpu',weights_only=False)
            detector.net.load_state_dict(checkpoint['model'],strict=True)
            del checkpoint
        with Path(checkpoint_path).open('rb') as handle:
            checkpoint_hash=hashlib.file_digest(handle,'sha256').hexdigest()
        checkpoint_identity=dict(name=checkpoint_name,url=checkpoint_url,sha256=checkpoint_hash,
                                 config='Unchanged native LIMAP DeepLSDDetector config; only official state_dict varies')
    views = {}
    for row in selection['training']:
        image = next(i for i in recon.images.values() if i.name == row['image'])
        original = original_cameras[image.camera_id]
        bitmap = pycolmap.Bitmap.read(str(Path(args.images)/image.name), True)
        if bitmap is None:
            raise RuntimeError(f'Cannot read training image {image.name}')
        options = pycolmap.UndistortCameraOptions()
        undistorted_bitmap, undistorted_camera = pycolmap.undistort_image(options, bitmap, original)
        rgb = undistorted_bitmap.to_array()
        scale = min(1.0, args.max_dim/max(rgb.shape[:2]))
        rgb = cv2.resize(rgb, (round(rgb.shape[1]*scale), round(rgb.shape[0]*scale)))
        undistorted_camera.rescale(rgb.shape[1], rgb.shape[0])
        # All training share one input camera; setting it only after undistortion
        # preserves the original calibration in original_cameras.
        camera = recon.cameras[image.camera_id]
        camera.model = undistorted_camera.model
        camera.width, camera.height = undistorted_camera.width, undistorted_camera.height
        camera.params = undistorted_camera.params
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        if detector is None:
            detections = pytlsd.lsd(gray.astype(np.float64))
        else:
            detector_image=out/(image.name+'.undistorted.png')
            cv2.imwrite(str(detector_image),cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
            detections=detector.detect(detector_image)
        np.save(out/(image.name+'.detections.npy'),detections)
        annotated = targets(row)
        detected = {}
        canvas = rgb.copy()
        for j, (label, coords) in enumerate(annotated.items()):
            rays = original.cam_from_img(coords)
            target = camera.img_from_cam(np.c_[rays, np.ones(len(rays))])
            candidates = select_segments(detections, target, pixel_scale=args.max_dim/1040)
            detected[label] = dict(annotation_undistorted=target.tolist(),
                                   candidates=candidates, selected=candidates[0] if candidates else None)
            cv2.line(canvas, *[tuple(np.round(p).astype(int)) for p in target], (255, 255, 0), 1)
            if candidates:
                segment = candidates[0]['segment']
                cv2.line(canvas, *[tuple(np.round(p).astype(int)) for p in segment], (255, 0, 0), 3)
                cv2.putText(canvas, label, tuple(np.round(segment[0]).astype(int)),
                            cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 255), 1)
        cv2.imwrite(str(out/(image.name+'.png')), cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR))
        views[image.name] = dict(image=image, original_camera=original, camera=copy.deepcopy(camera),
                                annotation_original=annotated,detections=detected, lsd_count=len(detections))
    # Fixture: exact projected 3D line in the actual fixed camera poses, pinhole K.
    first, second = list(views.values())[:2]
    seed = next(np.asarray(p.xyz) for p in recon.points3D.values()
                if all((v['image'].cam_from_world()*p.xyz)[2] > 0.1 for v in views.values()))
    known = np.array([seed, seed+np.array([.05, .03, .02])])
    projected = [project(known, v['image'], v['camera'])[0] for v in [first, second]]
    line = triangulation.triangulate_line(limap.geometry.Line2d(projected[0]), first['image'],
                                          limap.geometry.Line2d(projected[1]), second['image'])
    recovered = np.array([line.start, line.end]) if line is not None else np.full((2, 3), np.nan)
    error = float(np.max(np.linalg.norm(recovered-known, axis=1)))
    if not error < 1e-7:
        raise RuntimeError(f'Native line fixture failed: {error}')
    results = {}
    for label in selection['target_edges']:
        pairs = []
        for (name1, v1), (name2, v2) in itertools.combinations(views.items(), 2):
            s1, s2 = [v['detections'][label]['selected'] for v in [v1, v2]]
            if s1 is None or s2 is None:
                continue
            line = triangulation.triangulate_line(limap.geometry.Line2d(np.array(s1['segment'])), v1['image'],
                                                  limap.geometry.Line2d(np.array(s2['segment'])), v2['image'])
            if line is None:
                continue
            xyz = np.array([line.start, line.end])
            if not np.isfinite(xyz).all():
                continue
            diagnostics = {}
            for name, view in views.items():
                selected = view['detections'][label]['selected']
                if selected is None:
                    continue
                samples = xyz[0]+np.linspace(0, 1, 101)[:, None]*(xyz[1]-xyz[0])
                px, depth = project(samples, view['image'], view['camera'])
                if not np.isfinite(px).all() or not np.all(depth>0):
                    diagnostics[name]=dict(projection_valid=False,positive_depth=bool(np.all(depth>0)),
                        role='pair' if name in [name1,name2] else 'third_training',
                        infinite_median_px=None,infinite_p95_px=None,finite_median_px=None,finite_p95_px=None)
                    continue
                target = np.array(selected['segment'])
                delta = target[1]-target[0]
                infinite = abs(cross2(delta, px-target[0]))/np.linalg.norm(delta)
                finite = segment_dist(px, target)
                diagnostics[name] = dict(infinite_median_px=float(np.median(infinite)),
                                         infinite_p95_px=float(np.percentile(infinite, 95)),
                                         finite_median_px=float(np.median(finite)),
                                         finite_p95_px=float(np.percentile(finite, 95)),
                                         projection_valid=True,
                                         positive_depth=bool(np.all(depth > 0)),
                                         role='pair' if name in [name1, name2] else 'third_training')
            pairs.append(dict(pair=[name1, name2], endpoints=xyz.tolist(),
                              length_scene_units=float(np.linalg.norm(xyz[1]-xyz[0])),
                              training=diagnostics))
        results[label] = select_verified_pair(pairs)
    serial_views = {name:dict(lsd_count=v['lsd_count'], detections=v['detections'],
                              undistorted_camera=dict(model=v['camera'].model.name,
                                  width=v['camera'].width, height=v['camera'].height,
                                  params=v['camera'].params.tolist())) for name, v in views.items()}
    result = dict(versions=dict(limap=limap.__version__, pycolmap=pycolmap.__version__, opencv=cv2.__version__),
                  method=f'{args.detector} + frozen semantic matching + native LIMAP pair triangulate_line + third-training selection',
                  settings=dict(max_dim=args.max_dim, corridor_px=12, angle_deg=12, min_length_px=15,
                                pixel_threshold_reference_dim=1040,
                                score='offset_mean + 0.2*(max_dim/1040)*angle_deg - 0.02*annotation_overlap_px'),
                  fixture=dict(max_endpoint_error_scene_units=error), views=serial_views, targets=results,
                  direct_wall_corner=corner_diagnostics(views) if args.diagnose_corner else None,
                  checkpoint=checkpoint_identity,
                  elapsed_seconds=time.monotonic()-started,
                  limitations=['No dense, sparse landmarks or plane A used for real line inference.',
                               'Five labels in each of three views are manual semantic correspondences.',
                               'Finite endpoints come only from selected LSD segment in first pair view.',
                               'The candidate is frozen before holdout; no CAD topology is inferred here.'])
    write_json(out/'photo-lines-result.json', result)
    print(json.dumps(dict(fixture=error, detected={n:{k:bool(d['selected']) for k,d in v['detections'].items()} for n,v in views.items()},
                          targets={k:dict(length=v['selected']['length_scene_units'], third=v['selected']['third_view_score']) if v['selected'] else None for k,v in results.items()}), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--model')
    parser.add_argument('--images')
    parser.add_argument('--selection')
    parser.add_argument('--output', required=True)
    parser.add_argument('--max-dim', type=int, default=1040)
    parser.add_argument('--detector', choices=['lsd','deeplsd'],default='lsd')
    parser.add_argument('--deeplsd-checkpoint',choices=['md','wireframe'],default='md',help='Official checkpoint; same native detector inference/config/postprocessing')
    parser.add_argument('--weights',help='Native LIMAP weight directory; network wrapper retains its official defaults')
    parser.add_argument('--diagnose-corner',action='store_true')
    parser.add_argument('--mapping',choices=['exhaustive','gluestick'])
    parser.add_argument('--view-list',help='JSON list of image names; contains no semantic pairs')
    parser.add_argument('--prepare-only',action='store_true',help='Prepare native fixed-camera subset without importing any neural modules')
    parser.add_argument('--associate-lines',help='Existing native mapping-lines.json; local post-inference benchmark naming only')
    parser.add_argument('--revalidate-result',help='Recompute pair eligibility from retained frozen candidates; no detector inference')
    args=parser.parse_args()
    if args.revalidate_result:
        revalidate_result(args)
    elif args.associate_lines:
        associate_mapping(args)
    elif args.mapping or args.prepare_only:
        mapping(args)
    else:
        run(args)
