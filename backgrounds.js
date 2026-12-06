// Custom backgrounds: photos, 360° photospheres and skyboxes from the viewer's own files.
// Files never leave the browser: they're kept in IndexedDB (separate from the model cache, so "Clear downloads"
// leaves them alone) as a small library the viewer can switch between.
import * as THREE from "three";

export const MAX_ITEMS = 12;
export const KINDS = ["photo", "sphere", "skybox"];
export const DEFAULT_SETTINGS = { rotation: 0, brightness: 1, blur: 0, fit: "cover" };

// ---------- storage ----------
const DB_NAME = "ba-viewer-backgrounds", STORE = "items";
let dbPromise = null;
function db() {
  dbPromise ??= new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: "id" });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  }).catch((e) => { console.warn("[backgrounds] IndexedDB unavailable, backgrounds won't be remembered:", e); return null; });
  return dbPromise;
}
function tx(mode, fn) {
  return db().then((d) => d && new Promise((resolve, reject) => {
    const t = d.transaction(STORE, mode), req = fn(t.objectStore(STORE));
    t.oncomplete = () => resolve(req?.result);
    t.onerror = t.onabort = () => reject(t.error);
  }));
}
export const listItems = () => tx("readonly", (s) => s.getAll()).then((r) => (r ?? []).sort((a, b) => a.added - b.added)).catch(() => []);
export const saveItem = (item) => tx("readwrite", (s) => s.put(item));
export const deleteItem = (id) => tx("readwrite", (s) => s.delete(id)).catch(() => {});

// ---------- reading files ----------
// Cube faces in three.js order (+x, -x, +y, -y, +z, -z), recognised from common file-name conventions.
const FACE_NAMES = [
  /(^|[^a-z])(px|posx|pos_x|right|rt)([^a-z]|$)/i, /(^|[^a-z])(nx|negx|neg_x|left|lf)([^a-z]|$)/i,
  /(^|[^a-z])(py|posy|pos_y|top|up)([^a-z]|$)/i, /(^|[^a-z])(ny|negy|neg_y|bottom|down|dn)([^a-z]|$)/i,
  /(^|[^a-z])(pz|posz|pos_z|front|ft)([^a-z]|$)/i, /(^|[^a-z])(nz|negz|neg_z|back|bk)([^a-z]|$)/i,
];
// Six files whose names cover every face once, in face order; otherwise null.
export function sixFaces(files) {
  if (files.length !== 6) return null;
  const base = (f) => f.name.replace(/\.[^.]+$/, "");
  const out = FACE_NAMES.map((re) => files.filter((f) => re.test(base(f))));
  return out.every((m) => m.length === 1) && new Set(out.map((m) => m[0])).size === 6 ? out.map((m) => m[0]) : null;
}

// Cross layouts: [col, row] of each face in a 4×3 (horizontal) or 3×4 (vertical) grid, in face order.
const CROSS_H = [[2, 1], [0, 1], [1, 0], [1, 2], [1, 1], [3, 1]];
const CROSS_V = [[2, 1], [0, 1], [1, 0], [1, 2], [1, 1], [1, 3]]; // -z sits upside down below -y
const crossOf = (w, h) => (Math.abs(w / h - 4 / 3) < 0.02 ? CROSS_H : Math.abs(w / h - 3 / 4) < 0.02 ? CROSS_V : null);

// a small copy of an image for analysis and thumbnails
async function small(blob, max) {
  const bmp = await createImageBitmap(blob);
  const k = Math.min(1, max / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(bmp.width * k));
  c.height = Math.max(1, Math.round(bmp.height * k));
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  const size = { w: bmp.width, h: bmp.height };
  bmp.close();
  return { canvas: c, ...size };
}

// A 4:3 / 3:4 image is a cross-layout skybox when the cells outside the cross are empty (transparent or one flat colour).
function looksLikeCross(canvas, layout) {
  const cols = layout === CROSS_H ? 4 : 3, rows = layout === CROSS_H ? 3 : 4;
  const used = new Set(layout.map(([c, r]) => `${c},${r}`));
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const cw = canvas.width / cols, ch = canvas.height / rows;
  let ref = null;
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    if (used.has(`${c},${r}`)) continue;
    const d = ctx.getImageData(Math.floor(c * cw + cw * 0.1), Math.floor(r * ch + ch * 0.1), Math.max(1, Math.floor(cw * 0.8)), Math.max(1, Math.floor(ch * 0.8))).data;
    for (let i = 0; i < d.length; i += 4) {
      if (d[i + 3] < 16) continue; // transparent counts as empty
      const px = [d[i], d[i + 1], d[i + 2]];
      ref ??= px;
      if (Math.abs(px[0] - ref[0]) + Math.abs(px[1] - ref[1]) + Math.abs(px[2] - ref[2]) > 24) return false;
    }
  }
  return true;
}

