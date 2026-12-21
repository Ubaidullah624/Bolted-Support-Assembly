# ANSYS Mechanical Scripting editor (IronPython), after 01_scope_geometry.py.
# Stage 2: materials and nine explicit frictional contacts. No mesh/solve.
# Save Workbench before running. Original auto contacts are suppressed, not deleted.
import math
model = ExtAPI.DataModel.Project.Model
mu = 0.20
def named(name):
    items = list(ExtAPI.DataModel.GetObjectsByName(name))
    if len(items) != 1:
        raise Exception("Expected exactly one named object: " + name)
    return items[0]
def ns(name):
    return named("J2 " + name)
def ids(obj):
    return [int(i) for i in obj.Location.Ids]
def run():
    # Preflight: confirm all selections, four body assignments and fresh connections.
    cases = [("Bracket to base", "Bracket bottom", "Base top", False)]
    for side in ["Left", "Right"]:
        cases += [
            (side+" head to bracket", side+" head underside", side+" bracket seat", False),
            (side+" nut to base", side+" nut top", "Base underside", False),
            (side+" bracket bore to shank", side+" bracket bore", side+" bolt shank", True),
            (side+" base bore to shank", side+" base bore", side+" bolt shank", True)]
    for label, src, tgt, gap in cases:
        for name in [src,tgt]:
            if not ids(ns(name)):
                raise Exception("Empty selection: "+name)
        if set(ids(ns(src))) & set(ids(ns(tgt))):
            raise Exception("Contact source and target overlap: "+label)
    bodies=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.Body))
    if len(bodies)!=4:
        raise Exception("Expected exactly four Mechanical solid bodies.")
    bodies_by_id={int(b.GetGeoBody().Id):b for b in bodies}
    assignments=[]
    for label,mat in [("Base","Structural Steel"),("Bracket","Structural Steel"),
                      ("Left bolt","Bolt Steel - Elastic"),("Right bolt","Bolt Steel - Elastic")]:
        bid=ids(ns("Body "+label))
        if len(bid)!=1 or bid[0] not in bodies_by_id:
            raise Exception("Body selection not valid: "+label)
        assignments.append((bodies_by_id[bid[0]], label,mat))
    if len(set(int(b.GetGeoBody().Id) for b,_,_ in assignments))!=4:
        raise Exception("Overlapping body selections.")
    old=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion))
    if any(str(c.Name).startswith("J2 ") for c in old):
        raise Exception("J2 contacts already exist. Do not rerun without checking tree; send shell screenshot.")
    for b,label,mat in assignments:
        b.Material=mat
        if str(b.Material)!=mat:
            raise Exception("Material assignment did not match for "+label+": "+str(b.Material))
        print("Material: {0} -> {1}".format(label,mat))
    # Create new group, temporarily keep old regions while constructing.
    group=model.Connections.AddConnectionGroup()
    group.Name="J2 Frictional interfaces"
    created=[]
    try:
        for label,src,tgt,gap in cases:
            c=group.AddContactRegion()
            c.Name="J2 "+label
            created.append(c)
            c.SourceLocation=ns(src)
            c.TargetLocation=ns(tgt)
            c.ContactType=ContactType.Frictional
            c.FrictionCoefficient=mu
            c.ContactFormulation=ContactFormulation.AugmentedLagrange
            c.SmallSliding=ContactSmallSlidingType.Off
            # Preserve CAD clearance: no adjust-to-touch and zero offset.
            c.InterfaceTreatment=ContactInitialEffect.AddOffsetNoRamping
            c.UserOffset=Quantity("0 [mm]")
            if gap:
                c.PinballRegion=ContactPinballType.Radius
                c.PinballRadius=Quantity("2 [mm]")
            print("Created: {0} | mu={1} | {2}".format(label,mu,"0.6 mm nominal radial gap" if gap else "nominally touching"))
    except Exception:
        # Don't leave a half-created set active if a property is unsupported.
        for c in created:
            try: c.Suppressed=True
            except Exception: pass
        raise
    for c in old:
        c.Suppressed=True
    all_contacts=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion))
    active=[c for c in all_contacts if not c.Suppressed]
    if len(active)!=9 or any(not str(c.Name).startswith("J2 ") for c in active):
        raise Exception("Unexpected active contacts. Do not solve; send tree screenshot.")
    # Add a contact tool for later initial gap/status verification.
    try:
        tool=model.Connections.AddContactTool()
        tool.Name="J2 Initial Contact Check"
    except Exception as e:
        print("Contact Tool not inserted; can add manually: "+str(e))
    print("STAGE 2 COMPLETE: four materials assigned, 9 active frictional contacts, {0} original regions suppressed. No loads or solve.".format(len(old)))
run()
