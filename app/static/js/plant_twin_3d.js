/**
 * SLUDGEWISE AI – Architecturally Accurate 10-Stage Industrial ETP & Sludge Plant
 * Three.js r160 Real-Time Digital Twin & Predictive Time-Machine Engine
 *
 * Authentic Civil, Mechanical & Piping Engineering Layout (x = -36m to +36m):
 *  - Stage 1: Raw Effluent Channel, 60° Mechanical Bar Screen + Confined-Space Wet Sump
 *  - Stage 2: Air-Agitated Equalization Basin + Roots Blowers + Safety Railings
 *  - Stage 3: Elevated High-RPM Flash Mixer + Slow-Paddle Flocculator + Gravity Launder
 *  - Stage 4: Primary Radial Clarifier (Peripheral Weir, Feedwell, Submerged V-Plow, OCEMS)
 *  - Stage 5: Gravity Sludge Thickener + Duty/Standby Progressive Cavity Screw Pumps
 *  - Stage 6: 3-Chamber Auto-Polymer Make-Down Skid + IBC Spill Pallet + Hydrated Lime Silo
 *  - Stage 7: 2-Story Structural Steel Dewatering Mezzanine (14-Plate Recessed Chamber
 *             Filter Press / Decanter Centrifuge, Overhead Bridge Crane, Gravity Hoppers,
 *             Ground Filtrate Receiver Tank & Inclined Troughed Belt Conveyor)
 *  - Stage 8: 205°C Subcritical Hydrothermal Carbonization (HTC) Valorisation Reactor
 *  - Stage 9: Verified CPCB Hazardous Sludge Storage Sheds (Gable Steel Trusses vs Open Beds)
 *  - Stage 10: CCR/MCC Control Building, Electronic Weighbridge, Articulated Worker & 6-Wheel Truck
 *  - Overhead IS-2379 Color-Coded Pipe Rack + Soft Radial-Sprite Gas, Bubble & Flow Physics
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

function createSoftCircleTexture(innerRgba = 'rgba(255,255,255,1)', outerRgba = 'rgba(255,255,255,0)') {
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext('2d');
    const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
    g.addColorStop(0.0, innerRgba);
    g.addColorStop(0.45, innerRgba.replace(',1)', ',0.55)'));
    g.addColorStop(1.0, outerRgba);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 64, 64);
    const tex = new THREE.CanvasTexture(c);
    tex.needsUpdate = true;
    return tex;
}

function createConcreteTexture() {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#64748b';
    ctx.fillRect(0, 0, 128, 128);
    for (let i = 0; i < 900; i++) {
        const v = 88 + Math.floor(Math.random() * 32);
        ctx.fillStyle = `rgb(${v},${v + 4},${v + 10})`;
        ctx.fillRect(Math.random() * 128, Math.random() * 128, 2, 2);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 3);
    return tex;
}

function createCorrugatedSteelTexture() {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    for (let x = 0; x < 128; x += 8) {
        ctx.fillStyle = '#334155';
        ctx.fillRect(x, 0, 4, 128);
        ctx.fillStyle = '#475569';
        ctx.fillRect(x + 4, 0, 4, 128);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(6, 4);
    return tex;
}

function createHazardStripeTexture() {
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#eab308';
    ctx.fillRect(0, 0, 64, 64);
    ctx.fillStyle = '#0f172a';
    for (let i = -64; i < 128; i += 24) {
        ctx.beginPath();
        ctx.moveTo(i, 0);
        ctx.lineTo(i + 12, 0);
        ctx.lineTo(i - 20, 64);
        ctx.lineTo(i - 32, 64);
        ctx.closePath();
        ctx.fill();
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(16, 1);
    return tex;
}

export class SludgeWisePlantTwin3D {
    constructor(containerEl, pinLayerEl, initialData, onSelectNode, hoverCardEl = null) {
        this.container = containerEl;
        this.pinLayer = pinLayerEl;
        this.data = initialData;
        this.onSelectNode = onSelectNode || (() => {});
        this.hoverCardEl = hoverCardEl || document.getElementById('twinHoverCard');

        this.currentFrameIdx = 0;
        this.isPlaying = false;
        this.playTimer = 0;
        this.showLabels = true;
        this.xrayMode = false;
        this.showPipes = true;
        this.hoverInfoEnabled = true;

        this.clickableMeshes = [];
        this.pinItems = [];
        this.bayGroups = [];
        this.xrayMaterials = [];
        this.yardLightBulbs = [];
        this.pipeGroup = null;
        this.clock = new THREE.Clock();

        this.activeFlowMult = 1.0;
        this.activeOverloaded = false;
        this.activeMixerFailed = false;
        this.activeClarifierFailed = false;
        this.activeThickenerFailed = false;
        this.activePressFailed = false;
        this.activePolymerFailed = false;

        try {
            this._initThree();
            this._buildSiteCivilGround();
            this.rebuildFromData(initialData);
            this._bindEvents();
            this._animate();
        } catch (err) {
            console.warn('WebGL fallback:', err);
            this._render2DFallback();
        }
    }

    _initThree() {
        const w = this.container.clientWidth || 960;
        const h = this.container.clientHeight || 540;

        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0x0b1322);
        this.scene.fog = new THREE.FogExp2(0x0b1322, 0.0052);

        this.camera = new THREE.PerspectiveCamera(42, w / h, 0.5, 420);
        this.camera.position.set(2, 31, 56);

        this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
        this.renderer.setSize(w, h);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        this.renderer.shadowMap.enabled = true;
        this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
        this.renderer.toneMappingExposure = 1.15;

        this.container.innerHTML = '';
        this.container.appendChild(this.renderer.domElement);

        this.controls = new OrbitControls(this.camera, this.renderer.domElement);
        this.controls.enableDamping = true;
        this.controls.dampingFactor = 0.06;
        this.controls.target.set(0, 3.2, -1);
        this.controls.maxPolarAngle = Math.PI / 2 - 0.025;
        this.controls.minDistance = 10;
        this.controls.maxDistance = 125;

        // Crisp Architectural Daylight + Control Room Rim Lighting
        this.hemiLight = new THREE.HemisphereLight(0xe2e8f0, 0x0f172a, 0.95);
        this.scene.add(this.hemiLight);

        this.sunLight = new THREE.DirectionalLight(0xfffbeb, 2.35);
        this.sunLight.position.set(34, 52, 30);
        this.sunLight.castShadow = true;
        this.sunLight.shadow.mapSize.set(2048, 2048);
        this.sunLight.shadow.camera.left = -52;
        this.sunLight.shadow.camera.right = 52;
        this.sunLight.shadow.camera.top = 38;
        this.sunLight.shadow.camera.bottom = -38;
        this.sunLight.shadow.bias = -0.0004;
        this.scene.add(this.sunLight);

        this.fillLight = new THREE.DirectionalLight(0x93c5fd, 0.65);
        this.fillLight.position.set(-35, 22, -25);
        this.scene.add(this.fillLight);

        this.softSprite = createSoftCircleTexture();
        this.concreteTex = createConcreteTexture();
        this.corrugatedTex = createCorrugatedSteelTexture();
        this.hazardTex = createHazardStripeTexture();

        this.currentFloodLevel = 0.0;
        this.targetFloodLevel = 0.0;
        this.activePowerOutage = false;
        this.activePipeBurst = false;
        this.activeThermalFire = false;

        this.plantRoot = new THREE.Group();
        this.scene.add(this.plantRoot);
    }

    _buildSiteCivilGround() {
        // Engineered Plant Yard Base
        const ground = new THREE.Mesh(
            new THREE.PlaneGeometry(160, 110),
            new THREE.MeshStandardMaterial({ color: 0x111927, roughness: 0.92, metalness: 0.08 })
        );
        ground.rotation.x = -Math.PI / 2;
        ground.receiveShadow = true;
        this.scene.add(ground);

        // Dynamic Rising 3D Floodwater Surface (animated ripples & height from flood_level_m)
        const floodGeo = new THREE.PlaneGeometry(156, 106, 40, 28);
        this.floodBasePos = Float32Array.from(floodGeo.attributes.position.array);
        this.floodMat = new THREE.MeshStandardMaterial({
            color: 0x0e7490,
            emissive: 0x082f49,
            emissiveIntensity: 0.3,
            roughness: 0.14,
            metalness: 0.35,
            transparent: true,
            opacity: 0.0
        });
        this.floodWater = new THREE.Mesh(floodGeo, this.floodMat);
        this.floodWater.rotation.x = -Math.PI / 2;
        this.floodWater.position.set(0, -0.35, 0);
        this.floodWater.visible = false;
        this.scene.add(this.floodWater);

        // Concrete Process Apron Slab
        const slab = new THREE.Mesh(
            new THREE.BoxGeometry(84, 0.16, 32),
            new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.86, metalness: 0.1 })
        );
        slab.position.set(0, 0.08, -3.5);
        slab.receiveShadow = true;
        this.scene.add(slab);

        const grid = new THREE.GridHelper(120, 60, 0x1e3a5f, 0x172234);
        grid.position.y = 0.02;
        this.scene.add(grid);

        // Logistics & Weighbridge Asphalt Roadway (z = +14.8)
        const road = new THREE.Mesh(
            new THREE.BoxGeometry(96, 0.12, 7.2),
            new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.94 })
        );
        road.position.set(0, 0.06, 14.8);
        road.receiveShadow = true;
        this.scene.add(road);

        // Road center dashed markings + yellow safety walkway
        for (let rx = -42; rx <= 42; rx += 6) {
            const dash = new THREE.Mesh(
                new THREE.PlaneGeometry(2.6, 0.18),
                new THREE.MeshBasicMaterial({ color: 0x64748b })
            );
            dash.rotation.x = -Math.PI / 2;
            dash.position.set(rx, 0.13, 14.8);
            this.scene.add(dash);
        }

        const walk = new THREE.Mesh(
            new THREE.PlaneGeometry(76, 1.1),
            new THREE.MeshStandardMaterial({ color: 0x065f46, roughness: 0.75 })
        );
        walk.rotation.x = -Math.PI / 2;
        walk.position.set(-1, 0.17, 9.6);
        this.scene.add(walk);

        // Industrial Hazard Safety Curb & 6 Perimeter Floodlight Masts
        const hazCurb = new THREE.Mesh(
            new THREE.BoxGeometry(76, 0.14, 0.35),
            new THREE.MeshStandardMaterial({ map: this.hazardTex, roughness: 0.65 })
        );
        hazCurb.position.set(-1, 0.12, 10.9);
        this.scene.add(hazCurb);

        const poleMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.7, roughness: 0.35 });
        [[-38, -14], [-10, -14], [24, -14], [-38, 19], [0, 19], [34, 19]].forEach(([lx, lz]) => {
            const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.16, 10.5, 10), poleMat);
            pole.position.set(lx, 5.25, lz);
            const arm = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.14, 0.25), poleMat);
            arm.position.set(lx, 10.45, lz > 0 ? lz - 0.45 : lz + 0.45);
            const bulbMat = new THREE.MeshBasicMaterial({ color: 0xe0f2fe });
            const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.16, 0.38), bulbMat);
            bulb.position.set(lx, 10.34, lz > 0 ? lz - 0.75 : lz + 0.75);
            this.scene.add(pole, arm, bulb);
            this.yardLightBulbs.push(bulbMat);
        });

        // Ground Hover Highlight Ring
        this.hoverRingMat = new THREE.MeshBasicMaterial({
            color: 0x34d399,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: 0.85
        });
        this.hoverRing = new THREE.Mesh(new THREE.RingGeometry(2.6, 3.15, 36), this.hoverRingMat);
        this.hoverRing.rotation.x = -Math.PI / 2;
        this.hoverRing.position.y = 0.22;
        this.hoverRing.visible = false;
        this.scene.add(this.hoverRing);
    }

    _addSafetyLadder(parent, x, y0, y1, z, railMat) {
        const h = Math.max(0.5, y1 - y0);
        [-0.18, 0.18].forEach(ox => {
            const st = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, h, 6), railMat);
            st.position.set(x + ox, y0 + h / 2, z);
            parent.add(st);
        });
        for (let ry = y0 + 0.35; ry < y1; ry += 0.42) {
            const rung = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.36, 6), railMat);
            rung.rotation.z = Math.PI / 2;
            rung.position.set(x, ry, z);
            parent.add(rung);
        }
    }

    _addRailingRect(parent, w, d, y, railMat) {
        const postGeo = new THREE.CylinderGeometry(0.04, 0.04, 1.0, 6);
        const corners = [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]];
        corners.forEach(([cx, cz]) => {
            const p = new THREE.Mesh(postGeo, railMat);
            p.position.set(cx, y + 0.5, cz);
            parent.add(p);
        });
        const topX1 = new THREE.Mesh(new THREE.BoxGeometry(w, 0.05, 0.05), railMat);
        topX1.position.set(0, y + 0.98, -d / 2);
        const topX2 = topX1.clone();
        topX2.position.z = d / 2;
        const topZ1 = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, d), railMat);
        topZ1.position.set(-w / 2, y + 0.98, 0);
        const topZ2 = topZ1.clone();
        topZ2.position.x = w / 2;
        parent.add(topX1, topX2, topZ1, topZ2);
    }

    _addPipeRun(group, points, radius, mat) {
        const curve = new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p)), false, 'catmullrom', 0.08);
        const geo = new THREE.TubeGeometry(curve, Math.max(18, points.length * 8), radius, 10, false);
        const mesh = new THREE.Mesh(geo, mat);
        mesh.castShadow = true;
        group.add(mesh);
        return curve;
    }

    _registerNodeHitbox(parent, geo, posY, nodeData, pinAnchorWorld, hoverRadius = 3.2) {
        const hit = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ visible: false }));
        hit.position.y = posY;
        const wx = parent.position.x;
        const wz = parent.position.z;
        hit.userData = { nodeData, centerWorld: [wx, wz], hoverRadius };
        parent.add(hit);
        this.clickableMeshes.push(hit);

        if (this.pinLayer && nodeData && pinAnchorWorld) {
            const el = document.createElement('div');
            el.className = `twin-pin ${nodeData.status === 'CRITICAL' ? 'pin-crit' : (nodeData.status === 'WARNING' ? 'pin-warn' : '')}`;
            el.textContent = nodeData.tag || nodeData.title.slice(0, 14);
            el.addEventListener('click', (e) => {
                e.stopPropagation();
                this.onSelectNode(nodeData);
                this.pinItems.forEach(p => p.el.classList.remove('active-pin'));
                el.classList.add('active-pin');
            });
            this.pinLayer.appendChild(el);
            this.pinItems.push({ el, worldPos: new THREE.Vector3(...pinAnchorWorld), nodeData });
        }
    }

    rebuildFromData(data) {
        this.data = data;
        this.clickableMeshes = [];
        this.bayGroups = [];
        this.xrayMaterials = [];
        this.pinItems = [];
        if (this.pinLayer) this.pinLayer.innerHTML = '';

        while (this.plantRoot.children.length > 0) {
            this.plantRoot.remove(this.plantRoot.children[0]);
        }

        // Shared Industrial PBR Materials
        const concreteWallMat = new THREE.MeshStandardMaterial({
            map: this.concreteTex,
            color: 0x94a3b8,
            roughness: 0.85,
            metalness: 0.08,
            transparent: true,
            opacity: this.xrayMode ? 0.28 : 1.0
        });
        this.xrayMaterials.push(concreteWallMat);

        const solidConcreteMat = new THREE.MeshStandardMaterial({ map: this.concreteTex, color: 0x64748b, roughness: 0.88 });
        const steelMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.78, roughness: 0.28 });
        const darkSteelMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.72, roughness: 0.34 });
        const railYellowMat = new THREE.MeshStandardMaterial({ color: 0xeab308, metalness: 0.35, roughness: 0.4 });
        const pumpGreenMat = new THREE.MeshStandardMaterial({ color: 0x059669, metalness: 0.55, roughness: 0.32 });
        const pressBlueMat = new THREE.MeshStandardMaterial({ color: 0x0284c7, metalness: 0.52, roughness: 0.32 });
        const craneOrangeMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.45, roughness: 0.35 });

        const eqNodes = {};
        (data.equipment_nodes || []).forEach(n => { eqNodes[n.node_id] = n; });

        // ==================== STAGE 1: INLET CHANNEL, BAR SCREEN & CONFINED SUMP (x = -35, z = -3.5) ====================
        const inletG = new THREE.Group();
        inletG.position.set(-35, 0, -3.5);

        const chanL = new THREE.Mesh(new THREE.BoxGeometry(5.6, 2.2, 0.32), concreteWallMat);
        chanL.position.set(0, 1.1, -1.45);
        const chanR = chanL.clone();
        chanR.position.z = 1.45;
        const chanWater = new THREE.Mesh(
            new THREE.BoxGeometry(5.4, 1.5, 2.55),
            new THREE.MeshStandardMaterial({ color: data.facility?.influent_hex || '#1e3a5f', roughness: 0.2, transparent: true, opacity: 0.86 })
        );
        chanWater.position.set(0, 0.85, 0);
        inletG.add(chanL, chanR, chanWater);

        // 60-degree Inclined SS-304 Mechanical Bar Screen
        const screenFrame = new THREE.Group();
        screenFrame.position.set(0.6, 1.4, 0);
        screenFrame.rotation.z = -0.48;
        for (let bz = -1.1; bz <= 1.1; bz += 0.22) {
            const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 2.9, 6), steelMat);
            bar.position.set(0, 0, bz);
            screenFrame.add(bar);
        }
        this.barRake = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.14, 2.35), railYellowMat);
        screenFrame.add(this.barRake);
        inletG.add(screenFrame);

        // Confined-Space Wet Sump Pit + Yellow Ladder + Portable Forced Blower
        const sumpRim = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.65, 3.2), solidConcreteMat);
        sumpRim.position.set(0.2, 0.32, 3.8);
        const sumpVoid = new THREE.Mesh(new THREE.BoxGeometry(2.5, 0.68, 2.5), new THREE.MeshStandardMaterial({ color: 0x0f172a }));
        sumpVoid.position.set(0.2, 0.34, 3.8);
        this._addRailingRect(inletG, 3.0, 3.0, 0.65, railYellowMat);
        inletG.children[inletG.children.length - 1].position.z += 3.8; // adjust last? simpler: build sump sub-group
        inletG.remove(sumpRim, sumpVoid);

        const sumpSub = new THREE.Group();
        sumpSub.position.set(0.2, 0, 3.8);
        sumpRim.position.set(0, 0.32, 0);
        sumpVoid.position.set(0, 0.35, 0);
        sumpSub.add(sumpRim, sumpVoid);
        this._addRailingRect(sumpSub, 2.9, 2.9, 0.64, railYellowMat);
        // Portable yellow forced-air ventilation blower + duct
        const blower = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.65, 16), railYellowMat);
        blower.rotation.z = Math.PI / 2;
        blower.position.set(-2.1, 0.45, 0);
        sumpSub.add(blower);
        inletG.add(sumpSub);

        this._registerNodeHitbox(inletG, new THREE.BoxGeometry(6.0, 3.8, 7.2), 1.9, eqNodes.inlet_sump, [-35, 4.3, -2.0]);
        this.plantRoot.add(inletG);

        // ==================== STAGE 2: AIR-AGITATED EQUALIZATION BASIN (x = -26.2, z = -3.5) ====================
        const eqG = new THREE.Group();
        eqG.position.set(-26.2, 0, -3.5);
        const eqW = 7.4, eqD = 6.2, eqH = 3.2;
        const eqWalls = [
            [eqW, eqH, 0.35, 0, eqH / 2, -eqD / 2],
            [eqW, eqH, 0.35, 0, eqH / 2, eqD / 2],
            [0.35, eqH, eqD, -eqW / 2, eqH / 2, 0],
            [0.35, eqH, eqD, eqW / 2, eqH / 2, 0]
        ];
        eqWalls.forEach(([w, h, d, x, y, z]) => {
            const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), concreteWallMat);
            m.position.set(x, y, z);
            m.castShadow = true;
            eqG.add(m);
        });
        this.eqLiquid = new THREE.Mesh(
            new THREE.BoxGeometry(eqW - 0.5, 2.65, eqD - 0.5),
            new THREE.MeshStandardMaterial({ color: data.facility?.influent_hex || '#1e3a5f', roughness: 0.16, metalness: 0.18, transparent: true, opacity: 0.84 })
        );
        this.eqLiquid.position.y = 1.35;
        eqG.add(this.eqLiquid);
        this._addSafetyLadder(eqG, -eqW / 2 - 0.2, 0.2, eqH + 0.4, 0, railYellowMat);

        // Submerged Coarse Diffuser Grid (visible in X-Ray!) + Top Catwalk & Railings
        for (let dx = -2.4; dx <= 2.4; dx += 1.6) {
            const diffPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 5.0, 8), steelMat);
            diffPipe.rotation.x = Math.PI / 2;
            diffPipe.position.set(dx, 0.35, 0);
            eqG.add(diffPipe);
        }
        const eqWalk = new THREE.Mesh(new THREE.BoxGeometry(eqW + 0.2, 0.12, 0.9), darkSteelMat);
        eqWalk.position.set(0, eqH + 0.06, 0);
        eqG.add(eqWalk);
        this._addRailingRect(eqG, eqW - 0.2, eqD - 0.2, eqH, railYellowMat);

        // Roots Air Blowers beside basin
        [-1.4, 1.4].forEach(bx => {
            const bl = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.95, 0.85), pressBlueMat);
            bl.position.set(bx, 0.55, 4.1);
            bl.castShadow = true;
            eqG.add(bl);
        });

        this._registerNodeHitbox(eqG, new THREE.BoxGeometry(8.0, 4.5, 8.2), 2.2, eqNodes.equalization_tank, [-26.2, 4.8, -3.5]);
        this.plantRoot.add(eqG);

        // ==================== STAGE 3: FLASH MIXER & PADDLE FLOCCULATOR (x = -17.8, z = -3.5) ====================
        const ffG = new THREE.Group();
        ffG.position.set(-17.8, 0, -3.5);

        // Structural steel support frame
        const ffDeck = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.2, 3.6), darkSteelMat);
        ffDeck.position.y = 3.8;
        ffG.add(ffDeck);
        this._addRailingRect(ffG, 5.4, 3.4, 3.9, railYellowMat);

        // Tank A: Rapid Flash Mixer
        const fmTank = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.15, 3.2, 24), concreteWallMat);
        fmTank.position.set(-1.4, 1.9, 0);
        fmTank.castShadow = true;
        this.flashImpeller = new THREE.Group();
        this.flashImpeller.position.set(-1.4, 2.2, 0);
        const fmShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 3.2, 8), steelMat);
        const fmBlade = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.18, 0.14), steelMat);
        fmBlade.position.y = -0.9;
        this.fmMotorMat = new THREE.MeshStandardMaterial({ color: 0x059669, metalness: 0.55, roughness: 0.32, emissive: 0x000000 });
        const fmMotor = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.65, 14), this.fmMotorMat);
        fmMotor.position.y = 2.05;
        this.flashImpeller.add(fmShaft, fmBlade);
        fmMotor.position.set(-1.4, 4.35, 0);
        ffG.add(fmTank, this.flashImpeller, fmMotor);

        // Tank B: Slow-Paddle Flocculator + Gravity Launder Bridge
        const flocTank = new THREE.Mesh(new THREE.CylinderGeometry(1.45, 1.45, 3.2, 24), concreteWallMat);
        flocTank.position.set(1.45, 1.9, 0);
        flocTank.castShadow = true;
        this.flocPaddle = new THREE.Group();
        this.flocPaddle.position.set(1.45, 2.0, 0);
        const flShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 3.2, 8), steelMat);
        const gate1 = new THREE.Mesh(new THREE.BoxGeometry(2.1, 1.4, 0.06), railYellowMat);
        const gate2 = gate1.clone();
        gate2.rotation.y = Math.PI / 2;
        this.flocPaddle.add(flShaft, gate1, gate2);
        const launder = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.35, 0.55), steelMat);
        launder.position.set(0, 3.1, 0);
        ffG.add(flocTank, this.flocPaddle, launder);

        this._registerNodeHitbox(ffG, new THREE.BoxGeometry(6.0, 5.0, 4.2), 2.5, eqNodes.flash_floc_unit, [-17.8, 5.4, -3.5]);
        this.plantRoot.add(ffG);

        // ==================== STAGE 4: PRIMARY RADIAL CLARIFIER & OCEMS (x = -8.2, z = -3.5) ====================
        const clarG = new THREE.Group();
        clarG.position.set(-8.2, 0, -3.5);

        const cRad = 5.6;
        const clarOuter = new THREE.Mesh(new THREE.CylinderGeometry(cRad, cRad + 0.15, 3.4, 44, 1, true), concreteWallMat);
        clarOuter.position.y = 1.7;
        clarOuter.material.side = THREE.DoubleSide;
        clarOuter.castShadow = true;
        clarG.add(clarOuter);

        // Peripheral V-Notch Effluent Launder Ring (Clean Aqua Clarified Water!)
        const launderRing = new THREE.Mesh(
            new THREE.RingGeometry(cRad - 0.65, cRad - 0.08, 44),
            new THREE.MeshStandardMaterial({ color: 0x0ea5e9, roughness: 0.12, metalness: 0.2 })
        );
        launderRing.rotation.x = -Math.PI / 2;
        launderRing.position.y = 3.12;
        clarG.add(launderRing);

        // Inner Settling Zone Water + Central Stilling Well
        this.clarWaterMat = new THREE.MeshStandardMaterial({ color: 0x1e40af, roughness: 0.16, transparent: true, opacity: 0.78 });
        this.clarWater = new THREE.Mesh(
            new THREE.CylinderGeometry(cRad - 0.7, cRad - 0.7, 0.2, 40),
            this.clarWaterMat
        );
        this.clarWater.position.y = 3.05;
        const feedwell = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.15, 1.8, 24, 1, true), darkSteelMat);
        feedwell.material.side = THREE.DoubleSide;
        feedwell.position.y = 2.6;
        // Settled bottom sludge blanket cone (visible in X-Ray!)
        const bottomCone = new THREE.Mesh(
            new THREE.ConeGeometry(cRad - 0.5, 1.1, 32),
            new THREE.MeshStandardMaterial({ color: 0x453528, roughness: 0.9 })
        );
        bottomCone.position.y = 0.6;
        clarG.add(this.clarWater, feedwell, bottomCone);
        this._addSafetyLadder(clarG, 0, 0.2, 3.55, cRad + 0.18, railYellowMat);

        // Rotating Truss Bridge + Submerged Bottom Scraper Blades
        this.clarifierBridge = new THREE.Group();
        this.clarifierBridge.position.y = 3.55;
        const brWalk = new THREE.Mesh(new THREE.BoxGeometry(cRad * 2 + 0.4, 0.18, 1.05), darkSteelMat);
        const brRail1 = new THREE.Mesh(new THREE.BoxGeometry(cRad * 2, 0.85, 0.05), railYellowMat);
        brRail1.position.set(0, 0.48, 0.5);
        const brRail2 = brRail1.clone();
        brRail2.position.z = -0.5;
        const centerDrive = new THREE.Mesh(new THREE.CylinderGeometry(0.65, 0.75, 0.95, 18), pumpGreenMat);
        centerDrive.position.y = 0.55;
        // Submerged scraper arms & V-plows reaching down into tank!
        const rakeShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 2.9, 12), steelMat);
        rakeShaft.position.y = -1.45;
        const rakeArm = new THREE.Mesh(new THREE.BoxGeometry(cRad * 1.75, 0.25, 0.18), steelMat);
        rakeArm.position.y = -2.65;
        this.clarifierBridge.add(brWalk, brRail1, brRail2, centerDrive, rakeShaft, rakeArm);
        clarG.add(this.clarifierBridge);

        // OCEMS Continuous Monitoring Kiosk Cabinet
        const ocemsCab = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.9, 0.8), steelMat);
        ocemsCab.position.set(-4.8, 0.95, 5.2);
        this.ocemsBeacon = new THREE.Mesh(
            new THREE.SphereGeometry(0.24, 14, 14),
            new THREE.MeshStandardMaterial({ color: 0x10b981, emissive: 0x10b981, emissiveIntensity: 0.9 })
        );
        this.ocemsBeacon.position.set(-4.8, 2.1, 5.2);
        clarG.add(ocemsCab, this.ocemsBeacon);

        this._registerNodeHitbox(clarG, new THREE.CylinderGeometry(6.0, 6.0, 4.6, 20), 2.3, eqNodes.clarifier_unit, [-8.2, 5.3, -3.5], 5.8);
        this.plantRoot.add(clarG);

        // ==================== STAGE 5: GRAVITY SLUDGE THICKENER & SCREW PUMPS (x = +0.8, z = -9.2) ====================
        const thickG = new THREE.Group();
        thickG.position.set(0.8, 0, -9.2);

        const thWall = new THREE.Mesh(new THREE.CylinderGeometry(3.1, 2.8, 3.6, 32), concreteWallMat);
        thWall.position.y = 1.8;
        thWall.castShadow = true;
        this.thSludge = new THREE.Mesh(
            new THREE.CylinderGeometry(2.9, 2.9, 0.2, 28),
            new THREE.MeshStandardMaterial({ color: 0x4a3728, roughness: 0.45 })
        );
        this.thSludge.position.y = 3.25;
        this.thickenerRake = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.22, 0.45), railYellowMat);
        this.thickenerRake.position.y = 3.72;
        thickG.add(thWall, this.thSludge, this.thickenerRake);
        this._addSafetyLadder(thickG, 3.12, 0.2, 3.6, 0, railYellowMat);

        // Duty + Standby Progressive Cavity Screw Pumps on Pedestals
        [-1.3, 1.3].forEach(px => {
            const ped = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.3, 0.85), solidConcreteMat);
            ped.position.set(px, 0.15, 4.1);
            const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 1.45, 14), pumpGreenMat);
            barrel.rotation.z = Math.PI / 2;
            barrel.position.set(px - 0.2, 0.52, 4.1);
            const pMot = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.5, 0.5), darkSteelMat);
            pMot.position.set(px + 0.65, 0.55, 4.1);
            thickG.add(ped, barrel, pMot);
        });

        this._registerNodeHitbox(thickG, new THREE.BoxGeometry(6.8, 4.4, 9.5), 2.2, eqNodes.thickener_pumps, [0.8, 4.8, -9.2]);
        this.plantRoot.add(thickG);

        // ==================== STAGE 6: 3-CHAMBER POLYMER SKID & LIME SILO (x = +0.8, z = +2.4) ====================
        const polyG = new THREE.Group();
        polyG.position.set(0.8, 0, 2.4);

        // 3-Compartment Stainless Auto-Polymer Make-Down Unit
        const polySkidBase = new THREE.Mesh(new THREE.BoxGeometry(3.4, 1.55, 1.5), steelMat);
        polySkidBase.position.set(-1.3, 0.85, 0);
        polySkidBase.castShadow = true;
        [-2.2, -1.3, -0.4].forEach(mx => {
            const ag = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.55, 10), pressBlueMat);
            ag.position.set(mx, 1.9, 0);
            polyG.add(ag);
        });

        // IBC CPAM Tote on Yellow Spill Containment Bund
        const spillPallet = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.32, 1.4), railYellowMat);
        spillPallet.position.set(-1.3, 0.16, 1.8);
        const ibc = new THREE.Mesh(
            new THREE.BoxGeometry(1.15, 1.15, 1.15),
            new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.2, transparent: true, opacity: 0.82 })
        );
        ibc.position.set(-1.3, 0.9, 1.8);
        polyG.add(polySkidBase, spillPallet, ibc);

        // Tall Conical-Hopper Hydrated Lime Silo (Ca(OH)2 for pH >= 8.5 H2S Suppression)
        const siloG = new THREE.Group();
        siloG.position.set(1.65, 0, 0.4);
        [[-0.75, -0.75], [0.75, -0.75], [-0.75, 0.75], [0.75, 0.75]].forEach(([lx, lz]) => {
            const leg = new THREE.Mesh(new THREE.BoxGeometry(0.16, 2.2, 0.16), darkSteelMat);
            leg.position.set(lx, 1.1, lz);
            siloG.add(leg);
        });
        const siloCone = new THREE.Mesh(new THREE.ConeGeometry(1.15, 1.3, 24), steelMat);
        siloCone.rotation.x = Math.PI;
        siloCone.position.y = 2.1;
        const siloBody = new THREE.Mesh(
            new THREE.CylinderGeometry(1.15, 1.15, 3.1, 24),
            new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.42, metalness: 0.3 })
        );
        siloBody.position.y = 4.25;
        siloBody.castShadow = true;
        siloG.add(siloCone, siloBody);
        polyG.add(siloG);

        this._registerNodeHitbox(polyG, new THREE.BoxGeometry(6.2, 6.2, 4.8), 3.0, eqNodes.polymer_skid, [0.8, 6.4, 2.4]);
        this.plantRoot.add(polyG);

        // ==================== STAGE 7: 2-STORY ELEVATED DEWATERING HALL MEZZANINE (x = +10.8, z = -3.2) ====================
        const mezzG = new THREE.Group();
        mezzG.position.set(10.8, 0, -3.2);

        const mW = 10.6, mD = 6.2, deckY = 3.15;
        // 6 Heavy Structural Steel I-Beam Columns + Elevated Mezzanine Deck
        [[-4.8, -2.7], [0, -2.7], [4.8, -2.7], [-4.8, 2.7], [0, 2.7], [4.8, 2.7]].forEach(([cx, cz]) => {
            const col = new THREE.Mesh(new THREE.BoxGeometry(0.28, 7.2, 0.28), darkSteelMat);
            col.position.set(cx, 3.6, cz);
            col.castShadow = true;
            mezzG.add(col);
        });
        const mezzDeck = new THREE.Mesh(new THREE.BoxGeometry(mW, 0.24, mD), darkSteelMat);
        mezzDeck.position.y = deckY;
        mezzDeck.receiveShadow = true;
        mezzG.add(mezzDeck);
        this._addRailingRect(mezzG, mW - 0.3, mD - 0.3, deckY + 0.12, railYellowMat);

        // Access Staircase up to Mezzanine
        const stair = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.18, 4.4), steelMat);
        stair.position.set(-5.5, 1.6, 0.8);
        stair.rotation.x = -0.68;
        mezzG.add(stair);

        // Overhead Orange Maintenance Bridge Crane & Electric Hoist (y = 7.05)
        const craneBeam1 = new THREE.Mesh(new THREE.BoxGeometry(mW, 0.32, 0.22), craneOrangeMat);
        craneBeam1.position.set(0, 7.05, -2.7);
        const craneBeam2 = craneBeam1.clone();
        craneBeam2.position.z = 2.7;
        this.craneBridge = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.36, mD), craneOrangeMat);
        this.craneBridge.position.set(0, 7.25, 0);
        mezzG.add(craneBeam1, craneBeam2, this.craneBridge);

        // UPPER MEZZANINE EQUIPMENT: 14-Plate Recessed Chamber Filter Press OR High-G Decanter Centrifuge
        this.pressMovingParts = [];
        const subtype = data.facility?.dewater_mesh_type || 'filter_press';
        if (subtype === 'centrifuge') {
            const bowl = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 0.72, 5.4, 28), steelMat);
            bowl.rotation.z = Math.PI / 2;
            bowl.position.set(0, deckY + 1.55, 0);
            bowl.castShadow = true;
            const gbox = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.1, 1.2), pressBlueMat);
            gbox.position.set(-3.3, deckY + 1.2, 0);
            mezzG.add(bowl, gbox);
            this.pressMovingParts.push({ mesh: bowl, mode: 'spin' });
        } else {
            const headStock = new THREE.Mesh(new THREE.BoxGeometry(0.65, 2.35, 2.3), pressBlueMat);
            headStock.position.set(-3.7, deckY + 1.3, 0);
            const tailStock = headStock.clone();
            tailStock.position.set(3.7, deckY + 1.3, 0);
            const hydRam = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 1.4, 16), steelMat);
            hydRam.rotation.z = Math.PI / 2;
            hydRam.position.set(4.35, deckY + 1.35, 0);
            const tieBar1 = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 7.6, 10), steelMat);
            tieBar1.rotation.z = Math.PI / 2;
            tieBar1.position.set(0, deckY + 2.1, 1.05);
            const tieBar2 = tieBar1.clone();
            tieBar2.position.z = -1.05;
            mezzG.add(headStock, tailStock, hydRam, tieBar1, tieBar2);

            const plateMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.42, metalness: 0.18 });
            for (let pi = 0; pi < 14; pi++) {
                const pl = new THREE.Mesh(new THREE.BoxGeometry(0.26, 1.75, 1.85), plateMat);
                const baseX = -2.85 + pi * 0.44;
                pl.position.set(baseX, deckY + 1.35, 0);
                pl.castShadow = true;
                mezzG.add(pl);
                this.pressMovingParts.push({ mesh: pl, mode: 'squeeze', baseX, idx: pi });
            }
        }

        // GROUND FLOOR BELOW MEZZANINE: Gravity Cake Hoppers + Filtrate Receiver Tank + Belt Conveyor
        [-1.4, 1.4].forEach(hx => {
            const hopper = new THREE.Mesh(new THREE.ConeGeometry(1.35, 1.35, 4), darkSteelMat);
            hopper.rotation.x = Math.PI;
            hopper.rotation.y = Math.PI / 4;
            hopper.position.set(hx, 2.35, 0);
            mezzG.add(hopper);
        });

        const filtTank = new THREE.Mesh(
            new THREE.CylinderGeometry(0.95, 0.95, 2.4, 20),
            new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.25, metalness: 0.35 })
        );
        filtTank.rotation.z = Math.PI / 2;
        filtTank.position.set(-2.4, 0.95, 2.1);
        mezzG.add(filtTank);

        // Troughed Inclined Belt Conveyor carrying dewatered cake from beneath hoppers to Storage Yard
        const beltFrame = new THREE.Mesh(new THREE.BoxGeometry(13.5, 0.32, 1.25), darkSteelMat);
        beltFrame.position.set(4.8, 1.85, 0);
        beltFrame.rotation.z = 0.16;
        const rubberBelt = new THREE.Mesh(
            new THREE.BoxGeometry(13.3, 0.12, 0.98),
            new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.9 })
        );
        rubberBelt.position.set(4.8, 2.04, 0);
        rubberBelt.rotation.z = 0.16;
        mezzG.add(beltFrame, rubberBelt);

        this._registerNodeHitbox(mezzG, new THREE.BoxGeometry(11.2, 7.6, 6.8), 3.8, eqNodes.dewatering_press, [10.8, 7.9, -3.2]);
        this.plantRoot.add(mezzG);

        // ==================== STAGE 8: 205C HTC VALORISATION REACTOR (x = +17.5, z = -10.2) ====================
        const htcG = new THREE.Group();
        htcG.position.set(17.5, 0, -10.2);
        const htcBody = new THREE.Mesh(
            new THREE.CylinderGeometry(1.45, 1.45, 4.2, 28),
            new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.82, roughness: 0.22 })
        );
        htcBody.position.y = 2.8;
        htcBody.castShadow = true;
        const htcDome = new THREE.Mesh(new THREE.SphereGeometry(1.45, 24, 16), steelMat);
        htcDome.position.y = 4.9;
        const htcExchanger = new THREE.Mesh(new THREE.CylinderGeometry(0.52, 0.52, 3.2, 18), pumpGreenMat);
        htcExchanger.position.set(2.1, 2.1, 0);
        const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 6.6, 12), darkSteelMat);
        stack.position.set(-1.8, 3.3, -0.8);
        htcG.add(htcBody, htcDome, htcExchanger, stack);

        this._registerNodeHitbox(htcG, new THREE.BoxGeometry(5.6, 6.8, 4.5), 3.4, eqNodes.valorisation_unit, [17.5, 6.8, -10.2]);
        this.plantRoot.add(htcG);

        // ==================== STAGE 9: VERIFIED HAZARDOUS STORAGE SHEDS / BAYS (x = +25..+35) ====================
        const bays = data.storage_bays || [];
        const roofMat = new THREE.MeshStandardMaterial({
            map: this.corrugatedTex,
            color: 0x334155,
            metalness: 0.55,
            roughness: 0.42,
            transparent: true,
            opacity: this.xrayMode ? 0.22 : 0.94
        });
        this.xrayMaterials.push(roofMat);

        bays.forEach((bay, i) => {
            const bg = new THREE.Group();
            const row = Math.floor(i / 2);
            const col = i % 2;
            const bx = 25.0 + col * 10.2;
            const bz = -6.8 + row * 9.6;
            bg.position.set(bx, 0, bz);

            // Chemical-resistant Epoxy Impermeable Floor + 300mm Concrete Bunds
            const epoxyPad = new THREE.Mesh(
                new THREE.BoxGeometry(8.6, 0.26, 7.6),
                new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.45 })
            );
            epoxyPad.position.y = 0.13;
            epoxyPad.receiveShadow = true;
            bg.add(epoxyPad);

            const bwBack = new THREE.Mesh(new THREE.BoxGeometry(8.6, 1.55, 0.34), concreteWallMat);
            bwBack.position.set(0, 0.85, -3.63);
            const bwL = new THREE.Mesh(new THREE.BoxGeometry(0.34, 1.55, 7.6), concreteWallMat);
            bwL.position.set(-4.13, 0.85, 0);
            const bwR = bwL.clone();
            bwR.position.x = 4.13;
            const curb = new THREE.Mesh(new THREE.BoxGeometry(8.6, 0.38, 0.28), railYellowMat);
            curb.position.set(0, 0.25, 3.65);
            bg.add(bwBack, bwL, bwR, curb);

            // Portal-Frame Steel Shed with Pitched Gable Roof ONLY on Verified `is_covered == true` Bays!
            if (bay.is_covered) {
                [[-4.0, -3.4], [4.0, -3.4], [-4.0, 3.4], [4.0, 3.4]].forEach(([px, pz]) => {
                    const colPost = new THREE.Mesh(new THREE.BoxGeometry(0.22, 4.8, 0.22), darkSteelMat);
                    colPost.position.set(px, 2.4, pz);
                    bg.add(colPost);
                });
                const slopeL = new THREE.Mesh(new THREE.BoxGeometry(4.85, 0.14, 8.2), roofMat);
                slopeL.position.set(-2.22, 5.25, 0);
                slopeL.rotation.z = 0.22;
                const slopeR = new THREE.Mesh(new THREE.BoxGeometry(4.85, 0.14, 8.2), roofMat);
                slopeR.position.set(2.22, 5.25, 0);
                slopeR.rotation.z = -0.22;
                bg.add(slopeL, slopeR);
            }

            // CPCB Schedule II Hazard Signpost
            const placard = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.6, 0.08), railYellowMat);
            placard.position.set(-3.5, 2.1, 3.72);
            bg.add(placard);

            // Multi-Mound Sculpted Sludge Cake Pile
            const pileMat = new THREE.MeshStandardMaterial({ color: 0x5c5044, roughness: 0.88, metalness: 0.05 });
            const pileGroup = new THREE.Group();
            const m1 = new THREE.Mesh(new THREE.DodecahedronGeometry(2.15, 2), pileMat);
            m1.scale.set(1.3, 0.85, 1.15);
            const m2 = new THREE.Mesh(new THREE.DodecahedronGeometry(1.55, 2), pileMat);
            m2.position.set(-1.35, -0.2, 0.65);
            const m3 = new THREE.Mesh(new THREE.DodecahedronGeometry(1.45, 2), pileMat);
            m3.position.set(1.4, -0.25, -0.55);
            [m1, m2, m3].forEach(m => { m.castShadow = true; pileGroup.add(m); });
            pileGroup.position.y = 0.9;
            bg.add(pileGroup);

            // Leachate Bund Overflow Pool
            const leachMat = new THREE.MeshStandardMaterial({
                color: 0xd97706,
                emissive: 0x7c2d12,
                emissiveIntensity: 0.35,
                roughness: 0.14,
                transparent: true,
                opacity: 0.0
            });
            const leachPool = new THREE.Mesh(new THREE.BoxGeometry(8.2, 0.18, 7.2), leachMat);
            leachPool.position.y = 0.24;
            bg.add(leachPool);

            // Perimeter Status Line
            const statusStrip = new THREE.Mesh(new THREE.BoxGeometry(8.6, 0.12, 0.18), new THREE.MeshBasicMaterial({ color: 0x10b981 }));
            statusStrip.position.set(0, 0.46, 3.68);
            bg.add(statusStrip);

            const bayNode = {
                node_id: `bay_${bay.area_code}`,
                tag: bay.area_code,
                title: `${bay.name} (${bay.area_code})`,
                stage: bay.is_covered ? 'Covered Portal-Frame Shed (Rule 8)' : 'Open Drying Yard (Uncovered)',
                status: bay.base_utilization_pct >= 85 ? 'CRITICAL' : (bay.is_covered ? 'HEALTHY' : 'WARNING'),
                metrics: {
                    'Structure': bay.storage_type,
                    'Design Capacity': `${bay.capacity_kg.toLocaleString()} kg`,
                    'Verified Inventory': `${bay.base_quantity_kg.toLocaleString()} kg (${bay.base_utilization_pct}%)`,
                    'HOWM Rule 8 Age': `${bay.base_oldest_days} / ${bay.max_days_limit} days`
                },
                sop_hint: bay.is_covered
                    ? 'Impermeable epoxy floor & pitched steel canopy active; verify corner leachate sump weekly.'
                    : 'Uncovered open bay: vulnerable to monsoon rainwater ingress & leachate overflow — prioritize dispatch or canopy.'
            };
            this._registerNodeHitbox(bg, new THREE.BoxGeometry(8.8, 5.6, 7.8), 2.8, bayNode, [bx, 5.9, bz]);
            this.plantRoot.add(bg);
            this.bayGroups.push({ group: bg, meta: bay, pileGroup, pileMat, leachPool, leachMat, statusStrip });
        });

        // ==================== STAGE 10: CCR/MCC CONTROL BUILDING, WEIGHBRIDGE, WORKER & TRUCK ====================
        // Central Control Room (CCR) & MCC Electrical Building (x = -30, z = +14.8)
        const ccrG = new THREE.Group();
        ccrG.position.set(-30, 0, 9.2);
        const ccrBody = new THREE.Mesh(
            new THREE.BoxGeometry(8.2, 3.4, 4.4),
            new THREE.MeshStandardMaterial({ map: this.corrugatedTex, color: 0x334155, roughness: 0.65 })
        );
        ccrBody.position.y = 1.7;
        ccrBody.castShadow = true;
        this.ccrGlassMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.45, roughness: 0.1 });
        const ccrGlass = new THREE.Mesh(new THREE.BoxGeometry(5.6, 1.2, 0.12), this.ccrGlassMat);
        ccrGlass.position.set(0, 2.0, -2.22);
        this.hazardBeaconMat = new THREE.MeshStandardMaterial({ color: 0x10b981, emissive: 0x10b981, emissiveIntensity: 0.4, roughness: 0.2 });
        this.hazardBeacon = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.34, 0.55, 16), this.hazardBeaconMat);
        this.hazardBeacon.position.set(3.2, 3.75, -1.4);
        ccrG.add(ccrBody, ccrGlass, this.hazardBeacon);
        const ccrNode = {
            node_id: 'ccr_mcc',
            tag: 'CCR-MCC',
            title: 'Central Control Room & MCC Switchgear',
            stage: 'Stage 10 • SCADA Telemetry & Power Distribution',
            status: this.data?.keyframes?.[0]?.power_outage ? 'CRITICAL' : 'HEALTHY',
            metrics: {
                'Plant Load': `${this.data?.design_limits?.hydraulic_load_pct ?? 80}% Hydraulic Cap.`,
                'Main Busbar': this.data?.keyframes?.[0]?.power_outage ? 'OFFLINE (DG STANDBY)' : '415V 3-Phase Synchronized',
                'SCADA Integrity': `${this.data?.ocems_guard?.ocems_integrity_score_pct ?? 100}% Verified`
            },
            hover_telemetry: {
                equipment_state: this.data?.keyframes?.[0]?.power_outage ? 'MCC BLACKOUT TRIP' : 'ALL FEEDERS ENERGIZED',
                alert_note: 'Monitors OCEMS mass-balance, VFD mixers, and 4-gas PTW interlocks'
            },
            sop_hint: 'Houses 415V Motor Control Center, VFD drives, and live OCEMS server.'
        };
        this._registerNodeHitbox(ccrG, new THREE.BoxGeometry(8.5, 4.0, 4.8), 2.0, ccrNode, null, 4.2);
        this.plantRoot.add(ccrG);

        // Pitless Electronic Weighbridge Platform (x = +12, z = +14.8)
        const wbDeck = new THREE.Mesh(new THREE.BoxGeometry(11.5, 0.24, 3.6), steelMat);
        wbDeck.position.set(12, 0.2, 14.8);
        const wbKiosk = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.8, 0.5), railYellowMat);
        wbKiosk.position.set(12, 0.9, 12.4);
        this.plantRoot.add(wbDeck, wbKiosk);

        // Articulated Floor Operator Avatar (Walkway z = +9.6)
        this.workerGroup = new THREE.Group();
        this.workerGroup.position.set(-6, 0.18, 9.6);
        const legGeo = new THREE.CylinderGeometry(0.1, 0.09, 0.75, 8);
        const bootMat = new THREE.MeshStandardMaterial({ color: 0x1e293b });
        const legL = new THREE.Mesh(legGeo, bootMat); legL.position.set(-0.14, 0.38, 0);
        const legR = new THREE.Mesh(legGeo, bootMat); legR.position.set(0.14, 0.38, 0);
        const torso = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.72, 0.28), railYellowMat);
        torso.position.y = 1.1;
        const head = new THREE.Mesh(new THREE.SphereGeometry(0.2, 12, 12), new THREE.MeshStandardMaterial({ color: 0xfef08a }));
        head.position.y = 1.66;
        this.workerHalo = new THREE.Mesh(
            new THREE.RingGeometry(0.95, 1.22, 28),
            new THREE.MeshBasicMaterial({ color: 0x10b981, side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
        );
        this.workerHalo.rotation.x = -Math.PI / 2;
        this.workerHalo.position.y = 0.04;
        this.workerGroup.add(legL, legR, torso, head, this.workerHalo);
        this.plantRoot.add(this.workerGroup);

        // Detailed 6-Wheel Hazardous Waste Container Truck (z = +14.8)
        this.truckGroup = new THREE.Group();
        this.truckGroup.position.set(12, 0.22, 14.8);
        const chassis = new THREE.Mesh(new THREE.BoxGeometry(7.6, 0.32, 2.2), darkSteelMat);
        chassis.position.y = 0.62;
        const container = new THREE.Mesh(
            new THREE.BoxGeometry(5.3, 2.25, 2.35),
            new THREE.MeshStandardMaterial({ color: 0x059669, roughness: 0.38, metalness: 0.35 })
        );
        container.position.set(-1.05, 1.9, 0);
        container.castShadow = true;
        const cab = new THREE.Mesh(
            new THREE.BoxGeometry(2.05, 2.0, 2.25),
            new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.3, metalness: 0.4 })
        );
        cab.position.set(2.75, 1.75, 0);
        cab.castShadow = true;
        const windshield = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.78, 1.9), new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.1 }));
        windshield.position.set(3.79, 2.05, 0);
        this.truckGroup.add(chassis, container, cab, windshield);
        [-2.8, -0.6, 2.65].forEach(wx => {
            [-1.12, 1.12].forEach(wz => {
                const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.34, 18), new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.9 }));
                tire.rotation.x = Math.PI / 2;
                tire.position.set(wx, 0.5, wz);
                this.truckGroup.add(tire);
            });
        });
        this.plantRoot.add(this.truckGroup);

        // ==================== OVERHEAD IS-2379 COLOR-CODED PIPE RACK ====================
        this.pipeGroup = new THREE.Group();
        this.pipeGroup.visible = this.showPipes;
        const sludgePipeMat = new THREE.MeshStandardMaterial({ color: 0x92400e, metalness: 0.5, roughness: 0.35 }); // Brown: Sludge
        const waterPipeMat = new THREE.MeshStandardMaterial({ color: 0x0ea5e9, metalness: 0.5, roughness: 0.3 });   // Aqua: Filtrate/Clarified
        const chemPipeMat = new THREE.MeshStandardMaterial({ color: 0x22d3ee, metalness: 0.4, roughness: 0.3 });    // Cyan: Polymer/Lime

        // Pipe rack T-supports
        [-21.5, -13.2, -3.5, 5.2].forEach(rx => {
            const post = new THREE.Mesh(new THREE.BoxGeometry(0.18, 4.5, 0.18), darkSteelMat);
            post.position.set(rx, 2.25, -0.1);
            const cross = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.16, 1.4), darkSteelMat);
            cross.position.set(rx, 4.5, -0.1);
            this.pipeGroup.add(post, cross);
        });

        this.sludgeCurve1 = this._addPipeRun(this.pipeGroup, [
            [-8.2, 0.7, -3.5], [-4.5, 0.7, -6.5], [0.8, 3.1, -9.2]
        ], 0.14, sludgePipeMat); // Clarifier underflow -> Thickener

        this.sludgeCurve2 = this._addPipeRun(this.pipeGroup, [
            [0.8, 0.6, -5.1], [5.2, 4.6, -0.3], [8.2, 4.6, -3.2]
        ], 0.14, sludgePipeMat); // Thickener Screw Pumps -> Mezzanine Filter Press

        this.chemCurve = this._addPipeRun(this.pipeGroup, [
            [0.8, 1.6, 2.0], [5.2, 4.4, 0.2], [7.8, 4.4, -2.8]
        ], 0.09, chemPipeMat); // Polymer & Lime Skid -> Filter Press Feed

        this.filtrateCurve = this._addPipeRun(this.pipeGroup, [
            [8.4, 1.1, -1.1], [4.5, 4.75, 0.3], [-13.2, 4.75, 0.3], [-24.0, 3.4, -2.0]
        ], 0.12, waterPipeMat); // Ground Filtrate Receiver -> Overhead Return -> Equalization Basin

        // Industrial Red Handwheel Isolation Valves & Flanges on Pipe Rack
        const valveMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.4, roughness: 0.35 });
        [[5.2, 4.6, -0.3], [-3.5, 4.75, 0.3], [0.8, 3.1, -7.8]].forEach(([vx, vy, vz]) => {
            const flange = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.14, 12), darkSteelMat);
            flange.rotation.z = Math.PI / 2;
            flange.position.set(vx, vy, vz);
            const wheel = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.04, 8, 16), valveMat);
            wheel.position.set(vx, vy + 0.34, vz);
            this.pipeGroup.add(flange, wheel);
        });

        this.plantRoot.add(this.pipeGroup);

        // ==================== SOFT RADIAL-SPRITE PARTICLE SYSTEMS ====================
        this._initSoftParticles();
        this.setTimeFrameIndex(this.currentFrameIdx);
    }

    _initSoftParticles() {
        // 1. Process Flow Pulse Sprites along exact 3D Pipe Curves + Conveyor + EQ Bubbles (140 pts)
        const count = 140;
        const pos = new Float32Array(count * 3);
        const col = new Float32Array(count * 3);
        this.flowParticles = [];
        for (let i = 0; i < count; i++) {
            let kind = 'bubble';
            let rgb = [0.75, 0.92, 1.0];
            if (i < 35) { kind = 'sludge_pipe'; rgb = [0.95, 0.58, 0.2]; }
            else if (i < 70) { kind = 'filtrate_pipe'; rgb = [0.15, 0.85, 0.98]; }
            else if (i < 100) { kind = 'conveyor_cake'; rgb = [0.16, 0.82, 0.55]; }
            this.flowParticles.push({
                kind,
                t: Math.random(),
                bx: -26.2 + (Math.random() - 0.5) * 5.6,
                bz: -3.5 + (Math.random() - 0.5) * 4.6
            });
            col[i * 3] = rgb[0]; col[i * 3 + 1] = rgb[1]; col[i * 3 + 2] = rgb[2];
        }
        const fGeo = new THREE.BufferGeometry();
        fGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
        fGeo.setAttribute('color', new THREE.BufferAttribute(col, 3));
        this.flowPoints = new THREE.Points(fGeo, new THREE.PointsMaterial({
            size: 0.58,
            map: this.softSprite,
            vertexColors: true,
            transparent: true,
            opacity: 0.95,
            depthWrite: false
        }));
        this.plantRoot.add(this.flowPoints);

        // 2. Soft Volumetric H2S Gas Clouds (using soft radial alpha sprite — zero blocky squares!)
        const gasCount = 85;
        const gasPos = new Float32Array(gasCount * 3);
        this.gasSeeds = [];
        for (let i = 0; i < gasCount; i++) {
            // Emit from Confined Sump (-34.8, +0.3) and Thickener/Bays
            const ox = (i % 3 === 0) ? -34.8 : ((i % 3 === 1) ? 0.8 : 25.0);
            const oz = (i % 3 === 0) ? 0.3 : ((i % 3 === 1) ? -9.2 : -6.8);
            this.gasSeeds.push({ ox, oz, phase: Math.random(), spread: (Math.random() - 0.5) * 3.2 });
        }
        const gGeo = new THREE.BufferGeometry();
        gGeo.setAttribute('position', new THREE.BufferAttribute(gasPos, 3));
        this.gasMat = new THREE.PointsMaterial({
            color: 0xa3e635,
            size: 3.4,
            map: this.softSprite,
            transparent: true,
            opacity: 0.0,
            depthWrite: false
        });
        this.gasPoints = new THREE.Points(gGeo, this.gasMat);
        this.plantRoot.add(this.gasPoints);

        // 3. Monsoon Rain Streaks (700 pts)
        const rainCount = 700;
        const rainPos = new Float32Array(rainCount * 3);
        for (let i = 0; i < rainCount; i++) {
            rainPos[i * 3] = (Math.random() - 0.5) * 95;
            rainPos[i * 3 + 1] = Math.random() * 34;
            rainPos[i * 3 + 2] = (Math.random() - 0.5) * 55;
        }
        const rGeo = new THREE.BufferGeometry();
        rGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
        this.rainMat = new THREE.PointsMaterial({
            color: 0x93c5fd,
            size: 0.42,
            map: this.softSprite,
            transparent: true,
            opacity: 0.0,
            depthWrite: false
        });
        this.rainPoints = new THREE.Points(rGeo, this.rainMat);
        this.plantRoot.add(this.rainPoints);

        // 4. Pipe Burst Sludge Spray & Apron Spill Puddle (at pipe rack x=5.2, z=-0.3)
        const burstCount = 90;
        const burstPos = new Float32Array(burstCount * 3);
        this.burstSeeds = [];
        for (let i = 0; i < burstCount; i++) {
            this.burstSeeds.push({ phase: Math.random(), vx: (Math.random() - 0.5) * 3.8, vz: (Math.random() - 0.5) * 3.8 });
        }
        const bGeo = new THREE.BufferGeometry();
        bGeo.setAttribute('position', new THREE.BufferAttribute(burstPos, 3));
        this.burstMat = new THREE.PointsMaterial({
            color: 0xd97706,
            size: 0.75,
            map: this.softSprite,
            transparent: true,
            opacity: 0.0,
            depthWrite: false
        });
        this.burstPoints = new THREE.Points(bGeo, this.burstMat);
        this.burstPuddleMat = new THREE.MeshStandardMaterial({
            color: 0x78350f,
            emissive: 0x451a03,
            emissiveIntensity: 0.35,
            roughness: 0.18,
            transparent: true,
            opacity: 0.0
        });
        this.burstPuddle = new THREE.Mesh(new THREE.CircleGeometry(4.6, 28), this.burstPuddleMat);
        this.burstPuddle.rotation.x = -Math.PI / 2;
        this.burstPuddle.position.set(5.2, 0.19, -0.3);
        this.plantRoot.add(this.burstPoints, this.burstPuddle);

        // 5. Thermal Fire & Smoke Plume at HTC Reactor (x=17.5, y=4.6, z=-10.2)
        const fireCount = 65;
        const firePos = new Float32Array(fireCount * 3);
        this.fireSeeds = [];
        for (let i = 0; i < fireCount; i++) {
            this.fireSeeds.push({ phase: Math.random(), spread: (Math.random() - 0.5) * 2.2 });
        }
        const fiGeo = new THREE.BufferGeometry();
        fiGeo.setAttribute('position', new THREE.BufferAttribute(firePos, 3));
        this.fireMat = new THREE.PointsMaterial({
            color: 0xf97316,
            size: 2.1,
            map: this.softSprite,
            transparent: true,
            opacity: 0.0,
            depthWrite: false
        });
        this.firePoints = new THREE.Points(fiGeo, this.fireMat);
        this.fireLight = new THREE.PointLight(0xf97316, 0.0, 22);
        this.fireLight.position.set(17.5, 5.5, -10.2);
        this.plantRoot.add(this.firePoints, this.fireLight);

        // 6. Hydraulic Capacity Overload Rim Spill Foam Spray (EQ Tank, Clarifier, Thickener)
        const ovCount = 120;
        const ovPos = new Float32Array(ovCount * 3);
        this.overloadSeeds = [];
        for (let i = 0; i < ovCount; i++) {
            const bucket = i % 3;
            const ang = Math.random() * Math.PI * 2;
            const src = bucket === 0
                ? { ox: -26.2 + Math.cos(ang) * 3.6, oz: -3.5 + Math.sin(ang) * 3.0, topY: 3.35, nx: Math.cos(ang), nz: Math.sin(ang) }
                : (bucket === 1
                    ? { ox: -8.2 + Math.cos(ang) * 5.65, oz: -3.5 + Math.sin(ang) * 5.65, topY: 3.45, nx: Math.cos(ang), nz: Math.sin(ang) }
                    : { ox: 0.8 + Math.cos(ang) * 3.1, oz: -9.2 + Math.sin(ang) * 3.1, topY: 3.65, nx: Math.cos(ang), nz: Math.sin(ang) });
            this.overloadSeeds.push({ ...src, phase: Math.random() });
        }
        const ovGeo = new THREE.BufferGeometry();
        ovGeo.setAttribute('position', new THREE.BufferAttribute(ovPos, 3));
        this.overloadSprayMat = new THREE.PointsMaterial({
            color: 0xfef3c7,
            size: 0.65,
            map: this.softSprite,
            transparent: true,
            opacity: 0.0,
            depthWrite: false
        });
        this.overloadSprayPoints = new THREE.Points(ovGeo, this.overloadSprayMat);
        this.plantRoot.add(this.overloadSprayPoints);
    }

    setHoverInfoEnabled(enabled) {
        this.hoverInfoEnabled = enabled;
        if (!enabled) this._hideHoverCard();
    }

    setXrayMode(enabled) {
        this.xrayMode = enabled;
        this.xrayMaterials.forEach(m => {
            m.opacity = enabled ? 0.24 : 1.0;
            m.needsUpdate = true;
        });
    }

    setLabelsVisible(enabled) {
        this.showLabels = enabled;
        if (this.pinLayer) this.pinLayer.style.display = enabled ? 'block' : 'none';
    }

    setPipesVisible(enabled) {
        this.showPipes = enabled;
        if (this.pipeGroup) this.pipeGroup.visible = enabled;
    }

    setTimeFrameIndex(idx) {
        const frames = this.data?.keyframes || [];
        if (!frames.length) return;
        this.currentFrameIdx = Math.max(0, Math.min(frames.length - 1, idx));
        const kf = frames[this.currentFrameIdx];

        this.bayGroups.forEach((bg, bIdx) => {
            const bState = (kf.bays || [])[bIdx];
            if (!bState) return;
            const utilFrac = Math.max(0.08, Math.min(1.35, bState.utilization_pct / 100.0));
            const isWet = (kf.cake_ds_pct || 28) < 21.5;

            bg.pileGroup.scale.set(
                0.55 + Math.min(0.55, utilFrac * 0.48),
                0.22 + utilFrac * (isWet ? 0.62 : 1.05),
                0.55 + Math.min(0.55, utilFrac * 0.48)
            );
            bg.pileGroup.position.y = 0.28 + bg.pileGroup.scale.y * 0.85;
            bg.pileMat.color.setHex(isWet ? 0x3b2d22 : 0x6b5e50);
            bg.pileMat.roughness = isWet ? 0.25 : 0.88;

            bg.leachMat.opacity = bState.leachate_level > 0.05 ? Math.min(0.82, 0.28 + bState.leachate_level * 0.55) : 0.0;
            bg.statusStrip.material.color.setHex(
                (bState.is_overflowing || bState.rule8_90d_breach) ? 0xef4444 : (bState.utilization_pct >= 80 ? 0xf59e0b : 0x10b981)
            );
        });

        const h2s = kf.disturbed_h2s_ppm || 0;
        if (this.gasMat) {
            this.gasMat.opacity = h2s >= 15 ? Math.min(0.55, (h2s / 145.0) * 0.55) : 0.0;
            this.gasMat.color.setHex(h2s >= 100 ? 0xfbbf24 : 0xa3e635);
        }
        if (this.workerHalo) {
            this.workerHalo.material.color.setHex(h2s >= 100 ? 0xef4444 : (h2s >= 15 ? 0xf59e0b : 0x10b981));
        }

        const rain = kf.rain_intensity || 0;
        this.targetFloodLevel = Math.max(0, kf.flood_level_m || 0);
        this.activePowerOutage = !!kf.power_outage;
        this.activePipeBurst = !!kf.pipe_burst;
        this.activeThermalFire = !!kf.thermal_fire;
        this.activeFlowMult = kf.flow_mult || 1.0;
        this.activeOverloaded = !!kf.is_overloaded;
        this.activeMixerFailed = !!kf.mixer_failed;
        this.activeClarifierFailed = !!kf.clarifier_failed;
        this.activeThickenerFailed = !!kf.thickener_failed;
        this.activePressFailed = !!kf.press_failed;
        this.activePolymerFailed = !!kf.polymer_failed;

        // Dynamic tank fill elevation & overload spill
        const fillBoost = Math.min(1.22, Math.max(0.7, 0.72 + (kf.hydraulic_load_pct || 80) / 360.0));
        if (this.eqLiquid) {
            this.eqLiquid.scale.y = fillBoost;
            this.eqLiquid.position.y = 1.325 * fillBoost;
        }
        if (this.clarWater && this.clarWaterMat) {
            this.clarWater.position.y = this.activeOverloaded ? 3.38 : 3.05;
            this.clarWaterMat.color.setHex((this.activeClarifierFailed || this.activeMixerFailed || this.activeOverloaded) ? 0x78350f : 0x1e40af);
        }
        if (this.thSludge) {
            this.thSludge.position.y = (this.activePressFailed || this.activePipeBurst || this.activeOverloaded) ? 3.55 : 3.25;
        }
        if (this.fmMotorMat) {
            this.fmMotorMat.color.setHex(this.activeMixerFailed ? 0xef4444 : 0x059669);
            this.fmMotorMat.emissive.setHex(this.activeMixerFailed ? 0xb91c1c : 0x000000);
        }
        if (this.overloadSprayMat) {
            this.overloadSprayMat.opacity = this.activeOverloaded ? 0.85 : 0.0;
        }
        (this.yardLightBulbs || []).forEach(bMat => {
            bMat.color.setHex(this.activePowerOutage ? 0x7f1d1d : 0xe0f2fe);
        });

        if (this.rainMat) {
            this.rainMat.opacity = rain > 0.05 ? Math.min(0.75, rain * 0.8) : 0.0;
        }
        if (this.sunLight && this.hemiLight && this.fillLight) {
            if (this.activePowerOutage) {
                this.sunLight.intensity = 0.55;
                this.hemiLight.intensity = 0.28;
                this.fillLight.intensity = 0.22;
            } else if (rain > 0.4 || this.targetFloodLevel >= 0.4) {
                this.sunLight.intensity = 1.25;
                this.hemiLight.intensity = 0.72;
                this.fillLight.intensity = 0.5;
            } else {
                this.sunLight.intensity = 2.35;
                this.hemiLight.intensity = 0.95;
                this.fillLight.intensity = 0.65;
            }
        }
        if (this.ccrGlassMat) {
            this.ccrGlassMat.color.setHex(this.activePowerOutage ? 0xdc2626 : 0x38bdf8);
            this.ccrGlassMat.emissive.setHex(this.activePowerOutage ? 0x7f1d1d : 0x0284c7);
            this.ccrGlassMat.emissiveIntensity = this.activePowerOutage ? 0.65 : 0.45;
        }
        if (this.burstMat && this.burstPuddleMat) {
            this.burstMat.opacity = this.activePipeBurst ? 0.88 : 0.0;
            this.burstPuddleMat.opacity = this.activePipeBurst ? 0.85 : 0.0;
        }
        if (this.fireMat && this.fireLight) {
            this.fireMat.opacity = this.activeThermalFire ? 0.82 : 0.0;
            this.fireLight.intensity = this.activeThermalFire ? 5.0 : 0.0;
        }
    }

    focusPresetCamera(station) {
        if (!this.controls) return;
        const stations = {
            overview:     { pos: [2, 31, 56],    tgt: [0, 3.0, -1] },
            inlet:        { pos: [-35, 9, 12],   tgt: [-35, 1.5, -1] },
            equalization: { pos: [-22, 11, 13],  tgt: [-22, 2.2, -3.5] },
            clarifier:    { pos: [-8.2, 12, 14], tgt: [-8.2, 2.2, -3.5] },
            thickener:    { pos: [0.8, 11, 13],  tgt: [0.8, 2.5, -3.5] },
            dewatering:   { pos: [10.8, 10, 13], tgt: [10.8, 3.8, -3.2] },
            storage:      { pos: [29, 15, 19],   tgt: [28, 2.2, -2] },
            worker:       { pos: [-6, 5.5, 18],  tgt: [-6, 1.4, 9.6] }
        };
        const s = stations[station] || stations.overview;
        this.camera.position.set(...s.pos);
        this.controls.target.set(...s.tgt);
        this.controls.update();
    }

    _updateProjectedPins() {
        if (!this.pinLayer || !this.showLabels) return;
        const w = this.container.clientWidth;
        const h = this.container.clientHeight;
        const tmp = new THREE.Vector3();

        this.pinItems.forEach(item => {
            tmp.copy(item.worldPos).project(this.camera);
            if (tmp.z > 1.0) {
                item.el.style.display = 'none';
                return;
            }
            const x = (tmp.x * 0.5 + 0.5) * w;
            const y = (-tmp.y * 0.5 + 0.5) * h;
            if (x < 10 || x > w - 10 || y < 10 || y > h - 10) {
                item.el.style.display = 'none';
            } else {
                item.el.style.display = 'block';
                item.el.style.left = `${x}px`;
                item.el.style.top = `${y}px`;
            }
        });
    }

    _bindEvents() {
        this.raycaster = new THREE.Raycaster();
        this.pointer = new THREE.Vector2();

        this.renderer.domElement.addEventListener('click', (ev) => {
            const rect = this.renderer.domElement.getBoundingClientRect();
            this.pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
            this.pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
            this.raycaster.setFromCamera(this.pointer, this.camera);
            const hits = this.raycaster.intersectObjects(this.clickableMeshes, false);
            if (hits.length > 0 && hits[0].object.userData?.nodeData) {
                this.onSelectNode(hits[0].object.userData.nodeData);
            }
        });

        this.renderer.domElement.addEventListener('pointermove', (ev) => {
            if (!this.hoverInfoEnabled) {
                this._hideHoverCard();
                return;
            }
            const rect = this.renderer.domElement.getBoundingClientRect();
            this.pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
            this.pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
            this.raycaster.setFromCamera(this.pointer, this.camera);
            const hits = this.raycaster.intersectObjects(this.clickableMeshes, false);
            if (hits.length > 0 && hits[0].object.userData?.nodeData) {
                const hitObj = hits[0].object;
                this.renderer.domElement.style.cursor = 'pointer';
                this._showHoverCard(hitObj.userData, ev.clientX - rect.left, ev.clientY - rect.top, rect.width, rect.height);
            } else {
                this.renderer.domElement.style.cursor = 'grab';
                this._hideHoverCard();
            }
        });

        this.renderer.domElement.addEventListener('pointerleave', () => {
            this._hideHoverCard();
        });

        window.addEventListener('resize', () => {
            if (!this.container || !this.renderer) return;
            const w = this.container.clientWidth || 800;
            const h = this.container.clientHeight || 540;
            this.camera.aspect = w / h;
            this.camera.updateProjectionMatrix();
            this.renderer.setSize(w, h);
        });
    }

    _hideHoverCard() {
        if (this.hoverCardEl) this.hoverCardEl.style.display = 'none';
        if (this.hoverRing) this.hoverRing.visible = false;
    }

    _showHoverCard(uData, px, py, stageW, stageH) {
        const node = uData.nodeData;
        if (!node) return;
        const esc = (s) => String(s ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));

        // Resolve live telemetry (or live timeline bay state for storage sheds)
        let ht = node.hover_telemetry || {};
        let dynStatus = node.status || 'HEALTHY';
        if (String(node.node_id || '').startsWith('bay_')) {
            const kf = (this.data?.keyframes || [])[this.currentFrameIdx] || {};
            const bayMeta = (this.data?.storage_bays || []).find(b => `bay_${b.area_code}` === node.node_id);
            const bayKf = (kf.bays || []).find(b => b.area_code === node.tag);
            const massKg = bayKf ? bayKf.projected_kg : (bayMeta?.base_quantity_kg || 0);
            const capKg = bayMeta?.capacity_kg || 40000;
            const util = bayKf ? bayKf.utilization_pct : (bayMeta?.base_utilization_pct || 0);
            const age = bayKf ? bayKf.oldest_batch_days : (bayMeta?.base_oldest_days || 0);
            const lim = bayMeta?.max_days_limit || 90;
            if (util >= 100 || (bayKf && bayKf.rule8_90d_breach)) dynStatus = 'CRITICAL';
            else if (util >= 80 || (bayMeta && !bayMeta.is_covered)) dynStatus = 'WARNING';
            else dynStatus = 'HEALTHY';
            ht = {
                volume_held_l: Math.round(massKg * 0.92),
                design_capacity_l: Math.round(capKg * 0.92),
                fill_pct: util,
                intake_l_hr: Math.round((kf.daily_cake_kg || 0) / 24),
                outtake_l_hr: (bayKf && bayKf.auto_trucks_dispatched) ? Math.round((bayKf.auto_trucks_dispatched * 8500) / 24) : 0,
                solids_pct: kf.cake_ds_pct || 29.5,
                equipment_state: `${bayMeta?.is_covered ? 'COVERED SHED' : 'OPEN BAY'} • Age ${age}/${lim}d`,
                alert_note: (bayKf && bayKf.leachate_level > 0.25) ? `Bund leachate seepage risk ${Math.round(bayKf.leachate_level * 100)}%` : 'Cake containment normal'
            };
        }

        if (this.hoverRing && uData.centerWorld) {
            this.hoverRing.visible = true;
            this.hoverRing.position.set(uData.centerWorld[0], 0.24, uData.centerWorld[1]);
            const sc = (uData.hoverRadius || 3.2) / 2.85;
            this.hoverRing.scale.set(sc, sc, 1);
            this.hoverRingMat.color.setHex(dynStatus === 'CRITICAL' ? 0xef4444 : (dynStatus === 'WARNING' ? 0xf59e0b : 0x34d399));
        }

        if (!this.hoverCardEl) return;
        const badgeCls = dynStatus === 'CRITICAL' ? 'bg-danger' : (dynStatus === 'WARNING' ? 'bg-warning text-dark' : 'bg-success');
        const fillBarCls = (ht.fill_pct || 0) >= 95 ? 'bg-danger' : ((ht.fill_pct || 0) >= 80 ? 'bg-warning' : 'bg-success');
        const hasVol = ht.volume_held_l !== undefined;

        this.hoverCardEl.className = `twin-hover-card ${dynStatus === 'CRITICAL' ? 'hover-crit' : (dynStatus === 'WARNING' ? 'hover-warn' : '')}`;
        this.hoverCardEl.innerHTML = `
            <div class="d-flex justify-content-between align-items-center mb-1">
                <span class="font-mono fw-bold text-brand">${esc(node.tag)}</span>
                <span class="badge ${badgeCls}" style="font-size:0.62rem;">${esc(dynStatus)}</span>
            </div>
            <div class="fw-bold text-white mb-1">${esc(node.title)}</div>
            <div class="font-mono text-secondary-light mb-2" style="font-size:0.66rem;">${esc(ht.equipment_state || node.stage)}</div>
            ${hasVol ? `
                <div class="d-flex justify-content-between font-mono mb-1">
                    <span class="text-secondary-light">Sludge Held:</span>
                    <strong class="text-white">${Number(ht.volume_held_l).toLocaleString()} L (${ht.fill_pct}%)</strong>
                </div>
                <div class="progress mb-2" style="height:4px; background:#1e293b;">
                    <div class="progress-bar ${fillBarCls}" style="width:${Math.min(100, ht.fill_pct || 0)}%;"></div>
                </div>
                <div class="d-flex justify-content-between font-mono">
                    <span class="text-secondary-light">Intake Rate:</span>
                    <strong class="text-info">${Number(ht.intake_l_hr || 0).toLocaleString()} L/hr</strong>
                </div>
                <div class="d-flex justify-content-between font-mono">
                    <span class="text-secondary-light">Outtake Rate:</span>
                    <strong class="text-brand">${Number(ht.outtake_l_hr || 0).toLocaleString()} L/hr</strong>
                </div>
                <div class="d-flex justify-content-between font-mono mb-1">
                    <span class="text-secondary-light">Solids Conc.:</span>
                    <strong class="text-white">${esc(ht.solids_pct)}% TS/DS</strong>
                </div>
            ` : ''}
            ${ht.alert_note ? `<div class="mt-1 pt-1 border-top border-secondary border-opacity-25 text-secondary-light" style="font-size:0.67rem;">${esc(ht.alert_note)}</div>` : ''}
        `;

        const cardW = 282, cardH = 210;
        const left = Math.min(Math.max(10, px + 18), Math.max(10, stageW - cardW));
        const top = Math.min(Math.max(10, py + 14), Math.max(10, stageH - cardH));
        this.hoverCardEl.style.left = `${left}px`;
        this.hoverCardEl.style.top = `${top}px`;
        this.hoverCardEl.style.display = 'block';
    }

    _animate() {
        requestAnimationFrame(() => this._animate());
        const dt = this.clock.getDelta();
        const elapsed = this.clock.getElapsedTime();

        if (this.isPlaying) {
            this.playTimer += dt;
            if (this.playTimer > 1.75) {
                this.playTimer = 0;
                const nextIdx = (this.currentFrameIdx + 1) % (this.data?.keyframes?.length || 1);
                this.setTimeFrameIndex(nextIdx);
                if (this.onFrameChange) this.onFrameChange(nextIdx);
            }
        }

        // Mechanical Equipment Kinematics (respects Grid Blackout & Individual Unit Faults)
        if (!this.activePowerOutage) {
            if (this.barRake) this.barRake.position.y = ((elapsed * 0.7) % 2.2) - 1.1;
            if (!this.activeMixerFailed) {
                if (this.flashImpeller) this.flashImpeller.rotation.y = elapsed * 14.0;
                if (this.flocPaddle) this.flocPaddle.rotation.y = elapsed * 1.4;
            }
            if (this.clarifierBridge && !this.activeClarifierFailed) this.clarifierBridge.rotation.y = elapsed * 0.22;
            if (this.thickenerRake && !this.activeThickenerFailed) this.thickenerRake.rotation.y = -elapsed * 0.18;
            if (this.craneBridge) this.craneBridge.position.x = Math.sin(elapsed * 0.35) * 3.2;

            if (!this.activePressFailed) {
                (this.pressMovingParts || []).forEach(part => {
                    if (part.mode === 'spin') {
                        part.mesh.rotation.x = elapsed * 7.0;
                    } else if (part.mode === 'squeeze') {
                        const sq = Math.sin(elapsed * 1.6) * 0.055 * (part.idx - 6.5);
                        part.mesh.position.x = part.baseX - sq;
                    }
                });
            }
        }

        // Dynamic Rising 3D Floodwater Surface & Ripples
        this.currentFloodLevel += (this.targetFloodLevel - this.currentFloodLevel) * Math.min(1.0, dt * 2.8);
        if (this.floodWater && this.floodBasePos) {
            if (this.currentFloodLevel > 0.03) {
                this.floodWater.visible = true;
                this.floodWater.position.y = this.currentFloodLevel;
                this.floodMat.opacity = Math.min(0.84, 0.42 + this.currentFloodLevel * 0.24);
                const wPos = this.floodWater.geometry.attributes.position;
                const arr = wPos.array;
                for (let i = 0; i < wPos.count; i++) {
                    const bx = this.floodBasePos[i * 3];
                    const by = this.floodBasePos[i * 3 + 1];
                    arr[i * 3 + 2] = Math.sin(bx * 0.24 + elapsed * 2.2) * 0.07 + Math.cos(by * 0.22 + elapsed * 1.6) * 0.05;
                }
                wPos.needsUpdate = true;
            } else {
                this.floodWater.visible = false;
            }
        }

        // Patrol Worker (evacuates onto elevated mezzanine stairs during flood >= 0.6m) & Form 10 Truck
        if (this.workerGroup) {
            if (this.currentFloodLevel >= 0.6) {
                this.workerGroup.position.set(5.3, 1.95, -2.4);
            } else {
                this.workerGroup.position.y = 0.18;
                this.workerGroup.position.z = 9.6;
                this.workerGroup.position.x = -8 + Math.sin(elapsed * 0.45) * 8.0;
            }
        }
        const kf = (this.data?.keyframes || [])[this.currentFrameIdx] || {};
        const anyCritical = (kf.disturbed_h2s_ppm || 0) >= 100 || this.targetFloodLevel >= 0.4 || this.activePowerOutage || this.activePipeBurst || this.activeThermalFire || this.activeOverloaded || this.activeMixerFailed || this.activePolymerFailed;
        if (this.hazardBeaconMat) {
            if (anyCritical) {
                const strobe = 0.45 + 0.55 * Math.abs(Math.sin(elapsed * 6.5));
                this.hazardBeaconMat.color.setHex(0xef4444);
                this.hazardBeaconMat.emissive.setHex(0xef4444);
                this.hazardBeaconMat.emissiveIntensity = 0.6 + strobe * 1.4;
            } else {
                this.hazardBeaconMat.color.setHex(0x10b981);
                this.hazardBeaconMat.emissive.setHex(0x10b981);
                this.hazardBeaconMat.emissiveIntensity = 0.4;
            }
        }
        if (this.truckGroup) {
            if (kf.truck_active && !this.activePowerOutage && this.currentFloodLevel < 0.9) {
                this.truckGroup.position.x = ((elapsed * 6.5) % 78) - 36;
            } else {
                this.truckGroup.position.x = 12.0;
            }
        }

        // Pipe & Conveyor Flow Sprites + EQ Bubbles (halted during Power Blackout; speed scales with flow_mult)
        if (this.flowPoints && !this.activePowerOutage) {
            const pArr = this.flowPoints.geometry.attributes.position.array;
            const vTmp = new THREE.Vector3();
            const speedMult = Math.max(0.35, Math.min(3.5, this.activeFlowMult || 1.0));
            this.flowParticles.forEach((fp, i) => {
                fp.t = (fp.t + dt * speedMult * (fp.kind === 'bubble' ? 0.55 : 0.34)) % 1.0;
                if (fp.kind === 'sludge_pipe' && this.sludgeCurve1 && this.sludgeCurve2) {
                    const curve = (i % 2 === 0) ? this.sludgeCurve1 : this.sludgeCurve2;
                    curve.getPointAt(fp.t, vTmp);
                    pArr[i * 3] = vTmp.x; pArr[i * 3 + 1] = vTmp.y; pArr[i * 3 + 2] = vTmp.z;
                } else if (fp.kind === 'filtrate_pipe' && this.filtrateCurve && !this.activePressFailed) {
                    this.filtrateCurve.getPointAt(fp.t, vTmp);
                    pArr[i * 3] = vTmp.x; pArr[i * 3 + 1] = vTmp.y; pArr[i * 3 + 2] = vTmp.z;
                } else if (fp.kind === 'conveyor_cake' && !this.activePressFailed) {
                    // Mezzanine conveyor (10.8 -> 24.5)
                    pArr[i * 3] = 9.5 + fp.t * 14.5;
                    pArr[i * 3 + 1] = 1.4 + fp.t * 2.3;
                    pArr[i * 3 + 2] = -3.2 - fp.t * 2.2;
                } else {
                    // Rising coarse air bubbles inside Equalization Tank
                    pArr[i * 3] = fp.bx;
                    pArr[i * 3 + 1] = 0.4 + fp.t * 2.45;
                    pArr[i * 3 + 2] = fp.bz;
                }
            });
            this.flowPoints.geometry.attributes.position.needsUpdate = true;
        }

        // Soft Volumetric H2S Gas Clouds
        if (this.gasPoints && this.gasMat.opacity > 0.01) {
            const gArr = this.gasPoints.geometry.attributes.position.array;
            this.gasSeeds.forEach((s, i) => {
                const life = (s.phase + elapsed * 0.22) % 1.0;
                gArr[i * 3] = s.ox + Math.sin(life * 4.5 + i) * 1.4 + life * s.spread;
                gArr[i * 3 + 1] = 0.8 + life * 6.8;
                gArr[i * 3 + 2] = s.oz + Math.cos(life * 4.0 + i) * 1.4;
            });
            this.gasPoints.geometry.attributes.position.needsUpdate = true;
        }

        // Monsoon Rain
        if (this.rainPoints && this.rainMat.opacity > 0.01) {
            const rArr = this.rainPoints.geometry.attributes.position.array;
            for (let i = 0; i < rArr.length / 3; i++) {
                rArr[i * 3 + 1] -= dt * 28.0;
                if (rArr[i * 3 + 1] < 0.2) rArr[i * 3 + 1] = 32.0;
            }
            this.rainPoints.geometry.attributes.position.needsUpdate = true;
        }

        // Pipe Burst Sludge Jet Spray
        if (this.burstPoints && this.burstMat && this.burstMat.opacity > 0.01) {
            const bArr = this.burstPoints.geometry.attributes.position.array;
            this.burstSeeds.forEach((s, i) => {
                const life = (s.phase + elapsed * 1.15) % 1.0;
                bArr[i * 3] = 5.2 + s.vx * life;
                bArr[i * 3 + 1] = Math.max(0.2, 4.6 - 4.4 * life * life);
                bArr[i * 3 + 2] = -0.3 + s.vz * life;
            });
            this.burstPoints.geometry.attributes.position.needsUpdate = true;
        }

        // HTC Reactor Thermal Fire Plume
        if (this.firePoints && this.fireMat && this.fireMat.opacity > 0.01) {
            const fiArr = this.firePoints.geometry.attributes.position.array;
            this.fireSeeds.forEach((s, i) => {
                const life = (s.phase + elapsed * 0.75) % 1.0;
                fiArr[i * 3] = 17.5 + Math.sin(life * 6.0 + i) * 0.7 + s.spread * life;
                fiArr[i * 3 + 1] = 4.6 + life * 5.8;
                fiArr[i * 3 + 2] = -10.2 + Math.cos(life * 5.0 + i) * 0.7;
            });
            this.firePoints.geometry.attributes.position.needsUpdate = true;
            if (this.fireLight) this.fireLight.intensity = 4.0 + Math.sin(elapsed * 18.0) * 1.8;
        }

        // Hydraulic Capacity Overload Rim Overflow Foam Spray
        if (this.overloadSprayPoints && this.overloadSprayMat && this.overloadSprayMat.opacity > 0.01) {
            const oArr = this.overloadSprayPoints.geometry.attributes.position.array;
            this.overloadSeeds.forEach((s, i) => {
                const life = (s.phase + elapsed * 0.95) % 1.0;
                oArr[i * 3] = s.ox + s.nx * life * 1.15;
                oArr[i * 3 + 1] = Math.max(0.2, s.topY - 3.1 * life * life);
                oArr[i * 3 + 2] = s.oz + s.nz * life * 1.15;
            });
            this.overloadSprayPoints.geometry.attributes.position.needsUpdate = true;
        }

        if (this.hoverRing && this.hoverRing.visible) {
            this.hoverRingMat.opacity = 0.55 + 0.35 * Math.sin(elapsed * 5.0);
        }

        this.controls.update();
        this._updateProjectedPins();
        this.renderer.render(this.scene, this.camera);
    }

    _render2DFallback() {
        this.container.innerHTML = `
            <div class="d-flex flex-column align-items-center justify-content-center h-100 text-white p-4 text-center">
                <i class="bi bi-boxes fs-2 text-brand mb-2"></i>
                <h6 class="fw-bold text-white">Verified 10-Stage Plant Digital Twin (Safe Mode)</h6>
                <p class="text-xs text-secondary-light mb-0">Hardware WebGL disabled on this client — all predictive Time-Machine telemetry &amp; unit faceplates remain interactive.</p>
            </div>`;
    }
}
