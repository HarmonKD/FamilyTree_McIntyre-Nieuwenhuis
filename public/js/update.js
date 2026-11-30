/* "Add an update" form: gathers an update and turns it into an email for the
   family-tree keeper to review. Nothing is uploaded or stored by this page. */
(function () {
  "use strict";

  const TO = "harmonkyled@gmail.com";
  const SUBJECT = "Family Tree Update Request";

  const form = document.getElementById("update-form");
  const famSel = document.getElementById("family");
  const people = document.getElementById("people");
  const kidsBox = document.getElementById("children");
  const photoBox = document.getElementById("photos");
  const photoInput = document.getElementById("photo-input");
  const done = document.getElementById("done");
  const formError = document.getElementById("form-error");
  const ack = document.getElementById("acknowledge");
  const ackError = document.getElementById("ack-error");
  const steps = [...form.querySelectorAll("details.step-section")];

  let FAMILIES = {};
  let photos = []; // {file, url, caption, people}

  const esc = (s) =>
    String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const val = (name) => {
    const el = form.elements[name];
    return el ? String(el.value || "").trim() : "";
  };

  // ------------------------------------------------------------ families list
  const BRANCHES = { Ancestors: "Early ancestors", VanGerpen: "Van Gerpen / Nieuwenhuis line", "Walter McIntyre": "Walter McIntyre line", "George McIntyre": "George McIntyre line" };

  (window.FAMILY_DATA ? Promise.resolve(window.FAMILY_DATA) : fetch("data/family.json").then((r) => r.json()))
    .then((data) => {
      const groups = {};
      data.families.forEach((f) => {
        FAMILIES[f.id] = f;
        (groups[f.branch] = groups[f.branch] || []).push(f);
      });
      Object.keys(BRANCHES).concat(Object.keys(groups).filter((b) => !BRANCHES[b])).forEach((b) => {
        if (!groups[b]) return;
        const og = document.createElement("optgroup");
        og.label = BRANCHES[b] || b;
        groups[b].sort((a, z) => a.title.localeCompare(z.title)).forEach((f) => og.appendChild(new Option(f.title, f.id)));
        famSel.appendChild(og);
      });
      const extra = document.createElement("optgroup");
      extra.label = "Other";
      extra.appendChild(new Option("A family that isn't on the site yet", "new"));
      extra.appendChild(new Option("I'm not sure", "unsure"));
      famSel.appendChild(extra);

      const want = new URLSearchParams(location.search).get("family");
      if (want && FAMILIES[want]) famSel.value = want;
      fillPeople();
      updateStatuses();
    })
    .catch(() => {
      // the form still works without the list
      famSel.appendChild(new Option("A family that isn't on the site yet", "new"));
      famSel.appendChild(new Option("I'm not sure", "unsure"));
    });

  function fillPeople() {
    people.innerHTML = "";
    const f = FAMILIES[famSel.value];
    if (!f) return;
    const names = [];
    if (f.husband) names.push(f.husband.name);
    if (f.wife) names.push(f.wife.name);
    f.children.forEach((c) => names.push(c.full || c.name));
    [...new Set(names)].forEach((n) => people.appendChild(new Option(n)));
  }
  famSel.addEventListener("change", fillPeople);

  // ------------------------------------------------------------ children rows
  const tpl = document.getElementById("child-row");
  function addChild() {
    const row = tpl.content.firstElementChild.cloneNode(true);
    row.querySelector(".remove").addEventListener("click", () => {
      row.remove();
      numberChildren();
    });
    kidsBox.appendChild(row);
    numberChildren();
    return row;
  }
  function numberChildren() {
    [...kidsBox.children].forEach((r, i) => (r.querySelector(".child-num").textContent = `Child ${i + 1}`));
  }
  document.getElementById("add-child").addEventListener("click", () => addChild().querySelector("input").focus());
  addChild();

  // ------------------------------------------------------------ tags for photos already on the site
  const tagsBox = document.getElementById("tags");
  const tagTpl = document.getElementById("tag-row");
  function addTagRow() {
    const row = tagTpl.content.firstElementChild.cloneNode(true);
    row.querySelector(".remove").addEventListener("click", () => {
      row.remove();
      if (!tagsBox.children.length) addTagRow();
      updateStatuses();
    });
    tagsBox.appendChild(row);
    return row;
  }
  document.getElementById("add-tag").addEventListener("click", () => addTagRow().querySelector("input").focus());
  addTagRow();
  const tagRequests = () =>
    [...tagsBox.children]
      .map((row) => ({ no: row.querySelector('[data-k="no"]').value.replace(/[^0-9]/g, ""), people: row.querySelector('[data-k="people"]').value.trim() }))
      .filter((t) => t.no || t.people);
  // "update.html#tag-photos" (from a family's Photos section) opens straight at the tagging part
  if (location.hash === "#tag-photos") {
    const sec = document.getElementById("tag-photos").closest("details");
    steps.forEach((d) => (d.open = d === sec));
    setTimeout(() => document.getElementById("tag-photos").scrollIntoView({ block: "start" }), 50);
  }

  // ------------------------------------------------------------ photos
  photoInput.addEventListener("change", () => {
    [...photoInput.files].forEach((file) => photos.push({ file, url: URL.createObjectURL(file), caption: "", people: "" }));
    photoInput.value = "";
    renderPhotos();
    updateStatuses();
  });
  function renderPhotos() {
    photoBox.innerHTML = photos
      .map(
        (p, i) => `<div class="photo-item">
          <img src="${esc(p.url)}" alt="">
          <div class="photo-meta">
            <div class="photo-name">${esc(p.file.name)} <span class="help inline">(${(p.file.size / 1048576).toFixed(1)} MB)</span></div>
            <label class="field">Who is in it, where and when?
              <input data-i="${i}" value="${esc(p.caption)}" placeholder="e.g. Kyle, Mason and Kristal in Poznań, Poland, 2026">
            </label>
            <label class="field">Tag the people in it <span class="help inline">(full names, separated by commas; the photo will also show on each person's family pages)</span>
              <input data-tags="${i}" value="${esc(p.people)}" placeholder="e.g. Kyle Dalaine Harmon, Kristal Harmon, Mason Lee Harmon">
            </label>
            <button type="button" class="link remove" data-rm="${i}">Remove</button>
          </div>
        </div>`
      )
      .join("");
    photoBox.querySelectorAll("input[data-i]").forEach((inp) => inp.addEventListener("input", () => (photos[+inp.dataset.i].caption = inp.value)));
    photoBox.querySelectorAll("input[data-tags]").forEach((inp) => inp.addEventListener("input", () => (photos[+inp.dataset.tags].people = inp.value)));
    photoBox.querySelectorAll("[data-rm]").forEach((b) =>
      b.addEventListener("click", () => {
        URL.revokeObjectURL(photos[+b.dataset.rm].url);
        photos.splice(+b.dataset.rm, 1);
        renderPhotos();
        updateStatuses();
      })
    );
  }

  // ------------------------------------------------------------ email text
  function section(title, rows) {
    const lines = rows.filter(([, v]) => v).map(([k, v]) => `- ${k}: ${v}`);
    return lines.length ? `${title}\n${lines.join("\n")}\n` : "";
  }

  // The email: easy to read, and written so the whole thing can be pasted into an
  // AI assistant working on the family tree project and applied as it is.
  function buildMessage() {
    const fam = famSel.value;
    const f = FAMILIES[fam];
    const famName = !fam ? "" : f ? f.title : famSel.options[famSel.selectedIndex]?.text || "";
    const kinds = [...form.querySelectorAll('input[name="kind"]:checked')].map((c) => c.value);
    const today = new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
    const person = val("personName");
    const known = f
      ? [f.husband && f.husband.name, f.wife && f.wife.name, ...f.children.map((c) => c.full || c.name)].filter(Boolean).map((n) => n.toLowerCase())
      : [];
    const personNote = person && f ? (known.includes(person.toLowerCase()) ? " (already on this family's page)" : " (not yet on this family's page)") : "";

    const kids = [...kidsBox.children]
      .map((row) => {
        const g = (k) => row.querySelector(`[data-k="${k}"]`).value.trim();
        return { name: g("name"), sex: g("sex"), birthDate: g("birthDate"), birthPlace: g("birthPlace"), notes: g("notes") };
      })
      .filter((c) => c.name || c.birthDate || c.birthPlace || c.notes);

    const how = [
      `Update the family tree project (the "Family Tree" folder) with the information below, following "Recording updates" in family-tree-app/README.md:`,
      `- Add the new or corrected facts to the family's sheet (.txt) in "Moms binder". For a new marriage, start a new family folder and sheet, and add the marriage to the person's line on their parents' sheet.`,
      `- Add a dated entry to the UPDATES section of every sheet that changes, naming what changed (not the new details).`,
      tagRequests().length ? `- For each photo number under TAG PEOPLE IN PHOTOS, find the photo in family-tree-app/photo_numbers.json and add the names to its "People:" line in the family's sheet (or to "tagged" in photo_crops.py for a photo cut from a page).` : "",
      photos.length ? `- The photos listed below came as attachments to this email and are saved in "Family Tree/Added". Add each one to the right family with the caption given.` : "",
      `- Use only what is written here; don't guess. Rebuild the site, then list anything missing, unclear or different from what is already recorded.`,
    ].filter(Boolean).join("\n");

    const parts = [];
    parts.push(`FAMILY TREE UPDATE REQUEST\nSent ${today} from the "Add an update" form on the family tree website.\n`);
    parts.push(`HOW TO APPLY THIS UPDATE\n${how}\n`);
    parts.push(section("SENT BY", [["Name", val("senderName")], ["Relationship to the family", val("senderRelation")]]));
    parts.push(
      section("WHO THIS UPDATE IS ABOUT", [
        ["Family on the site", famName && f ? `${famName} (folder: ${f.folders.join(" and ")})` : famName],
        ["Person", person + personNote],
        ["Connection to that family", val("personRole")],
        ["Kind of update", kinds.join("; ")],
      ])
    );
    parts.push(
      section(`PERSON'S DETAILS${person ? ` (${person})` : ""}`, [
        ["Name at birth", val("p_birthName")],
        ["Sex at birth", val("p_sex")],
        ["Born", [val("p_birthDate"), val("p_birthPlace")].filter(Boolean).join(", ")],
        ["Died", [val("p_deathDate"), val("p_deathPlace")].filter(Boolean).join(", ")],
        ["Burial", val("p_burial")],
        ["Occupation", val("p_occupation")],
        ["Military service", val("p_military")],
        ["Places lived", val("p_places")],
        ["Father", val("p_father")],
        ["Mother's maiden name", val("p_mother")],
      ])
    );
    parts.push(
      section("MARRIAGE AND SPOUSE", [
        ["Spouse's name at birth", val("s_name")],
        ["Spouse's married name", val("s_marriedName")],
        ["Spouse's sex at birth", val("s_sex")],
        ["Spouse born", [val("s_birthDate"), val("s_birthPlace")].filter(Boolean).join(", ")],
        ["Spouse's occupation", val("s_occupation")],
        ["Spouse's father", val("s_father")],
        ["Spouse's mother's maiden name", val("s_mother")],
        ["Married", [val("m_date"), val("m_place")].filter(Boolean).join(", ")],
        ["Marriage status", val("m_status")],
        ["Divorce or spouse's death", val("m_endDate")],
        ["Earlier marriages", val("m_earlier")],
      ])
    );
    if (kids.length) {
      parts.push(
        "CHILDREN\n" +
          kids
            .map((c, i) => {
              const bits = [c.name || "(name not given)", c.sex];
              if (c.birthDate || c.birthPlace) bits.push("born " + [c.birthDate, c.birthPlace].filter(Boolean).join(", "));
              if (c.notes) bits.push(c.notes);
              return `- Child ${i + 1}: ${bits.filter(Boolean).join(" — ")}`;
            })
            .join("\n") +
          "\n"
      );
    }
    if (photos.length) {
      parts.push(
        "PHOTOS (attached to this email)\n" +
          photos.map((p, i) => `- Photo ${i + 1}: ${p.file.name}${p.caption.trim() ? " — " + p.caption.trim() : " — (no caption given)"}` +
            (p.people.trim() ? `\n  People: ${p.people.trim()}` : "")).join("\n") +
          "\n"
      );
    }
    const tags = tagRequests();
    if (tags.length) {
      parts.push(
        "TAG PEOPLE IN PHOTOS ALREADY ON THE SITE\n" +
          tags.map((t) => `- Photo ${t.no || "(number not given)"}: tag ${t.people || "(no names given)"}`).join("\n") +
          "\n"
      );
    }
    if (val("notes")) parts.push(`NOTES FROM THE SENDER\n${val("notes")}\n`);
    parts.push("END OF UPDATE");
    return parts.filter(Boolean).join("\n");
  }

  const gmailUrl = (body) =>
    `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(TO)}&su=${encodeURIComponent(SUBJECT)}&body=${encodeURIComponent(body)}`;

  // ------------------------------------------------------------ send
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    // the only thing required: the Public Sharing Acknowledgement (section 8)
    if (!ack.checked) {
      openStep(steps[steps.length - 1]);
      ackError.hidden = false;
      formError.textContent = "Please tick the Public Sharing Acknowledgement box in section 8 before sending.";
      formError.hidden = false;
      form.classList.add("tried");
      ack.closest(".check-line").scrollIntoView({ behavior: "smooth", block: "center" });
      setTimeout(() => ack.focus({ preventScroll: true }), 300);
      return;
    }
    formError.hidden = true;
    ackError.hidden = true;

    // nothing opens by itself: the message is shown with "Open in Gmail" and "Copy message"
    const body = buildMessage();
    document.getElementById("message").value = body;
    document.getElementById("copy-status").textContent = "";
    document.getElementById("done-to").textContent = TO;
    document.getElementById("done-subject").textContent = SUBJECT;
    document.getElementById("open-gmail").href = gmailUrl(body);
    const attach = document.getElementById("done-attach");
    attach.hidden = !photos.length;
    document.getElementById("done-files").textContent = photos.map((p) => p.file.name).join(", ");

    form.hidden = true;
    done.hidden = false;
    done.focus();
    window.scrollTo({ top: 0 });
  });

  document.getElementById("copy-msg").addEventListener("click", async () => {
    const ta = document.getElementById("message");
    const status = document.getElementById("copy-status");
    try {
      await navigator.clipboard.writeText(ta.value);
    } catch (e) {
      ta.select();
      document.execCommand("copy");
    }
    status.textContent = `Copied. Paste it into a new email to ${TO} with the subject “${SUBJECT}”.`;
  });
  document.getElementById("edit-again").addEventListener("click", () => {
    done.hidden = true;
    form.hidden = false;
    window.scrollTo({ top: 0 });
  });
  document.getElementById("start-over").addEventListener("click", () => {
    form.reset();
    kidsBox.innerHTML = "";
    addChild();
    photos.forEach((p) => URL.revokeObjectURL(p.url));
    photos = [];
    renderPhotos();
    tagsBox.innerHTML = "";
    addTagRow();
    fillPeople();
    form.classList.remove("tried");
    formError.hidden = true;
    ackError.hidden = true;
    steps.forEach((d, i) => (d.open = i === 0));
    updateStatuses();
    done.hidden = true;
    form.hidden = false;
    window.scrollTo({ top: 0 });
  });
  form.addEventListener("change", () => {
    if (ack.checked) {
      ackError.hidden = true;
      formError.hidden = true;
    }
  });

  // ------------------------------------------------------------ sections open as you reach them
  // Section 1 starts open; "Continue" closes a section and opens the next one.
  // Any heading can be clicked to open or close that section directly.
  function openStep(d) {
    d.open = true;
    updateStatuses();
  }
  function answered(d) {
    let n = 0;
    d.querySelectorAll("input, select, textarea").forEach((el) => {
      if (el.type === "file" || el.id === "acknowledge") return;
      if (el.type === "checkbox" || el.type === "radio") n += el.checked ? 1 : 0;
      else if (String(el.value || "").trim()) n += 1;
    });
    if (d.querySelector("#photos")) n += photos.length;
    return n;
  }
  function updateStatuses() {
    steps.forEach((d) => {
      const st = d.querySelector(".step-status");
      if (d.querySelector("#acknowledge")) st.textContent = ack.checked ? "✓ Acknowledged" : "Required to send";
      else {
        const n = answered(d);
        st.textContent = n ? `✓ ${n} answer${n === 1 ? "" : "s"}` : "";
      }
      d.classList.toggle("has-answers", !!(d.querySelector("#acknowledge") ? ack.checked : answered(d)));
    });
  }
  steps.forEach((d, i) => {
    const next = d.querySelector(".step-next");
    if (next)
      next.addEventListener("click", () => {
        d.open = false;
        const to = steps[i + 1];
        openStep(to);
        requestAnimationFrame(() => {
          to.scrollIntoView({ behavior: "smooth", block: "start" });
          const first = to.querySelector(".step-body input:not([type=file]), .step-body select, .step-body textarea");
          if (first) setTimeout(() => first.focus({ preventScroll: true }), 350);
        });
      });
    d.addEventListener("toggle", updateStatuses);
  });
  form.addEventListener("input", updateStatuses);
  form.addEventListener("change", updateStatuses);
  updateStatuses();
})();
