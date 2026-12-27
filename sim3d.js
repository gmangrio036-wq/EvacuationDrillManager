/* ============================================================
   Evacuation Drill Manager — 3D Simulator (real building data)
   Driven by data.buildings from app.js:
     {id,name,floors:[{id,number,rooms:[{id,name}],
      exits:[{id,name}],assembly:[{id,name}]}]}
   People move: room -> nearest open exit -> assembly point.
   Deterministic time model so the timeline can be scrubbed.
   Simplified demo — NOT a real safety simulation.
   Uses local classic builds only (vendor/three.min.js,
   vendor/OrbitControls.js). No modules, no CDN.
   ============================================================ */
"use strict";

var sim = {
  ready: false, failed: false, loading: false, active: false, running: false,
  playing: false,
  scene: null, camera: null, renderer: null, controls: null,
  personMeshes: [], routeLines: [], heatCells: [], heatGroup: null,
  wallsGroup: null, selTargets: [], created: [],
  people: [], selectedBuildingId: null, selectedFloorIdx: 0,
  simTime: 0, speed: 1, TMAX: 600, lastFrameTs: 0,
  scenario: "normal", blockExit1: false, blockOverrideId: null, blockedExitId: null
};

var FLOOR_H = 4, FLOOR_SIZE = 20;

/* ---------------- Screen visibility hook (called by app.js) ---------------- */
function simOnScreenChanged(name) {
  sim.active = (name === "simulator");
  if (sim.active) {
    simPopulateBuildingSelect();
    if (!sim.ready && !sim.failed && !sim.loading) { simLoad(); }
    if (sim.ready) { simResize(); simStartLoop(); sim.lastFrameTs = performance.now(); }
  } else if (sim.running) {
    simStopLoop();
  }
}

/* ---------------- Building select populated from data.buildings ---------------- */
function simPopulateBuildingSelect() {
  var sel = document.getElementById("sim-building");
  if (!sel) { return; }
  var prev = sel.value;
  sel.innerHTML = "";
  if (typeof data === "undefined" || !Array.isArray(data.buildings) || !data.buildings.length) {
    var o = document.createElement("option");
    o.value = ""; o.textContent = "No buildings registered";
    sel.appendChild(o); sel.disabled = true;
    return;
  }
  sel.disabled = false;
  data.buildings.forEach(function (b) {
    var opt = document.createElement("option");
    opt.value = b.id; opt.textContent = b.name;
    sel.appendChild(opt);
  });
  var has = function (v) {
    return Array.prototype.some.call(sel.options, function (x) { return x.value === v; });
  };
  if (sim.selectedBuildingId && has(sim.selectedBuildingId)) {
    sel.value = sim.selectedBuildingId;
  } else if (prev && has(prev)) {
    sel.value = prev; sim.selectedBuildingId = prev;
  } else {
    sel.selectedIndex = 0; sim.selectedBuildingId = sel.options[0].value;
  }
  if (sim.ready) { simRebuild(); }
}

/* ---------------- Load local 3D libraries (classic, no CDN) ---------------- */
function simLoad() {
  sim.loading = true;
  function ensureOrbit() {
    if (window.THREE && window.THREE.OrbitControls) { simInit(); return; }
    var s2 = document.createElement("script");
    s2.src = "vendor/OrbitControls.js";
    s2.onload = function () { simInit(); };
    s2.onerror = function () {
      simFail("The 3D helper file (vendor/OrbitControls.js) could not be loaded. The 2D map is shown instead.");
    };
    document.head.appendChild(s2);
  }
  if (window.THREE) { ensureOrbit(); return; }
  var s1 = document.createElement("script");
  s1.src = "vendor/three.min.js";
  s1.onload = function () { ensureOrbit(); };
  s1.onerror = function () {
    simFail("The 3D library file (vendor/three.min.js) could not be loaded. The 2D map is shown instead.");
  };
  document.head.appendChild(s1);
}

/* ---------------- Init renderer + controls ---------------- */
function simInit() {
  try {
    var stage = document.getElementById("sim-3d");
    if (!stage) { return; }
    var w = stage.clientWidth || 600;
    var h = stage.clientHeight || 420;

    sim.scene = new THREE.Scene();
    sim.scene.background = new THREE.Color(0x0a0f1c);
    sim.scene.fog = new THREE.Fog(0x0a0f1c, 50, 120);

    sim.camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 300);
    sim.camera.position.set(20, 14, 20);

    var renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    stage.appendChild(renderer.domElement);
    sim.renderer = renderer;

    var controls = new THREE.OrbitControls(sim.camera, renderer.domElement);
    controls.target.set(0, FLOOR_H / 2, 0);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minDistance = 6;
    controls.maxDistance = 70;
    controls.maxPolarAngle = Math.PI * 0.49;
    sim.controls = controls;

    sim.scene.add(new THREE.HemisphereLight(0xbcd4ff, 0x0a0f1c, 0.85));
    var sun = new THREE.DirectionalLight(0xffffff, 0.8);
    sun.position.set(20, 30, 10);
    sim.scene.add(sun);
    var fill = new THREE.DirectionalLight(0x38bdf8, 0.15);
    fill.position.set(-20, 10, -20);
    sim.scene.add(fill);

    /* Ground plane + grid (building-independent, added once) */
    var ground = new THREE.Mesh(new THREE.BoxGeometry(64, 0.2, 64),
      new THREE.MeshLambertMaterial({ color: 0x0d1526 }));
    ground.position.set(0, -0.12, 0);
    sim.scene.add(ground);
    var grid = new THREE.GridHelper(64, 32, 0x1e293b, 0x141d30);
    grid.position.y = 0.01;
    sim.scene.add(grid);

    simRebuild();
    sim.ready = true;
    simResetState();
    simApplyCamera("free");

    var loading = document.getElementById("sim-loading");
    if (loading) { loading.style.display = "none"; }
    simResize();
    simStartLoop();
    simUpdateDock();
  } catch (e) {
    simFail("The 3D view could not start on this device (3D graphics not available). The 2D map is shown instead.");
  }
}

