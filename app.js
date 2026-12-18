
const labels={ALL:'All',AUTO_SEND:'Auto-send',DRAFT_FOR_REVIEW:'Review',ESCALATE_HUMAN:'Escalate',NO_REPLY:'No reply'}
const el=id=>document.getElementById(id)
let active='ALL'
function element(tag,text,cls=''){
 const node=document.createElement(tag)
 node.textContent=text
 node.className=cls
 return node
}
Promise.all([fetch('./results.json').then(r=>r.json()),fetch('./health').then(r=>r.text())]).then(([rows,source])=>{
 function render(){
  const matches=rows.filter(m=>(active==='ALL'||m.route===active)&&
   [m.id,m.case_id,m.reason].join(' ').toLowerCase().includes(el('search').value.toLowerCase()))
  el('status').textContent=matches.length+' messages · '+new Set(matches.map(m=>m.case_id)).size+' cases · '+source
  el('list').replaceChildren()
  for(const m of matches){
   const d=element('details',''),s=element('summary','')
   s.append(element('code',m.id),element('code',m.ticket_found?m.case_id:'—'),element('b',labels[m.route],m.route),element('span',m.reason))
   const a=element('article','')
   a.append(element('p',m.draft_reply||'No reply drafted.'),element('small','Validator · '+m.validator_result+(m.secure_handling?'   /   Secure handling required':'')))
   d.append(s,a)
   el('list').append(d)
  }
  document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.value===active))
 }
 for(const [key,label] of Object.entries(labels)){
  const b=element('button',label+'  '+rows.filter(m=>key==='ALL'||m.route===key).length)
  b.value=key
  b.onclick=()=>{active=key;render()}
  el('filters').insertBefore(b,el('search'))
 }
 el('search').oninput=render
 render()
}).catch(()=>el('status').textContent='Could not load decisions. Reload to retry.')
