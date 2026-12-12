"""Convert FreeSurfer fsaverage5 via the Nilearn 0.14.1 wheel into a display mesh.
Usage from studio root: python research/neuro/surface.py path/to/nilearn-0.14.1-py3-none-any.whl
See web/public/cortex-license.txt for required data attribution and license.
"""
from pathlib import Path
import base64,gzip,sys,zipfile,zlib
import xml.etree.ElementTree as ET
import numpy as np

def read(wheel,name):
    data=gzip.decompress(wheel.read('nilearn/datasets/data/fsaverage5/'+name+'.gii.gz'))
    parts=[]
    for node in ET.fromstring(data).findall('DataArray'):
        raw=zlib.decompress(base64.b64decode(node.findtext('Data')))
        dims=[int(node.get('Dim'+str(i))) for i in range(int(node.get('Dimensionality')))]
        parts.append(np.frombuffer(raw,dtype='<f4' if 'FLOAT' in node.get('DataType') else '<i4').reshape(*dims))
    return parts

with zipfile.ZipFile(sys.argv[1]) as wheel:
    vertices=[];faces=[];sulci=[]
    for i,side in enumerate(['left','right']):
        v,f=read(wheel,'pial_'+side)
        sulci.append(read(wheel,'sulc_'+side)[0].flatten())
        vertices.append(v)
        faces.append(f+i*len(v))
    v=np.vstack(vertices)
    f=np.vstack(faces)
    assert v.shape==(20484,3) and f.shape==(40960,3)
    v=(v-(v.max(0)+v.min(0))/2)/100
    n=np.zeros_like(v)
    normals=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    for j in range(3):np.add.at(n,f[:,j],normals)
    n/=np.maximum(1e-6,np.linalg.norm(n,axis=1)[:,None])
    if (n*v).sum()<0:n=-n
    sulc=np.concatenate(sulci)
    print(v.min(0),v.max(0),sulc.min(),sulc.max(),np.corrcoef(np.linalg.norm(v,axis=1),sulc)[0,1])
    packed=np.column_stack((v,n,np.clip(.59-.34*sulc,0,1)))
    assert np.isfinite(packed).all()
    Path('web/public/cortex.bin').write_bytes((packed*28000).round().astype('<i2').tobytes()+f.astype('<u2').tobytes())
