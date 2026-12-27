/* ============================================================
   Evacuation Drill Manager (real app, browser-only)
   Classic script, no modules, no server, no internet.
   Data stored only in this browser (localStorage).
   All data is user-entered or fictional seed data.
   ============================================================ */
"use strict";

/* ---------------- Constants ---------------- */
var STATUS_OPTS = ["safe","missing","needs-help","unknown"];
var STATUS_LABELS = { "safe":"Safe", "missing":"Missing", "needs-help":"Needs help", "unknown":"Unknown" };
var STATUS_ICONS = { "safe":"ic-check-circle", "missing":"ic-x-circle", "needs-help":"ic-lifebuoy", "unknown":"ic-help" };
var ROLES = [
  { id:"admin", name:"Admin", desc:"Start/end drills, edit instructions, manage buildings, people, roll call, data tools." },
  { id:"warden", name:"Warden", desc:"Start/end drills, manage roll call. Views maps, instructions, log. No data tools." },
  { id:"occupant", name:"Occupant", desc:"Read-only: views status, maps, instructions, log." }
];
var ROLE_PERMS = {
  admin:    { drill:true, rollcall:true, instructions:true, buildings:true, people:true, data:true },
  warden:   { drill:true, rollcall:true, instructions:false, buildings:false, people:false, data:false },
  occupant: { drill:false, rollcall:false, instructions:false, buildings:false, people:false, data:false }
};

/* ---------------- Storage ---------------- */
var LS_KEY = "evacDrillData_v2";
var data = null;

function uid() { return "id-" + Math.random().toString(36).slice(2,10) + Date.now().toString(36); }

function defaultData() {
  var b1 = { id: uid(), name: "Tower A", floors: [
    { id: uid(), number: 1, rooms: [{id:uid(),name:"Lobby"},{id:uid(),name:"Office"},{id:uid(),name:"Labs"}],
      exits: [{id:uid(),name:"Exit A (stairs)"},{id:uid(),name:"Exit B (door)"}],
      assembly: [{id:uid(),name:"AP 1 · North field"}] },
    { id: uid(), number: 2, rooms: [{id:uid(),name:"Office"},{id:uid(),name:"Labs"},{id:uid(),name:"Stair hall"}],
      exits: [{id:uid(),name:"Exit C (stairs)"}],
      assembly: [{id:uid(),name:"AP 1 · North field"}] }
  ]};
  var b2 = { id: uid(), name: "Tower B", floors: [
    { id: uid(), number: 1, rooms: [{id:uid(),name:"Office"},{id:uid(),name:"Meeting room"},{id:uid(),name:"Storage"}],
      exits: [{id:uid(),name:"Exit D (door)"}],
      assembly: [{id:uid(),name:"AP 2 · East lot"}] }
  ]};
  return {
    role: "admin",
    buildings: [b1,b2],
    people: [
      { id: uid(), name:"Alex P.", role:"Occupant", buildingId:b1.id, floorId:b1.floors[0].id, roomId:b1.floors[0].rooms[0].id, needsHelp:false },
      { id: uid(), name:"Sam R.", role:"Occupant", buildingId:b1.id, floorId:b1.floors[0].id, roomId:b1.floors[0].rooms[1].id, needsHelp:false },
      { id: uid(), name:"Lee W.", role:"Warden", buildingId:b1.id, floorId:b1.floors[1].id, roomId:b1.floors[1].rooms[0].id, needsHelp:false },
      { id: uid(), name:"Jordan M.", role:"Occupant", buildingId:b2.id, floorId:b2.floors[0].id, roomId:b2.floors[0].rooms[0].id, needsHelp:true }
    ],
    drills: [],
    activeDrillId: null,
    rollcall: {},   // drillId -> { personId: status }
    instructions: { "": "1. Stay calm.\n2. Leave by nearest exit.\n3. Do not use lifts.\n4. Walk to assembly point.\n5. Report to warden.\n6. Wait for all-clear." },
    events: []
  };
}

function loadData() {
  try {
    var raw = localStorage.getItem(LS_KEY);
    if (!raw) { data = defaultData(); saveData(); return; }
    var parsed = JSON.parse(raw);
    if (parsed && typeof parsed === "object" && Array.isArray(parsed.buildings)) {
      data = parsed;
      if (!data.role || !ROLE_PERMS[data.role]) data.role = "admin";
      if (!data.people) data.people = [];
      if (!data.drills) data.drills = [];
      if (!data.rollcall) data.rollcall = {};
      if (!data.instructions) data.instructions = { "": "" };
      if (!data.events) data.events = [];
      return;
    }
    data = defaultData(); saveData();
  } catch (e) { data = defaultData(); saveData(); }
}

function saveData() {
  try { localStorage.setItem(LS_KEY, JSON.stringify(data)); }
  catch (e) { showMsg("data-message", "Could not save: " + e.message, "error"); }
}

