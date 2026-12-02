/* ============================================================================
 * INFINITY // 3D HEAVY-INK CEL-SHADING, INVERTED-HULL OUTLINE & GLB RIG RUNTIME
 * Classic non-module script attaching window.INFINITY.HeavyInk3D
 *
 * Implements the locked 2.5D Heavy-Ink 3D Architecture:
 *   1. Mignola Two-Step Crush-Black Cel Shader (onBeforeCompile over
 *      MeshStandardMaterial — preserves SkinnedMesh bones, SpotLight/PointLight
 *      attenuation, normal maps, emissive masks & status hit/SAN effects).
 *   2. Dual Ink Outline Pipeline:
 *      - SkinnedMesh & static Mesh Inverted-Hull silhouette (BackSide normal push)
 *      - Architectural EdgesGeometry crease ink lines (#05070c)
 *   3. GLB Loader, Cache, Modular Scene Kit Spawner & Layout Collision Descriptor.
 *   4. 10-Action Skeletal Controller with RightHandSocket / LeftHandSocket real-time
 *      4-style weapon swapping + toggleable 12 FPS Stepped Comic Interpolation.
 *   5. Two-Gear Orthographic Camera Zoom Resolver (18% Investigation <-> 13% Combat).
 * ============================================================================ */
(function (global) {
  'use strict';

  var INFINITY = (global.INFINITY = global.INFINITY || {});

  var CANONICAL_ACTIONS = [
    'idle',
    'sneak_torch',
    'run',
    'dash',
    'interact_crouch',
    'slash_combo',
    'ranged_fire',
    'occult_cast',
    'parry',
    'hurt_down'
  ];

  var WEAPON_STYLES = ['sword', 'cyber', 'occult', 'tactical'];

  var WEAPON_NODE_BY_STYLE = {
    sword: 'weapon_sword',
    cyber: 'weapon_cyber',
    occult: 'weapon_occult',
    tactical: 'weapon_tactical'
  };

  // Exact orthographic zoom calibration for orthoFrustumHalfH = 6.25 (base viewH = 12.5m)
  // Camera ray (-16.0, 12.1, 13.3) => pitch = 30.18 deg (cos = 0.8644)
  // Player 1.76m * 0.8644 = 1.521m projected height:
  //   - exploreZoom 1.48 => viewH 8.45m => 18.0% viewport height (Investigation / Stealth gear)
  //   - combatZoom  1.06 => viewH 11.79m => 12.9% viewport height (Tactical Combat gear; Boss 2.75m => 20.2%)
  var CAMERA_GEAR_SPEC = {
    orthoFrustumHalfH: 6.25,
    pitchDeg: 30.18,
    exploreZoom: 1.48,
    combatZoom: 1.06,
    inspectZoom: 1.58,
    combatTriggerDist: 16.5,
    combatLingerSec: 3.2
  };

  var glbPromiseCache = Object.create(null);
  var glbAssetCache = Object.create(null);

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }

  function lerpAngle(a, b, t) {
    var diff = b - a;
    while (diff > Math.PI) diff -= Math.PI * 2;
    while (diff < -Math.PI) diff += Math.PI * 2;
    return a + diff * clamp(t, 0, 1);
  }

  /* --------------------------------------------------------------------------
   * 1. Two-Gear Orthographic Zoom Resolver (Pure / Unit-Testable)
   * -------------------------------------------------------------------------- */
  function computeCameraGearState(ctx) {
    var c = ctx || {};
    var inInspect = Boolean(c.isInspecting);
    var bossDist = (typeof c.bossDist === 'number' && isFinite(c.bossDist)) ? c.bossDist : 999;
    var bossAlert = Boolean(c.bossAlert);
    var recentCombatSec = (typeof c.recentCombatSec === 'number') ? c.recentCombatSec : 999;
    var isAttacking = Boolean(c.isAttacking);
    var isDashing = Boolean(c.isDashing);

    var inCombatGear =
      !inInspect &&
      (bossAlert ||
       bossDist <= CAMERA_GEAR_SPEC.combatTriggerDist ||
       recentCombatSec <= CAMERA_GEAR_SPEC.combatLingerSec ||
       isAttacking ||
       isDashing);

    var gear = inInspect ? 'inspect' : (inCombatGear ? 'combat' : 'explore');
    var targetZoom = inInspect
      ? CAMERA_GEAR_SPEC.inspectZoom
      : (inCombatGear ? CAMERA_GEAR_SPEC.combatZoom : CAMERA_GEAR_SPEC.exploreZoom);

    var cosPitch = Math.cos((CAMERA_GEAR_SPEC.pitchDeg * Math.PI) / 180);
    var viewH = (CAMERA_GEAR_SPEC.orthoFrustumHalfH * 2.0) / targetZoom;
    var playerVpPct = ((1.76 * cosPitch) / viewH) * 100.0;
    var bossVpPct = ((2.75 * cosPitch) / viewH) * 100.0;

    return {
      gear: gear,
      targetZoom: targetZoom,
      viewHeightMeters: viewH,
      playerViewportPct: playerVpPct,
      bossViewportPct: bossVpPct
    };
  }

  /* --------------------------------------------------------------------------
   * 2. Mignola Two-Step Heavy-Ink Cel Material Enhancement
   * -------------------------------------------------------------------------- */
  function applyMignolaMaterial(THREE, mat, opts) {
    if (!THREE || !mat) return null;
    var cfg = opts || {};
    if (mat.userData && mat.userData._mignolaApplied) {
      return mat.userData.mignolaUniforms;
    }

    var uniforms = {
      uInkCrushThreshold: { value: cfg.crushThreshold !== undefined ? cfg.crushThreshold : 0.13 },
      uInkMidThreshold: { value: cfg.midThreshold !== undefined ? cfg.midThreshold : 0.42 },
      uInkRimThreshold: { value: cfg.rimThreshold !== undefined ? cfg.rimThreshold : 0.76 },
      uInkHatchStrength: { value: cfg.hatchStrength !== undefined ? cfg.hatchStrength : 0.35 },
      uInkShadowTint: { value: new THREE.Color(cfg.shadowHex !== undefined ? cfg.shadowHex : 0x101826) },
      uInkCrushColor: { value: new THREE.Color(cfg.crushHex !== undefined ? cfg.crushHex : 0x04060b) },
      uHitFlash: { value: 0.0 },
      uWhiteFlash: { value: 0.0 },
      uStatusTime: { value: 0.0 },
      uHpRatio: { value: 1.0 },
      uSanRatio: { value: 1.0 },
      uVitalColor: { value: new THREE.Color(cfg.vitalHex !== undefined ? cfg.vitalHex : 0x68c8de) }
    };

    mat.roughness = cfg.roughness !== undefined ? cfg.roughness : Math.max(0.58, mat.roughness || 0.72);
    mat.metalness = cfg.metalness !== undefined ? cfg.metalness : Math.min(0.28, mat.metalness || 0.12);

    var cacheTag = cfg.isActor ? 'mignola_heavy_ink_actor_v1' : 'mignola_heavy_ink_env_v1';
    mat.customProgramCacheKey = function () {
      return cacheTag;
    };

    var prevBeforeCompile = mat.onBeforeCompile;
    mat.onBeforeCompile = function (shader, renderer) {
      if (typeof prevBeforeCompile === 'function') {
        try { prevBeforeCompile.call(mat, shader, renderer); } catch (_) {}
      }
      shader.uniforms.uInkCrushThreshold = uniforms.uInkCrushThreshold;
      shader.uniforms.uInkMidThreshold = uniforms.uInkMidThreshold;
      shader.uniforms.uInkRimThreshold = uniforms.uInkRimThreshold;
      shader.uniforms.uInkHatchStrength = uniforms.uInkHatchStrength;
      shader.uniforms.uInkShadowTint = uniforms.uInkShadowTint;
      shader.uniforms.uInkCrushColor = uniforms.uInkCrushColor;
      shader.uniforms.uHitFlash = uniforms.uHitFlash;
      shader.uniforms.uWhiteFlash = uniforms.uWhiteFlash;
      shader.uniforms.uStatusTime = uniforms.uStatusTime;
      shader.uniforms.uHpRatio = uniforms.uHpRatio;
      shader.uniforms.uSanRatio = uniforms.uSanRatio;
      shader.uniforms.uVitalColor = uniforms.uVitalColor;

      shader.fragmentShader = shader.fragmentShader
        .replace(
          '#include <common>',
          [
            '#include <common>',
            'uniform float uInkCrushThreshold;',
            'uniform float uInkMidThreshold;',
            'uniform float uInkRimThreshold;',
            'uniform float uInkHatchStrength;',
            'uniform vec3 uInkShadowTint;',
            'uniform vec3 uInkCrushColor;',
            'uniform float uHitFlash;',
            'uniform float uWhiteFlash;',
            'uniform float uStatusTime;',
            'uniform float uHpRatio;',
            'uniform float uSanRatio;',
            'uniform vec3 uVitalColor;'
          ].join('\n')
        )
        .replace(
          '#include <output_fragment>',
          [
            '// Mignola Heavy-Ink Graphic Cel Quantization (3-band hard shadow + diagonal pen hatching)',
            '// Injected strictly BEFORE <output_fragment> writes gl_FragColor from outgoingLight!',
            'vec3 baseAlb = max(diffuseColor.rgb, vec3(0.025));',
            'vec3 litEnergy = outgoingLight - totalEmissiveRadiance;',
            'float relLum = dot(litEnergy / baseAlb, vec3(0.299, 0.587, 0.114));',
            'float hatchCoord = (gl_FragCoord.x + gl_FragCoord.y) * 0.58;',
            'float penStripe = step(0.46, fract(hatchCoord * 0.22));',
            'vec3 celColor;',
            'if (relLum < uInkCrushThreshold) {',
            '  celColor = mix(uInkCrushColor, diffuseColor.rgb * uInkShadowTint * 0.45, penStripe * 0.12);',
            '} else if (relLum < uInkMidThreshold) {',
            '  float midHatch = (relLum < uInkCrushThreshold * 1.45) ? (1.0 - uInkHatchStrength * (1.0 - penStripe)) : 1.0;',
            '  celColor = mix(uInkCrushColor, diffuseColor.rgb * 0.52 + uInkShadowTint * 0.16, 0.88) * midHatch;',
            '} else if (relLum < uInkRimThreshold) {',
            '  celColor = diffuseColor.rgb * 0.94;',
            '} else {',
            '  celColor = diffuseColor.rgb * 1.18 + vec3(0.035);',
            '}',
            'outgoingLight = celColor + totalEmissiveRadiance;',
            'if (uHitFlash > 0.01) {',
            '  outgoingLight = mix(outgoingLight, vec3(1.0, 0.28, 0.36), clamp(uHitFlash, 0.0, 0.85));',
            '}',
            'if (uWhiteFlash > 0.01) {',
            '  outgoingLight = mix(outgoingLight, vec3(1.0, 0.98, 0.96), clamp(uWhiteFlash, 0.0, 0.95));',
            '}',
            'float lowHp = smoothstep(0.38, 0.08, uHpRatio);',
            'if (lowHp > 0.01) {',
            '  float pulse = pow(max(0.0, sin(uStatusTime * 5.4)), 4.0);',
            '  outgoingLight += vec3(0.85, 0.08, 0.16) * pulse * lowHp * 0.35;',
            '}',
            '#include <output_fragment>'
          ].join('\n')
        );
    };

    mat.userData._mignolaApplied = true;
    mat.userData.mignolaUniforms = uniforms;
    mat.needsUpdate = true;
    return uniforms;
  }

  /* --------------------------------------------------------------------------
   * 3. Inverted-Hull Silhouette (SkinnedMesh & Mesh) + Crease Ink Lines
   * -------------------------------------------------------------------------- */
  function createInvertedHullMaterial(THREE, thickness, inkHex) {
    var mat = new THREE.ShaderMaterial({
      uniforms: {
        uOutlineThickness: { value: thickness !== undefined ? thickness : 0.022 },
        uOutlineColor: { value: new THREE.Color(inkHex !== undefined ? inkHex : 0x04060b) }
      },
      vertexShader: [
        '#include <common>',
        '#include <skinning_pars_vertex>',
        'uniform float uOutlineThickness;',
        'void main() {',
        '  #include <beginnormal_vertex>',
        '  #include <morphnormal_vertex>',
        '  #include <skinbase_vertex>',
        '  #include <skinnormal_vertex>',
        '  #include <defaultnormal_vertex>',
        '  #include <begin_vertex>',
        '  vec3 pushDir = length(objectNormal) > 0.0001 ? normalize(objectNormal) : vec3(0.0, 1.0, 0.0);',
        '  transformed += pushDir * uOutlineThickness;',
        '  #include <skinning_vertex>',
        '  #include <project_vertex>',
        '}'
      ].join('\n'),
      fragmentShader: [
        'precision highp float;',
        'uniform vec3 uOutlineColor;',
        'void main() {',
        '  gl_FragColor = vec4(uOutlineColor, 1.0);',
        '}'
      ].join('\n'),
      side: THREE.BackSide,
      depthWrite: true,
      transparent: false
    });
    return mat;
  }

  function computeSmoothCreaseNormals(THREE, geo) {
    // Average vertex normals by welded position so hard-split UV/face seams do not gap during Inverted-Hull extrusion
    var cloned = geo.clone();
    var pos = cloned.attributes && cloned.attributes.position;
    var nrm = cloned.attributes && cloned.attributes.normal;
    if (!pos || !nrm) return cloned;

    var acc = Object.create(null);
    var i, key, vx, vy, vz;
    for (i = 0; i < pos.count; i++) {
      vx = Math.round(pos.getX(i) * 1000);
      vy = Math.round(pos.getY(i) * 1000);
      vz = Math.round(pos.getZ(i) * 1000);
      key = vx + '_' + vy + '_' + vz;
      var slot = acc[key];
      if (!slot) {
        slot = [0, 0, 0];
        acc[key] = slot;
      }
      slot[0] += nrm.getX(i);
      slot[1] += nrm.getY(i);
      slot[2] += nrm.getZ(i);
    }

    var smoothArr = new Float32Array(pos.count * 3);
    for (i = 0; i < pos.count; i++) {
      vx = Math.round(pos.getX(i) * 1000);
      vy = Math.round(pos.getY(i) * 1000);
      vz = Math.round(pos.getZ(i) * 1000);
      var s = acc[vx + '_' + vy + '_' + vz];
      var len = Math.hypot(s[0], s[1], s[2]) || 1;
      smoothArr[i * 3] = s[0] / len;
      smoothArr[i * 3 + 1] = s[1] / len;
      smoothArr[i * 3 + 2] = s[2] / len;
    }
    cloned.setAttribute('normal', new THREE.BufferAttribute(smoothArr, 3));
    return cloned;
  }

  function styleHeavyInkHierarchy(THREE, rootObj, opts) {
    if (!THREE || !rootObj) return { uniformsList: [], outlineMeshes: [] };
    var cfg = opts || {};
    var thickness = cfg.outlineThickness !== undefined ? cfg.outlineThickness : (cfg.isActor ? 0.021 : 0.014);
    var inkHex = cfg.inkHex !== undefined ? cfg.inkHex : 0x04060b;
    var addCreaseLines = cfg.creaseLines !== false && !cfg.isActor;
    var creaseAngle = cfg.creaseAngle || 24;

    var targetMeshes = [];
    rootObj.traverse(function (node) {
      if ((node.isMesh || node.isSkinnedMesh) && !node.userData._isInkHelper) {
        targetMeshes.push(node);
      }
    });

    var uniformsList = [];
    var outlineMeshes = [];
    var lineMat = addCreaseLines ? new THREE.LineBasicMaterial({ color: inkHex }) : null;

    for (var i = 0; i < targetMeshes.length; i++) {
      var mesh = targetMeshes[i];
      mesh.castShadow = cfg.castShadow !== false;
      mesh.receiveShadow = cfg.receiveShadow !== false;

      var mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      var clonedMats = [];
      for (var mi = 0; mi < mats.length; mi++) {
        var m = mats[mi] ? mats[mi].clone() : new THREE.MeshStandardMaterial({ color: 0x2c3646 });
        var u = applyMignolaMaterial(THREE, m, cfg);
        if (u) uniformsList.push(u);
        clonedMats.push(m);
      }
      mesh.material = Array.isArray(mesh.material) ? clonedMats : clonedMats[0];

      if (thickness > 0 && mesh.geometry) {
        var hullGeo = computeSmoothCreaseNormals(THREE, mesh.geometry);
        var hullMat = createInvertedHullMaterial(THREE, thickness, inkHex);
        var hullMesh;
        if (mesh.isSkinnedMesh && mesh.skeleton) {
          hullMesh = new THREE.SkinnedMesh(hullGeo, hullMat);
          hullMesh.userData._isInkHelper = true;
          hullMesh.frustumCulled = false;
          if (mesh.parent) {
            mesh.parent.add(hullMesh);
            hullMesh.position.copy(mesh.position);
            hullMesh.quaternion.copy(mesh.quaternion);
            hullMesh.scale.copy(mesh.scale);
          }
          hullMesh.bind(mesh.skeleton, mesh.bindMatrix);
        } else {
          hullMesh = new THREE.Mesh(hullGeo, hullMat);
          hullMesh.userData._isInkHelper = true;
          mesh.add(hullMesh);
        }
        outlineMeshes.push(hullMesh);
      }

      if (addCreaseLines && lineMat && mesh.geometry && !mesh.isSkinnedMesh) {
        try {
          var edgesGeo = new THREE.EdgesGeometry(mesh.geometry, creaseAngle);
          var lines = new THREE.LineSegments(edgesGeo, lineMat);
          lines.userData._isInkHelper = true;
          mesh.add(lines);
          outlineMeshes.push(lines);
        } catch (_) {}
      }
    }

    return {
      uniformsList: uniformsList,
      outlineMeshes: outlineMeshes
    };
  }

  /* --------------------------------------------------------------------------
   * 4. GLB Loader, Embedded file:// Bundle Support & Asset Cache
   * -------------------------------------------------------------------------- */
  function extractBasename(url) {
    if (!url || typeof url !== 'string') return '';
    return url.split('?')[0].split('#')[0].split('/').pop() || '';
  }

  function decodeBase64ToArrayBuffer(b64) {
    var binStr = '';
    if (typeof global.atob === 'function') {
      binStr = global.atob(b64);
    } else if (typeof Buffer !== 'undefined') {
      var nodeBuf = Buffer.from(b64, 'base64');
      return nodeBuf.buffer.slice(nodeBuf.byteOffset, nodeBuf.byteOffset + nodeBuf.byteLength);
    }
    var len = binStr.length;
    var bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) {
      bytes[i] = binStr.charCodeAt(i);
    }
    return bytes.buffer;
  }

  function isFileProtocolRuntime() {
    try {
      return Boolean(global.location && global.location.protocol === 'file:');
    } catch (_) {
      return false;
    }
  }

  function loadGlb(THREE, url) {
    if (!url) return Promise.reject(new Error('Missing GLB url'));
    if (glbAssetCache[url]) return Promise.resolve(glbAssetCache[url]);
    if (glbPromiseCache[url]) return glbPromiseCache[url];

    if (!THREE || typeof THREE.GLTFLoader !== 'function') {
      return Promise.reject(new Error('THREE.GLTFLoader is unavailable'));
    }

    var loader = new THREE.GLTFLoader();
    var baseName = extractBasename(url);
    var embeddedMap = INFINITY.EMBEDDED_GLB_B64 || null;
    var embeddedB64 = (embeddedMap && baseName && embeddedMap[baseName]) ? embeddedMap[baseName] : null;

    function parseEmbedded(resolve, reject) {
      try {
        var ab = decodeBase64ToArrayBuffer(embeddedB64);
        loader.parse(
          ab,
          '',
          function (gltf) {
            glbAssetCache[url] = gltf;
            resolve(gltf);
          },
          function (err) {
            delete glbPromiseCache[url];
            reject(err || new Error('Failed to parse embedded GLB: ' + baseName));
          }
        );
      } catch (ex) {
        delete glbPromiseCache[url];
        reject(ex);
      }
    }

    glbPromiseCache[url] = new Promise(function (resolve, reject) {
      // On file:// protocol, bypass XHR/fetch CORS restrictions completely via embedded bundle
      if (isFileProtocolRuntime() && embeddedB64) {
        parseEmbedded(resolve, reject);
        return;
      }
      var fetchUrl = (/^(data:|blob:)/i.test(url) || url.indexOf('?') !== -1) ? url : (url + '?v=10');
      loader.load(
        fetchUrl,
        function (gltf) {
          glbAssetCache[url] = gltf;
          resolve(gltf);
        },
        undefined,
        function (err) {
          if (embeddedB64) {
            parseEmbedded(resolve, reject);
            return;
          }
          delete glbPromiseCache[url];
          reject(err || new Error('Failed to load GLB: ' + url));
        }
      );
    });
    return glbPromiseCache[url];
  }

  function loadSceneLayout(kitId, url, fallbackObj) {
    var embeddedLayouts = INFINITY.EMBEDDED_SCENE_LAYOUTS || null;
    var embedded = (embeddedLayouts && kitId && embeddedLayouts[kitId]) ? embeddedLayouts[kitId] : null;
    if (isFileProtocolRuntime() || typeof global.fetch !== 'function' || !url) {
      if (embedded) return Promise.resolve(embedded);
      if (fallbackObj) return Promise.resolve(fallbackObj);
      return Promise.reject(new Error('Scene layout unavailable offline: ' + kitId));
    }
    return global.fetch(url)
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .catch(function (err) {
        if (embedded) return embedded;
        if (fallbackObj) return fallbackObj;
        throw err;
      });
  }

  function getCachedGlb(url) {
    return glbAssetCache[url] || null;
  }

  /* --------------------------------------------------------------------------
   * 5. 10-Action Rigged Actor Controller + Real-Time WeaponSocket Swapping
   * -------------------------------------------------------------------------- */
  function mapLegacyFrameToCanonicalAction(frame, weaponStyle, speed, isSlowSneak) {
    var f = String(frame || 'idle');
    if (CANONICAL_ACTIONS.indexOf(f) !== -1) return f;
    if (f === 'walk1' || f === 'walk2') {
      return isSlowSneak ? 'sneak_torch' : 'run';
    }
    if (f === 'dash' || f === 'smear') return 'dash';
    if (f === 'parry') return 'parry';
    if (f === 'hurt') return 'hurt_down';
    if (f === 'channel' || f === 'windup') return 'occult_cast';
    if (f === 'action' || f === 'cleave') {
      if (weaponStyle === 'cyber') return 'ranged_fire';
      if (weaponStyle === 'occult') return 'occult_cast';
      return 'slash_combo';
    }
    return 'idle';
  }

  function findBoneByPriority(root, names) {
    // Strictly evaluate candidate names in priority order (exact match across entire skeleton
    // BEFORE fallback candidates) so child `RightHandSocket` always wins over parent `Hand_R`!
    var bones = [];
    root.traverse(function (node) {
      if (node.isBone) bones.push(node);
    });
    var i, bi;
    for (i = 0; i < names.length; i++) {
      for (bi = 0; bi < bones.length; bi++) {
        if (bones[bi].name === names[i]) return bones[bi];
      }
    }
    for (i = 0; i < names.length; i++) {
      for (bi = 0; bi < bones.length; bi++) {
        if (String(bones[bi].name || '').indexOf(names[i]) !== -1) return bones[bi];
      }
    }
    return null;
  }

  function createRiggedActorController(THREE, actorGltf, weaponsGltf, opts) {
    var cfg = opts || {};
    var canCloneSkinned = THREE.SkeletonUtils && typeof THREE.SkeletonUtils.clone === 'function';
    var modelRoot = canCloneSkinned ? THREE.SkeletonUtils.clone(actorGltf.scene) : actorGltf.scene.clone(true);

    modelRoot.traverse(function (n) {
      if (n.isSkinnedMesh) n.frustumCulled = false;
    });

    var inkStyled = styleHeavyInkHierarchy(THREE, modelRoot, {
      isActor: true,
      outlineThickness: cfg.isBoss ? 0.026 : 0.019,
      vitalHex: cfg.vitalHex || (cfg.isBoss ? 0xff2840 : 0x68c8de)
    });

    var container = new THREE.Group();
    container.name = 'HeavyInkRig_' + (cfg.id || 'actor');
    container.add(modelRoot);

    var mixer = new THREE.AnimationMixer(modelRoot);
    var actionsByName = Object.create(null);
    var clips = (actorGltf && actorGltf.animations) || [];
    for (var i = 0; i < clips.length; i++) {
      var clip = clips[i];
      var act = mixer.clipAction(clip);
      var nm = clip.name;
      if (nm === 'dash' || nm === 'slash_combo' || nm === 'ranged_fire' || nm === 'occult_cast' || nm === 'parry' || nm === 'hurt_down') {
        act.setLoop(THREE.LoopOnce, 1);
        act.clampWhenFinished = true;
      } else {
        act.setLoop(THREE.LoopRepeat, Infinity);
      }
      actionsByName[nm] = act;
    }

    var rightHandSocket = findBoneByPriority(modelRoot, ['RightHandSocket', 'Hand_R', 'hand_r']);
    var leftHandSocket = findBoneByPriority(modelRoot, ['LeftHandSocket', 'Hand_L', 'hand_l']);

    var state = {
      id: cfg.id || 'player',
      isBoss: Boolean(cfg.isBoss),
      container: container,
      modelRoot: modelRoot,
      mixer: mixer,
      actions: actionsByName,
      currentActionName: null,
      currentWeaponStyle: null,
      attachedWeaponObj: null,
      rightHandSocket: rightHandSocket,
      leftHandSocket: leftHandSocket,
      uniformsList: inkStyled.uniformsList,
      outlineMeshes: inkStyled.outlineMeshes,
      stepped12Fps: cfg.stepped12Fps !== false,
      stepFps: cfg.stepFps || 12,
      stepAccum: 0,
      facingYaw: cfg.initialYaw || 0,
      targetYaw: cfg.initialYaw || 0
    };

    function playAction(actionName, forceRestart) {
      var target = actionsByName[actionName] ? actionName : (actionsByName.idle ? 'idle' : Object.keys(actionsByName)[0]);
      if (!target || !actionsByName[target]) return;
      if (state.currentActionName === target && !forceRestart) {
        var curAct = actionsByName[target];
        if (!curAct.isRunning() && curAct.loop === THREE.LoopOnce) {
          curAct.reset().play();
          mixer.update(0.0001);
        }
        return;
      }
      var nextAct = actionsByName[target];
      var prevAct = state.currentActionName ? actionsByName[state.currentActionName] : null;
      nextAct.reset();
      nextAct.enabled = true;
      nextAct.setEffectiveTimeScale(1.0);
      nextAct.setEffectiveWeight(1.0);
      if (prevAct && prevAct !== nextAct) {
        prevAct.crossFadeTo(nextAct, state.stepped12Fps ? 0.06 : 0.14, false);
      }
      nextAct.play();
      state.currentActionName = target;
      // Snap immediately to initial pose so stepped 12fps has zero lag on attack/parry frame 0
      mixer.update(0.0001);
    }

    function equipWeapon(weaponStyle) {
      if (state.isBoss || !weaponsGltf || !weaponsGltf.scene || !rightHandSocket) return false;
      var style = WEAPON_NODE_BY_STYLE[weaponStyle] ? weaponStyle : 'sword';
      if (state.currentWeaponStyle === style && state.attachedWeaponObj) return true;

      if (state.attachedWeaponObj && state.attachedWeaponObj.parent) {
        state.attachedWeaponObj.parent.remove(state.attachedWeaponObj);
      }
      state.attachedWeaponObj = null;

      var nodeName = WEAPON_NODE_BY_STYLE[style];
      var template = weaponsGltf.scene.getObjectByName(nodeName);
      if (!template) return false;

      var wClone = template.clone(true);
      wClone.position.set(0, 0, 0);
      wClone.rotation.set(0, 0, 0);
      wClone.scale.set(1, 1, 1);

      var wStyled = styleHeavyInkHierarchy(THREE, wClone, {
        isActor: true,
        outlineThickness: 0.013,
        creaseLines: true,
        creaseAngle: 28
      });
      for (var uIdx = 0; uIdx < wStyled.uniformsList.length; uIdx++) {
        state.uniformsList.push(wStyled.uniformsList[uIdx]);
      }
      var targetSocket = (style === 'occult' && leftHandSocket) ? leftHandSocket : rightHandSocket;
      targetSocket.add(wClone);
      state.attachedWeaponObj = wClone;
      state.currentWeaponStyle = style;
      return true;
    }

    function update(dt, syncOpts) {
      var safeDt = clamp(Number(dt) || 0.016, 0, 0.1);
      var s = syncOpts || {};

      if (typeof s.aimYaw === 'number') {
        state.targetYaw = s.aimYaw;
      } else if (typeof s.vx === 'number' && typeof s.vz === 'number') {
        var spdSq = s.vx * s.vx + s.vz * s.vz;
        if (spdSq > 0.08) {
          state.targetYaw = Math.atan2(s.vx, s.vz);
        }
      } else if (typeof s.facingYaw === 'number') {
        state.targetYaw = s.facingYaw;
      }

      state.facingYaw = lerpAngle(state.facingYaw, state.targetYaw, 1.0 - Math.exp(-16.0 * safeDt));
      modelRoot.rotation.y = state.facingYaw;

      if (s.weaponStyle && !state.isBoss) {
        equipWeapon(s.weaponStyle);
      }

      if (s.action) {
        var mapped = mapLegacyFrameToCanonicalAction(s.action, state.currentWeaponStyle || s.weaponStyle, s.speed || 0, Boolean(s.isSlowSneak));
        playAction(mapped, Boolean(s.forceRestart));
      }

      if (state.stepped12Fps) {
        var stepInterval = 1.0 / Math.max(4, state.stepFps || 12);
        state.stepAccum += safeDt;
        if (state.stepAccum >= stepInterval) {
          var ticks = Math.floor(state.stepAccum / stepInterval);
          state.stepAccum -= ticks * stepInterval;
          mixer.update(ticks * stepInterval);
        }
      } else {
        mixer.update(safeDt);
      }

      var hitF = clamp(Number(s.hitFlash) || 0, 0, 1);
      var whiteF = clamp(Number(s.whiteFlash) || 0, 0, 1);
      var hpR = s.hpRatio !== undefined ? clamp(Number(s.hpRatio), 0, 1) : 1.0;
      var sanR = s.sanRatio !== undefined ? clamp(Number(s.sanRatio), 0, 1) : 1.0;
      var tNow = Number(s.elapsed) || 0;

      for (var i = 0; i < state.uniformsList.length; i++) {
        var u = state.uniformsList[i];
        u.uHitFlash.value = hitF;
        u.uWhiteFlash.value = whiteF;
        u.uHpRatio.value = hpR;
        u.uSanRatio.value = sanR;
        u.uStatusTime.value = tNow;
      }
    }

    function setSteppedMode(enabled, fps) {
      state.stepped12Fps = Boolean(enabled);
      if (fps) state.stepFps = fps;
      state.stepAccum = 0;
    }

    playAction('idle', true);
    if (!state.isBoss && weaponsGltf) {
      equipWeapon(cfg.weaponStyle || 'sword');
    }

    state.playAction = playAction;
    state.equipWeapon = equipWeapon;
    state.update = update;
    state.setSteppedMode = setSteppedMode;
    return state;
  }

  /* --------------------------------------------------------------------------
   * 6. Modular 3D Scene Kit Assembler (Z-01B & Reusable Exam Rooms)
   * -------------------------------------------------------------------------- */
  function moduleLocalBounds(THREE, root) {
    var bounds = new THREE.Box3();
    var meshBounds = new THREE.Box3();
    function visit(node, localToRoot) {
      if (node.userData._isInkHelper) return;
      if (node.isMesh && node.geometry) {
        if (!node.geometry.boundingBox) node.geometry.computeBoundingBox();
        bounds.union(meshBounds.copy(node.geometry.boundingBox).applyMatrix4(localToRoot));
      }
      node.children.forEach(function (child) {
        if (child.matrixAutoUpdate) child.updateMatrix();
        visit(child, new THREE.Matrix4().multiplyMatrices(localToRoot, child.matrix));
      });
    }
    visit(root, new THREE.Matrix4());
    return bounds;
  }

  function buildStyledTrainCars(THREE, kitGltf, carCount, carSpacing) {
    if (!THREE || !kitGltf || !kitGltf.scene || !Number.isInteger(carCount) || carCount < 1) return null;
    var cars = new THREE.Group();
    cars.name = 'GhostTrainCars';
    var prototypes = ['mod_ghost_train_head', 'mod_ghost_train_car'].slice(0, carCount).map(function (name) {
      var template = kitGltf.scene.getObjectByName(name);
      if (!template) return null;
      var proto = template.clone(true);
      styleHeavyInkHierarchy(THREE, proto, {
        isActor: false, outlineThickness: 0.014, creaseLines: true, creaseAngle: 24,
        castShadow: false, receiveShadow: true
      });
      return proto;
    });
    if (prototypes.some(function (proto) { return !proto; })) return null;
    for (var i = 0; i < carCount; i++) {
      var car = prototypes[i === 0 ? 0 : 1].clone(true);
      car.position.set(0, 0, i === 0 ? 0 : -i * carSpacing);
      cars.add(car);
    }
    return cars;
  }

  function mountModularSceneKit(THREE, parentGroup, kitGltf, layoutData, opts) {
    if (!THREE || !parentGroup || !kitGltf || !kitGltf.scene || !layoutData) return null;
    var cfg = opts || {};
    var placements = Array.isArray(layoutData.placements) ? layoutData.placements : [];
    var kitRoot = new THREE.Group();
    kitRoot.name = layoutData.sliceId || 'ModularSceneSlice';

    var templateCache = Object.create(null);
    var localBoundsCache = Object.create(null);
    var styledPrototypes = new Map();
    function getModuleTemplate(moduleId) {
      if (templateCache[moduleId] !== undefined) return templateCache[moduleId];
      var obj = kitGltf.scene.getObjectByName(moduleId) || null;
      templateCache[moduleId] = obj;
      return obj;
    }

    var spawnedCount = 0;
    var byModule = Object.create(null);
    var collisionBounds = [];
    var solidCount = 0;
    var solidResolved = 0;

    function moduleCollisionBoxes(moduleId, tpl) {
      if (localBoundsCache[moduleId]) return localBoundsCache[moduleId];
      var full = moduleLocalBounds(THREE, tpl);
      if (full.isEmpty()) {
        localBoundsCache[moduleId] = [];
        return localBoundsCache[moduleId];
      }
      if (moduleId === 'mod_transit_arch') {
        localBoundsCache[moduleId] = [
          new THREE.Box3(
            new THREE.Vector3(full.min.x, full.min.y, full.min.z),
            new THREE.Vector3(full.min.x + 0.32, full.max.y, full.max.z)
          ),
          new THREE.Box3(
            new THREE.Vector3(full.max.x - 0.32, full.min.y, full.min.z),
            new THREE.Vector3(full.max.x, full.max.y, full.max.z)
          )
        ];
        return localBoundsCache[moduleId];
      }
      localBoundsCache[moduleId] = [full];
      return localBoundsCache[moduleId];
    }

    for (var i = 0; i < placements.length; i++) {
      var item = placements[i];
      var solid = ['cover', 'pillar', 'partition', 'landmark'].indexOf(item.collision) !== -1;
      if (solid) solidCount++;
      var tpl = getModuleTemplate(item.module);
      if (!tpl) continue;

      var style = {
        isActor: false,
        outlineThickness: item.outlineThickness !== undefined
          ? item.outlineThickness : (cfg.outlineThickness !== undefined ? cfg.outlineThickness : 0.013),
        creaseLines: item.creaseLines !== undefined ? item.creaseLines !== false : cfg.creaseLines !== false,
        creaseAngle: item.creaseAngle || cfg.creaseAngle || 24,
        castShadow: item.castShadow !== undefined ? item.castShadow !== false : cfg.castShadow !== false,
        receiveShadow: true
      };
      var styleKey = JSON.stringify([item.module, style.outlineThickness, style.creaseLines, style.creaseAngle, style.castShadow]);
      var proto = styledPrototypes.get(styleKey);
      if (!proto) {
        proto = tpl.clone(true);
        styleHeavyInkHierarchy(THREE, proto, style);
        styledPrototypes.set(styleKey, proto);
      }
      var inst = proto.clone(true);
      inst.position.set(Number(item.x) || 0, Number(item.y) || 0, Number(item.z) || 0);
      inst.rotation.set(0, Number(item.rotY) || 0, 0);
      var sc = item.scale !== undefined ? Number(item.scale) : 1.0;
      inst.scale.set(
        item.sx !== undefined ? Number(item.sx) : sc,
        item.sy !== undefined ? Number(item.sy) : sc,
        item.sz !== undefined ? Number(item.sz) : sc
      );

      kitRoot.add(inst);
      if (solid) {
        var localBoxes = moduleCollisionBoxes(item.module, tpl);
        if (localBoxes.length > 0) {
          inst.updateMatrix();
          var isOpaque = item.collision === 'pillar' || (item.collision === 'landmark' && item.module !== 'mod_transit_arch');
          for (var bi = 0; bi < localBoxes.length; bi++) {
            var box = localBoxes[bi].clone().applyMatrix4(inst.matrix);
            collisionBounds.push({
              minX: box.min.x, minZ: box.min.z, maxX: box.max.x, maxZ: box.max.z,
              opaque: isOpaque
            });
          }
          solidResolved++;
        }
      }

      inst.userData.moduleId = item.module;
      inst.userData.collision = item.collision || 'none';
      spawnedCount++;
      byModule[item.module] = (byModule[item.module] || 0) + 1;
    }

    parentGroup.add(kitRoot);
    return {
      group: kitRoot,
      spawnedCount: spawnedCount,
      byModule: byModule,
      collisionBounds: collisionBounds,
      collisionReady: solidResolved === solidCount,
      bounds: layoutData.bounds || null
    };
  }

  INFINITY.HeavyInk3D = {
    CANONICAL_ACTIONS: CANONICAL_ACTIONS,
    WEAPON_STYLES: WEAPON_STYLES,
    WEAPON_NODE_BY_STYLE: WEAPON_NODE_BY_STYLE,
    CAMERA_GEAR_SPEC: CAMERA_GEAR_SPEC,
    computeCameraGearState: computeCameraGearState,
    applyMignolaMaterial: applyMignolaMaterial,
    createInvertedHullMaterial: createInvertedHullMaterial,
    styleHeavyInkHierarchy: styleHeavyInkHierarchy,
    loadGlb: loadGlb,
    loadSceneLayout: loadSceneLayout,
    findBoneByPriority: findBoneByPriority,
    getCachedGlb: getCachedGlb,
    mapLegacyFrameToCanonicalAction: mapLegacyFrameToCanonicalAction,
    createRiggedActorController: createRiggedActorController,
    mountModularSceneKit: mountModularSceneKit,
    buildStyledTrainCars: buildStyledTrainCars
  };
})(typeof window !== 'undefined' ? window : globalThis);
