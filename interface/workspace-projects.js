/* Shared project resources and maintained results. Native apps own scheduled work. */
window.auraProjects=(()=>{
  let ticket=0,current=null,selection=null,parentProject='',timer;
  const scope=()=>JSON.stringify([state.business,state.data?.workspace]);
  function panelRequest(){
    const id=++ticket,panel=state.fileDetailTicket,wasOpen=$('#detail').open;
    return ()=>id===ticket&&panel===state.fileDetailTicket&&(!wasOpen||$('#detail').open);
  }
  const url=(route,values={})=>route+'?'+new URLSearchParams({business:state.business,...values});
  const label=kind=>({asset:'File',record:'Knowledge',goal:'Goal',file:'File',task:'Scheduled task',collection:'Saved results',result:'Chat result',library:'Library'})[kind]||human(kind);
  function usedBy(files){
    if(!files?.length)return '';
    return `<h3 class="finding-heading">Used in</h3>${files.map(f=>`<button type="button" class="row" data-record="${esc(f.id)}"><span class="row-text"><span class="row-title">${esc(f.title)}</span><small class="row-meta">File</small></span><span class="arrow" aria-hidden="true">→</span></button>`).join('')}`;
  }
  async function refreshSavedWork(key){
    invalidateReads();await refresh(true,true);if(key!==scope())return;
    if(state.view==='files'){const data=await cachedApi(url('/api/files'));if(key!==scope())return;state.files=data.items;state.fileProjects=data.projects||[];renderFiles();}
  }
  function checked(check){
    if(!check)return '<span class="small-note">No check recorded yet</span>';
    const c=check.coverage,status=c.status==='complete'?'Checked':c.status==='partial'?'Partly checked':c.status==='failed'?'Check failed':'Check recorded';
    return `<span class="result-coverage ${['partial','failed'].includes(c.status)?'needs-review':''}">${esc(status)}${c.expected?` · ${c.places_checked??c.checked} of ${c.expected} sources${c.pages_read?` · ${c.pages_read} ${c.pages_read===1?'page':'pages'} read`:''}`:c.checked?` · ${c.checked} source${c.checked===1?'':'s'}`:''} · ${esc(stamp(check.at))}</span>${check.no_change_verified?'<p class="small-note">No material changes reported.</p>':''}${c.failed?.length||c.missing?.length?`<details class="result-source-status"><summary>Sources needing another check</summary><p>${esc([...new Set([...(c.failed||[]),...(c.missing||[])])].join(', '))}</p></details>`:''}`;
  }
  async function project(id){
    const key=scope(),valid=panelRequest();
    const [data,collections,files]=await Promise.all([api(url('/api/project-resources',{id})),api(url('/api/collections',{project:id})),api(url('/api/files',{project:id,limit:50}))]);
    if(key!==scope()||!valid())return;
    parentProject=data.project.id;current=null;
    const resources=data.items.filter(r=>r.kind!=='collection'),folder=data.project.folder,name=data.project.name;
    // A project is its chats, files, results and the context every chat starts with; each gets a section, with its action beside it.
    const chats=(state.chatList||[]).filter(c=>!c.archived&&c.project===name);
    const refs=data.project.context_refs||(state.projects||[]).find(p=>p.id===id)?.context_refs||[];
    let always=[];if(refs.length){try{always=(await api('/api/context/resolve',{business:state.business,references:refs})).references||[];}catch{always=refs;}if(key!==scope()||!valid())return;}
    const row=(attrs,title,meta,extra='')=>`<button type="button" class="row" ${attrs}><span class="row-text"><span class="row-title">${extra}${esc(title)}</span>${meta?`<span class="row-meta">${esc(meta)}</span>`:''}</span><span class="arrow" aria-hidden="true">→</span></button>`;
    const head=(title,action='')=>`<div class="section-head"><h3>${title}</h3>${action}</div>`;
    const projectFiles=files.items.filter(f=>!f.collection_id);
    details(name,`${data.project.description?`<p>${esc(data.project.description)}</p>`:''}
      <div class="project-work-actions"><button type="button" class="primary" data-project-new-chat="${esc(name)}">New chat</button><button type="button" class="secondary" data-project-add="${esc(id)}">Add existing work</button><button type="button" class="text-button" data-project-edit="${esc(name)}">Edit project</button>${folder?`<button type="button" class="text-button" data-project-open="${esc(name)}">Open folder</button>`:''}</div>
      <div id="project-add-context" hidden></div>
      ${projectOutline(data.project,collections.items,row,id)}
      <section class="project-resource-group">${head('Chats')}${chats.slice(0,6).map(c=>row(`data-chat="${esc(c.id)}"`,c.title||'New chat',appName(c.agent)+' · '+chatDate(c.updated))).join('')||'<p class="small-note">No chats yet. New chat starts one with this project’s context.</p>'}${chats.length>6?`<p class="small-note">${chats.length-6} more in the sidebar under ${esc(name)}.</p>`:''}</section>
      <section class="project-resource-group">${head('What’s running')}<div id="project-running"><p class="small-note">Reading scheduled work…</p></div></section>
      <section class="project-resource-group">${head(data.project.outline?.sections?.length?'Other saved results':'Saved results',`${!data.project.outline?.sections?.length&&collections.items.length>1?`<button type="button" class="text-button" data-project-outline="${esc(id)}">Arrange in sections</button>`:''}<button type="button" class="text-button" data-create-collection="${esc(id)}">New collection</button>`)}${collections.items.filter(c=>!(data.project.outline?.sections||[]).some(x=>x.refs.includes(c.id))).map(c=>collectionRow(c,row,id)).join('')||`<p class="small-note">${data.project.outline?.sections?.length?'Every collection here has a place in the overview.':'Keep a useful list current, or collect dated reports here.'}</p>`}</section>
      <section class="project-resource-group">${head('Files')}${projectFiles.map(f=>row(`data-file="${esc(f.path)}"`,f.name,f.location_name||'Workspace')).join('')||'<p class="small-note">Files your AI saves in this project’s chats appear here.</p>'}${files.total>files.items.length?'<p class="small-note">Open Files and choose this project to see more.</p>':''}</section>
      <section class="project-resource-group">${head('Always include',`<button type="button" class="text-button" data-project-edit="${esc(name)}">Change</button>`)}${always.length?`<ul class="project-always">${always.map(r=>`<li>${esc(r.label||r.id)} <span class="muted">· ${esc(label(r.kind))}</span></li>`).join('')}</ul>`:'<p class="small-note">Nothing yet. Choose files, goals or notes that every chat here should start with.</p>'}</section>
      ${resources.length?`<section class="project-resource-group">${head('Linked work')}${resources.map((r,i)=>`<div class="project-linked-row">${row(`data-project-resource="${i}"`,r.label,label(r.kind)+(r.available===false?' · Unavailable':''))}<button type="button" class="icon-button" data-project-unlink="${i}" aria-label="Remove ${esc(r.label)} from project" title="Remove from project">×</button></div>`).join('')}</section>`:''}`,'context');
    window.auraViews.running($('#project-running'),{project:id});
    $('#detail-content').querySelectorAll('[data-project-outline]').forEach(b=>b.onclick=()=>editProjectOutline(data.project,collections.items));
    $('#detail-content').querySelectorAll('[data-project-resource]').forEach(b=>b.onclick=()=>attempt(async()=>{
      const ref=resources[Number(b.dataset.projectResource)];if(key!==scope())return;
      if(['record','asset'].includes(ref.kind))recordDetails(ref.id);
      else if(ref.kind==='goal')await window.auraCompose.openGoal(ref.id);
      else if(ref.kind==='file')await openFileWorkspace(ref.id);
      else if(ref.kind==='task')await scheduleDetails(ref.id);
      else if(ref.kind==='result')await openShellChat(ref.id);
      else if(ref.kind==='library')await openLibrary(ref.id,ref.variant||'');
    }));
    $('#detail-content').querySelectorAll('[data-project-unlink]').forEach(b=>b.onclick=()=>attempt(async()=>{await api('/api/project-resources',{business:state.business,id,action:'unlink',reference:resources[Number(b.dataset.projectUnlink)]});if(key===scope())await project(id);}));
    const add=$('[data-project-add]');if(add)add.onclick=()=>{
      const host=$('#project-add-context');host.hidden=!host.hidden;if(host.hidden)return;
      window.auraInsight.references(host,[]);host.insertAdjacentHTML('beforeend','<button type="button" class="secondary" id="save-project-resources">Add to project</button>');
      $('#save-project-resources').onclick=()=>attempt(async()=>{const refs=host._references();for(const ref of refs){if(key!==scope())return;await api('/api/project-resources',{business:state.business,id,action:'link',reference:ref});}if(key===scope())await project(id);});
    };
  }
  /* A project's overview, edited the way a collection's outline is: sections in reading order, each with a short
     introduction and the collections it holds. A collection sits in one section at a time. */
  function editProjectOutline(p,items){
    const key=scope(),sections=(p.outline?.sections||[]).map(x=>({...x,refs:[...x.refs]})),names=new Map(items.map(c=>[c.id,c.name]));
    const fields=()=>sections.map((x,i)=>`<fieldset class="outline-edit" data-section="${i}"><legend>Section ${i+1}</legend><label>Name<input data-field="name" value="${esc(x.name)}" maxlength="120" required></label><label>Introduction<textarea data-field="intro" rows="2" maxlength="2000">${esc(x.intro||'')}</textarea></label><div class="outline-collections">${items.map(c=>`<label class="check-label"><input type="checkbox" data-collection-ref="${esc(c.id)}" ${x.refs.includes(c.id)?'checked':''}><span>${esc(c.name)}</span></label>`).join('')}</div><div class="inline-actions"><button type="button" class="text-button" data-move="-1" ${i?'':'disabled'}>Move up</button><button type="button" class="text-button" data-move="1" ${i<sections.length-1?'':'disabled'}>Move down</button><button type="button" class="text-button" data-remove>Remove section</button></div></fieldset>`).join('');
    details('Edit overview',`<button class="text-button" data-open-project="${esc(p.id)}">← Back to project</button><form id="project-outline-form" class="form-grid"><p class="small-note">Group this project’s collections into sections in the order you’d read them. Collections left out are listed after the sections.</p><label>Overview<textarea name="overview" rows="3" maxlength="2000">${esc(p.outline?.overview||'')}</textarea></label><div id="project-outline-sections">${fields()}</div><button type="button" class="secondary compact" id="add-project-section">Add section</button><div class="inline-actions"><button class="primary">Save</button><button type="button" class="text-button" data-open-project="${esc(p.id)}">Cancel</button></div></form>`,'context');
    const host=$('#project-outline-sections');
    const keep=()=>host.querySelectorAll('[data-section]').forEach(el=>{const x=sections[Number(el.dataset.section)];x.name=el.querySelector('[data-field="name"]').value;x.intro=el.querySelector('[data-field="intro"]').value;x.refs=[...el.querySelectorAll('[data-collection-ref]:checked')].map(b=>b.dataset.collectionRef);});
    host.onchange=e=>{const box=e.target.closest('[data-collection-ref]');if(!box?.checked)return;
      // Ticking a collection in one section takes it out of the others.
      host.querySelectorAll(`[data-collection-ref="${CSS.escape(box.dataset.collectionRef)}"]`).forEach(other=>{if(other!==box)other.checked=false;});};
    host.onclick=e=>{const b=e.target.closest('button');if(!b)return;keep();const i=Number(b.closest('[data-section]').dataset.section);
      if(b.dataset.move){const j=i+Number(b.dataset.move);[sections[i],sections[j]]=[sections[j],sections[i]];}else if(b.hasAttribute('data-remove'))sections.splice(i,1);host.innerHTML=fields();};
    $('#add-project-section').onclick=()=>{keep();sections.push({name:'',intro:'',refs:[]});host.innerHTML=fields();host.querySelector('[data-section]:last-child [data-field="name"]')?.focus();};
    $('#project-outline-form').onsubmit=e=>{e.preventDefault();keep();attempt(async()=>{
      const overview=e.target.elements.overview.value,outline=sections.length||overview.trim()?{overview,sections:sections.map(x=>({name:x.name.trim(),intro:x.intro||'',refs:x.refs.filter(r=>names.has(r))}))}:null;
      const result=await api('/api/projects',{business:state.business,action:'edit',name:p.name,revision:p.revision,outline});
      if(key!==scope())return;state.projects=result.projects;await project(p.id);});};
  }
  /* A collection as one row: what it holds and how often it should be checked. */
  function collectionRow(c,row,projectId){
    const held=c.unavailable?'Unavailable':c.mode==='series'?'Dated reports':([c.findings?`${c.findings} ${c.findings===1?'finding':'findings'}`:'',c.current_count?`${c.current_count} ${c.current_count===1?'result':'results'}`:''].filter(Boolean).join(' · ')||'Empty so far')+(c.cadence?` · check ${c.cadence.every==='day'?'daily':c.cadence.every+'ly'}`:'');
    return row(`data-collection="${esc(c.id)}" data-collection-project="${esc(projectId)}"`,c.name,held,collectionUpdated(c.id)?'<span class="chat-indicator ready" aria-label="New changes"></span>':'');
  }
  /* A project's own outline: its collections grouped in reading order, the same way a collection groups its findings. */
  function projectOutline(p,items,row,projectId){
    const sections=p.outline?.sections||[];if(!sections.length)return '';
    const byId=new Map(items.map(c=>[c.id,c]));
    return `<section class="project-resource-group collection-outline"><div class="section-head"><h3>Overview</h3>${p.outline.updated_at?`<small class="muted">Updated ${esc(stamp(p.outline.updated_at))}</small>`:''}<button type="button" class="text-button" data-project-outline="${esc(projectId)}">Edit overview</button></div>${p.outline.overview?`<p>${esc(p.outline.overview)}</p>`:''}${sections.map(x=>{const held=x.refs.map(r=>byId.get(r)).filter(Boolean);return `<details class="outline-section" open><summary><strong>${esc(x.name)}</strong><small>${held.length} ${held.length===1?'collection':'collections'}</small></summary>${x.intro?`<p class="outline-intro">${esc(x.intro)}</p>`:''}${held.map(c=>collectionRow(c,row,projectId)).join('')}</details>`;}).join('')}</section>`;
  }
  /* Where a result came from, said the same way everywhere: your correction, its sources and when they were checked, or no source. */
  function provenance(r){
    if(r.source_count===undefined&&!r.corrected)return '';
    const chips=[];if(r.corrected)chips.push('<span class="source-chip yours">Your correction</span>');
    if(r.source_count)chips.push(`<span class="source-chip">${r.source_count} source${r.source_count===1?'':'s'}${r.checked_at?' · checked '+esc(stamp(r.checked_at)):''}</span>`);
    else if(!r.corrected)chips.push('<span class="source-chip missing">No source</span>');
    return `<p class="provenance">${chips.join('')}</p>`;
  }
  /* Findings: what a watch's results add up to, with their status and evidence, said the same way everywhere. */
  const findingLabel=(status,due)=>status==='contradicted'?['Challenged','challenged']:due?['Needs review','review']:({supported:['Supported',''],active:['Supported',''],candidate:['Unverified','unverified'],stale:['Out of date','review'],superseded:['Replaced','unverified'],archived:['Archived','unverified']})[status]||[human(status||'unknown'),'unverified'];
  const KINDS={basics:'Basics',open_question:'Open question'};
  const kindChip=kind=>KINDS[kind]?`<span class="source-chip kind">${KINDS[kind]}</span>`:'';
  function findingRow(f){
    const [label,cls]=findingLabel(f.status,f.needs_review),e=f.evidence||{};
    const parts=[e.supports?`${e.supports} supporting`:'',e.extends?`${e.extends} extending`:'',e.contradicts?`${e.contradicts} challenging`:''].filter(Boolean);
    return `<button type="button" class="row finding-row" data-finding="${esc(f.id)}"><span class="row-text"><strong class="row-title">${esc(f.title||f.statement)}</strong><small class="row-meta">${kindChip(f.kind)}<span class="source-chip ${cls}">${esc(label)}</span><span>${esc(parts.join(' · ')||'No evidence linked')}${f.supersedes?' · Replaces an earlier finding':''}${f.updated_at?' · '+esc(stamp(f.updated_at)):''}</span></small></span></button>`;
  }
  function outlineMarkup(d){
    const sections=d.outline?.sections||[];if(!sections.length&&!d.documents?.length)return '';
    const findings=new Map((d.findings||[]).map(f=>[f.id,f])),items=new Map(Object.entries(d.outline_results||{}));
    const result=i=>`<button type="button" class="row" data-open-item="${esc(i.item)}" data-item-collection="${esc(i.collection_id)}"><span class="row-text"><span class="row-title">${esc(i.title)}</span><small class="row-meta">${i.collection?'From '+esc(i.collection):'Result'}</small></span><span class="arrow" aria-hidden="true">→</span></button>`;
    const docs=d.documents?.length?`<section class="collection-documents"><div class="mini-heading"><h3>Documents</h3></div>${d.documents.map(doc=>`<button type="button" class="row" data-record="${esc(doc.id)}"><span class="row-text"><span class="row-title">${esc(doc.title)}</span>${doc.updated_at?`<small class="row-meta">Saved file · ${esc(stamp(doc.updated_at))}</small>`:''}</span><span class="arrow" aria-hidden="true">↗</span></button>`).join('')}</section>`:'';
    if(!sections.length)return docs;
    return `<section class="collection-outline" aria-labelledby="collection-outline-title"><div class="mini-heading"><h3 id="collection-outline-title">Overview</h3>${d.outline.updated_at?`<small>Updated ${esc(stamp(d.outline.updated_at))}</small>`:''}</div>${d.outline.overview?`<p>${esc(d.outline.overview)}</p>`:''}${d.outline.note?`<p class="small-note">Latest change: ${esc(d.outline.note)}</p>`:''}
      ${sections.map(x=>{const held=x.refs.map(r=>findings.get(r)).filter(Boolean),results=x.refs.map(r=>items.get(r)).filter(Boolean),more=x.refs.length-held.length-results.length;
        return `<details class="outline-section" open><summary><strong>${esc(x.name)}</strong><small>${[held.length?held.length+(held.length===1?' finding':' findings'):'',results.length?results.length+(results.length===1?' result':' results'):''].filter(Boolean).join(' · ')||'Empty so far'}</small></summary>${x.intro?`<p class="outline-intro">${esc(x.intro)}</p>`:''}${held.map(findingRow).join('')}${results.map(result).join('')}${more>0?`<p class="small-note">${more} more in this section outside this view.</p>`:''}</details>`;}).join('')}</section>${docs}`;
  }
  function findingsMarkup(d){
    if(d.outline?.sections?.length){
      // With an outline, findings sit in their sections; this keeps only those not placed yet, so nothing is lost.
      const placed=new Set(d.outline.sections.flatMap(x=>x.refs)),loose=(d.findings||[]).filter(f=>!placed.has(f.id));
      return outlineMarkup(d)+(loose.length||d.replaced_total?`<section class="collection-findings"><div class="mini-heading"><h3>Not in a section yet</h3></div>${loose.map(findingRow).join('')||'<p class="small-note">Every current finding has a section.</p>'}${d.replaced_total?`<details class="collection-replaced"><summary>Replaced findings (${d.replaced_total})</summary>${d.replaced.map(findingRow).join('')}</details>`:''}</section>`:'');
    }
    if(!d.findings_total&&!d.replaced_total&&!d.source_memory?.length)return outlineMarkup(d);
    const summary=[d.challenged?`${d.challenged} challenged`:'',d.needs_review?`${d.needs_review} due for review`:''].filter(Boolean).join(' · ');
    return `<section class="collection-findings" aria-labelledby="collection-findings-title"><div class="mini-heading"><h3 id="collection-findings-title">What we know</h3>${summary?`<small>${esc(summary)}</small>`:''}</div>${d.findings.map(findingRow).join('')||'<p class="small-note">No current findings.</p>'}${d.findings_total>d.findings.length?`<p class="small-note">Showing ${d.findings.length} of ${d.findings_total} findings. Ask your AI about the rest.</p>`:''}${d.replaced_total?`<details class="collection-replaced"><summary>Replaced findings (${d.replaced_total})</summary>${d.replaced.map(findingRow).join('')}</details>`:''}${d.source_memory?.length?`<p class="small-note">Sources it remembers: ${d.source_memory.map(s=>`<button type="button" class="text-button" data-finding="${esc(s.id)}">${esc(s.name)}</button>`).join(', ')}</p>`:''}</section>${outlineMarkup(d)}`;
  }
  let findingBack=null;
  function finding(ref,back=findingBack){
    const r=state.data?.records?.find(x=>x.ref===ref);if(!r)return;
    if(r.type!=='Insight'){recordDetails(ref);return;}
    findingBack=back;
    const f=r.data,bos=f.extensions?.businessos||{},records=new Map(state.data.records.map(x=>[x.ref,x]));
    const [label,cls]=findingLabel(f.status,!!bos.review_after&&new Date(bos.review_after)<=new Date());
    const relation={supports:'Supports',derived_from:'Supports',extends:'Extends',contradicts:'Challenges',contextualizes:'Context'};
    // Every source behind each piece of evidence, with its quote and how deeply it was read: one hidden source can be
    // the one that supports or contradicts the finding.
    const sourceLine=s=>{const ev=s.data.extensions?.businessos_evidence||{},quote=ev.captured_text,link=s.data.source_reference;
      return `<div class="finding-source"><button type="button" class="text-button" data-finding-evidence="${esc(s.ref)}">${esc(s.title)}</button>${ev.read_depth?` <span class="small-note">· read: ${esc(ev.read_depth)}</span>`:''}${quote?`<blockquote>${esc(quote.slice(0,600))}${quote.length>600?'…':''}</blockquote>`:''}${link&&/^https?:\/\//i.test(link)?`<a href="${esc(link)}" target="_blank" rel="noopener noreferrer">${esc(link)}</a>`:''}</div>`;};
    // Links to other findings are connections, not evidence: they show under Connected findings, in both directions.
    const isFinding=l=>records.get(l.ref)?.type==='Insight';
    const outward={extends:'Builds on',derived_from:'Builds on',supports:'Supports',contradicts:'Challenges',contextualizes:'Related'};
    const inward={extends:'Built on by',derived_from:'Built on by',supports:'Supported by',contradicts:'Challenged by',contextualizes:'Related'};
    const connected=[...(f.evidence_links||[]).filter(isFinding).map(l=>({r:records.get(l.ref),label:outward[l.relationship]||human(l.relationship),reason:l.reason})),
      ...state.data.records.filter(x=>x.type==='Insight'&&x.ref!==ref&&!['superseded','archived'].includes(x.data.status)).flatMap(x=>(x.data.evidence_links||[]).filter(l=>l.ref===ref).map(l=>({r:x,label:inward[l.relationship]||human(l.relationship),reason:l.reason})))]
      .map(c=>`<li class="finding-evidence"><span class="source-chip ${/hallenge/.test(c.label)?'challenged':''}">${esc(c.label)}</span> <button type="button" class="text-button" data-finding="${esc(c.r.ref)}">${esc(c.r.data.extensions?.businessos?.title||c.r.title)}</button>${c.reason?`<p class="small-note">${esc(c.reason)}</p>`:''}</li>`).join('');
    const evidence=(f.evidence_links||[]).filter(l=>!isFinding(l)).map(l=>{
      const e=records.get(l.ref),sources=e?.type==='Observation'?(e.data.source_refs||[]).map(s=>records.get(s)).filter(Boolean):e?.type==='SourceRecord'?[e]:[];
      const body=!e?'<span class="small-note">Evidence not found in this workspace</span>':
        sources.length?(e.type==='Observation'?`<p class="finding-observation">${esc(e.data.statement||e.title)}</p>`:'')+sources.map(sourceLine).join(''):
        `<button type="button" class="text-button" data-finding-evidence="${esc(l.ref)}">${esc(e.type==='Observation'?e.data.statement:e.title)}</button>`;
      return `<li class="finding-evidence"><span class="source-chip ${l.relationship==='contradicts'?'challenged':''}">${esc(relation[l.relationship]||human(l.relationship))}</span> ${body}${l.reason?`<p class="small-note">${esc(l.reason)}</p>`:''}</li>`;
    }).join('');
    const link=r=>`<button class="text-button" data-record="${esc(r.ref)}">${esc(r.title)}</button>`;
    const decisions=state.data.records.filter(r=>r.type==='DecisionRecord'&&r.data.basis_refs?.includes(ref));
    const actions=decisions.map(d=>{
      const changes=state.data.records.filter(r=>r.type==='ChangeEvent'&&r.data.decision_refs?.includes(d.ref));
      return `<li>${link(d)}${changes.length?`<ul>${changes.map(c=>`<li>${link(c)} · ${esc(human(c.data.status||'unknown'))} ${(c.data.result_refs||[]).map(id=>records.get(id)).filter(Boolean).map(link).join(' · ')}</li>`).join('')}</ul>`:''}</li>`;
    }).join('');
    const replaces=bos.supersedes&&records.get(bos.supersedes),replacedBy=state.data.records.filter(x=>x.type==='Insight'&&x.data.status!=='archived'&&x.data.extensions?.businessos?.supersedes===ref);
    details('Finding',`${back?`<button class="text-button" data-collection="${esc(back.id)}">← Back to ${esc(back.name)}</button>`:''}<p class="item-type">Finding · Memory</p>${bos.title?`<h3 class="finding-title">${esc(bos.title)}</h3>`:''}<p class="finding-statement">${esc(f.statement)}</p>${window.auraMadeIn?.(f)||''}<p class="finding-meta">${kindChip(bos.kind)}<span class="source-chip ${cls}">${esc(label)}</span>${f.reviewed_at?`<small>Reviewed ${esc(stamp(f.reviewed_at))}${bos.reviewed_by&&window.auraCheckedBy?.(bos.reviewed_by)?` by ${esc(window.auraCheckedBy(bos.reviewed_by))}`:''}</small>`:''}${bos.changed_by?.at?`<small>Reworded ${esc(stamp(bos.changed_by.at))}${window.auraCheckedBy?.(bos.changed_by)?` by ${esc(window.auraCheckedBy(bos.changed_by))}`:''}</small>`:''}${bos.review_after?`<small>Review after ${esc(stamp(bos.review_after))}</small>`:''}</p>${replaces?`<p class="small-note">Replaces <button type="button" class="text-button" data-finding="${esc(replaces.ref)}">an earlier finding</button>.</p>`:''}${replacedBy.length?`<p class="small-note">Replaced by ${replacedBy.map(r=>`<button type="button" class="text-button" data-finding="${esc(r.ref)}">${esc(r.title)}</button>`).join(' · ')}</p>`:''}<h3 class="finding-heading">Evidence</h3>${evidence?`<ul class="finding-evidence-list">${evidence}</ul>`:'<p class="small-note">No evidence linked yet, so this stays unverified.</p>'}${connected?`<h3 class="finding-heading">Connected findings</h3><ul class="finding-evidence-list">${connected}</ul>`:''}${actions?`<h3>Decisions based on this finding</h3><ul>${actions}</ul>`:''}<div class="inline-actions"><button type="button" class="primary" data-add-record="${esc(ref)}" data-label="${esc(String(f.statement).slice(0,80))}">Add to chat</button><button type="button" class="text-button" data-share-record="${esc(ref)}" data-share-scope="${esc(sharingScope())}">Share a copy →</button></div><details><summary>Record data</summary><pre>${esc(JSON.stringify(f,null,2))}</pre></details>`,'context');
    setDetailTitleActions(archiveControl('record',ref));
    $('#detail-content .finding-heading')?.insertAdjacentHTML('beforebegin','<div id="finding-context" aria-live="polite"></div>');
    const key=scope(),valid=panelRequest();
    attempt(async()=>{
      const c=await api(url('/api/collections',{context:ref}));if(key!==scope()||!valid())return;const host=$('#finding-context');if(!host)return;
      const row=x=>x.kind==='finding'?`<button type="button" class="row" data-finding="${esc(x.id)}"><span class="row-text"><span class="row-title">${esc(x.title)}</span><small class="row-meta">${esc(findingLabel(x.status)[0])}${x.section?' · '+esc(x.section):''}</small></span><span class="arrow" aria-hidden="true">→</span></button>`
        :`<button type="button" class="row" data-open-item="${esc(x.id)}" data-item-collection="${esc(x.collection_id)}"><span class="row-text"><span class="row-title">${esc(x.title)}</span><small class="row-meta">Result${x.collection?' · '+esc(x.collection):x.section?' · '+esc(x.section):''}</small></span><span class="arrow" aria-hidden="true">→</span></button>`;
      host.innerHTML=(c.places.length?`<h3 class="finding-heading">Where it sits</h3>${c.places.map((p,i)=>`<div class="finding-place"><button type="button" class="text-button" data-collection="${esc(p.collection_id)}">${esc(p.collection)}</button>${p.outline.length?`<label class="finding-section">Section<select data-place-index="${i}"><option value="">Not in a section</option>${p.outline.map(x=>`<option value="${esc(x.id)}" ${p.sections.includes(x.name)?'selected':''}>${esc(x.name)}</option>`).join('')}</select></label>`:''}</div>`).join('')}`:'')
        +(c.neighbours.length?`<h3 class="finding-heading">In the same section</h3>${c.neighbours.map(row).join('')}`:'')
        +(c.subjects?.length?`<h3 class="finding-heading">About</h3>${c.subjects.map(row).join('')}`:'')
        +usedBy(c.used_by)
        +(c.shared_sources.length?`<h3 class="finding-heading">Rests on the same sources</h3><p class="small-note">When a fact here changes, these may need the same correction.</p>${c.shared_sources.map(row).join('')}`:'');
      host.querySelectorAll('[data-place-index]').forEach(select=>select.onchange=()=>attempt(async()=>{
        const place=c.places[Number(select.dataset.placeIndex)];
        await api('/api/collections',{business:state.business,id:place.collection_id,action:'configure',revision:place.revision,place:[{ref,section:select.value}]});
        if(key===scope())await finding(ref,back);
      }));
    });
  }
  const copiesField=value=>`<label>Keep sources as<select name="source_copies"><option value="quotes" ${value!=='full'?'selected':''}>Links and key quotes (recommended)</option><option value="full" ${value==='full'?'selected':''}>Also keep full copies</option></select></label><p class="small-note">Full copies help when sources may change or disappear. AURA keeps a copy of fragile sources either way.</p>`;
  async function openCollection(id,view='current',q='',offset=0){
    const key=scope(),valid=panelRequest(),focused=document.activeElement?.id==='collection-search',position=$('#collection-search')?.selectionStart;
    const d=await api(url('/api/collections',{id,view,q,offset,limit:30}));
    if(key!==scope()||!valid())return;
    selection={id,view,q,offset,key};current={...d,view,q,offset,key};
    const v=d.views||{},shapes=[['list','List'],...(v.map?[['map','Map']]:[]),...(v.chart?.length?[['chart','Chart']]:[]),...(v.board?.length?[['board','Board']]:[])];
    window.auraViews.release();let shape=window.auraViews.saved(id)||'';
    if(!shape){const preferred=window.auraFocus?await window.auraFocus.views():[];shape=preferred.find(v=>shapes.some(([s])=>s===v))||'list';if(key!==scope()||!valid())return;}
    if(!shapes.some(([s])=>s===shape))shape='list';
    details(d.name,`${parentProject?`<button class="text-button" data-open-project="${esc(parentProject)}">← Back to project</button>`:''}${d.purpose?`<p>${esc(d.purpose)}</p>`:''}<div class="inline-actions"><button type="button" class="primary compact" data-collection-add>Add to chat</button>${resultOrigin(state.data.records.find(r=>r.ref===d.asset_id))}${view==='saved'&&d.total?`<button type="button" class="text-button" data-share-results="${esc(id)}">Copy ${d.total} saved ${d.total===1?'result':'results'} for sharing</button>`:''}<button type="button" class="text-button" data-edit-collection>Edit collection</button></div><div class="collection-check"><div id="collection-running" class="collection-running"></div>${checked(d.latest_check)}${d.last_upkeep_at?`<p class="small-note">Findings last reviewed ${esc(stamp(d.last_upkeep_at))}.</p>`:''}</div>${findingsMarkup(d)}<div class="collection-toolbar"><label class="sr-only" for="collection-search">Search results</label><input type="search" id="collection-search" placeholder="Find a result…" value="${esc(q)}"><label class="sr-only" for="collection-view">Show results</label><select id="collection-view">${[['current',d.mode==='series'?'Reports':'Current'],['changes','Changes to review'],['saved','Saved'],['review','Needs review'],['handled','Handled'],['all','All']].map(([v,n])=>`<option value="${v}" ${view===v?'selected':''}>${n}</option>`).join('')}</select>${shapes.length>1?`<div id="collection-shape" class="filters" role="group" aria-label="Show as">${shapes.map(([s,n])=>`<button type="button" data-collection-shape="${s}" aria-pressed="${shape===s}" class="${shape===s?'active':''}">${n}</button>`).join('')}</div>`:''}</div><div id="collection-visual" ${shape==='list'?'hidden':''}></div><div id="collection-items" ${shape==='list'?'':'hidden'}>${d.items.map(r=>`<article class="collection-item" data-result-id="${esc(r.id)}"><div class="collection-item-title"><h3>${esc(r.title)}</h3><button type="button" class="favorite-star ${r.saved?'active':''}" data-result-action="save" aria-label="${r.saved?'Unsave':'Save'} ${esc(r.title)}" aria-pressed="${!!r.saved}">${r.saved?'★':'☆'}</button></div><div class="result-labels">${r.display_state!=='active'?`<span>${esc(human(r.display_state))}</span>`:''}${r.needs_review?'<span>Needs review</span>':''}${r.disposition==='acknowledged'?'<span>Seen</span>':''}${r.corrected?'<span>Corrected by you</span>':''}${r.correction_conflict?'<span class="needs-review">Source differs from your correction</span>':''}${r.changed_since_handled?'<span>Changed since you handled it</span>':''}</div>${r.changed_since_handled&&r.change_reason?`<p class="small-note">${esc(r.change_reason)}</p>`:''}${r.summary?`<p>${esc(r.summary)}</p>`:''}${Object.keys(r.fields||{}).length?`<dl class="result-fields">${Object.entries(r.fields).filter(([k])=>!MAP_ONLY.has(k)).map(([k,v])=>`<div><dt>${esc(human(k))}</dt><dd>${esc(typeof v==='object'&&v!==null?JSON.stringify(v):typeof v==='number'?inUnit(v,(d.units||{})[k]):v)}</dd></div>`).join('')}</dl>`:''}${d.mode==='series'?`<p class="small-note">Saved ${esc(stamp(r.first_seen))}</p>`:''}${r.expires_at?`<p class="small-note">Deadline: ${esc(new Date(r.expires_at).toLocaleString(undefined,{year:'numeric',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'}))}</p>`:''}${provenance(r)}<details data-result-details="${esc(r.id)}"><summary>Sources & details</summary><div class="result-full"></div></details><div class="result-actions">${attachItem(d.id,r)}<button class="text-button" data-result-action="${r.hidden?'restore':'dismiss'}">${r.hidden?'Show again':'Dismiss'}</button><button class="text-button" data-result-action="acknowledge">Mark seen</button><button class="text-button" data-result-correct>Correct</button><button class="text-button" data-result-snooze>Snooze until tomorrow</button>${r.corrected?'<button class="text-button" data-result-action="clear-correction">Remove correction</button>':''}</div></article>`).join('')||'<p class="small-note">No results in this view.</p>'}</div><div class="collection-pagination" ${shape==='list'?'':'hidden'}><span class="small-note">${d.total?offset+1:0}–${Math.min(offset+d.items.length,d.total)} of ${d.total}</span>${offset?'<button class="text-button" data-collection-page="previous">Previous</button>':''}${offset+d.items.length<d.total?'<button class="text-button" data-collection-page="next">Next</button>':''}</div><details class="collection-history"><summary>Check history</summary><div class="collection-history-content">${d.history_count?'Open to read recent checks.':'No checks recorded.'}</div></details>${d.archived?.files?.length?`<p class="small-note">Older checks${d.archived.results?` and ${d.archived.results} results closed more than a year ago`:''} are kept in this collection’s archive. They still open from links to them.</p>`:''}<p class="small-note collection-search-scope">${esc(d.search_scope)}</p>`,'context');
    findingBack={id:d.id,name:d.name};
    if(collectionUpdated(id))attempt(async()=>{state.inbox=await api('/api/notifications',{business:state.business,action:'read',collection_id:id});renderNotifications();if($('#file-list'))renderFiles();});window.auraViews.running($('#collection-running'),{collection:id},d);
    const history=$('#detail-content .collection-history');history.addEventListener('toggle',()=>{if(!history.open||history.dataset.loaded||!d.history_count)return;history.dataset.loaded='true';attempt(async()=>{try{const response=await api(url('/api/collections',{id,limit:1,history:1}));if(key!==scope()||!history.isConnected)return;history.querySelector('.collection-history-content').innerHTML=response.history.map(c=>`<div>${checked(c)}<p class="small-note">${c.change_count} material ${c.change_count===1?'change':'changes'} reported</p>${c.changes?.length?`<ul class="small-note">${c.changes.map(change=>`<li><strong>${esc(change.title)}</strong>: ${esc(change.reason)}</li>`).join('')}</ul>`:''}${c.change_count>c.changes.length?`<p class="small-note">Showing ${c.changes.length} of ${c.change_count} changes.</p>`:''}</div>`).join('');}catch(error){delete history.dataset.loaded;throw error;}});});
    if(d.asset_id)setDetailTitleActions(fileFavoriteButton('asset/'+d.asset_id,d.name)+archiveControl('collection',d.asset_id));
    $('#collection-search').oninput=e=>{clearTimeout(timer);const value=e.target.value,panel=state.fileDetailTicket;timer=setTimeout(()=>{if(panel===state.fileDetailTicket&&$('#detail').open)attempt(()=>openCollection(id,view,value));},180);};
    if(focused){$('#collection-search').focus();$('#collection-search').setSelectionRange(position??q.length,position??q.length);}
    $('#collection-view').onchange=e=>attempt(()=>openCollection(id,e.target.value,q));
    const shapeChoice=$('#collection-shape');if(shapeChoice)shapeChoice.onclick=e=>{const b=e.target.closest('[data-collection-shape]');if(!b||b.classList.contains('active'))return;window.auraViews.choice(id,b.dataset.collectionShape);attempt(()=>openCollection(id,view,q));};
    if(shape!=='list')attempt(()=>window.auraViews.show($('#collection-visual'),d,shape,view,q,title=>{window.auraViews.choice(id,'list');attempt(()=>openCollection(id,view,title));},()=>openCollection(id,view,q)));
    $('#detail-content').querySelectorAll('[data-result-details]').forEach(el=>el.addEventListener('toggle',()=>{if(!el.open||el.dataset.loaded)return;el.dataset.loaded='true';attempt(async()=>{
      const response=await api(url('/api/collections',{id,item:el.dataset.resultDetails}));if(key!==scope()||!el.isConnected)return;const r={...response.item,units:response.units};
      el.querySelector('.result-full').innerHTML=resultDetails(r);
    });}));
  }
  /* Where a result sits on the map: the map shows it, so lists and details leave these fields out. */
  const MAP_ONLY=new Set(['latitude','longitude','lat','lng','lon','yours','radius_km','radius_miles']);
  /* A number in its collection's unit: a currency code shows as money in the person's own format, other units follow it. */
  const inUnit=(v,u)=>{if(typeof v!=='number'||!u)return typeof v==='number'?v.toLocaleString():String(v);if(/^[A-Z]{3}$/.test(u)){try{return v.toLocaleString(undefined,{style:'currency',currency:u});}catch{}}return v.toLocaleString()+' '+u;};
  /* A result's saved fields as labelled rows; the map already places its coordinates. A number shows in the unit its
     collection gives it (USD shows as money), never one guessed from the field's name. */
  function fieldRows(fields,units={}){
    const shown=Object.entries(fields||{}).filter(([k,v])=>!MAP_ONLY.has(k)&&v!==null&&v!==''&&!(Array.isArray(v)&&!v.length));
    const show=(v,k)=>typeof v==='number'&&units?.[k]?esc(inUnit(v,units[k])):typeof v==='string'&&/^https?:\/\//i.test(v)?`<a href="${esc(v)}" target="_blank" rel="noopener noreferrer">${esc(v)}</a>`:esc(typeof v==='number'?v.toLocaleString():pretty(v));
    return shown.map(([k,v])=>`<div class="field"><strong>${esc(human(k))}</strong><p>${show(v,k)}</p></div>`).join('');
  }
  function resultDetails(r){return `${r.change_reason?`<p><strong>What changed</strong> · ${esc(r.change_reason)}</p>`:''}${r.source_refs?.length?'<dl>'+r.source_refs.map(s=>`<div><dt>${/^https?:\/\//i.test(s.reference)?`<a href="${esc(s.reference)}" target="_blank" rel="noopener noreferrer">${esc(s.reference)}</a>`:esc(s.reference)}</dt><dd>${s.published_at?'Published: '+esc(stamp(s.published_at))+' · ':''}${s.data_as_of?'Data as of: '+esc(stamp(s.data_as_of))+' · ':''}${s.last_checked_at?'Checked: '+esc(stamp(s.last_checked_at)):''}</dd></div>`).join('')+'</dl>':'<p class="small-note">No source</p>'}${r.summary?`<p>${esc(r.summary)}</p>`:''}${r.correction_note?`<p>${esc(r.correction_note)}</p>`:''}${fieldRows(r.fields,r.units)}${r.corrected?`<details><summary>As reported by the source</summary>${fieldRows(r.reported,r.units)}</details>`:''}`;}
  async function previewShare(id,item,q){
    const key=scope(),valid=panelRequest();
    const preview=await api(url('/api/collections',{id,item,q,preview:'share'}));
    if(key!==scope()||!valid())return;
    details('Copy for sharing',`<label class="form-grid">Text to copy<textarea id="share-result-text" rows="12"></textarea></label><details><summary>Add a public setup link</summary><label class="check-label"><input type="checkbox" id="share-report-method"><span>Weekly client reporting · example and reusable method</span></label></details><div class="inline-actions"><button type="button" class="primary" id="copy-result-text">Copy text</button><button type="button" class="text-button" id="share-result-back">Back to results</button></div><p class="small-note" role="status" id="result-copy-status"></p>`);
    const field=$('#share-result-text'),toggle=$('#share-report-method'),status=$('#result-copy-status');
    const footer='\n\nTry the weekly client reporting setup: '+reportingExampleUrl;
    field.value=preview.text;
    toggle.onchange=()=>{field.value=field.value.replace(footer,'')+(toggle.checked?footer:'');status.textContent='';};
    field.oninput=()=>{toggle.checked=field.value.includes(footer);status.textContent='';};
    $('#share-result-back').onclick=()=>attempt(()=>item?openItem(id,item):openCollection(id,'saved',q));
    $('#copy-result-text').onclick=async()=>{
      try{await navigator.clipboard.writeText(field.value);status.textContent='Copied.';}
      catch{field.focus();field.select();status.textContent='Text selected. Use your usual Copy command.';}
    };
  }
  function attachItem(collection,item){
    return `<button type="button" class="text-button" data-attach-item="${esc(item.id)}" data-parent-collection="${esc(collection)}" data-label="${esc(item.title)}">Add to chat</button><button type="button" class="text-button" data-share-results="${esc(collection)}" data-share-item="${esc(item.id)}">Copy for sharing</button>`;
  }
  async function openItem(id,item){
    const key=scope(),valid=panelRequest();
    const response=await api(url('/api/collections',{id,item}));
    if(key!==scope()||!valid())return;
    const r={...response.item,units:response.units};
    const known=response.known_about||[],appears=response.appears_in||[];
    details(r.title,`${r.archived?`<p class="small-note">Archived · closed or replaced before ${esc(String(Number(r.archived)+1))}</p>`:''}${r.expires_at?`<p>Deadline: ${esc(new Date(r.expires_at).toLocaleString())}</p>`:''}${resultDetails(r)}${usedBy(response.used_by)}${known.length?`<h3 class="finding-heading">What we know about it</h3>${known.map(f=>`<button type="button" class="row" data-finding="${esc(f.id)}"><span class="row-text"><span class="row-title">${esc(f.title)}</span><small class="row-meta">${esc(findingLabel(f.status)[0])}</small></span><span class="arrow" aria-hidden="true">→</span></button>`).join('')}`:''}${appears.length?`<h3 class="finding-heading">Also appears in</h3><p class="small-note">${appears.map(a=>`<button type="button" class="text-button" data-collection="${esc(a.collection_id)}">${esc(a.collection)}</button> · ${esc(a.sections.join(', '))}`).join('<br>')}</p>`:''}<div class="inline-actions">${attachItem(id,r)}<button type="button" class="text-button" id="deadline-collection">Open collection</button></div>`,'context');
    $('#deadline-collection').onclick=()=>attempt(()=>openCollection(id));
  }
  async function feedback(choice,item,extra={}){
    const d=current;if(!d||d.key!==scope())return;
    const saved=await api('/api/collections',{business:state.business,id:d.id,action:'feedback',choice,item_id:item,revision:d.revision,...extra});
    if(d.key===scope()&&saved?.check_also)notice('Linked work may need review. Open the result to see its findings and files.');
    if(d.key===scope()&&selection?.id===d.id&&$('#detail').open&&($('#collection-view')||$('#correct-result'))){const next=selection;await openCollection(next.id,next.view,next.q,next.offset);}
  }
  function newCollection(projectId=''){
    const key=scope(),collectionKey='collection-'+crypto.randomUUID();details('Save useful results',`<form id="new-collection" class="form-grid"><label>Name<input name="name" maxlength="160" required placeholder="Grant shortlist"></label><label>Keep as<select name="mode"><option value="collection">A maintained collection</option><option value="series">Dated reports</option></select></label><label>What should this help you do?<textarea name="purpose" rows="3" maxlength="2000" placeholder="Find relevant grants and keep their deadlines current"></textarea></label>${copiesField('quotes')}<div class="inline-actions"><button class="primary">Create</button><button type="button" class="text-button" data-close="detail">Cancel</button></div></form>`);
    $('#new-collection').onsubmit=e=>{e.preventDefault();const form=e.target;if(form.dataset.saving)return;form.dataset.saving='true';form.querySelector('button.primary').disabled=true;attempt(async()=>{try{const values=Object.fromEntries(new FormData(form));const result=await api('/api/collections',{business:state.business,action:'create',...values,key:collectionKey,project_refs:projectId?[projectId]:[]});if(key!==scope())return;await refreshSavedWork(key);if(key!==scope())return;parentProject=projectId;await openCollection(result.id);}finally{delete form.dataset.saving;if(form.isConnected)form.querySelector('button.primary').disabled=false;}});};
  }
  async function assignTask(task,host){
    const key=scope();const [data,binding]=await Promise.all([api(url('/api/collections')),api(url('/api/project-binding',{kind:'task',id:task.id}))]);if(key!==scope()||!host.isConnected)return;
    const collection=data.items.find(c=>c.id===binding.collection_id&&!c.unavailable);
    const link=$('#detail-content [data-task-collection]');
    if(link&&collection)link.innerHTML=`<button type="button" class="secondary" data-collection="${esc(collection.id)}">Open results collection · ${esc(collection.name)}</button>`;
    host.innerHTML=`<label>Save results to<select id="task-results-destination"><option value="">Native task results</option>${data.items.filter(c=>!c.unavailable).map(c=>`<option value="${esc(c.id)}" ${c.id===binding.collection_id?'selected':''}>${esc(c.name)}</option>`).join('')}</select></label><p class="small-note">A collection keeps useful entries current. Dated reports remain separate installments.</p><button type="button" class="text-button" id="apply-task-destination">Apply to scheduled task</button>`;
    $('#apply-task-destination').onclick=()=>attempt(()=>scheduleOperation({id:task.id,app:task.owner,action:'edit',collection_id:$('#task-results-destination').value}));
  }
  async function openForFile(ref){
    const row=state.data?.records?.find(r=>r.type==='Asset'&&(ref.split('/')[1]===r.ref||r.data.location_reference===ref)),id=row?.data.extensions?.businessos?.collection?.id;
    if(!id)return false;parentProject='';await openCollection(id);setDetailTitleActions(fileFavoriteButton(ref,row.title)+archiveControl('collection',row.ref));return true;
  }
  document.addEventListener('click',event=>{
    const b=event.target.closest('[data-open-item],[data-finding],[data-finding-evidence],[data-open-project],[data-collection],[data-create-collection],[data-result-action],[data-result-correct],[data-result-snooze],[data-collection-page],[data-edit-collection],[data-collection-add],[data-attach-item],[data-share-results]');if(!b)return;
    if(b.dataset.shareResults){attempt(()=>previewShare(b.dataset.shareResults,b.dataset.shareItem||'',b.dataset.shareItem?'':current?.q||''));return;}
    if(b.dataset.attachItem){
      if(window.auraCompose?.add({kind:'collection',id:b.dataset.parentCollection,variant:b.dataset.attachItem,label:b.dataset.label})){returnToChat();notice('Item added to your draft.');}
      return;
    }
    if(b.dataset.openItem){attempt(()=>openItem(b.dataset.itemCollection,b.dataset.openItem));return;}
    if(b.dataset.finding){attempt(()=>finding(b.dataset.finding));return;}
    if(b.dataset.findingEvidence){attempt(()=>recordDetails(b.dataset.findingEvidence));return;}
    if(b.dataset.openProject)attempt(()=>project(b.dataset.openProject));
    if(b.hasAttribute('data-create-collection'))newCollection(b.dataset.createCollection||'');
    if(b.dataset.collection){parentProject=b.dataset.collectionProject||'';attempt(()=>openCollection(b.dataset.collection));}
    const item=b.closest('[data-result-id]')?.dataset.resultId;
    if(b.dataset.resultAction)attempt(()=>feedback(b.dataset.resultAction,item));
    if(b.hasAttribute('data-result-correct')){
      const d=current,key=scope(),valid=panelRequest();attempt(async()=>{const r=(await api(url('/api/collections',{id:d.id,item}))).item;if(key!==scope()||!valid())return;
        details('Correct saved result',`<form id="correct-result" class="form-grid"><label>Title<input name="title" value="${esc(r.title)}" required maxlength="500"></label><label>Summary<textarea name="summary" rows="3">${esc(r.summary||'')}</textarea></label>${Object.entries(r.fields||{}).filter(([,v])=>v===null||typeof v!=='object').map(([k,v],i)=>`<label>${esc(human(k))}<input name="field-${i}" value="${esc(v??'')}" ${typeof v==='number'?'type="number" step="any"':''}></label>`).join('')}<label>Note (optional)<input name="note" maxlength="2000" placeholder="What supports this correction?"></label><div class="inline-actions"><button class="primary">Save correction</button><button type="button" class="text-button" id="cancel-result-correction">Cancel</button></div></form>`);
        $('#cancel-result-correction').onclick=()=>attempt(()=>openCollection(d.id,d.view,d.q,d.offset));
        $('#correct-result').onsubmit=e=>{e.preventDefault();attempt(async()=>{const v=Object.fromEntries(new FormData(e.target));const fields={};Object.entries(r.fields||{}).filter(([,value])=>value===null||typeof value!=='object').forEach(([k,value],i)=>{const entered=v['field-'+i];if(entered===String(value??''))return;if(typeof value==='number'){fields[k]=Number(entered);if(!Number.isFinite(fields[k]))throw new Error('Enter a valid number for '+human(k)+'.');}else if(typeof value==='boolean'){if(!['true','false'].includes(entered))throw new Error('Use true or false for '+human(k)+'.');fields[k]=entered==='true';}else fields[k]=entered;});const correction={};if(v.title!==r.title)correction.title=v.title;if(v.summary!==(r.summary||''))correction.summary=v.summary;if(Object.keys(fields).length)correction.fields=fields;if(!Object.keys(correction).length)throw new Error('Change a value before saving a correction.');await feedback('correct',item,{correction,note:v.note});});};
      });
    }
    if(b.hasAttribute('data-collection-add')&&current&&window.auraCompose?.add({kind:'collection',id:current.id,label:current.name})){returnToChat();notice('Context added. Tell your AI what you want to do.');}
    if(b.hasAttribute('data-edit-collection')&&current){
      const d=current,key=scope();const sections=(d.outline?.sections||[]).map(x=>({...x}));
      const sectionFields=()=>sections.map((x,i)=>`<fieldset class="outline-edit" data-section="${i}"><legend>Section ${i+1}</legend><label>Name<input data-field="name" value="${esc(x.name)}" maxlength="120" required></label><label>Introduction<textarea data-field="intro" rows="2" maxlength="2000">${esc(x.intro||'')}</textarea></label><div class="inline-actions"><button type="button" class="text-button" data-move="-1" ${i?'':'disabled'}>Move up</button><button type="button" class="text-button" data-move="1" ${i<sections.length-1?'':'disabled'}>Move down</button><button type="button" class="text-button" data-remove>Remove section</button></div>${x.refs?.length?`<p class="small-note">Holds ${x.refs.length} ${x.refs.length===1?'entry':'entries'}. Removing the section keeps them in the collection.</p>`:''}</fieldset>`).join('');
      details('Edit collection',`<form id="edit-collection" class="form-grid"><label>Name<input name="name" value="${esc(d.name)}" maxlength="160" required></label><label>Purpose<textarea name="purpose" rows="3" maxlength="2000">${esc(d.purpose||'')}</textarea></label>${copiesField(d.source_copies)}<details class="outline-editor" ${sections.length?'open':''}><summary>Outline</summary><p class="small-note">A few sections in reading order, each with a short introduction, turn a long list into something you can learn from. Your AI can suggest one; move findings between sections from each finding.</p><label>Overview<textarea name="overview" rows="3" maxlength="2000">${esc(d.outline?.overview||'')}</textarea></label><div id="outline-sections">${sectionFields()}</div><button type="button" class="secondary compact" id="add-outline-section">Add section</button></details><div class="inline-actions"><button class="primary">Save</button><button type="button" class="text-button" id="cancel-collection-edit">Cancel</button></div></form>`);
      const host=$('#outline-sections');
      const keep=()=>host.querySelectorAll('[data-section]').forEach(el=>{const x=sections[Number(el.dataset.section)];x.name=el.querySelector('[data-field="name"]').value;x.intro=el.querySelector('[data-field="intro"]').value;});
      host.onclick=e=>{const b=e.target.closest('button');if(!b)return;keep();const i=Number(b.closest('[data-section]').dataset.section);
        if(b.dataset.move){const j=i+Number(b.dataset.move);[sections[i],sections[j]]=[sections[j],sections[i]];}else if(b.hasAttribute('data-remove'))sections.splice(i,1);host.innerHTML=sectionFields();};
      $('#add-outline-section').onclick=()=>{keep();sections.push({name:'',intro:'',refs:[]});host.innerHTML=sectionFields();host.querySelector('[data-section]:last-child [data-field="name"]')?.focus();};
      $('#cancel-collection-edit').onclick=()=>attempt(()=>openCollection(d.id,d.view,d.q,d.offset));
      $('#edit-collection').onsubmit=e=>{e.preventDefault();keep();attempt(async()=>{const {overview='',...values}=Object.fromEntries(new FormData(e.target));
        const outline=sections.length||overview.trim()?{overview,sections:sections.map(x=>({...(x.id?{id:x.id}:{}),name:x.name.trim(),intro:x.intro||'',refs:x.refs||[]}))}:null;
        await api('/api/collections',{business:state.business,id:d.id,action:'configure',revision:d.revision,...values,...(outline||d.outline?{outline}:{})});if(key===scope()){await refreshSavedWork(key);if(key===scope())await openCollection(d.id,d.view,d.q,d.offset);}});};
    }
    if(b.hasAttribute('data-result-snooze')){const until=new Date(Date.now()+86400000).toISOString();attempt(()=>feedback('snooze',item,{until}));}
    if(b.dataset.collectionPage&&current)attempt(()=>openCollection(current.id,current.view,current.q,Math.max(0,current.offset+(b.dataset.collectionPage==='next'?30:-30))));
  });
  $('#detail').addEventListener('close',()=>{if(!$('#detail').open){clearTimeout(timer);window.auraViews.release();current=null;selection=null;parentProject='';}});
  document.addEventListener('change',event=>{if(event.target.id==='file-project-filter'){state.fileProject=event.target.value;const create=$('[data-create-collection]');if(create)create.dataset.createCollection=event.target.value;state.fileLimit=100;renderFiles();}});
  return {project,openItem,openCollection,newCollection,assignTask,openForFile,finding};
})();