/* ---------------- Rebuild everything for the selected building ---------------- */
function simRebuild() {
  if (!sim.scene) { return; }
  simClearGeometry();
  var building = simGetBuilding();
  if (!building) { return; }
  simBuildScene(building);
  simBuildPeople();
  simBuildRouteLines();
  simBuildHeatmap();
  simApplyFloor();
  simPopulateBlockSelect();
  simToggleLayer("people", simLayerPressed("people", true));
  simToggleLayer("routes", simLayerPressed("routes", true));
  simToggleLayer("walls", simLayerPressed("walls", true));
  simToggleLayer("heatmap", simLayerPressed("heatmap", false));
  var info = document.getElementById("sim-info-text");
  if (info) {
    info.textContent = "Showing \"" + building.name + "\" — " +
      building.floors.length + " floor(s). People move room \u2192 nearest open exit \u2192 assembly point. Simplified demo.";
  }
}

function simClearGeometry() {
  sim.created.forEach(function (m) { try { sim.scene.remove(m); } catch (e) {} });
  sim.created = [];
  sim.personMeshes.forEach(function (g) { try { sim.scene.remove(g); } catch (e) {} });
  sim.personMeshes = [];
  sim.routeLines.forEach(function (l) { try { sim.scene.remove(l); } catch (e) {} });
  sim.routeLines = [];
  if (sim.heatGroup) { try { sim.scene.remove(sim.heatGroup); } catch (e) {} }
  sim.heatGroup = null; sim.heatCells = [];
  if (sim.wallsGroup) { try { sim.scene.remove(sim.wallsGroup); } catch (e) {} }
  sim.wallsGroup = null;
  sim.selTargets = [];
  sim.highlights = {};
}

function simGetBuilding() {
  if (!sim.selectedBuildingId) { return null; }
  if (typeof data === "undefined" || !Array.isArray(data.buildings)) { return null; }
  for (var i = 0; i < data.buildings.length; i++) {
    if (data.buildings[i].id === sim.selectedBuildingId) { return data.buildings[i]; }
  }
  return null;
}

function addGeom(mesh) { sim.scene.add(mesh); sim.created.push(mesh); return mesh; }
function addBox(w, h, d, color, x, y, z) {
  var m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d),
    new THREE.MeshLambertMaterial({ color: color }));
  m.position.set(x, y, z);
  return addGeom(m);
}
function addWall(x, y, z, w, h, d, color) {
  var m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d),
    new THREE.MeshLambertMaterial({ color: color }));
  m.position.set(x, y, z);
  sim.wallsGroup.add(m);
  sim.created.push(m);
  return m;
}

/* ---------------- Deterministic layout helpers ----------------
   Rooms/exits/assembly points have no coordinates in the data
   model, so positions are generated deterministically by index.
   The same functions are used for scene geometry and people. */
function layoutRooms(n) {
  var cols = Math.min(3, Math.max(1, n));
  var rows = Math.ceil(n / cols);
  var pts = [];
  for (var i = 0; i < n; i++) {
    var col = i % cols, row = Math.floor(i / cols);
    pts.push({
      x: cols > 1 ? (col - (cols - 1) / 2) * 6.5 : 0,
      z: rows > 1 ? (row - (rows - 1) / 2) * 11 : 0
    });
  }
  return pts;
}
function layoutExits(n) {
  var pts = [];
  var spacing = n > 1 ? Math.min(11, 16 / (n - 1)) : 0;
  for (var i = 0; i < n; i++) {
    pts.push({ x: (i - (n - 1) / 2) * spacing, z: 9.9 });
  }
  return pts;
}
function layoutAssembly(n) {
  var pts = [];
  var spacing = n > 1 ? Math.min(8, 14 / (n - 1)) : 0;
  for (var i = 0; i < n; i++) {
    pts.push({ x: (i - (n - 1) / 2) * spacing, z: 14 });
  }
  return pts;
}

