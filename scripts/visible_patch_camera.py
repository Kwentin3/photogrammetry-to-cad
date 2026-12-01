"""Original-photo projection: AliceVision radialk3 or supplied rectified P."""
from pathlib import Path

import numpy as np


def camera(scene, image):
    view = next(v for v in scene['views'] if Path(v['path']).name == image)
    intr = next(i for i in scene['intrinsics'] if i['intrinsicId'] == view['intrinsicId'])
    pose = next(p for p in scene['poses'] if p['poseId'] == view['poseId'])['pose']['transform']
    if intr['type'] != 'pinhole' or intr['distortionType'] != 'radialk3' or float(intr['pixelRatio']) != 1:
        raise ValueError('Only the qualified pinhole/radialk3 camera is supported')
    return dict(rotation=np.array(pose['rotation'], float).reshape(3, 3),
                center=np.array(pose['center'], float),
                size=np.array([view['width'], view['height']], float),
                focal=float(intr['focalLength']) / float(intr['sensorWidth']) * float(view['width']),
                principal=np.array(intr['principalPoint'], float),
                distortion=np.array(intr['distortionParams'], float))


def project(points, cam):
    if 'projection_matrix' in cam:
        matrix = cam['projection_matrix']
        homogeneous = np.asarray(points) @ matrix[:, :3].T + matrix[:, 3]
        with np.errstate(divide='ignore', invalid='ignore'):
            return homogeneous[..., :2] / homogeneous[..., 2:], homogeneous[..., 2]
    local = (points - cam['center']) @ cam['rotation']
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        xy = local[..., :2] / local[..., 2:]
        r2 = np.sum(xy * xy, axis=-1)
        k = cam['distortion']
        xy = xy * (1 + k[0]*r2 + k[1]*r2**2 + k[2]*r2**3)[..., None]
        xy = xy * cam['focal'] + (cam['size']/2 + cam['principal'])
    return xy, local[..., 2]


def projection_camera(matrix, size):
    """A dataset-supplied rectified world-to-pixel 3x4 matrix; no pose refit."""
    matrix = np.asarray(matrix, dtype=float)
    if matrix.shape != (3, 4) or not np.isfinite(matrix).all():
        raise ValueError('Expected a finite rectified 3x4 projection matrix')
    center = np.linalg.solve(matrix[:, :3], -matrix[:, 3])
    return dict(projection_matrix=matrix, center=center, size=np.asarray(size, float))


def projection_ray(pixel, cam):
    """Invert the supplied rectified matrix at an original-resolution pixel."""
    direction = np.linalg.solve(cam['projection_matrix'][:, :3], np.r_[pixel, 1.])
    direction /= np.linalg.norm(direction)
    return cam['center'], direction