/* ---------------- Helpers ---------------- */
function logEvent(type, message) {
  data.events.push({ ts: new Date().toISOString(), type: type, message: message });
  saveData();
  renderLog(); renderDashboard();
}

function showMsg(id, text, kind) {
  var el = document.getElementById(id);
  if (!el) return;
  el.textContent = text;
  el.className = "msg" + (kind ? " " + kind : "");
}
function clearMsg(id) {
  var el = document.getElementById(id);
  if (!el) return;
  el.textContent = ""; el.className = "msg";
}

function fmtTime(iso) {
  if (!iso) return "";
  try { return new Date(iso).toLocaleString(undefined, { day:"2-digit", month:"short", hour:"2-digit", minute:"2-digit" }); }
  catch(e){ return iso; }
}
function durationText(s,e){
  var a=new Date(s).getTime(), b=new Date(e).getTime(), ms=b-a;
  if (isNaN(ms)||ms<0) return "";
  var m=Math.floor(ms/60000), sec=Math.floor((ms%60000)/1000);
  if (m>=60) return Math.floor(m/60)+" h "+(m%60)+" min";
  return m+" min "+sec+" sec";
}
function rolePerms(){ return ROLE_PERMS[data.role] || ROLE_PERMS.occupant; }
function isDrillActive(){ return !!data.activeDrillId; }
function getBuilding(id){ for(var i=0;i<data.buildings.length;i++) if(data.buildings[i].id===id) return data.buildings[i]; return null; }
function getFloor(bid,fid){ var b=getBuilding(bid); if(!b) return null; for(var i=0;i<b.floors.length;i++) if(b.floors[i].id===fid) return b.floors[i]; return null; }
function getRoom(bid,fid,rid){ var f=getFloor(bid,fid); if(!f) return null; for(var i=0;i<f.rooms.length;i++) if(f.rooms[i].id===rid) return f.rooms[i]; return null; }
function activeDrill(){ if(!data.activeDrillId) return null; for(var i=0;i<data.drills.length;i++) if(data.drills[i].id===data.activeDrillId) return data.drills[i]; return null; }

/* ---------------- Navigation ---------------- */
var SCREENS = ["dashboard","drill","rollcall","buildings","people","instructions","reports","simulator","roles"];
var DEFAULT_SCREEN = "dashboard";

function showScreen(name) {
  if (SCREENS.indexOf(name) === -1) name = DEFAULT_SCREEN;
  SCREENS.forEach(function(s){
    var el = document.getElementById("screen-"+s);
    if (el) el.hidden = (s !== name);
  });
  SCREENS.forEach(function(s){
    var b = document.querySelector('.nav-btn[data-nav="'+s+'"]');
    if (b){ if(s===name) b.setAttribute("aria-current","page"); else b.removeAttribute("aria-current"); }
  });
  closeSidebar();
  if (typeof simOnScreenChanged === "function") simOnScreenChanged(name);
  if (location.hash !== "#"+name) history.replaceState(null,"","#"+name);
  var h = document.getElementById(name+"-h");
  if (h){ h.setAttribute("tabindex","-1"); h.focus(); }
  window.scrollTo(0,0);
  if (name==="dashboard") renderDashboard();
  if (name==="drill") renderDrill();
  if (name==="rollcall") renderRollcall();
  if (name==="buildings") renderBuildings();
  if (name==="people") renderPeople();
  if (name==="instructions") renderInstructions();
  if (name==="reports") renderReports();
  if (name==="roles") renderRoles();
}