/* ---------------- Scene construction from building data ---------------- */
function simBuildScene(building) {
  sim.wallsGroup = new THREE.Group();
  sim.scene.add(sim.wallsGroup);
  sim.created.push(sim.wallsGroup);

  var wallMat = 0xd7e1ee, slabMat = 0x1e293b, roomMat = 0xf8fafc,
      exitMat = 0x0f172a, asmMat = 0x38bdf8, stairMat = 0x64748b;
  var WH = 1.2, WT = 0.3;

  building.floors.forEach(function (f, fi) {
    var floorY = fi * FLOOR_H;

    /* floor slab */
    addBox(FLOOR_SIZE, 0.2, FLOOR_SIZE, slabMat, 0, floorY - 0.12, 0);
    /* low perimeter walls (keep people visible) */
    addWall(0, floorY + WH / 2, -FLOOR_SIZE / 2, FLOOR_SIZE, WH, WT, wallMat);
    addWall(0, floorY + WH / 2, FLOOR_SIZE / 2, FLOOR_SIZE, WH, WT, wallMat);
    addWall(-FLOOR_SIZE / 2, floorY + WH / 2, 0, WT, WH, FLOOR_SIZE, wallMat);
    addWall(FLOOR_SIZE / 2, floorY + WH / 2, 0, WT, WH, FLOOR_SIZE, wallMat);

    /* room pads */
    var rooms = (f.rooms && f.rooms.length) ? f.rooms : [{ id: "room-0", name: "Room" }];
    var rPos = layoutRooms(rooms.length);
    rooms.forEach(function (r, ri) {
      var m = addBox(5, 0.3, 5, roomMat, rPos[ri].x, floorY + 0.15, rPos[ri].z);
      m.userData = { name: r.name, kind: "room", floor: f.number, roomId: r.id, building: building.name };
      sim.selTargets.push(m);
    });

    /* exits (tall dark door frames on the south edge) */
    var exits = f.exits || [];
    var ePos = layoutExits(exits.length);
    exits.forEach(function (e, ei) {
      var m = addBox(1.4, 2.2, 0.3, exitMat, ePos[ei].x, floorY + 1.1, ePos[ei].z);
      m.userData = { name: e.name, kind: "exit", floor: f.number, exitId: e.id, building: building.name };
      sim.selTargets.push(m);
    });

    /* assembly points (pad + cone, outside the south edge) */
    var asms = f.assembly || [];
    var aPos = layoutAssembly(asms.length);
    asms.forEach(function (a, ai) {
      var cyl = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.6, 0.06, 32),
        new THREE.MeshLambertMaterial({ color: asmMat }));
      cyl.position.set(aPos[ai].x, floorY + 0.04, aPos[ai].z);
      addGeom(cyl);
      var cone = new THREE.Mesh(new THREE.ConeGeometry(0.5, 1, 4),
        new THREE.MeshLambertMaterial({ color: asmMat }));
      cone.position.set(aPos[ai].x, floorY + 1.2, aPos[ai].z);
      addGeom(cone);
      var t = new THREE.Mesh(new THREE.BoxGeometry(4, 0.6, 4),
        new THREE.MeshBasicMaterial({ visible: false }));
      t.position.set(aPos[ai].x, floorY + 0.3, aPos[ai].z);
      t.userData = { name: a.name, kind: "assembly", floor: f.number, assemblyId: a.id, building: building.name };
      addGeom(t);
      sim.selTargets.push(t);
    });

    /* stairs between floors (visual only) */
    if (fi > 0) {
      addBox(2.2, FLOOR_H, 2.2, stairMat, -8, floorY - FLOOR_H / 2, 0);
    }

    /* floor highlight slab (indexed like the floor buttons) */
    var hl = new THREE.Mesh(
      new THREE.BoxGeometry(FLOOR_SIZE + 0.4, 0.06, FLOOR_SIZE + 0.4),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.25, depthWrite: false }));
    hl.position.set(0, floorY + 0.14, 0);
    hl.visible = (fi === sim.selectedFloorIdx);
    sim.highlights[fi] = hl;
    addGeom(hl);
  });
}

/* ---------------- People from registered data ---------------- */
function getFloorById(building, fid) {
  for (var i = 0; i < building.floors.length; i++) {
    if (building.floors[i].id === fid) { return building.floors[i]; }
  }
  return null;
}
function getRoomById(floor, rid) {
  var rooms = floor.rooms || [];
  for (var i = 0; i < rooms.length; i++) {
    if (rooms[i].id === rid) { return rooms[i]; }
  }
  return null;
}
function simUid() { return Math.random().toString(36).slice(2, 10) + Date.now().toString(36); }

/* The "Blocked Exit 1" scenario blocks the first exit whose name
   matches /exit.*1|first/i; if none matches, the building's first
   exit is blocked instead so the scenario always has an effect. */
function simBlockedExitId(building) {
  if (sim.blockOverrideId) { return sim.blockOverrideId; }
  var re = /exit.*1|first/i;
  for (var fi = 0; fi < building.floors.length; fi++) {
    var exits = building.floors[fi].exits || [];
    for (var ei = 0; ei < exits.length; ei++) {
      if (re.test(exits[ei].name || "")) { return exits[ei].id; }
    }
  }
  for (var f2 = 0; f2 < building.floors.length; f2++) {
    var ex2 = building.floors[f2].exits || [];
    if (ex2.length) { return ex2[0].id; }
  }
  return null;
}

