# ANSYS Mechanical Scripting editor (IronPython). Run once after Stage 2.
# Baseline setup + mesh and initial contact check, NOT a static structural solve.
GLOBAL_MM=6.0
LOCAL_MM=3.0
PRELOAD_N=20000.0
SERVICE_FORCE_N=5000.0
MESH_BUDGET=120000
model=ExtAPI.DataModel.Project.Model
def ns(label):
    a=list(ExtAPI.DataModel.GetObjectsByName("J2 "+label))
    if len(a)!=1 or not list(a[0].Location.Ids):
        raise Exception("Missing or invalid named selection: "+label)
    return a[0]
def combine(name,labels):
    a=list(ExtAPI.DataModel.GetObjectsByName(name))
    if a: raise Exception("Selection already exists: "+name)
    ids=[]
    for label in labels:
        ids+=list(ns(label).Location.Ids)
    s=ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    s.Ids=list(set(ids))
    n=model.AddNamedSelection()
    n.Name=name
    n.Location=s
    return n
def q(v,u):
    return Quantity("{0} [{1}]".format(v,u))
def run():
    contacts=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion))
    active=[c for c in contacts if not c.Suppressed]
    if len(active)!=9 or any(str(c.ContactType)!="Frictional" for c in active):
        raise Exception("Expected exactly nine active frictional contacts.")
    if any(abs(float(c.FrictionCoefficient)-.2)>1e-6 for c in active):
        raise Exception("Unexpected initial friction coefficient.")
    if len(model.Analyses)!=1:
        raise Exception("Expected one Static Structural analysis.")
    a=model.Analyses[0]
    for child in list(a.Children):
        if str(child.DataModelObjectCategory) in ["FixedSupport","Force","BoltPretension","RemoteForce","Displacement","RemoteDisplacement"]:
            raise Exception("Existing load/support: "+str(child.Name)+". Do not duplicate stage 3.")
    support_scope=ns("Base end supports")
    force_scope=ns("Bracket load face")
    for side in ["Left","Right"]:
        ns(side+" bolt shank")
    ExtAPI.DataModel.Project.UnitSystem=UserUnitSystemType.StandardNMM
    # Two pseudo-time steps: installation then in-service loading.
    settings=a.AnalysisSettings
    settings.NumberOfSteps=2
    settings.LargeDeflection=True
    settings.SolverType=SolverType.Direct
    for step in (1,2):
        settings.SetStepEndTime(step,q(step,"s"))
        settings.SetAutomaticTimeStepping(step,AutomaticTimeStepping.On)
        settings.SetMaximumSubsteps(step,100)
        settings.SetMinimumSubsteps(step,10)
        settings.SetInitialSubsteps(step,20)
    fix=a.AddFixedSupport()
    fix.Name="J2 Fixed base ends"
    fix.Location=support_scope
    force=a.AddForce()
    force.Name="J2 Lateral service force"
    force.Location=force_scope
    force.DefineBy=LoadDefineBy.Components
    for field,values in [(force.XComponent,[0,0,SERVICE_FORCE_N]),(force.YComponent,[0,0,0]),(force.ZComponent,[0,0,0])]:
        field.Inputs[0].DiscreteValues=[q(t,"s") for t in (0,1,2)]
        field.Output.DiscreteValues=[q(v,"N") for v in values]
    for side in ["Left","Right"]:
        bolt=a.AddBoltPretension()
        bolt.Name="J2 "+side+" preload"
        bolt.Location=ns(side+" bolt shank")
        bolt.SetDefineBy(1,BoltLoadDefineBy.Load)
        bolt.Preload.Inputs[0].DiscreteValues=[q(1,"s"),q(2,"s")]
        bolt.Preload.Output.DiscreteValues=[q(PRELOAD_N,"N"),q(0,"N")]
        bolt.SetDefineBy(2,BoltLoadDefineBy.Lock)
        print("{0}: preload {1} N in step 1, locked adjustment in step 2".format(side,PRELOAD_N))
    print("Fixed two base end faces; X force 0 N at step 1, {0} N at step 2.".format(SERVICE_FORCE_N))
    # mesh: quadratic elements; locally refine bolts and hole faces.
    mesh=model.Mesh
    mesh.ElementSize=q(GLOBAL_MM,"mm")
    mesh.ElementOrder=ElementOrder.Quadratic
    bolt_bodies=combine("J2 Mesh bolt bodies",["Body Left bolt","Body Right bolt"])
    bore_faces=combine("J2 Mesh bores",["Left base bore","Right base bore","Left bracket bore","Right bracket bore"])
    for label,scope in [("J2 Bolt sizing",bolt_bodies),("J2 Bore sizing",bore_faces)]:
        size=mesh.AddSizing()
        size.Name=label
        size.Location=scope
        size.ElementSize=q(LOCAL_MM,"mm")
    mesh.GenerateMesh()
    md=ExtAPI.DataModel.MeshDataByName("Global")
    nodes=int(md.NodeCount); elements=int(md.ElementCount)
    print("MESH: {0} nodes; {1} elements; global {2} mm; local {3} mm.".format(nodes,elements,GLOBAL_MM,LOCAL_MM))
    if max(nodes,elements)>MESH_BUDGET:
        raise Exception("Mesh exceeds conservative Student budget. Do not solve; send mesh counts.")
    # Initial contact status: separate preprocessor tool, not service-load solve.
    tool=model.Connections.AddContactTool()
    tool.Name="J2 Initial Contact Check"
    try:
        tool.GenerateInitialContactResults()
        tool.Activate()
        print("Initial contact results generated. Inspect the Initial Information table.")
    except Exception as exc:
        print("Initial contact tool needs manual evaluation: "+str(exc))
    print("STAGE 3 SETUP COMPLETE. No service-load solution has been run. Verify bolt load tables and initial contact status before solving.")
run()
