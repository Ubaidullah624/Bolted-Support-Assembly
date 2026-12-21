"""Generate an original four-solid model in mm (requires CadQuery)."""
from pathlib import Path
import math, csv
import cadquery as cq
ROOT=Path(__file__).resolve().parent
CAD=ROOT/'CAD'
def box(x,y,z,z0):
    return cq.Workplane("XY").box(x,y,z,centered=(True,True,False)).translate((0,0,z0))
def hole(x,z0,h):
    return cq.Workplane("XY").center(x,0).circle(6.6).extrude(h).translate((0,0,z0))
base=box(140,80,16,0)
bracket=box(100,64,12,16).union(box(16,64,70,28))
# Round the two web-to-foot roots, retaining planar seating faces.
edges=[e for e in bracket.val().Edges() if abs(abs(e.Center().x)-8)<1e-6 and abs(e.Center().z-28)<1e-6 and abs(e.Length()-64)<1e-6]
assert len(edges)==2
bracket=bracket.newObject(edges).fillet(4)
for x in (-32,32):
    base=base.cut(hole(x,-1,18))
    bracket=bracket.cut(hole(x,15,14))
def fastener(x):
    def cyl(r,h,z):
        return cq.Workplane("XY").center(x,0).circle(r).extrude(h).translate((0,0,z))
    return cyl(6,28,0).union(cyl(10.5,7,28)).union(cyl(10.5,8,-8)).clean()
parts=[("Base_Plate",base.clean()),("Support_Bracket",bracket.clean()),("Bolt_Left",fastener(-32)),("Bolt_Right",fastener(32))]
assembly=cq.Assembly(name="Bolted_Support")
for (name,shape),color in zip(parts,[(.40,.48,.56),(.20,.42,.65),(.73,.73,.75),(.73,.73,.75)]):
    assert shape.val().isValid() and len(shape.solids().vals())==1
    assembly.add(shape,name=name,color=cq.Color(*color))
CAD.mkdir(exist_ok=True)
path=CAD/'bolted_support_assembly.step'
assembly.export(str(path))
r=cq.importers.importStep(str(path)).solids().vals()
assert len(r)==4 and all(s.isValid() for s in r)
assert abs(sum(s.Volume() for s in r)-sum(s.val().Volume() for _,s in parts))<1e-4
for i,a in enumerate(r):
    for b in r[i+1:]:
        assert a.intersect(b).Volume()<1e-6
with open(CAD/'geometry_manifest.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['body','volume_mm3','mass_kg_at_7850','face_count'])
    for name,s in parts:
        w.writerow([name,s.val().Volume(),s.val().Volume()*7.85e-6,len(s.val().Faces())])
        print(name,s.val().Volume(),len(s.val().Faces()))
        for face in s.val().Faces():
            print(face.geomType(),tuple(round(v,5) for v in face.Center().toTuple()),round(face.Area(),5))
compound=cq.Compound.makeCompound([s.val() for _,s in parts])
cq.exporters.export(compound,str(CAD/'assembly_preview.svg'),opt={'width':1000,'height':750,'marginLeft':30,'marginTop':30,'showAxes':False,'projectionDir':(1,-1.7,1.3),'showHidden':False})
print('STEP reread: 4 valid nonoverlapping solids.')