function simBuildPeople() {
  sim.people = [];
  sim.personMeshes.forEach(function (g) { try { sim.scene.remove(g); } catch (e) {} });
  sim.personMeshes = [];
  var building = simGetBuilding();
  if (!building || !building.floors.length) { return; }

  var pcEl = document.getElementById("sim-people-count");
  var count = Math.max(1, Math.min(parseInt(pcEl ? String(pcEl.value) : "20", 10) || 20, 30));
  if (sim.scenario === "more") { count = 30; }

  var blockedId = sim.blockExit1 ? simBlockedExitId(building) : null;
  sim.blockedExitId = blockedId;

  /* one spot per room across all floors */
  var spots = [];
  building.floors.forEach(function (f, fi) {
    var rooms = (f.rooms && f.rooms.length) ? f.rooms : [{ id: "room-0", name: "Room" }];
    rooms.forEach(function (r, ri) { spots.push({ f: f, fi: fi, r: r, ri: ri }); });
  });
  if (!spots.length) { return; }

  /* real registered people assigned to this building come first */
  var real = (typeof data !== "undefined" && Array.isArray(data.people))
    ? data.people.filter(function (p) { return p.buildingId === building.id; })
    : [];

  var geoBody = new THREE.CylinderGeometry(0.13, 0.13, 0.5, 10);
  var geoHead = new THREE.SphereGeometry(0.13, 10, 8);

  for (var i = 0; i < count; i++) {
    var spot = spots[i % spots.length];
    var rp = real[i] || null;
    var fObj = spot.f, fi = spot.fi, rObj = spot.r, ri = spot.ri;

    /* prefer the real person's registered floor/room */
    if (rp) {
      if (rp.floorId) {
        var ff = getFloorById(building, rp.floorId);
        if (ff) { fObj = ff; fi = building.floors.indexOf(ff); }
      }
      if (rp.roomId) {
        var rr = getRoomById(fObj, rp.roomId);
        if (rr) { rObj = rr; ri = (fObj.rooms || []).indexOf(rr); }
      }
    }

    var floorY = fi * FLOOR_H;
    var rPos = layoutRooms((fObj.rooms && fObj.rooms.length) ? fObj.rooms.length : 1);
    var pos = rPos[Math.max(0, Math.min(ri, rPos.length - 1))];
    var start = {
      x: pos.x + ((i % 3) - 1) * 0.6,
      y: floorY + 0.5,
      z: pos.z + ((i % 5) - 2) * 0.45,
      floor: fObj.number
    };

    /* nearest OPEN exit on this floor */
    var exits = fObj.exits || [];
    var open = exits.filter(function (e) { return e.id !== blockedId; });
    var exitWp = null, bestD = Infinity;
    if (open.length) {
      var ePos = layoutExits(exits.length);
      open.forEach(function (e) {
        var idx = exits.indexOf(e); if (idx === -1) { idx = 0; }
        var ep = ePos[Math.max(0, Math.min(idx, ePos.length - 1))];
        var d = (ep.x - start.x) * (ep.x - start.x) + (ep.z - start.z) * (ep.z - start.z);
        if (d < bestD) { bestD = d; exitWp = { x: ep.x, y: start.y, z: ep.z, exitId: e.id, name: e.name }; }
      });
    }

    /* assembly point on this floor */
    var asms = fObj.assembly || [];
    var asmWp = null;
    if (asms.length) {
      var aPos = layoutAssembly(asms.length);
      var bi = 0, bd = Infinity;
      for (var ai = 0; ai < asms.length; ai++) {
        var d2 = (aPos[ai].x - start.x) * (aPos[ai].x - start.x);
        if (d2 < bd) { bd = d2; bi = ai; }
      }
      asmWp = { x: aPos[bi].x, y: start.y, z: aPos[bi].z, assemblyId: asms[bi].id, name: asms[bi].name };
    }

    var route = [start];
    if (exitWp) { route.push(exitWp); }
    if (asmWp) { route.push(asmWp); }

    var p = {
      id: rp ? rp.id : "sim-" + simUid(),
      name: rp ? rp.name : "Demo Person " + (i + 1),
      needsHelp: rp ? !!rp.needsHelp : false,
      floor: fObj.number,
      start: start,
      speed: 1.05 + (i % 7) * 0.06,
      delay: (i % 9) * 0.45,
      chosenExitId: exitWp ? exitWp.exitId : null,
      stuck: route.length < 2,
      route: route, segs: [0], routeLen: 0
    };
    simFinishRoute(p);

    var g = new THREE.Group();
    var body = new THREE.Mesh(geoBody, new THREE.MeshLambertMaterial({
      color: p.needsHelp ? 0xf59e0b : 0x38bdf8
    }));
    body.position.y = 0.42;
    var head = new THREE.Mesh(geoHead, new THREE.MeshLambertMaterial({ color: 0x7dd3fc }));
    head.position.y = 0.78;
    g.add(body); g.add(head);
    p.mesh = g; p.bodyMat = body.material;
    sim.scene.add(g);
    sim.personMeshes.push(g);
    sim.people.push(p);
  }
}

function simFinishRoute(p) {
  var d = 0; p.segs = [0];
  for (var i = 1; i < p.route.length; i++) {
    var a = p.route[i - 1], b = p.route[i];
    d += Math.sqrt((b.x - a.x) * (b.x - a.x) + (b.y - a.y) * (b.y - a.y) + (b.z - a.z) * (b.z - a.z));
    p.segs.push(d);
  }
  p.routeLen = d;
}

function personPos(p, tSec) {
  if (p.stuck) {
    return { x: p.start.x, y: p.start.y, z: p.start.z, done: false };
  }
  var t = tSec - p.delay;
  if (t <= 0) { return { x: p.start.x, y: p.start.y, z: p.start.z, done: false }; }
  var d = t * p.speed;
  var pts = p.route;
  if (d >= p.routeLen) {
    var last = pts[pts.length - 1];
    return { x: last.x, y: last.y, z: last.z, done: true };
  }
  var i = 1;
  while (i < p.segs.length - 1 && p.segs[i] < d) { i++; }
  var a = pts[i - 1], b = pts[i];
  var segLen = p.segs[i] - p.segs[i - 1];
  var f = segLen > 0 ? (d - p.segs[i - 1]) / segLen : 1;
  return {
    x: a.x + (b.x - a.x) * f,
    y: a.y + (b.y - a.y) * f,
    z: a.z + (b.z - a.z) * f,
    done: false
  };
}

/* ---------------- Route lines ---------------- */
function simBuildRouteLines() {
  sim.routeLines.forEach(function (l) { try { sim.scene.remove(l); } catch (e) {} });
  sim.routeLines = [];
  sim.people.forEach(function (p) {
    if (p.route.length < 2) { return; }
    var pts = p.route.map(function (pt) { return new THREE.Vector3(pt.x, pt.y + 0.05, pt.z); });
    var geo = new THREE.BufferGeometry().setFromPoints(pts);
    var l = new THREE.Line(geo, new THREE.LineBasicMaterial({
      color: p.needsHelp ? 0xf59e0b : 0x38bdf8, transparent: true, opacity: 0.55
    }));
    sim.scene.add(l);
    sim.routeLines.push(l);
  });
}

/* ---------------- Heatmap (demo density, projected to ground) ---------------- */
function simBuildHeatmap() {
  if (sim.heatGroup) { try { sim.scene.remove(sim.heatGroup); } catch (e) {} }
  sim.heatGroup = new THREE.Group();
  sim.heatGroup.visible = false;
  sim.heatCells = [];
  var cols = 20, rows = 17, x0 = -9.5, z0 = -9.5;
  var geo = new THREE.PlaneGeometry(0.9, 0.9);
  geo.rotateX(-Math.PI / 2);
  for (var cx = 0; cx < cols; cx++) {
    for (var cz = 0; cz < rows; cz++) {
      var mat = new THREE.MeshBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0, depthWrite: false });
      var m = new THREE.Mesh(geo, mat);
      m.position.set(x0 + cx, 0.03, z0 + cz);
      sim.heatGroup.add(m);
      sim.heatCells.push({ x: m.position.x, z: m.position.z, mat: mat });
    }
  }
  sim.scene.add(sim.heatGroup);
}

