#!/usr/bin/env python3
"""Fix qdf regex on server."""
text = open('/data/apps/sevenly_analytics/app.py').read()

old_block = '''            for tbl in tables_to_filter:
                # Replace "FROM table_name" with "FROM (SELECT * FROM table_name WHERE user_id != 'xxx') table_name"
                pattern = r'(?i)(FROM\\s+)(' + re.escape(tbl) + r')()(?!\\s*\\()'
                replacement = r'(SELECT * FROM ' + tbl + " WHERE user_id != '" + EXCLUDED_USER_ID + "') " + tbl
                q = re.sub(pattern, replacement, q)
                # Also handle "JOIN table_name"
                pattern2 = r'(?i)(JOIN\\s+)(' + re.escape(tbl) + r')()(?!\\s*\\()'
                replacement2 = r'(SELECT * FROM ' + tbl + " WHERE user_id != '" + EXCLUDED_USER_ID + "') " + tbl
                q = re.sub(pattern2, replacement2, q)'''

new_block = '''            for tbl in tables_to_filter:
                subq = "(SELECT * FROM " + tbl + " WHERE user_id != '" + EXCLUDED_USER_ID + "') " + tbl
                q = re.sub(r'(?i)\\bFROM\\s+' + re.escape(tbl) + r'\\b', 'FROM ' + subq, q)
                q = re.sub(r'(?i)\\bJOIN\\s+' + re.escape(tbl) + r'\\b', 'JOIN ' + subq, q)'''

if old_block in text:
    text = text.replace(old_block, new_block, 1)
    open('/data/apps/sevenly_analytics/app.py', 'w').write(text)
    print('Fixed regex in qdf')
else:
    print('Old block not found - dumping around line 322:')
    lines = text.split('\n')
    for i in range(320, min(335, len(lines))):
        print(f'{i}: {repr(lines[i])}')
