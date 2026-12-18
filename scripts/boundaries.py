"""Simplify NYC DCP official borough outlines for the offline map."""
import json,urllib.request
from pathlib import Path
from shapely.geometry import shape
url='https://data.cityofnewyork.us/resource/gthc-hcne.geojson'
with urllib.request.urlopen(url,timeout=60) as response:
    data=json.load(response)
paths=[]
for f in data['features']:
    g=shape(f['geometry']).simplify(.00018,preserve_topology=True)
    for p in g.geoms:
        if p.area>.000002:
            paths.append([[round(x,5),round(y,5)] for x,y in p.exterior.coords])
if not paths: raise ValueError('No polygons')
Path('results/nyc.json').write_text(json.dumps(paths,separators=(',',':')))
print(len(paths))