function simUpdateHeatmap() {
  if (!sim.heatGroup || !sim.heatGroup.visible) { return; }
  var tSec = sim.simTime / 10;
  var counts = new Array(sim.heatCells.length);
  var maxC = 1;
  for (var i = 0; i < counts.length; i++) { counts[i] = 0; }
  sim.people.forEach(function (p) {
    var pos = personPos(p, tSec);
    if (pos.done) { return; }
    for (var c = 0; c < sim.heatCells.length; c++) {
      var cell = sim.heatCells[c];
      var dx = pos.x - cell.x, dz = pos.z - cell.z;
      if (dx * dx + dz * dz < 4.5) { counts[c]++; }
    }
  });
  for (var k = 0; k < counts.length; k++) { if (counts[k] > maxC) { maxC = counts[k]; } }
  sim.heatCells.forEach(function (c, i) {
    var v = counts[i] / maxC;
    c.mat.opacity = v === 0 ? 0 : 0.15 + 0.55 * v;
    c.mat.color.setHSL(0.02 + 0.35 * (1 - v), 0.9, 0.55);
  });
}

/* ---------------- Floor highlight + camera presets ---------------- */
function simApplyFloor() {
  Object.keys(sim.highlights).forEach(function (k) {
    sim.highlights[k].visible = (parseInt(k, 10) === sim.selectedFloorIdx);
  });
  Array.prototype.forEach.call(document.querySelectorAll(".sim-floor-btn"), function (b) {
    b.setAttribute("aria-pressed",
      String(parseInt(b.getAttribute("data-floor"), 10) === sim.selectedFloorIdx));
  });
}

function simBuildingHeight() {
  var b = simGetBuilding();
  var n = b && b.floors ? Math.max(1, b.floors.length) : 1;
  return n * FLOOR_H;
}

function simApplyCamera(preset) {
  var bh = simBuildingHeight();
  var p;
  if (preset === "top") { p = { pos: [0.01, bh * 2.6, 0.01], tgt: [0, bh / 2, 0] }; }
  else if (preset === "front") { p = { pos: [0, bh * 0.8, 14 + bh], tgt: [0, bh / 2, 0] }; }
  else if (preset === "assembly") { p = { pos: [5, bh * 0.7, 20 + bh * 0.4], tgt: [0, bh / 2, 7] }; }
  else { p = { pos: [14 + bh, 10 + bh, 14 + bh], tgt: [0, bh / 2, 0] }; }
  if (sim.camera) { sim.camera.position.set(p.pos[0], p.pos[1], p.pos[2]); }
  if (sim.controls) {
    sim.controls.target.set(p.tgt[0], p.tgt[1], p.tgt[2]);
    sim.controls.update();
  }
  Array.prototype.forEach.call(document.querySelectorAll(".sim-cam-btn"), function (b) {
    b.setAttribute("aria-pressed", String(b.getAttribute("data-cam") === preset));
  });
}

function simLayerPressed(name, dflt) {
  var b = document.querySelector('.sim-layer-btn[data-layer="' + name + '"]');
  return b ? b.getAttribute("aria-pressed") === "true" : dflt;
}

/* ---------------- Playback ---------------- */
function simSetTime(t) {
  sim.simTime = Math.max(0, Math.min(sim.TMAX, Math.round(t * 10)));
  sim.playing = false;
  var sum = document.getElementById("sim-summary");
  if (sum) { sum.hidden = true; }
  var slider = document.getElementById("sim-timeline");
  if (slider) { slider.max = sim.TMAX; slider.value = sim.simTime; }
  simRenderFrame();
  simUpdateDock();
}

function simRenderFrame() {
  if (!sim.ready) { return; }
  var tSec = sim.simTime / 10;
  var evac = 0;
  var exitCounts = {};
  sim.people.forEach(function (p) {
    var pos = personPos(p, tSec);
    p.mesh.position.set(pos.x, pos.y, pos.z);
    p.bodyMat.color.setHex(pos.done ? 0x22c55e : (p.needsHelp ? 0xf59e0b : 0x38bdf8));
    if (pos.done) { evac++; }
    if (p.chosenExitId) {
      exitCounts[p.chosenExitId] = (exitCounts[p.chosenExitId] || 0) + 1;
    }
  });
  if (sim.heatGroup && sim.heatGroup.visible) { simUpdateHeatmap(); }

  var total = sim.people.length;
  setSimText("sim-m-time", tSec.toFixed(1) + " s");
  setSimText("sim-m-evac", evac + " of " + total + " (" + (total ? Math.round(evac / total * 100) : 0) + "%)");
  setSimText("sim-m-left", String(total - evac));

  var busiest = "Not started", bestN = 0;
  Object.keys(exitCounts).forEach(function (id) {
    if (exitCounts[id] > bestN) {
      bestN = exitCounts[id];
      busiest = exitNameById(id) + " (" + exitCounts[id] + ")";
    }
  });
  setSimText("sim-m-exit", busiest);

  var tr = document.getElementById("sim-t-readonly");
  if (tr) { tr.textContent = tSec.toFixed(1) + " s"; }
  var slider = document.getElementById("sim-timeline");
  if (slider && document.activeElement !== slider) { slider.value = sim.simTime; }

  /* all evacuated (or hard end of timeline): stop + show summary */
  var allDone = total > 0 && evac >= total;
  if (sim.playing && (allDone || sim.simTime >= sim.TMAX)) {
    if (allDone && sim.simTime >= sim.TMAX) { sim.simTime = sim.TMAX; }
    sim.playing = false;
    simShowSummary();
    simUpdateDock();
  }
}

function exitNameById(id) {
  if (!id) { return "Exit"; }
  var building = simGetBuilding();
  if (!building) { return "Exit"; }
  for (var fi = 0; fi < building.floors.length; fi++) {
    var exits = building.floors[fi].exits || [];
    for (var ei = 0; ei < exits.length; ei++) {
      if (exits[ei].id === id) { return exits[ei].name; }
    }
  }
  return "Exit";
}

