"use strict";
(function(){
  const canvas = document.createElement("canvas");
  canvas.id = "bg-graph";
  document.body.prepend(canvas);
  const ctx = canvas.getContext("2d");
  let W, H, dpr;
  const NODES = [];
  const NODE_COUNT = 80;
  const CONNECT_DIST = 160;
  const MOUSE = {x: -9999, y: -9999};

  function resize(){
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth; H = window.innerHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    canvas.style.width = W + "px"; canvas.style.height = H + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function init(){
    resize();
    NODES.length = 0;
    for(let i = 0; i < NODE_COUNT; i++){
      NODES.push({
        x: Math.random() * W,
        y: Math.random() * H,
        vx: (Math.random() - 0.5) * 0.3,
        vy: (Math.random() - 0.5) * 0.3,
        r: Math.random() * 1.5 + 0.5,
        pulse: Math.random() * Math.PI * 2
      });
    }
  }

  function draw(t){
    ctx.clearRect(0, 0, W, H);
    const time = t * 0.001;

    for(const n of NODES){
      n.x += n.vx; n.y += n.vy;
      if(n.x < 0 || n.x > W) n.vx *= -1;
      if(n.y < 0 || n.y > H) n.vy *= -1;
      n.x = Math.max(0, Math.min(W, n.x));
      n.y = Math.max(0, Math.min(H, n.y));
    }

    // connections
    for(let i = 0; i < NODES.length; i++){
      for(let j = i + 1; j < NODES.length; j++){
        const a = NODES[i], b = NODES[j];
        const dx = a.x - b.x, dy = a.y - b.y;
        const dist = Math.sqrt(dx*dx + dy*dy);
        if(dist < CONNECT_DIST){
          const alpha = (1 - dist / CONNECT_DIST) * 0.12;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
          ctx.strokeStyle = "rgba(127,211,194," + alpha + ")";
          ctx.lineWidth = 0.5;
          ctx.stroke();
        }
      }
    }

    // mouse connections
    for(const n of NODES){
      const dx = n.x - MOUSE.x, dy = n.y - MOUSE.y;
      const dist = Math.sqrt(dx*dx + dy*dy);
      if(dist < CONNECT_DIST * 1.5){
        const alpha = (1 - dist / (CONNECT_DIST * 1.5)) * 0.25;
        ctx.beginPath();
        ctx.moveTo(n.x, n.y); ctx.lineTo(MOUSE.x, MOUSE.y);
        ctx.strokeStyle = "rgba(127,211,194," + alpha + ")";
        ctx.lineWidth = 0.8;
        ctx.stroke();
      }
    }

    // nodes
    for(const n of NODES){
      const glow = 0.3 + 0.2 * Math.sin(time * 1.5 + n.pulse);
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(127,211,194," + glow + ")";
      ctx.fill();
      // glow ring
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r + 2, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(127,211,194," + (glow * 0.3) + ")";
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    requestAnimationFrame(draw);
  }

  window.addEventListener("resize", function(){ resize(); });
  document.addEventListener("mousemove", function(e){ MOUSE.x = e.clientX; MOUSE.y = e.clientY; });
  document.addEventListener("mouseleave", function(){ MOUSE.x = -9999; MOUSE.y = -9999; });

  if(window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  init();
  requestAnimationFrame(draw);
})();
