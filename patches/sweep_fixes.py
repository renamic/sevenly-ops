#!/usr/bin/env python3
"""Fix bugs found in sweep: segment caption (filter not applied), remove dead style_retention."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

# 1) After "Showing: **{segment_filter}**" add a note that segment is not yet applied to metrics
old_cap = '    st.caption(f"Showing: **{segment_filter}**")'
new_cap = '''    st.caption(f"Showing: **{segment_filter}**")
    st.caption("Metrics currently show all users; segment filter is not yet applied.")'''

if old_cap in text and new_cap not in text:
    text = text.replace(old_cap, new_cap, 1)
    print("[1] Added caption: segment filter not yet applied")
else:
    print("[1] Skip (already present or pattern not found)")

# 2) Remove unused style_retention function and its use (display_df is still used)
old_style = """
                def style_retention(val, col_name):
                    if col_name == 'n':
                        if isinstance(val, (int, float)) and val < 5:
                            return 'color: #999; font-style: italic'
                        return 'font-weight: bold'
                    return ''
                
                st.dataframe(display_df"""
new_style = """
                st.dataframe(display_df"""
if old_style in text:
    text = text.replace(old_style, new_style, 1)
    print("[2] Removed unused style_retention")
else:
    print("[2] style_retention block not found")

with open(path, "w") as f:
    f.write(text)
print("Done.")
