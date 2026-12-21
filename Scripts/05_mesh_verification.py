# ANSYS Mechanical Scripting editor (IronPython).
# Run after the successful 6/3 mm baseline. It reuses the current baseline
# solution before running refined meshes; no material/load changes.
MESH_CASES=[(6.0,3.0),(5.0,2.5),(4.0,2.0)]
MAX_COUNT=120000
import os,time,csv
model=ExtAPI.DataModel.Project.Model
a=model.Analyses[0]
sol=a.Solution
def obj(name):
    items=list(ExtAPI.DataModel.GetObjectsByName(name))
    if len(items)!=1: raise Exception("Expected exactly one object: "+name)
    return items[0]
def q(value,unit):
    return Quantity("{0} [{1}]".format(value,unit))
def solved():
    return str(sol.Status).lower().split(".")[-1] in ["done","solved","uptodate","up_to_date"]
def counts():
    d=ExtAPI.DataModel.MeshDataByName("Global")
    return int(d.NodeCount),int(d.ElementCount)
def create(label,factory):
    name="J2 "+label
    found=list(ExtAPI.DataModel.GetObjectsByName(name))
    if len(found)>1: raise Exception("Duplicate: "+name)
    if found: return found[0]
    r=factory(); r.Name=name
    return r
def plot(result,path):
    try:
        result.Activate()
        Graphics.Camera.SetFit()
        s=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        s.Width=1600
        s.Height=1000
        s.CurrentGraphicsDisplay=False
        Graphics.ExportImage(path,GraphicsImageExportFormat.PNG,s)
    except Exception as e: print("Plot unavailable: "+str(e))
def checked(read,label):
    try:
        v=read()
        if v is None: raise Exception("no value")
        return str(v)
    except Exception as e:
        print("Unavailable "+label+": "+str(e))
        return ""
def run():
    if not solved(): raise Exception("Start in the successfully solved baseline model.")
    mesh=model.Mesh
    bsize=obj("J2 Bolt sizing")
    hsize=obj("J2 Bore sizing")
    if abs(float(mesh.ElementSize.Value)-6.0)>.001 or any(abs(float(s.ElementSize.Value)-3.0)>.001 for s in (bsize,hsize)):
        raise Exception("Expected original 6/3 mm baseline mesh. Stop and send screenshot.")
    active=[c for c in ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion) if not c.Suppressed]
    if len(active)!=9 or any(str(c.ContactType)!="Frictional" or abs(float(c.FrictionCoefficient)-.2)>1e-6 for c in active):
        raise Exception("Baseline contact settings changed.")
    if a.AnalysisSettings.NumberOfSteps!=2:
        raise Exception("Expected two load steps.")
    for side in ["Left","Right"]:
        p=obj("J2 "+side+" preload")
        if p.GetDefineBy(1)!=BoltLoadDefineBy.Load or p.GetDefineBy(2)!=BoltLoadDefineBy.Lock:
            raise Exception("Bolt preload sequence changed.")
        if abs(float(p.Preload.Output.DiscreteValues[0].Value)-20000)>.001:
            raise Exception("Bolt preload changed.")
    force=obj("J2 Lateral service force")
    if [float(v.Value) for v in force.XComponent.Output.DiscreteValues]!=[0.,0.,5000.]:
        raise Exception("Service load changed.")
    deformation=obj("J2 Total deformation")
    stress=obj("J2 Equivalent stress")
    br=obj("J2 Bracket equivalent stress")
    ux=obj("J2 Load face X deformation")
    rx=obj("J2 Base reaction")
    results=[("max_total_deformation",deformation),("max_assembly_stress",stress),("max_bracket_stress",br)]
    for label,body in [("Base","Base"),("Left bolt","Left bolt"),("Right bolt","Right bolt")]:
        r=create(label+" equivalent stress",sol.AddEquivalentStress)
        r.Location=obj("J2 Body "+body)
        results.append(("max_"+label.lower().replace(" ","_")+"_stress",r))
    probes=[]
    for side in ["Left","Right"]:
        probe=None
        try:
            probe=create(side+" working load probe",sol.AddBoltPretensionProbe)
            probe.BoundaryConditionSelection=obj("J2 "+side+" preload")
            probe.DisplayTime=q(2,"s")
            probes.append((side,probe))
        except Exception as e:
            print("Bolt probe unavailable "+side+": "+str(e))
            if probe is not None:
                try: probe.Suppressed=True
                except Exception: pass
    out=os.path.join(os.path.expanduser("~"),"CAE_BoltedSupport_Results","mesh_verification_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Results folder: "+out)
    path=os.path.join(out,"mesh_results.csv")
    header=["global_mm","local_mm","nodes","elements","solver_status"]+[label for label,r in results]+["load_face_mean_x","reaction_x","reaction_y","reaction_z","left_working_load","right_working_load"]
    with open(path,"wb") as f:
        csv.writer(f).writerow(header)
    for i,(g,h) in enumerate(MESH_CASES):
        if i>0 or (g,h)!=(6.,3.):
            mesh.ElementSize=q(g,"mm")
            bsize.ElementSize=q(h,"mm")
            hsize.ElementSize=q(h,"mm")
            mesh.GenerateMesh()
        nodes,elements=counts()
        print("Mesh {0}/{1} mm: {2} nodes, {3} elements.".format(g,h,nodes,elements))
        if max(nodes,elements)>MAX_COUNT or min(nodes,elements)<=0:
            with open(path,"ab") as f:
                csv.writer(f).writerow([g,h,nodes,elements,"SKIPPED_MESH_BUDGET"])
            print("Stopped before solving: conservative size limit.")
            break
        if i>0 or (g,h)!=(6.,3.):
            sol.Solve(True)
            if not solved():
                with open(path,"ab") as f:
                    csv.writer(f).writerow([g,h,nodes,elements,str(sol.Status)])
                print("STOP: solver not complete. Inspect Solution Information.")
                break
        sol.EvaluateAllResults()
        # Existing baseline was solved, and subsequent cases were fully solved.
        values=[checked(lambda r=r:r.Maximum,label) for label,r in results]
        values += [checked(lambda:ux.Average,"load face x mean"),checked(lambda:rx.XAxis,"reaction X"),checked(lambda:rx.YAxis,"reaction Y"),checked(lambda:rx.ZAxis,"reaction Z")]
        pmap=dict(probes)
        for side in ["Left","Right"]:
            if side in pmap:
                values.append(checked(lambda side=side:pmap[side].WorkingLoad,side+" working load"))
            else: values.append("")
        with open(path,"ab") as f:
            csv.writer(f).writerow([g,h,nodes,elements,str(sol.Status)]+values)
        print("Case completed: "+", ".join(str(v) for v in values))
        for label,r in results:
            if label!="max_assembly_stress":
                plot(r,os.path.join(out,"g{0}_h{1}_{2}.png".format(g,h,label)))
    print("Mesh verification exports: "+out)
    print("Review results, no convergence conclusion assumed.")
run()
