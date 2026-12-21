# Execute after Stage 2 if the automatic contact naming triggers its final check.
contacts=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.ContactRegion))
active=[c for c in contacts if not c.Suppressed]
print("Total contacts: "+str(len(contacts)))
print("Active contacts: "+str(len(active)))
print("Suppressed contacts: "+str(len(contacts)-len(active)))
for c in active:
    print(str(c.Name)+" | "+str(c.ContactType))
