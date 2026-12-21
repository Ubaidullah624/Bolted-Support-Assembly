# ANSYS Mechanical Scripting editor (IronPython). Run once after Stage 3.
# Baseline solver run; initial contact table must have been checked first.
# Prescribed service load: 5 kN global X. Assumed preload: 20 kN per bolt.
import os,time,csv
model=ExtAPI.DataModel.Project.Model
a=model.Analyses[0]
sol=a.Solution
def named(label):
    l=list(ExtAPI.DataModel.GetObjectsByName("J2 "+label))
    if len(l)!=1: raise Exception("Missing or duplicate J2 object: "+label)
    return l[0]
def add(label,make):
    if list(ExtAPI.DataModel.GetObjectsByName("J2 "+label)):
        raise Exception("Existing result J2 "+label+". Do not duplicate stage 4.")
    obj=make(); obj.Name="J2 "+label
    return obj
def csvline(f,values):
    f.write(",".join('"' + str(v).replace('"','""') + '"' for v in values)+"\n")
def plot(obj,p):
    try:
        obj.Activate()
        Graphics.Camera.SetFit()
        settings=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        settings.Width=1600
        settings.Height=1000
        settings.CurrentGraphicsDisplay=False
        Graphics.ExportImage(p,GraphicsImageExportFormat.PNG,settings)
    except Exception as e:
        print("Plot export unavailable: "+str(e))
def run():
    active=[c for c in ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion) if not c.Suppressed]
    if len(active)!=9 or any(str(c.ContactType)!="Frictional" for c in active):
        raise Exception("Contact configuration has changed.")
    if any(abs(float(c.FrictionCoefficient)-.2)>1e-6 for c in active):
        raise Exception("Contact friction changed from baseline.")
    if a.AnalysisSettings.NumberOfSteps!=2:
        raise Exception("Expected two steps.")
    for side in ["Left","Right"]:
        p=named(side+" preload")
        if p.GetDefineBy(1)!=BoltLoadDefineBy.Load or p.GetDefineBy(2)!=BoltLoadDefineBy.Lock:
            raise Exception("Incorrect bolt pretension sequence: "+side)
        vals=list(p.Preload.Output.DiscreteValues)
        print("{0}: step 1 Load; step 2 Lock; preload table {1}".format(side,", ".join(str(v) for v in vals)))
        if not vals or abs(float(vals[0].Value)-20000)>1e-6:
            raise Exception("Preload value check failed. Verify the table units before solving.")
    force=named("Lateral service force")
    vals=list(force.XComponent.Output.DiscreteValues)
    print("Service X force: "+", ".join(str(v) for v in vals))
    if len(vals)!=3 or any(abs(float(v.Value)-e)>1e-6 for v,e in zip(vals,[0,0,5000])):
        raise Exception("Service load check failed; verify table units.")
    md=ExtAPI.DataModel.MeshDataByName("Global")
    nodes=int(md.NodeCount); elements=int(md.ElementCount)
    if max(nodes,elements)>120000 or min(nodes,elements)<=0:
        raise Exception("Mesh budget check failed.")
    print("Mesh check: {0} nodes; {1} elements.".format(nodes,elements))
    # Primary result objects.
    deform=add("Total deformation",sol.AddTotalDeformation)
    vm=add("Equivalent stress",sol.AddEquivalentStress)
    bracket=add("Bracket equivalent stress",sol.AddEquivalentStress)
    bracket.Location=named("Body Bracket")
    loadface=add("Load face X deformation",sol.AddDirectionalDeformation)
    loadface.Location=named("Bracket load face")
    reaction=add("Base reaction",sol.AddForceReaction)
    reaction.BoundaryConditionSelection=named("Fixed base ends")
    # Optional postprocessing tools do not block solver if version differs.
    try:
        bt=add("Bolt tool",sol.AddBoltTool)
        bt.AddWorkingLoad()
    except Exception as err:
        print("Bolt result setup warning: "+str(err))
    try:
        ct=add("Contact results",sol.AddContactTool)
        ct.ScopingMethod=GeometryDefineByType.Worksheet
        for method in ["AddPressure","AddSlidingDistance","AddGap","AddStatus"]:
            try: getattr(ct,method)()
            except Exception as err: print(method+" setup warning: "+str(err))
    except Exception as err:
        print("Contact result setup warning: "+str(err))
    out=os.path.join(os.path.expanduser("~"),"CAE_BoltedSupport_Results","baseline_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Output folder: "+out)
    print("Starting baseline solver; please wait.")
    sol.Solve(True)
    status=str(sol.Status)
    print("Solver status: "+status)
    with open(os.path.join(out,"solver_status.txt"),"w") as f:
        f.write("Solver status: "+status+"\nNodes: "+str(nodes)+"\nElements: "+str(elements)+"\n")
    # Do not silently export partial or stale data.
    if status.lower() not in ["done","solved","completed","uptodate","up to date"]:
        print("Inspect Solution Information. No result CSV exported.")
        return
    sol.EvaluateAllResults()
    with open(os.path.join(out,"baseline_summary.csv"),"w") as f:
        csvline(f,["nodes","elements","result","minimum","maximum","average"])
        for obj,label in [(deform,"total deformation"),(vm,"equivalent stress"),(bracket,"bracket equivalent stress"),(loadface,"load face X deformation")]:
            try:
                row=[nodes,elements,label,obj.Minimum,obj.Maximum,obj.Average]
                csvline(f,row)
                print(label+": "+str(obj.Maximum))
                plot(obj,os.path.join(out,label.replace(" ","_")+".png"))
            except Exception as e:
                print("Result unavailable "+label+": "+str(e))
        try:
            with open(os.path.join(out,"base_reaction.csv"),"w") as rf:
                csvline(rf,["nodes","elements","reaction_X","reaction_Y","reaction_Z"])
                csvline(rf,[nodes,elements,reaction.XAxis,reaction.YAxis,reaction.ZAxis])
            print("Base reaction X/Y/Z: "+str(reaction.XAxis)+", "+str(reaction.YAxis)+", "+str(reaction.ZAxis))
        except Exception as e:
            print("Reaction extraction unavailable: "+str(e))
    vm.Activate()
    print("Baseline export folder: "+out)
    print("Check both load steps, bolt working loads and contact results before accepting baseline.")
run()
