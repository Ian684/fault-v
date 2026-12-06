import odb, inspect
print(odb.dbGuide.create.__doc__)
print([m for m in dir(odb.dbGuide) if not m.startswith('_')])
