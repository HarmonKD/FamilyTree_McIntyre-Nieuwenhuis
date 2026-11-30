"""
Photos cut out of photo pages and binder pages, so each one can be viewed on
its own (with any caption printed next to it).

Each entry:
    src      the original picture, relative to the "Family Tree" folder
    box      [left, top, right, bottom] in percent of the upright picture
             (after the camera's orientation and build.ROTATE are applied)
    turn     optional extra rotation for the cut-out, in degrees
             counter-clockwise (-90 = a quarter-turn to the right) — for pages
             that were photographed sideways
    caption  what the photo shows, including the text printed with it
    subcaption  optional second line under the caption
    people   who is in it, so it is shown on each of their family pages:
               "family-id"                the couple
               "family-id:husband" / ":wife"
               "family-id:child:Name, Name"           (first names)
               "family-id:grandchild:Name, Name"      (children's children)
               "family-id:greatgrandchild:Name B., …" (a surname or its first letters narrows it)
             A person is shown both in the family they grew up in and in the
             family they started.
    tagged   optional: more people in it, by name, the same way as a "People:"
             line on a family sheet (e.g. ["Kyle Harmon", "Mason Harmon"]); the
             photo is shown on their family pages too
    home     family to show it on when nobody in it is in the tree (also where
             names in "tagged" are looked for first)
"""

DOCX = "drive-download-20261124T004702Z-1-001"
KG = "klaas-and-grace-nieuwenhuis"
KG_CHILDREN = f"{KG}:child:John, Fannie, William, Bertha, Dorothy, Margaret, Walter, Florence, Herman, Nellie, Evelyn, Burnell"

