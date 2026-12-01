"""Standalone interactive 3D surface/observation figure; no inference or fitting."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import open3d as o3d
import plotly.graph_objects as go


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--surface',type=Path,required=True)
    p.add_argument('--observed',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--title',default='Наблюдения и восстановленные поверхности')
    a=p.parse_args()
    if a.out.exists():p.error('Preserve previous figure; use a new output path')
    mesh=o3d.io.read_triangle_mesh(str(a.surface))
    points=np.asarray(o3d.io.read_point_cloud(str(a.observed)).points)
    vertices=np.asarray(mesh.vertices)
    triangles=np.asarray(mesh.triangles)
    if not len(triangles) or not np.isfinite(vertices).all() or not np.isfinite(points).all():
        raise ValueError('Expected actual finite surface triangles and observations')
    rng=np.random.default_rng(54)
    ids=np.sort(rng.choice(len(points),min(8000,len(points)),replace=False))
    sampled=points[ids]
    fig=go.Figure([
        go.Scatter3d(x=sampled[:,0],y=sampled[:,1],z=sampled[:,2],mode='markers',
                     marker=dict(size=1.5,color='#363f48',opacity=.6),name='Наблюдения (выборка)'),
        go.Mesh3d(x=vertices[:,0],y=vertices[:,1],z=vertices[:,2],i=triangles[:,0],
                  j=triangles[:,1],k=triangles[:,2],color='#22b6ac',opacity=.55,
                  flatshading=True,name='Поверхности',showlegend=True)])
    fig.update_layout(title=a.title+' · физический масштаб неизвестен',
                      scene=dict(aspectmode='data',xaxis_title='X сцены',yaxis_title='Y сцены',zaxis_title='Z сцены'),
                      legend=dict(itemclick='toggle',itemdoubleclick='toggleothers'),
                      meta=dict(surface_sha256=hashlib.sha256(a.surface.read_bytes()).hexdigest(),
                                observations_sha256=hashlib.sha256(a.observed.read_bytes()).hexdigest(),
                                displayed_observations=len(sampled),sampling_seed=54,
                                meaning='Actual native surface, sampled observations, original scene coordinates. Display only; no alignment or metric acceptance.'))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    fig.write_html(a.out,include_plotlyjs=True,full_html=True,auto_open=False)
    print('Standalone 3D figure:',a.out)