function simShowSummary() {
  var tSec = sim.simTime / 10;
  var evac = 0;
  sim.people.forEach(function (p) { if (personPos(p, tSec).done) { evac++; } });
  var total = sim.people.length;
  var building = simGetBuilding();
  var blockedName = sim.blockedExitId ? exitNameById(sim.blockedExitId) : "";
  var body = document.getElementById("sim-summary-body");
  var sum = document.getElementById("sim-summary");
  if (body) {
    body.innerHTML =
      "<dt>Total demo time</dt><dd>" + tSec.toFixed(1) + " s</dd>" +
      "<dt>Building</dt><dd>" + (building ? escapeHtml(building.name) : "\u2014") + "</dd>" +
      "<dt>Scenario</dt><dd>" + simScenarioLabel() +
        (blockedName ? " \u2014 blocked: " + escapeHtml(blockedName) : "") + "</dd>" +
      "<dt>People evacuated</dt><dd>" + evac + " of " + total + "</dd>" +
      "<dt>Evacuated %</dt><dd>" + (total ? Math.round(evac / total * 100) : 0) + "%</dd>" +
      "<dt>Remaining</dt><dd>" + (total - evac) + "</dd>" +
      "<dt>Label</dt><dd>Simplified demo \u2014 not a real safety simulation</dd>";
  }
  if (sum) { sum.hidden = false; }
  var info = document.getElementById("sim-info-text");
  if (info) { info.textContent = "Demo complete \u2014 simplified movement demo, not a real safety simulation."; }
}

function simScenarioLabel() {
  if (sim.scenario === "blocked") { return "Blocked Exit 1"; }
  if (sim.scenario === "more") { return "More People"; }
  return "Normal Drill";
}

function simResetState() {
  sim.simTime = 0;
  sim.playing = false;
  var sum = document.getElementById("sim-summary");
  if (sum) { sum.hidden = true; }
  var slider = document.getElementById("sim-timeline");
  if (slider) { slider.max = sim.TMAX; slider.value = 0; }
  simRenderFrame();
  simUpdateDock();
}

function simUpdateDock() {
  var play = document.getElementById("sim-play");
  if (play) {
    var label = play.querySelector("span");
    var use = play.querySelector("use");
    if (label) { label.textContent = sim.playing ? "Pause" : "Play"; }
    if (use) { use.setAttribute("href", sim.playing ? "#ic-pause" : "#ic-play"); }
  }
}

/* ---------------- Scenarios / block / layers ---------------- */
function simPopulateBlockSelect() {
  var bs = document.getElementById("sim-block-exit");
  if (!bs) { return; }
  bs.innerHTML = "";
  var oNone = document.createElement("option");
  oNone.value = ""; oNone.textContent = "None (all open)";
  bs.appendChild(oNone);
  var building = simGetBuilding();
  if (building) {
    building.floors.forEach(function (f) {
      (f.exits || []).forEach(function (e) {
        var o = document.createElement("option");
        o.value = e.id;
        o.textContent = e.name + " (F" + f.number + ")";
        bs.appendChild(o);
      });
    });
  }
  bs.value = (sim.blockExit1 && sim.blockedExitId) ? sim.blockedExitId : "";
}

function simSetScenario(id) {
  var labels = { normal: "Normal Drill", blocked: "Blocked Exit 1", more: "More People" };
  if (!labels[id]) { return; }
  sim.scenario = id;
  sim.blockExit1 = (id === "blocked");
  if (!sim.blockExit1) { sim.blockOverrideId = null; }
  var bt = document.getElementById("sim-block-toggle");
  if (bt) { bt.setAttribute("aria-pressed", String(sim.blockExit1)); }
  Array.prototype.forEach.call(document.querySelectorAll(".sim-scenario-btn"), function (b) {
    b.setAttribute("aria-pressed", String(b.getAttribute("data-scenario") === id));
  });
  if (!sim.ready) { return; }
  simRebuild();
  simResetState();
  var info = document.getElementById("sim-info-text");
  if (info) {
    var bName = sim.blockedExitId ? exitNameById(sim.blockedExitId) : "";
    info.textContent = id === "blocked"
      ? "Scenario: Blocked Exit 1. Exit \"" + bName + "\" is closed \u2014 people re-route to the nearest open exit."
      : id === "more"
        ? "Scenario: More People. 30 fictional people spread across the building's rooms."
        : "Scenario: Normal Drill. Everyone takes the nearest open exit to the assembly point.";
  }
}

function simToggleBlockExit() {
  if (!sim.ready) { return; }
  sim.blockExit1 = !sim.blockExit1;
  if (!sim.blockExit1) { sim.blockOverrideId = null; }
  var b = document.getElementById("sim-block-toggle");
  if (b) { b.setAttribute("aria-pressed", String(sim.blockExit1)); }
  simRebuild();
  simResetState();
  var info = document.getElementById("sim-info-text");
  if (info) {
    info.textContent = sim.blockExit1
      ? "Exit blocked \u2014 people re-route to the nearest open exit."
      : "All exits open \u2014 people take the nearest open exit.";
  }
}

function simToggleLayer(name, on) {
  if (!sim.ready) { return; }
  if (name === "people") {
    sim.personMeshes.forEach(function (g) { g.visible = on; });
  } else if (name === "routes") {
    sim.routeLines.forEach(function (l) { l.visible = on; });
  } else if (name === "walls") {
    if (sim.wallsGroup) { sim.wallsGroup.visible = on; }
  } else if (name === "heatmap") {
    if (sim.heatGroup) {
      sim.heatGroup.visible = on;
      if (on) { simUpdateHeatmap(); }
    }
  }
}