function bindNavigation() {
  document.querySelectorAll(".nav-btn").forEach(function(b){
    b.addEventListener("click", function(){ showScreen(b.getAttribute("data-nav")); });
  });
  window.addEventListener("hashchange", function(){
    var h = location.hash.replace(/^#/,"");
    showScreen(SCREENS.indexOf(h)!==-1 ? h : DEFAULT_SCREEN);
  });
  var toggle = document.getElementById("menu-toggle");
  if (toggle) toggle.addEventListener("click", function(){
    var sb = document.getElementById("sidebar");
    var open = sb.classList.toggle("open");
    toggle.setAttribute("aria-expanded", open?"true":"false");
  });
}
function closeSidebar() {
  var sb = document.getElementById("sidebar");
  var toggle = document.getElementById("menu-toggle");
  if (sb && sb.classList.contains("open")) { sb.classList.remove("open"); if(toggle) toggle.setAttribute("aria-expanded","false"); }
}

/* ---------------- Dashboard ---------------- */
function fillSelect(sel, options, keepValue) {
  if (!sel) return;
  var prev = keepValue ? sel.value : null;
  sel.innerHTML = "";
  options.forEach(function(o){
    var el = document.createElement("option");
    el.value = o.value; el.textContent = o.text;
    sel.appendChild(el);
  });
  if (prev && options.some(function(o){return o.value===prev;})) sel.value = prev;
}

function buildingOptions() {
  return data.buildings.map(function(b){ return { value:b.id, text:b.name }; });
}

function renderDashboard() {
  var ad = activeDrill();
  var sc = document.getElementById("status-card");
  var st = document.getElementById("status-text");
  var sd = document.getElementById("status-detail");
  var sm = document.getElementById("status-meta");
  var si = document.getElementById("status-icon");
  var useEl = si ? si.querySelector("use") : null;
  if (ad) {
    st.textContent = ad.type + " drill";
    sd.textContent = "A drill is running. This is training — not a real emergency.";
    if (useEl) useEl.setAttribute("href","#ic-alert");
    sc.setAttribute("data-status","drill");
    sm.textContent = "Started " + fmtTime(ad.startedAt);
  } else {
    var last = data.drills.length ? data.drills[data.drills.length-1] : null;
    st.textContent = "Normal";
    sd.textContent = "All areas clear. No drill in progress.";
    if (useEl) useEl.setAttribute("href","#ic-check-circle");
    sc.setAttribute("data-status","normal");
    sm.textContent = last && last.endedAt ? "Last drill ended " + fmtTime(last.endedAt) : "";
  }
  document.getElementById("dash-buildings").textContent = data.buildings.length;
  document.getElementById("dash-people").textContent = data.people.length;
  document.getElementById("dash-drills").textContent = data.drills.length;
  var roleNameEl = document.getElementById("role-name");
  if (roleNameEl) roleNameEl.textContent = data.role.charAt(0).toUpperCase() + data.role.slice(1);
  // open roll call = active drill with unmarked people
  var openRc = 0;
  if (ad) {
    var rc = data.rollcall[ad.id] || {};
    data.people.forEach(function(p){ if(!rc[p.id]) openRc++; });
  }
  document.getElementById("dash-openrc").textContent = openRc;

  var ul = document.getElementById("dash-events");
  var empty = document.getElementById("dash-empty");
  ul.innerHTML = "";
  if (!data.events.length) { empty.hidden = false; return; }
  empty.hidden = true;
  data.events.slice().reverse().slice(0,8).forEach(function(ev){
    var li = document.createElement("li");
    var t = document.createElement("span"); t.className="event-time"; t.textContent=fmtTime(ev.ts);
    var ty = document.createElement("span"); ty.className="event-type"; ty.textContent=ev.type;
    var m = document.createElement("span"); m.className="event-msg"; m.textContent=ev.message;
    li.appendChild(t); li.appendChild(ty); li.appendChild(m);
    ul.appendChild(li);
  });
}

/* ---------------- Drill ---------------- */
function renderDrill() {
  var ad = activeDrill();
  var startBtn = document.getElementById("btn-start-drill");
  var endBtn = document.getElementById("btn-end-drill");
  var p = rolePerms();
  if (startBtn) startBtn.disabled = (!p.drill || !!ad);
  if (endBtn) endBtn.disabled = (!p.drill || !ad);
  // building select (rebuilt each visit, keeps choice)
  var bs = document.getElementById("drill-building");
  if (bs) fillSelect(bs, buildingOptions(), true);
  var ac = document.getElementById("active-drill");
  var acb = document.getElementById("active-drill-body");
  if (ad && ac && acb) {
    ac.hidden = false;
    acb.innerHTML = "<strong>"+ad.name+"</strong> ("+ad.type+")<br>Building: "+(getBuilding(ad.buildingId)?getBuilding(ad.buildingId).name:ad.buildingId)+"<br>Started: "+fmtTime(ad.startedAt);
  } else if (ac) { ac.hidden = true; }
}

function bindDrill() {
  var startBtn = document.getElementById("btn-start-drill");
  var endBtn = document.getElementById("btn-end-drill");
  if (startBtn) startBtn.addEventListener("click", function(){ openDrillConfirm("start"); });
  if (endBtn) endBtn.addEventListener("click", function(){ openDrillConfirm("end"); });
  var c1 = document.getElementById("confirm-start-drill");
  var c2 = document.getElementById("confirm-end-drill");
  var cn = document.getElementById("drill-confirm-no");
  if (c1) c1.addEventListener("click", function(){
    var name = (document.getElementById("drill-name").value || "Drill").trim();
    var type = document.getElementById("drill-type").value;
    var bid = document.getElementById("drill-building").value;
    var notes = document.getElementById("drill-notes").value.trim();
    var drill = { id: uid(), name: name, type: type, buildingId: bid, notes: notes, startedAt: new Date().toISOString(), endedAt: null };
    data.drills.push(drill);
    data.activeDrillId = drill.id;
    data.rollcall[drill.id] = {};
    saveData();
    logEvent("drill-start", name + " ("+type+") started");
    closeDrillConfirm();
    renderDrill(); renderDashboard();
    showMsg("drill-msg","Drill started. No real alerts sent.","ok");
  });
  if (c2) c2.addEventListener("click", function(){
    var ad = activeDrill();
    if (ad) { ad.endedAt = new Date().toISOString(); }
    data.activeDrillId = null;
    saveData();
    logEvent("drill-end", (ad?ad.name:"Drill") + " ended");
    closeDrillConfirm();
    renderDrill(); renderDashboard();
    showMsg("drill-msg","Drill ended. Status Normal.","ok");
  });
  if (cn) cn.addEventListener("click", function(){ closeDrillConfirm(); showMsg("drill-msg","Cancelled. No changes.","ok"); });
}
function openDrillConfirm(mode) {
  var panel = document.getElementById("drill-confirm");
  var t = document.getElementById("drill-confirm-text");
  var c1 = document.getElementById("confirm-start-drill");
  var c2 = document.getElementById("confirm-end-drill");
  if (mode === "start") { c1.hidden=false; c2.hidden=true; t.textContent="Confirm starting a drill. No real alerts are sent."; }
  else { c1.hidden=true; c2.hidden=false; t.textContent="Confirm ending the drill. Returns to Normal."; }
  panel.hidden = false;
}
function closeDrillConfirm() { var p=document.getElementById("drill-confirm"); if(p) p.hidden=true; }

/* ---------------- Roll call ---------------- */
var rcSearch = "";
var rcFloorFilter = "";

function renderRollcall() {
  var list = document.getElementById("rollcall-list");
  var empty = document.getElementById("rollcall-empty");
  var banner = document.getElementById("rollcall-banner");
  var clearBtn = document.getElementById("btn-clear-rollcall");
  var ad = activeDrill();
  var canEdit = rolePerms().rollcall;
  if (clearBtn) clearBtn.disabled = !canEdit;
  if (banner) {
    banner.textContent = ad ? ("Roll call for: " + ad.name) : "No active drill. Start a drill first, or view people.";
    banner.className = "msg" + (ad?"":" ");
  }
  var rc = ad ? (data.rollcall[ad.id] || {}) : {};
  var floorSel = document.getElementById("rollcall-floor-filter");
  if (floorSel) {
    var floorOpts = [{ value:"", text:"All floors" }];
    data.buildings.forEach(function(b){
      b.floors.forEach(function(f){ floorOpts.push({ value:f.id, text:b.name+" F"+f.number }); });
    });
    fillSelect(floorSel, floorOpts, true);
    if (rcFloorFilter && !floorOpts.some(function(o){return o.value===rcFloorFilter;})) { rcFloorFilter = ""; floorSel.value = ""; }
  }

  list.innerHTML = "";
  var shown = 0;
  data.people.forEach(function(p){
    if (rcFloorFilter && p.floorId !== rcFloorFilter) return;
    var hay = (p.name+" "+(getBuilding(p.buildingId)?getBuilding(p.buildingId).name:"")+" "+(getFloor(p.buildingId,p.floorId)?getFloor(p.buildingId,p.floorId).number:"")+" "+(getRoom(p.buildingId,p.floorId,p.roomId)?getRoom(p.buildingId,p.floorId,p.roomId).name:"")).toLowerCase();
    if (rcSearch && hay.indexOf(rcSearch.toLowerCase())===-1) return;
    shown++;
    var row = document.createElement("div");
    row.className = "person-row";
    var info = document.createElement("div");
    var nm = document.createElement("div"); nm.className="person-name"; nm.textContent = p.name + (p.needsHelp?" (needs assist)":"");
    var mt = document.createElement("div"); mt.className="person-meta";
    var b=getBuilding(p.buildingId), f=getFloor(p.buildingId,p.floorId), r=getRoom(p.buildingId,p.floorId,p.roomId);
    mt.textContent = (b?b.name:"?")+" · Floor "+(f?f.number:"?")+" · "+(r?r.name:"?");
    info.appendChild(nm); info.appendChild(mt);
    var btns = document.createElement("div"); btns.className="person-status-btns"; btns.setAttribute("role","group");
    btns.setAttribute("aria-label","Status for "+p.name);
    var cur = rc[p.id];
    STATUS_OPTS.forEach(function(s){
      var b2 = document.createElement("button");
      b2.type="button"; b2.className="status-btn";
      b2.disabled = !canEdit || !ad;
      b2.setAttribute("aria-pressed", String(cur===s));
      b2.innerHTML = '<svg class="ic" aria-hidden="true"><use href="#'+STATUS_ICONS[s]+'"></use></svg><span>'+STATUS_LABELS[s]+'</span>';
      b2.addEventListener("click", function(){ setPersonStatus(p.id, s); });
      btns.appendChild(b2);
    });
    row.appendChild(info); row.appendChild(btns);
    list.appendChild(row);
  });
  if (empty) empty.hidden = (shown !== 0);
  renderRollcallTotals(ad, rc);
}

function setPersonStatus(pid, sid) {
  var ad = activeDrill();
  if (!ad || !rolePerms().rollcall) return;
  if (!data.rollcall[ad.id]) data.rollcall[ad.id] = {};
  data.rollcall[ad.id][pid] = sid;
  saveData();
  var p = data.people.filter(function(x){return x.id===pid;})[0];
  logEvent("rollcall", (p?p.name:pid) + " marked " + STATUS_LABELS[sid]);
  renderRollcall();
  renderDashboard();
}

function renderRollcallTotals(ad, rc) {
  var el = document.getElementById("rollcall-totals");
  if (!el) return;
  if (!ad) { el.textContent = "Start a drill to record roll call."; return; }
  rc = rc || data.rollcall[ad.id] || {};
  var counts = { safe:0, missing:0, "needs-help":0, unknown:0, marked:0 };
  data.people.forEach(function(p){ var s=rc[p.id]; if(s){ counts[s]++; counts.marked++; } });
  el.textContent = "Safe: "+counts.safe+" · Missing: "+counts.missing+" · Needs help: "+counts["needs-help"]+" · Unknown: "+counts.unknown+" ("+counts.marked+" of "+data.people.length+" marked)";
}

function bindRollcall() {
  var search = document.getElementById("rollcall-search");
  if (search) search.addEventListener("input", function(){ rcSearch = search.value; renderRollcall(); });
  var ff = document.getElementById("rollcall-floor-filter");
  if (ff) ff.addEventListener("change", function(){ rcFloorFilter = ff.value; renderRollcall(); });
  var clearBtn = document.getElementById("btn-clear-rollcall");
  if (clearBtn) clearBtn.addEventListener("click", function(){
    var ad = activeDrill();
    if (!ad || !rolePerms().rollcall) return;
    data.rollcall[ad.id] = {};
    saveData();
    logEvent("rollcall","Roll call cleared");
    renderRollcall(); renderDashboard();
    showMsg("rollcall-banner","Statuses cleared.","ok");
  });
}

/* ---------------- Buildings ---------------- */
var selBuildingId = null;

function renderBuildings() {
  var list = document.getElementById("building-list");
  if (!list) return;
  list.innerHTML = "";
  data.buildings.forEach(function(b){
    var btn = document.createElement("button");
    btn.type="button"; btn.className="building-btn";
    btn.setAttribute("aria-pressed", String(b.id===selBuildingId));
    btn.innerHTML = '<svg class="ic" aria-hidden="true"><use href="#ic-building"/></svg><span class="building-info"><span class="building-name">'+b.name+'</span><span class="building-note">'+b.floors.length+' floor(s)</span></span>';
    btn.addEventListener("click", function(){ selBuildingId=b.id; renderBuildings(); renderBuildingEditor(); });
    list.appendChild(btn);
  });
  if (!selBuildingId && data.buildings.length) { selBuildingId = data.buildings[0].id; renderBuildings(); }
  renderBuildingEditor();
}

function renderBuildingEditor() {
  var title = document.getElementById("editor-title");
  var body = document.getElementById("editor-body");
  if (!body) return;
  var b = getBuilding(selBuildingId);
  if (!b) { title.textContent="Select a building"; body.innerHTML=""; return; }
  title.textContent = b.name;
  var p = rolePerms();
  var html = "";
  html += '<div class="form-row"><label class="field-label">Name</label><input type="text" id="bedit-name" value="'+escapeHtml(b.name)+'" '+(p.buildings?"":"disabled")+'>';
  if (p.buildings) html += '<button type="button" class="btn" id="bedit-save-name">Save name</button>';
  html += '</div>';
  html += '<h4>Floors</h4>';
  b.floors.forEach(function(f){
    html += '<div class="floor-block"><strong>Floor '+f.number+'</strong>';
    html += '<div class="form-row"><label class="field-label">Rooms (comma separated)</label><input type="text" data-floor="'+f.id+'" class="floor-rooms" value="'+escapeHtml(f.rooms.map(function(r){return r.name;}).join(", "))+'" '+(p.buildings?"":"disabled")+'></div>';
    html += '<div class="form-row"><label class="field-label">Exits (comma separated)</label><input type="text" data-floor="'+f.id+'" class="floor-exits" value="'+escapeHtml(f.exits.map(function(x){return x.name;}).join(", "))+'" '+(p.buildings?"":"disabled")+'></div>';
    html += '<div class="form-row"><label class="field-label">Assembly points (comma separated)</label><input type="text" data-floor="'+f.id+'" class="floor-asm" value="'+escapeHtml(f.assembly.map(function(a){return a.name;}).join(", "))+'" '+(p.buildings?"":"disabled")+'></div>';
    if (p.buildings) html += '<button type="button" class="btn" data-savefloor="'+f.id+'">Save floor '+f.number+'</button>';
    html += '</div>';
  });
  if (p.buildings) {
    html += '<div class="btn-row"><button type="button" class="btn" id="bedit-add-floor">Add floor</button>';
    html += '<button type="button" class="btn" id="bedit-del-building">Delete building</button></div>';
  }
  body.innerHTML = html;

  if (p.buildings) {
    var saveName = document.getElementById("bedit-save-name");
    if (saveName) saveName.addEventListener("click", function(){
      b.name = document.getElementById("bedit-name").value.trim() || b.name;
      saveData(); renderBuildings(); renderBuildingEditor(); showMsg("buildings-msg","Name saved.","ok");
    });
    body.querySelectorAll("[data-savefloor]").forEach(function(btn){
      btn.addEventListener("click", function(){
        var fid = btn.getAttribute("data-savefloor");
        var f = getFloor(b.id, fid);
        var rooms = body.querySelector('.floor-rooms[data-floor="'+fid+'"]').value.split(",").map(function(s){return s.trim();}).filter(Boolean);
        var exits = body.querySelector('.floor-exits[data-floor="'+fid+'"]').value.split(",").map(function(s){return s.trim();}).filter(Boolean);
        var asms = body.querySelector('.floor-asm[data-floor="'+fid+'"]').value.split(",").map(function(s){return s.trim();}).filter(Boolean);
        f.rooms = rooms.map(function(n){return {id:uid(),name:n};});
        f.exits = exits.map(function(n){return {id:uid(),name:n};});
        f.assembly = asms.map(function(n){return {id:uid(),name:n};});
        saveData(); showMsg("buildings-msg","Floor saved.","ok");
      });
    });
    var addFloor = document.getElementById("bedit-add-floor");
    if (addFloor) addFloor.addEventListener("click", function(){
      var num = b.floors.length ? b.floors[b.floors.length-1].number+1 : 1;
      b.floors.push({ id:uid(), number:num, rooms:[{id:uid(),name:"Room"}], exits:[{id:uid(),name:"Exit"}], assembly:[{id:uid(),name:"Assembly point"}] });
      saveData(); renderBuildingEditor(); showMsg("buildings-msg","Floor added.","ok");
    });
    var delB = document.getElementById("bedit-del-building");
    if (delB) delB.addEventListener("click", function(){
      if (!confirm("Delete this building and all its data references?")) return;
      data.buildings = data.buildings.filter(function(x){return x.id!==b.id;});
      selBuildingId = data.buildings.length ? data.buildings[0].id : null;
      saveData(); renderBuildings(); showMsg("buildings-msg","Building deleted.","ok");
    });
  }
}

function bindBuildings() {
  var addBtn = document.getElementById("btn-add-building");
  if (addBtn) addBtn.addEventListener("click", function(){
    if (!rolePerms().buildings) return;
    var name = prompt("Building name:");
    if (!name) return;
    var b = { id: uid(), name: name.trim(), floors: [{ id: uid(), number: 1, rooms:[{id:uid(),name:"Room"}], exits:[{id:uid(),name:"Exit"}], assembly:[{id:uid(),name:"Assembly point"}] }] };
    data.buildings.push(b);
    selBuildingId = b.id;
    saveData(); renderBuildings(); showMsg("buildings-msg","Building added.","ok");
  });
}

function escapeHtml(s){ return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;"); }

/* ---------------- People ---------------- */
function renderPeople() {
  var bs = document.getElementById("person-building");
  if (bs) fillSelect(bs, buildingOptions(), true);
  populatePersonFloorRoom();
  var list = document.getElementById("people-list");
  if (list) {
    list.innerHTML = "";
    data.people.forEach(function(p){
      var b=getBuilding(p.buildingId), f=getFloor(p.buildingId,p.floorId), r=getRoom(p.buildingId,p.floorId,p.roomId);
      var row = document.createElement("div"); row.className="person-row";
      var info = document.createElement("div");
      var nm = document.createElement("div"); nm.className="person-name"; nm.textContent = p.name;
      var mt = document.createElement("div"); mt.className="person-meta"; mt.textContent = (b?b.name:"?")+" · F"+(f?f.number:"?")+" · "+(r?r.name:"?")+(p.needsHelp?" · needs assist":"");
      info.appendChild(nm); info.appendChild(mt);
      row.appendChild(info);
      if (rolePerms().people) {
        var del = document.createElement("button"); del.type="button"; del.className="btn"; del.textContent="Delete";
        del.addEventListener("click", function(){
          if (!confirm("Delete "+p.name+"?")) return;
          data.people = data.people.filter(function(x){return x.id!==p.id;});
          saveData(); renderPeople(); showMsg("people-msg","Deleted.","ok");
        });
        row.appendChild(del);
      }
      list.appendChild(row);
    });
  }
}
function populatePersonFloorRoom() {
  var bs = document.getElementById("person-building");
  var fs = document.getElementById("person-floor");
  var rs = document.getElementById("person-room");
  if (!bs||!fs||!rs) return;
  var b = getBuilding(bs.value);
  fs.innerHTML = ""; rs.innerHTML = "";
  if (!b) return;
  b.floors.forEach(function(f){ var o=document.createElement("option"); o.value=f.id; o.textContent="Floor "+f.number; fs.appendChild(o); });
  function fillRooms(){ var f=getFloor(bs.value, fs.value); rs.innerHTML=""; if(!f) return; f.rooms.forEach(function(r){ var o=document.createElement("option"); o.value=r.id; o.textContent=r.name; rs.appendChild(o); }); }
  fs.onchange = fillRooms; fillRooms();
}

function bindPeople() {
  var btn = document.getElementById("btn-add-person");
  if (btn) btn.addEventListener("click", function(){
    if (!rolePerms().people) return;
    var name = document.getElementById("person-name").value.trim();
    if (!name) { showMsg("people-msg","Enter a name.","error"); return; }
    var p = { id: uid(), name: name, role: document.getElementById("person-role").value,
      buildingId: document.getElementById("person-building").value,
      floorId: document.getElementById("person-floor").value,
      roomId: document.getElementById("person-room").value,
      needsHelp: document.getElementById("person-help").checked };
    data.people.push(p);
    document.getElementById("person-name").value = "";
    document.getElementById("person-help").checked = false;
    saveData(); renderPeople(); showMsg("people-msg","Person added.","ok");
  });
}

/* ---------------- Instructions ---------------- */
function renderInstructions() {
  var sel = document.getElementById("instr-building");
  if (sel) {
    var instrOpts = [{ value:"", text:"General (all buildings)" }].concat(buildingOptions());
    fillSelect(sel, instrOpts, true);
  }
  var key = sel ? sel.value : "";
  var ta = document.getElementById("instructions-text");
  if (ta) { ta.value = data.instructions[key] || ""; ta.readOnly = !rolePerms().instructions; }
  var save = document.getElementById("btn-save-instructions");
  if (save) save.disabled = !rolePerms().instructions;
}
function bindInstructions() {
  var sel = document.getElementById("instr-building");
  if (sel) sel.addEventListener("change", renderInstructions);
  var save = document.getElementById("btn-save-instructions");
  if (save) save.addEventListener("click", function(){
    if (!rolePerms().instructions) { showMsg("instructions-message","Read-only role.","error"); return; }
    var key = sel.value;
    data.instructions[key] = document.getElementById("instructions-text").value;
    saveData(); logEvent("instructions","Instructions updated");
    showMsg("instructions-message","Saved on this device.","ok");
  });
}

/* ---------------- Reports & log ---------------- */
function renderReports() {
  var hist = document.getElementById("drill-history");
  if (hist) {
    hist.innerHTML = "";
    data.drills.slice().reverse().forEach(function(d){
      var row = document.createElement("div"); row.className="person-row";
      var info = document.createElement("div");
      var nm = document.createElement("div"); nm.className="person-name"; nm.textContent = d.name+" ("+d.type+")";
      var mt = document.createElement("div"); mt.className="person-meta";
      mt.textContent = (getBuilding(d.buildingId)?getBuilding(d.buildingId).name:"?")+" · "+fmtTime(d.startedAt)+(d.endedAt?" → "+fmtTime(d.endedAt)+" ("+durationText(d.startedAt,d.endedAt)+")":" (running)");
      info.appendChild(nm); info.appendChild(mt);
      row.appendChild(info);
      hist.appendChild(row);
    });
  }
  renderLog();
  renderSummary();
}
function renderSummary() {
  var body = document.getElementById("drill-summary-body");
  var printBody = document.getElementById("print-summary-body");
  var ad = activeDrill();
  var d = ad || (data.drills.length ? data.drills[data.drills.length-1] : null);
  var html = "";
  if (!d) { html = "<p>No drill recorded yet.</p>"; }
  else {
    html += "<p><strong>Name:</strong> "+escapeHtml(d.name)+"</p>";
    html += "<p><strong>Type:</strong> "+escapeHtml(d.type)+"</p>";
    html += "<p><strong>Building:</strong> "+escapeHtml(getBuilding(d.buildingId)?getBuilding(d.buildingId).name:d.buildingId)+"</p>";
    html += "<p><strong>Started:</strong> "+fmtTime(d.startedAt)+"</p>";
    html += "<p><strong>Ended:</strong> "+(d.endedAt?fmtTime(d.endedAt):"running")+"</p>";
    if (d.endedAt) html += "<p><strong>Duration:</strong> "+durationText(d.startedAt,d.endedAt)+"</p>";
    var rc = data.rollcall[d.id] || {};
    var counts = {safe:0,missing:0,"needs-help":0,unknown:0,marked:0};
    data.people.forEach(function(p){ var s=rc[p.id]; if(s){counts[s]++;counts.marked++;} });
    html += "<p><strong>Roll call:</strong> Safe "+counts.safe+", Missing "+counts.missing+", Needs help "+counts["needs-help"]+", Unknown "+counts.unknown+" ("+counts.marked+" of "+data.people.length+")</p>";
  }
  if (body) body.innerHTML = html;
  if (printBody) printBody.innerHTML = html;
}
function renderLog() {
  var ul = document.getElementById("event-log");
  var empty = document.getElementById("log-empty");
  if (!ul) return;
  ul.innerHTML = "";
  if (!data.events.length) { if (empty) empty.hidden = false; return; }
  if (empty) empty.hidden = true;
  data.events.slice().reverse().forEach(function(ev){
    var li = document.createElement("li");
    var t = document.createElement("span"); t.className="event-time"; t.textContent=fmtTime(ev.ts);
    var ty = document.createElement("span"); ty.className="event-type"; ty.textContent=ev.type;
    var m = document.createElement("span"); m.className="event-msg"; m.textContent=ev.message;
    li.appendChild(t); li.appendChild(ty); li.appendChild(m);
    ul.appendChild(li);
  });
}

function bindReports() {
  var printBtn = document.getElementById("btn-print-summary");
  if (printBtn) printBtn.addEventListener("click", function(){ window.print(); });
  var clearBtn = document.getElementById("btn-clear-log");
  if (clearBtn) clearBtn.addEventListener("click", function(){
    if (!confirm("Clear the event log?")) return;
    data.events = []; saveData(); renderLog(); renderDashboard(); showMsg("data-message","Log cleared.","ok");
  });
}

/* ---------------- Roles & data ---------------- */
function renderRoles() {
  var cards = document.getElementById("role-cards");
  if (cards) {
    cards.innerHTML = "";
    ROLES.forEach(function(r){
      var c = document.createElement("div"); c.className="stat-card";
      c.innerHTML = "<h4>"+r.name+"</h4><div class='stat-body'>"+r.desc+"</div>";
      var btn = document.createElement("button"); btn.type="button"; btn.className="btn"; btn.textContent="Use this role";
      btn.addEventListener("click", function(){ data.role = r.id; saveData(); renderRoles(); renderDashboard(); showMsg("data-message","Role: "+r.name,"ok"); });
      c.appendChild(btn);
      cards.appendChild(c);
    });
  }
}

function bindDataTools() {
  var exp = document.getElementById("btn-export");
  if (exp) exp.addEventListener("click", function(){
    if (!rolePerms().data) { showMsg("data-message","No permission.","error"); return; }
    var blob = new Blob([JSON.stringify(data,null,2)], {type:"application/json"});
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a"); a.href=url; a.download="evac-drill-data.json"; a.click();
    URL.revokeObjectURL(url);
    showMsg("data-message","Exported.","ok");
  });
  var imp = document.getElementById("import-file");
  if (imp) imp.addEventListener("change", function(e){
    if (!rolePerms().data) { showMsg("data-message","No permission.","error"); return; }
    var file = e.target.files[0]; if (!file) return;
    var reader = new FileReader();
    reader.onload = function(){
      try {
        var parsed = JSON.parse(reader.result);
        if (parsed && Array.isArray(parsed.buildings)) { data = parsed; saveData(); renderDashboard(); showMsg("data-message","Imported.","ok"); }
        else showMsg("data-message","Invalid file.","error");
      } catch(err){ showMsg("data-message","Import failed: "+err.message,"error"); }
    };
    reader.readAsText(file);
  });
  var reset = document.getElementById("btn-reset");
  if (reset) reset.addEventListener("click", function(){
    if (!rolePerms().data) { showMsg("data-message","No permission.","error"); return; }
    document.getElementById("reset-confirm").hidden = false;
  });
  var ry = document.getElementById("reset-confirm-yes");
  if (ry) ry.addEventListener("click", function(){
    localStorage.removeItem(LS_KEY);
    data = defaultData(); saveData();
    document.getElementById("reset-confirm").hidden = true;
    renderDashboard(); showMsg("data-message","Data reset.","ok");
  });
  var rn = document.getElementById("reset-confirm-no");
  if (rn) rn.addEventListener("click", function(){ document.getElementById("reset-confirm").hidden = true; });
}

/* ---------------- Boot ---------------- */
window.addEventListener("DOMContentLoaded", function(){
  loadData();
  bindNavigation();
  bindDrill();
  bindRollcall();
  bindBuildings();
  bindPeople();
  bindInstructions();
  bindReports();
  bindDataTools();
  var hash = location.hash.replace(/^#/,"");
  showScreen(SCREENS.indexOf(hash)!==-1 ? hash : DEFAULT_SCREEN);
  document.getElementById("role-name").textContent = data.role.charAt(0).toUpperCase()+data.role.slice(1);
});
window.addEventListener("hashchange", function(){});
