# Execute only in ANSYS Mechanical's Scripting editor, not in standalone Python.
# Stage 1: verify imported geometry and create named selections. No solving.
import math
model = ExtAPI.DataModel.Project.Model
def xyz(face):
    p = face.Centroid
    try:
        return tuple(float(p[i]) for i in range(3))
    except Exception:
        return (float(p.X),float(p.Y),float(p.Z))
def selection(ids):
    si=ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    si.Ids=list(ids)
    return si
def run():
    bodies=[]
    for a in ExtAPI.DataModel.GeoData.Assemblies:
        for p in a.Parts:
            for b in p.Bodies:
                bodies.append(b)
    if len(bodies)!=4:
        raise Exception("Expected exactly 4 geometry bodies. Check STEP import; do not share topology.")
    highest=max(xyz(f)[2] for b in bodies for f in b.Faces)
    if highest<=0:
        raise Exception("Geometry orientation does not match the supplied STEP.")
    scale=min([1.,1000.,10.,25.4,304.8,.001],key=lambda s:abs(s*highest-98.))
    if abs(highest*scale-98.)>.1:
        raise Exception("Incorrect geometry scale or orientation.")
    def c(f):
        return tuple(v*scale for v in xyz(f))
    def area(f):
        return float(f.Area)*scale**2
    def faces(b):
        return list(b.Faces)
    def is_kind(f,k):
        return k in str(f.SurfaceType).lower()
    def close(a,b,t=.15):
        return abs(a-b)<t
    def classify(b):
        v=float(b.Volume)*scale**3
        if abs(v/174820.8711683081-1)<.01:
            return "Base"
        if abs(v/145635.15793759306-1)<.01:
            return "Bracket"
        if abs(v/8362.13424569263-1)<.01:
            x=sum(c(f)[0] for f in faces(b))/len(faces(b))
            if close(x,-32): return "Left bolt"
            if close(x,32): return "Right bolt"
        raise Exception("Unexpected body volume or location: "+str(v))
    bs={}
    for b in bodies:
        k=classify(b)
        if k in bs: raise Exception("Duplicate body class: "+k)
        bs[k]=b
        print("{0}: volume {1:.3f} mm3".format(k,float(b.Volume)*scale**3))
        for f in faces(b):
            print("  face {0}, {1}, center mm {2}, area mm2 {3:.3f}".format(f.Id,f.SurfaceType,c(f),area(f)))
    groups={}
    def add(name,b,predicate,expected):
        fs=[f for f in faces(b) if predicate(f)]
        total=sum(area(f) for f in fs)
        if not fs or abs(total/expected-1)>.025:
            raise Exception("Scope check failed for {0}: area {1:.3f}, expected {2:.3f}. Send shell screenshot.".format(name,total,expected))
        groups[name]=[int(f.Id) for f in fs]
    def plane(z):
        return lambda f:is_kind(f,"plane") and close(c(f)[2],z)
    def bore(x,z,r):
        return lambda f:is_kind(f,"cyl") and close(c(f)[2],z) and math.hypot(c(f)[0]-x,c(f)[1])<=r+.15
    base=bs["Base"]; br=bs["Bracket"]
    add("J2 Base end supports",base,lambda f:is_kind(f,"plane") and close(abs(c(f)[0]),70),2560.)
    add("J2 Base top",base,plane(16),10926.30445)
    add("J2 Base underside",base,plane(0),10926.30445)
    add("J2 Bracket bottom",br,plane(16),6126.30445)
    add("J2 Bracket load face",br,plane(98),1024.)
    for side,x in [("Left",-32.),("Right",32.)]:
        b=bs[side+" bolt"]
        add("J2 "+side+" base bore",base,bore(x,8,6.6),2*math.pi*6.6*16)
        add("J2 "+side+" bracket bore",br,bore(x,22,6.6),2*math.pi*6.6*12)
        add("J2 "+side+" bracket seat",br,lambda f:is_kind(f,"plane") and close(c(f)[2],28) and c(f)[0]*x>0,2295.15222)
        add("J2 "+side+" bolt shank",b,bore(x,14,6),2*math.pi*6*28)
        add("J2 "+side+" head underside",b,plane(28),math.pi*(10.5**2-6**2))
        add("J2 "+side+" nut top",b,plane(0),math.pi*(10.5**2-6**2))
    # Verify everything before editing model.
    for name in sorted(groups):
        old=list(ExtAPI.DataModel.GetObjectsByName(name))
        if old: raise Exception("Existing "+name+". Use fresh model or delete previously created J2 selections first.")
    for name in sorted(groups):
        ns=model.AddNamedSelection()
        ns.Name=name
        ns.Location=selection(groups[name])
    for name in sorted(bs):
        ns=model.AddNamedSelection()
        ns.Name="J2 Body "+name
        ns.Location=selection([int(bs[name].Id)])
    print("STAGE 1 COMPLETE: 4 verified bodies and {0} face selections + 4 body selections. No loads or contacts created.".format(len(groups)))
run()
