# Blue Archive Model Viewer

A static, single-page 3D viewer for Blue Archive student models. It runs entirely in the browser, so it can be hosted on GitHub Pages.

- Models are streamed from [kotonbu/BlueArchiveModels](https://github.com/kotonbu/BlueArchiveModels) (a fork of [lihaohong6/BlueArchiveModels](https://github.com/lihaohong6/BlueArchiveModels) with extra models, animations and fixes), pinned to the commit recorded in `models.json`.
- **Mix and match:** play any student's animations on any other student. Use the sidebar's **Motion** tab, or the "Motion from" chip. The motion student plays the animation, and each bone's world-space rotation (relative to rest) is copied onto the shown model every frame, with root movement scaled to the model's height. The motion student's weapon and props come along, and the model's mouth plays the motion student's mouth shapes and textures. Bones only the model has (unique hair, tails) follow the model's own idle.
- **Interactions** (the menu under Animation):
  - **Furniture:** the game's cafe furniture interactions, with the furniture and every participating student. Shared interactions load the other students too, and where the game splits a piece's seats into separate groups (the Tea Party Table, the Mission Desk…) an "all together" version is added. Furniture names come from SchaleDB (`furniture-names.json`).
  - **Victory:** paired victory poses (`Victory_Start/End_Interaction`), grouped per `victory-interactions.json` (from the game's CharacterVictoryInteraction table, plus groups that table doesn't list yet).
  - Any participant can be played by any model (pick from the list via their pill; motion swap does the rest), each with its own halo and props settings, and interactions keep running when the main model changes.
- 2D icons from [SchaleDB](https://schaledb.com), and the [Blue Archive wiki](https://bluearchive.fandom.com) for characters SchaleDB lacks, bundled in `icons/`.
- Each model is downloaded once and kept in the browser's Cache Storage. Later visits load it instantly, with no network request.
- Every built-in animation is listed: Cafe, Formation, Exs, Normal/Kneel attacks, Victory, and more.
- Controls: play/pause, scrubbing, speed and loop. **Keep camera** (on by default, remembered) leaves the view where it is when you switch students; **Reset camera** reframes.
- Mouth shapes can be animated or forced.
- **Backgrounds** (<kbd>B</kbd>): a colour, or your own images: a photo (fill or whole image), a 360° photosphere (2:1 equirectangular) or a skybox (six face images named px/nx/py/ny/pz/nz or right/left/top/bottom/front/back, or one cross-layout image), with rotation, brightness and blur. Pick files or drop them on the view. A **3D environment** can go in front of it: any furniture piece from the fork (stages, pools, the Gehenna balcony…), picked from a searchable grid of icons (SchaleDB's, or renders of the model for field props, in `icons/furniture/`), or your own `.glb` scene. Its **Shader** can follow the students' (the default for furniture), keep the file's own materials (the default for uploads) or always be Simple Toon or MX. It's placed with scale, rotation, offsets and height, with **Snap to floor** to stand the students on it. Furniture environments are kept in links (`&env=<id>`). Your images and scenes stay in your browser (IndexedDB, up to 12, kept apart from the model cache) and are included in exports unless the background is transparent.
- Shader mode selector: **Simple Toon**, **Blue Archive (MX)** (WebGL/GLSL port of [MozziDog/BlueArchiveShaders](https://github.com/MozziDog/BlueArchiveShaders) with `MX_C-Body`, `MX_C-Face`, `MX_C-Hair`, `MX_C-EyeMouth`, `MX_C-Eyebrow`, `MX_C-Halo`, colored outlines, and a live `⚙` tuning panel), or **Standard (GLB)**; outlines can be toggled; the halo and headgear (hats, masks, glasses, headsets) can each come from the model, the motion student, or be hidden; accessories (e.g. bags) and props can be hidden. The background colour is remembered.
- **Export** dialog, rendered frame by frame off screen (any size up to 3840 px, viewport or fixed aspect, optional transparent background and ground shadow; framing either "Fit to model" — the model's bounds over the whole exported range, with adjustable padding — or the current view):
  - **PNG** still (or copy to clipboard)
  - **APNG** (lossless, full transparency)
  - **GIF** (shared palette, 1-bit transparency)
  - **Animated WebP** (needs a browser that encodes WebP: Chrome, Edge, Firefox)
  - **WebM** video (VP9 via WebCodecs; transparency is stored as an alpha side stream)
  - Animated exports take a frame rate and a start/end range, and play at the current speed.
- Links are shareable: `#model=Yuuka&motion=Hoshino&anim=Exs`, or with an interaction `#model=Hibiki+(Cheerleader)&furniture=<id>&with=<slot>:<model>`.
- **Search by category:** besides names, the student search takes `school trinity` (or `school:trinity`), `club veritas`, `role healer`, `type special`, `position front`, `attack mystic`, `armor heavy`, `weapon sr` and `star 3`, combined freely (`school gehenna weapon sr`). A school or club name, or other category value, on its own works too (`trinity`, `healer`), and values can be typed in any of the viewer's languages (`トリニティ`, `三一`, `트리니티`). The data is SchaleDB's, in `student-info.json`.
- Light / dark / system theme, a random-pick button (model or motion, within the current search), a swap button for model ⇄ motion student, and frame-by-frame stepping.
- Keyboard shortcuts (press <kbd>?</kbd> in the app for the list): Space play/pause, ←/→ step a frame (Shift: 10), L loop, R reset camera, F face close-up, X swap, N random, M Model/Motion tab, / search, S student list, H controls, T theme, E export.

three.js 0.182.0 is loaded from jsDelivr via an import map. There is no build step.

## FAQ

### A student looks wrong when using another student's motion. Will you fix it?

Usually not, for two reasons.

**1. The animations weren't made for that body.** Each animation in the game is made for one student's model: their height, body shape, hair, clothes and props. A motion swap copies one student's animation onto another student's skeleton bone by bone. When the two are built differently, you get things like:

- arms or legs passing through skirts, coats, wings, tails or long hair
- hands that don't line up with a weapon or prop, or props floating in the air
- extra parts (wings, tails, jackets, hoods) that stay still or bend oddly, because the motion student doesn't have them
- feet sliding or floating, or students sitting above or inside furniture, because of height differences
- faces and mouths that don't match, since expressions are tied to each student's own model

None of these are bugs in the usual sense. The viewer is doing what you asked: playing animations on a model they were never made for.

**2. There are far too many combinations to check.** With over 300 students able to take each other's motions, there are:

- about **8 million** single-student combinations (student × motion × animation × headgear setting)
- about **1.8 trillion** once multi-student furniture, victory and field interactions are counted, where each slot can hold any student

Fixing one pairing by hand often breaks another, and there's no way to test even a small share of them. Problems that only show up with one particular combination will generally be left as they are.

**What I *will* look at:**

- a student who doesn't animate correctly with **their own** motions
- the viewer crashing, failing to load, or a model stuck in a T-pose
- problems that affect **many** students or swaps the same way, such as a whole type of prop, hair or headgear behaving wrongly across the board

If you're not sure which kind your bug is, check the student with their own motion first. If it looks right there, it's a motion-swap limitation.

## Run locally

```sh
python3 -m http.server 8000
# open http://127.0.0.1:8000/
```

Opening `index.html` as a `file://` URL won't work, because ES modules and Cache Storage need http(s).

## Publish on GitHub Pages

1. Push this folder as the root of a repository.
2. Under **Settings → Pages**, choose **Deploy from a branch**, pick `main` and `/ (root)`.
3. The site appears at `https://<user>.github.io/<repo>/`. All paths are relative, so it works under the subfolder.

## Update the model list

```sh
python3 tools/make_manifest.py --check   # compare the fork's latest commit with models.json, write nothing
python3 tools/make_manifest.py           # rewrite models.json from kotonbu/BlueArchiveModels, fetch new SchaleDB icons
```

Then run `python3 tools/make_furniture_icons.py` (icons for new furniture) and `python3 tools/make_student_info.py` to refresh `student-info.json` (schools, clubs, roles… for category search). Commit the new `models.json` and `student-info.json`. Models that changed get new URLs (new commit), so browsers download them fresh. Old copies stay cached until the visitor uses "Clear downloads".

New characters SchaleDB has no student icon for need a wiki icon saved as `icons/npc_<name>.webp` and an entry in `WIKI_ICONS` in the script; it reports any model left without an icon. `EXCLUDE` lists models in the repository that the viewer leaves out, and `BASE` groups files named differently from their student.

## Notes

- Six variants are the same 3D model as another entry and only add animations (e.g. Arisu (Battle) (Carrier), Toki (Battle) (Scenario)). They're hidden from the list, and their clips appear in the main entry's animation list with a suffix like "Idle (Carrier)". The table is `MERGE` in `tools/make_manifest.py`.
- Some models contain alternate copies of parts that the game switches between (e.g. Kisaki's `Body02`, Niko's `Hand02`, Shigure (Hot Spring)'s cut-in body, Tsukuyo's tree disguise). The files only mark these with a `switchN` extra, so the viewer hides an alternate when it's a higher-numbered twin sitting on top of another part, or a second full body (head-to-feet) next to the plain `…_Body`.
- Icons are matched to models by name, translating the model repo's outfit names to SchaleDB's ("Bunny Girl" → "Bunny", "Battle" → "Armed", …). Model-only variants such as "(Carrier)" or "(Cut-in)" use their outfit's icon. Characters SchaleDB has no student icon for (bosses, NPCs, mobs) use icons from the [Blue Archive wiki](https://bluearchive.fandom.com), saved as `icons/npc_*.webp`.
- A few models have a second body with its own mouths (Shigure (Hot Spring)'s cut-in body, Tsukuyo's disguise), named `Mouth2_…`. Each mouth set follows the body that shares its skeleton and is hidden with it.
- **Simple Toon** is a generic 3-band toon approximation; **Blue Archive (MX)** ports [MozziDog/BlueArchiveShaders](https://github.com/MozziDog/BlueArchiveShaders) (`MX_C-*` passes + distance-adaptive tinted outlines) using procedural fallbacks where the source GLBs lack mask/hair-specular textures.
- **Furniture interactions** come from the fork's `furniture/` folder: the furniture models, each student's interaction motions, and `cafe_interactions.json`, which holds every interaction's timeline (clip segments for the furniture and each student, and mouth changes). The viewer splices each timeline into one looping clip per participant. Where the game splits one piece's seats into separate groups (the Tea Party Table, the Mission Desk…), an "all together" version is added. The timelines' prop show/hide events and spawned effects aren't reproduced.
- **Victory interactions** stand on the game's own victory stage: the slot transforms that `Timeline_Victory`'s timeline applies at runtime (slots 1–4 in a shallow arc, left to right from the camera, each turned slightly inward; Special slots 5 and 6 share the spots of slots 2 and 3), with each student's clip playing relative to her slot. Groups come from the game's `CharacterVictoryInteractionExcel` table (via a 2025 public copy). Newer groups that copy doesn't list follow the same rule: Strikers in slots 2–4, a Special in slot 5.
- Model assets belong to their respective owners (Nexon Games / Yostar). This project only views files hosted by the repository above.
