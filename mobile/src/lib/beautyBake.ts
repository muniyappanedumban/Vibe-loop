// The GL bake for the beauty looks (decision 11): the photo is drawn once through the look's shader in an off-screen GL
// context on this phone and saved as a new JPEG, which replaces the item in the tray (the original file is not changed).
import { BeautyLook, FRAG, VERT, bakeSize } from './beautyCore';

export async function bakeBeauty(uri: string, width: number, height: number, look: BeautyLook): Promise<{ uri: string; w: number; h: number }> {
  const { w, h } = bakeSize(width, height); if (!w) throw new Error('This photo\'s size is unknown');
  const { GLView } = require('expo-gl');
  const gl: any = await GLView.createContextAsync();
  try {
    const sh = (type: number, src: string) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error('The look could not be drawn on this phone'); return s; };
    const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FRAG[look])); gl.linkProgram(prog); gl.useProgram(prog);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    const out = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, out); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out, 0); gl.viewport(0, 0, w, h);
    const tex = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, { localUri: uri });
    gl.uniform1i(gl.getUniformLocation(prog, 't'), 0); gl.uniform2f(gl.getUniformLocation(prog, 'px'), 1 / w, 1 / h);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.flush(); gl.endFrameEXP?.();
    const snap = await GLView.takeSnapshotAsync(gl, { framebuffer: fb, rect: { x: 0, y: 0, width: w, height: h }, format: 'jpeg', compress: 0.92 });
    return { uri: snap.uri, w, h };
  } finally { try { await GLView.destroyContextAsync(gl); } catch {} }
}