CROPS = [
    # ---- photo page IMG_0087 (Nieuwenhuis / McIntyre) -----------------------
    {"src": f"{DOCX}/IMG_0087.HEIC", "box": [15, 5, 52, 29], "caption": "Jannes & Fenna Nieuwenhuis",
     "people": [f"{KG}:husband"]},
    {"src": f"{DOCX}/IMG_0087.HEIC", "box": [60, 5, 92, 38], "caption": "Nellie McIntyre",
     "people": ["george-and-nellie-mcintyre:wife"]},
    {"src": f"{DOCX}/IMG_0087.HEIC", "box": [13, 28, 52, 53], "caption": "Klaas & Grace Nieuwenhuis",
     "people": [KG]},
    {"src": f"{DOCX}/IMG_0087.HEIC", "box": [54, 45, 96, 75], "caption": "Donald McIntyre family",
     "people": ["donald-and-evelyn-mcintyre"]},
    {"src": f"{DOCX}/IMG_0087.HEIC", "box": [0, 54, 56, 92], "caption": "Nellie McIntyre family",
     "people": ["george-and-nellie-mcintyre"]},

    # ---- IMG_0088 newspaper clipping "Changing Times" ---------------------------
    {"src": f"{DOCX}/IMG_0088.HEIC", "box": [3, 10, 97, 83],
     "caption": "“Changing Times” newspaper clipping: the Klaas Nieuwenhuis family, about 1925–26 "
                "(the article names everyone in the photo)",
     "people": [KG, KG_CHILDREN]},

    # ---- photo page IMG_0089 (Brokofsky / Hieb / Hubner / Nieuwenhuis) -----------
    {"src": f"{DOCX}/IMG_0089.HEIC", "box": [13, 13, 43, 46.5], "caption": "Melvin Brokofsky",
     "people": ["melvin-and-pearl-brokofsky:husband"]},
    {"src": f"{DOCX}/IMG_0089.HEIC", "box": [45, 9, 87, 47], "caption": "Dorothy Hieb",
     "people": ["adolph-and-dorothy-hieb:wife"]},
    {"src": f"{DOCX}/IMG_0089.HEIC", "box": [4, 49, 47, 87], "caption": "Margaret Hubner",
     "people": ["adolph-and-margaret-hubner:wife"]},
    {"src": f"{DOCX}/IMG_0089.HEIC", "box": [48, 48, 89, 89], "caption": "Walter & Leona Nieuwenhuis",
     "people": ["walter-and-leona-nieuwenhuis"]},

    # ---- photo page IMG_0090 (group photos with name lists) ----------------------
    {"src": f"{DOCX}/IMG_0090.HEIC", "box": [10, 8, 94, 35],
     "caption": "Klaas & Grace's children: Evelyn, John, Fannie, Walter, Burnell, Nellie, William, Maggie",
     "people": [f"{KG}:child:Evelyn, John, Fannie, Walter, Burnell, Nellie, William, Margaret"]},
    {"src": f"{DOCX}/IMG_0090.HEIC", "box": [5, 34, 94, 66],
     "caption": "Grandchildren: Clarice, Lyle, Cleo, Bruce, Raeburn, Donald, Luella, Melvin, Melba, Gwendolyn, "
                "Joan, Violet, Sandra, Bernita, Harold, Marilyn, Burnell, Grace, Vernell, Roxanna, Paul, Relda",
     "people": [KG, f"{KG}:grandchild:Clarice, Lyle, Cleo, Bruce, Raeburn, Donald, Luella, Melvin, Melba, "
                    "Gwendolyn, Joan, Violet, Sandra, Bernita, Harold, Marilyn, Burnell, Grace, Vernell, "
                    "Roxanna, Paul, Relda"]},
    {"src": f"{DOCX}/IMG_0090.HEIC", "box": [10, 66, 96, 99],
     "caption": "Great-grandchildren: Roderick, Larry B., Curtis, Jack, Larry S., Rose, Rhonda",
     "people": [KG, f"{KG}:greatgrandchild:Roderick Brokofsky, Larry B., Curtis, Jack, Larry S., Rose, Rhonda"]},

    # ---- photo page IMG_0091 (McIntyre / Utterback / Nieuwenhuis) ----------------
    {"src": f"{DOCX}/IMG_0091.HEIC", "box": [22, 8, 46, 38], "caption": "Florence & Walter McIntyre",
     "people": ["walter-and-florence-mcintyre"]},
    {"src": f"{DOCX}/IMG_0091.HEIC", "box": [46, 8, 79, 37.5], "caption": "Maggie, Dorothy and Bertha",
     "people": [f"{KG}:child:Margaret, Dorothy, Bertha"]},
    {"src": f"{DOCX}/IMG_0091.HEIC", "box": [18, 36, 48, 67.5], "caption": "Nellie McIntyre",
     "people": ["george-and-nellie-mcintyre:wife"]},
    {"src": f"{DOCX}/IMG_0091.HEIC", "box": [47, 45, 88, 90], "caption": "Burnell Nieuwenhuis family",
     "people": ["burnell-and-nora-nieuwenhuis"]},
    {"src": f"{DOCX}/IMG_0091.HEIC", "box": [11, 68, 49, 96.5], "caption": "Evelyn & Melvin Utterback",
     "people": ["jesse-and-evelyn-utterback"]},

    # ---- photo page IMG_0092 (early Nieuwenhuis family) --------------------------
    {"src": f"{DOCX}/IMG_0092.HEIC", "box": [13, 3, 74, 33],
     "caption": "Fannie, Bill, John, Walter, Maggie, Dorothy and Bertha",
     "people": [f"{KG}:child:Fannie, William, John, Walter, Margaret, Dorothy, Bertha"]},
    {"src": f"{DOCX}/IMG_0092.HEIC", "box": [4, 33, 48, 88.5],
     "caption": "Bertha Lubbinge Metter, Klaas & Grace Nieuwenhuis",
     "people": [KG]},
    {"src": f"{DOCX}/IMG_0092.HEIC", "box": [46, 33, 89, 87.5],
     "caption": "Maggie, Bertha, Dorothy & Walter Nieuwenhuis",
     "people": [f"{KG}:child:Margaret, Bertha, Dorothy, Walter"]},

    # ---- photo page IMG_0093 (Oorlog / Hubner / Nieuwenhuis) ---------------------
    {"src": f"{DOCX}/IMG_0093.HEIC", "box": [9, 3.5, 47, 46], "caption": "Ruth & Francis Oorlog",
     "people": ["george-and-fannie-oorlog:child:Ruth, Francis"]},
    {"src": f"{DOCX}/IMG_0093.HEIC", "box": [46, 2.5, 87, 44], "caption": "Maggie Hubner",
     "people": ["adolph-and-margaret-hubner:wife"]},
    {"src": f"{DOCX}/IMG_0093.HEIC", "box": [4, 45.5, 51, 98.5],
     "caption": "Florence, Maggie, Bertha, Dorothy, Walter & Fido",
     "people": [f"{KG}:child:Florence, Margaret, Bertha, Dorothy, Walter"]},
    {"src": f"{DOCX}/IMG_0093.HEIC", "box": [49, 48.5, 92, 99], "caption": "Clyde – Bill – Klaas & Grace Nieuwenhuis",
     "people": [KG, f"{KG}:child:William"]},

    # ---- photos on the c. 1987 family-history pages -----------------------------
    {"src": f"{DOCX}/IMG_0094.HEIC", "box": [67, 58.5, 99.5, 99.5], "caption": "Roland Hieb family",
     "people": ["roland-and-constance-hieb"]},
    {"src": f"{DOCX}/IMG_0095.HEIC", "box": [27, 51.5, 70, 94.5],
     "caption": "Klaas & Grace Nieuwenhuis (photo on the family-history page; no caption)",
     "people": [KG]},

    # ---- photo page IMG_0096 (Van Gerpen) — photographed sideways -----------------
    {"src": f"{DOCX}/IMG_0096.HEIC", "box": [11, 23, 45.5, 86], "turn": -90,
     "caption": "Grace Nieuwenhuis, Fannie Oorlog, Francis Oorlog and Fenna Frey Van Gerpen",
     "people": [f"{KG}:wife", "george-and-fannie-oorlog:wife", "george-and-fannie-oorlog:child:Francis",
                "william-and-fenna-van-gerpen:wife"]},
    {"src": f"{DOCX}/IMG_0096.HEIC", "box": [46.5, 16, 98.5, 88], "turn": -90,
     "caption": "Grace & brother Bill Van Gerpen",
     "people": [f"{KG}:wife", "william-and-fenna-van-gerpen:child:William"]},

    # ---- photo page IMG_0097 (cemetery headstones) — sideways ---------------------
    {"src": f"{DOCX}/IMG_0097.HEIC", "box": [6, 26, 57, 72], "turn": -90,
     "caption": "Headstone of Jannes & Boukje Nieuwenhuis — Harrison, South Dakota cemetery",
     "people": [f"{KG}:husband"]},
    {"src": f"{DOCX}/IMG_0097.HEIC", "box": [58, 16, 93, 77], "turn": -90,
     "caption": "Headstone of Klaas (1874–1957) & Grace (1876–1946) Nieuwenhuis — Lakeview, South Dakota cemetery",
     "people": [KG]},

    # ---- photo page IMG_0098 (Nieuwenhuis / Oorlog / Brokofsky) — sideways --------
    {"src": f"{DOCX}/IMG_0098.HEIC", "box": [16, 19, 45, 44], "turn": -90, "caption": "Fannie & George Oorlog",
     "people": ["george-and-fannie-oorlog"]},
    {"src": f"{DOCX}/IMG_0098.HEIC", "box": [14, 45, 43, 72], "turn": -90, "caption": "John & Belle Nieuwenhuis",
     "people": ["john-and-belle-nieuwenhuis"]},
    {"src": f"{DOCX}/IMG_0098.HEIC", "box": [45, 17, 89, 50], "turn": -90, "caption": "Bertha & Melvin Brokofsky",
     "people": ["david-and-bertha-brokofsky:wife", "melvin-and-pearl-brokofsky:husband"]},
    {"src": f"{DOCX}/IMG_0098.HEIC", "box": [44, 48, 89, 89], "turn": -90, "caption": "Bill & Frony Nieuwenhuis",
     "people": ["william-and-frony-nieuwenhuis"]},

    # ---- binder military pages ----------------------------------------------------
    {"src": "Moms binder/Walter McIntyre/David & Raeburn Drake/IMG_0277.HEIC", "box": [32, 25, 74, 69],
     "caption": "David L. Drake — U.S. Navy", "people": ["david-and-raeburn-drake:husband"]},
    {"src": "Moms binder/VanGerpen/John & Belle Nieuwenhuis/IMG_0278.HEIC", "box": [7, 1, 94, 94],
     "caption": "Human Statue of Liberty, Camp Dodge, World War I — 18,000 men posed; John Nieuwenhuis is in the flame",
     "people": ["john-and-belle-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/John & Belle Nieuwenhuis/IMG_0279.HEIC", "box": [2, 1, 74, 70],
     "caption": "John K. Nieuwenhuis — World War I, 1918 — U.S. Army", "people": ["john-and-belle-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/John & Belle Nieuwenhuis/IMG_0280.HEIC", "box": [4, 1, 37, 48],
     "caption": "World War I photo from John K. Nieuwenhuis's military page (1 of 3)",
     "people": ["john-and-belle-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/John & Belle Nieuwenhuis/IMG_0280.HEIC", "box": [38, 21, 72, 65],
     "caption": "World War I photo from John K. Nieuwenhuis's military page (2 of 3)",
     "people": ["john-and-belle-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/John & Belle Nieuwenhuis/IMG_0280.HEIC", "box": [69, 49, 99, 94],
     "caption": "World War I photo from John K. Nieuwenhuis's military page (3 of 3)",
     "people": ["john-and-belle-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/Earl & Leola Ridgway/IMG_0281.HEIC", "box": [30, 22, 74, 74],
     "caption": "Earl D. Ridgway — World War II, 1941–1945 — U.S. Navy", "people": ["earl-and-leola-ridgway:husband"]},
    {"src": "Moms binder/VanGerpen/Earl & Leola Ridgway/IMG_0282.HEIC", "box": [35, 23, 78, 72],
     "caption": "Roger E. Ridgway — U.S. Navy 1956–1958", "people": ["earl-and-leola-ridgway:child:Rodger"]},
    {"src": "Moms binder/VanGerpen/Earl & Leola Ridgway/IMG_0283.HEIC", "box": [27, 23, 68, 73],
     "caption": "Daniel W. Ridgway — U.S. Army, 1989–present (not listed on a family sheet)",
     "home": "earl-and-leola-ridgway"},
    {"src": "Moms binder/VanGerpen/Earl & Leola Ridgway/IMG_0284.HEIC", "box": [35, 28, 70, 70],
     "caption": "Gary L. Ridgway — U.S. Navy 1957–1962", "people": ["earl-and-leola-ridgway:child:Gary"]},
    {"src": "Moms binder/VanGerpen/Melvin & Pearl Brokofsky/IMG_0285.HEIC", "box": [28, 46, 70, 93],
     "caption": "Melvin B. Brokofsky — U.S. Army 1941–1943", "people": ["melvin-and-pearl-brokofsky:husband"]},
    {"src": "Moms binder/VanGerpen/Melvin & Pearl Brokofsky/IMG_0286.HEIC", "box": [31, 25, 73, 70],
     "caption": "Larry W. Brokofsky — U.S. Army 1966–1968", "people": ["melvin-and-pearl-brokofsky:child:Larry"]},
    {"src": "Moms binder/Walter McIntyre/Clayton & Frances McIntyre/IMG_0287.HEIC", "box": [28, 24, 69, 64],
     "caption": "Clayton B. McIntyre (spelled “McIntye” on the page) — U.S. Army",
     "people": ["clayton-and-frances-mcintyre:husband"]},
    {"src": "Moms binder/George McIntyre/James & Donna McIntyre/IMG_0288.HEIC", "box": [59, 29, 90, 65],
     "caption": "James K. McIntyre — U.S. Navy 1955–1957, USS Bon Homme Richard",
     "people": ["james-and-donna-mcintyre:husband"]},
    {"src": "Moms binder/VanGerpen/Burnell & Nora Nieuwenhuis/IMG_0289.HEIC", "box": [31, 52, 71, 93],
     "caption": "Burnell E. Nieuwenhuis — U.S. Army 1945–1946", "people": ["burnell-and-nora-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/Burnell & Rosella Nieuwenhuis/IMG_0290.HEIC", "box": [51, 27, 94, 68],
     "caption": "Burnell E. Nieuwenhuis Jr. — U.S. Navy 1965–1969, USS Estes",
     "people": ["burnell-and-rosella-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/Paul & Shirley Nieuwenhuis/IMG_0291.HEIC", "box": [47, 29, 83, 66],
     "caption": "Paul K. Nieuwenhuis — U.S. Navy, USS Estes", "people": ["paul-and-shirley-nieuwenhuis:husband"]},
    {"src": "Moms binder/VanGerpen/Jerome & Vernelle Riewe/IMG_0292.HEIC", "box": [55, 23, 91, 64],
     "caption": "Jerome M. Riewe — U.S. Navy 1963–1967; USS Long Beach; USS North Hampton, Presidential Command Ship",
     "people": ["jerome-and-vernelle-riewe:husband"]},
    {"src": "Moms binder/VanGerpen/Jerome & Vernelle Riewe/IMG_0293.HEIC", "box": [51, 27, 87, 67],
     "caption": "Brandon Elonzae — U.S. Navy 2006 (not listed on a family sheet)", "home": "jerome-and-vernelle-riewe"},
    {"src": "Moms binder/VanGerpen/Dennis & Rebecca Thunker/IMG_0294.HEIC", "box": [24, 31, 74, 68],
     "caption": "Tell James E. Nieuwenhuis — U.S. Army 2005", "people": ["dennis-and-rebecca-thunker:child:Tell"]},

    # ---- "4 Pictures" (Added/Misc Added, November 2026): page turned 90° left (build.ROTATE) ---
    {"src": "Added/Misc Added/4 Pictures.HEIC", "box": [7, 51, 95, 98.5],
     "caption": "Evalyn Kay McIntyre's Family",
     "people": ["donald-and-evelyn-mcintyre:wife"]},
    {"src": "Added/Misc Added/4 Pictures.HEIC", "box": [5, 3, 52, 50],
     "caption": "Walter & George McIntyre with Sons",
     "subcaption": "George and Walter with sons Bruce & Clayton and Jim & Don",
     "people": ["walter-and-florence-mcintyre:husband", "george-and-nellie-mcintyre:husband",
                "walter-and-florence-mcintyre:child:Bruce, Clayton", "george-and-nellie-mcintyre:child:James, Donald"]},
    {"src": "Added/Misc Added/4 Pictures.HEIC", "box": [55, 6.5, 93, 27.5], "turn": -90,
     "caption": "Donald McIntyre - Boise Firefighter 1960's",
     "people": ["donald-and-evelyn-mcintyre:husband"]},
    {"src": "Added/Misc Added/4 Pictures.HEIC", "box": [56.5, 29, 90.5, 48], "turn": 90,
     "caption": "Young Donald McIntyre",
     "people": ["donald-and-evelyn-mcintyre:husband"]},
]