// Guess the kind of a single image: 2:1 → photosphere, an empty-cornered cross → skybox, anything else → photo.
export async function analyse(blob) {
  const { canvas, w, h } = await small(blob, 256);
  let kind = "photo";
  if (Math.abs(w / h - 2) < 0.1) kind = "sphere";
  else if (crossOf(w, h) && looksLikeCross(canvas, crossOf(w, h))) kind = "skybox";
  return { kind, w, h };
}

// Thumbnail: a ~160 px JPEG. Skyboxes from six files show their front face.
export async function makeThumb(blob) {
  const { canvas } = await small(blob, 160);
  return new Promise((resolve) => canvas.toBlob((b) => resolve(b), "image/jpeg", 0.8));
}

// ---------- textures ----------
async function bitmap(blob, max, flip) {
  const probe = await createImageBitmap(blob);
  const k = Math.min(1, max / Math.max(probe.width, probe.height));
  const opts = { imageOrientation: flip ? "flipY" : "from-image", premultiplyAlpha: "none" };
  if (k < 1) Object.assign(opts, { resizeWidth: Math.round(probe.width * k), resizeHeight: Math.round(probe.height * k), resizeQuality: "high" });
  probe.close();
  return createImageBitmap(blob, opts);
}

// Builds the texture for an item. Returns { texture, aspect } (aspect: width / height, photos only).
export async function buildTexture(item, maxSize) {
  if (item.kind === "skybox") {
    const faceMax = Math.min(2048, maxSize);
    let faces;
    if (item.files.length === 6) {
      faces = await Promise.all(item.files.map(async (f) => {
        const b = await bitmap(f, faceMax, false);
        const c = document.createElement("canvas");
        c.width = b.width; c.height = b.height;
        c.getContext("2d").drawImage(b, 0, 0);
        b.close();
        return c;
      }));
    } else {
      const src = await createImageBitmap(item.files[0]);
      const layout = crossOf(src.width, src.height) ?? CROSS_H;
      const cols = layout === CROSS_H ? 4 : 3, rows = layout === CROSS_H ? 3 : 4;
      const fw = src.width / cols, fh = src.height / rows, size = Math.min(faceMax, Math.round(fw));
      faces = layout.map(([c, r], i) => {
        const cv = document.createElement("canvas");
        cv.width = cv.height = size;
        const ctx = cv.getContext("2d");
        if (layout === CROSS_V && i === 5) { ctx.translate(size, size); ctx.rotate(Math.PI); }
        ctx.drawImage(src, c * fw, r * fh, fw, fh, 0, 0, size, size);
        return cv;
      });
      src.close();
    }
    const tex = new THREE.CubeTexture(faces);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return { texture: tex };
  }
  const img = await bitmap(item.files[0], maxSize, true);
  const tex = new THREE.Texture(img);
  tex.flipY = false; // already flipped while decoding (ImageBitmaps ignore flipY)
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.anisotropy = 4;
  if (item.kind === "sphere") tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.needsUpdate = true;
  return { texture: tex, aspect: img.width / img.height };
}

// ---------- the photo backdrop ----------
// A screen-filling quad drawn behind everything, fitted to whatever viewport it's rendered into (main view, export
// frame), so a photo stays put while the camera moves. "cover" fills and crops; "contain" shows the whole photo
// with the background colour around it. Blur samples a smaller mip level.
export function makePhotoBackdrop() {
  const uniforms = {
    uMap: { value: null }, uImgAspect: { value: 1 }, uViewAspect: { value: 1 }, uContain: { value: 0 },
    uColor: { value: new THREE.Color() }, uIntensity: { value: 1 }, uBias: { value: 0 },
  };
  const mat = new THREE.ShaderMaterial({
    uniforms, depthTest: false, depthWrite: false, toneMapped: false,
    vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy * 2.0, 0.999, 1.0); }",
    fragmentShader: `
      uniform sampler2D uMap; uniform float uImgAspect, uViewAspect, uContain, uIntensity, uBias; uniform vec3 uColor;
      varying vec2 vUv;
      void main() {
        float r = uViewAspect / uImgAspect; // > 1: the view is wider than the photo
        vec2 s = uContain > 0.5 ? (r > 1.0 ? vec2(r, 1.0) : vec2(1.0, 1.0 / r)) : (r > 1.0 ? vec2(1.0, 1.0 / r) : vec2(r, 1.0));
        vec2 uv = (vUv - 0.5) * s + 0.5;
        vec3 c = (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) ? uColor : texture2D(uMap, uv, uBias).rgb * uIntensity;
        gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
      }`,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
  quad.frustumCulled = false;
  quad.renderOrder = -1e9;
  quad.visible = false;
  const vp = new THREE.Vector4();
  quad.onBeforeRender = (renderer) => {
    renderer.getCurrentViewport(vp);
    uniforms.uViewAspect.value = vp.z / Math.max(1, vp.w);
  };
  return { quad, uniforms };
}
