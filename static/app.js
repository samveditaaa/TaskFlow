const el=id=>document.getElementById(id);
let csrf='',projects=[],tasks=[],editing=null;
async function api(url,method='GET',data){
 const res=await fetch('/api/'+url,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},credentials:'same-origin',body:method==='GET'?undefined:JSON.stringify(data||{})});
 const result=await res.json();if(!res.ok)throw Error(result.error||'Request failed');return result;
}
function handle(fn){return async e=>{e?.preventDefault();try{el('message').textContent='';await fn()}catch(err){el('message').textContent=err.message}}}
function option(select,value,label){let o=document.createElement('option');o.value=value;o.textContent=label;select.append(o)}
function button(label,fn,cls=''){let b=document.createElement('button');b.type='button';b.className=cls;b.textContent=label;b.addEventListener('click',handle(fn));return b}
function show(logged){el('auth').hidden=logged;el('workspace').hidden=!logged;el('logout').hidden=!logged}
async function refresh(){
 const me=await api('me');csrf=me.csrf;el('account').textContent=me.email;
 [projects,tasks]=await Promise.all([api('projects'),api('tasks')]);show(true);render();
}
function render(){
 const previous=el('project').value,filter=el('filterProject').value;
 el('projects').replaceChildren();el('project').replaceChildren();el('filterProject').replaceChildren();option(el('filterProject'),'','All projects');
 el('projectCount').textContent=projects.length;
 for(const p of projects){
  option(el('project'),p.id,p.name);option(el('filterProject'),p.id,p.name);
  const card=document.createElement('div');card.className='item';
  const name=document.createElement('strong');name.textContent=p.name;
  const count=document.createElement('small');count.textContent=p.completed_count+'/'+p.task_count+' tasks completed';
  const actions=document.createElement('div');actions.className='actions';
  actions.append(button('Rename',async()=>{const n=prompt('Rename project',p.name);if(n?.trim()){await api('projects/'+p.id,'PUT',{name:n});await refresh()}}),
   button('Delete',async()=>{if(confirm('Delete project and all tasks?')){await api('projects/'+p.id,'DELETE');await refresh()}},'danger'));
  card.append(name,count,actions);el('projects').append(card);
 }
 if(projects.some(p=>String(p.id)===previous))el('project').value=previous;
 if(projects.some(p=>String(p.id)===filter))el('filterProject').value=filter;
 el('saveTask').disabled=!projects.length;
 const done=tasks.filter(t=>t.status==='Completed').length;
 const stats=[['Total tasks',tasks.length],['Completed',done],['In progress',tasks.filter(t=>t.status==='In progress').length],['Completion rate',tasks.length?Math.round(100*done/tasks.length)+'%':'0%']];
 el('stats').replaceChildren();for(const [label,num] of stats){let card=document.createElement('div');card.className='stat';let s=document.createElement('span');s.textContent=label;let strong=document.createElement('strong');strong.textContent=num;card.append(s,strong);el('stats').append(card)}
 drawTasks();
}
function drawTasks(){
 const q=el('search').value.toLowerCase().trim(),status=el('filterStatus').value,priority=el('filterPriority').value,project=el('filterProject').value;
 const visible=tasks.filter(t=>(t.title.toLowerCase().includes(q)||t.project.toLowerCase().includes(q))&&(!status||t.status===status)&&(!priority||t.priority===priority)&&(!project||String(t.project_id)===project));
 el('resultCount').textContent=visible.length+' shown';el('tasks').replaceChildren();
 for(const t of visible){
  const card=document.createElement('div');card.className='item';const title=document.createElement('strong');title.textContent=t.title;
  const meta=document.createElement('small');meta.textContent=t.project+(t.due?' · Due '+t.due:'');
  const badges=document.createElement('div');badges.className='badges';
  for(const v of [t.priority,t.status]){let badge=document.createElement('span');badge.className='badge '+v;badge.textContent=v;badges.append(badge)}
  const actions=document.createElement('div');actions.className='actions';actions.append(button('Edit',()=>{
   editing=t.id;for(const key of ['title','priority','status','due'])el(key).value=t[key];el('project').value=t.project_id;el('saveTask').textContent='Save changes';el('title').focus();
  }),button('Delete',async()=>{if(confirm('Delete task?')){await api('tasks/'+t.id,'DELETE');await refresh()}},'danger'));
  card.append(title,meta,badges,actions);el('tasks').append(card);
 }
 if(!visible.length){let empty=document.createElement('div');empty.className='empty';empty.textContent=tasks.length?'No matching tasks.':'Create a project and add your first task.';el('tasks').append(empty)}
}
function reset(){editing=null;el('taskForm').reset();el('saveTask').textContent='Add task'}
el('login').addEventListener('submit',handle(async()=>{const result=await api('login','POST',{email:el('email').value,password:el('password').value});csrf=result.csrf;await refresh()}));
el('register').addEventListener('click',handle(async()=>{const result=await api('register','POST',{email:el('email').value,password:el('password').value});csrf=result.csrf;await refresh()}));
el('logout').addEventListener('click',handle(async()=>{await api('logout','POST');csrf='';projects=[];tasks=[];reset();show(false);el('account').textContent=''}));
el('projectForm').addEventListener('submit',handle(async()=>{await api('projects','POST',{name:el('projectName').value});el('projectName').value='';await refresh()}));
el('taskForm').addEventListener('submit',handle(async()=>{await api(editing?'tasks/'+editing:'tasks',editing?'PUT':'POST',{project_id:Number(el('project').value),title:el('title').value,priority:el('priority').value,status:el('status').value,due:el('due').value});reset();await refresh()}));
el('cancelEdit').addEventListener('click',reset);
for(const id of ['search','filterStatus','filterPriority','filterProject'])el(id).addEventListener('input',drawTasks);
el('today').textContent=new Intl.DateTimeFormat('en-IN',{dateStyle:'medium'}).format(new Date());refresh().catch(()=>show(false));
