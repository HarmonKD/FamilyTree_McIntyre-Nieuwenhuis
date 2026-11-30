(function () {
  "use strict";

  const app = document.getElementById("app");
  const searchInput = document.getElementById("search");
  const searchList = document.getElementById("search-results");
  let DATA = null;
  let mainTree = null;      // cached overview tree {ctl, host}
  let currentRoute = null;

  // ------------------------------------------------------------------ utils
  const esc = (s) =>
    String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } },
  };
  const famUrl = (id, child) => `#/family/${encodeURIComponent(id)}${child != null ? "?child=" + child : ""}`;
  // family-page sections that start collapsed (until a viewer opens them)
  const SECTIONS_CLOSED_BY_DEFAULT = ["documents", "records", "updates"];
  const updateUrl = (id) => `update.html?family=${encodeURIComponent(id)}`;
  const firstName = (name) => (name || "").replace(/\(.*?\)/g, "").trim().split(/\s+/)[0] || "";
  const lifespan = (p) => window.FamilyTree.lifespan(p);

  // ------------------------------------------------------------------ data
  function prepare(data) {
    data.byId = {};
    data.families.forEach((f) => (data.byId[f.id] = f));
    data.childFamilies = {};
    data.families.forEach((f) => {
      f.parents.forEach((p) => {
        (data.childFamilies[p.familyId] = data.childFamilies[p.familyId] || []).push({ id: f.id, child: p.child, role: p.role });
      });
    });
    Object.values(data.childFamilies).forEach((list) => list.sort((a, b) => a.child - b.child));

    // generation numbers from the full layout (used by the index page)
    const L = window.FamilyTree.buildLayout(data, { rootOrder: data.roots });
    data.families.forEach((f) => (f.gen = L.nodes[f.id] ? L.nodes[f.id].g : 0));

    // unique stories
    const stories = new Map();
    data.families.forEach((f) =>
      f.stories.forEach((s) => {
        if (!stories.has(s.title)) stories.set(s.title, { ...s, families: [] });
        stories.get(s.title).families.push(f.id);
      })
    );
    data.allStories = [...stories.values()];

    // family histories, the register and photo pages (Transcriptions), once each, for the Stories page;
    // for the register, the most complete copy (Klaas & Grace's has every page)
    const recs = new Map();
    data.families.forEach((f) =>
      f.records.forEach((r) => {
        if (!r.group) return;
        const key = r.group === "register" ? "register" : r.title;
        const cur = recs.get(key);
        if (!cur) recs.set(key, { ...r, families: [f.id] });
        else {
          cur.families.push(f.id);
          if ((r.images || []).length > (cur.images || []).length) Object.assign(cur, r, { families: cur.families });
        }
      })
    );
    data.allRecords = [...recs.values()];

    // search index
    const idx = [];
    data.families.forEach((f) => {
      idx.push({ label: f.title, sub: "Family", fid: f.id, key: f.title.toLowerCase() });
      [["husband", "Husband"], ["wife", "Wife"]].forEach(([r, label]) => {
        const p = f[r];
        if (p) idx.push({ label: p.name, sub: `${label} in ${f.title}${p.born ? " · b. " + p.born : ""}`, fid: f.id, key: p.name.toLowerCase() });
      });
      f.children.forEach((c, i) => {
        const fam = c.familyIds && c.familyIds[0];
        idx.push({
          label: c.full || c.name,
          sub: `Child of ${f.title}${c.born ? " · b. " + c.born : ""}`,
          fid: fam || f.id,
          parentFid: f.id,
          child: fam ? null : i,
          key: (c.full || c.name).toLowerCase(),
        });
      });
    });
    data.searchIndex = idx;
    return data;
  }

  /** ancestry chain (oldest first) for a family, following one parent link */
  function chainUp(fid, viaRole) {
    const out = [];
    let f = DATA.byId[fid];
    const seen = new Set();
    while (f && !seen.has(f.id)) {
      seen.add(f.id);
      out.unshift(f);
      const p = f.parents.find((x) => x.role === "husband") || f.parents[0];
      f = p ? DATA.byId[p.familyId] : null;
    }
    return out;
  }

  // ------------------------------------------------------------------ router
  function route() {
    const hash = location.hash || "#/";
    const [path, query] = hash.slice(1).split("?");
    const params = new URLSearchParams(query || "");
    const parts = path.split("/").filter(Boolean);
    document.querySelectorAll("[data-nav]").forEach((a) => a.classList.remove("active"));
    closeSearch();
    // "Add Update" opens the form with the family you're looking at already chosen
    const addBtn = document.getElementById("add-update");
    if (addBtn) addBtn.href = parts[0] === "family" && parts[1] ? updateUrl(decodeURIComponent(parts[1])) : "update.html";
    if (!parts.length) {
      setNav("tree");
      return showTree(params.get("focus"));
    }
    if (parts[0] === "family" && parts[1]) {
      setNav(null);
      return showFamily(decodeURIComponent(parts[1]), params.get("child"));
    }
    if (parts[0] === "families") {
      setNav("families");
      return showFamilies();
    }
    if (parts[0] === "stories") {
      setNav("stories");
      return showStories();
    }
    location.hash = "#/";
  }
  function setNav(name) {
    if (name) document.querySelector(`[data-nav="${name}"]`)?.classList.add("active");
  }

  function detachTree() {
    if (mainTree && mainTree.host.parentNode) mainTree.host.parentNode.removeChild(mainTree.host);
  }

  // ------------------------------------------------------------------ tree view
  function showTree(focusId) {
    currentRoute = "tree";
    document.title = "Our Family Tree";
    app.innerHTML = "";
    if (!mainTree) {
      const host = document.createElement("div");
      app.appendChild(host);
      const ctl = window.FamilyTree.TreeView(host, DATA, {
        rootOrder: DATA.roots,
        compact: 2,            // small branches hang as outlines, see tree.js
        topId: null,
        onFamily: (id) => (location.hash = famUrl(id)),
        onChild: (fid, i) => (location.hash = famUrl(fid, i)),
      });
      mainTree = { host, ctl };
      host.firstChild.appendChild(helpBox());
      requestAnimationFrame(() => {
        ctl.fitTop(false);
        if (focusId) setTimeout(() => ctl.focus(focusId), 250);
      });
    } else {
      app.appendChild(mainTree.host);
      if (focusId) setTimeout(() => mainTree.ctl.focus(focusId), 50);
    }
    mainTree.host.firstChild.focus({ preventScroll: true });
  }

  function helpBox() {
    const box = document.createElement("div");
    box.className = "tree-help";
    if (store.get("helpClosed", false)) box.hidden = true;
    const C = window.FamilyTree.BRANCH_COLORS;
    box.innerHTML = `
      <button class="close" type="button" title="Hide">✕</button>
      <strong>How to use:</strong> scroll or pinch to zoom, drag to move around.
      Click a family to open its page. Every child has a box under their parents; click one to see them on their parents' page.
      Names get smaller with each generation — zoom in to read them.
      <div class="legend">
        <span><i class="sw" style="background:${C["Ancestors"]}"></i>Early ancestors</span>
        <span><i class="sw" style="background:${C["VanGerpen"]}"></i>Van Gerpen / Nieuwenhuis</span>
        <span><i class="sw" style="background:${C["Walter McIntyre"]}"></i>Walter McIntyre line</span>
        <span><i class="sw" style="background:${C["George McIntyre"]}"></i>George McIntyre line</span>
        <span><i class="sw split"></i>Two lines joined</span>
        <span><i class="dash"></i>Second parent line</span>
      </div>`;
    box.querySelector(".close").addEventListener("click", () => {
      box.hidden = true;
      store.set("helpClosed", true);
    });
    return box;
  }

  // ------------------------------------------------------------------ family page
  function personCard(p, role, fam) {
    if (!p) return "";
    const parentLink = fam.parents.find((x) => x.role === role);
    const facts = p.facts
      .map(([k, v]) => {
        let val = esc(v);
        if (parentLink && (k === "Father" || k === "Mother")) {
          val += ` <a href="${famUrl(parentLink.familyId, parentLink.child)}" title="Open the family ${esc(firstName(p.name))} grew up in">(family&nbsp;→)</a>`;
        }
        return `<dt>${esc(k)}</dt><dd>${val}</dd>`;
      })
      .join("");
    const born = parentLink
      ? `<p class="hint">Grew up in <a href="${famUrl(parentLink.familyId, parentLink.child)}">${esc(DATA.byId[parentLink.familyId].title)}</a></p>`
      : "";
    const life = lifespan(p);
    return `<article class="person">
        <div class="role">${role === "husband" ? "Husband" : "Wife"}</div>
        <h3>${esc(p.name)}</h3>
        ${life ? `<p class="life">${esc(life)}</p>` : ""}
        ${born}
        ${facts ? `<dl class="facts">${facts}</dl>` : '<p class="empty-note">No other details recorded.</p>'}
      </article>`;
  }

  // where a photo came from: cut out of a page, or shared from a related family's page
  const photoNote = (im) => (im.source ? `Cut from ${im.source}` : im.from ? `From the ${im.from} family` : "");

  // people tagged in a photo: each links to their own family, or to their line on their parents' page
  const tagUrl = (t) => (t.family ? famUrl(t.family) : famUrl(t.parent, t.child));
  const TAGS_SHOWN = 8;
  function tagsHtml(im) {
    const tags = im.tags || [];
    if (!tags.length) return "";
    const link = (t) => `<a href="${tagUrl(t)}">${esc(t.name)}</a>`;
    const more = tags.length > TAGS_SHOWN + 1
      ? ` <details class="tag-more"><summary>and ${tags.length - TAGS_SHOWN} more</summary>${tags.slice(TAGS_SHOWN).map(link).join(", ")}</details>`
      : "";
    const shown = more ? tags.slice(0, TAGS_SHOWN) : tags;
    return `<span class="photo-tags">In this photo: ${shown.map(link).join(", ")}${more}</span>`;
  }
  // photos on this page that a child (row i of the children table) is tagged in
  const childPhotos = (f, i) => f.photos.filter((im) => (im.tags || []).some((t) => t.parent === f.id && t.child === i));

  // one story (or Word-document item) as a collapsible card: the title and source show
  // while closed; opening it shows the whole text and its pictures
  function storyCard(s, group, extra) {
    const pics = s.images || [];
    return `<details class="story">
        <summary>
          <span class="story-head"><h3>${esc(s.title)}</h3>
          <span class="src">${esc(s.source)}${pics.length ? ` · ${pics.length} page${pics.length === 1 ? "" : "s"}/photo${pics.length === 1 ? "" : "s"}` : ""}</span></span>
          <span class="chev" aria-hidden="true"></span>
        </summary>
        <div class="story-body">
          ${extra || ""}
          ${s.note ? `<div class="src note">${esc(s.note)}</div>` : ""}
          <div class="text">${esc(s.text)}</div>
          ${pics.length ? `<div class="thumbs">${pics.map((im, i) => `<img loading="lazy" data-group="${group}" data-i="${i}" src="${esc(im.thumb)}" alt="${esc(im.caption)}" title="${esc(im.caption)} — click to enlarge">`).join("")}</div>` : ""}
        </div>
      </details>`;
  }

  function imagesHtml(list, cls, group, offset) {
    return `<div class="gallery ${cls || ""}">${list
      .map(
        (im, i) => `<figure data-group="${group}" data-i="${i + (offset || 0)}">
          <img loading="lazy" src="${esc(im.thumb)}" alt="${esc(im.caption)}">
          <figcaption>${im.no ? `<span class="photo-no" title="Use this number to ask for someone to be tagged in this photo">Photo ${im.no}</span>` : ""}${esc(im.caption)}${im.subcaption ? `<span class="subcap">${esc(im.subcaption)}</span>` : ""}${tagsHtml(im)}${photoNote(im) ? `<small class="photo-note">${esc(photoNote(im))}</small>` : ""}</figcaption></figure>`
      )
      .join("")}</div>`;
  }

  // the Photos section: this family's own photos, photos cut out of pages, photos of related families
  function photosHtml(photos) {
    const own = photos.filter((p) => !p.source && !p.from);
    const cuts = photos.filter((p) => p.source);
    const shared = photos.filter((p) => !p.source && p.from);
    const parts = [
      [own, "", ""],
      [cuts, "Cut from photo pages and binder pages", "each photo on its own, with the caption printed beside it"],
      [shared, "From related families", "photos from the families their children started, or the families the couple grew up in"],
    ].filter(([list]) => list.length);
    let offset = 0;
    return parts
      .map(([list, title, sub]) => {
        const html = `${parts.length > 1 && title ? `<h3 class="photo-group">${title} <small>${sub}</small></h3>` : ""}${imagesHtml(list, "photos", "photos", offset)}`;
        offset += list.length;
        return html;
      })
      .join("");
  }

  function showFamily(id, childParam) {
    const f = DATA.byId[id];
    if (!f) {
      app.innerHTML = `<div class="page"><h1 class="fam-title">Family not found</h1><p><a href="#/">Back to the tree</a></p></div>`;
      return;
    }
    currentRoute = "family";
    document.title = `${f.title} — Our Family Tree`;
    detachTree();

    const groups = {}; // image groups for the lightbox
    const marr = (() => {
      for (const p of [f.husband, f.wife]) if (p) for (const [k, v] of p.facts) if (k === "Married") return v;
      return null;
    })();

    // lineage chains for each parent link
    const lineage = f.parents
      .map((p) => {
        const parent = DATA.byId[p.familyId];
        const person = f[p.role];
        const chain = chainUp(parent.id);
        const links = chain.map((c) => `<a href="${famUrl(c.id)}">${esc(c.title)}</a>`).join('<span class="sep">›</span>');
        const child = parent.children[p.child];
        const rel = child && child.sex === "F" ? "daughter" : child && child.sex === "M" ? "son" : "child";
        return `<div class="chain"><strong>${esc(firstName(person ? person.name : ""))}</strong> is a ${rel} of
          <a href="${famUrl(parent.id, p.child)}">${esc(parent.title)}</a> &nbsp;·&nbsp; line: ${links}</div>`;
      })
      .join("");
    const crumbChain = chainUp(id).slice(0, -1);
    const crumbs = [`<a href="#/">Tree</a>`]
      .concat(crumbChain.map((c) => `<a href="${famUrl(c.id)}">${esc(c.title)}</a>`))
      .concat([esc(f.title)])
      .join(" › ");

    const kidsFam = DATA.childFamilies[id] || [];
    const descendants = countDescendants(id);

    // children table
    const childRows = f.children
      .map((c, i) => {
        const fams = (c.familyIds || []).map((x) => DATA.byId[x]).filter(Boolean);
        const go = fams.length
          ? fams.map((x) => `<a class="go" href="${famUrl(x.id)}">${esc(x.title)} →</a>`).join("<br>")
          : "";
        const sex = c.sex === "M" ? "Son" : c.sex === "F" ? "Daughter" : "";
        const pics = childPhotos(f, i);
        groups["kid" + i] = pics;
        const picsHtml = pics.length
          ? `<div class="kid-photos">${pics.map((im, k) => `<img loading="lazy" data-group="kid${i}" data-i="${k}" src="${esc(im.thumb)}" alt="${esc(im.caption)}" title="${im.no ? `Photo ${im.no}: ` : ""}${esc(im.caption)} — click to enlarge">`).join("")}<span class="hint">in ${pics.length} photo${pics.length === 1 ? "" : "s"}</span></div>`
          : "";
        return `<tr id="child-${i}" class="${String(i) === childParam ? "target" : ""}">
          <td class="num">${c.n}</td>
          <td class="name">${esc(c.full || c.name)}</td>
          <td class="sex hide-sm">${esc(sex)}</td>
          <td>${esc(c.details) || '<span class="empty-note">—</span>'}${go ? `<div style="margin-top:4px">${go}</div>` : ""}${picsHtml}</td>
        </tr>`;
      })
      .join("");

    groups.photos = [
      ...f.photos.filter((p) => !p.source && !p.from),
      ...f.photos.filter((p) => p.source),
      ...f.photos.filter((p) => !p.source && p.from),
    ];
    groups.pages = f.pages;
    const storyHtml = f.stories
      .map((s, si) => {
        groups["story" + si] = s.images;
        const others = DATA.allStories.find((x) => x.title === s.title);
        const also = others && others.families.length > 1
          ? `<div class="src">Also on: ${others.families.filter((x) => x !== id).map((x) => `<a href="${famUrl(x)}">${esc(DATA.byId[x].title)}</a>`).join(", ")}</div>`
          : "";
        return storyCard(s, "story" + si, also);
      })
      .join("");

    // documents: certificates, affidavits, articles — pictures (or a PDF) plus any transcription
    const documents = f.documents || [];
    const docsHtml = documents
      .map((d, di) => {
        groups["doc" + di] = d.images;
        const thumbs = d.images
          .map((im, i) => `<img loading="lazy" data-group="doc${di}" data-i="${i}" src="${esc(im.thumb)}" alt="${esc(d.title)}" title="Click to enlarge">`)
          .join("");
        const pdf = d.pdf
          ? `<a class="doc-pdf" href="${esc(d.pdf.src)}" target="_blank" rel="noopener">${d.pdf.thumb ? `<img loading="lazy" src="${esc(d.pdf.thumb)}" alt="">` : `<span class="doc-pdf-icon">PDF</span>`}<span>Open the PDF ↗</span></a>`
          : "";
        return `<article class="document">
          <div class="doc-media">${thumbs}${pdf}</div>
          <div class="doc-body">
            ${d.kind ? `<div class="doc-kind">${esc(d.kind)}</div>` : ""}
            <h3>${esc(d.title)}</h3>
            <div class="src">${esc(d.source)}</div>
            ${d.text ? `<details class="doc-text"><summary>Show transcription</summary><div class="text">${esc(d.text)}</div></details>` : ""}
          </div>
        </article>`;
      })
      .join("");

    const records = f.records
      .map((r, ri) => {
        const imgs = r.images || [];
        groups["rec" + ri] = imgs;
        const kind = { history: "Family history", register: "Family register", "photo page": "Photo page" }[r.group] || (r.title ? "Story pages" : "Family sheet");
        const head = `<span class="rec-kind">${kind}</span> ` + (r.title
          ? `${esc(r.title)}${imgs.length ? ` — ${imgs.length} page${imgs.length === 1 ? "" : "s"}` : ""}`
          : `${esc(r.source)}${r.pages.length ? " (" + esc(r.pages.join(", ")) + ")" : ""}`);
        const thumbs = imgs.length
          ? `<div class="record-pages">${imgs.map((im, i) => `<img loading="lazy" data-group="rec${ri}" data-i="${i}" src="${esc(im.thumb)}" alt="${esc(im.caption)}" title="${esc(im.caption)} — click to enlarge">`).join("")}</div>`
          : "";
        return `<details class="record"><summary>${head}</summary>${thumbs}<pre>${esc(r.text)}</pre></details>`;
      })
      .join("");

    const updates = f.updates || [];
    // each update lists what changed ("Updated · Donald Ray McIntyre: date of death"), not the new details
    const updItem = (u) => `<div class="update-item"><div class="update-date">${esc(u.date)}</div>
      <ul class="update-changes">${(u.items || [])
        .map((it) => `<li>${it.action ? `<span class="upd-action upd-${esc(it.action.toLowerCase())}">${esc(it.action)}</span>` : ""}<span class="upd-what"><strong>${esc(it.subject)}</strong>${it.detail ? `: ${esc(it.detail)}` : ""}</span></li>`)
        .join("")}</ul></div>`;
    const updatesHtml = updates.length
      ? `${updItem(updates[0])}${updates.length > 1
          ? `<details class="update-older"><summary>Earlier updates (${updates.length - 1})</summary>${updates.slice(1).map(updItem).join("")}</details>`
          : ""}`
      : "";

    // a section (and its jump link) only appears when it has something in it
    const hasCouple = !!(f.husband || f.wife);
    const jump = [
      ["tree", "Family tree"],
      hasCouple && ["couple", "The couple"],
      f.children.length && ["children", `Children (${f.children.length})`],
      f.photos.length && ["photos", `Photos (${f.photos.length})`],
      documents.length && ["documents", `Documents (${documents.length})`],
      f.stories.length && ["stories", `Stories (${f.stories.length})`],
      f.pages.length && ["pages", `Binder pages (${f.pages.length})`],
      f.records.length && ["records", "Transcriptions"],
      updates.length && ["updates", `Updated ${updates[0].date}`],
    ]
      .filter(Boolean)
      .map(([a, t]) => `<a href="#sec-${a}" data-scroll="sec-${a}">${t}</a>`)
      .join("");

    // every section can be collapsed; the choice is remembered for all family pages
    const saved = store.get("sectionState", {});
    const isOpen = (key) => (saved[key] ? saved[key] === "open" : !SECTIONS_CLOSED_BY_DEFAULT.includes(key));
    const block = (key, title, sub, count, inner) => `
        <details class="block" id="sec-${key}" data-sec="${key}"${isOpen(key) ? " open" : ""}>
          <summary>
            <h2>${title}${count ? ` <span class="count">${count}</span>` : ""}${sub ? ` <small>${sub}</small>` : ""}</h2>
            <span class="chev" aria-hidden="true"></span>
          </summary>
          <div class="block-body">${inner}</div>
        </details>`;

    app.innerHTML = `
      <div class="page">
        <div class="crumbs">${crumbs}</div>
        <h1 class="fam-title">${esc(f.title)}</h1>
        <p class="fam-meta">${marr ? "Married " + esc(marr) : ""}${marr && f.children.length ? " · " : ""}${f.children.length ? f.children.length + (f.children.length === 1 ? " child" : " children") : ""}${descendants ? ` · ${descendants} descendant famil${descendants === 1 ? "y" : "ies"} in this tree` : ""}</p>
        ${lineage ? `<div class="lineage">${lineage}</div>` : `<div class="lineage"><div class="chain">The earliest family recorded on this line.</div></div>`}
        <nav class="jump">${jump}<a href="#/?focus=${encodeURIComponent(id)}">Show on the big tree</a>
          <span class="jump-tools"><button type="button" data-all="open">Expand all</button><button type="button" data-all="close">Collapse all</button></span>
        </nav>

        ${block("tree", "Family tree", `${esc(f.title)} and ${kidsFam.length ? "their descendants" : "their children"}`, "",
          `<p class="hint">Drag to move, scroll or pinch to zoom. Click any family to open its page.</p>
          <div id="mini-tree"></div>`)}

        ${hasCouple ? block("couple", "The couple", "", "",
          `<div class="couple">${personCard(f.husband, "husband", f)}${personCard(f.wife, "wife", f)}</div>`) : ""}

        ${f.children.length ? block("children", "Children", "as listed on the family sheet", f.children.length,
          `<table class="children"><thead><tr><th>#</th><th>Name</th><th class="hide-sm">&nbsp;</th><th>Born · married · details</th></tr></thead>
          <tbody>${childRows}</tbody></table>`) : ""}

        ${f.photos.length ? block("photos", "Photos", "click to enlarge", f.photos.length, photosHtml(f.photos) +
          `<p class="hint photo-tag-hint">Know someone in a photo who isn't tagged? <a href="${updateUrl(id)}#tag-photos" target="_blank" rel="noopener">Send an update</a> with the photo's number, e.g. “Tag Kyle Harmon in Photo ${f.photos[0].no || 1}”.</p>`) : ""}

        ${documents.length ? block("documents", "Documents", "certificates, affidavits, articles — click a page to enlarge", documents.length, docsHtml) : ""}

        ${f.stories.length ? block("stories", "Stories", "", f.stories.length, storyHtml) : ""}

        ${f.pages.length ? block("pages", "Original binder pages", "photographs of the pages in Mom's binder", f.pages.length,
          `<p class="hint">If a page still looks sideways, use the ⟲ ⟳ buttons in the viewer to turn it.</p>
          ${imagesHtml(f.pages, "", "pages")}`) : ""}

        ${f.records.length ? block("records", "Transcriptions", "full text typed from the binder", f.records.length > 1 ? f.records.length : "", records) : ""}

        ${updates.length ? block("updates", "Most recent update", `last changed ${esc(updates[0].date)}`, "",
          `<div class="updates">${updatesHtml}</div>`) : ""}

        <p class="page-suggest">Have something new or a correction for this family? <a href="${updateUrl(id)}" target="_blank" rel="noopener">Send an update →</a></p>
      </div>`;

    // mini tree (drawn when its section is open: it needs its on-screen size)
    let treeBuilt = false;
    function buildMiniTree() {
      if (treeBuilt) return;
      treeBuilt = true;
      const ctl = window.FamilyTree.TreeView(document.getElementById("mini-tree"), DATA, {
        rootId: id,
        currentId: id,
        embedded: true,
        baseFont: 46,
        ratio: 0.78,
        topId: id,
        onFamily: (fid) => (location.hash = famUrl(fid)),
        onChild: (fid, i) => (location.hash = famUrl(fid, i)),
      });
      requestAnimationFrame(() => {
        const L = ctl.layout;
        const n = L.nodes[id];
        const B = L.bounds;
        // whole subtree if it is small enough to read, else zoom on the top family
        const r = ctl.wrap.getBoundingClientRect();
        const kFit = Math.min((r.width - 40) / (B.maxX - B.minX), (r.height - 40) / (B.maxY - B.minY));
        if (n.fs * kFit >= 13) ctl.fit(false);
        else {
          // show the family plus the whole row of their children's families
          const top = Object.values(L.nodes).filter((m) => m.g <= 1);
          const x0 = Math.min(...top.map((m) => m.x - m.w / 2));
          const x1 = Math.max(...top.map((m) => m.x + m.w / 2));
          // ...but never so small that the top family's name is hard to read
          const k = Math.min(30 / n.fs, Math.max((r.width - 40) / (x1 - x0), 20 / n.fs));
          ctl.setView({ k, x: r.width / 2 - n.x * k, y: 20 });
        }
      });
    }
    if (document.getElementById("sec-tree").open) buildMiniTree();

    // collapsing / expanding sections
    const sections = [...app.querySelectorAll("details.block")];
    sections.forEach((d) =>
      d.addEventListener("toggle", () => {
        const now = store.get("sectionState", {});
        now[d.dataset.sec] = d.open ? "open" : "closed";
        store.set("sectionState", now);
        if (d.open && d.dataset.sec === "tree") buildMiniTree();
      })
    );
    app.querySelectorAll("[data-all]").forEach((b) =>
      b.addEventListener("click", () => sections.forEach((d) => (d.open = b.dataset.all === "open")))
    );

    // wiring
    app.querySelectorAll("[data-group]").forEach((elm) =>
      elm.addEventListener("click", (ev) => {
        if (ev.target.closest(".photo-tags")) return;      // a tagged name: follow the link instead
        Lightbox.open(groups[elm.dataset.group], +elm.dataset.i);
      })
    );
    app.querySelectorAll("[data-scroll]").forEach((a) =>
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        const sec = document.getElementById(a.dataset.scroll);
        if (!sec) return;
        sec.open = true;
        sec.scrollIntoView({ behavior: "smooth", block: "start" });
      })
    );
    if (childParam != null && document.getElementById("child-" + childParam)) {
      document.getElementById("sec-children").open = true;
      setTimeout(() => document.getElementById("child-" + childParam).scrollIntoView({ behavior: "smooth", block: "center" }), 150);
    } else {
      window.scrollTo(0, 0);
    }
  }

  function countDescendants(id) {
    const seen = new Set();
    const stack = [id];
    while (stack.length) {
      const x = stack.pop();
      (DATA.childFamilies[x] || []).forEach((c) => {
        if (!seen.has(c.id)) {
          seen.add(c.id);
          stack.push(c.id);
        }
      });
    }
    return seen.size;
  }

  // ------------------------------------------------------------------ families index
  function showFamilies() {
    currentRoute = "families";
    document.title = "All families — Our Family Tree";
    detachTree();
    const byGen = {};
    DATA.families.forEach((f) => (byGen[f.gen] = byGen[f.gen] || []).push(f));
    const genName = (g) => ["The earliest generation", "Second generation", "Third generation", "Fourth generation", "Fifth generation", "Sixth generation", "Seventh generation", "Eighth generation"][g] || `Generation ${g + 1}`;
    const item = (f) => {
      const ph = f.photos[0];
      const years = [f.husband, f.wife].map(lifespan).filter(Boolean).join(" · ");
      return `<a class="fam-item" href="${famUrl(f.id)}" data-key="${esc((f.title + " " + (f.husband?.name || "") + " " + (f.wife?.name || "") + " " + f.children.map((c) => c.full).join(" ")).toLowerCase())}">
        ${ph ? `<img loading="lazy" src="${esc(ph.thumb)}" alt="">` : '<span class="ph"></span>'}
        <span><strong>${esc(f.title)}</strong><small>${esc(years || (f.married ? "m. " + f.married : ""))}${f.children.length ? ` · ${f.children.length} ${f.children.length === 1 ? "child" : "children"}` : ""}</small></span></a>`;
    };
    app.innerHTML = `<div class="page">
      <h1 class="fam-title">All families</h1>
      <p class="fam-meta">${DATA.families.length} families from Mom's binder, grouped by generation.</p>
      <div class="toolbar"><input id="fam-filter" type="search" placeholder="Filter by any name…"></div>
      ${Object.keys(byGen).sort((a, b) => a - b).map((g) => `<div class="gen-block"><h2 class="gen-head">${genName(+g)}</h2>
        <div class="fam-list">${byGen[g].sort((a, b) => (a.born || 9999) - (b.born || 9999)).map(item).join("")}</div></div>`).join("")}
    </div>`;
    const filter = document.getElementById("fam-filter");
    filter.addEventListener("input", () => {
      const q = filter.value.trim().toLowerCase();
      app.querySelectorAll(".fam-item").forEach((a) => (a.hidden = q && !a.dataset.key.includes(q)));
      app.querySelectorAll(".gen-block").forEach((b) => (b.hidden = !b.querySelector(".fam-item:not([hidden])")));
    });
    window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------------ stories index
  function showStories() {
    currentRoute = "stories";
    document.title = "Stories — Our Family Tree";
    detachTree();
    const groups = {};
    const tags = (fams) => `<div class="tags">${fams.map((x) => `<a href="${famUrl(x)}">${esc(DATA.byId[x].title)}</a>`).join("")}</div>`;
    const order = (s) => (/Memories/.test(s.title) ? 0 : /Convention|Old Nieuwenhuis/.test(s.title) ? 1 : 2);
    const stories = DATA.allStories.slice().sort((a, b) => order(a) - order(b));
    const rorder = { history: 0, register: 1, "photo page": 2 };
    const recs = DATA.allRecords.slice().sort((a, b) => rorder[a.group] - rorder[b.group] || a.title.localeCompare(b.title));
    app.innerHTML = `<div class="page story-index">
      <h1 class="fam-title">Stories</h1>
      <p class="fam-meta">Memories, letters and life stories, linked to the families they talk about. Click a story to open it.</p>
      ${stories.map((s, si) => ((groups["s" + si] = s.images), storyCard(s, "s" + si, tags(s.families)))).join("")}
      <h2 class="gen-head">Family histories, register &amp; photo pages</h2>
      <p class="fam-meta">Typed family histories (c. 1987), the family register and the photo pages from the Word document. These are also in each family's Transcriptions section.</p>
      ${recs.map((r, ri) => ((groups["r" + ri] = r.images || []), storyCard(r, "r" + ri, tags(r.families)))).join("")}
    </div>`;
    app.querySelectorAll("[data-group]").forEach((elm) => elm.addEventListener("click", () => Lightbox.open(groups[elm.dataset.group], +elm.dataset.i)));
    window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------------ search
  let results = [];
  let sel = -1;
  function doSearch() {
    const q = searchInput.value.trim().toLowerCase();
    if (q.length < 2) return closeSearch();
    const words = q.split(/\s+/);
    const seen = new Set();
    results = DATA.searchIndex
      .filter((e) => words.every((w) => e.key.includes(w)))
      .sort((a, b) => (b.key.startsWith(q) - a.key.startsWith(q)) || (a.sub === "Family" ? -1 : 0) - (b.sub === "Family" ? -1 : 0))
      .filter((e) => {
        const k = e.label + "|" + e.sub;
        if (seen.has(k)) return false;
        seen.add(k);
        return true;
      })
      .slice(0, 40);
    sel = results.length ? 0 : -1;
    renderResults();
  }
  function renderResults() {
    searchList.hidden = false;
    searchList.innerHTML = results.length
      ? results.map((r, i) => `<li role="option" data-i="${i}" aria-selected="${i === sel}">${esc(r.label)}<small>${esc(r.sub)}</small></li>`).join("")
      : '<li class="empty">No matches</li>';
  }
  function closeSearch() {
    searchList.hidden = true;
    results = [];
  }
  function choose(r) {
    if (!r) return;
    closeSearch();
    searchInput.blur();
    if (currentRoute === "tree" && mainTree && r.child == null) {
      mainTree.ctl.focus(r.fid, { readable: true });
    } else if (currentRoute === "tree" && mainTree && r.child != null) {
      mainTree.ctl.focus(window.FamilyTree.personId(r.parentFid, r.child), { readable: true }) ||
        mainTree.ctl.focus(r.parentFid, { readable: true });
    } else {
      location.hash = famUrl(r.child != null ? r.parentFid : r.fid, r.child);
    }
  }
  searchInput.addEventListener("input", doSearch);
  searchInput.addEventListener("focus", doSearch);
  searchInput.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown") sel = Math.min(sel + 1, results.length - 1);
    else if (ev.key === "ArrowUp") sel = Math.max(sel - 1, 0);
    else if (ev.key === "Enter") return choose(results[sel]);
    else if (ev.key === "Escape") return closeSearch();
    else return;
    ev.preventDefault();
    renderResults();
    searchList.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  });
  searchList.addEventListener("mousedown", (ev) => {
    const li = ev.target.closest("li[data-i]");
    if (li) {
      ev.preventDefault();
      choose(results[+li.dataset.i]);
    }
  });
  document.addEventListener("click", (ev) => {
    if (!ev.target.closest(".search")) closeSearch();
  });

  // ------------------------------------------------------------------ lightbox
  const Lightbox = (() => {
    const box = document.getElementById("lightbox");
    const img = document.getElementById("lb-img");
    const cap = document.getElementById("lb-caption");
    const open = document.getElementById("lb-open");
    const stage = box.querySelector(".lb-stage");
    let list = [];
    let i = 0;
    const rots = store.get("rotations-v2", {});
    const rotKey = (im) => im.src.split("?")[0];     // the turn you chose stays when a picture gets a new version
    function show() {
      const im = list[i];
      if (!im) return;
      stage.classList.remove("zoomed");
      img.src = im.src;
      img.alt = im.caption;
      const tags = (im.tags || []).map((t) => t.name);
      cap.textContent = `${im.no ? `Photo ${im.no} · ` : ""}${im.caption}${im.subcaption ? ` — ${im.subcaption}` : ""}${tags.length ? ` — in this photo: ${tags.join(", ")}` : ""}${photoNote(im) ? ` — ${photoNote(im).replace(/^./, (c) => c.toLowerCase())}` : ""}${list.length > 1 ? `  (${i + 1} of ${list.length})` : ""}`;
      open.href = im.src;
      applyRot();
      box.querySelectorAll(".lb-nav").forEach((b) => (b.hidden = list.length < 2));
    }
    function applyRot() {
      const r = rots[rotKey(list[i])] || 0;
      const sideways = r % 180 !== 0;
      img.style.transform = r ? `rotate(${r}deg)` : "";
      // keep a sideways page inside the screen
      img.style.maxHeight = sideways ? "calc(100vw - 140px)" : "";
      img.style.maxWidth = sideways ? "calc(100vh - 110px)" : "";
    }
    function rotate(d) {
      const k = rotKey(list[i]);
      rots[k] = (((rots[k] || 0) + d) % 360 + 360) % 360;
      store.set("rotations-v2", rots);
      applyRot();
    }
    box.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-lb]");
      if (!b) {
        if (ev.target === stage) close();
        return;
      }
      const a = b.dataset.lb;
      if (a === "close") close();
      if (a === "prev") (i = (i - 1 + list.length) % list.length), show();
      if (a === "next") (i = (i + 1) % list.length), show();
      if (a === "rotl") rotate(-90);
      if (a === "rotr") rotate(90);
      if (a === "zoom") stage.classList.toggle("zoomed");
    });
    img.addEventListener("click", () => stage.classList.toggle("zoomed"));
    document.addEventListener("keydown", (ev) => {
      if (box.hidden) return;
      if (ev.key === "Escape") close();
      else if (ev.key === "ArrowLeft") (i = (i - 1 + list.length) % list.length), show();
      else if (ev.key === "ArrowRight") (i = (i + 1) % list.length), show();
      else if (ev.key === "r") rotate(90);
    });
    function close() {
      box.hidden = true;
      img.src = "";
      document.body.style.overflow = "";
    }
    return {
      open(l, idx) {
        if (!l || !l.length) return;
        list = l;
        i = idx || 0;
        box.hidden = false;
        document.body.style.overflow = "hidden";
        show();
      },
    };
  })();

  // ------------------------------------------------------------------ boot
  // data/family.js (loaded by Family Tree Program.html) also works when the page is opened
  // straight from disk; fall back to the JSON file when served
  (window.FAMILY_DATA
    ? Promise.resolve(window.FAMILY_DATA)
    : fetch("data/family.json").then((r) => {
        if (!r.ok) throw new Error(r.status + " " + r.statusText);
        return r.json();
      }))
    .then((d) => {
      DATA = prepare(d);
      window.addEventListener("hashchange", route);
      route();
    })
    .catch((err) => {
      app.innerHTML = `<div class="page"><h1 class="fam-title">Could not load the family data</h1>
        <p>${esc(err.message)}</p><p>The file <code>data/family.js</code> is missing. Keep the whole website folder together
        (Family Tree Program.html with its css, js, data and media folders), or run the build step again (see README.md).</p></div>`;
    });
})();
