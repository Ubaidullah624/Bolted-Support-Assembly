# ANSYS Mechanical (IronPython). One targeted bracket refinement after 4/2 mm case.
# Keep bolt and bore sizing, load, contacts and materials unchanged.
ROOT_SIZE_MM=1.5
WEB_SIZE_MM=2.5
MAX_COUNT=120000
import os,time,csv
model=ExtAPI.DataModel.Project.Model
a=model.Analyses[0]
sol=a.Solution
def obj(name):
    x=list(ExtAPI.DataModel.GetObjectsByName(name))
    if len(x)!=1: raise Exception("Missing or duplicate: "+name)
    return x[0]
def q(v,u): return Quantity("{0} [{1}]".format(v,u))
def done(): return str(sol.Status).lower().split(".")[-1] in ["done","solved","up_to_date","uptodate"]
def xyz(f):
    p=f.Centroid
    try: return tuple(float(p[i]) for i in range(3))
    except: return (float(p.X),float(p.Y),float(p.Z))
def selection(ids):
    si=ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    si.Ids=list(ids)
    return si
def value(getter,label):
    try:
        v=getter()
        if v is None: raise Exception("no result")
        return str(v)
    except Exception as e:
        print("Unavailable "+label+": "+str(e))
        return ""
def export(r,path):
    try:
        r.Activate(); Graphics.Camera.SetFit()
        s=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        s.Width=1600;s.Height=1000;s.CurrentGraphicsDisplay=False
        Graphics.ExportImage(path,GraphicsImageExportFormat.PNG,s)
    except Exception as e: print("Plot unavailable: "+str(e))
