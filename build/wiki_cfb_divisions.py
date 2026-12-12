"""NCAA football programs by division for the current season, from Wikipedia's lists of Division I FBS, Division I FCS,
Division II and Division III football programs -> data/cfb_divisions.json {fbs|fcs|d2|d3: [[school, nickname], ...]}.
(Sarah, Dec 11: "name a D1 / D2 / D3 college football team")"""
import re, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import get
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def link(c): 
    c=re.sub(r'<!--.*?-->','',c,flags=re.S); c=re.sub(r'^\s*style="[^"]*"\s*\|','',c); c=re.sub(r'^[^\[\]{}|]*\|(?=\s*[\[{])','',c)
    c=re.sub(r'\{\{sort\|[^|{}]*\|((?:\[\[[^\]]*\]\]|[^{}])*)\}\}',r'\1',c)
    c=re.sub(r'<ref[^>]*/>|<ref.*?</ref>|\{\{efn[^}]*\}\}|\{\{refn.*?\}\}','',c)
    c=re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]',r'\1',c); c=re.sub(r"\{\{[^}]*\}\}|'''|''",'',c); return c.strip(' |!*^')
def table(s):
    i=s.find('{| class="wikitable sortable"'); j=s.find('\n|}',i); t=s[i:j]
    rows=[]
    for r in t.split('\n|-')[1:]:
        cells=[x for x in re.split(r'\n\||\|\|',r) if x.strip()]
        cells=[link(x) for x in cells]
        if cells and not cells[0].startswith('!'): rows.append(cells)
    return rows
out={}
for key,t,ci,ni in (('fbs','List_of_NCAA_Division_I_FBS_football_programs',0,1),('fcs','List_of_NCAA_Division_I_FCS_football_programs',0,1),('d2','List_of_NCAA_Division_II_football_programs',1,2),('d3','List_of_NCAA_Division_III_football_programs',0,1)):
    s=get('https://en.wikipedia.org/w/index.php?title='+t+'&action=raw'); rows=table(s)
    out[key]=[[r[ci],r[ni]] for r in rows if len(r)>ni]
    print(key,len(out[key]),out[key][:4],out[key][-2:])
json.dump(out,open(os.path.join(ROOT,'data','cfb_divisions.json'),'w'),ensure_ascii=False,indent=0)
