"""3D animated Three.js hero shield scene with CSS WebGL/mobile fallback for the Login page."""

from __future__ import annotations

import streamlit.components.v1 as components


def render_login_3d_scene() -> None:
    """Render full-height 3D animated Three.js shield & orbiting cards with crisp fallback."""
    html_code = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
      * { box-sizing: border-box; margin: 0; padding: 0; }
      html, body {
        width: 100%;
        height: 100vh;
        overflow: hidden;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background: radial-gradient(circle at 38% 42%, rgba(99, 102, 241, 0.22) 0%, rgba(11, 15, 25, 0) 58%),
                    linear-gradient(145deg, #0B0F19 0%, #1E1B4B 100%);
        color: #F1F5F9;
      }
      #scene-wrap {
        position: relative;
        width: 100%;
        height: 100%;
      }
      canvas {
        display: block;
        width: 100%;
        height: 100%;
      }
      .overlay-brand {
        position: absolute;
        top: 28px;
        left: 32px;
        z-index: 3;
        pointer-events: none;
      }
      .brand-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 6px 12px;
        border-radius: 999px;
        background: rgba(17, 24, 39, 0.72);
        border: 1px solid rgba(255, 255, 255, 0.10);
        font-size: 12px;
        font-weight: 600;
        color: #F1F5F9;
        backdrop-filter: blur(8px);
      }
      .overlay-caption {
        position: absolute;
        bottom: 32px;
        left: 32px;
        right: 32px;
        z-index: 3;
        pointer-events: none;
      }
      .overlay-caption h2 {
        font-size: 24px;
        font-weight: 600;
        letter-spacing: -0.02em;
        margin-bottom: 6px;
        color: #F8FAFC;
      }
      .overlay-caption p {
        font-size: 13px;
        color: #94A3B8;
        max-width: 440px;
        line-height: 1.5;
      }

      /* CSS-only fallback shield (visible immediately before WebGL init & on mobile/no-WebGL) */
      #css-fallback {
        position: absolute;
        inset: 0;
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1;
        transition: opacity 320ms ease;
      }
      .fallback-ring {
        position: relative;
        width: 170px;
        height: 196px;
        border-radius: 28px;
        background: rgba(17, 24, 39, 0.65);
        border: 1px solid rgba(99, 102, 241, 0.45);
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.45);
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        animation: dsFloatShield 4s ease-in-out infinite;
      }
      .fallback-scan {
        position: absolute;
        left: 0;
        right: 0;
        height: 2px;
        background: linear-gradient(90deg, transparent, #38BDF8, #6366F1, transparent);
        animation: dsFallbackScan 2.4s ease-in-out infinite;
      }
      @keyframes dsFloatShield {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-10px); }
      }
      @keyframes dsFallbackScan {
        0%, 100% { top: 14%; opacity: 0.4; }
        50% { top: 84%; opacity: 1; }
      }
      @media (prefers-reduced-motion: reduce) {
        .fallback-ring, .fallback-scan { animation: none !important; }
      }
    </style>
    </head>
    <body>
      <div id="scene-wrap">
        <div class="overlay-brand">
          <div class="brand-pill">
            <span style="width:8px;height:8px;border-radius:99px;background:#10B981;display:inline-block;"></span>
            DocuShield AI &middot; Defensive Forensics Engine
          </div>
        </div>

        <div id="css-fallback">
          <div class="fallback-ring">
            <div class="fallback-scan"></div>
            <svg width="78" height="78" viewBox="0 0 24 24" fill="none" stroke="#6366F1" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" fill="rgba(99,102,241,0.14)"/>
              <path d="m9 12 2 2 4-4" stroke="#38BDF8" stroke-width="2"/>
            </svg>
          </div>
        </div>

        <canvas id="gl-canvas"></canvas>

        <div class="overlay-caption">
          <h2>Multi-Layer Document Authenticity</h2>
          <p>Pixel ELA forensics, copy-move inspection, deterministic tax &amp; checksum verification, and PII-masked audit logging.</p>
        </div>
      </div>

      <script src="https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js" defer></script>
      <script>
        window.addEventListener('load', function () {
          var isSmall = window.innerWidth < 768;
          var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          if (isSmall || typeof window.THREE === 'undefined') {
            return; // Keep CSS animated shield cleanly
          }

          var canvas = document.getElementById('gl-canvas');
          var glTest = null;
          try {
            glTest = canvas.getContext('webgl2') || canvas.getContext('webgl');
          } catch (e) {}
          if (!glTest) {
            return;
          }

          var THREE = window.THREE;
          var wrap = document.getElementById('scene-wrap');
          var w = wrap.clientWidth || 720;
          var h = wrap.clientHeight || 680;

          var renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
          renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
          renderer.setSize(w, h, false);

          var scene = new THREE.Scene();
          var camera = new THREE.PerspectiveCamera(42, w / h, 0.1, 100);
          camera.position.set(0, 0, 7.2);

          // Subtle Lighting (no neon overglow)
          scene.add(new THREE.AmbientLight(0xdbeafe, 0.65));
          var rimPrimary = new THREE.PointLight(0x6366f1, 4.2, 18);
          rimPrimary.position.set(2.8, 2.2, 3.2);
          scene.add(rimPrimary);
          var rimCyan = new THREE.PointLight(0x38bdf8, 2.6, 16);
          rimCyan.position.set(-3.0, -1.6, 2.8);
          scene.add(rimCyan);

          // 1. Central Extruded 3D Shield
          var shieldShape = new THREE.Shape();
          shieldShape.moveTo(0, 1.45);
          shieldShape.bezierCurveTo(0.8, 1.38, 1.15, 1.12, 1.15, 1.12);
          shieldShape.lineTo(1.12, 0.05);
          shieldShape.bezierCurveTo(1.08, -0.82, 0.42, -1.35, 0, -1.62);
          shieldShape.bezierCurveTo(-0.42, -1.35, -1.08, -0.82, -1.12, 0.05);
          shieldShape.lineTo(-1.15, 1.12);
          shieldShape.bezierCurveTo(-1.15, 1.12, -0.8, 1.38, 0, 1.45);

          var shieldGeo = new THREE.ExtrudeGeometry(shieldShape, {
            depth: 0.24,
            bevelEnabled: true,
            bevelThickness: 0.07,
            bevelSize: 0.06,
            bevelSegments: 3
          });
          shieldGeo.center();

          var shieldMat = new THREE.MeshPhysicalMaterial({
            color: 0x1e293b,
            metalness: 0.55,
            roughness: 0.22,
            transmission: 0.25,
            transparent: true,
            opacity: 0.94,
            emissive: 0x312e81,
            emissiveIntensity: 0.35
          });
          var shieldGroup = new THREE.Group();
          var shieldMesh = new THREE.Mesh(shieldGeo, shieldMat);
          shieldGroup.add(shieldMesh);

          // Indigo wireframe rim on shield
          var edgesGeo = new THREE.EdgesGeometry(shieldGeo, 28);
          var edgesMat = new THREE.LineBasicMaterial({ color: 0x818cf8, transparent: true, opacity: 0.5 });
          shieldGroup.add(new THREE.LineSegments(edgesGeo, edgesMat));

          // Sweeping horizontal scan beam plane across shield
          var beamGeo = new THREE.PlaneGeometry(2.7, 0.055);
          var beamMat = new THREE.MeshBasicMaterial({
            color: 0x38bdf8,
            transparent: true,
            opacity: 0.85,
            side: THREE.DoubleSide
          });
          var scanBeam = new THREE.Mesh(beamGeo, beamMat);
          scanBeam.position.z = 0.26;
          shieldGroup.add(scanBeam);
          scene.add(shieldGroup);

          // 2. 4 Translucent Floating Document Cards
          var cardGeo = new THREE.PlaneGeometry(0.95, 1.24);
          var cardMat = new THREE.MeshBasicMaterial({
            color: 0x6366f1,
            transparent: true,
            opacity: 0.14,
            side: THREE.DoubleSide
          });
          var cardEdgeGeo = new THREE.EdgesGeometry(cardGeo);
          var cardEdgeMat = new THREE.LineBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.35 });

          var cardAnchors = [
            { x: -2.4, y: 1.15, z: -1.1, rx: 0.15, ry: 0.32, sp: 0.7 },
            { x: 2.35, y: 0.95, z: -0.9, rx: -0.1, ry: -0.35, sp: 0.9 },
            { x: -2.15, y: -1.2, z: -0.8, rx: -0.14, ry: 0.28, sp: 0.8 },
            { x: 2.1, y: -1.15, z: -1.25, rx: 0.12, ry: -0.25, sp: 0.6 }
          ];
          var cards = cardAnchors.map(function (cfg) {
            var grp = new THREE.Group();
            grp.add(new THREE.Mesh(cardGeo, cardMat));
            grp.add(new THREE.LineSegments(cardEdgeGeo, cardEdgeMat));
            grp.position.set(cfg.x, cfg.y, cfg.z);
            grp.rotation.set(cfg.rx, cfg.ry, 0);
            scene.add(grp);
            return { grp: grp, cfg: cfg };
          });

          // 3. 180 Small Drifting Particles + Faint Connecting Lines
          var P_COUNT = 180;
          var posArr = new Float32Array(P_COUNT * 3);
          var velArr = [];
          for (var i = 0; i < P_COUNT; i++) {
            posArr[i * 3] = (Math.random() - 0.5) * 11;
            posArr[i * 3 + 1] = (Math.random() - 0.5) * 8;
            posArr[i * 3 + 2] = -0.6 - Math.random() * 4.5;
            velArr.push({
              vx: (Math.random() - 0.5) * 0.004,
              vy: (Math.random() - 0.5) * 0.004
            });
          }
          var ptGeo = new THREE.BufferGeometry();
          ptGeo.setAttribute('position', new THREE.BufferAttribute(posArr, 3));
          var ptMat = new THREE.PointsMaterial({ color: 0x94a3b8, size: 0.045, transparent: true, opacity: 0.55 });
          scene.add(new THREE.Points(ptGeo, ptMat));

          // Sparse connection segments among first 90 particles for crisp low CPU cost
          var maxSegs = 240;
          var linePos = new Float32Array(maxSegs * 6);
          var lineGeo = new THREE.BufferGeometry();
          lineGeo.setAttribute('position', new THREE.BufferAttribute(linePos, 3));
          lineGeo.setDrawRange(0, 0);
          var lineMat = new THREE.LineBasicMaterial({ color: 0x6366f1, transparent: true, opacity: 0.16 });
          scene.add(new THREE.LineSegments(lineGeo, lineMat));

          // Hide CSS fallback smoothly now WebGL scene is active
          var fb = document.getElementById('css-fallback');
          if (fb) fb.style.opacity = '0';

          // Mouse Parallax
          var targetMouseX = 0, targetMouseY = 0;
          wrap.addEventListener('mousemove', function (e) {
            var rect = wrap.getBoundingClientRect();
            targetMouseX = ((e.clientX - rect.left) / rect.width - 0.5) * 0.7;
            targetMouseY = ((e.clientY - rect.top) / rect.height - 0.5) * 0.5;
          });

          function onResize() {
            var nw = wrap.clientWidth || 720;
            var nh = wrap.clientHeight || 680;
            camera.aspect = nw / nh;
            camera.updateProjectionMatrix();
            renderer.setSize(nw, nh, false);
          }
          window.addEventListener('resize', onResize);

          // Static single-frame render if reduced-motion enabled
          if (reduced) {
            renderer.render(scene, camera);
            return;
          }

          var rafId = null;
          var paused = false;
          var t = 0;

          function animate() {
            if (paused) return;
            rafId = requestAnimationFrame(animate);
            t += 0.016;

            shieldGroup.rotation.y = Math.sin(t * 0.55) * 0.28 + targetMouseX * 0.35;
            shieldGroup.position.y = Math.sin(t * 1.1) * 0.14;
            scanBeam.position.y = Math.sin(t * 1.8) * 1.15;

            for (var c = 0; c < cards.length; c++) {
              var item = cards[c];
              item.grp.position.y = item.cfg.y + Math.sin(t * item.cfg.sp + c) * 0.16;
              item.grp.rotation.y = item.cfg.ry + Math.sin(t * 0.45 + c) * 0.12;
            }

            // Update drifting particles & connecting lines
            var posAttr = ptGeo.attributes.position;
            for (var p = 0; p < P_COUNT; p++) {
              var px = posArr[p * 3] + velArr[p].vx;
              var py = posArr[p * 3 + 1] + velArr[p].vy;
              if (px > 5.5) px = -5.5; else if (px < -5.5) px = 5.5;
              if (py > 4.0) py = -4.0; else if (py < -4.0) py = 4.0;
              posArr[p * 3] = px;
              posArr[p * 3 + 1] = py;
            }
            posAttr.needsUpdate = true;

            var segIdx = 0;
            var checkN = 75;
            for (var a = 0; a < checkN && segIdx < maxSegs; a++) {
              for (var b = a + 1; b < checkN && segIdx < maxSegs; b++) {
                var dx = posArr[a * 3] - posArr[b * 3];
                var dy = posArr[a * 3 + 1] - posArr[b * 3 + 1];
                var dz = posArr[a * 3 + 2] - posArr[b * 3 + 2];
                if (dx * dx + dy * dy + dz * dz < 1.85) {
                  var off = segIdx * 6;
                  linePos[off] = posArr[a * 3];
                  linePos[off + 1] = posArr[a * 3 + 1];
                  linePos[off + 2] = posArr[a * 3 + 2];
                  linePos[off + 3] = posArr[b * 3];
                  linePos[off + 4] = posArr[b * 3 + 1];
                  linePos[off + 5] = posArr[b * 3 + 2];
                  segIdx++;
                }
              }
            }
            lineGeo.attributes.position.needsUpdate = true;
            lineGeo.setDrawRange(0, segIdx * 2);

            camera.position.x += (targetMouseX - camera.position.x) * 0.04;
            camera.position.y += (-targetMouseY - camera.position.y) * 0.04;
            camera.lookAt(0, 0, 0);

            renderer.render(scene, camera);
          }

          document.addEventListener('visibilitychange', function () {
            if (document.hidden) {
              paused = true;
              if (rafId) cancelAnimationFrame(rafId);
            } else {
              paused = false;
              animate();
            }
          });

          window.addEventListener('beforeunload', function () {
            if (rafId) cancelAnimationFrame(rafId);
            shieldGeo.dispose();
            shieldMat.dispose();
            edgesGeo.dispose();
            edgesMat.dispose();
            beamGeo.dispose();
            beamMat.dispose();
            cardGeo.dispose();
            cardMat.dispose();
            cardEdgeGeo.dispose();
            cardEdgeMat.dispose();
            ptGeo.dispose();
            ptMat.dispose();
            lineGeo.dispose();
            lineMat.dispose();
            renderer.dispose();
          });

          animate();
        });
      </script>
    </body>
    </html>
    """
    components.html(html_code, height=690, scrolling=False)
