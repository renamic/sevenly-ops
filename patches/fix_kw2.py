import re
path = '/data/apps/sevenly_analytics/app.py'
with open(path) as f:
    content = f.read()

# Fix _kw: ensure it ends with \b' (in raw string that's backslash-b)
old_line = "_kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)'"
new_line = "_kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\\b'"

# Also match if there's a backspace char (0x08) instead of \b
content = content.replace(old_line, new_line)
# If line has CROSS) then backspace (0x08) then quote, replace
content = content.replace(
    "_kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)" + chr(8) + "'",
    new_line
)

with open(path, 'w') as f:
    f.write(content)
print("Done")
