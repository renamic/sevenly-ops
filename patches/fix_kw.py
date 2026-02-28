path = '/data/apps/sevenly_analytics/app.py'
with open(path) as f:
    text = f.read()

# Fix _kw to include \b at end (raw string)
text = text.replace(
    "_kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)'",
    "_kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\\b'"
)

# Fix any corrupted _kw (e.g. CROSS)\b' with wrong escapes)
import re
if "_kw =" in text and "\\b" not in text.split("_kw =")[1].split("\n")[0]:
    text = re.sub(
        r"_kw = r'\([^']+\)'",
        "_kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\\\\b'",
        text,
        count=1
    )

with open(path, 'w') as f:
    f.write(text)
print("Done")