/* ---------------- Selection (click, not drag, in the 3D view) ---------------- */
function simBindPick() {
  var canvas = document.querySelector("#sim-3d canvas");
  if (!canvas) {
    var stage = document.getElementById("sim-3d");
    if (!stage) { return; }
    var obs = new MutationObserver(function () {
      obs.disconnect();
      simBindPick();
    });
    obs.observe(stage, { childList: true });
    return;
  }
  var down = { x: 0, y: 0, active: false };
  canvas.addEventListener("pointerdown", function (e) {
    down = { x: e.clientX, y: e.clientY, active: true };
  });
  canvas.addEventListener("pointerup", function (e) {
    if (!down.active) { return; }
    var dx = e.clientX - down.x, dy = e.clientY - down.y;
    down.active = false;
    if (dx * dx + dy * dy > 25) { return; }
    simPick(e.clientX, e.clientY, canvas);
  });
}

function simPick(clientX, clientY, canvas) {
  if (!sim.ready || !sim.selTargets.length) { return; }
  var rect = canvas.getBoundingClientRect();
  var ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
  var ndcY = -((clientY - rect.top) / rect.height) * 2 + 1;
  var raycaster = new THREE.Raycaster();
  raycaster.setFromCamera({ x: ndcX, y: ndcY }, sim.camera);
  var hits = raycaster.intersectObjects(sim.selTargets);
  var sel = document.getElementById("sim-sel-info");
  if (!sel) { return; }
  if (hits.length > 0) {
    var ud = hits[0].object.userData || {};
    var bits = ["<strong>" + escapeHtml(ud.name || "?") + "</strong>"];
    if (ud.kind) { bits.push(escapeHtml(ud.kind)); }
    if (ud.building) { bits.push(escapeHtml(ud.building)); }
    if (ud.floor !== undefined) { bits.push("Floor " + ud.floor); }
    sel.innerHTML = bits.join(" \u00b7 ");
  } else {
    sel.textContent = "Click a room, exit, or assembly point in the 3D view.";
  }
}

/* ---------------- Failure path: clear message + 2D fallback ---------------- */
function simFail(message) {
  if (sim.failed) { return; }
  sim.failed = true;
  sim.loading = false;
  var stage = document.getElementById("sim-3d");
  var loading = document.getElementById("sim-loading");
  var fallback = document.getElementById("sim-fallback");
  var dock = document.querySelector(".sim-dock");
  var metrics = document.querySelector(".sim-metrics");
  var sum = document.getElementById("sim-summary");
  if (stage) { stage.style.display = "none"; }
  if (loading) { loading.style.display = "none"; }
  if (fallback) {
    var txt = document.getElementById("sim-fallback-text");
    if (txt) { txt.textContent = message; }
    fallback.hidden = false;
  }
  if (dock) { dock.style.display = "none"; }
  if (metrics) { metrics.style.display = "none"; }
  if (sum) { sum.hidden = true; }
  simRenderFallback2D();
  Array.prototype.forEach.call(document.querySelectorAll(
    ".sim-floor-btn, .sim-cam-btn, .sim-scenario-btn, .sim-layer-btn, .sim-speed-btn"), function (b) {
    b.disabled = true;
  });
  ["sim-play", "sim-step", "sim-reset", "sim-timeline", "sim-block-toggle", "sim-building", "sim-people-count"].forEach(function (id) {
    var el = document.getElementById(id);
    if (el) { el.disabled = true; }
  });
  if (sim.renderer) {
    simStopLoop();
    try { sim.renderer.dispose(); } catch (e) {}
  }
  showMsg("sim-message", "3D view unavailable \u2014 showing the 2D fallback instead.", "error");
}

function simRenderFallback2D() {
  var host = document.getElementById("sim-2d-map");
  if (!host) { return; }
  var building = simGetBuilding();
  if (!building || !building.floors.length) {
    host.innerHTML = '<p class="hint">No building data available for the 2D map.</p>';
    return;
  }
  var h = 20 + building.floors.length * 170 + 10;
  var parts = [];
  parts.push('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 ' + h +
    '" role="img" aria-label="2D schematic of ' + escapeHtml(building.name) + ', all floors">');
  var yCursor = 20;
  building.floors.forEach(function (f) {
    var fy = yCursor;
    parts.push('<rect x="40" y="' + fy + '" width="680" height="150" fill="#ffffff" stroke="#0f172a" stroke-width="2"/>');
    parts.push('<text x="46" y="' + (fy + 18) + '" font-size="14" font-weight="700" fill="#0f172a">Floor ' + f.number + '</text>');
    var rooms = (f.rooms && f.rooms.length) ? f.rooms : [];
    rooms.forEach(function (r, ri) {
      var col = ri % 3, row = Math.floor(ri / 3);
      var rx = 60 + col * 220, rz = fy + 34 + row * 62;
      parts.push('<rect x="' + rx + '" y="' + rz + '" width="180" height="46" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.5"/>');
      parts.push('<text x="' + (rx + 90) + '" y="' + (rz + 28) + '" text-anchor="middle" font-size="12" fill="#334155">' + escapeHtml(r.name) + '</text>');
    });
    var exits = f.exits || [];
    exits.forEach(function (e, ei) {
      var ex = 60 + ei * 220;
      parts.push('<rect x="' + ex + '" y="' + (fy + 112) + '" width="24" height="24" fill="#0f172a"/>');
      parts.push('<text x="' + (ex + 12) + '" y="' + (fy + 128) + '" text-anchor="middle" font-size="12" font-weight="700" fill="#ffffff">X</text>');
      parts.push('<text x="' + (ex + 30) + '" y="' + (fy + 128) + '" font-size="11" fill="#0f172a">' + escapeHtml(e.name) + '</text>');
    });
    var asms = f.assembly || [];
    asms.forEach(function (a, ai) {
      var ax = 600, ay = fy + 70 + ai * 30;
      parts.push('<circle cx="' + ax + '" cy="' + ay + '" r="14" fill="#38bdf8"/>');
      parts.push('<text x="' + ax + '" y="' + (ay + 32) + '" text-anchor="middle" font-size="11" fill="#334155">' + escapeHtml(a.name) + '</text>');
    });
    yCursor += 170;
  });
  parts.push('<text x="40" y="' + (h - 6) + '" font-size="11" fill="#64748b">Simplified demo \u2014 not a real safety simulation.</text>');
  parts.push('</svg>');
  host.innerHTML = parts.join("");
}

