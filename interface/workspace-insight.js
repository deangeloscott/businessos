/* Native activity and reusable references. Display never controls native execution. */
window.auraInsight=(()=>{
  let chatKey='';
  let pending='',loaded='',loadedAt=0,data=null,mode='',limit=40,owner='',selectedRequest='',shownRequest='',paintKey='',memoryKey='';
  // Steps the person opened or closed themselves stay that way; the rest follow the view (Full opens all, a running
  // reply opens its newest step).
  const userOpen=new Set(),userClosed=new Set();
  const scope=()=>JSON.stringify([state.data?.workspace,state.business,state.chatMeta?.id]);
  const liveHere=()=>Boolean(state.busy&&state.liveJob&&state.liveJob.chat_id===state.chatMeta?.id);
  function view(){return owner?'full':mode||state.data?.profile?.activity_view||'highlights';}
  /* A reply's steps sit inside that reply: an earlier reply's open at its top, a running reply's just above the reply
     being written. The delegated work they started follows them. */
  function place(){
    const host=$('#native-activity');if(!host||typeof host.after!=='function')return;  // a page without these (a test's stand-in) keeps them where they are
    const slot=selectedRequest?document.querySelector(`.reply-steps[data-steps-for="${CSS.escape(selectedRequest)}"]`):null;
    if(slot){if(host.parentElement!==slot)slot.append(host);}
    else{const anchor=$('#live-reply');if(anchor&&host.nextElementSibling!==anchor)anchor.before(host);}
    const delegated=$('#delegated-work');if(delegated&&host.nextElementSibling!==delegated)host.after(delegated);
    document.querySelectorAll('[data-request-activity]').forEach(b=>{const on=!!slot&&b.dataset.requestActivity===selectedRequest;
      b.textContent=on?'Hide steps':'Show steps';b.setAttribute('aria-expanded',String(on));});
  }
  function paint(){
    const host=$('#native-activity');if(!host)return;
    const live=liveHere()&&!selectedRequest;
    const fallback=live?(state.liveJob.activity||[]).filter(r=>r.text!==state.liveJob.progress).map((r,i)=>({id:'progress-'+i,kind:'commentary',title:r.text,owner:'',text:'',at:r.at})):[];
    const v=view(),rows=(data?.items?.length?data.items:fallback).filter(r=>(!owner||r.owner===owner)&&(v==='full'||r.kind==='plan'||r.kind==='file'||r.kind==='delegation'||['error','failed','errored'].includes(r.status)||r.kind==='commentary'||(r.kind==='thinking'&&r.has_detail)));
    const children=state.liveJob?.chat_id===state.chatMeta?.id?state.liveJob?.subagents:state.chatMeta?.subagents;
    const names=new Map((children||[]).flatMap(c=>[[c.id,c.name],...(c.native_id?[[c.native_id,c.name]]:[])]));
    const shown=v==='highlights'?rows.slice(-6):rows.slice(-limit),newest=shown.at(-1)?.id;
    const open=r=>!userClosed.has(r.id)&&(userOpen.has(r.id)||r.kind==='plan'||v==='full'||(live&&r.id===newest));
    const body=r=>(r.input?'Input\n'+r.input+'\n\n':'')+(r.text||'');
    const signature=JSON.stringify([scope(),v,shown,owner,limit,data?.truncated,data?.expired,shownRequest,live,[...userOpen],[...userClosed]]);if(signature===paintKey)return;paintKey=signature;
    // Steps arrive after the conversation has kept itself at the bottom; a running reply's keep it there too.
    const scroller=$('#conversation'),following=live&&scroller&&scroller.scrollHeight-scroller.clientHeight-scroller.scrollTop<48;
    host.hidden=!state.chatMeta||!shownRequest;
    const all=data?.items||[],failed=all.filter(r=>['error','failed','errored'].includes(r.status)).length,last=all.at(-1);
    host.innerHTML=`<div class="activity-heading"><span>${live?'Request running':'Steps'}${failed?' · '+failed+' failed step'+(failed===1?'':'s'):''}</span><label><span class="sr-only">Activity detail</span><select id="activity-view"><option value="highlights" ${v==='highlights'?'selected':''}>Highlights</option><option value="full" ${v==='full'?'selected':''}>Full</option><option value="off" ${v==='off'?'selected':''}>Off</option></select></label></div>${v==='off'?'':`<details class="small-note"><summary>About these steps</summary><p>${live&&last?.at?'Last reported activity: '+esc(new Date(last.at*1000).toLocaleTimeString())+'. ':''}Events and thinking summaries shared by your AI app.${failed&&live?' A failed step does not mean the request stopped.':''} Full shows all retained events; native history may contain more.</p></details>${owner?'<button class="text-button" type="button" data-activity-all>← All activity</button>':''}<div class="native-activity-list">${shown.map(r=>`<details data-activity-id="${esc(r.id)}" ${open(r)?'open':''} ${r.has_detail&&(!body(r)||r.text_truncated)?'data-needs="1"':''}><summary><span>${r.owner?esc(names.get(r.owner)||'Subagent')+' · ':''}${esc(r.title)}${r.kind==='thinking'&&r.text?`<span class="step-preview"> · ${esc(String(r.text).replace(/\s+/g,' ').replace(/[*_`#]/g,'').trim().slice(0,240))}</span>`:''}</span>${r.status?`<small>${esc(human(r.status))}</small>`:''}</summary>${r.has_detail?`<pre data-activity-detail="${esc(r.id)}">${esc(body(r)||'Open to load details.')}</pre>${r.text_truncated?'<button type="button" class="text-button" data-activity-full>Show all</button>':''}`:''}${r.truncated?'<p class="small-note">Showing an excerpt. Full output remains in the native app.</p>':''}</details>`).join('')}</div>${v==='full'&&rows.length>limit?'<button type="button" class="text-button" data-activity-more>Show earlier activity</button>':''}${data?.expired?'<p class="small-note">These activity details are no longer saved in AURA. Earlier history remains in your AI app.</p>':''}${data?.truncated?'<p class="small-note">Showing recent activity. Older details remain in your AI app.</p>':''}`}`;
    if(following)scroller.scrollTop=scroller.scrollHeight;
    host.querySelectorAll('details[data-activity-id]').forEach(el=>el.addEventListener('toggle',()=>{if(el.open&&el.dataset.needs&&!el.querySelector('[data-activity-full]'))attempt(()=>detail(el));}));
    // A click on a step's title is the person's choice for that step, kept while this reply's steps are shown.
    host.onclick=e=>{const s=e.target.closest('summary');if(s){const d=s.parentElement,id=d.dataset.activityId;if(d.open){userClosed.add(id);userOpen.delete(id);}else{userOpen.add(id);userClosed.delete(id);}}
      const full=e.target.closest('[data-activity-full]');if(full){full.remove();attempt(()=>detail(full.closest('details')||host));}};
    $('#activity-view').onchange=()=>attempt(async()=>{
      const chosen=$('#activity-view').value,prior=view(),key=scope();owner='';mode=chosen;userOpen.clear();userClosed.clear();paint();renderDelegationVisibility();
      try{const profile=await api('/api/profile',{activity_view:chosen});if(key===scope())state.data.profile=profile;}
      catch(error){mode=prior;paint();renderDelegationVisibility();throw error;}
      render();
    });
  }
  async function detail(el){
    const key=scope(),request=loaded.split('|').at(-1),ident=el.dataset.activityId,revision=data?.revision;if(!request||!ident||!el.open||el.dataset.loaded===String(revision))return;
    const result=await api('/api/chat/activity?'+new URLSearchParams({business:state.business,chat_id:state.chatMeta.id,request,item:ident}));
    if(key!==scope()||!el.isConnected||data?.revision!==revision||loaded.split('|').at(-1)!==request)return;const pre=el.querySelector('pre');if(pre)pre.textContent=(result.input?'Input\n'+result.input+'\n\n':'')+(result.text||'');el.dataset.loaded=String(revision);
  }
  function renderDelegationVisibility(){window.auraWork?.renderDelegation();if($('#delegated-work')&&view()==='off')$('#delegated-work').hidden=true;}
  function render(){
    const key=scope();if(chatKey!==key){chatKey=key;selectedRequest='';if($('#memory-feedback'))$('#memory-feedback').hidden=true;}
    // Shown: the reply the person opened, or the running one. A finished reply's steps fold into its "Show steps".
    const request=selectedRequest||(liveHere()?state.liveJob?.trace_id||'live':'');
    if(request!==shownRequest){shownRequest=request;userOpen.clear();userClosed.clear();data=null;loaded='';paintKey='';}
    if(!loaded.startsWith(key+'|')){data=null;owner='';limit=40;paintKey='';loaded='';}
    place();paint();renderDelegationVisibility();
    if(view()==='off'||!request||request==='live')return;
    const id=key+'|'+request;if(pending===id||loaded===id&&(!state.busy||Date.now()-loadedAt<2000))return;
    pending=id;
    api('/api/chat/activity?'+new URLSearchParams({business:state.business,chat_id:state.chatMeta.id,request,texts:'1',after:loaded===id?String(data?.revision||''):''})).then(result=>{
      if(key!==scope()||pending!==id)return;if(!result.unchanged)data=result;loaded=id;loadedAt=Date.now();paint();
    }).catch(()=>{/* Activity retrieval never interrupts work or approvals. */}).finally(()=>{if(pending===id)pending='';});
  }
  async function memory(){
    const key=scope(),job=state.liveJob;if(!$('#memory-feedback')||!job||job.chat_id!==state.chatMeta?.id||job.status==='working'||Date.now()/1000-job.updated>600)return;
    const id=key+'|'+job.id;if(memoryKey===id)return;memoryKey=id;
    const [result,collections]=await Promise.all([api('/api/memory-feedback?'+new URLSearchParams({business:state.business,since:job.created})),api('/api/collections?'+new URLSearchParams({business:state.business})).catch(()=>({items:[]}))]);if(key!==scope())return;
    // Results the AI saved or checked during this reply appear as cards that open the result.
    const checked=(collections.items||[]).filter(c=>c.latest_check&&Date.parse(c.latest_check.at)/1000>=job.created-5).slice(-3);
    const host=$('#memory-feedback');host.hidden=!result.items.length&&!checked.length;
    host.innerHTML=checked.map(c=>{const k=c.latest_check,changes=k.change_count?k.change_count+' change'+(k.change_count===1?'':'s'):k.no_change_verified?'No changes':'Saved';
      return `<button type="button" class="result-card" data-result-collection="${esc(c.id)}"><span class="result-card-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16M4 12h16M4 19h10"/></svg></span><span class="result-card-text"><strong>${esc(c.name)}</strong><small>${esc(c.current_count)} result${c.current_count===1?'':'s'} · ${esc(changes)}${k.coverage?.status&&k.coverage.status!=='complete'&&k.coverage.status!=='unknown'?' · '+esc(k.coverage.status==='partial'?'partly checked':'check failed'):''}</small></span><span class="result-card-open">Open</span></button>`;}).join('')+result.items.map(r=>`<div class="memory-feedback-row" data-memory-id="${esc(r.id)}"><span>Remembered for next time: <strong>${esc(r.label)}</strong></span><div class="inline-actions"><button class="text-button" data-memory-action="keep">Keep</button><button class="text-button" data-memory-edit="${esc(r.object_ref)}">Edit</button><button class="text-button" data-memory-action="undo">Undo</button></div></div>`).join('');
  }
  async function editMemory(ref){
    const key=scope();await refresh(true);if(key!==scope())return;
    const record=state.data.records.find(r=>r.ref===ref);if(!record){notice('This memory is no longer available.',true);return;}
    details('Correct saved memory',`<p><strong>${esc(record.title)}</strong></p><p class="small-note">Your AI will read the current record and apply your correction.</p><form id="memory-correction" class="form-grid"><label>What should change?<textarea name="correction" rows="4" required></textarea></label><div class="inline-actions"><button class="primary">Apply correction</button><button type="button" class="text-button" data-close="detail">Cancel</button></div></form>`);
    $('#memory-correction textarea').focus();  // the one thing to do here, so the keyboard starts in it
    $('#memory-correction').onsubmit=e=>{e.preventDefault();attempt(async()=>{
      if(key!==scope())return;const correction=new FormData(e.target).get('correction').trim();if(!correction)return;
      $('#detail').close();await submitRequest(`Correct the saved workspace memory "${record.title}" (${ref}). Read its current record at ${record.path}. Apply this correction through the existing AURA memory helper, preserve unrelated fields, and verify the save.\n\nUser correction:\n${correction}`);
    });};
  }
  // open: shown as a plain section (a form field) rather than a collapsed toggle.
  function references(host,initial=[],{open=false,title='Saved context',hint='Reuse files, memory, goals, or guidance when relevant.'}={}){
    if(!host)return;
    let selected=initial.map(r=>({...r})),ticket=0,timer,edits=0;const key=JSON.stringify([state.data?.workspace,state.business]);
    const inner=`<p class="small-note">${esc(hint)}</p><div data-reference-selected></div><label><span class="sr-only">Find context</span><input type="search" data-reference-search placeholder="Search files, goals, notes…"></label><div data-reference-found></div>`;
    host.innerHTML=open?`<section class="saved-context open"><p class="saved-context-title">${esc(title)} <span data-reference-count></span></p>${inner}</section>`:`<details class="saved-context"><summary>${esc(title)} <span data-reference-count></span></summary>${inner}</details>`;
    const alive=()=>host.isConnected&&key===JSON.stringify([state.data?.workspace,state.business]);
    const paint=()=>{host.querySelector('[data-reference-count]').textContent=selected.length?`(${selected.length})`:'';host.querySelector('[data-reference-selected]').innerHTML=selected.map((r,i)=>`<div class="reference-item"><span>${esc(r.label||r.id)}</span><button type="button" class="text-button" data-reference-remove="${i}" aria-label="Remove ${esc(r.label||r.id)}">×</button></div>`).join('');};paint();
    host._references=()=>selected.map(r=>Object.fromEntries(Object.entries(r).filter(([k])=>['kind','id','variant','request_id'].includes(k))));
    host.onclick=e=>{const b=e.target.closest('[data-reference-remove]');if(b){edits++;selected.splice(Number(b.dataset.referenceRemove),1);paint();}};
    const input=host.querySelector('[data-reference-search]');
    input.oninput=()=>{clearTimeout(timer);const request=++ticket;timer=setTimeout(()=>attempt(async()=>{
      const result=await api('/api/context?'+new URLSearchParams({business:state.business,q:input.value,limit:12}));if(!alive()||request!==ticket)return;
      const list=host.querySelector('[data-reference-found]'),items=result.items.filter(r=>r.kind!=='assistant');
      list.innerHTML=items.map((r,i)=>`<button type="button" class="row" data-reference-pick="${i}"><span>${esc(r.label)}<small class="row-meta">${esc(human(r.kind))}${r.app?' · '+esc(r.app):''}</small></span></button>`).join('')||'<p class="small-note">No matching context.</p>';
      list.onclick=e=>{const button=e.target.closest('[data-reference-pick]');if(!button)return;const r=items[Number(button.dataset.referencePick)];if(selected.length>=12){notice('Choose up to 12 references.',true);return;}if(!selected.some(s=>JSON.stringify([s.kind,s.id,s.variant,s.request_id])===JSON.stringify([r.kind,r.id,r.variant,r.request_id])))selected.push(r);edits++;paint();input.value='';list.innerHTML='';};
    }),180);};
    if(selected.length)api('/api/context/resolve',{business:state.business,references:host._references()}).then(r=>{if(alive()&&!edits){selected=r.references;paint();}}).catch(()=>{});
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-activity-more],[data-activity-all],[data-child-activity],[data-memory-action],[data-memory-edit],[data-request-activity],[data-result-collection]');if(!b)return;
    if(b.dataset.requestActivity){selectedRequest=selectedRequest===b.dataset.requestActivity?'':b.dataset.requestActivity;render();}
    if(b.hasAttribute('data-activity-more')){limit+=40;paint();}
    if(b.hasAttribute('data-activity-all')){owner='';paint();}
    if(b.dataset.childActivity){owner=b.dataset.childActivity;paint();$('#native-activity').scrollIntoView({block:'nearest'});}
    if(b.dataset.memoryEdit)attempt(()=>editMemory(b.dataset.memoryEdit));
    if(b.dataset.resultCollection){attempt(()=>window.auraProjects.openCollection(b.dataset.resultCollection));return;}
    if(b.dataset.memoryAction)attempt(async()=>{b.disabled=true;const row=b.closest('[data-memory-id]');try{await api('/api/memory-feedback',{business:state.business,id:row.dataset.memoryId,action:b.dataset.memoryAction});row.remove();if(!$('#memory-feedback').children.length)$('#memory-feedback').hidden=true;if(b.dataset.memoryAction==='undo')await refresh(true);}finally{if(b.isConnected)b.disabled=false;}});
  });
  return {render,memory,references,view};
})();

queueMicrotask(()=>{window.auraInsight.render();window.auraInsight.memory().catch(()=>{});});
