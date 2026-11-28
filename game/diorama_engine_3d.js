// ============================================================================
// Infinity 2.5D Orthographic Cylinder-Placeholder & Hot-Swap Stage Engine
// 严格对齐 CyberShp 最新 main (638b8c4 / a089418) 正交相机倾角 (-16.0, 12.1, 13.3)：
// 1. 默认使用 Three.js 3D 圆柱体（CylinderGeometry + 重墨 EdgesGeometry 描边 + 双层接地影 + 光柱环）占位；
// 2. 内置零改代码素材热替换管线（ART_MANIFEST）：填入 diorama / spriteSheet / propUrl 后自动替换为正式美术！
// ============================================================================
(function (global) {
  'use strict';

  // 与 sim/world25d/engine_25d.js CAMERA_25D_SPEC 1:1 保持一致
  const CAMERA_SPEC = {
    isoOffsetX: -16.0,
    isoOffsetY: 12.1,
    isoOffsetZ: 13.3,
    isoYaw: Math.atan2(-16.0, 13.3),
    spriteTiltRad: 0.34,
    orthoHalfH: 5.8
  };

  // 与 sim/world25d/scene_architect.js createOrthoDioramaProjection 保持一致，供后续正式 Diorama 1:1 替换
  function createOrthoDioramaProjection(cfg) {
    const cx = cfg.camOffsetX !== undefined ? cfg.camOffsetX : CAMERA_SPEC.isoOffsetX;
    const cy = cfg.camOffsetY !== undefined ? cfg.camOffsetY : CAMERA_SPEC.isoOffsetY;
    const cz = cfg.camOffsetZ !== undefined ? cfg.camOffsetZ : CAMERA_SPEC.isoOffsetZ;
    const L = Math.sqrt(cx * cx + cy * cy + cz * cz) || 1;
    const rayX = cx / L, rayY = cy / L, rayZ = cz / L;
    const fx = -rayX, fy = -rayY, fz = -rayZ;
    let rx = -fz, rz = fx;
    const rL = Math.sqrt(rx * rx + rz * rz) || 1;
    rx /= rL; rz /= rL;
    const ux = -rz * fy;
    const uy = rz * fx - rx * fz;
    const uz = rx * fy;

    const W = cfg.width || 20.0;
    const H = W / (cfg.aspect || (16 / 9));

    function screenDeltaToGround(sx, sy) {
      const t = (sy * uy) / fy;
      return {
        dx: sx * rx + sy * ux - t * fx,
        dz: sx * rz + sy * uz - t * fz
      };
    }

    function uvToGround(u, v) {
      const d = screenDeltaToGround((u - 0.5) * W, (0.5 - v) * H);
      return { x: d.dx, z: d.dz };
    }

    return {
      corners: {
        tl: uvToGround(0, 0),
        tr: uvToGround(1, 0),
        br: uvToGround(1, 1),
        bl: uvToGround(0, 1)
      }
    };
  }

  function makeFloorGridTexture(THREE, baseHex, lineHex, accentHex) {
    if (typeof document === 'undefined') return null;
    const c = document.createElement('canvas');
    c.width = 256;
    c.height = 256;
    const ctx = c.getContext('2d');
    ctx.fillStyle = baseHex || '#121821';
    ctx.fillRect(0, 0, 256, 256);

    // Subtle stone/metal tonal variation
    ctx.fillStyle = 'rgba(255,255,255,0.022)';
    ctx.fillRect(8, 8, 112, 112);
    ctx.fillRect(136, 136, 112, 112);
    ctx.fillStyle = 'rgba(0,0,0,0.16)';
    ctx.fillRect(136, 8, 112, 112);

    // Heavy-ink tile seams
    ctx.strokeStyle = lineHex || '#06080d';
    ctx.lineWidth = 4;
    ctx.strokeRect(2, 2, 252, 252);
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(128, 0); ctx.lineTo(128, 256);
    ctx.moveTo(0, 128); ctx.lineTo(256, 128);
    ctx.stroke();

    // Corner rivet dots
    ctx.fillStyle = accentHex || 'rgba(111,216,234,0.16)';
    [14, 114, 142, 242].forEach(px => {
      [14, 114, 142, 242].forEach(py => {
        ctx.fillRect(px - 2, py - 2, 4, 4);
      });
    });

    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    return tex;
  }

  function addInkEdges(THREE, parent, mesh, thresholdAngle) {
    const edgesGeo = new THREE.EdgesGeometry(mesh.geometry, thresholdAngle || 20);
    const lineMat = new THREE.LineBasicMaterial({ color: 0x030508 });
    const lines = new THREE.LineSegments(edgesGeo, lineMat);
    lines.position.copy(mesh.position);
    lines.rotation.copy(mesh.rotation);
    lines.scale.copy(mesh.scale);
    parent.add(lines);
    return { geo: edgesGeo, mat: lineMat };
  }

  class DioramaStageController {
    constructor() {
      this.THREE = global.THREE || null;
      this.container = null;
      this.labelLayer = null;
      this.promptEl = null;
      this.renderer = null;
      this.scene = null;
      this.camera = null;
      this.rafId = null;
      this.disposables = { geos: [], mats: [], texs: [] };

      this.currentRoomKey = null;
      this.roomSpec = null;
      this.manifest = null;
      this.onInteract = null;

      this.player = {
        x: 0,
        z: 0,
        yaw: 0,
        target: null,
        pendingEntity: null,
        group: null,
        ringMat: null
      };
      this.entities = []; // NPCs, workbenches, clues, doors, enemies
      this.nearestEntity = null;
      this.keys = Object.create(null);
      this.clockStart = performance.now();

      this._boundKeyDown = (e) => this._onKeyDown(e);
      this._boundKeyUp = (e) => this._onKeyUp(e);
      this._boundResize = () => this.resize();
      this._boundPointerDown = (e) => this._onPointerDown(e);
    }

    trackGeo(g) { this.disposables.geos.push(g); return g; }
    trackMat(m) { this.disposables.mats.push(m); return m; }
    trackTex(t) { if (t) this.disposables.texs.push(t); return t; }

    mount(containerEl, labelLayerEl, promptEl, options) {
      if (!this.THREE || !containerEl || typeof document === 'undefined') return false;
      this.manifest = (options && options.manifest) || {};
      this.onInteract = (options && options.onInteract) || null;

      // Reuse existing WebGLRenderer if mounted to a fresh DOM container after UI.render()
      if (!this.renderer) {
        try {
          this.renderer = new this.THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
          this.renderer.setPixelRatio(Math.min(global.devicePixelRatio || 1, 2));
          if ('outputEncoding' in this.renderer && this.THREE.sRGBEncoding) {
            this.renderer.outputEncoding = this.THREE.sRGBEncoding;
          }
        } catch (err) {
          this.renderer = null;
          return false;
        }
        global.addEventListener('keydown', this._boundKeyDown);
        global.addEventListener('keyup', this._boundKeyUp);
        global.addEventListener('resize', this._boundResize);
      }

      this.container = containerEl;
      this.labelLayer = labelLayerEl;
      this.promptEl = promptEl;

      if (this.renderer.domElement.parentElement !== containerEl) {
        containerEl.innerHTML = '';
        this.renderer.domElement.style.width = '100%';
        this.renderer.domElement.style.height = '100%';
        this.renderer.domElement.style.display = 'block';
        containerEl.appendChild(this.renderer.domElement);
        this.renderer.domElement.removeEventListener('pointerdown', this._boundPointerDown);
        this.renderer.domElement.addEventListener('pointerdown', this._boundPointerDown);
      }

      this.resize();
      if (options && options.roomSpec) {
        this.loadRoom(options.roomKey, options.roomSpec);
      }
      if (!this.rafId) {
        this._tick();
      }
      return true;
    }

    resize() {
      if (!this.renderer || !this.container || !this.THREE) return;
      const w = Math.max(320, this.container.clientWidth || 960);
      const h = Math.max(240, this.container.clientHeight || 540);
      this.renderer.setSize(w, h, false);

      const aspect = w / h;
      const halfH = CAMERA_SPEC.orthoHalfH;
      const halfW = halfH * aspect;
      if (!this.camera) {
        this.camera = new this.THREE.OrthographicCamera(-halfW, halfW, halfH, -halfH, 0.1, 120);
      } else {
        this.camera.left = -halfW;
        this.camera.right = halfW;
        this.camera.top = halfH;
        this.camera.bottom = -halfH;
        this.camera.updateProjectionMatrix();
      }
    }

    clearScene() {
      this.disposables.geos.forEach(g => { try { g.dispose(); } catch {} });
      this.disposables.mats.forEach(m => { try { m.dispose(); } catch {} });
      this.disposables.texs.forEach(t => { try { t.dispose(); } catch {} });
      this.disposables = { geos: [], mats: [], texs: [] };
      this.entities = [];
      this.nearestEntity = null;
      if (this.labelLayer) this.labelLayer.innerHTML = '';
    }

    loadRoom(roomKey, spec) {
      const THREE = this.THREE;
      if (!THREE || !this.renderer) return;

      const preservePos = (this.currentRoomKey === roomKey);
      const prevX = this.player.x;
      const prevZ = this.player.z;

      this.clearScene();
      this.currentRoomKey = roomKey;
      this.roomSpec = spec;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x05060a);
      this.scene = scene;

      const W = spec.width || 13.0;
      const D = spec.depth || 9.2;

      // Ambient + Directional + Semantic Point Lights (Style-1 Heavy-Ink Lighting)
      const amb = new THREE.AmbientLight(spec.ambientColor || 0x4b5d70, spec.ambientIntensity || 0.78);
      scene.add(amb);

      const dir = new THREE.DirectionalLight(0xdceeff, 0.72);
      dir.position.set(-8, 16, 10);
      scene.add(dir);

      (spec.lights || []).forEach(lt => {
        const pl = new THREE.PointLight(lt.color || 0x6fd8ea, lt.intensity || 1.35, lt.dist || 11.0, 1.8);
        pl.position.set(lt.x || 0, lt.y || 2.4, lt.z || 0);
        scene.add(pl);
      });

      // 1. Check if CyberShp's official Master Diorama texture is configured in manifest
      const dioEntry = this.manifest && this.manifest.dioramas && this.manifest.dioramas[roomKey];
      if (dioEntry && dioEntry.masterUrl) {
        this._buildMasterDioramaStage(W, D, dioEntry);
      } else {
        this._buildCutawayBlockoutRoom(W, D, spec);
      }

      // 2. Optional Ground Ward / Special Ring (e.g. 闭以金关·画地界 in Pod 4)
      if (spec.wardRing) {
        const wardGeo = this.trackGeo(new THREE.CylinderGeometry(spec.wardRing.r || 1.75, spec.wardRing.r || 1.75, 0.10, 8, 1, true));
        const wardMat = this.trackMat(new THREE.MeshBasicMaterial({
          color: 0xd6b274,
          transparent: true,
          opacity: 0.75,
          side: THREE.DoubleSide
        }));
        const wardMesh = new THREE.Mesh(wardGeo, wardMat);
        wardMesh.position.set(spec.wardRing.x || 0, 0.07, spec.wardRing.z || 0);
        scene.add(wardMesh);
        this._wardMesh = wardMesh;
      } else {
        this._wardMesh = null;
      }

      // 3. Build Cylinder Placeholders (or Sprite/Prop overrides from manifest!) for all entities
      (spec.entities || []).forEach(ent => {
        this._spawnEntity(ent);
      });

      // 4. Spawn Player Cylinder Pawn (or Player Sprite Sheet if set in manifest!)
      const spawnX = preservePos ? prevX : (spec.playerSpawn ? spec.playerSpawn.x : 0);
      const spawnZ = preservePos ? prevZ : (spec.playerSpawn ? spec.playerSpawn.z : 1.2);
      this._spawnPlayer(spawnX, spawnZ, spec.playerLabel || '陆寻 CN-09471');
    }

    _buildMasterDioramaStage(W, D, dioEntry) {
      const THREE = this.THREE;
      const proj = createOrthoDioramaProjection({ width: dioEntry.orthoWidth || (W * 1.45), aspect: 16 / 9 });
      const loader = new THREE.TextureLoader();
      const tex = this.trackTex(loader.load(dioEntry.masterUrl));
      if ('encoding' in tex && THREE.sRGBEncoding) tex.encoding = THREE.sRGBEncoding;

      const c = proj.corners;
      const geo = this.trackGeo(new THREE.BufferGeometry());
      const pos = new Float32Array([
        c.tl.x, 0.01, c.tl.z,
        c.tr.x, 0.01, c.tr.z,
        c.br.x, 0.01, c.br.z,
        c.bl.x, 0.01, c.bl.z
      ]);
      const uvs = new Float32Array([0, 1, 1, 1, 1, 0, 0, 0]);
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
      geo.setIndex([0, 3, 2, 0, 2, 1]);
      geo.computeVertexNormals();

      const mat = this.trackMat(new THREE.MeshBasicMaterial({ map: tex }));
      this.scene.add(new THREE.Mesh(geo, mat));
    }

    _buildCutawayBlockoutRoom(W, D, spec) {
      const THREE = this.THREE;

      // Cutaway architectural slab base floating in #05060a black void
      const slabGeo = this.trackGeo(new THREE.BoxGeometry(W + 0.4, 0.34, D + 0.4));
      const slabMat = this.trackMat(new THREE.MeshStandardMaterial({ color: 0x0a0d14, roughness: 0.92 }));
      const slab = new THREE.Mesh(slabGeo, slabMat);
      slab.position.set(0, -0.18, 0);
      this.scene.add(slab);
      const slabEdges = addInkEdges(THREE, this.scene, slab, 24);
      this.trackGeo(slabEdges.geo); this.trackMat(slabEdges.mat);

      // Gridded heavy-ink floor
      const gridTex = this.trackTex(makeFloorGridTexture(
        THREE,
        spec.floorHex || '#151d28',
        '#06080e',
        spec.gridAccent || 'rgba(111,216,234,0.16)'
      ));
      if (gridTex) gridTex.repeat.set(Math.round(W / 2), Math.round(D / 2));

      const floorGeo = this.trackGeo(new THREE.PlaneGeometry(W, D));
      const floorMat = this.trackMat(new THREE.MeshStandardMaterial({
        map: gridTex,
        color: 0xdce6f2,
        roughness: 0.84,
        metalness: 0.12
      }));
      const floor = new THREE.Mesh(floorGeo, floorMat);
      floor.rotation.x = -Math.PI / 2;
      floor.position.y = 0;
      this.scene.add(floor);

      // Two far cutaway walls (+X back-right & -Z back-left, matching camera at (-16, 12.1, 13.3))
      const wallH = spec.wallHeight || 2.65;
      const wallThick = 0.28;
      const wallMat = this.trackMat(new THREE.MeshStandardMaterial({
        color: spec.wallColor || 0x1b2533,
        roughness: 0.86,
        metalness: 0.15
      }));
      const capMat = this.trackMat(new THREE.MeshBasicMaterial({ color: 0x04060a }));

      // Back-Left Wall (-Z)
      const backLeftGeo = this.trackGeo(new THREE.BoxGeometry(W + wallThick, wallH, wallThick));
      const backLeft = new THREE.Mesh(backLeftGeo, wallMat);
      backLeft.position.set(0, wallH * 0.5, -D * 0.5 - wallThick * 0.5);
      this.scene.add(backLeft);
      const e1 = addInkEdges(THREE, this.scene, backLeft, 24);
      this.trackGeo(e1.geo); this.trackMat(e1.mat);

      const cap1Geo = this.trackGeo(new THREE.BoxGeometry(W + wallThick + 0.02, 0.08, wallThick + 0.02));
      const cap1 = new THREE.Mesh(cap1Geo, capMat);
      cap1.position.set(0, wallH + 0.04, -D * 0.5 - wallThick * 0.5);
      this.scene.add(cap1);

      // Back-Right Wall (+X)
      const backRightGeo = this.trackGeo(new THREE.BoxGeometry(wallThick, wallH, D + wallThick));
      const backRight = new THREE.Mesh(backRightGeo, wallMat);
      backRight.position.set(W * 0.5 + wallThick * 0.5, wallH * 0.5, 0);
      this.scene.add(backRight);
      const e2 = addInkEdges(THREE, this.scene, backRight, 24);
      this.trackGeo(e2.geo); this.trackMat(e2.mat);

      const cap2Geo = this.trackGeo(new THREE.BoxGeometry(wallThick + 0.02, 0.08, D + wallThick + 0.02));
      const cap2 = new THREE.Mesh(cap2Geo, capMat);
      cap2.position.set(W * 0.5 + wallThick * 0.5, wallH + 0.04, 0);
      this.scene.add(cap2);

      // Optional non-interactive structural cylinders / columns / water channels for architectural silhouette
      (spec.decorCylinders || []).forEach(dc => {
        const rTop = dc.rTop || dc.r || 0.45;
        const rBot = dc.rBot || dc.r || 0.48;
        const h = dc.h || 1.2;
        const cGeo = this.trackGeo(new THREE.CylinderGeometry(rTop, rBot, h, dc.seg || 14));
        const cMat = this.trackMat(new THREE.MeshStandardMaterial({
          color: dc.color || 0x243142,
          emissive: dc.emissive || 0x000000,
          emissiveIntensity: dc.emissiveIntensity || 0.35,
          roughness: 0.78,
          metalness: 0.22
        }));
        const mesh = new THREE.Mesh(cGeo, cMat);
        mesh.position.set(dc.x || 0, h * 0.5 + (dc.y || 0), dc.z || 0);
        if (dc.rotZ) mesh.rotation.z = dc.rotZ;
        if (dc.rotX) mesh.rotation.x = dc.rotX;
        this.scene.add(mesh);
        const ed = addInkEdges(THREE, this.scene, mesh, 24);
        this.trackGeo(ed.geo); this.trackMat(ed.mat);
      });
    }

    _spawnPlayer(x, z, labelText) {
      const THREE = this.THREE;
      const g = new THREE.Group();
      g.position.set(x, 0, z);

      // Contact Shadow + Cast Shadow (Art Bible Iron Rule 2)
      const contactGeo = this.trackGeo(new THREE.CircleGeometry(0.46, 20));
      const contactMat = this.trackMat(new THREE.MeshBasicMaterial({ color: 0x020306, transparent: true, opacity: 0.88 }));
      const contact = new THREE.Mesh(contactGeo, contactMat);
      contact.rotation.x = -Math.PI / 2;
      contact.position.y = 0.015;
      g.add(contact);

      const ringGeo = this.trackGeo(new THREE.RingGeometry(0.44, 0.56, 24));
      const ringMat = this.trackMat(new THREE.MeshBasicMaterial({ color: 0x6fd8ea, side: THREE.DoubleSide, transparent: true, opacity: 0.85 }));
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.024;
      g.add(ring);

      const actorSlot = this.manifest && this.manifest.actors && this.manifest.actors.player;
      if (actorSlot && actorSlot.sheetUrl) {
        this._attachBillboardSprite(g, actorSlot.sheetUrl, actorSlot.frames || 4, 1.78);
      } else {
        // Default 3D Cylinder Pawn Placeholder (1.76m Art Bible Golden Height!)
        const h = 1.76;
        const cylGeo = this.trackGeo(new THREE.CylinderGeometry(0.34, 0.39, h, 20));
        const cylMat = this.trackMat(new THREE.MeshStandardMaterial({
          color: 0x1c3140,
          emissive: 0x1c6b82,
          emissiveIntensity: 0.35,
          roughness: 0.65,
          metalness: 0.2
        }));
        const cyl = new THREE.Mesh(cylGeo, cylMat);
        cyl.position.y = h * 0.5;
        g.add(cyl);
        const ed = addInkEdges(THREE, g, cyl, 22);
        this.trackGeo(ed.geo); this.trackMat(ed.mat);

        // Glowing top bevel cap
        const capGeo = this.trackGeo(new THREE.CylinderGeometry(0.30, 0.30, 0.08, 20));
        const capMat = this.trackMat(new THREE.MeshBasicMaterial({ color: 0x6fd8ea }));
        const cap = new THREE.Mesh(capGeo, capMat);
        cap.position.y = h + 0.02;
        g.add(cap);

        // Directional facing pointer cone
        const noseGeo = this.trackGeo(new THREE.ConeGeometry(0.14, 0.32, 8));
        const noseMat = this.trackMat(new THREE.MeshBasicMaterial({ color: 0xd6b274 }));
        const nose = new THREE.Mesh(noseGeo, noseMat);
        nose.rotation.x = Math.PI / 2;
        nose.position.set(0, 1.05, 0.44);
        g.add(nose);
      }

      this.scene.add(g);
      this.player.x = x;
      this.player.z = z;
      this.player.target = null;
      this.player.pendingEntity = null;
      this.player.group = g;
      this.player.ringMat = ringMat;
      this.player.labelEl = this._createLabelEl(labelText, 'is-player', null);
    }

    _spawnEntity(ent) {
      const THREE = this.THREE;
      const g = new THREE.Group();
      g.position.set(ent.x || 0, 0, ent.z || 0);

      const palette = {
        ally: { body: 0x1e2d29, rim: 0x58c4a6, cls: 'emerald' },
        leader: { body: 0x2c2416, rim: 0xd6b274, cls: 'gold' },
        striker: { body: 0x331b18, rim: 0xe85d4a, cls: 'crimson' },
        tech: { body: 0x162936, rim: 0x6fd8ea, cls: 'cyan' },
        workbench: { body: 0x2b2214, rim: 0xd6b274, cls: 'gold' },
        clue: { body: 0x142630, rim: 0x6fd8ea, cls: 'cyan' },
        door: { body: 0x162622, rim: 0x58c4a6, cls: 'emerald' },
        danger: { body: 0x341117, rim: 0xff2a3f, cls: 'crimson' }
      };
      const p = palette[ent.kind] || palette.workbench;
      const h = ent.h || (ent.kind === 'danger' ? 2.45 : (['ally', 'leader', 'striker', 'tech'].includes(ent.kind) ? 1.72 : (ent.kind === 'door' ? 1.95 : 1.08)));
      const r = ent.r || (ent.kind === 'workbench' ? 0.52 : (ent.kind === 'door' ? 0.42 : 0.36));

      // Ground Contact Shadow & Interactive Ring
      const shGeo = this.trackGeo(new THREE.CircleGeometry(r * 1.25, 18));
      const shMat = this.trackMat(new THREE.MeshBasicMaterial({ color: 0x020306, transparent: true, opacity: 0.85 }));
      const sh = new THREE.Mesh(shGeo, shMat);
      sh.rotation.x = -Math.PI / 2;
      sh.position.y = 0.014;
      g.add(sh);

      const ringGeo = this.trackGeo(new THREE.RingGeometry(r * 1.15, r * 1.42, 22));
      const ringMat = this.trackMat(new THREE.MeshBasicMaterial({ color: p.rim, side: THREE.DoubleSide, transparent: true, opacity: 0.62 }));
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.022;
      g.add(ring);

      // Check manifest for official sprite / prop override; otherwise render 3D Cylinder Placeholder!
      const actorOverride = ent.slotKey && this.manifest && this.manifest.actors && this.manifest.actors[ent.slotKey];
      const propOverride = ent.slotKey && this.manifest && this.manifest.props && this.manifest.props[ent.slotKey];

      if (actorOverride && actorOverride.sheetUrl) {
        this._attachBillboardSprite(g, actorOverride.sheetUrl, actorOverride.frames || 4, h);
      } else if (propOverride && propOverride.url) {
        this._attachBillboardSprite(g, propOverride.url, 1, h);
      } else {
        // Pure 3D Cylinder Placeholder ("先用圆柱体占位，等出素材以后再替换")
        const cylGeo = this.trackGeo(new THREE.CylinderGeometry(r * 0.92, r * 1.04, h, 18));
        const cylMat = this.trackMat(new THREE.MeshStandardMaterial({
          color: p.body,
          emissive: p.rim,
          emissiveIntensity: 0.22,
          roughness: 0.72,
          metalness: 0.22
        }));
        const cyl = new THREE.Mesh(cylGeo, cylMat);
        cyl.position.y = h * 0.5;
        g.add(cyl);
        const ed = addInkEdges(THREE, g, cyl, 22);
        this.trackGeo(ed.geo); this.trackMat(ed.mat);

        const capGeo = this.trackGeo(new THREE.CylinderGeometry(r * 0.82, r * 0.82, 0.07, 18));
        const capMat = this.trackMat(new THREE.MeshBasicMaterial({ color: p.rim }));
        const cap = new THREE.Mesh(capGeo, capMat);
        cap.position.y = h + 0.02;
        g.add(cap);

        // Translucent beacon cylinder on workbenches/clues/doors (CyberShp engine_25d.js style)
        if (['workbench', 'clue', 'door', 'danger'].includes(ent.kind)) {
          const beamGeo = this.trackGeo(new THREE.CylinderGeometry(r * 0.35, r * 0.75, 2.2, 12, 1, true));
          const beamMat = this.trackMat(new THREE.MeshBasicMaterial({
            color: p.rim,
            transparent: true,
            opacity: 0.18,
            depthWrite: false,
            side: THREE.DoubleSide
          }));
          const beam = new THREE.Mesh(beamGeo, beamMat);
          beam.position.y = h + 0.8;
          g.add(beam);
        }
      }

      this.scene.add(g);
      const record = {
        id: ent.id,
        act: ent.act,
        keyHint: ent.keyHint || 'E',
        label: ent.label,
        x: ent.x || 0,
        z: ent.z || 0,
        r: r + 0.35,
        h,
        group: g,
        ring,
        ringMat,
        cls: p.cls,
        solid: ent.kind !== 'door'
      };
      record.labelEl = this._createLabelEl(
        `<span class="ds-keycap ${p.cls === 'cyan' ? 'cyan' : ''}">${record.keyHint}</span>${ent.label}`,
        `is-entity ${p.cls}`,
        () => this.walkToAndInteract(record)
      );
      this.entities.push(record);
    }

    _attachBillboardSprite(group, url, frameCount, heightMeters) {
      const THREE = this.THREE;
      const loader = new THREE.TextureLoader();
      const tex = this.trackTex(loader.load(url));
      if ('encoding' in tex && THREE.sRGBEncoding) tex.encoding = THREE.sRGBEncoding;
      tex.repeat.set(1 / Math.max(1, frameCount), 1);

      const geo = this.trackGeo(new THREE.PlaneGeometry(heightMeters * 0.92, heightMeters));
      const mat = this.trackMat(new THREE.MeshStandardMaterial({
        map: tex,
        transparent: true,
        alphaTest: 0.12,
        roughness: 0.85
      }));
      const plane = new THREE.Mesh(geo, mat);
      plane.position.y = heightMeters * 0.5;
      plane.rotation.order = 'YXZ';
      plane.rotation.y = CAMERA_SPEC.isoYaw;
      plane.rotation.x = -CAMERA_SPEC.spriteTiltRad;
      group.add(plane);
    }

    _createLabelEl(html, cls, onClick) {
      if (!this.labelLayer || typeof document === 'undefined') return null;
      const el = document.createElement(onClick ? 'button' : 'div');
      if (onClick) el.type = 'button';
      el.className = 'ds-3d-tag ' + (cls || '');
      el.innerHTML = html;
      if (onClick) {
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          onClick();
        });
      }
      this.labelLayer.appendChild(el);
      return el;
    }

    walkToAndInteract(entityRecord) {
      if (!entityRecord) return;
      const dx = this.player.x - entityRecord.x;
      const dz = this.player.z - entityRecord.z;
      const dist = Math.hypot(dx, dz) || 1;
      const stopDist = entityRecord.r + 0.55;
      if (dist <= stopDist + 0.25) {
        if (this.onInteract) this.onInteract(entityRecord.act);
        return;
      }
      this.player.target = {
        x: entityRecord.x + (dx / dist) * stopDist,
        z: entityRecord.z + (dz / dist) * stopDist
      };
      this.player.pendingEntity = entityRecord;
    }

    _onPointerDown(e) {
      if (!this.THREE || !this.camera || !this.renderer || !this.roomSpec) return;
      const rect = this.renderer.domElement.getBoundingClientRect();
      const ndcX = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      const ndcY = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      const raycaster = new this.THREE.Raycaster();
      raycaster.setFromCamera(new this.THREE.Vector2(ndcX, ndcY), this.camera);

      // Check if clicked near an entity cylinder first
      for (let i = 0; i < this.entities.length; i++) {
        const ent = this.entities[i];
        const hits = raycaster.intersectObject(ent.group, true);
        if (hits && hits.length > 0) {
          this.walkToAndInteract(ent);
          return;
        }
      }

      // Otherwise intersect ground plane y = 0 for free click-to-move!
      const groundPlane = new this.THREE.Plane(new this.THREE.Vector3(0, 1, 0), 0);
      const pt = new this.THREE.Vector3();
      if (raycaster.ray.intersectPlane(groundPlane, pt)) {
        const halfW = (this.roomSpec.width || 13) * 0.5 - 0.55;
        const halfD = (this.roomSpec.depth || 9.2) * 0.5 - 0.55;
        this.player.target = {
          x: Math.max(-halfW, Math.min(halfW, pt.x)),
          z: Math.max(-halfD, Math.min(halfD, pt.z))
        };
        this.player.pendingEntity = null;
      }
    }

    _onKeyDown(e) {
      const tag = (e.target && e.target.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea') return;
      const k = e.key.toLowerCase();
      this.keys[k] = true;

      if (k === 'f' && this.nearestEntity && this.onInteract) {
        e.preventDefault();
        this.onInteract(this.nearestEntity.act);
      }
    }

    _onKeyUp(e) {
      this.keys[e.key.toLowerCase()] = false;
    }

    _tick() {
      this.rafId = requestAnimationFrame(() => this._tick());
      if (!this.renderer || !this.scene || !this.camera || !this.roomSpec) return;

      const dt = 0.016;
      const speed = 5.4;
      const halfW = (this.roomSpec.width || 13) * 0.5 - 0.55;
      const halfD = (this.roomSpec.depth || 9.2) * 0.5 - 0.55;

      // Isometric screen-space WASD basis aligned to camera (-16, 12.1, 13.3):
      // Screen-Up = (+0.768, -0.640), Screen-Right = (+0.640, +0.768)
      let inX = 0, inY = 0;
      if (this.keys['w'] || this.keys['arrowup']) inY += 1;
      if (this.keys['s'] || this.keys['arrowdown']) inY -= 1;
      if (this.keys['d'] || this.keys['arrowright']) inX += 1;
      if (this.keys['a'] || this.keys['arrowleft']) inX -= 1;

      if (inX !== 0 || inY !== 0) {
        const len = Math.hypot(inX, inY) || 1;
        inX /= len; inY /= len;
        const moveX = (inY * 0.768 + inX * 0.640) * speed * dt;
        const moveZ = (inY * -0.640 + inX * 0.768) * speed * dt;
        this._movePlayer(moveX, moveZ, halfW, halfD);
        this.player.target = null;
        this.player.pendingEntity = null;
      } else if (this.player.target) {
        const dx = this.player.target.x - this.player.x;
        const dz = this.player.target.z - this.player.z;
        const dist = Math.hypot(dx, dz);
        if (dist < 0.14) {
          const pending = this.player.pendingEntity;
          this.player.target = null;
          this.player.pendingEntity = null;
          if (pending && this.onInteract) {
            this.onInteract(pending.act);
          }
        } else {
          const step = Math.min(dist, speed * 1.15 * dt);
          this._movePlayer((dx / dist) * step, (dz / dist) * step, halfW, halfD);
        }
      }

      // Update camera isometric tracking
      const lookX = this.player.x * 0.28;
      const lookZ = this.player.z * 0.28;
      this.camera.position.set(
        lookX + CAMERA_SPEC.isoOffsetX,
        CAMERA_SPEC.isoOffsetY,
        lookZ + CAMERA_SPEC.isoOffsetZ
      );
      this.camera.lookAt(lookX, 0.55, lookZ);

      // Pulse entity rings & find nearest interactable cylinder
      const t = (performance.now() - this.clockStart) * 0.001;
      if (this._wardMesh) this._wardMesh.rotation.y = t * 0.45;

      let best = null;
      let bestDist = 2.55;
      for (let i = 0; i < this.entities.length; i++) {
        const ent = this.entities[i];
        const d = Math.hypot(ent.x - this.player.x, ent.z - this.player.z);
        if (d < bestDist) {
          bestDist = d;
          best = ent;
        }
        const s = 1 + Math.sin(t * 3.2 + i) * 0.06;
        ent.ring.scale.set(s, s, 1);
      }
      this.nearestEntity = best;

      if (this.promptEl) {
        if (best) {
          this.promptEl.style.display = 'inline-flex';
          this.promptEl.innerHTML = `<span class="ds-keycap">F</span>近距交互：${best.label}`;
          this.promptEl.onclick = () => { if (this.onInteract) this.onInteract(best.act); };
        } else {
          this.promptEl.style.display = 'none';
        }
      }

      this.renderer.render(this.scene, this.camera);
      this._updateProjectedLabels();
    }

    _movePlayer(mx, mz, halfW, halfD) {
      let nx = Math.max(-halfW, Math.min(halfW, this.player.x + mx));
      let nz = Math.max(-halfD, Math.min(halfD, this.player.z + mz));

      // Smooth cylinder-to-cylinder push-out collision
      for (let i = 0; i < this.entities.length; i++) {
        const ent = this.entities[i];
        if (!ent.solid) continue;
        const dx = nx - ent.x;
        const dz = nz - ent.z;
        const minR = ent.r + 0.22;
        const d = Math.hypot(dx, dz);
        if (d > 0.001 && d < minR) {
          nx = ent.x + (dx / d) * minR;
          nz = ent.z + (dz / d) * minR;
        }
      }

      if (Math.hypot(mx, mz) > 0.002) {
        this.player.yaw = Math.atan2(mx, mz);
        if (this.player.group) this.player.group.rotation.y = this.player.yaw;
      }
      this.player.x = nx;
      this.player.z = nz;
      if (this.player.group) this.player.group.position.set(nx, 0, nz);
    }

    _updateProjectedLabels() {
      if (!this.labelLayer || !this.camera || !this.container) return;
      const w = this.container.clientWidth || 1;
      const h = this.container.clientHeight || 1;
      const v = new this.THREE.Vector3();

      const place = (el, wx, wy, wz) => {
        if (!el) return;
        v.set(wx, wy, wz).project(this.camera);
        const sx = (v.x * 0.5 + 0.5) * w;
        const sy = (-v.y * 0.5 + 0.5) * h;
        el.style.left = sx.toFixed(1) + 'px';
        el.style.top = sy.toFixed(1) + 'px';
      };

      place(this.player.labelEl, this.player.x, 2.05, this.player.z);
      for (let i = 0; i < this.entities.length; i++) {
        const ent = this.entities[i];
        place(ent.labelEl, ent.x, ent.h + 0.34, ent.z);
        if (ent.labelEl) {
          ent.labelEl.classList.toggle('is-near', this.nearestEntity === ent);
        }
      }
    }
  }

  global.DioramaEngine3D = new DioramaStageController();
})(typeof window !== 'undefined' ? window : globalThis);