function setSimText(id, text) {
  var el = document.getElementById(id);
  if (el) { el.textContent = text; }
}

/* ---------------- Render loop ---------------- */
function simStartLoop() {
  if (sim.running || !sim.ready) { return; }
  sim.running = true;
  sim.lastFrameTs = performance.now();
  function tick() {
    sim.rafId = requestAnimationFrame(tick);
    if (!sim.running) { return; }
    var now = performance.now();
    var dt = Math.min((now - sim.lastFrameTs) / 1000, 0.1);
    sim.lastFrameTs = now;
    if (sim.active && sim.playing) {
      sim.simTime += dt * 10 * sim.speed;
      if (sim.simTime >= sim.TMAX) { sim.simTime = sim.TMAX; }
    }
    if (sim.controls) { sim.controls.update(); }
    if (sim.renderer && sim.scene && sim.camera) {
      sim.renderer.render(sim.scene, sim.camera);
    }
    if (sim.active && sim.ready &&
        (sim.playing || document.activeElement === document.getElementById("sim-timeline"))) {
      simRenderFrame();
    }
  }
  tick();
}

function simStopLoop() {
  sim.running = false;
  if (sim.rafId) { cancelAnimationFrame(sim.rafId); }
}

function simResize() {
  if (!sim.ready) { return; }
  var stage = document.getElementById("sim-3d");
  if (!stage || !sim.camera || !sim.renderer) { return; }
  var w = stage.clientWidth || 600;
  var h = stage.clientHeight || 420;
  sim.camera.aspect = w / h;
  sim.camera.updateProjectionMatrix();
  sim.renderer.setSize(w, h);
}

/* ---------------- UI bindings ---------------- */
document.addEventListener("DOMContentLoaded", function () {
  Array.prototype.forEach.call(document.querySelectorAll(".sim-floor-btn"), function (btn) {
    btn.addEventListener("click", function () {
      sim.selectedFloorIdx = parseInt(btn.getAttribute("data-floor"), 10) || 0;
      simApplyFloor();
      var info = document.getElementById("sim-info-text");
      if (info) {
        var b = simGetBuilding();
        var f = b && b.floors[sim.selectedFloorIdx];
        info.textContent = "Highlighting " +
          (f ? "floor " + f.number + " of " + b.name : "floor") + ".";
      }
    });
  });

  Array.prototype.forEach.call(document.querySelectorAll(".sim-cam-btn"), function (btn) {
    btn.addEventListener("click", function () { simApplyCamera(btn.getAttribute("data-cam")); });
  });

  var play = document.getElementById("sim-play");
  if (play) {
    play.addEventListener("click", function () {
      if (!sim.ready || sim.failed) { return; }
      if (sim.simTime >= sim.TMAX && !sim.playing) { simResetState(); }
      sim.playing = !sim.playing;
      sim.lastFrameTs = performance.now();
      var sum = document.getElementById("sim-summary");
      if (sum && sim.playing) { sum.hidden = true; }
      simUpdateDock();
    });
  }
  var step = document.getElementById("sim-step");
  if (step) {
    step.addEventListener("click", function () {
      if (!sim.ready || sim.failed) { return; }
      simSetTime(sim.simTime / 10 + 0.5);
    });
  }
  var reset = document.getElementById("sim-reset");
  if (reset) {
    reset.addEventListener("click", function () {
      if (!sim.ready || sim.failed) { return; }
      simResetState();
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll(".sim-speed-btn"), function (b) {
    b.addEventListener("click", function () {
      sim.speed = parseInt(b.getAttribute("data-speed"), 10) || 1;
      Array.prototype.forEach.call(document.querySelectorAll(".sim-speed-btn"), function (x) {
        x.setAttribute("aria-pressed", String(x === b));
      });
    });
  });
  var slider = document.getElementById("sim-timeline");
  if (slider) {
    slider.addEventListener("input", function () {
      simSetTime(parseInt(slider.value, 10) / 10);
    });
  }

  Array.prototype.forEach.call(document.querySelectorAll(".sim-scenario-btn"), function (b) {
    b.addEventListener("click", function () { simSetScenario(b.getAttribute("data-scenario")); });
  });
  Array.prototype.forEach.call(document.querySelectorAll(".sim-layer-btn"), function (b) {
    b.addEventListener("click", function () {
      var on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", String(on));
      simToggleLayer(b.getAttribute("data-layer"), on);
    });
  });

  var blockT = document.getElementById("sim-block-toggle");
  if (blockT) {
    blockT.addEventListener("click", function () { simToggleBlockExit(); });
  }
  var bsel = document.getElementById("sim-block-exit");
  if (bsel) {
    bsel.addEventListener("change", function () {
      if (!sim.ready) { return; }
      sim.blockOverrideId = bsel.value || null;
      sim.blockExit1 = !!sim.blockOverrideId;
      var bt = document.getElementById("sim-block-toggle");
      if (bt) { bt.setAttribute("aria-pressed", String(sim.blockExit1)); }
      simRebuild();
      simResetState();
    });
  }
  var bldSel = document.getElementById("sim-building");
  if (bldSel) {
    bldSel.addEventListener("change", function () {
      sim.selectedBuildingId = bldSel.value;
      sim.selectedFloorIdx = 0;
      if (sim.ready) { simRebuild(); simResetState(); simApplyCamera("free"); }
    });
  }
  var pc = document.getElementById("sim-people-count");
  if (pc) {
    pc.addEventListener("change", function () {
      if (!sim.ready) { return; }
      simRebuild();
      simResetState();
    });
  }

  simBindPick();
  window.addEventListener("resize", simResize);
});
