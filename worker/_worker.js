// node_modules/@resvg/resvg-wasm/index.mjs
var wasm;
var heap = new Array(128).fill(void 0);
heap.push(void 0, null, true, false);
var heap_next = heap.length;
function addHeapObject(obj) {
  if (heap_next === heap.length)
    heap.push(heap.length + 1);
  const idx = heap_next;
  heap_next = heap[idx];
  heap[idx] = obj;
  return idx;
}
function getObject(idx) {
  return heap[idx];
}
function dropObject(idx) {
  if (idx < 132)
    return;
  heap[idx] = heap_next;
  heap_next = idx;
}
function takeObject(idx) {
  const ret = getObject(idx);
  dropObject(idx);
  return ret;
}
var WASM_VECTOR_LEN = 0;
var cachedUint8Memory0 = null;
function getUint8Memory0() {
  if (cachedUint8Memory0 === null || cachedUint8Memory0.byteLength === 0) {
    cachedUint8Memory0 = new Uint8Array(wasm.memory.buffer);
  }
  return cachedUint8Memory0;
}
var cachedTextEncoder = typeof TextEncoder !== "undefined" ? new TextEncoder("utf-8") : { encode: () => {
  throw Error("TextEncoder not available");
} };
var encodeString = typeof cachedTextEncoder.encodeInto === "function" ? function(arg, view) {
  return cachedTextEncoder.encodeInto(arg, view);
} : function(arg, view) {
  const buf = cachedTextEncoder.encode(arg);
  view.set(buf);
  return {
    read: arg.length,
    written: buf.length
  };
};
function passStringToWasm0(arg, malloc, realloc) {
  if (realloc === void 0) {
    const buf = cachedTextEncoder.encode(arg);
    const ptr2 = malloc(buf.length, 1) >>> 0;
    getUint8Memory0().subarray(ptr2, ptr2 + buf.length).set(buf);
    WASM_VECTOR_LEN = buf.length;
    return ptr2;
  }
  let len = arg.length;
  let ptr = malloc(len, 1) >>> 0;
  const mem = getUint8Memory0();
  let offset = 0;
  for (; offset < len; offset++) {
    const code = arg.charCodeAt(offset);
    if (code > 127)
      break;
    mem[ptr + offset] = code;
  }
  if (offset !== len) {
    if (offset !== 0) {
      arg = arg.slice(offset);
    }
    ptr = realloc(ptr, len, len = offset + arg.length * 3, 1) >>> 0;
    const view = getUint8Memory0().subarray(ptr + offset, ptr + len);
    const ret = encodeString(arg, view);
    offset += ret.written;
    ptr = realloc(ptr, len, offset, 1) >>> 0;
  }
  WASM_VECTOR_LEN = offset;
  return ptr;
}
function isLikeNone(x) {
  return x === void 0 || x === null;
}
var cachedInt32Memory0 = null;
function getInt32Memory0() {
  if (cachedInt32Memory0 === null || cachedInt32Memory0.byteLength === 0) {
    cachedInt32Memory0 = new Int32Array(wasm.memory.buffer);
  }
  return cachedInt32Memory0;
}
var cachedTextDecoder = typeof TextDecoder !== "undefined" ? new TextDecoder("utf-8", { ignoreBOM: true, fatal: true }) : { decode: () => {
  throw Error("TextDecoder not available");
} };
if (typeof TextDecoder !== "undefined") {
  cachedTextDecoder.decode();
}
function getStringFromWasm0(ptr, len) {
  ptr = ptr >>> 0;
  return cachedTextDecoder.decode(getUint8Memory0().subarray(ptr, ptr + len));
}
function _assertClass(instance, klass) {
  if (!(instance instanceof klass)) {
    throw new Error(`expected instance of ${klass.name}`);
  }
  return instance.ptr;
}
function handleError(f, args) {
  try {
    return f.apply(this, args);
  } catch (e) {
    wasm.__wbindgen_exn_store(addHeapObject(e));
  }
}
var BBoxFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_bbox_free(ptr >>> 0));
var BBox = class _BBox {
  static __wrap(ptr) {
    ptr = ptr >>> 0;
    const obj = Object.create(_BBox.prototype);
    obj.__wbg_ptr = ptr;
    BBoxFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    BBoxFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_bbox_free(ptr);
  }
  /**
  * @returns {number}
  */
  get x() {
    const ret = wasm.__wbg_get_bbox_x(this.__wbg_ptr);
    return ret;
  }
  /**
  * @param {number} arg0
  */
  set x(arg0) {
    wasm.__wbg_set_bbox_x(this.__wbg_ptr, arg0);
  }
  /**
  * @returns {number}
  */
  get y() {
    const ret = wasm.__wbg_get_bbox_y(this.__wbg_ptr);
    return ret;
  }
  /**
  * @param {number} arg0
  */
  set y(arg0) {
    wasm.__wbg_set_bbox_y(this.__wbg_ptr, arg0);
  }
  /**
  * @returns {number}
  */
  get width() {
    const ret = wasm.__wbg_get_bbox_width(this.__wbg_ptr);
    return ret;
  }
  /**
  * @param {number} arg0
  */
  set width(arg0) {
    wasm.__wbg_set_bbox_width(this.__wbg_ptr, arg0);
  }
  /**
  * @returns {number}
  */
  get height() {
    const ret = wasm.__wbg_get_bbox_height(this.__wbg_ptr);
    return ret;
  }
  /**
  * @param {number} arg0
  */
  set height(arg0) {
    wasm.__wbg_set_bbox_height(this.__wbg_ptr, arg0);
  }
};
var RenderedImageFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_renderedimage_free(ptr >>> 0));
var RenderedImage = class _RenderedImage {
  static __wrap(ptr) {
    ptr = ptr >>> 0;
    const obj = Object.create(_RenderedImage.prototype);
    obj.__wbg_ptr = ptr;
    RenderedImageFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RenderedImageFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_renderedimage_free(ptr);
  }
  /**
  * Get the PNG width
  * @returns {number}
  */
  get width() {
    const ret = wasm.renderedimage_width(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
  * Get the PNG height
  * @returns {number}
  */
  get height() {
    const ret = wasm.renderedimage_height(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
  * Write the image data to Uint8Array
  * @returns {Uint8Array}
  */
  asPng() {
    try {
      const retptr = wasm.__wbindgen_add_to_stack_pointer(-16);
      wasm.renderedimage_asPng(retptr, this.__wbg_ptr);
      var r0 = getInt32Memory0()[retptr / 4 + 0];
      var r1 = getInt32Memory0()[retptr / 4 + 1];
      var r2 = getInt32Memory0()[retptr / 4 + 2];
      if (r2) {
        throw takeObject(r1);
      }
      return takeObject(r0);
    } finally {
      wasm.__wbindgen_add_to_stack_pointer(16);
    }
  }
  /**
  * Get the RGBA pixels of the image
  * @returns {Uint8Array}
  */
  get pixels() {
    const ret = wasm.renderedimage_pixels(this.__wbg_ptr);
    return takeObject(ret);
  }
};
var ResvgFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_resvg_free(ptr >>> 0));
var Resvg = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    ResvgFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_resvg_free(ptr);
  }
  /**
  * @param {Uint8Array | string} svg
  * @param {string | undefined} [options]
  * @param {Array<any> | undefined} [custom_font_buffers]
  */
  constructor(svg, options, custom_font_buffers) {
    try {
      const retptr = wasm.__wbindgen_add_to_stack_pointer(-16);
      var ptr0 = isLikeNone(options) ? 0 : passStringToWasm0(options, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      var len0 = WASM_VECTOR_LEN;
      wasm.resvg_new(retptr, addHeapObject(svg), ptr0, len0, isLikeNone(custom_font_buffers) ? 0 : addHeapObject(custom_font_buffers));
      var r0 = getInt32Memory0()[retptr / 4 + 0];
      var r1 = getInt32Memory0()[retptr / 4 + 1];
      var r2 = getInt32Memory0()[retptr / 4 + 2];
      if (r2) {
        throw takeObject(r1);
      }
      this.__wbg_ptr = r0 >>> 0;
      return this;
    } finally {
      wasm.__wbindgen_add_to_stack_pointer(16);
    }
  }
  /**
  * Get the SVG width
  * @returns {number}
  */
  get width() {
    const ret = wasm.resvg_width(this.__wbg_ptr);
    return ret;
  }
  /**
  * Get the SVG height
  * @returns {number}
  */
  get height() {
    const ret = wasm.resvg_height(this.__wbg_ptr);
    return ret;
  }
  /**
  * Renders an SVG in Wasm
  * @returns {RenderedImage}
  */
  render() {
    try {
      const retptr = wasm.__wbindgen_add_to_stack_pointer(-16);
      wasm.resvg_render(retptr, this.__wbg_ptr);
      var r0 = getInt32Memory0()[retptr / 4 + 0];
      var r1 = getInt32Memory0()[retptr / 4 + 1];
      var r2 = getInt32Memory0()[retptr / 4 + 2];
      if (r2) {
        throw takeObject(r1);
      }
      return RenderedImage.__wrap(r0);
    } finally {
      wasm.__wbindgen_add_to_stack_pointer(16);
    }
  }
  /**
  * Output usvg-simplified SVG string
  * @returns {string}
  */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const retptr = wasm.__wbindgen_add_to_stack_pointer(-16);
      wasm.resvg_toString(retptr, this.__wbg_ptr);
      var r0 = getInt32Memory0()[retptr / 4 + 0];
      var r1 = getInt32Memory0()[retptr / 4 + 1];
      deferred1_0 = r0;
      deferred1_1 = r1;
      return getStringFromWasm0(r0, r1);
    } finally {
      wasm.__wbindgen_add_to_stack_pointer(16);
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
  * Calculate a maximum bounding box of all visible elements in this SVG.
  *
  * Note: path bounding box are approx values.
  * @returns {BBox | undefined}
  */
  innerBBox() {
    const ret = wasm.resvg_innerBBox(this.__wbg_ptr);
    return ret === 0 ? void 0 : BBox.__wrap(ret);
  }
  /**
  * Calculate a maximum bounding box of all visible elements in this SVG.
  * This will first apply transform.
  * Similar to `SVGGraphicsElement.getBBox()` DOM API.
  * @returns {BBox | undefined}
  */
  getBBox() {
    const ret = wasm.resvg_getBBox(this.__wbg_ptr);
    return ret === 0 ? void 0 : BBox.__wrap(ret);
  }
  /**
  * Use a given `BBox` to crop the svg. Currently this method simply changes
  * the viewbox/size of the svg and do not move the elements for simplicity
  * @param {BBox} bbox
  */
  cropByBBox(bbox) {
    _assertClass(bbox, BBox);
    wasm.resvg_cropByBBox(this.__wbg_ptr, bbox.__wbg_ptr);
  }
  /**
  * @returns {Array<any>}
  */
  imagesToResolve() {
    try {
      const retptr = wasm.__wbindgen_add_to_stack_pointer(-16);
      wasm.resvg_imagesToResolve(retptr, this.__wbg_ptr);
      var r0 = getInt32Memory0()[retptr / 4 + 0];
      var r1 = getInt32Memory0()[retptr / 4 + 1];
      var r2 = getInt32Memory0()[retptr / 4 + 2];
      if (r2) {
        throw takeObject(r1);
      }
      return takeObject(r0);
    } finally {
      wasm.__wbindgen_add_to_stack_pointer(16);
    }
  }
  /**
  * @param {string} href
  * @param {Uint8Array} buffer
  */
  resolveImage(href, buffer) {
    try {
      const retptr = wasm.__wbindgen_add_to_stack_pointer(-16);
      const ptr0 = passStringToWasm0(href, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      const len0 = WASM_VECTOR_LEN;
      wasm.resvg_resolveImage(retptr, this.__wbg_ptr, ptr0, len0, addHeapObject(buffer));
      var r0 = getInt32Memory0()[retptr / 4 + 0];
      var r1 = getInt32Memory0()[retptr / 4 + 1];
      if (r1) {
        throw takeObject(r0);
      }
    } finally {
      wasm.__wbindgen_add_to_stack_pointer(16);
    }
  }
};
async function __wbg_load(module, imports) {
  if (typeof Response === "function" && module instanceof Response) {
    if (typeof WebAssembly.instantiateStreaming === "function") {
      try {
        return await WebAssembly.instantiateStreaming(module, imports);
      } catch (e) {
        if (module.headers.get("Content-Type") != "application/wasm") {
          console.warn("`WebAssembly.instantiateStreaming` failed because your server does not serve wasm with `application/wasm` MIME type. Falling back to `WebAssembly.instantiate` which is slower. Original error:\n", e);
        } else {
          throw e;
        }
      }
    }
    const bytes = await module.arrayBuffer();
    return await WebAssembly.instantiate(bytes, imports);
  } else {
    const instance = await WebAssembly.instantiate(module, imports);
    if (instance instanceof WebAssembly.Instance) {
      return { instance, module };
    } else {
      return instance;
    }
  }
}
function __wbg_get_imports() {
  const imports = {};
  imports.wbg = {};
  imports.wbg.__wbg_new_28c511d9baebfa89 = function(arg0, arg1) {
    const ret = new Error(getStringFromWasm0(arg0, arg1));
    return addHeapObject(ret);
  };
  imports.wbg.__wbindgen_memory = function() {
    const ret = wasm.memory;
    return addHeapObject(ret);
  };
  imports.wbg.__wbg_buffer_12d079cc21e14bdb = function(arg0) {
    const ret = getObject(arg0).buffer;
    return addHeapObject(ret);
  };
  imports.wbg.__wbg_newwithbyteoffsetandlength_aa4a17c33a06e5cb = function(arg0, arg1, arg2) {
    const ret = new Uint8Array(getObject(arg0), arg1 >>> 0, arg2 >>> 0);
    return addHeapObject(ret);
  };
  imports.wbg.__wbindgen_object_drop_ref = function(arg0) {
    takeObject(arg0);
  };
  imports.wbg.__wbg_new_63b92bc8671ed464 = function(arg0) {
    const ret = new Uint8Array(getObject(arg0));
    return addHeapObject(ret);
  };
  imports.wbg.__wbg_values_839f3396d5aac002 = function(arg0) {
    const ret = getObject(arg0).values();
    return addHeapObject(ret);
  };
  imports.wbg.__wbg_next_196c84450b364254 = function() {
    return handleError(function(arg0) {
      const ret = getObject(arg0).next();
      return addHeapObject(ret);
    }, arguments);
  };
  imports.wbg.__wbg_done_298b57d23c0fc80c = function(arg0) {
    const ret = getObject(arg0).done;
    return ret;
  };
  imports.wbg.__wbg_value_d93c65011f51a456 = function(arg0) {
    const ret = getObject(arg0).value;
    return addHeapObject(ret);
  };
  imports.wbg.__wbg_instanceof_Uint8Array_2b3bbecd033d19f6 = function(arg0) {
    let result;
    try {
      result = getObject(arg0) instanceof Uint8Array;
    } catch (_) {
      result = false;
    }
    const ret = result;
    return ret;
  };
  imports.wbg.__wbindgen_string_get = function(arg0, arg1) {
    const obj = getObject(arg1);
    const ret = typeof obj === "string" ? obj : void 0;
    var ptr1 = isLikeNone(ret) ? 0 : passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len1 = WASM_VECTOR_LEN;
    getInt32Memory0()[arg0 / 4 + 1] = len1;
    getInt32Memory0()[arg0 / 4 + 0] = ptr1;
  };
  imports.wbg.__wbg_new_16b304a2cfa7ff4a = function() {
    const ret = new Array();
    return addHeapObject(ret);
  };
  imports.wbg.__wbindgen_string_new = function(arg0, arg1) {
    const ret = getStringFromWasm0(arg0, arg1);
    return addHeapObject(ret);
  };
  imports.wbg.__wbg_push_a5b05aedc7234f9f = function(arg0, arg1) {
    const ret = getObject(arg0).push(getObject(arg1));
    return ret;
  };
  imports.wbg.__wbg_length_c20a40f15020d68a = function(arg0) {
    const ret = getObject(arg0).length;
    return ret;
  };
  imports.wbg.__wbg_set_a47bac70306a19a7 = function(arg0, arg1, arg2) {
    getObject(arg0).set(getObject(arg1), arg2 >>> 0);
  };
  imports.wbg.__wbindgen_throw = function(arg0, arg1) {
    throw new Error(getStringFromWasm0(arg0, arg1));
  };
  return imports;
}
function __wbg_init_memory(imports, maybe_memory) {
}
function __wbg_finalize_init(instance, module) {
  wasm = instance.exports;
  __wbg_init.__wbindgen_wasm_module = module;
  cachedInt32Memory0 = null;
  cachedUint8Memory0 = null;
  return wasm;
}
async function __wbg_init(input) {
  if (wasm !== void 0)
    return wasm;
  if (typeof input === "undefined") {
    input = new URL("index_bg.wasm", void 0);
  }
  const imports = __wbg_get_imports();
  if (typeof input === "string" || typeof Request === "function" && input instanceof Request || typeof URL === "function" && input instanceof URL) {
    input = fetch(input);
  }
  __wbg_init_memory(imports);
  const { instance, module } = await __wbg_load(await input, imports);
  return __wbg_finalize_init(instance, module);
}
var dist_default = __wbg_init;
var initialized = false;
var initWasm = async (module_or_path) => {
  if (initialized) {
    throw new Error("Already initialized. The `initWasm()` function can be used only once.");
  }
  await dist_default(await module_or_path);
  initialized = true;
};
var Resvg2 = class extends Resvg {
  /**
   * @param {Uint8Array | string} svg
   * @param {ResvgRenderOptions | undefined} options
   */
  constructor(svg, options) {
    if (!initialized)
      throw new Error("Wasm has not been initialized. Call `initWasm()` function.");
    const font = options?.font;
    if (!!font && isCustomFontsOptions(font)) {
      const serializableOptions = {
        ...options,
        font: {
          ...font,
          fontBuffers: void 0
        }
      };
      super(svg, JSON.stringify(serializableOptions), font.fontBuffers);
    } else {
      super(svg, JSON.stringify(options));
    }
  }
};
function isCustomFontsOptions(value) {
  return Object.prototype.hasOwnProperty.call(value, "fontBuffers");
}

// ogcard.js
import RESVG_WASM from "./resvg-FJSFOL2O.wasm";
var ogReady = null;
async function ogAssets(env, url) {
  if (!ogReady) ogReady = (async () => {
    const get = async (p) => {
      const r = await env.ASSETS.fetch(new URL(p, url));
      if (!r.ok) throw new Error("missing " + p);
      return new Uint8Array(await r.arrayBuffer());
    };
    const [bold, reg] = await Promise.all([get("/_og/og-bold.ttf"), get("/_og/og-regular.ttf")]);
    await initWasm(RESVG_WASM);
    return { font: { fontBuffers: [bold, reg], defaultFontFamily: "DejaVu Sans", loadSystemFonts: false } };
  })().catch((e) => {
    ogReady = null;
    throw e;
  });
  return ogReady;
}
var xmlEsc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
function ogMeasure(fonts, text, size, bold) {
  if (!text) return 0;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="8000" height="300"><text x="0" y="150" font-family="DejaVu Sans" font-weight="${bold ? 700 : 400}" font-size="${size}">${xmlEsc(text)}</text></svg>`;
  const r = new Resvg2(svg, { font: fonts });
  const b = r.getBBox();
  const w = b ? b.x + b.width : 0;
  try {
    b && b.free();
    r.free();
  } catch (e) {
  }
  return w;
}
function ogCardSvg(fonts, title, badge) {
  const W = 1200, H = 630;
  const m = (t, s, b) => ogMeasure(fonts, t, s, b);
  const bw = m(badge, 28, true);
  const top = 212, bottom = H - 116;
  const wrap = (text, sz) => {
    const out = [];
    let cur = "";
    for (const w of String(text).split(/\s+/).filter(Boolean)) {
      const t = (cur + " " + w).trim();
      if (m(t, sz, true) <= W - 150 || !cur) cur = t;
      else {
        out.push(cur);
        cur = w;
      }
    }
    if (cur) out.push(cur);
    return out;
  };
  let size = 72, lines, lh;
  while (true) {
    lines = wrap(title, size);
    lh = Math.trunc(size * 1.2);
    if (lines.length <= 4 && lines.length * lh <= bottom - top || size <= 36) break;
    size -= 4;
  }
  while (lines.length * lh > bottom - top && lines.length > 1) {
    lines = lines.slice(0, -1);
    lines[lines.length - 1] = lines[lines.length - 1].replace(/[ .,]+$/, "") + "\u2026";
  }
  let y = top + Math.max(0, Math.floor((bottom - top - lines.length * lh) / 2));
  const heads = lines.map((ln) => {
    const el = `<text x="72" y="${y}" dominant-baseline="text-before-edge" font-family="DejaVu Sans" font-weight="700" font-size="${size}" fill="#f8fafc">${xmlEsc(ln)}</text>`;
    y += lh;
    return el;
  }).join("");
  const tag2 = "Story + ready-to-post drafts";
  const tagW = m(tag2, 28, false);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgb(11,17,32)"/><stop offset="1" stop-color="rgb(21,29,54)"/></linearGradient></defs><rect width="${W}" height="${H}" fill="url(#g)"/><rect x="0" y="0" width="16" height="${H}" fill="#22d3ee"/><text x="72" y="52" dominant-baseline="text-before-edge" font-family="DejaVu Sans" font-weight="700" font-size="34" fill="#22d3ee">Viral Post Ideas</text><rect x="72" y="124" width="${(bw + 40).toFixed(1)}" height="52" rx="26" fill="#1e293b" stroke="#334155" stroke-width="2"/><text x="92" y="133" dominant-baseline="text-before-edge" font-family="DejaVu Sans" font-weight="700" font-size="28" fill="#e2e8f0">${xmlEsc(badge)}</text>` + heads + `<line x1="72" y1="${H - 92}" x2="${W - 72}" y2="${H - 92}" stroke="#334155" stroke-width="2"/><text x="72" y="${H - 70}" dominant-baseline="text-before-edge" font-family="DejaVu Sans" font-weight="400" font-size="28" fill="#94a3b8">viralpostideas.com</text><text x="${(W - 72 - tagW).toFixed(1)}" y="${H - 70}" dominant-baseline="text-before-edge" font-family="DejaVu Sans" font-weight="400" font-size="28" fill="#94a3b8">${tag2}</text></svg>`;
}
async function renderOgCard(env, url, title, source) {
  const { font } = await ogAssets(env, url);
  const src = String(source || "").split(" \xB7 ");
  const badge = (src[0] === "Mastodon trending" && src.length > 1 ? src[1].trim() : src[0].replace(" trending", "")).trim() || "Breaking news";
  const svg = ogCardSvg(font, String(title || "").replace(/[\u0000-\u001f]/g, " "), badge);
  const img = new Resvg2(svg, { font });
  const png = img.render().asPng();
  try {
    img.free();
  } catch (e) {
  }
  return png;
}

// worker-entry.js
var idmap = null;
async function loadMap(env, url) {
  if (idmap) return idmap;
  try {
    const r = await env.ASSETS.fetch(new URL("/data/idmap.json", url));
    if (r.ok) idmap = await r.json();
  } catch (e) {
  }
  return idmap || {};
}
var SITE = "https://viralpostideas.com";
var TTL = 300;
var FEED_TIMEOUT_MS = 4500;
var SLOW_FEED_TIMEOUT_MS = 14e3;
var MAX_AGE_H = 12;
var MAX_PER_SERVICE = 5;
var MAX_ITEMS = 50;
var FOCUS_PUBS = new Set(["Fox News", "Variety", "The Wall Street Journal", "The Hollywood Reporter", "Fox Business", "CNBC", "ABC News", "Yahoo News", "People", "ESPN", "Gizmodo", "USA Today", "Deadline", "NBC News", "The Weather Channel", "CNN", "Sports Illustrated", "Associated Press", "Reuters", "UPI", "Business Insider", "Financial Times", "Page Six", "CBS News", "Entertainment Weekly", "Engadget", "HuffPost", "PBS NewsHour", "Fortune", "New York Post", "The New York Times", "MSNBC", "MSN", "Daily Mail", "BBC News", "NPR", "The Washington Post", "The Guardian", "The Hill", "Politico", "Axios", "Bloomberg", "Los Angeles Times", "NewsNation", "Time", "The Independent", "Forbes", "Newsmax", "Breitbart", "Just the News", "National Review", "RealClearPolitics", "TechCrunch"]);
// Dec 25 2026 (Daniel: Reuters and Associated Press not showing lately; add UPI, Business Insider, Financial Times, Page Six,
// CBS, ABC, NBC, Entertainment Weekly, CNBC, Engadget, AP News, Huffington Post, PBS, BuzzFeed and Fortune to Breaking News).
// These outlets are reserved into the live list, then their newest story is shown first so newer entertainment feeds cannot bury them.
var SHOW_FIRST = ["Reuters", "Associated Press", "UPI", "Business Insider", "Financial Times", "Page Six", "CBS News", "ABC News", "NBC News", "Entertainment Weekly", "CNBC", "Engadget", "HuffPost", "PBS NewsHour", "Fortune", "Fox News", "New York Post", "CNN", "MSNBC", "The New York Times", "MSN", "Yahoo News", "Daily Mail", "The Wall Street Journal", "USA Today", "BBC News", "NPR", "The Washington Post", "The Guardian", "The Hill", "Politico", "Axios", "Bloomberg", "Los Angeles Times", "NewsNation", "Time", "The Independent", "Forbes", "Newsmax", "Breitbart", "Just the News", "National Review", "RealClearPolitics", "TechCrunch"];
var BANNED = /al[ -]?jazeera|investing\.com|redstate/i; // Investing.com and RedState removed Dec 22 2026 (Daniel)
var FEEDS = [
  ["BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"],
  ["ABC News", "https://abcnews.com/abcnews/usheadlines"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/us"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/us-news"],
  ["Fox News", "https://moxie.foxnews.com/google-publisher/us.xml"],
  // CNN (added Dec 13 2026): CNN's rss.cnn.com RSS endpoints no longer respond, so use CNN's official Google News sitemap
  // (HTTP 200, direct, fresh items with news:title + news:publication_date). Parsed by the <url> branch in parseFeed.
  ["CNN", "https://www.cnn.com/sitemap/news.xml"],
  ["TMZ", "https://www.tmz.com/rss.xml"],
  // Added Dec 22 2026 (Daniel: add Fox Business): official Fox Business Google-publisher RSS, HTTP 200, 25 fresh items.
  ["Fox Business", "https://moxie.foxbusiness.com/google-publisher/latest.xml"],
  // Added Dec 22 2026 (Daniel: add People.com): People's own RSS, linked as rel=alternate rss from people.com (people.com/feed is 403).
  ["People", "https://feeds-api.dotdashmeredith.com/v1/rss/google/6bb3396f-8157-4dc5-8fcf-c1bd9d415be8"],
  // Added Dec 22 2026 (Daniel: add The Weather Channel): official news sitemap listed in weather.com robots.txt, HTTP 200, fresh items.
  ["The Weather Channel", "https://weather.com/api/payload/v1/sitemaps/en-US/news.xml"],
  // Added Dec 22 2026 (Daniel: add Sports Illustrated): official si.com RSS, HTTP 200, fresh items.
  ["Sports Illustrated", "https://www.si.com/feed"],
  // Added Dec 22 2026 (Daniel: "Focus on these for breaking news section in particular"): Variety, The Hollywood Reporter, Deadline,
  // ESPN and Gizmodo were site sources but not in the live Breaking News feeds. Official RSS feeds, HTTP 200, fresh items.
  ["Variety", "https://variety.com/feed/"],
  ["The Hollywood Reporter", "https://www.hollywoodreporter.com/feed/"],
  ["Deadline", "https://deadline.com/feed/"],
  ["ESPN", "https://www.espn.com/espn/rss/news"],
  ["Gizmodo", "https://gizmodo.com/feed"],
  // added Dec 13 2026 (Daniel: add TMZ); official TMZ RSS, HTTP 200, fresh items
  ["NPR", "https://feeds.npr.org/1003/rss.xml"],
  ["The Guardian", "https://www.theguardian.com/us-news/rss"],
  ["The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/US.xml"],
  ["The Washington Post", "https://feeds.washingtonpost.com/rss/national"],
  // Added Dec 13 2026 (Daniel: NBC News, ABC News, CBS News, The Washington Post in Breaking News). These outlets were already
  // listed, but only via desks whose newest items were hours old, so they fell outside the 40 newest. Their fresher official desks:
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/politics"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/news"],
  ["ABC News", "https://abcnews.com/abcnews/internationalheadlines"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/main"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/world"],
  ["The Washington Post", "https://feeds.washingtonpost.com/rss/politics"],
  ["Sky News", "https://feeds.skynews.com/feeds/rss/home.xml"],
  // Added Dec 14 2026 (Daniel's SEO checklist): more official public RSS feeds, live-tested HTTP 200 with fresh items.
  ["Semafor", "https://www.semafor.com/rss.xml"],
  ["DW", "https://rss.dw.com/xml/rss-en-top"],
  ["UPI", "https://rss.upi.com/news/top_news.rss"],
  ["NewsNation", "https://www.newsnationnow.com/feed/"],
  ["France 24", "https://www.france24.com/en/rss"],
  ["The Daily Beast", "https://www.thedailybeast.com/arc/outboundfeeds/rss/articles/"],
  ["PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/headlines"],
  ["The Wall Street Journal", "https://feeds.a.dj.com/rss/RSSWorldNews.xml"],
  ["New York Post", "https://nypost.com/us-news/feed/"],
  ["Washington Examiner", "https://www.washingtonexaminer.com/feed/"],
  ["The Washington Times", "https://www.washingtontimes.com/rss/headlines/news/"],
  ["National Review", "https://www.nationalreview.com/feed/"],
  ["The Daily Wire", "https://www.dailywire.com/feeds/rss.xml"],
  ["The Federalist", "https://thefederalist.com/feed/"],
  ["RealClearPolitics", "https://www.realclearpolitics.com/index.xml"],
  ["Breitbart", "https://feeds.feedburner.com/breitbart"],
  ["Daily Caller", "https://dailycaller.com/feed/"],
  ["Washington Free Beacon", "https://freebeacon.com/feed/"],
  ["The Epoch Times", "https://feed.theepochtimes.com/us/feed"],
  ["Just the News", "https://justthenews.com/rss.xml"],
  ["Townhall", "https://townhall.com/feed"],
  ["The Blaze", "https://www.theblaze.com/feeds/feed.rss"],
  ["The Daily Signal", "https://www.dailysignal.com/feed/"],
  ["The Hill", "https://thehill.com/homenews/feed/"],
  ["Politico", "https://rss.politico.com/politics-news.xml"],
  ["CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"],
  ["Axios", "https://api.axios.com/feed/"],
  ["MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"],
  ["Los Angeles Times", "https://www.latimes.com/rss2.0.xml"],
  ["Yahoo News", "https://news.yahoo.com/rss/"],
  ["Forbes", "https://www.forbes.com/business/feed/"],
  ["Time", "https://time.com/feed/"],
  // finance / markets (added Dec 11 2026), direct URLs that do not redirect
  ["Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US"],
  ["The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"],
  ["Bloomberg", "https://www.bloomberg.com/feeds/markets/news.rss"],
  ["Financial Times", "https://www.ft.com/markets?format=rss"],
  ["Benzinga", "https://www.benzinga.com/feed"],
  ["Seeking Alpha", "https://seekingalpha.com/market_currents.xml"],
  ["CoinDesk", "https://feeds.feedburner.com/CoinDesk"],
  // Added Dec 22 2026 (Daniel: "Add 12 more breaking news popular publications like Entertainment"): popular entertainment / pop-culture
  // publications, official public RSS feeds, live-tested HTTP 200 with fresh items.
  ["Us Weekly", "https://www.usmagazine.com/feed/"],
  ["IndieWire", "https://www.indiewire.com/feed/"],
  ["TheWrap", "https://www.thewrap.com/feed/"],
  ["TVLine", "https://www.tvline.com/feed/"],
  ["Collider", "https://collider.com/feed/"],
  ["Decider", "https://decider.com/feed/"],
  ["Pitchfork", "https://pitchfork.com/feed/feed-news/rss"],
  ["Consequence", "https://consequence.net/feed/"],
  ["OK! Magazine", "https://okmagazine.com/feed/"],
  ["Just Jared", "https://www.justjared.com/feed/"],
  ["Hollywood Life", "https://hollywoodlife.com/feed/"],
  ["Parade", "https://parade.com/feed"],
  // Added Dec 22 2026 (Daniel: "Focus on these for breaking news section in particular"): USA Today, Associated Press and Reuters.
  // The publishers' own feeds/sitemaps refuse automated requests (USA Today 402, AP 403, Reuters 401), so use public third-party
  // feeds that carry the publishers' stories. Flipboard's public publisher magazines link straight to usatoday.com / apnews.com and
  // carry the publisher's own excerpt. Reuters has no fresh public mirror with reuters.com links, so use the public Google News RSS
  // search for site:reuters.com; its links are news.google.com redirects, resolved to the reuters.com URL below. Items are credited
  // to the publisher, never to Flipboard or Google News.
  ["USA Today", "https://flipboard.com/@usatoday/top-stories-u1i7u70sz.rss"],
  ["Associated Press", "https://flipboard.com/@associatedpress/top-stories-u7govdf1z.rss"],
  ["Reuters", "https://news.google.com/rss/search?q=when:24h+site:reuters.com&hl=en-US&gl=US&ceid=US:en"],
  // Added Dec 25 2026 (Daniel: add UPI, Business Insider, Page Six, Entertainment Weekly, Engadget, Huffington Post, BuzzFeed, Fortune).
  // UPI, Financial Times, PBS, CBS, ABC, NBC and CNBC were already live feeds but were not reserved, so the 50-story cap dropped them.
  // Business Insider's public Atom feed, Page Six RSS, Fortune RSS, BuzzFeed RSS and HuffPost politics RSS (the news desk with current stories;
  // HuffPost has no separate public breaking-news feed) are the publishers' own feeds. Entertainment Weekly's own /feed/ is 404, so use
  // the official Dotdash Meredith RSS linked from ew.com. Engadget's RSS is empty, so use its official news sitemap.
  ["Business Insider", "https://www.businessinsider.com/rss"],
  ["Page Six", "https://pagesix.com/feed/"],
  ["Entertainment Weekly", "https://feeds-api.dotdashmeredith.com/v1/rss/google/06e092d0-4dff-468a-93db-8d6a995730b4"],
  ["Engadget", "https://www.engadget.com/news-sitemap.xml"],
  ["HuffPost", "https://www.huffpost.com/section/politics/feed"],
  // BuzzFeed removed from Breaking News Dec 26 2026 (Daniel: "Remove buzz feed from breaking news").
  ["Fortune", "https://fortune.com/feed/"],
  // Added Dec 25 2026 (Daniel: Fox News and other major breaking-news sites near the top; add MSN, Yahoo News, Daily Mail).
  // MSNBC's public RSS is https://www.msnbc.com/rss (the site now brands itself MS NOW; stories are labeled MSNBC).
  // MSN has no public RSS, so use the public Google News RSS for MSN article pages. Daily Mail's official news RSS.
  ["MSNBC", "https://www.msnbc.com/rss"],
  ["MSN", "https://news.google.com/rss/search?q=when:2d+site:msn.com+%22ar-%22&hl=en-US&gl=US&ceid=US:en"],
  // Added Dec 25 2026 (Daniel: add The Independent, Forbes, Newsmax, Breitbart, Just the News, National Review news, RealClearPolitics).
  // Forbes, Breitbart, Just the News, National Review and RealClearPolitics already have publisher feeds above.
  // National Review's main feed is opinion, so the news feed is added and non-/news/ National Review items are skipped below.
  // Newsmax's own RSS timed out from the build box, so use the public Google News RSS for Newsmax.
  // Just the News RSS dates are date-only (midnight UTC), which falls outside the 12-hour window, so also use Google News timestamps.
  ["The Independent", "https://www.independent.co.uk/news/rss"],
  ["National Review", "https://www.nationalreview.com/news/feed/"],
  ["Newsmax", "https://news.google.com/rss/search?q=when:1d+site:newsmax.com&hl=en-US&gl=US&ceid=US:en"],
  ["Just the News", "https://news.google.com/rss/search?q=when:1d+site:justthenews.com&hl=en-US&gl=US&ceid=US:en"],
  ["Daily Mail", "https://www.dailymail.co.uk/news/index.rss"],
  // Added Dec 26 2026 (Daniel: add TechCrunch to viral news / Breaking News).
  // TechCrunch was already a general publisher feed for the main viral stories, but it was not a live Breaking News feed.
  // Official RSS https://techcrunch.com/feed/ returns HTTP 200 with fresh items.
  ["TechCrunch", "https://techcrunch.com/feed/"]
];
var SOFT = /(\bthis week on\b|\bsunday morning\b|\bnewsletter\b|^[A-Z][A-Z .'’-]{3,}:|\bopinion\b|\bop-ed\b|\broundup\b|\bnew study\b|\bstudy suggests\b|\bmyths?\b|\bquiz\b|\bpodcast\b|\bcartoon|^(we|why|how|what|the women who|the trump ally)\b.{0,12}\b(can.t|should|must|need|led to)\b|\bwe can.t\b)/i;
var STOP = new Set("a an the of to in on for and or at by with from as is are was were be after over amid says say said new us u.s. vs".split(" "));
var decodeEnt = (s) => s.replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n)).replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16))).replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&");
var clean = (s) => decodeEnt(String(s || "").replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
var tag = (block, name) => {
  const m = block.match(new RegExp("<" + name + "(?:\\s[^>]*)?>([\\s\\S]*?)</" + name + ">", "i"));
  return m ? m[1] : "";
};
// Dec 22 2026 (Daniel: summarize each article if possible): the publisher's own short feed description, plain text, <= 320 chars.
function excerpt(block) {
  let raw = tag(block, "description") || tag(block, "summary");
  if (!raw) return "";
  raw = decodeEnt(String(raw).replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1"));
  raw = raw.replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, " ");
  let txt = decodeEnt(raw.replace(/<[^>]+>/g, " ")).replace(/\s+/g, " ").trim();
  txt = txt.replace(/\s*The post .*? appeared first on .*?\.?\s*$/, "").trim();
  if (/!function\(|window\./.test(txt) || txt.length < 25) return "";
  if (txt.length > 320) txt = txt.slice(0, 319).replace(/\s+\S*$/, "").replace(/[,;:.-]+$/, "") + "…";
  return txt;
}
function parseFeed(xml, service) {
  const out = [];
  const blocks = xml.match(/<item[\s>][\s\S]*?<\/item>|<entry[\s>][\s\S]*?<\/entry>/gi) || [];
  for (const b of blocks) {
    const title = clean(tag(b, "title"));
    let link = clean(tag(b, "link"));
    if (!link) {
      const m = b.match(/<link[^>]+href=["']([^"']+)["']/i);
      link = m ? decodeEnt(m[1]) : "";
    }
    const d = clean(tag(b, "pubDate") || tag(b, "dc:date") || tag(b, "published") || tag(b, "updated"));
    const t = Date.parse(d);
    if (!title || !/^https?:\/\//.test(link) || !t) continue;
    if (BANNED.test(title) || /aljazeera/i.test(link)) continue;
    // Flipboard magazine feeds (USA Today, Associated Press): drop Flipboard's tracking query so the link is the publisher's own URL.
    if (/[?&]utm_source=flipboard/i.test(link)) link = link.replace(/[?&]utm_[^&#]*/gi, "").replace(/\?$/, "");
    if (/^https?:\/\/([^/]*\.)?flipboard\.com/i.test(link)) continue;
    let x = excerpt(b);
    let title2 = title;
    if (/^https?:\/\/news\.google\.com\//i.test(link)) {
      // Google News RSS (Reuters): keep only items Google attributes to this publisher, drop the " - Publisher" title suffix.
      // The Google News description is just the headline and publisher name, not an excerpt, so no Summary is shown.
      const gsrc = clean(tag(b, "source"));
      if (gsrc && gsrc.toLowerCase() !== service.toLowerCase()) continue;
      title2 = title.replace(/\s+-\s+[^-]{2,40}$/, "").trim() || title;
      x = "";
    }
    if (service === "MSNBC" && /\/opinion\//i.test(link)) continue;
    if (service === "MSN" && (/^msn$/i.test(title2) || /\b(obby|tycoon|tile trip|steal eggs)\b/i.test(title2) || /MSN Weather|games from MSN|ألعاب/i.test(title))) continue;
    if (service === "National Review" && !/nationalreview\.com\/news\//i.test(link) && !/news\.google\.com/i.test(link)) continue;
    if (service === "Newsmax" && /\/(opinion|newsmax-opinion|insiders)\//i.test(link)) continue;
    if (service === "Newsmax" && /\bopinion\b|to Newsmax:/i.test(title2)) continue;
    out.push({ title: title2, url: link, source: service, t, x });
  }
  if (!blocks.length && /<urlset[\s>]/i.test(xml)) {
    for (const b of xml.match(/<url[\s>][\s\S]*?<\/url>/gi) || []) {
      const title = clean(tag(b, "news:title"));
      const link = clean(tag(b, "loc"));
      const t = Date.parse(clean(tag(b, "news:publication_date")));
      if (!title || !/^https?:\/\//.test(link) || !t) continue;
      if (/cnn-underscored|\/(videos?|gallery|style|travel)\//i.test(link)) continue;
      if (BANNED.test(title)) continue;
      out.push({ title, url: link, source: service, t });
    }
  }
  return out;
}
// Google News RSS links are news.google.com redirects. Resolve the newest few to the publisher URL (reuters.com) through Google
// News' own public redirect lookup; if that fails (e.g. HTTP 429), keep the news.google.com link, which still opens the article.
var GN_RESOLVE_MAX = 4;
var gnResolved = /* @__PURE__ */ new Map();
async function resolveGoogleNews(link, signal) {
  const m = link.match(/news\.google\.com\/(?:rss\/)?articles\/([^?#]+)/i);
  if (!m) return link;
  const gid = m[1];
  if (gnResolved.has(gid)) return gnResolved.get(gid);
  try {
    const ua = { "User-Agent": "Mozilla/5.0 (compatible; ViralPostIdeas/1.0; +https://viralpostideas.com)" };
    const pg = await fetch("https://news.google.com/articles/" + gid, { signal, headers: ua });
    if (!pg.ok) return link;
    const h = await pg.text();
    const ts = h.match(/data-n-a-ts="([^"]+)"/), sg = h.match(/data-n-a-sg="([^"]+)"/);
    if (!ts || !sg) return link;
    const req = ["Fbv4je", '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],"' + gid + '",' + ts[1] + ',"' + sg[1] + '"]'];
    const r = await fetch("https://news.google.com/_/DotsSplashUi/data/batchexecute", { signal, method: "POST", headers: { ...ua, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" }, body: "f.req=" + encodeURIComponent(JSON.stringify([[req]])) });
    if (!r.ok) return link;
    const txt = await r.text();
    const u = txt.match(/garturlres\\",\\"(https?:[^\\"]+)/);
    if (u && !/news\.google\.com/i.test(u[1])) {
      gnResolved.set(gid, u[1]);
      return u[1];
    }
  } catch (e) {
  }
  return link;
}
// Dec 22 2026: Google News RSS rate-limits requests from Cloudflare (HTTP 429 / 503, or the request is aborted) on most live
// rebuilds, and story-page requests rebuild the live list too, so Reuters dropped out of Breaking News. Keep the last good Reuters
// feed in KV (TRY_TALLY_KV) and reuse it for 10 minutes before asking Google News again; if Google News fails, reuse the saved
// items while they are still inside the 12-hour Breaking News window. Only real Reuters items from the Google News feed are saved.
var REUTERS_KV_KEY = "feed-cache:reuters";
var REUTERS_FRESH_MS = 10 * 6e4;
async function loadReuters(env) {
  try {
    const kv = env && env.TRY_TALLY_KV;
    if (!kv) return null;
    const v = await kv.get(REUTERS_KV_KEY, "json");
    if (v && Array.isArray(v.items) && v.items.length) return v;
  } catch (e) {
  }
  return null;
}
async function saveReuters(env, items) {
  try {
    const kv = env && env.TRY_TALLY_KV;
    if (!kv) return;
    await kv.put(REUTERS_KV_KEY, JSON.stringify({ at: Date.now(), items: items.slice(0, 60) }), { expirationTtl: 12 * 3600 });
  } catch (e) {
  }
}
async function loadMsnAsset(env, file = "/data/msn-fallback.json") {
  try {
    if (!env || !env.ASSETS) return null;
    const r = await env.ASSETS.fetch(new URL(file, "https://viralpostideas.com"));
    if (!r.ok) return null;
    const v = await r.json();
    if (v && Array.isArray(v.items) && v.items.length) return v;
  } catch (e) {
  }
  return null;
}

async function loadGoogleFeed(env, key) {
  try {
    const kv = env && env.TRY_TALLY_KV;
    if (!kv) return null;
    const v = await kv.get(key, "json");
    if (v && Array.isArray(v.items) && v.items.length) return v;
  } catch (e) {
  }
  return null;
}
async function saveGoogleFeed(env, key, items) {
  try {
    const kv = env && env.TRY_TALLY_KV;
    if (!kv) return;
    await kv.put(key, JSON.stringify({ at: Date.now(), items: items.slice(0, 60) }), { expirationTtl: 12 * 3600 });
  } catch (e) {
  }
}
async function pullFeed([service, url], env) {
  const isReuters = service === "Reuters";
  const isMsn = service === "MSN";
  const googleFeed = /news\.google\.com/i.test(url);
  const googleAsset = !googleFeed ? "" : service === "MSN" ? "/data/msn-fallback.json" : service === "Newsmax" ? "/data/newsmax-fallback.json" : service === "Just the News" ? "/data/jtn-fallback.json" : "";
  const googleKey = !googleFeed ? "" : service === "MSN" ? "feed-cache:msn" : service === "Newsmax" ? "feed-cache:newsmax" : service === "Just the News" ? "feed-cache:jtn" : "";
  const isGoogleCached = Boolean(googleAsset);
  let saved = null;
  if (isReuters) {
    saved = await loadReuters(env);
    if (saved && Date.now() - (saved.at || 0) < REUTERS_FRESH_MS) return { service, ok: true, items: saved.items };
  }
  if (isGoogleCached) {
    saved = await loadGoogleFeed(env, googleKey);
    if (saved && Date.now() - (saved.at || 0) < REUTERS_FRESH_MS) return { service, ok: true, items: saved.items };
  }
  const fallback = () => saved && saved.items.some((i) => Date.now() - i.t <= MAX_AGE_H * 36e5) ? { service, ok: true, items: saved.items } : null;
  const msnFallback = async () => {
    const kv = fallback();
    if (kv) return kv;
    const asset = await loadMsnAsset(env, googleAsset || "/data/msn-fallback.json");
    if (asset && asset.items.some((i) => Date.now() - i.t <= MAX_AGE_H * 36e5)) return { service, ok: true, items: asset.items };
    return null;
  };
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), /feeds\.washingtonpost\.com|news\.google\.com/.test(url) ? SLOW_FEED_TIMEOUT_MS : FEED_TIMEOUT_MS);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { "User-Agent": "Mozilla/5.0 (compatible; ViralPostIdeas/1.0; +https://viralpostideas.com)", Accept: "application/rss+xml, application/atom+xml, application/xml, text/xml, */*" }, cf: { cacheTtl: 60, cacheEverything: true } });
    if (!r.ok) return (isGoogleCached && await msnFallback()) || (isReuters && fallback()) || { service, ok: false, items: [] };
    const items = parseFeed(await r.text(), service);
    const gn = items.filter((i) => /news\.google\.com/i.test(i.url)).sort((a, b) => b.t - a.t).slice(0, GN_RESOLVE_MAX);
    if (gn.length) await Promise.all(gn.map(async (i) => { i.url = await resolveGoogleNews(i.url, ctl.signal); }));
    if (isReuters && items.length) await saveReuters(env, items);
    if (isGoogleCached && items.length) await saveGoogleFeed(env, googleKey, items);
    if (isGoogleCached && !items.length) return (await msnFallback()) || { service, ok: true, items };
    return { service, ok: true, items };
  } catch (e) {
    return (isGoogleCached && await msnFallback()) || (isReuters && fallback()) || { service, ok: false, items: [] };
  } finally {
    clearTimeout(timer);
  }
}
var toks = (s) => new Set(s.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").split(/\s+/).filter((w) => w.length > 2 && !STOP.has(w)));
var jac = (a, b) => {
  let i = 0;
  for (const x of a) if (b.has(x)) i++;
  return i / (a.size + b.size - i || 1);
};
var hash = (s) => {
  let h = 5381;
  for (const c of s) h = (h * 33 ^ c.charCodeAt(0)) >>> 0;
  return h.toString(36);
};
function drafts(it, link) {
  const t = it.title, src = it.source;
  const also = it.also || [];
  const cov = also.length ? `Also reported by ${also.slice(0, 3).join(", ")}.` : `Reported by ${src}.`;
  const fit = (parts, max) => {
    const b = parts.slice();
    const txt = () => b.join("\n\n");
    while (txt().length > max && b.length > 2) b.splice(b.length - 2, 1);
    return txt();
  };
  const x = fit([`\u{1F6A8} ${t}`, cov, link], 270);
  const linkedin = `\u{1F6A8} Breaking: ${t}

${cov}

Live breaking news: ${link}`;
  const hooks = [`\u{1F6A8} Breaking: ${t}`, `Just in from ${src}: ${t}`];
  if (also.length) hooks.push(`${1 + also.length} news services are reporting this: ${t}`);
  return { x, linkedin, hooks: hooks.map((h) => `${h}

${link}`) };
}
var normTitle = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
async function staticSlugs(env, url) {
  const byUrl = {}, byTitle = {};
  let stale = [], updated;
  try {
    const r = await env.ASSETS.fetch(new URL("/data/story-index.json", url));
    if (r.ok) {
      const ix = await r.json();
      for (const [u, s] of Object.entries(ix.u || {})) byUrl[u] = s;
      for (const [t, s] of Object.entries(ix.t || {})) byTitle[normTitle(t)] = s;
    }
  } catch (e) {
  }
  try {
    const r = await env.ASSETS.fetch(new URL("/data/trends.json", url));
    if (r.ok) {
      const d = await r.json();
      updated = d.updated;
      const all = [].concat(d.breaking || [], d.home || [], ...(d.industries || []).map((i) => i.items || []));
      for (const it of all) if (it.slug) {
        byUrl[it.url] = it.slug;
        byTitle[normTitle(it.title)] = it.slug;
      }
      stale = (d.breaking || []).filter((x) => !BANNED.test(x.source || "") && !/aljazeera|investing\.com|redstate\.com/i.test(x.url || "") && !/buzz\s*feed/i.test(x.source || "") && !/buzzfeed\.com/i.test(x.url || ""));
    }
  } catch (e) {
  }
  return { byUrl, byTitle, stale, updated };
}
function slugify(title, maxlen = 70) {
  let t = String(title || "").normalize("NFKD").replace(/[^\x00-\x7F]/g, "").toLowerCase().replace(/&/g, " and ");
  t = t.replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  if (t.length > maxlen) {
    const cut = t.slice(0, maxlen);
    const i = cut.lastIndexOf("-");
    t = (i > 0 ? cut.slice(0, i) : "") || cut;
  }
  return t || "story";
}
var liveKey = (slug) => new Request(`${SITE}/__live-story/${encodeURIComponent(slug)}`, { method: "GET" });
var LIVE_KEEP_S = 3 * 86400;
var liveIndexKey = () => new Request(`${SITE}/__live-story-index`, { method: "GET" });
var LIVE_INDEX_KEEP_S = 14 * 86400;
async function readLiveIndex() {
  try {
    const hit = await caches.default.match(liveIndexKey());
    if (hit) return await hit.json();
  } catch (e) {
  }
  return {};
}
async function rememberLive(items, env) {
  const cache = caches.default;
  const live = items.filter((x) => x.live_only);
  await Promise.all(live.map(async (x) => {
    try {
      const k = liveKey(x.slug);
      const prev = await cache.match(k);
      if (prev) {
        // Dec 22 2026: live stories remembered before summaries existed have no excerpt stored; fill it in once.
        if (!x.sum) return;
        try {
          if ((await prev.json()).sum) return;
        } catch (e) {
        }
      }
      await cache.put(k, new Response(
        JSON.stringify({ slug: x.slug, title: x.title, source: x.source, also: x.also, url: x.url, published: x.published, ...(x.sum ? { sum: x.sum } : {}) }),
        { headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${LIVE_INDEX_KEEP_S}` } }
      ));
    } catch (e) {
    }
  }));
  // Dec 22 2026: the edge cache is per data center and can evict, so a live-only story page (and its /og/story card) could
  // return 404 for X's crawler, which drops the preview image. Also keep each live-only story in KV (TRY_TALLY_KV) for 30 days.
  try {
    const kv = env && env.TRY_TALLY_KV;
    if (kv && live.length) {
      await Promise.all(live.map(async (x) => {
        if (BANNED.test(x.source || "") || BANNED.test(x.url || "")) return;
        const key = "live-story:" + x.slug;
        const val = JSON.stringify({ slug: x.slug, title: x.title, source: x.source, also: x.also, url: x.url, published: x.published, ...(x.sum ? { sum: x.sum } : {}) });
        try {
          const prev = await kv.get(key);
          if (prev === val) return;
          if (prev && !x.sum && JSON.parse(prev).sum) return;
          await kv.put(key, val, { expirationTtl: 30 * 86400 });
        } catch (e) {
        }
      }));
    }
  } catch (e) {
  }
  if (!live.length) return;
  try {
    const ix = await readLiveIndex();
    const now = Date.now();
    let changed = false;
    for (const x of live) if (!ix[x.slug]) {
      ix[x.slug] = { title: x.title, published: x.published || new Date(now).toISOString(), seen: now };
      changed = true;
    }
    for (const [s, v] of Object.entries(ix)) if (now - (v.seen || 0) > LIVE_INDEX_KEEP_S * 1e3) {
      delete ix[s];
      changed = true;
    }
    if (changed) await cache.put(liveIndexKey(), new Response(JSON.stringify(ix), { headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${LIVE_INDEX_KEEP_S}` } }));
  } catch (e) {
  }
}
var escH = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
function liveStoryHtml(st, img) {
  const url = `${SITE}/story/${st.slug}/`;
  const t = escH(st.title), src = escH(st.source || "a major news service");
  const also = (st.also || []).slice(0, 3);
  const cov = also.length ? `Also reported by ${escH(also.join(", "))}.` : `Reported by ${src}.`;
  const desc = `${cov.replace(/&/g, "&")} Breaking news on Viral Post Ideas, with ready-to-post drafts.`;
  const ogImg = img || `${SITE}/og-default.png`;
  const when = st.published ? new Date(st.published) : null;
  const whenTxt = when && !isNaN(when) ? when.toUTCString().replace(/:\d\d GMT/, " UTC") : "";
  const art = escH(st.url);
  const post = `\u{1F6A8} ${st.title}

${also.length ? "Also reported by " + also.join(", ") + "." : "Reported by " + (st.source || "") + "."}

${url}`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${t}</title>
<meta name="description" content="${escH(st.title)}: ${desc}">
<meta name="robots" content="index, follow">
<link rel="canonical" href="${url}">
<meta property="og:title" content="${t}">
<meta property="og:description" content="${desc}">
<meta property="og:type" content="article">
<meta property="og:url" content="${url}">
<meta property="og:site_name" content="Viral Post Ideas">
<meta name="twitter:title" content="${t}">
<meta name="twitter:description" content="${desc}">
<meta property="og:image" content="${escH(ogImg)}"><meta property="og:image:secure_url" content="${escH(ogImg)}"><meta property="og:image:type" content="image/png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="${t}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="${escH(ogImg)}"><meta name="twitter:image:alt" content="${t}">
<link rel="alternate" type="application/rss+xml" title="Viral Post Ideas: most viral stories" href="/feed.xml">
<link rel="stylesheet" href="/styles.css">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='8' fill='%230f172a'/><path d='M4 18h6l3-8 5 14 3-6h7' stroke='%2322d3ee' stroke-width='3' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-TM5RLLT8RM"><\/script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-TM5RLLT8RM');<\/script><script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7183370548251120" crossorigin="anonymous"><\/script></head>
<body>
<header class="top">
  <div class="wrap top-in">
    <a class="brand" href="/"><span class="pulse"></span>Viral <b>Post Ideas</b></a>
    <nav><a class="nav-brk" href="/breaking-news/"><i class="live-dot"></i>Breaking News</a><a href="/biggest-movers/">\u{1F4C8} Biggest Movers</a><a href="/methodology/">Methodology</a><a href="/sources/">Sources</a><a class="nav-price" href="/pricing/">Pricing</a></nav>
  </div>
</header>
<section class="hero wrap">
  <p class="muted"><a href="/">Viral Post Ideas</a> \u203A <a href="/breaking-news/">\u{1F534} Breaking News</a></p>
  <h1>${t}</h1>
  ${st.sum ? `<div class="why story-summary"><b>Summary:</b> ${escH(st.sum)}<br><small class="muted">Excerpt from ${src}&#39;s own feed, quoted as published. <a href="${art}" rel="noopener nofollow" target="_blank">Read the full article at ${src} ↗</a></small></div>` : ""}
  <div class="why"><b>About this story:</b> <b>${t}</b> was reported by ${src}${whenTxt ? " (" + escH(whenTxt) + ")" : ""}.${also.length ? " Also reported by " + escH(also.join(", ")) + "." : ""} <a href="${art}" rel="noopener nofollow" target="_blank">Read the original at ${src} \u2197</a></div>
  <div class="stats"><span class="bdg brk">\u{1F6A8} Breaking</span><span>Source: <a href="${art}" rel="noopener nofollow" target="_blank">${src}</a></span>${whenTxt ? "<span>" + escH(whenTxt) + "</span>" : ""}</div>
  <p><a class="btn" href="${art}" rel="noopener nofollow" target="_blank">Read the full story at ${src} \u2197</a></p>
  <h2>Ready-to-post draft for X</h2>
  <pre class="draft">${escH(post)}</pre>
  <p><a href="https://x.com/intent/post?text=${encodeURIComponent(post)}" target="_blank" rel="noopener noreferrer">Post on X</a> \xB7 <a href="/breaking-news/">More breaking news \u2192</a> \xB7 <a href="/">Today's trending stories \u2192</a></p>
</section>
<footer class="foot"><div class="wrap"><p><b>Viral Post Ideas</b> \xB7 <a href="/breaking-news/">Breaking News</a> \xB7 <a href="/archive/">Story archive</a> \xB7 <a href="/sources/">Sources</a></p><p class="muted legal-links"><a href="/privacy/">Privacy Policy</a> \u00b7 <a href="/terms/">Terms of Service</a> \u00b7 <a href="/support/">Support</a> \u00b7 <a href="mailto:daniel@drvstaffing.com">daniel@drvstaffing.com</a></p></div></footer>
</body>
</html>
`;
}
async function liveStoryPage(request, env, ctx, slug) {
  const asset = await env.ASSETS.fetch(request);
  if (asset.status !== 404) {
    // Dec 22 2026: a live Breaking News story can reuse the slug of an existing static story page (e.g. a Google Trends
    // "Why ... is trending" page). That static page was built without the publisher excerpt, so add the Summary block from the
    // live feed when the page has none. Only a real feed excerpt is shown; nothing is generated.
    if (request.method !== "GET" || !/text\/html/i.test(asset.headers.get("Content-Type") || "")) return asset;
    const html = await asset.text();
    const keep = () => new Response(html, { status: asset.status, headers: asset.headers });
    if (html.includes("story-summary") || !html.includes('<div class="why"')) return keep();
    let found = null;
    try {
      const data = await buildBreaking(env, new URL(request.url));
      found = (data.items || []).find((x) => x.slug === slug);
    } catch (e) {
    }
    if (!found || !found.sum) return keep();
    const src = escH(found.source || "the publisher");
    const block = '<div class="why story-summary"><b>Summary:</b> ' + escH(found.sum) + '<br><small class="muted">Excerpt from ' + src + '&#39;s own feed, quoted as published. <a href="' + escH(found.url) + '" rel="noopener nofollow" target="_blank">Read the full article at ' + src + ' \u2197</a></small></div>\n  ';
    const headers = new Headers(asset.headers);
    headers.delete("Content-Length");
    headers.delete("ETag");
    return new Response(html.replace('<div class="why"', block + '<div class="why"'), { status: asset.status, headers });
  }
  if (request.method !== "GET" && request.method !== "HEAD") return asset;
  let st = null;
  try {
    const hit = await caches.default.match(liveKey(slug));
    if (hit) st = await hit.json();
  } catch (e) {
  }
  if (!st || !st.sum) {
    try {
      const data = await buildBreaking(env, new URL(request.url));
      const found = (data.items || []).find((x) => x.slug === slug);
      if (!st && found && found.live_only) {
        st = found;
        ctx.waitUntil(rememberLive(data.items, env));
      } else if (st && !st.sum && found && found.sum) {
        // Cached before summaries were added: use the publisher excerpt from the current live feed.
        st = { ...st, sum: found.sum };
      }
    } catch (e) {
    }
  }
  if (!st) st = await liveStoryFromKv(env, slug);
  if (st && (BANNED.test(st.source || "") || BANNED.test(st.url || ""))) st = null;
  if (!st) return asset;
  const html = liveStoryHtml(st, `${SITE}/og/story/${encodeURIComponent(slug)}.png`);
  return new Response(request.method === "HEAD" ? null : html, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "public, max-age=300", "X-Live-Story": "1" } });
}
async function buildBreaking(env, url) {
  const results = await Promise.all(FEEDS.map((f) => pullFeed(f, env)));
  const ok = results.filter((r) => r.ok).length;
  const now = Date.now();
  const { byUrl, byTitle, stale, updated } = await staticSlugs(env, url);
  let all = [].concat(...results.map((r) => r.items)).filter((i) => i.t <= now + 5 * 6e4 && now - i.t <= MAX_AGE_H * 36e5 && !SOFT.test(i.title));
  all.sort((a, b) => b.t - a.t);
  const seenUrl = /* @__PURE__ */ new Set(), clusters = [];
  for (const it of all) {
    const key = it.url.replace(/[?#].*$/, "");
    if (seenUrl.has(key)) continue;
    seenUrl.add(key);
    const tk = toks(it.title);
    const hit = clusters.find((c) => jac(c.tk, tk) >= 0.6 || c.tk.size >= 4 && tk.size >= 4 && jac(c.tk, tk) >= 0.5 && c.it.source !== it.source && Math.abs(c.it.t - it.t) < 6 * 36e5);
    if (hit) {
      if (hit.it.source !== it.source && !hit.it.also.includes(it.source)) hit.it.also.push(it.source);
      continue;
    }
    it.also = [];
    clusters.push({ it, tk });
  }
  const per = {}, items = [];
  // Dec 22 2026 (Daniel: "Focus on these for breaking news section in particular"): each focus publication with a fresh story gets
  // its newest story into the live list first, so the 50-story / 5-per-outlet limits cannot push it off Breaking News.
  const picked = new Set();
  for (const { it } of clusters) {
    if (!FOCUS_PUBS.has(it.source) || picked.has(it.source)) continue;
    picked.add(it.source);
    per[it.source] = 1;
    items.push(it);
  }
  const reserved = new Set(items);
  for (const { it } of clusters) {
    if (items.length >= MAX_ITEMS) break;
    if (reserved.has(it)) continue;
    if ((per[it.source] || 0) >= MAX_PER_SERVICE) continue;
    per[it.source] = (per[it.source] || 0) + 1;
    items.push(it);
  }
  items.sort((a, b) => b.t - a.t);
  // Dec 26 2026 (Daniel: "Remove buzz feed from breaking news"): drop BuzzFeed stories, and drop BuzzFeed from "also" credits.
  for (let i = items.length - 1; i >= 0; i--) {
    const it = items[i];
    if (/buzz\s*feed/i.test(it.source || "") || /buzzfeed\.com/i.test(it.url || "")) items.splice(i, 1);
    else if (Array.isArray(it.also)) it.also = it.also.filter((n) => !/buzz\s*feed/i.test(n || ""));
  }
  // Dec 25 2026: put the newest story from each requested outlet at the top of Breaking News, Reuters and Associated Press first.
  // Other stories stay newest first underneath. Nothing is removed.
  {
    const front = [], used = new Set();
    for (const name of SHOW_FIRST) {
      const hit = items.find((it) => !used.has(it) && it.source === name) || items.find((it) => !used.has(it) && Array.isArray(it.also) && it.also.includes(name));
      if (hit) { front.push(hit); used.add(hit); }
    }
    if (front.length) {
      const rest = items.filter((it) => !used.has(it));
      items.splice(0, items.length, ...front, ...rest);
    }
  }
  const takenSlugs = new Set([].concat(Object.values(byUrl), Object.values(byTitle)));
  const out = items.map((it) => {
    const id = hash(it.url);
    let slug = byUrl[it.url] || byUrl[it.url.split("#")[0]] || byTitle[normTitle(it.title)];
    let liveOnly = false;
    if (!slug) {
      liveOnly = true;
      const base = slugify(it.title);
      slug = takenSlugs.has(base) ? `${base}-${id.slice(0, 4)}` : base;
      if (takenSlugs.has(slug)) slug = `${base}-${id}`;
      takenSlugs.add(slug);
    }
    const link = `${SITE}/story/${slug}/`;
    return { id, title: it.title, source: it.source, also: it.also, url: it.url, ...(it.x ? { sum: it.x } : {}), published: new Date(it.t).toISOString(), age_min: Math.max(0, Math.round((now - it.t) / 6e4)), slug, link, drafts: drafts(it, link), ...liveOnly ? { live_only: true } : {} };
  });
  if (!out.length && stale.length) {
    return {
      generated: new Date(now).toISOString(),
      live: false,
      feeds_ok: ok,
      feeds_total: FEEDS.length,
      refresh_seconds: TTL,
      site: SITE,
      note: "Live feeds unavailable; showing the last site build (" + (updated || "") + ").",
      items: stale.slice(0, MAX_ITEMS).map((s) => {
        const link = `${SITE}/story/${s.slug}/`;
        const it = { title: s.title, source: (s.source || "").split(" \xB7 ")[0], also: [] };
        return { id: s.id, title: s.title, source: it.source, also: [], url: s.url, published: null, age_min: null, slug: s.slug, link, drafts: drafts(it, link) };
      })
    };
  }
  return { generated: new Date(now).toISOString(), live: true, feeds_ok: ok, feeds_total: FEEDS.length, refresh_seconds: TTL, site: SITE, count: out.length, items: out };
}
async function breakingApi(request, env, ctx) {
  const url = new URL(request.url);
  const cacheKey = new Request(url.origin + "/api/breaking-news", { method: "GET" });
  const cache = caches.default;
  const hit = await cache.match(cacheKey);
  const heads = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": `public, max-age=${TTL}, s-maxage=${TTL}, stale-while-revalidate=60`, "Access-Control-Allow-Origin": "*", "X-Robots-Tag": "noindex" };
  if (hit) {
    const r = new Response(hit.body, hit);
    r.headers.set("X-Breaking-Cache", "HIT");
    return r;
  }
  const data = await buildBreaking(env, url);
  const body = JSON.stringify(data);
  const resp = new Response(request.method === "HEAD" ? null : body, { headers: { ...heads, "X-Breaking-Cache": "MISS" } });
  if (data.live && data.items.length) ctx.waitUntil(Promise.all([cache.put(cacheKey, new Response(body, { headers: heads })), rememberLive(data.items, env)]));
  else resp.headers.set("Cache-Control", "public, max-age=30, s-maxage=30");
  return resp;
}
async function liveStoryFromKv(env, slug) {
  try {
    const kv = env && env.TRY_TALLY_KV;
    if (!kv) return null;
    const st = await kv.get("live-story:" + slug, "json");
    if (st && st.title && !(BANNED.test(st.source || "") || BANNED.test(st.url || ""))) return { ...st, slug };
  } catch (e) {
  }
  return null;
}
async function findLiveStory(env, url, ctx, slug) {
  let st = null;
  try {
    const hit = await caches.default.match(liveKey(slug));
    if (hit) st = await hit.json();
  } catch (e) {
  }
  if (!st) {
    try {
      const data = await buildBreaking(env, url);
      const found = (data.items || []).find((x) => x.slug === slug);
      if (found && found.live_only) {
        st = found;
        if (ctx) ctx.waitUntil(rememberLive(data.items, env));
      }
    } catch (e) {
    }
  }
  if (!st) st = await liveStoryFromKv(env, slug);
  return st;
}
async function liveOgImage(request, env, ctx, slug) {
  const asset = await env.ASSETS.fetch(request);
  if (asset.status !== 404) return asset;
  const url = new URL(request.url);
  const cache = caches.default;
  const ck = new Request(SITE + "/og/story/" + encodeURIComponent(slug) + ".png", { method: "GET" });
  try {
    const hit = await cache.match(ck);
    if (hit) return request.method === "HEAD" ? new Response(null, hit) : hit;
  } catch (e) {
  }
  const st = await findLiveStory(env, url, ctx, slug);
  if (!st) return asset;
  let png;
  try {
    png = await renderOgCard(env, url, st.title, st.source);
  } catch (e) {
    return env.ASSETS.fetch(new URL("/og-default.png", url));
  }
  const resp = new Response(png, { headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=86400", "X-Live-Story-Card": "1" } });
  if (ctx) ctx.waitUntil(cache.put(ck, resp.clone()).catch(() => {
  }));
  return request.method === "HEAD" ? new Response(null, resp) : resp;
}
async function liveSitemapStories(env, url, ctx) {
  const out = /* @__PURE__ */ new Map();
  const ix = await readLiveIndex();
  for (const [slug, v] of Object.entries(ix)) out.set(slug, { title: v.title, published: v.published });
  try {
    const data = await buildBreaking(env, url);
    const liveOnly = (data.items || []).filter((x) => x.live_only);
    for (const x of liveOnly) out.set(x.slug, { title: x.title, published: x.published });
    if (ctx && liveOnly.length) ctx.waitUntil(rememberLive(data.items, env));
  } catch (e) {
  }
  const res = [];
  for (const [slug, v] of out) {
    try {
      const a = await env.ASSETS.fetch(new URL("/story/" + slug + "/", url), { method: "HEAD" });
      if (a.status !== 404) continue;
    } catch (e) {
    }
    res.push({ slug, ...v });
  }
  return res;
}
async function sitemapWithLive(request, env, ctx, news) {
  const asset = await env.ASSETS.fetch(request);
  if (!asset.ok) return asset;
  const url = new URL(request.url);
  let xml = await asset.text();
  try {
    const stories = await liveSitemapStories(env, url, ctx);
    const add = [];
    for (const s of stories) {
      const loc = SITE + "/story/" + s.slug + "/";
      if (xml.includes("<loc>" + loc + "</loc>")) continue;
      const d = s.published && !isNaN(new Date(s.published)) ? new Date(s.published) : /* @__PURE__ */ new Date();
      if (news) {
        if (Date.now() - d.getTime() > 48 * 36e5) continue;
        add.push("<url><loc>" + loc + "</loc><news:news><news:publication><news:name>Viral Post Ideas</news:name><news:language>en</news:language></news:publication><news:publication_date>" + d.toISOString().slice(0, 10) + "</news:publication_date><news:title>" + escH(s.title) + "</news:title></news:news></url>");
      } else {
        add.push("<url><loc>" + loc + "</loc><lastmod>" + d.toISOString().slice(0, 10) + "</lastmod></url>");
      }
    }
    if (add.length && xml.includes("</urlset>")) xml = xml.replace("</urlset>", add.join("") + "</urlset>");
  } catch (e) {
  }
  const hd = new Headers(asset.headers);
  hd.delete("content-length");
  hd.delete("etag");
  hd.set("Cache-Control", "public, max-age=300");
  return new Response(request.method === "HEAD" ? null : xml, { status: 200, headers: hd });
}
var POLITICAL_WORDS = [
  // institutions, offices, elections, parties
  "politic\\w*", "presidents?", "presidential", "vice president\\w*", "veep", "white house", "oval office", "congress\\w*", "senate", "senators?", "\\bsen\\.",
  "house (?:gop|democrats?|republicans?|speaker|committee|passes|votes?|voted|approves?|approved|advances?|bill)", "\\bhouse\\b.*\\b(?:bill|vote|gop|democrats?|republicans?)",
  "gop", "democrats?", "democratic", "republicans?", "bipartisan", "partisan", "lawmakers?", "legislat\\w*", "elections?", "elect(?:ed|oral)", "voters?", "voting", "ballots?",
  "campaigns?", "midterms?", "primar(?:y|ies)", "candidates?", "polls", "polling", "swing state", "electoral college",
  "administration", "executive orders?", "cabinet", "nominees?", "confirmation hearing", "governors?", "mayors?", "school board", "city council", "attorney general",
  "secretary of \\w+", "\\bsec\\.", "supreme court", "scotus", "federal judge", "capitol", "impeach\\w*", "filibuster", "shutdown", "pardons?", "veto\\w*",
  "\\bbills?\\b(?=.*\\b(?:passes|passed|advances?|vote|senate|house|congress))", "government shutdown", "policy", "tariffs?", "sanctions?",
  // officials and political figures
  "trump\\w*", "biden", "harris", "vance", "obama", "pence", "walz", "pelosi", "schumer", "jeffries", "mcconnell", "thune", "johnson", "newsom", "desantis", "mamdani",
  "aoc", "ocasio-cortez", "rfk", "musk", "doge", "epstein", "massie", "lutnick", "hegseth", "kennedy", "rubio", "meng", "paul", "cruz", "hawley", "scott", "cotton",
  "graham", "mcconnell", "warren", "sanders", "booker", "klobuchar", "buttigieg", "shapiro", "pritzker", "hochul", "whitmer", "abbott", "haley", "ramaswamy",
  "gaetz", "jordan", "comer", "bondi", "patel", "gabbard", "noem", "leavitt", "bessent", "rfk jr", "melania", "ivanka", "mtg", "greene", "boebert", "omar", "tlaib",
  "fetterman", "manchin", "murkowski", "collins", "grassley", "durbin", "wyden", "khanna", "swalwell", "schiff", "padilla", "warnock", "ossoff", "kelly", "gallego",
  "mccaul", "scalise", "stefanik", "emmer", "donalds", "burchett", "boebert", "luna", "mace", "crenshaw", "roy", "biggs", "gosar", "ocasio",
  "netanyahu", "eisenkot", "putin", "zelensk\\w*", "xi jinping", "maduro", "kim jong", "starmer", "macron", "merz", "modi", "erdogan", "milei", "carney", "trudeau",
  // policy fights, culture war, protests
  "immigration", "immigrants?", "ice agents?", "ice raids?", "deport\\w*", "border", "dreamers? act", "daca", "asylum", "abortion", "trans(?:gender)? (?:youth|athletes?|rights)",
  "gender(?:-| )affirming", "puberty blockers?", "dei", "woke", "culture war", "jan\\.? 6", "january 6", "doj", "fbi", "dhs", "homeland security", "state department",
  "fed chair", "protests?", "protesters?", "riots?", "left-wing", "right-wing", "liberals?", "conservatives?", "progressive\\w*", "socialis\\w*", "maga", "antifa",
  "communist\\w*", "parliament\\w*", "prime minister", "\\bpm\\b", "regime", "coup", "election fraud", "deep state",
  // wars and geopolitical conflict
  "wars?", "warfare", "military", "troops", "missiles?", "airstrikes?", "strikes? on", "drone strikes?", "drones?", "genocide", "pentagon", "defense bill",
  "spy powers", "fisa", "surveillance", "ukraine", "ukrainian", "russia\\w*", "kremlin", "israel\\w*", "israeli", "gaza", "hamas", "hezbollah", "iran\\w*", "nato",
  "ceasefire", "west bank", "beijing", "taiwan\\w*", "north korea\\w*", "venezuela\\w*", "cartels?", "drug boat", "kyiv", "syria\\w*", "lebanon", "yemen", "houthis?",
  "nuclear", "geopolit\\w*", "foreign interference", "espionage", "peace deal", "peace talks"
];
var POLITICAL_RX = new RegExp("\\b(?:" + POLITICAL_WORDS.join("|") + ")\\b", "i");
var POLITICAL_PHRASES = [/\b20(?:26|27|28|29|30)\b.*\b(?:prediction|race|nominee|bid|run|hopeful|contender|primary|election)/i, /\b(?:prediction|race|nominee|bid|hopeful|contender)\b.*\b20(?:26|27|28|29|30)\b/i,
  /\b(?:taking|took|assumes?|sworn into) office\b/i, /\breports? (?:alphabet|stock|share|purchase|sale)/i];
// Members of Congress and other officials whose stock trades are reported as "<Name> reports ..." (congressional trade disclosures)
var POLITICAL_SOURCES = /politico|realclearpolitics|washington examiner|daily signal|daily caller|townhall|breitbart|newsmax|roll call|daily wire|raw story|the hill|hot air|epoch times/i;
function isPolitical(it) {
  const t = String(it.title || "");
  if (POLITICAL_RX.test(t)) return true;
  if (POLITICAL_PHRASES.some((rx) => rx.test(t))) return true;
  // partisan outlets: exclude unless the headline is clearly non-political? Prefer exclusion when in doubt.
  if (POLITICAL_SOURCES.test(it.source || "") && !CLEARLY_NONPOLITICAL_RX.test(t)) return true;
  return false;
}
var CLEARLY_NONPOLITICAL_RX = /^$/;
async function autopostFeed(request, env, ctx) {
  const url = new URL(request.url);
  const data = await buildBreaking(env, url);
  const items = (data.items || []).map((x) => ({ ...x, political: isPolitical(x) }));
  const wantAll = url.searchParams.get("all") === "1";
  const out = {
    generated: data.generated,
    site: SITE,
    rule: "Automatic posts of viralpostideas.com stories to X @DanielVahab must never include political stories (Daniel, Dec 14 2026). This list excludes political stories; add ?all=1 to see every story with a political flag.",
    excluded_political: items.filter((x) => x.political).map((x) => ({ title: x.title, source: x.source, link: x.link })),
    items: items.filter((x) => wantAll || !x.political).map((x) => ({ title: x.title, source: x.source, slug: x.slug, link: x.link, published: x.published, political: x.political, drafts: x.drafts }))
  };
  return new Response(request.method === "HEAD" ? null : JSON.stringify(out), { headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "public, max-age=300", "X-Robots-Tag": "noindex", "Access-Control-Allow-Origin": "*" } });
}
// ---- Try tally (added Dec 21 2026): unique people who tried the tool, stored in KV TRY_TALLY_KV ----
// Live "people who tried this tool" tally (Workers KV). Counts each visitor once (SHA-256 of IP + User-Agent).
const TT_PREFIX = "vpi:";
const TT_JSON_HEADERS = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" };
function ttJson(obj, status = 200) { return new Response(JSON.stringify(obj), { status, headers: TT_JSON_HEADERS }); }
async function ttSha256(s) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
async function ttCount(kv) {
  const v = await kv.get(TT_PREFIX + "count");
  const n = parseInt(v || "0", 10);
  return Number.isFinite(n) && n > 0 ? n : 0;
}

function ttreadCookie(request, name) {
  const c = request.headers.get("Cookie") || "";
  const m = c.match(new RegExp("(?:^|;\\s*)" + name + "=([A-Za-z0-9-]{8,80})"));
  return m ? m[1] : "";
}
function ttnewVid() {
  const a = new Uint8Array(16); crypto.getRandomValues(a);
  return [...a].map((b) => b.toString(16).padStart(2, "0")).join("");
}
async function ttHandleGet(env) {
  const kv = env.TRY_TALLY_KV;
  if (!kv) return ttJson({ count: 0, error: "unavailable" }, 503);
  return ttJson({ count: await ttCount(kv) });
}
async function ttHandlePost(env, request) {
  const kv = env.TRY_TALLY_KV;
  if (!kv) return ttJson({ count: 0, error: "unavailable" }, 503);
  const ip = request.headers.get("CF-Connecting-IP") || "";
  const ua = request.headers.get("User-Agent") || "";
  const hIp = await ttSha256("try-tally-v1|" + ip + "|" + ua);
  let vid = ttreadCookie(request, "tt_vid");
  const setCookie = !vid;
  if (!vid) vid = ttnewVid();
  const hVid = await ttSha256("try-tally-cookie-v1|" + vid);
  const kIp = TT_PREFIX + "v:" + hIp;
  const kVid = TT_PREFIX + "c:" + hVid;
  const [seenIp, seenVid] = await Promise.all([kv.get(kIp), kv.get(kVid)]);
  let added = false;
  let n = await ttCount(kv);
  if (seenIp === null && seenVid === null) {
    added = true;
    n = n + 1;
    await kv.put(TT_PREFIX + "count", String(n));
  }
  const stamp = String(Date.now());
  if (seenIp === null) await kv.put(kIp, stamp);
  if (seenVid === null) await kv.put(kVid, stamp);
  const res = ttJson({ count: n, added });
  if (setCookie) res.headers.append("Set-Cookie", "tt_vid=" + vid + "; Path=/; Max-Age=31536000; SameSite=Lax; Secure");
  return res;
}
async function ttGet(env) { try { return await ttHandleGet(env); } catch (e) { return ttJson({ count: 0, error: "unavailable" }, 503); } }
async function ttPost(env, request) { try { return await ttHandlePost(env, request); } catch (e) { return ttJson({ count: 0, error: "unavailable" }, 503); } }
function ttOther() { return ttJson({ error: "method_not_allowed" }, 405); }
async function tryTallyRoute(request, env) {
  if (request.method === "GET" || request.method === "HEAD") return ttGet(env);
  if (request.method === "POST") return ttPost(env, request);
  return ttOther();
}

var worker_entry_default = {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (/^\/redeem(?:\/|$)/i.test(url.pathname)) {
      return new Response(request.method === "HEAD" ? null : '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>Page not found | Viral Post Ideas</title><script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7183370548251120" crossorigin="anonymous"><\/script></head><body><h1>Page not found</h1><p>This page has been removed. <a href="/">Go to Viral Post Ideas</a>.</p></body></html>', { status: 404, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
    }
    if (url.pathname === "/api/breaking-news" && (request.method === "GET" || request.method === "HEAD")) return breakingApi(request, env, ctx);
    const og = url.pathname.match(/^\/og\/story\/([a-z0-9-]+)\.png$/);
    if (og && (request.method === "GET" || request.method === "HEAD")) return liveOgImage(request, env, ctx, og[1]);
    if ((url.pathname === "/sitemap.xml" || url.pathname === "/news-sitemap.xml") && (request.method === "GET" || request.method === "HEAD")) return sitemapWithLive(request, env, ctx, url.pathname === "/news-sitemap.xml");
    if (url.pathname === "/api/autopost-stories" && (request.method === "GET" || request.method === "HEAD")) return autopostFeed(request, env, ctx);
    const sm = url.pathname.match(/^\/story\/([a-z0-9-]+)\/?$/);
    if (sm && (request.method === "GET" || request.method === "HEAD")) return liveStoryPage(request, env, ctx, sm[1]);
    if (url.pathname === "/" && (request.method === "GET" || request.method === "HEAD")) {
      const id = url.searchParams.get("id");
      const ind = url.searchParams.get("i");
      if (id) {
        const slug = (await loadMap(env, url))[id];
        if (slug) return Response.redirect(`${url.origin}/story/${slug}/`, 301);
        return Response.redirect(`${url.origin}/`, 301);
      }
      if (ind && /^[a-z0-9-]+$/.test(ind)) {
        const r = await env.ASSETS.fetch(new URL(`/industry/${ind}/`, url));
        if (r.ok) return Response.redirect(`${url.origin}/industry/${ind}/`, 301);
      }
    }
    if (url.pathname === "/api/try-tally" || url.pathname === "/api/try-tally/") return tryTallyRoute(request, env);
    return env.ASSETS.fetch(request);
  }
};
export {
  worker_entry_default as default
};
