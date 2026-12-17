/* EventLink Step 04 — real browser frontend for the Flask/PostgreSQL API.
   All visible records are read from /api/*; no static user/event records are embedded. */
(() => {
  'use strict';
  const $ = (q, root=document) => root.querySelector(q);
  const $$ = (q, root=document) => [...root.querySelectorAll(q)];
  const safe = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const icon = (n, cls='') => `<svg class="${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
  const num = n => new Intl.NumberFormat('en-US').format(Number(n || 0));
  const price = n => Number(n || 0) === 0 ? 'Free entry' : `${Number(n).toLocaleString('en-US',{maximumFractionDigits:2})} KGS`;
  const niceDate = (d, options={month:'short',day:'numeric',year:'numeric'}) => d ? new Date(d).toLocaleDateString('en-US',options) : '—';
  const niceTime = d => d ? new Date(d).toLocaleTimeString('en-US',{hour:'2-digit',minute:'2-digit'}) : '—';
  const initials = name => String(name||'EL').trim().split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase();
  const firstName = name => String(name||'there').trim().split(/\s+/)[0];
  const palette = id => `cover-${Math.abs(Number(id)||0)%6}`;
  const state = {csrf:'',user:null,route:'discover',events:[],mine:[],contacts:[],reports:[],chatId:null,eventId:null,authMode:'login',search:'',tab:'joined',loading:false};
  let toastTimeout;

  async function api(path, options={}) {
    const method=options.method||'GET';
    const headers={'Accept':'application/json'};
    if(options.payload!==undefined) headers['Content-Type']='application/json';
    if(!['GET','HEAD'].includes(method)){
      if(!state.csrf) await getCSRF();
      headers['X-CSRF-Token']=state.csrf;
    }
    let resp;
    try {resp=await fetch(path,{method,headers,credentials:'same-origin',body:options.payload!==undefined?JSON.stringify(options.payload):undefined});}
    catch {throw new Error('Cannot connect to EventLink. Check that Flask and PostgreSQL are running.');}
    let data={};
    try {data=await resp.json();}catch {throw new Error('The server returned an unexpected response.');}
    if(!resp.ok) throw new Error(data.error||`Request failed (${resp.status})`);
    if(data.csrf_token) state.csrf=data.csrf_token;
    return data;
  }
  async function getCSRF(){const r=await fetch('/api/csrf',{credentials:'same-origin'});if(!r.ok)throw new Error('Could not initialize security token');state.csrf=(await r.json()).csrf_token;}
  function toast(text, error=false){
    const root=$('#toast-root');root.innerHTML=`<div role="status" class="toast ${error?'error':''}">${icon(error?'close':'check')}<span>${safe(text)}</span></div>`;
    clearTimeout(toastTimeout);toastTimeout=setTimeout(()=>root.replaceChildren(),4600);
  }
  const blank=(title,desc,action='',label='Explore events')=>`<div class="empty"><div class="empty-symbol">${icon('sparkle')}</div><h3>${safe(title)}</h3><p>${safe(desc)}</p>${action?`<button class="button button-primary" data-action="${safe(action)}">${safe(label)} ${icon('arrow')}</button>`:''}</div>`;
  const pill = (text,type='') => `<span class="pill ${type}">${safe(text)}</span>`;
  const header=(label,title,subtitle='',actions='')=>`<div class="welcome-row"><div><div class="eyebrow">${safe(label)}</div><h1 class="page-title">${safe(title)}</h1><p class="subtitle">${safe(subtitle)}</p></div>${actions?`<div class="heading-actions">${actions}</div>`:''}</div>`;
  const button=(text,action,id='',type='button',extra='button-outline')=>`<button class="button ${extra}" type="${type}" data-action="${action}" ${id!==''?`data-id="${safe(id)}"`:''}>${text}</button>`;
  const requiredAuth=()=>state.user!==null;

  function syncUser(){
    const name=state.user?.full_name||'EventLink member';
    $('#side-name').textContent=name;
    $('#side-avatar').textContent=initials(name);
    $('#top-avatar').textContent=initials(name);
    $('#auth-root').replaceChildren();
  }
  function highlight(){
    $$('.nav-item').forEach(el=>el.classList.toggle('active',el.dataset.route===state.route));
    const labels={discover:'Discover','my-events':'My events & tickets',connections:'Connections',inbox:'Messages',reports:'Organizer reports',profile:'My profile'};
    $('#breadcrumb').textContent=labels[state.route]||'Discover';
    $('#sidebar').classList.remove('open');
  }
  async function navigate(route){
    state.route=route;highlight();$('#content').innerHTML=`<div class="loading-view"><span class="loader"></span> Loading live data…</div>`;
    try{
      if(route==='discover')await renderDiscover();
      else if(route==='my-events')await renderMyEvents();
      else if(route==='connections')await renderConnections();
      else if(route==='inbox')await renderInbox();
      else if(route==='reports')await renderReports();
      else if(route==='profile')await renderProfile();
    }catch(e){$('#content').innerHTML=blank('Could not load this page',e.message,'retry','Try again');toast(e.message,true);}
  }
  function eventCard(e){
    const date=new Date(e.starts_at), ended=e.event_status==='completed',status=e.event_status==='draft'?'Draft':ended?'Completed':e.event_status==='cancelled'?'Cancelled':'Upcoming';
    return `<article class="event-card"><div class="event-cover ${palette(e.event_id)}"><span class="cover-graphic">✳</span><span class="cover-stamp"><b>${date.getDate()}</b><small>${date.toLocaleString('en-US',{month:'short'}).toUpperCase()}</small></span><span class="cover-status">${safe(status)}</span></div><div class="event-body"><div class="event-category">COMMUNITY • EVENT</div><h3>${safe(e.title)}</h3><div class="event-meta">${icon('pin')}${safe(e.venue||'Venue to be announced')}</div><div class="event-meta">${icon('clock')}${safe(niceDate(e.starts_at))} · ${safe(niceTime(e.starts_at))}</div><div class="event-footer"><div class="event-price">${safe(price(e.ticket_price))}<small>${num(e.tickets_booked||0)} booked · ${num(e.capacity)} spots</small></div><button class="card-action" data-action="view-event" data-id="${e.event_id}" aria-label="View ${safe(e.title)}">${icon('arrow-up')}</button></div></div></article>`;
  }
  async function renderDiscover(){
    const data=await api('/api/events'+(state.search?`?q=${encodeURIComponent(state.search)}`:''));state.events=data.events;
    const all=state.events,upcoming=all.filter(e=>e.event_status==='published'&&new Date(e.starts_at)>new Date());
    const total=all.reduce((v,e)=>v+Number(e.registrations||0),0);
    const intro=`${header('THE COMMUNITY STARTS HERE',`Good to see you, ${firstName(state.user.full_name)}.`,`Discover remarkable events and meet people who share your energy.`)}
    <section class="hero"><div class="hero-content"><span class="hero-kicker">${icon('sparkle')} CONNECTIONS THAT MATTER</span><h2>Make room for something extraordinary.</h2><p>The best conversations happen when the right people show up in the same place.</p><button class="button" data-action="create-event">Host your own event ${icon('arrow-up')}</button></div><div class="hero-art"></div><div class="hero-sticker"><i></i> Your next connection is here</div></section>
    <div class="stats-row"><div class="stat-card"><div class="stat-icon">${icon('calendar')}</div><div><div class="stat-num">${num(all.length)}</div><div class="stat-label">Discoverable events</div></div></div><div class="stat-card"><div class="stat-icon alt">${icon('users')}</div><div><div class="stat-num">${num(total)}</div><div class="stat-label">Event registrations</div></div></div><div class="stat-card"><div class="stat-icon green">${icon('sparkle')}</div><div><div class="stat-num">${num(upcoming.length)}</div><div class="stat-label">Upcoming experiences</div></div></div></div>`;
    const list=`<div class="section-heading"><div><h2>Explore what’s happening</h2><p>Real events, real people, real possibilities.</p></div></div><div class="search-row"><div class="search-box">${icon('search')}<input id="event-search" type="search" placeholder="Search an event by name..." value="${safe(state.search)}" maxlength="100" autocomplete="off" aria-label="Search events"></div><button class="filter-pill" data-action="clear-search">${icon('filter')} ${state.search?'Clear search':'All events'}</button></div><div id="discover-results">${all.length?`<div class="event-grid">${all.map(eventCard).join('')}</div>`:blank('Nothing here yet','Try another search or host the first event.','create-event','Create an event')}</div>`;
    $('#content').innerHTML=intro+list;
  }
  async function updateSearch(){
    const data=await api('/api/events'+(state.search?`?q=${encodeURIComponent(state.search)}`:''));
    state.events=data.events;
    const results=$('#discover-results');if(results) results.innerHTML=data.events.length?`<div class="event-grid">${data.events.map(eventCard).join('')}</div>`:blank('No matching events','Try changing the keywords or explore all events.','clear-search','Reset search');
  }
  function myEventRow(r){
    return `<div class="ticket-card"><div class="ticket-info"><div class="ticket-id">${safe(r.event_status?.toUpperCase()||'EVENT')} · ${safe(niceDate(r.starts_at))}</div><h3>${safe(r.title)}</h3><div class="event-meta">${icon('pin')}${safe(r.venue||'Venue TBA')} · ${safe(niceTime(r.starts_at))}</div><div class="ticket-actions">${pill(r.status,r.status==='confirmed'?'green':'gray')}${pill(r.ticket_status||'no ticket',r.ticket_status==='booked'?'green':'gray')}${button('View event','view-event',r.event_id)}</div></div><div class="ticket-ribbon"><b>${r.ticket_code?'TICKET':'EVENT'}</b><small>${r.ticket_code?safe(String(r.ticket_code).slice(0,8).toUpperCase()):'No ticket booked'}</small></div></div>`;
  }
  async function renderMyEvents(){
    const [mine,ev]=await Promise.all([api('/api/my/registrations'),api('/api/events')]);state.mine=mine.registrations;state.events=ev.events;
    const hosted=state.events.filter(e=>Number(e.organizer_id)===Number(state.user.user_id));
    let rows='';
    if(state.tab==='joined')rows=state.mine.length?`<div class="stack">${state.mine.map(myEventRow).join('')}</div>`:blank('No registrations yet','Explore events and reserve your place in the room.','discover','Discover events');
    else if(state.tab==='hosting')rows=hosted.length?`<div class="event-grid">${hosted.map(eventCard).join('')}</div>`:blank('Your first event starts here','Create an event and invite people into your community.','create-event','Host an event');
    else rows=state.mine.filter(r=>r.event_status==='completed'||new Date(r.starts_at)<new Date()).length?`<div class="stack">${state.mine.filter(r=>r.event_status==='completed'||new Date(r.starts_at)<new Date()).map(myEventRow).join('')}</div>`:blank('No past events','The events you attend will appear here.','discover');
    $('#content').innerHTML=header('YOUR EVENTS','Your event journey.','Everything you’ve joined, booked, and organized.','<button class="button button-primary" data-action="create-event">'+icon('plus')+' Create event</button>')+`<div class="tabs"><button data-tab="joined" class="tab ${state.tab==='joined'?'active':''}">My registrations (${state.mine.length})</button><button data-tab="hosting" class="tab ${state.tab==='hosting'?'active':''}">Hosting (${hosted.length})</button><button data-tab="past" class="tab ${state.tab==='past'?'active':''}">Past events</button></div>${rows}`;
  }
  async function renderConnections(){
    state.contacts=(await api('/api/contacts')).contacts;
    const counts={accepted:state.contacts.filter(x=>x.status==='accepted'),pending:state.contacts.filter(x=>x.status==='pending')};
    $('#content').innerHTML=header('PEOPLE, NOT FOLLOWERS','Your connections.','Keep the conversations going beyond the event.')+
      `<div class="stats-row"><div class="stat-card"><div class="stat-icon">${icon('users')}</div><div><div class="stat-num">${counts.accepted.length}</div><div class="stat-label">Connected people</div></div></div><div class="stat-card"><div class="stat-icon alt">${icon('mail')}</div><div><div class="stat-num">${counts.pending.length}</div><div class="stat-label">Pending requests</div></div></div><div class="stat-card"><div class="stat-icon green">${icon('message')}</div><div><div class="stat-num">${counts.accepted.length}</div><div class="stat-label">Available conversations</div></div></div></div>`+
      `<div class="section-heading"><div><h2>People you know</h2><p>Connect with fellow attendees in each event’s participant directory.</p></div></div>`+
      (state.contacts.length?`<div class="item-list">${state.contacts.map(c=>`<div class="list-row"><div class="contacts-avatar">${initials(c.other_name)}</div><div class="list-row-main"><div class="list-row-title">${safe(c.other_name)}</div><div class="list-row-sub">${safe(c.status==='pending'?(c.addressee_id===state.user.user_id?'Incoming request':'Request sent'):'Connected on EventLink')}</div></div>${pill(c.status,c.status==='accepted'?'green':'orange')} ${c.status==='pending'&&c.addressee_id===state.user.user_id?`${button('Accept','accept-contact',c.contact_id,'button','button-primary')}${button('Decline','decline-contact',c.contact_id)}`:c.status==='accepted'?button('Message','message-user',c.other_user_id,'button','button-soft'):''} ${button('Profile','view-profile',c.other_user_id)}</div>`).join('')}</div>`:blank('No connections yet','Browse an event, open its participant list and invite someone to connect.','discover','Find an event'));
  }
  async function renderInbox(){
    state.contacts=(await api('/api/contacts')).contacts.filter(c=>c.status==='accepted');
    const allowed=state.contacts.some(c=>Number(c.other_user_id)===Number(state.chatId));
    if(!allowed)state.chatId=state.contacts[0]?.other_user_id||null;
    let messages=[];if(state.chatId)messages=(await api(`/api/messages/${state.chatId}`)).messages;
    const person=state.contacts.find(c=>Number(c.other_user_id)===Number(state.chatId));
    $('#content').innerHTML=header('LET’S TALK','Your messages.','A good introduction is just the beginning.')+(state.contacts.length?
    `<div class="chat-layout"><div class="chat-side"><h3>Conversations</h3>${state.contacts.map(c=>`<button data-action="select-chat" data-id="${c.other_user_id}" class="chat-person ${Number(c.other_user_id)===Number(state.chatId)?'active':''}"><div class="contacts-avatar">${initials(c.other_name)}</div><div><b>${safe(c.other_name)}</b><small>Connected</small></div></button>`).join('')}</div><div class="chat-main"><div class="chat-heading">${safe(person?.other_name||'Conversation')}</div><div class="chat-stream" id="chat-stream">${messages.length?messages.map(m=>`<div class="bubble ${Number(m.sender_id)===Number(state.user.user_id)?'mine':''}">${safe(m.message_body)}<small>${safe(niceTime(m.sent_at))}</small></div>`).join(''):`<div style="margin:auto;text-align:center;color:#9a95a3;font-size:12px">Send the first message ✨</div>`}</div><form class="chat-compose" data-form="send-message"><input aria-label="Message" name="message_body" placeholder="Write a thoughtful message..." maxlength="2000" required><button type="submit" class="button button-primary" aria-label="Send">${icon('send')}</button></form></div></div>`:
    blank('Your inbox is ready','Messages become available once a connection request has been accepted.','connections','View connections'));
    const stream=$('#chat-stream');if(stream)stream.scrollTop=stream.scrollHeight;
  }
  async function renderReports(){
    state.reports=(await api('/api/reports/events')).reports;
    const rows=state.reports;const reg=rows.reduce((n,e)=>n+Number(e.registrations),0),tickets=rows.reduce((n,e)=>n+Number(e.tickets_booked),0),present=rows.reduce((n,e)=>n+Number(e.checked_in),0);
    $('#content').innerHTML=header('YOUR IMPACT IN NUMBERS','Organizer overview.','Insights pulled directly from PostgreSQL, not mock analytics.',button(icon('plus')+' New event','create-event','','button','button-primary'))+
      `<div class="stats-row"><div class="stat-card"><div class="stat-icon">${icon('calendar')}</div><div><div class="stat-num">${rows.length}</div><div class="stat-label">Events hosted</div></div></div><div class="stat-card"><div class="stat-icon alt">${icon('users')}</div><div><div class="stat-num">${num(reg)}</div><div class="stat-label">Total registrations</div></div></div><div class="stat-card"><div class="stat-icon green">${icon('check')}</div><div><div class="stat-num">${num(present)}</div><div class="stat-label">Attendee check-ins</div></div></div></div>`+
      `<div class="section-heading"><div><h2>Event performance</h2><p>Aggregations based on your own events.</p></div><span class="pill">${tickets} booked tickets</span></div>`+
      (rows.length?`<div class="section-card table-wrap"><table class="data-table"><thead><tr><th>EVENT</th><th>REGISTERED</th><th>TICKETS</th><th>CHECK-INS</th><th>OCCUPANCY</th><th>RATING</th><th></th></tr></thead><tbody>${rows.map(e=>`<tr><td><strong>${safe(e.title)}</strong></td><td>${num(e.registrations)}</td><td>${num(e.tickets_booked)}</td><td>${num(e.checked_in)}</td><td><div class="bar-bg" title="${num(e.tickets_booked)} / ${num(e.capacity)}"><div class="bar-fill" style="width:${Math.min(100,Math.max(0,100*Number(e.tickets_booked)/Math.max(1,Number(e.capacity))))}%"></div></div></td><td>${e.average_rating?safe(e.average_rating)+' / 5':'—'}</td><td>${button('View','view-event',e.event_id)}</td></tr>`).join('')}</tbody></table></div>`:blank('No hosting data yet','Create an event to start tracking registrations, bookings and attendance.','create-event','Create event'));
  }
  async function renderProfile(){
    const [user,profile,platforms]=await Promise.all([api('/api/auth/me'),api(`/api/users/${state.user.user_id}`),api('/api/social-platforms')]);state.user=user.user;syncUser();
    const links=profile.social_accounts;
    $('#content').innerHTML=header('YOUR DIGITAL INTRODUCTION','My profile.','The best connections start with an authentic introduction.',button(icon('logout')+' Sign out','logout','','button','button-outline'))+
    `<div class="profile-hero"><div class="profile-big-avatar">${initials(state.user.full_name)}</div><div><div class="eyebrow">EVENTLINK MEMBER</div><h2>${safe(state.user.full_name)}</h2><div class="subtitle">${safe(state.user.university||'Tell your network where you study or work')} · ${safe(state.user.email)}</div></div></div><div class="content-two" style="margin-top:22px"><section class="section-card"><div class="section-heading"><div><h2>About you</h2><p>Shown on your public event profile.</p></div></div><form data-form="save-profile"><div class="field"><label>Full name</label><input name="full_name" value="${safe(state.user.full_name)}" maxlength="120" required></div><div class="field"><label>University / organization</label><input name="university" maxlength="150" value="${safe(state.user.university||'')}" placeholder="e.g. AUCA"></div><div class="field"><label>Short introduction</label><textarea name="bio" maxlength="1500" placeholder="What are you passionate about?">${safe(state.user.bio||'')}</textarea></div><div class="form-actions"><button class="button button-primary" type="submit">Save profile ${icon('check')}</button></div></form></section><section class="section-card"><div class="section-heading"><div><h2>Social profiles</h2><p>You choose what people can see.</p></div></div><div class="item-list" style="margin-bottom:17px">${links.length?links.map(p=>`<div class="detail-row"><div><b>${safe(p.platform_name)}</b><div style="color:#9a95a3;font-size:10px;max-width:250px;overflow:hidden;text-overflow:ellipsis">${safe(p.profile_url)}</div></div>${pill(p.visibility,p.visibility==='public'?'green':'gray')}</div>`).join(''):'<p class="subtitle">No social accounts yet.</p>'}</div><div class="divider"></div><form data-form="save-social"><div class="field"><label>Social network</label><select name="platform_id" required>${platforms.platforms.map(p=>`<option value="${p.platform_id}">${safe(p.platform_name)}</option>`).join('')}</select></div><div class="field"><label>Profile URL</label><input name="profile_url" type="url" required placeholder="https://…" maxlength="600"></div><div class="field"><label>Who can see it?</label><select name="visibility"><option value="public">Everyone</option><option value="connections">Connections only</option><option value="private">Only me</option></select></div><button type="submit" class="button button-soft">${icon('plus')} Add or update social link</button></form></section></div>`;
  }
  function modal(title,content,eyebrow='EVENTLINK',wide=false){
    $('#modal-root').innerHTML=`<div class="modal-backdrop" data-backdrop="true"><div role="dialog" aria-modal="true" aria-label="${safe(title)}" class="modal ${wide?'wide':''}"><header class="modal-header"><div><div class="eyebrow">${safe(eyebrow)}</div><h2>${safe(title)}</h2></div><button class="modal-close" data-action="close-modal" aria-label="Close dialog">${icon('close')}</button></header><div class="modal-body">${content}</div></div></div>`;
    $('.modal-close')?.focus();
  }
  function closeModal(){$('#modal-root').replaceChildren();}
  function eventCreateModal(){
    const start=new Date(Date.now()+7*86400000);start.setMinutes(0,0,0);const end=new Date(start.getTime()+2*3600000);
    const local=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}T${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`;
    modal('Create an event',`<p class="subtitle" style="margin-top:0">Bring people together. Event details will be saved to PostgreSQL.</p><form data-form="create-event"><div class="field"><label>Event name *</label><input name="title" maxlength="180" placeholder="e.g. Youth Innovation Summit" required></div><div class="field"><label>Description</label><textarea name="description" maxlength="3000" placeholder="What makes this gathering special?"></textarea></div><div class="field"><label>Location</label><input name="venue" maxlength="180" placeholder="Venue or city"></div><div class="form-grid"><div class="field"><label>Starts *</label><input type="datetime-local" name="starts_at" value="${local(start)}" required></div><div class="field"><label>Ends *</label><input type="datetime-local" name="ends_at" value="${local(end)}" required></div><div class="field"><label>Capacity *</label><input name="capacity" type="number" min="1" max="100000" value="30" required></div><div class="field"><label>Ticket price (KGS)</label><input name="ticket_price" type="number" step="0.01" min="0" value="0"></div></div><div class="field"><label>Visibility</label><select name="event_status"><option value="published">Published — discoverable</option><option value="draft">Draft — only I can see it</option></select></div><div class="form-actions"><button class="button button-quiet" type="button" data-action="close-modal">Cancel</button><button type="submit" class="button button-primary">${icon('plus')} Create event</button></div></form>`,'HOST AN EXPERIENCE');
  }
  async function eventDetails(id){
    const [data, myData]=await Promise.all([
      api(`/api/events/${id}`), api('/api/my/registrations')
    ]);
    state.mine=myData.registrations;
    const e=data.event,sessions=data.sessions;
    state.eventId=Number(id);
    const myReg=state.mine.find(x=>Number(x.event_id)===Number(id));
    const owner=Number(e.organizer_id)===Number(state.user.user_id);
    const status=e.event_status;
    const upcoming=status==='published'&&new Date(e.starts_at)>new Date();
    const alreadyRegistered=myReg?.status==='confirmed';
    const alreadyBooked=myReg?.ticket_status==='booked';
    const detail=`<div class="event-cover event-detail-banner ${palette(e.event_id)}"><span class="cover-graphic">✳</span><span class="cover-stamp"><b>${new Date(e.starts_at).getDate()}</b><small>${new Date(e.starts_at).toLocaleString('en-US',{month:'short'}).toUpperCase()}</small></span></div><div class="eyebrow">${safe(e.event_status)} · ${safe(e.organizer)}</div><p class="detail-about">${safe(e.description||'A space to connect, share ideas, and meet your next collaborator.')}</p><div class="detail-stats"><span>${icon('calendar')} ${niceDate(e.starts_at)}</span><span>${icon('clock')} ${niceTime(e.starts_at)}</span><span>${icon('pin')} ${safe(e.venue||'Venue TBA')}</span><span>${icon('users')} ${num(e.capacity)} seats</span><span>${icon('ticket')} ${safe(price(e.ticket_price))}</span></div><div class="section-heading" style="margin-top:22px"><div><h2>Event agenda</h2><p>Sessions saved in the database.</p></div>${owner?button(icon('plus')+' Add session','create-session',e.event_id,'button','button-soft'):''}</div>${sessions.length?sessions.map(s=>`<div class="detail-row"><div><b>${safe(s.session_title)}</b><div class="list-row-sub">${safe(s.room||'Room TBA')}</div></div><div style="text-align:right"><b>${niceTime(s.starts_at)} – ${niceTime(s.ends_at)}</b></div></div>`).join(''):'<div class="subtitle">No agenda sessions published yet.</div>'}
      <div class="section-heading" style="margin-top:22px"><h2>Join the conversation</h2></div><div class="detail-actions">${owner?'':upcoming?`${alreadyRegistered?pill('Registered','green'):button('Register','register-event',e.event_id,'button','button-outline')}${alreadyBooked?pill('Ticket confirmed','green'):button(icon('ticket')+' Book ticket','book-ticket',e.event_id,'button','button-primary')}`:''}${button(icon('users')+' Participants','participants',e.event_id)}${status==='completed'?button(icon('star')+' Reviews','reviews',e.event_id):''}</div>${owner?`<div class="detail-actions">${button('Manage status','edit-event',e.event_id,'button','button-soft')}${button('Check attendance','participants',e.event_id,'button','button-outline')}</div>`:''}${myReg?.status==='confirmed'?`<div style="padding-top:16px">${pill('You are registered','green')} ${button('Cancel my registration','cancel-reg',e.event_id,'button','button-danger')}</div>`:''}`;
    modal(e.title,detail,'EVENT DETAILS',true);
  }
  async function viewParticipants(id){
    const data=await api(`/api/events/${id}/participants`);const owner=state.events.find(e=>Number(e.event_id)===Number(id))?.organizer_id===state.user.user_id||(await api(`/api/events/${id}`)).event.organizer_id===state.user.user_id;
    modal('Participant directory',`<p class="subtitle">People registered for this event. Contact requests are sent through the database.</p><div class="item-list">${data.participants.length?data.participants.map(p=>`<div class="list-row"><div class="contacts-avatar">${initials(p.full_name)}</div><div class="list-row-main"><div class="list-row-title">${safe(p.full_name)}</div><div class="list-row-sub">${safe(p.university||'EventLink member')} · ${safe(p.ticket_status||'No ticket booked')}</div></div>${Number(p.user_id)===Number(state.user.user_id)?pill('You','green'):`${button('Profile','view-profile',p.user_id)}${button('Connect','send-contact',p.user_id,'button','button-soft')}`}${owner?button('Check in','check-in',p.registration_id,'button','button-outline'):''}</div>`).join(''):blank('No registrations','The participant list is currently empty.')}</div>`,'COMMUNITY DIRECTORY',true);
  }
  async function viewUser(id){
    const data=await api(`/api/users/${id}`),p=data.profile;
    modal(p.full_name,`<div class="profile-hero" style="padding:19px"><div class="profile-big-avatar">${initials(p.full_name)}</div><div><div class="eyebrow">MEMBER PROFILE</div><h2>${safe(p.full_name)}</h2><p class="subtitle">${safe(p.university||'EventLink community')}</p></div></div><p class="detail-about">${safe(p.bio||'This member has not added a bio yet.')}</p><h3 style="font:800 16px var(--display)">Social profiles</h3>${data.social_accounts.length?data.social_accounts.map(a=>`<div class="detail-row"><b>${safe(a.platform_name)}</b><a class="small-link" href="${safe(a.profile_url)}" target="_blank" rel="noopener noreferrer">Visit profile ${icon('external')}</a></div>`).join(''):'<p class="subtitle">No shared social profiles.</p>'}<div class="detail-actions">${Number(id)===Number(state.user.user_id)?'':data.is_connection?button('Send a message','message-user',id,'button','button-primary'):button('Send contact request','send-contact',id,'button','button-primary')}</div>`,'COMMUNITY PROFILE');
  }
  async function viewReviews(id){
    const data=await api(`/api/events/${id}/reviews`);
    modal('Event reviews',`<p class="subtitle">Real feedback from people who attended.</p>${data.reviews.length?data.reviews.map(r=>`<div class="detail-row"><div><b>${safe(r.full_name)}</b><div class="subtitle">${safe(r.review_text||'No written review')}</div></div><span class="pill">★ ${r.rating}/5</span></div>`).join(''):blank('No reviews yet','Be the first to share a reflection.') }<div class="divider"></div><form data-form="review" data-event-id="${id}"><div class="field"><label>Your rating</label><select name="rating" required><option value="5">★★★★★ — Excellent</option><option value="4">★★★★ — Great</option><option value="3">★★★ — Good</option><option value="2">★★ — Fair</option><option value="1">★ — Poor</option></select></div><div class="field"><label>Your experience</label><textarea name="review_text" placeholder="Tell the community what stood out..." maxlength="1500"></textarea></div><button class="button button-primary" type="submit">Post my review</button></form>`,'COMMUNITY FEEDBACK');
  }
  function sessionModal(id){
    modal('Add an agenda session',`<p class="subtitle">The session must be inside the event's date and time.</p><form data-form="create-session" data-event-id="${id}"><div class="field"><label>Session title</label><input name="session_title" maxlength="180" placeholder="e.g. Keynote and networking" required></div><div class="field"><label>Room</label><input name="room" maxlength="100" placeholder="e.g. Main hall"></div><div class="form-grid"><div class="field"><label>Start</label><input type="datetime-local" name="starts_at" required></div><div class="field"><label>End</label><input type="datetime-local" name="ends_at" required></div></div><div class="form-actions"><button class="button button-primary" type="submit">Add to schedule</button></div></form>`);
  }
  async function editEventModal(id){
    const e=(await api(`/api/events/${id}`)).event;
    modal('Manage event',`<form data-form="edit-event" data-event-id="${id}"><div class="field"><label>Event title</label><input name="title" value="${safe(e.title)}" maxlength="180" required></div><div class="field"><label>Description</label><textarea name="description" maxlength="3000">${safe(e.description||'')}</textarea></div><div class="form-grid"><div class="field"><label>Location</label><input name="venue" value="${safe(e.venue||'')}" maxlength="180"></div><div class="field"><label>Capacity</label><input name="capacity" type="number" min="1" max="100000" value="${e.capacity}" required></div></div><div class="field"><label>Event status</label><select name="event_status">${['draft','published','cancelled','completed'].map(s=>`<option value="${s}" ${e.event_status===s?'selected':''}>${s.charAt(0).toUpperCase()+s.slice(1)}</option>`).join('')}</select></div><div class="form-actions"><button class="button button-primary" type="submit">Save changes</button></div></form>`);
  }
  function authScreen(){
    $('#auth-root').innerHTML=`<div class="auth-backdrop"><section class="auth-art"><div class="auth-brand">event<span>link.</span></div><div class="auth-art-main"><div class="eyebrow" style="color:#c6b2ff">YOUR COMMUNITY STARTS HERE</div><h2>People make everything better.</h2><p>Discover events worth showing up for. Connect with people worth staying in touch with.</p></div><div class="auth-bottom">AUCA DATABASE SYSTEMS · POWERED BY POSTGRESQL</div></section><section class="auth-form-area"><div class="auth-card"><div class="eyebrow">${state.authMode==='login'?'WELCOME BACK':'JOIN THE COMMUNITY'}</div><h1>${state.authMode==='login'?'Good to have you here.':'Something great starts here.'}</h1><p class="subtitle">${state.authMode==='login'?'Log in to explore events, tickets and meaningful connections.':'Create your account and let your next chapter unfold.'}</p><form data-form="auth">${state.authMode==='register'?`<div class="field"><label>Full name</label><input name="full_name" required maxlength="120" autocomplete="name" placeholder="Your full name"></div>`:''}<div class="field"><label>Email address</label><input name="email" type="email" autocomplete="email" required maxlength="254" placeholder="you@example.com"></div><div class="field"><label>Password</label><input name="password" type="password" minlength="${state.authMode==='register'?'10':'1'}" required autocomplete="${state.authMode==='register'?'new-password':'current-password'}" placeholder="${state.authMode==='register'?'At least 10 characters':'Your password'}"></div><button class="button button-primary" style="width:100%" type="submit">${state.authMode==='login'?'Sign in':'Create my account'} ${icon('arrow')}</button></form><p class="auth-switch">${state.authMode==='login'?'New to EventLink?':'Already have an account?'} <button data-action="auth-switch">${state.authMode==='login'?'Join the community':'Sign in instead'}</button></p><div class="auth-notice">${icon('lock')} Your data lives in a real PostgreSQL database. Social links are only shown according to the visibility you choose.</div></div></section></div>`;
  }
  async function performAuth(form){
    const d=Object.fromEntries(new FormData(form));const reg=state.authMode==='register';
    const result=await api(reg?'/api/auth/register':'/api/auth/login',{method:'POST',payload:d});
    state.user=result.user;syncUser();toast(`Welcome ${firstName(state.user.full_name)}!`);navigate('discover');
  }
  async function refreshAfter(action,eventId){
    if(action==='event'){
      state.mine=(await api('/api/my/registrations')).registrations;
      if(state.route==='my-events')await navigate('my-events');else if(state.route==='discover')await navigate('discover');
      await eventDetails(eventId);
    }else await navigate(state.route);
  }
  async function action(name,id){
    switch(name){
      case 'close-modal':closeModal();return;
      case 'toggle-menu':$('#sidebar').classList.toggle('open');return;
      case 'create-event':eventCreateModal();return;
      case 'retry':await navigate(state.route);return;
      case 'clear-search':state.search='';await navigate('discover');return;
      case 'auth-switch':state.authMode=state.authMode==='login'?'register':'login';authScreen();return;
      case 'logout':await api('/api/auth/logout',{method:'POST',payload:{}});state.user=null;state.csrf='';state.authMode='login';await getCSRF();authScreen();closeModal();return;
      case 'view-event':await eventDetails(id);return;
      case 'view-profile':await viewUser(id);return;
      case 'participants':await viewParticipants(id);return;
      case 'reviews':await viewReviews(id);return;
      case 'create-session':sessionModal(id);return;
      case 'edit-event':await editEventModal(id);return;
      case 'register-event':await api(`/api/events/${id}/registrations`,{method:'POST',payload:{}});toast('You’re registered!');await refreshAfter('event',id);return;
      case 'book-ticket':await api(`/api/events/${id}/tickets`,{method:'POST',payload:{}});toast('Ticket booked successfully!');await refreshAfter('event',id);return;
      case 'cancel-reg':if(!window.confirm('Cancel your registration and release your ticket?'))return;await api(`/api/events/${id}/registrations/me`,{method:'DELETE'});toast('Registration cancelled');await refreshAfter('event',id);return;
      case 'send-contact':await api('/api/contacts',{method:'POST',payload:{user_id:Number(id)}});toast('Contact request sent');closeModal();return;
      case 'accept-contact':await api(`/api/contacts/${id}/accept`,{method:'POST',payload:{}});toast('You are now connected!');await navigate('connections');return;
      case 'decline-contact':await api(`/api/contacts/${id}/decline`,{method:'POST',payload:{}});toast('Request declined');await navigate('connections');return;
      case 'message-user':state.chatId=Number(id);closeModal();await navigate('inbox');return;
      case 'select-chat':state.chatId=Number(id);await navigate('inbox');return;
      case 'check-in':await api(`/api/events/${state.eventId}/attendance`,{method:'POST',payload:{registration_id:Number(id)}});toast('Participant checked in');await viewParticipants(state.eventId);return;
      default:return;
    }
  }
  const formData=form=>Object.fromEntries(new FormData(form));
  const iso=v=>{const d=new Date(v);if(Number.isNaN(d.getTime()))throw new Error('Please enter a valid date and time');return d.toISOString();};
  async function submit(form){
    const id=form.dataset.form,d=formData(form);
    if(id==='auth')return performAuth(form);
    if(id==='create-event'){
      d.starts_at=iso(d.starts_at);d.ends_at=iso(d.ends_at);d.capacity=Number(d.capacity);d.ticket_price=Number(d.ticket_price||0);
      const r=await api('/api/events',{method:'POST',payload:d});closeModal();toast('Your event is live!');await navigate('discover');await eventDetails(r.event.event_id);return;
    }
    if(id==='create-session'){
      d.starts_at=iso(d.starts_at);d.ends_at=iso(d.ends_at);await api(`/api/events/${form.dataset.eventId}/sessions`,{method:'POST',payload:d});toast('Session added to agenda');await eventDetails(form.dataset.eventId);return;
    }
    if(id==='edit-event'){
      d.capacity=Number(d.capacity);await api(`/api/events/${form.dataset.eventId}`,{method:'PATCH',payload:d});toast('Event updated');await navigate(state.route);await eventDetails(form.dataset.eventId);return;
    }
    if(id==='save-profile'){
      await api('/api/profile',{method:'PATCH',payload:d});toast('Profile updated');await navigate('profile');return;
    }
    if(id==='save-social'){
      d.platform_id=Number(d.platform_id);await api('/api/profile/social-accounts',{method:'PUT',payload:d});toast('Social profile saved');await navigate('profile');return;
    }
    if(id==='send-message'){
      await api('/api/messages',{method:'POST',payload:{recipient_id:Number(state.chatId),message_body:d.message_body}});await navigate('inbox');return;
    }
    if(id==='review'){
      await api(`/api/events/${form.dataset.eventId}/reviews`,{method:'POST',payload:{rating:Number(d.rating),review_text:d.review_text}});toast('Review posted');await viewReviews(form.dataset.eventId);return;
    }
  }
  let searchTimer;
  document.addEventListener('input', e=>{
    if(e.target.id==='event-search'){
      state.search=e.target.value;
      clearTimeout(searchTimer);searchTimer=setTimeout(()=>updateSearch().catch(ex=>toast(ex.message,true)),250);
    }
  });
  document.addEventListener('click',e=>{
    const nav=e.target.closest('[data-route]');
    if(nav){e.preventDefault();if(!requiredAuth())return;closeModal();navigate(nav.dataset.route);return;}
    if(e.target.dataset.backdrop==='true'){closeModal();return;}
    const tab=e.target.closest('[data-tab]');if(tab){state.tab=tab.dataset.tab;navigate('my-events');return;}
    const el=e.target.closest('[data-action]');if(!el)return;
    e.preventDefault();if(el.disabled)return;el.disabled=true;
    Promise.resolve(action(el.dataset.action,el.dataset.id)).catch(ex=>toast(ex.message,true)).finally(()=>{if(el.isConnected)el.disabled=false;});
  });
  document.addEventListener('submit',e=>{
    const form=e.target.closest('[data-form]');if(!form)return;e.preventDefault();
    const btn=form.querySelector('button[type="submit"]');if(btn?.disabled)return;if(btn)btn.disabled=true;
    submit(form).catch(ex=>toast(ex.message,true)).finally(()=>{if(btn?.isConnected)btn.disabled=false;});
  });
  document.addEventListener('keydown',e=>{if(e.key==='Escape')closeModal();});
  async function init(){
    try{
      await getCSRF();
      try{const r=await api('/api/auth/me');state.user=r.user;}catch(e){if(!e.message.includes('Sign in required'))throw e;}
      if(state.user){syncUser();await navigate('discover');}else{authScreen();$('#content').innerHTML='';}
    }catch(e){
      $('#content').innerHTML=blank('Unable to connect to EventLink',e.message,'retry','Retry connection');toast(e.message,true);
      authScreen();
    }
  }
  init();
})();
