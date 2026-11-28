/* Family tree layout + SVG renderer with pan / zoom.
 *
 * Each node is a FAMILY (a couple, or a single parent).  Children who never
 * started a family of their own are listed inside their parents' card.
 * Children who did start a family become their own node one level down.
 * Two lineages can meet in one family (e.g. Walter McIntyre + Florence
 * Nieuwenhuis): the husband's side is used for layout and the second line is
 * drawn dashed.
 */
(function () {
  "use strict";

  const SVGNS = "http://www.w3.org/2000/svg";
  const SERIF = 'Georgia, "Iowan Old Style", "Palatino Linotype", "Book Antiqua", "Times New Roman", serif';
  const SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';

  // colors come from style.css (--br-*), so they switch with night mode
  const BRANCH_COLORS = {
    "Ancestors": "var(--br-ancestors)",
    "VanGerpen": "var(--br-vangerpen)",
    "Walter McIntyre": "var(--br-walter)",
    "George McIntyre": "var(--br-george)",
  };

  const measureCtx = document.createElement("canvas").getContext("2d");
  function textWidth(text, size, weight, family) {
    measureCtx.font = `${weight || 400} ${size}px ${family || SERIF}`;
    return measureCtx.measureText(text).width;
  }

  function el(name, attrs, parent) {
    const e = document.createElementNS(SVGNS, name);
    if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function lifespan(p) {
    if (!p) return "";
    if (p.born && p.died) return `${p.born}–${p.died}`;
    if (p.born) return `b. ${p.born}`;
    if (p.died) return `d. ${p.died}`;
    return "";
  }

  /**
   * Build the layout.
   * opts.rootId : when given, only this family and its descendants are drawn
   */
  function buildLayout(data, opts) {
    const byId = data.byId;
    let ids;
    if (opts.rootId) {
      ids = new Set();
      const stack = [opts.rootId];
      while (stack.length) {
        const id = stack.pop();
        if (ids.has(id)) continue;
        ids.add(id);
        (data.childFamilies[id] || []).forEach((c) => stack.push(c.id));
      }
    } else {
      ids = new Set(data.families.map((f) => f.id));
    }

    // parents inside the drawn set
    const parentsIn = {};
    ids.forEach((id) => {
      parentsIn[id] = (id === opts.rootId ? [] : byId[id].parents.filter((p) => ids.has(p.familyId)));
    });
    const primary = {};
    ids.forEach((id) => {
      const ps = parentsIn[id];
      if (!ps.length) return;
      primary[id] = (ps.find((p) => p.role === "husband") || ps[0]).familyId;
    });
    const treeKids = {};
    ids.forEach((id) => (treeKids[id] = []));
    // keep the order the children are listed on the parents' sheet
    ids.forEach((id) => {
      (data.childFamilies[id] || []).forEach((c) => {
        if (ids.has(c.id) && primary[c.id] === id && !treeKids[id].includes(c.id)) treeKids[id].push(c.id);
      });
    });

    // generations: longest path from the top, then roots pulled down to sit
    // just above their highest child.
    const gen = {};
    const order = topo(ids, parentsIn);
    order.forEach((id) => {
      const ps = parentsIn[id];
      gen[id] = ps.length ? Math.max(...ps.map((p) => gen[p.familyId])) + 1 : 0;
    });
    for (let pass = 0; pass < 3; pass++) {
      order.slice().reverse().forEach((id) => {
        if (parentsIn[id].length) return;
        const kids = (data.childFamilies[id] || []).filter((c) => ids.has(c.id));
        if (kids.length) gen[id] = Math.min(...kids.map((c) => gen[c.id])) - 1;
      });
    }
    const minGen = Math.min(...[...ids].map((id) => gen[id]));
    ids.forEach((id) => (gen[id] -= minGen));
    const maxGen = Math.max(...[...ids].map((id) => gen[id]));

    const base = opts.baseFont || 120;
    const ratio = opts.ratio || 0.72;
    const fontFor = (g) => Math.max(base * Math.pow(ratio, g), opts.minFont || 7);

    // ---- measure every card
    const nodes = {};
    ids.forEach((id) => {
      const f = byId[id];
      const g = gen[id];
      const fs = fontFor(g);
      const title = f.title;
      const subParts = [];
      if (f.married) subParts.push(`m. ${f.married}`);
      const spans = [f.husband, f.wife].map(lifespan).filter(Boolean);
      if (spans.length) subParts.push(spans.join(" & "));
      const sub = subParts.join("  ·  ");
      const kids = f.children
        .map((c, i) => ({ c, i }))
        .filter(({ c }) => !(c.familyIds && c.familyIds.some((x) => ids.has(x) || byId[x])));
      const pad = fs * 0.55;
      const subFs = fs * 0.42;
      const kidFs = fs * 0.5;
      const kidLabel = (c) => c.full + (c.born ? `  (${c.born}${c.died ? "–" + c.died : ""})` : "");
      let w = textWidth(title, fs, 700);
      if (sub) w = Math.max(w, textWidth(sub, subFs, 400, SANS));
      kids.forEach(({ c }) => (w = Math.max(w, textWidth(kidLabel(c), kidFs, 400))));
      w += pad * 2;
      let h = pad + fs * 1.05;
      if (sub) h += subFs * 1.5;
      const kidsTop = h + (kids.length ? pad * 0.6 : 0);
      if (kids.length) h = kidsTop + kids.length * kidFs * 1.32 + pad * 0.2;
      h += pad * 0.8;
      nodes[id] = { id, f, g, fs, pad, subFs, kidFs, w, h, title, sub, kids, kidsTop, kidLabel, x: 0, y: 0 };
    });

    // ---- vertical positions per generation
    const levelH = [];
    ids.forEach((id) => {
      const n = nodes[id];
      levelH[n.g] = Math.max(levelH[n.g] || 0, n.h);
    });
    const levelY = [];
    let y = 0;
    for (let g = 0; g <= maxGen; g++) {
      levelY[g] = y;
      y += (levelH[g] || 0) + fontFor(g) * 2.6;
    }
    ids.forEach((id) => (nodes[id].y = levelY[nodes[id].g]));

    // ---- horizontal: tidy tree, children centred under parents.
    // Runs of sibling families that have no families below them are stacked
    // in a column (like a compact org chart) so the tree stays narrow.
    const MAXCOL = opts.maxColumn || 4;
    const gapFor = (n) => Math.max(n.fs * 0.9, 10);
    function unitsFor(id) {
      const kids = treeKids[id];
      const units = [];
      let run = [];
      const flush = () => {
        if (run.length === 1) units.push({ ids: run, col: false });
        else for (let i = 0; i < run.length; i += MAXCOL) units.push({ ids: run.slice(i, i + MAXCOL), col: true });
        run = [];
      };
      kids.forEach((k) => {
        if (!treeKids[k].length && opts.columns !== false) run.push(k);
        else {
          flush();
          units.push({ ids: [k], col: false });
        }
      });
      flush();
      return units;
    }
    function measureSub(id) {
      const n = nodes[id];
      const kids = treeKids[id];
      kids.forEach(measureSub);
      if (!kids.length) {
        n.subW = n.w;
        n.kidsW = 0;
        return;
      }
      n.units = unitsFor(id);
      n.units.forEach((u) => {
        if (u.col) {
          u.indent = Math.max(...u.ids.map((k) => nodes[k].fs)) * 1.1;
          u.w = u.indent + Math.max(...u.ids.map((k) => nodes[k].w));
        } else {
          u.w = nodes[u.ids[0]].subW;
        }
      });
      const gap = Math.max(...kids.map((k) => gapFor(nodes[k])));
      n.kidsW = n.units.reduce((s, u) => s + u.w, 0) + gap * (n.units.length - 1);
      n.gap = gap;
      n.subW = Math.max(n.w, n.kidsW);
    }
    function place(id, left) {
      const n = nodes[id];
      const kids = treeKids[id];
      if (!kids.length) {
        n.x = left + n.subW / 2;
        return;
      }
      let x = left + (n.subW - n.kidsW) / 2;
      const centers = [];
      n.units.forEach((u) => {
        if (u.col) {
          const spine = x + u.indent * 0.45;
          let yy = nodes[u.ids[0]].y;
          u.ids.forEach((k) => {
            const c = nodes[k];
            c.x = x + u.indent + c.w / 2;
            c.y = yy;
            c.spineX = spine;
            yy += c.h + c.fs * 0.7;
          });
          centers.push(spine);
        } else {
          place(u.ids[0], x);
          centers.push(nodes[u.ids[0]].x);
        }
        x += u.w + n.gap;
      });
      const first = centers[0];
      const last = centers[centers.length - 1];
      n.x = Math.min(Math.max((first + last) / 2, left + n.w / 2), left + n.subW - n.w / 2);
    }
    let roots = [...ids].filter((id) => !primary[id]);
    if (opts.rootOrder) {
      const rank = (id) => {
        const i = opts.rootOrder.indexOf(id);
        return i < 0 ? 999 : i;
      };
      roots.sort((a, b) => rank(a) - rank(b));
    }
    let left = 0;
    roots.forEach((r, i) => {
      measureSub(r);
      place(r, left);
      left += nodes[r].subW + base * 1.6;
    });

    // ---- edges
    const edges = [];
    ids.forEach((id) => {
      parentsIn[id].forEach((p) => {
        edges.push({ from: p.familyId, to: id, secondary: p.familyId !== primary[id], child: p.child, role: p.role });
      });
    });

    const xs = Object.values(nodes);
    const bounds = {
      minX: Math.min(...xs.map((n) => n.x - n.w / 2)),
      maxX: Math.max(...xs.map((n) => n.x + n.w / 2)),
      minY: 0,
      maxY: Math.max(...xs.map((n) => n.y + n.h)),
    };
    return { nodes, edges, bounds, levelY, levelH, fontFor, maxGen };
  }

  function topo(ids, parentsIn) {
    const out = [];
    const seen = new Set();
    const visit = (id, depth) => {
      if (seen.has(id) || depth > 200) return;
      parentsIn[id].forEach((p) => visit(p.familyId, depth + 1));
      seen.add(id);
      out.push(id);
    };
    ids.forEach((id) => visit(id, 0));
    return out;
  }

  /**
   * Render into `container`.  Returns a controller.
   */
  function TreeView(container, data, opts) {
    opts = opts || {};
    const layout = buildLayout(data, opts);
    const wrap = document.createElement("div");
    wrap.className = "tree-wrap" + (opts.embedded ? " embedded" : "");
    container.appendChild(wrap);
    const svg = el("svg", { class: "tree-svg", role: "img", "aria-label": "Family tree diagram" }, wrap);
    const root = el("g", {}, svg);
    const defs = el("defs", {}, svg);
    const uid = "t" + Math.random().toString(36).slice(2, 8);   // keeps clip ids unique per tree on the page
    const gEdges = el("g", { class: "edges" }, root);
    const gNodes = el("g", { class: "nodes" }, root);

    // edges
    layout.edges.forEach((e) => {
      const a = layout.nodes[e.from];
      const b = layout.nodes[e.to];
      if (!a || !b) return;
      const x1 = a.x, y1 = a.y + a.h, x2 = b.x, y2 = b.y;
      // lines between families; the dashed second-parent line is a little heavier, with dashes scaled to it
      const sw = Math.max(b.fs * 0.085, 1.5) * (e.secondary ? 1.25 : 1);
      let d;
      if (e.secondary) {
        const my = (y1 + y2) / 2;
        d = `M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}`;
      } else if (b.spineX != null) {
        const top = layout.levelY[b.g];
        const my = top - (top - y1) * 0.45;
        const cy = b.y + Math.min(b.h / 2, b.fs * 1.1);
        d = `M${x1},${y1} V${my} H${b.spineX} V${cy} H${b.x - b.w / 2}`;
      } else {
        const my = y2 - (y2 - y1) * 0.45;
        d = `M${x1},${y1} V${my} H${x2} V${y2}`;
      }
      const attrs = { d, class: "edge" + (e.secondary ? " secondary" : ""), "stroke-width": sw };
      if (e.secondary) attrs["stroke-dasharray"] = `${(sw * 4).toFixed(1)} ${(sw * 2.6).toFixed(1)}`;
      el("path", attrs, gEdges);
    });

    // nodes
    const nodeEls = {};
    Object.values(layout.nodes).forEach((n) => {
      const g = el("g", { class: "node", "data-id": n.id, transform: `translate(${n.x - n.w / 2},${n.y})` }, gNodes);
      if (n.id === opts.currentId) g.classList.add("current");
      const r = n.fs * 0.35;
      const lineColor = (b) => BRANCH_COLORS[b] || "var(--br-other)";
      const lines = n.f.lines && n.f.lines.length ? n.f.lines : [n.f.branch];
      el("rect", { class: "card", width: n.w, height: n.h, rx: r, ry: r, "stroke-width": Math.max(n.fs * 0.04, 1) }, g);
      // branch color bar across the top of the card (Early ancestors, Van Gerpen, Walter, George).
      // A family joining two lines gets half of each color: husband's line on the left, wife's on
      // the right, meeting at a 45° angle.
      const ah = Math.max(n.fs * 0.24, 3.5);
      if (lines.length < 2) {
        el("rect", { class: "accent", width: n.w, height: ah, rx: r * 0.4, style: `fill: ${lineColor(lines[0])}` }, g);
      } else {
        const clipId = `${uid}-bar-${n.id}`;
        el("rect", { width: n.w, height: ah, rx: r * 0.4 }, el("clipPath", { id: clipId }, defs));
        const mid = n.w / 2;
        const top = mid + ah / 2, bottom = mid - ah / 2;              // the joint runs at 45°
        el("polygon", { class: "accent", points: `0,0 ${top + 0.6},0 ${bottom + 0.6},${ah} 0,${ah}`,
          style: `fill: ${lineColor(lines[0])}`, "clip-path": `url(#${clipId})` }, g);
        el("polygon", { class: "accent", points: `${top},0 ${n.w},0 ${n.w},${ah} ${bottom},${ah}`,
          style: `fill: ${lineColor(lines[1])}`, "clip-path": `url(#${clipId})` }, g);
      }
      const t = el("text", { class: "title", x: n.w / 2, y: n.pad + n.fs * 0.82, "font-size": n.fs, "text-anchor": "middle" }, g);
      t.textContent = n.title;
      if (n.sub) {
        const s = el("text", { class: "sub", x: n.w / 2, y: n.pad + n.fs * 1.05 + n.subFs * 1.15, "font-size": n.subFs, "text-anchor": "middle" }, g);
        s.textContent = n.sub;
      }
      // whole card header is the click target for the family page
      const hit = el("rect", { class: "hit", width: n.w, height: n.kids.length ? n.kidsTop : n.h, fill: "transparent" }, g);
      hit.addEventListener("click", (ev) => clickGuard(ev) && opts.onFamily && opts.onFamily(n.id));
      const title = el("title", {}, hit);
      title.textContent = `${n.title} — open family page`;
      if (n.kids.length) {
        el("line", { class: "divider", x1: n.pad, x2: n.w - n.pad, y1: n.kidsTop - n.pad * 0.3, y2: n.kidsTop - n.pad * 0.3, "stroke-width": Math.max(n.fs * 0.02, 0.6) }, g);
        n.kids.forEach(({ c, i }, k) => {
          const ky = n.kidsTop + k * n.kidFs * 1.32;
          const kh = el("rect", { class: "kid-hit", x: n.pad * 0.4, y: ky, width: n.w - n.pad * 0.8, height: n.kidFs * 1.32, rx: n.kidFs * 0.2 }, g);
          const kt = el("text", { class: "kid" + (c.deceased ? " dec" : ""), x: n.w / 2, y: ky + n.kidFs * 1.0, "font-size": n.kidFs, "text-anchor": "middle" }, g);
          kt.textContent = n.kidLabel(c);
          const tt = el("title", {}, kh);
          tt.textContent = `${c.full} — child of ${n.title}`;
          kh.addEventListener("click", (ev) => clickGuard(ev) && opts.onChild && opts.onChild(n.id, i));
        });
      }
      nodeEls[n.id] = g;
    });

    // ------------------------------------------------------------ pan & zoom
    const view = { x: 0, y: 0, k: 1 };
    const apply = () => root.setAttribute("transform", `translate(${view.x},${view.y}) scale(${view.k})`);
    const size = () => {
      const r = svg.getBoundingClientRect();
      return { w: r.width || 800, h: r.height || 600 };
    };
    const B = layout.bounds;
    const minK = () => {
      const { w, h } = size();
      return Math.min(w / (B.maxX - B.minX), h / (B.maxY - B.minY)) * 0.5;
    };
    function zoomAt(px, py, factor) {
      const k = Math.min(Math.max(view.k * factor, minK()), 40);
      factor = k / view.k;
      view.x = px - (px - view.x) * factor;
      view.y = py - (py - view.y) * factor;
      view.k = k;
      apply();
    }
    function fit(animate) {
      const { w, h } = size();
      const m = 24;
      const k = Math.min((w - m * 2) / (B.maxX - B.minX), (h - m * 2) / (B.maxY - B.minY));
      const target = {
        k,
        x: (w - (B.maxX - B.minX) * k) / 2 - B.minX * k,
        y: Math.max(m, (h - (B.maxY - B.minY) * k) / 2) - B.minY * k,
      };
      go(target, animate);
    }
    function fitTop(animate) {
      // fit the width, but keep the top of the tree in view
      const { w, h } = size();
      const m = 24;
      const k = Math.min((w - m * 2) / (B.maxX - B.minX), (h - m * 2) / (B.maxY - B.minY) * 1.0);
      go({ k, x: (w - (B.maxX - B.minX) * k) / 2 - B.minX * k, y: m }, animate);
    }
    let anim = null;
    function go(target, animate) {
      cancelAnimationFrame(anim);
      if (!animate) {
        Object.assign(view, target);
        apply();
        return;
      }
      const from = { ...view };
      const t0 = performance.now();
      const dur = 650;
      const step = (now) => {
        const t = Math.min((now - t0) / dur, 1);
        const e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
        // interpolate in log-scale for zoom so it feels even
        const k = Math.exp(Math.log(from.k) + (Math.log(target.k) - Math.log(from.k)) * e);
        // keep the screen-centre point moving linearly in world space
        const { w, h } = size();
        const cxFrom = (w / 2 - from.x) / from.k, cyFrom = (h / 2 - from.y) / from.k;
        const cxTo = (w / 2 - target.x) / target.k, cyTo = (h / 2 - target.y) / target.k;
        const cx = cxFrom + (cxTo - cxFrom) * e, cy = cyFrom + (cyTo - cyFrom) * e;
        view.k = k;
        view.x = w / 2 - cx * k;
        view.y = h / 2 - cy * k;
        apply();
        if (t < 1) anim = requestAnimationFrame(step);
      };
      anim = requestAnimationFrame(step);
    }
    function focus(id, opt) {
      const n = layout.nodes[id];
      if (!n) return false;
      const { w, h } = size();
      const k = Math.min((opt && opt.readable ? 26 : 22) / n.fs, (w * 0.8) / n.w, (h * 0.7) / n.h);
      go({ k, x: w / 2 - n.x * k, y: h * 0.38 - (n.y + n.h / 2) * k }, true);
      highlight(id);
      return true;
    }
    function highlight(id) {
      Object.values(nodeEls).forEach((g) => g.classList.remove("hl"));
      if (nodeEls[id]) {
        // restart the animation
        void nodeEls[id].getBoundingClientRect();
        nodeEls[id].classList.add("hl");
      }
    }

    // pointer handling (mouse, pen, touch with pinch)
    const pointers = new Map();
    let moved = 0;
    let last = null;
    let pinch = null;
    function clickGuard(ev) {
      if (moved > 6) {
        ev.stopPropagation();
        return false;
      }
      return true;
    }
    svg.addEventListener("pointerdown", (ev) => {
      svg.setPointerCapture && ev.pointerType !== "mouse" && svg.setPointerCapture(ev.pointerId);
      pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      if (pointers.size === 1) {
        moved = 0;
        last = { x: ev.clientX, y: ev.clientY };
      } else if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), k: view.k };
      }
    });
    window.addEventListener("pointermove", (ev) => {
      if (!pointers.has(ev.pointerId)) return;
      pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      if (pointers.size === 2 && pinch) {
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        const r = svg.getBoundingClientRect();
        const cx = (a.x + b.x) / 2 - r.left, cy = (a.y + b.y) / 2 - r.top;
        zoomAt(cx, cy, (pinch.k * (d / pinch.d)) / view.k);
        moved = 99;
        return;
      }
      if (last) {
        const dx = ev.clientX - last.x, dy = ev.clientY - last.y;
        moved += Math.abs(dx) + Math.abs(dy);
        if (moved > 6) svg.classList.add("dragging");
        view.x += dx;
        view.y += dy;
        last = { x: ev.clientX, y: ev.clientY };
        apply();
      }
    });
    const end = (ev) => {
      pointers.delete(ev.pointerId);
      if (pointers.size < 2) pinch = null;
      if (pointers.size === 0) {
        last = null;
        svg.classList.remove("dragging");
      } else if (pointers.size === 1) {
        const p = [...pointers.values()][0];
        last = { x: p.x, y: p.y };
      }
    };
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
    svg.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const r = svg.getBoundingClientRect();
      const delta = ev.deltaMode === 1 ? ev.deltaY * 16 : ev.deltaY;
      // trackpad pinch arrives as ctrl+wheel; plain two-finger scroll pans
      if (!ev.ctrlKey && Math.abs(ev.deltaX) > 0 && Math.abs(ev.deltaX) >= Math.abs(ev.deltaY) * 0.5 && ev.deltaMode === 0 && opts.trackpadPan) {
        view.x -= ev.deltaX;
        view.y -= ev.deltaY;
        apply();
        return;
      }
      zoomAt(ev.clientX - r.left, ev.clientY - r.top, Math.exp(-delta * (ev.ctrlKey ? 0.01 : 0.0018)));
    }, { passive: false });
    svg.addEventListener("dblclick", (ev) => {
      const r = svg.getBoundingClientRect();
      zoomAt(ev.clientX - r.left, ev.clientY - r.top, ev.shiftKey ? 0.5 : 2);
    });

    // controls
    const controls = document.createElement("div");
    controls.className = "tree-controls";
    controls.innerHTML =
      '<button type="button" data-z="in" title="Zoom in">+</button>' +
      '<button type="button" data-z="out" title="Zoom out">−</button>' +
      '<button type="button" data-z="fit" title="Show the whole tree">⤢</button>' +
      '<button type="button" data-z="top" title="Back to the top">⌂</button>';
    wrap.appendChild(controls);
    controls.addEventListener("click", (ev) => {
      const b = ev.target.closest("button");
      if (!b) return;
      const { w, h } = size();
      if (b.dataset.z === "in") zoomAt(w / 2, h / 2, 1.6);
      if (b.dataset.z === "out") zoomAt(w / 2, h / 2, 1 / 1.6);
      if (b.dataset.z === "fit") fit(true);
      if (b.dataset.z === "top") (opts.topId ? focus(opts.topId) : fit(true));
    });

    // keyboard on the wrap
    wrap.tabIndex = 0;
    wrap.addEventListener("keydown", (ev) => {
      const { w, h } = size();
      const step = 80;
      if (ev.key === "+" || ev.key === "=") zoomAt(w / 2, h / 2, 1.3);
      else if (ev.key === "-" || ev.key === "_") zoomAt(w / 2, h / 2, 1 / 1.3);
      else if (ev.key === "ArrowLeft") (view.x += step), apply();
      else if (ev.key === "ArrowRight") (view.x -= step), apply();
      else if (ev.key === "ArrowUp") (view.y += step), apply();
      else if (ev.key === "ArrowDown") (view.y -= step), apply();
      else if (ev.key === "0") fit(true);
      else return;
      ev.preventDefault();
    });

    const ro = new ResizeObserver(() => {
      if (!wrap.isConnected) ro.disconnect();
    });
    ro.observe(wrap);

    return {
      layout, wrap, fit, fitTop, focus, highlight,
      getView: () => ({ ...view }),
      setView: (v) => go(v, false),
      has: (id) => !!layout.nodes[id],
    };
  }

  window.FamilyTree = { TreeView, buildLayout, BRANCH_COLORS, lifespan };
})();
