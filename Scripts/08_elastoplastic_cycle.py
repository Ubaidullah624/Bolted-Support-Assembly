# ANSYS Mechanical (IronPython). Run once after creating Engineering Data:
# Bracket Steel - Bilinear, E=200 GPa, nu=0.3, yield=250 MPa,
# TOTAL tangent modulus=1 GPa (equivalent plastic modulus ~1.005025 GPa).
# Only the bracket is elastoplastic; base and fasteners remain elastic.
# Retain the 5/2.5 mm screening mesh; this is exploratory, not yield-load certification.
import os,time,csv
model=ExtAPI.DataModel.Project.Model
a=model.Analyses[0]
sol=a.Solution
def obj(name):
    x=list(ExtAPI.DataModel.GetObjectsByName(name))
    if len(x)!=1: raise Exception("Missing or duplicate: "+name)
    return x[0]
def q(v,u): return Quantity("{0} [{1}]".format(v,u))
def done(): return str(sol.Status).lower().split(".")[-1] in ["done","solved","uptodate","up_to_date"]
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
        r.Activate();Graphics.Camera.SetFit()
        s=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        s.Width=1600;s.Height=1000;s.CurrentGraphicsDisplay=False
        Graphics.ExportImage(path,GraphicsImageExportFormat.PNG,s)
    except Exception as e: print("Plot unavailable: "+str(e))
