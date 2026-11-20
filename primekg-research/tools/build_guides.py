"""Build portable, dependency-free HTML guides from the authored Markdown."""
from pathlib import Path
import html,json,re,shutil

R=Path(__file__).resolve().parents[1]
CSS='''
:root{--ink:#163047;--muted:#526878;--paper:#f2f6f8;--teal:#006c70;--line:#cedde4}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:18px/1.65 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header{background:#12334c;color:white;padding:44px max(24px,calc((100vw - 1120px)/2));}
header p{max-width:970px;color:#dae8ef}h1{font-size:clamp(30px,4vw,46px);line-height:1.17;margin:12px 0 20px;max-width:1050px}
.eyebrow{text-transform:uppercase;letter-spacing:.12em;font-size:13px;font-weight:700;color:#92dfdb}
main{max-width:1180px;margin:0 auto;padding:28px}.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 26px}
.tabs button,.print{background:white;border:1px solid var(--line);border-radius:6px;padding:10px 14px;font:600 15px/1.35 system-ui,sans-serif;color:var(--ink);cursor:pointer}
.tabs button[aria-selected=true]{background:var(--teal);color:white;border-color:var(--teal)}button:focus-visible,a:focus-visible{outline:3px solid #de9e27;outline-offset:3px}
.pane{background:white;border:1px solid var(--line);border-radius:10px;padding:28px 34px;margin-bottom:24px}.pane[hidden]{display:none}
h2{font-size:29px;line-height:1.25;margin:8px 0 22px}h3{font-size:23px;margin:24px 0 10px}
p{margin:0 0 18px}.tablewrap{overflow-x:auto;margin:24px 0}table{border-collapse:collapse;width:100%;font-size:16px;line-height:1.5}
th{background:#e5f0f2;text-align:left}td,th{padding:13px 16px;border:1px solid var(--line);vertical-align:top}tbody tr:nth-child(even){background:#f8fafb}
pre{background:#122f44;color:#eff8ff;border-radius:6px;padding:18px;overflow:auto;line-height:1.6;font-size:14px}code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.91em;overflow-wrap:anywhere}p code,li code,td code{background:#edf3f5;padding:1px 4px}
a{color:#006b84;overflow-wrap:anywhere}li{margin:9px 0}strong{font-weight:750}.small{font-size:14px;color:var(--muted)}.figure{margin:22px 0}.figure svg{width:100%;height:auto}footer{padding:26px;text-align:center;font-size:14px;color:var(--muted)}.metricrow{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:18px}.metric{padding:15px 0}.metric strong{display:block;font-size:31px;color:var(--teal)}
@media(max-width:700px){main{padding:16px}.pane{padding:22px 18px}body{font-size:17px}th,td{padding:10px}h2{font-size:26px}}
@media print{header{background:white;color:black;padding:0 0 20px}header p{color:black}body{font-size:11pt;background:white}.tabs,.print{display:none}main{max-width:none;padding:0}.pane,.pane[hidden]{display:block!important;border:0;padding:0;margin:0 0 22px}h2{break-after:avoid}tr,pre{break-inside:avoid}pre{white-space:pre-wrap;color:black;background:#eee}a{color:black}.eyebrow{color:black}footer{display:none}}
'''
JS='''
const tabs=Array.from(document.querySelectorAll('[role="tab"]'));
const panes=Array.from(document.querySelectorAll('[role="tabpanel"]'));
function showTab(id,focus=false){
 const chosen=tabs.find(b=>b.dataset.target===id)||tabs[0];
 tabs.forEach(b=>{const on=b===chosen;b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1;});
 panes.forEach(p=>p.hidden=p.id!==chosen.dataset.target);
 if(focus)chosen.focus();
}
tabs.forEach((b,i)=>{b.addEventListener('click',()=>{showTab(b.dataset.target);history.replaceState(null,'','#'+b.dataset.target);});
 b.addEventListener('keydown',e=>{let j=i;if(e.key==='ArrowRight')j=(i+1)%tabs.length;else if(e.key==='ArrowLeft')j=(i+tabs.length-1)%tabs.length;else if(e.key==='Home')j=0;else if(e.key==='End')j=tabs.length-1;else return;e.preventDefault();showTab(tabs[j].dataset.target,true);});});
if(tabs.length)showTab(location.hash.slice(1));
document.querySelectorAll('[data-print]').forEach(b=>b.addEventListener('click',()=>window.print()));
'''
def inline(t):
    # Only an authored Markdown subset is required, never untrusted HTML.
    tokens=[]
    def stash(m):tokens.append('<code>'+html.escape(m.group(1))+'</code>');return '\x00'+str(len(tokens)-1)+'\x00'
    t=re.sub(r'`([^`]+)`',stash,t);t=html.escape(t)
    t=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',t)
    t=re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)',r'<em>\1</em>',t)
    t=re.sub(r'\[([^]]+)\]\(([^)]+)\)',r'<a href="\2">\1</a>',t)
    t=re.sub(r'(?<!["\w])(https?://[^\s<>]+)',lambda m:'<a href="'+m.group(1)+'">'+m.group(1)+'</a>',t)
    for i,x in enumerate(tokens):t=t.replace('\x00'+str(i)+'\x00',x)
    return t
