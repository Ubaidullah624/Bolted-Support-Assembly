# ANSYS Mechanical (IronPython). Run once from the completed targeted mesh.
# Three controlled screening cases; only the mounting interface friction changes.
# Bolts, bearing contacts and other regions remain mu=0.20.
CASES=[("baseline",20000.,.20),("low_preload",10000.,.20),("low_joint_friction",20000.,.10)]
GLOBAL_MM=5.0
LOCAL_MM=2.5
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
    if not done(): raise Exception("Start in the completed targeted refinement model.")
    active=[c for c in ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion) if not c.Suppressed]
    if len(active)!=9 or any(str(c.ContactType)!="Frictional" for c in active):
        raise Exception("Expected nine frictional contacts.")
    candidates=[c for c in active if "J2 Bracket bottom" in str(c.Name) and "J2 Base top" in str(c.Name)]
    if len(candidates)!=1: raise Exception("Cannot identify unique bracket/base contact.")
    joint=candidates[0]
    if any(abs(float(c.FrictionCoefficient)-.2)>1e-6 for c in active):
        raise Exception("Expected all contacts at baseline friction 0.20.")
    if [float(v.Value) for v in obj("J2 Lateral service force").XComponent.Output.DiscreteValues]!=[0.,0.,5000.]:
        raise Exception("Expected baseline 5 kN service force.")
    bolts=[obj("J2 Left preload"),obj("J2 Right preload")]
    for b in bolts:
        if b.GetDefineBy(1)!=BoltLoadDefineBy.Load or b.GetDefineBy(2)!=BoltLoadDefineBy.Lock:
            raise Exception("Incorrect bolt pretension sequence.")
    mesh=model.Mesh
    # Explicitly switch to the previously solved 5/2.5 mm screening mesh.
    # Preserve the local sizing objects for restoration at the end of the project.
    for name in ["J2 Root local sizing","J2 Web local sizing"]:
        obj(name).Suppressed=True
    mesh.ElementSize=q(GLOBAL_MM,"mm")
    for name in ["J2 Bolt sizing","J2 Bore sizing"]:
        obj(name).ElementSize=q(LOCAL_MM,"mm")
    mesh.GenerateMesh()
    d=ExtAPI.DataModel.MeshDataByName("Global")
    nodes=int(d.NodeCount);elements=int(d.ElementCount)
    print("SCREENING MESH: {0} nodes; {1} elements.".format(nodes,elements))
    if max(nodes,elements)>MAX_COUNT or min(nodes,elements)<=0: raise Exception("Mesh budget check failed.")
    # Scope separate results to the bracket bottom contact face, not the bore gaps.
    jointtool=None; jresults=[]
    try:
        if list(ExtAPI.DataModel.GetObjectsByName("J2 Joint interface results")):
            raise Exception("Joint result tool already exists.")
        jointtool=sol.AddContactTool()
        jointtool.Name="J2 Joint interface results"
        jointtool.ScopingMethod=GeometryDefineByType.Geometry
        face=obj("J2 Bracket bottom").Location
        jointtool.Location=face
        if set(int(i) for i in jointtool.Location.Ids)!=set(int(i) for i in face.Ids):
            raise Exception("Joint contact tool scope differs from bracket bottom.")
        for label,method in [("joint_pressure","AddPressure"),("joint_sliding_distance","AddSlidingDistance"),("joint_gap","AddGap")]:
            rr=getattr(jointtool,method)()
            rr.Name="J2 "+label
            jresults.append((label,rr))
        print("Contact tool scoped to bracket bottom face.")
    except Exception as e:
        print("Joint-only results setup unavailable: "+str(e))
        if jointtool is not None:
            try: jointtool.Suppressed=True
            except Exception: pass
        jresults=[]
    out=os.path.join(os.path.expanduser("~"),"CAE_BoltedSupport_Results","preload_friction_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Results folder: "+out)
    path=os.path.join(out,"sensitivity_results.csv")
    primary=[("max_total_deformation","J2 Total deformation"),
             ("max_bracket_stress","J2 Bracket equivalent stress"),
             ("max_base_stress","J2 Base equivalent stress"),
             ("max_left_bolt_stress","J2 Left bolt equivalent stress"),
             ("max_right_bolt_stress","J2 Right bolt equivalent stress")]
    fixed_metrics=[("load_face_mean_x",lambda:obj("J2 Load face X deformation").Average),
                   ("reaction_x",lambda:obj("J2 Base reaction").XAxis),
                   ("reaction_y",lambda:obj("J2 Base reaction").YAxis),
                   ("reaction_z",lambda:obj("J2 Base reaction").ZAxis),
                   ("left_working_load",lambda:obj("J2 Left working load probe").WorkingLoad),
                   ("right_working_load",lambda:obj("J2 Right working load probe").WorkingLoad)]
    header=["case","preload_each_N","joint_friction","other_friction","service_force_N","global_mm","local_mm","nodes","elements","solver_status"]
    header += [k for k,n in primary]+[k for k,g in fixed_metrics]
    header += ["joint_max_pressure","joint_max_sliding_distance","joint_min_gap","joint_max_gap"]
    header += ["all_contacts_max_pressure","all_contacts_max_sliding_distance","all_contacts_min_gap","all_contacts_max_gap"]
    with open(path,"wb") as f: csv.writer(f).writerow(header)
    for label,preload,mu in CASES:
        case_dir=os.path.join(out,label)
        os.makedirs(case_dir)
        for c in active:
            c.FrictionCoefficient=mu if c.ObjectId==joint.ObjectId else .2
        for b in bolts:
            b.SetDefineBy(1,BoltLoadDefineBy.Load)
            b.Preload.Inputs[0].DiscreteValues=[q(1,"s"),q(2,"s")]
            b.Preload.Output.DiscreteValues=[q(preload,"N"),q(0,"N")]
            b.SetDefineBy(2,BoltLoadDefineBy.Lock)
        print("CASE {0}: preload {1} N each, joint friction {2}; service 5000 N.".format(label,preload,mu))
        sol.Solve(True)
        status=str(sol.Status)
        row=[label,preload,mu,.2,5000.,GLOBAL_MM,LOCAL_MM,nodes,elements,status]
        if not done():
            with open(path,"ab") as f: csv.writer(f).writerow(row)
            print("STOP: solver did not complete "+label+". Retain results and send Solution Information.")
            break
        sol.EvaluateAllResults()
        for key,name in primary:
            r=obj(name)
            row.append(value(lambda:r.Maximum,key))
            if key in ["max_total_deformation","max_bracket_stress"]:
                export(r,os.path.join(case_dir,key+".png"))
        for key,getter in fixed_metrics: row.append(value(getter,key))
        jm=dict(jresults)
        for label2,attr in [("joint_pressure","Maximum"),("joint_sliding_distance","Maximum"),("joint_gap","Minimum"),("joint_gap","Maximum")]:
            rr=jm.get(label2)
            row.append(value(lambda:getattr(rr,attr),label2+" "+attr) if rr is not None else "")
        for key,rr in jresults:
            export(rr,os.path.join(case_dir,key+".png"))
        # Keep all-contact metrics separate, to avoid interpreting bore clearance as joint opening.
        ct=obj("J2 Contact results")
        for label2,attr in [("Pressure","Maximum"),("Sliding Distance","Maximum"),("Gap","Minimum"),("Gap","Maximum")]:
            rr=[r for r in ct.Children if str(r.Name)==label2]
            row.append(value(lambda:getattr(rr[0],attr),"all contacts "+label2+" "+attr) if len(rr)==1 else "")
        with open(path,"ab") as f: csv.writer(f).writerow(row)
        print("Completed "+label+": "+", ".join(str(v) for v in row))
    print("Results exported to: "+out)
    print("No changes restored: model retains last attempted case. Do not claim convergence from this screening study alone.")
run()