def run():
    # Confirm fresh named selections and baseline study structure.
    if len(model.Analyses)!=1 or a.AnalysisSettings.NumberOfSteps!=2:
        raise Exception("Expected existing two-step sensitivity model; do not run twice.")
    active=[c for c in ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion) if not c.Suppressed]
    if len(active)!=9 or any(str(c.ContactType)!="Frictional" for c in active):
        raise Exception("Expected nine frictional contacts.")
    b_id=int(list(obj("J2 Body Bracket").Location.Ids)[0])
    bodies=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.Body))
    if len(bodies)!=4: raise Exception("Expected four bodies.")
    bracket=[b for b in bodies if int(b.GetGeoBody().Id)==b_id]
    if len(bracket)!=1: raise Exception("Bracket body not unique.")
    # Assign new Engineering Data material before modifying loads.
    bracket[0].Material="Bracket Steel - Bilinear"
    if str(bracket[0].Material)!="Bracket Steel - Bilinear":
        raise Exception("New material not available in Mechanical. Refresh model from Workbench.")
    print("Bracket assigned to Bracket Steel - Bilinear. Verify the material's tangent type in Engineering Data.")
    for label,mat in [("Base","Structural Steel"),("Left bolt","Bolt Steel - Elastic"),("Right bolt","Bolt Steel - Elastic")]:
        ident=int(list(obj("J2 Body "+label).Location.Ids)[0])
        b=[b for b in bodies if int(b.GetGeoBody().Id)==ident]
        if len(b)!=1 or str(b[0].Material)!=mat:
            raise Exception("Unexpected material on "+label)
    # Restore original preload and friction configuration, then add load/unload.
    for c in active: c.FrictionCoefficient=.2
    settings=a.AnalysisSettings
    settings.NumberOfSteps=4
    settings.LargeDeflection=True
    for step in (1,2,3,4):
        settings.SetStepEndTime(step,q(step,"s"))
        settings.SetAutomaticTimeStepping(step,AutomaticTimeStepping.On)
        settings.SetMaximumSubsteps(step,150)
        settings.SetMinimumSubsteps(step,10)
        settings.SetInitialSubsteps(step,20)
    for side in ["Left","Right"]:
        p=obj("J2 "+side+" preload")
        p.SetDefineBy(1,BoltLoadDefineBy.Load)
        p.Preload.Inputs[0].DiscreteValues=[q(t,"s") for t in (1,2,3,4)]
        p.Preload.Output.DiscreteValues=[q(v,"N") for v in (20000,0,0,0)]
        for t in (2,3,4): p.SetDefineBy(t,BoltLoadDefineBy.Lock)
    force=obj("J2 Lateral service force")
    for field,values in [(force.XComponent,[0,0,5000,10000,0]),(force.YComponent,[0]*5),(force.ZComponent,[0]*5)]:
        field.Inputs[0].DiscreteValues=[q(t,"s") for t in (0,1,2,3,4)]
        field.Output.DiscreteValues=[q(v,"N") for v in values]
    print("Load sequence: 20 kN per bolt then locked; service X 0/5/10/0 kN.")
    mesh=model.Mesh
    if abs(float(mesh.ElementSize.Value)-5.)>.001: raise Exception("Expected 5 mm screening mesh.")
    for n in ["J2 Bolt sizing","J2 Bore sizing"]:
        if abs(float(obj(n).ElementSize.Value)-2.5)>.001: raise Exception("Expected 2.5 mm local mesh.")
    if not obj("J2 Root local sizing").Suppressed or not obj("J2 Web local sizing").Suppressed:
        raise Exception("Expected screening mesh with local hotspot refinements suppressed.")
    # Material and solution changes may invalidate the previous mesh.
    mesh.GenerateMesh()
    d=ExtAPI.DataModel.MeshDataByName("Global")
    nodes=int(d.NodeCount);elements=int(d.ElementCount)
    if max(nodes,elements)>120000 or min(nodes,elements)<=0: raise Exception("Mesh budget check failed.")
    print("Mesh: {0} nodes; {1} elements.".format(nodes,elements))
    if list(ExtAPI.DataModel.GetObjectsByName("J2 Bracket plastic strain")):
        raise Exception("Plastic-strain result already exists.")
    plastic=sol.AddEquivalentPlasticStrain()
    plastic.Name="J2 Bracket plastic strain"
    plastic.Location=obj("J2 Body Bracket")
    out=os.path.join(os.path.expanduser("~"),"CAE_BoltedSupport_Results","elastoplastic_cycle_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Output folder: "+out)
    sol.Solve(True)
    status=str(sol.Status)
    with open(os.path.join(out,"solver_status.txt"),"w") as f: f.write(status+"\n")
    if not done():
        print("STOP: solver incomplete. Inspect Solution Information. No full-cycle data exported.")
        return
    results=[("bracket_stress",obj("J2 Bracket equivalent stress")),
             ("bracket_plastic_strain",plastic),("total_deformation",obj("J2 Total deformation")),
             ("load_face_x",obj("J2 Load face X deformation")),("base_reaction",obj("J2 Base reaction"))]
    for side in ["Left","Right"]:
        results.append((side.lower()+"_working_load",obj("J2 "+side+" working load probe")))
    for name in ["joint_pressure","joint_sliding_distance","joint_gap"]:
        try: results.append((name,obj("J2 "+name)))
        except Exception as e: print("Optional result absent: "+str(e))
    path=os.path.join(out,"cycle_results.csv")
    header=["pseudo_time_s","phase","service_x_N","nodes","elements","solver_status"]
    for name,r in results:
        if name=="base_reaction": header+=["reaction_x","reaction_y","reaction_z"]
        elif "working_load" in name: header.append(name)
        else: header += [name+"_min",name+"_max",name+"_mean"]
    with open(path,"wb") as f: csv.writer(f).writerow(header)
    for t,phase,force_value in [(1,"preload",0),(2,"service",5000),(3,"overload",10000),(4,"unloaded",0)]:
        valid={}
        for name,r in results:
            try: r.DisplayTime=q(t,"s");valid[name]=True
            except Exception as e: print("Cannot set display time "+name+": "+str(e));valid[name]=False
        sol.EvaluateAllResults()
        row=[t,phase,force_value,nodes,elements,status]
        for name,r in results:
            if name=="base_reaction": attrs=["XAxis","YAxis","ZAxis"]
            elif "working_load" in name: attrs=["WorkingLoad"]
            else: attrs=["Minimum","Maximum","Average"]
            for attr in attrs:
                row.append(value(lambda:getattr(r,attr),name+" "+attr) if valid[name] else "")
            if valid[name] and name in ["bracket_stress","bracket_plastic_strain","load_face_x","joint_sliding_distance"]:
                export(r,os.path.join(out,"step{0}_{1}.png".format(t,name)))
        with open(path,"ab") as f: csv.writer(f).writerow(row)
        print("Step {0} ({1}): {2}".format(t,phase,", ".join(str(v) for v in row)))
    plastic.Activate()
    print("ELASTOPLASTIC CYCLE COMPLETE: "+out)
    print("Compare load-face X displacement at steps 1 and 4, not deformed shape against initial CAD.")
run()