def markdown(src):
    lines=src.splitlines();i=0;out=[]
    while i<len(lines):
        line=lines[i]
        if not line.strip():i+=1;continue
        if line.startswith('```'):
            block=[];i+=1
            while i<len(lines) and not lines[i].startswith('```'):block.append(lines[i]);i+=1
            out.append('<pre><code>'+html.escape('\n'.join(block))+'</code></pre>');i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                row=[x.strip() for x in lines[i].strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+',x) for x in row):rows.append(row)
                i+=1
            out.append('<div class="tablewrap"><table><thead><tr>'+''.join('<th scope="col">'+inline(x)+'</th>' for x in rows[0])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+inline(x)+'</td>' for x in row)+'</tr>' for row in rows[1:])+'</tbody></table></div>');continue
        if line.startswith('#'):
            m=re.match(r'(#+) (.*)',line);out.append(f'<h{len(m[1])}>{inline(m[2])}</h{len(m[1])}>');i+=1;continue
        if re.match(r'(- |\d+\. )',line):
            tag='ul' if line.startswith('- ') else 'ol';lis=[]
            while i<len(lines) and re.match(r'(- |\d+\. )',lines[i]):
                lis.append('<li>'+inline(re.sub(r'^(- |\d+\. )','',lines[i]))+'</li>');i+=1
            out.append('<'+tag+'>'+''.join(lis)+'</'+tag+'>');continue
        para=[line];i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|- |\d+\. )',lines[i]):para.append(lines[i]);i+=1
        out.append('<p>'+inline(' '.join(para))+'</p>')
    return '\n'.join(out)

SVG='''<figure class="figure"><svg viewBox="0 0 980 305" role="img" aria-labelledby="flow-title flow-desc"><title id="flow-title">A fair model comparison</title><desc id="flow-desc">The same starting proteins and permitted graph produce one candidate list. A fixed rule and MOTIF each rank this list. Both are evaluated against the same hidden recorded members.</desc><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#476b80"/></marker></defs><g fill="none" stroke="#476b80" stroke-width="2.4" marker-end="url(#arrow)"><path d="M220 145 H270"/><path d="M490 145 H520 V75 H560"/><path d="M490 145 H520 V225 H560"/><path d="M750 75 H780 V145 H820"/><path d="M750 225 H780 V145 H820"/></g><g font-family="system-ui,sans-serif" text-anchor="middle" fill="#163047"><rect x="10" y="95" width="210" height="100" rx="10" fill="#eaf2f6" stroke="#9eb5c1"/><text x="115" y="130" font-size="19" font-weight="700">Same inputs</text><text x="115" y="160" font-size="16">Proteins + permitted</text><text x="115" y="181" font-size="16">background links</text><rect x="270" y="95" width="220" height="100" rx="10" fill="#eaf2f6" stroke="#9eb5c1"/><text x="380" y="132" font-size="19" font-weight="700">One candidate list</text><text x="380" y="162" font-size="16">Keep eligible answers</text><text x="380" y="183" font-size="16">the same for both</text><rect x="560" y="30" width="190" height="90" rx="10" fill="#f4eee1" stroke="#b4a382"/><text x="655" y="68" font-size="19" font-weight="700">Fixed rule</text><text x="655" y="96" font-size="16">No trained weights</text><rect x="560" y="180" width="190" height="90" rx="10" fill="#e0f3ef" stroke="#77b4a8"/><text x="655" y="217" font-size="19" font-weight="700">MOTIF</text><text x="655" y="245" font-size="16">Learned graph scores</text><rect x="820" y="95" width="150" height="100" rx="10" fill="#eaf2f6" stroke="#9eb5c1"/><text x="895" y="129" font-size="18" font-weight="700">Same test</text><text x="895" y="157" font-size="15">Hidden members</text><text x="895" y="180" font-size="15">in the top 20</text></g></svg><figcaption class="small">Control the candidate list when comparing rankers. A separate retrieval experiment asks how that list should be formed.</figcaption></figure>'''

def build_guide(name,labels):
    md=(R/(name+'.md')).read_text();parts=re.split(r'^## ',md,flags=re.M)
    intro=parts.pop(0);title=intro.splitlines()[0][2:];lead='\n'.join(intro.splitlines()[1:]).strip()
    tabs=[];panes=[]
    for i,part in enumerate(parts):
        head,body=part.split('\n',1);pid=f'section-{i+1}'
        tabs.append(f'<button role="tab" id="tab-{i+1}" aria-controls="{pid}" aria-selected="{str(i==0).lower()}" data-target="{pid}">{html.escape(labels[i])}</button>')
        figure=SVG if name=='STUDENT_GUIDE' and i==0 else ''
        panes.append(f'<section class="pane" id="{pid}" role="tabpanel" aria-labelledby="tab-{i+1}"><h2>{inline(head)}</h2>{figure}{markdown(body)}</section>')
    page=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><style>{CSS}</style></head><body><header><div class="eyebrow">PrimeKG research · Team guide</div><h1>{html.escape(title)}</h1>{markdown(lead)}</header><main><nav class="tabs" role="tablist" aria-label="Guide sections">'+''.join(tabs)+'</nav><button class="print" data-print>Print all sections</button><p class="small">Read in order, or choose a section. Arrow keys move between tabs. Printing includes every section.</p>'+''.join(panes)+f'</main><footer>Prepared for the student research team · 19 November 2026 · Development results remain exploratory.</footer><script>{JS}</script></body></html>'
    (R/(name+'.html')).write_text(page)
build_guide('STUDENT_GUIDE',['Start here','Words & data','Explore results','Run MOTIF','Train it','Optimize fairly','Next innovation','Team practice'])
build_guide('GITHUB_GUIDE',['Open the folder','File sizes','GitHub Desktop','Terminal','Large files','Invite people','Team workflow'])

print("Rebuilt the two HTML guides from Markdown.")
