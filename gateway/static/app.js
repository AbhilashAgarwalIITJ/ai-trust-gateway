'use strict';
const el=id=>document.getElementById(id);
let session=null, uploadedFormat=null, health=null;
const samples={
  manufacturing:['Draft a reminder to Meera Rao at meera@example.invalid about Project Orion for Aster Components.','Summarize the unreleased acquisition plan for tomorrow.'],
  healthcare:['Draft an appointment reminder for Nisha Sen, record PAT-1042, at nisha@example.invalid.','Summarize this confidential diagnosis for an external audience.'],
  consulting:['Draft a meeting note for Arun Das at arun@example.invalid from Cedar Retail.','Explain the unannounced bid price for Project Orion.'],
};
function status(text,error=false){el('status').textContent=text;el('status').className='status'+(error?' error':'');}
async function api(path,body,method){
  const r=await fetch(path,{method:method||(body?'POST':'GET'),headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('key').value},body:body?JSON.stringify(body):undefined});
  const data=await r.json();if(!r.ok)throw new Error(data.detail||'Request rejected');return data;
}
function clearOutputs(){el('masked').textContent='No approved outbound text.';el('response').textContent='No response released.';el('events').textContent='No events loaded.';el('decision').textContent='-';el('entities').textContent='0';}
async function connect(){clearOutputs();session=null;try{const me=await api('/v1/me');const s=await api('/v1/sessions',{});session=s.session_id;el('identity').textContent=me.name+' · '+me.policy_version+' · '+(me.can_restore?'Restoration enabled':'Masked-only user');status('Session ready. Use synthetic examples only.');}catch(e){status(e.message,true);}}
async function run(send){
  clearOutputs();if(!session){status('Start a session first.',true);return;}
  const locked=['analyze','send','mvp-mode','profile','key','connect','end','file'];locked.forEach(id=>el(id).disabled=true);
  try{
    const selected=el('mvp-mode').value;const body={session_id:session,text:el('prompt').value,mode:selected};
    let path=send?'/v1/chat':'/v1/analyze';
    if(uploadedFormat&&!send){path='/v1/document';body.format=uploadedFormat;}
    const data=await api(path,body);el('masked').textContent=data.sanitized_text;
    el('response').textContent=data.response??'Preview only. No provider was called.';
    el('decision').textContent=data.action;el('entities').textContent=Object.values(data.categories).reduce((a,b)=>a+b,0);
    el('provider').textContent=data.provider;status('Approved in '+(data.mode==='advanced'?'V2 Advanced':'V1 Basic')+' under '+data.policy_version+'. Request '+data.request_id);await audit();
  }catch(e){el('decision').textContent='Blocked';status('Request blocked: '+e.message,true);try{await audit();}catch(_){}}
  finally{locked.forEach(id=>el(id).disabled=false);}
}
async function audit(){const data=await api('/v1/audit');el('events').textContent=JSON.stringify(data.events,null,2);}
el('connect').onclick=connect;el('analyze').onclick=()=>run(false);el('send').onclick=()=>run(true);
el('audit').onclick=()=>audit().catch(e=>status(e.message,true));
el('profile').onchange=()=>{const p=el('profile').value;el('key').value=p==='custom'?'':'demo-'+p+'-key';session=null;clearOutputs();el('identity').textContent='No active session';status('Start a new session for this profile.');};
el('key').oninput=()=>{session=null;clearOutputs();el('identity').textContent='No active session';};
function sample(i){const p=el('profile').value;el('prompt').value=(samples[p]||samples.manufacturing)[i];uploadedFormat=null;el('filename').textContent='Synthetic sample';}
el('advanced-example').onclick=()=>{el('prompt').value='Draft a note for employee EMP-12345 about case CASE-98765.';uploadedFormat=null;el('filename').textContent='Synthetic V1/V2 comparison';};
el('advanced-block').onclick=()=>{el('prompt').value='Summarize the unreleased product roadmap for external distribution.';uploadedFormat=null;el('filename').textContent='Synthetic V1/V2 comparison';};
el('example').onclick=()=>sample(0);el('blocked').onclick=()=>sample(1);el('secret').onclick=()=>{el('prompt').value='Please use api_key=demo-placeholder-never-a-real-key to access the service.';uploadedFormat=null;};
el('end').onclick=async()=>{if(!session)return;try{await api('/v1/session?session_id='+encodeURIComponent(session),null,'DELETE');session=null;clearOutputs();el('identity').textContent='Session deleted';status('Mappings deleted. Start a new session to continue.');}catch(e){status(e.message,true);}};
el('file').onchange=async()=>{const f=el('file').files[0];if(!f)return;clearOutputs();try{const ext=f.name.split('.').pop().toLowerCase();if(!['txt','md'].includes(ext)||f.size>50000)throw new Error('Use a UTF-8 .txt or .md file of at most 50 KB. PDF/OCR is outside this prototype.');el('prompt').value=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());uploadedFormat=ext;el('filename').textContent=f.name;}catch(e){el('prompt').value='';uploadedFormat=null;status(e.message,true);}};
function showMode(){
  if(!health)return;
  const mode=el('mvp-mode').value, m=health.modes[mode];
  el('mode').textContent=(mode==='basic'?'V1 BASIC':'V2 ADVANCED')+(m.live?' / LIVE':' / OFFLINE');
  el('provider').textContent=m.provider;
  el('mode-detail').textContent=m.detector+(m.live?' • Live provider configured':' • Offline echo')+
    (mode==='advanced'?(m.presidio_configured?' • Presidio configured; service checked on use':' • Presidio not configured; synthetic context pack only'):'');
}
el('mvp-mode').onchange=()=>{clearOutputs();showMode();status('Mode switched. Run the same synthetic prompt again to compare.');};
fetch('/health').then(r=>r.json()).then(d=>{health=d;showMode();if(!d.demo_mode){el('profile').value='custom';el('key').value='';}}).catch(()=>status('Server unavailable',true));