def run():
    if not done(): raise Exception("Start in the solved 4/2 mm case.")
    mesh=model.Mesh
    if abs(float(mesh.ElementSize.Value)-4)>.001: raise Exception("Expected global mesh 4 mm.")
    for name in ["J2 Bolt sizing","J2 Bore sizing"]:
        if abs(float(obj(name).ElementSize.Value)-2)>.001:
            raise Exception("Expected 2 mm local bolt/bore sizing.")
    active=[c for c in ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion) if not c.Suppressed]
    if len(active)!=9 or any(str(c.ContactType)!="Frictional" or abs(float(c.FrictionCoefficient)-.2)>1e-6 for c in active):
        raise Exception("Contact settings changed.")
    for side in ["Left","Right"]:
        p=obj("J2 "+side+" preload")
        if p.GetDefineBy(1)!=BoltLoadDefineBy.Load or p.GetDefineBy(2)!=BoltLoadDefineBy.Lock or abs(float(p.Preload.Output.DiscreteValues[0].Value)-20000)>.001:
            raise Exception("Preload configuration changed.")
    if [float(v.Value) for v in obj("J2 Lateral service force").XComponent.Output.DiscreteValues]!=[0.,0.,5000.]:
        raise Exception("Service load changed.")
    for name in ["J2 Root faces","J2 Web faces","J2 Root local sizing","J2 Web local sizing"]:
        if list(ExtAPI.DataModel.GetObjectsByName(name)): raise Exception("Local refinement exists. Do not duplicate.")
    bid=int(list(obj("J2 Body Bracket").Location.Ids)[0])
    body=None
    for asm in ExtAPI.DataModel.GeoData.Assemblies:
        for part in asm.Parts:
            for b in part.Bodies:
                if int(b.Id)==bid: body=b
    if body is None: raise Exception("Cannot find bracket geometry.")
    faces=list(body.Faces)
    highest=max(xyz(f)[2] for f in faces)
    scale=min([1.,1000.,10.,25.4,304.8,.001],key=lambda s:abs(s*highest-98.))
    if abs(scale*highest-98.)>.1: raise Exception("Geometry scale mismatch.")
    roots=[]; webs=[]; rootarea=0.; webarea=0.
    for f in faces:
        x,y,z=[v*scale for v in xyz(f)]
        kind=str(f.SurfaceType).lower()
        if "cyl" in kind and abs(abs(x)-9.46)<.3 and abs(z-29.46)<.3:
            roots.append(int(f.Id)); rootarea+=float(f.Area)*scale**2
        if "plane" in kind and abs(abs(x)-8)<.2 and abs(z-65)<.2:
            webs.append(int(f.Id)); webarea+=float(f.Area)*scale**2
    if len(roots)!=2 or abs(rootarea/804.24772-1)>.03 or len(webs)!=2 or abs(webarea/8448.-1)>.03:
        raise Exception("Root/web face scope verification failed.")
    for label,ids,size in [("Root",roots,ROOT_SIZE_MM),("Web",webs,WEB_SIZE_MM)]:
        ns=model.AddNamedSelection();ns.Name="J2 "+label+" faces";ns.Location=selection(ids)
        sz=mesh.AddSizing();sz.Name="J2 "+label+" local sizing";sz.Location=ns;sz.ElementSize=q(size,"mm")
    mesh.GenerateMesh()
    md=ExtAPI.DataModel.MeshDataByName("Global")
    nodes=int(md.NodeCount); elements=int(md.ElementCount)
    print("TARGETED MESH: {0} nodes; {1} elements.".format(nodes,elements))
    if max(nodes,elements)>MAX_COUNT or min(nodes,elements)<=0:
        raise Exception("Mesh exceeds conservative budget. Do not solve; report mesh counts.")
    out=os.path.join(os.path.expanduser("~"),"CAE_BoltedSupport_Results","hotspot_refinement_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Results folder: "+out)
    sol.Solve(True)
    status=str(sol.Status)
    with open(os.path.join(out,"solver_status.txt"),"w") as f: f.write(status+"\n")
    if not done(): print("Stopping: solution incomplete."); return
    sol.EvaluateAllResults()
    primary=[("max_total_deformation","J2 Total deformation"),
             ("max_assembly_stress","J2 Equivalent stress"),("max_bracket_stress","J2 Bracket equivalent stress"),
             ("max_base_stress","J2 Base equivalent stress"),("max_left_bolt_stress","J2 Left bolt equivalent stress"),
             ("max_right_bolt_stress","J2 Right bolt equivalent stress")]
    header=["global_mm","bolt_bore_mm","root_mm","web_mm","nodes","elements","solver_status"]
    row=[4,2,ROOT_SIZE_MM,WEB_SIZE_MM,nodes,elements,status]
    for label,name in primary:
        r=obj(name)
        header.append(label);row.append(value(lambda:r.Maximum,label))
        export(r,os.path.join(out,label+".png"))
    ux=obj("J2 Load face X deformation")
    rx=obj("J2 Base reaction")
    for label,getter in [("load_face_mean_x",lambda:ux.Average),("reaction_x",lambda:rx.XAxis),("reaction_y",lambda:rx.YAxis),("reaction_z",lambda:rx.ZAxis)]:
        header.append(label);row.append(value(getter,label))
    for side in ["Left","Right"]:
        label=side.lower()+"_working_load"; header.append(label)
        row.append(value(lambda:obj("J2 "+side+" working load probe").WorkingLoad,label))
    # Global contact metrics are informational only, not a bracket-interface-only measure.
    ct=obj("J2 Contact results")
    for label in ["Pressure","Sliding Distance","Gap"]:
        rs=[r for r in ct.Children if str(r.Name)==label]
        key="all_contacts_max_"+label.lower().replace(" ","_")
        header.append(key)
        if len(rs)==1:
            rr=rs[0];row.append(value(lambda:rr.Maximum,key))
            export(rr,os.path.join(out,key+".png"))
        else: row.append("")
    with open(os.path.join(out,"hotspot_results.csv"),"wb") as f:
        w=csv.writer(f);w.writerow(header);w.writerow(row)
    for k,v in zip(header,row): print(str(k)+": "+str(v))
    print("TARGETED REFINEMENT COMPLETE. Results: "+out)
run()
