// Check the self-contained HTML and exercise its navigation logic without a
// browser. A browser launch was unavailable because local sockets are denied.
const fs=require('fs'),vm=require('vm'),path=require('path');
const root=__dirname,source=fs.readFileSync(path.join(root,'deliverables/PrimeKG_MOTIF_Experiments_P18_P20.html'),'utf8');
const buttons=[...source.matchAll(/<button id="tab(\d+)"/g)];
const panels=[...source.matchAll(/<section id="pane(\d+)"/g)];
if(buttons.length!==12||panels.length!==12)throw Error('Expected 12 tabs and panels');
const state=Array.from({length:12},(_,i)=>({active:i===0,attributes:{},focus(){document.activeElement=this},setAttribute(k,v){this.attributes[k]=v}}));
const panes=state.map(s=>({classList:{toggle(k,v){s.active=v}}}));
let keydown;
const document={activeElement:state[0],querySelectorAll(s){return s==='.pane'?panes:state},querySelector(){return {addEventListener(e,f){keydown=f}}}};
const context={document,location:{hash:''},history:{replaceState(){}}};
vm.createContext(context);vm.runInContext(source.match(/<script>([\s\S]*?)<\/script>/)[1],context);
for(let i=0;i<12;i++){
 context.show(i);if(state.filter(s=>s.active).length!==1||!state[i].active)throw Error('Selection error');
 if(state[i].tabIndex!==0||!state[i].attributes['aria-selected'])throw Error('Accessibility selection error');
}
context.show(0);document.activeElement=state[0];keydown({key:'ArrowRight',preventDefault(){}});
if(!state[1].active)throw Error('Keyboard navigation error');
let imageCount=0;
for(const match of source.matchAll(/src="data:image\/png;base64,([^"]+)"/g)){
 const b=Buffer.from(match[1],'base64');if(b.toString('hex',0,8)!=='89504e470d0a1a0a')throw Error('Invalid embedded PNG');imageCount++;
}
if(imageCount!==5)throw Error('Expected five embedded figures');
const record={tabs:12,script_syntax_and_selection_logic:true,keyboard_logic:true,embedded_png_figures:imageCount,
 browser_layout_tested:false,browser_limitation:'Local browser socket creation was denied; navigation tested in a JavaScript harness and figures inspected separately.'};
fs.writeFileSync(path.join(root,'results/html_validation.json'),JSON.stringify(record,null,2));
console.log(JSON.stringify(record));
