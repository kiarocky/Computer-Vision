"""Build a self-contained WebGL viewer from an OpenMVS binary PLY mesh."""
from __future__ import annotations

import argparse
import base64
import struct
from pathlib import Path

import numpy as np

from make_preview import load_mesh


HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NORA SfM + MVS surface mesh</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f7;color:#16232c;font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1180px;margin:28px auto;padding:0 18px}.panel{background:#fff;border:1px solid #dce4e8;border-radius:16px;box-shadow:0 8px 26px #17344712;overflow:hidden}
header{padding:18px 22px 10px}h1{font-size:clamp(20px,3vw,30px);margin:0 0 4px}p{margin:4px 0;color:#52616b}.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:6px 22px 14px}
button{border:1px solid #cbd6dc;background:#f8fafb;border-radius:8px;padding:8px 13px;color:#21343e;cursor:pointer}button:hover{background:#eaf3f6}#status{margin-left:auto;color:#687780;font-size:13px}
.viewport{height:min(68vh,720px);min-height:400px;background:linear-gradient(#fbfdfe,#edf3f6);position:relative}canvas{display:block;width:100%;height:100%;touch-action:none}.hint{position:absolute;left:15px;bottom:12px;padding:6px 10px;border-radius:7px;background:#ffffffd9;color:#52616b;font-size:12px;pointer-events:none}
footer{padding:12px 22px 18px;font-size:13px;color:#687780}code{background:#f2f5f7;padding:2px 5px;border-radius:4px}
</style></head>
<body><main><section class="panel"><header><h1>{{TITLE}}</h1><p>Interactive OpenMVS mesh • <span id="counts"></span> • SfM scale and orientation are arbitrary.</p></header>
<div class="toolbar"><button id="reset">Reset view</button><button id="wire">Toggle wireframe</button><span id="status">Starting 3D viewer…</span></div>
<div class="viewport"><canvas id="view" aria-label="Interactive three-dimensional triangular surface mesh"></canvas><div class="hint">Drag to rotate · scroll to zoom · wireframe available above</div></div>
<footer>{{DESCRIPTION}}</footer>
</section></main>
<script>
const N_VERT={{N_VERT}}, N_FACE={{N_FACE}}, DATA="{{DATA}}";
document.getElementById('counts').textContent=N_VERT.toLocaleString()+' vertices, '+N_FACE.toLocaleString()+' faces';
const status=document.getElementById('status'), canvas=document.getElementById('view');
const gl=canvas.getContext('webgl2',{antialias:true,alpha:false})||canvas.getContext('webgl',{antialias:true,alpha:false});
if(!gl){status.textContent='WebGL is unavailable in this browser.';throw new Error('WebGL unavailable');}
const uses32BitIndices=N_VERT>65535;
const isWebGL2=typeof WebGL2RenderingContext!=='undefined'&&gl instanceof WebGL2RenderingContext;
if(uses32BitIndices&&!isWebGL2&&!gl.getExtension('OES_element_index_uint')){status.textContent='This mesh needs 32-bit indices; use a browser with WebGL 2.';throw new Error('32-bit mesh indices are unavailable');}
const indexType=uses32BitIndices?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT;
const raw=atob(DATA), buf=new ArrayBuffer(raw.length), bytes=new Uint8Array(buf);
for(let i=0;i<raw.length;i++) bytes[i]=raw.charCodeAt(i);
const xyzBytes=N_VERT*3*4, normalBytes=N_VERT*3*4;
const positions=new Float32Array(buf,0,N_VERT*3), normals=new Float32Array(buf,xyzBytes,N_VERT*3);
const indices=uses32BitIndices?new Uint32Array(buf,xyzBytes+normalBytes,N_FACE*3):new Uint16Array(buf,xyzBytes+normalBytes,N_FACE*3);
const vs=`attribute vec3 aPos; attribute vec3 aNormal; uniform mat4 uMVP; uniform mat4 uModel; varying vec3 vN; varying float vH; void main(){gl_Position=uMVP*vec4(aPos,1.0);vN=mat3(uModel)*aNormal;vH=aPos.z;}`;
const fs=`precision mediump float;varying vec3 vN;varying float vH;void main(){vec3 n=normalize(vN);vec3 l=normalize(vec3(-0.45,0.65,0.8));float d=abs(dot(n,l));float light=0.38+0.62*d;vec3 low=vec3(0.10,0.39,0.49),high=vec3(0.34,0.78,0.57);vec3 base=mix(low,high,clamp(vH*0.5+0.5,0.0,1.0));gl_FragColor=vec4(base*light,1.0);}`;
function shader(type,src){const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(s));return s;}
const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vs));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fs));gl.linkProgram(program);
if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));gl.useProgram(program);
function bind(attr,data,size){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);const loc=gl.getAttribLocation(program,attr);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,size,gl.FLOAT,false,0,0);}
bind('aPos',positions,3);bind('aNormal',normals,3);const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,indices,gl.STATIC_DRAW);
const locMVP=gl.getUniformLocation(program,'uMVP'),locModel=gl.getUniformLocation(program,'uModel');
function mul(a,b){const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o;}
function perspective(fovy,aspect,near,far){const f=1/Math.tan(fovy/2),nf=1/(near-far),o=new Float32Array(16);o[0]=f/aspect;o[5]=f;o[10]=(far+near)*nf;o[11]=-1;o[14]=2*far*near*nf;return o;}
function rx(a){let c=Math.cos(a),s=Math.sin(a);return new Float32Array([1,0,0,0,0,c,s,0,0,-s,c,0,0,0,0,1]);}
function ry(a){let c=Math.cos(a),s=Math.sin(a);return new Float32Array([c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1]);}
function translate(z){return new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,z,1]);}
let yaw=-0.65,pitch=0.3,zoom=3.0,wire=false,drag=null;
// WebGL 1 has no polygonMode; the wireframe toggle uses a separate line index buffer.
function render(){const dpr=Math.min(window.devicePixelRatio||1,2),w=Math.max(1,Math.floor(canvas.clientWidth*dpr)),h=Math.max(1,Math.floor(canvas.clientHeight*dpr));if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}gl.viewport(0,0,w,h);gl.clearColor(0.94,0.965,0.975,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);const model=mul(ry(yaw),rx(pitch)),view=translate(-zoom),proj=perspective(Math.PI/4,w/h,0.01,100),mvp=mul(proj,mul(view,model));gl.uniformMatrix4fv(locModel,false,model);gl.uniformMatrix4fv(locMVP,false,mvp);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,wire?wireBuffer:ib);if(wire)gl.drawElements(gl.LINES,wireIndices.length,indexType,0);else gl.drawElements(gl.TRIANGLES,indices.length,indexType,0);}
const WireIndexArray=uses32BitIndices?Uint32Array:Uint16Array;const wi=new WireIndexArray(N_FACE*6);for(let i=0,j=0;i<indices.length;i+=3){wi[j++]=indices[i];wi[j++]=indices[i+1];wi[j++]=indices[i+1];wi[j++]=indices[i+2];wi[j++]=indices[i+2];wi[j++]=indices[i];}
const wireBuffer=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,wireBuffer);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,wi,gl.STATIC_DRAW);const wireIndices=wi;
canvas.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointermove',e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*0.008;pitch=Math.max(-1.5,Math.min(1.5,pitch+(e.clientY-drag[1])*0.008));drag=[e.clientX,e.clientY];render()});canvas.addEventListener('pointerup',()=>drag=null);
canvas.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(1.3,Math.min(8,zoom*Math.exp(e.deltaY*0.001)));render()},{passive:false});
document.getElementById('reset').onclick=()=>{yaw=-0.65;pitch=0.3;zoom=3;render()};document.getElementById('wire').onclick=()=>{wire=!wire;render()};window.addEventListener('resize',render);status.textContent='3D mesh ready';render();
</script></body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mesh", type=Path, help="Input binary PLY surface mesh")
    parser.add_argument("output", type=Path, help="Output self-contained HTML viewer")
    parser.add_argument("--title", default="NORA industrial replica — reconstructed surface mesh")
    parser.add_argument("--description", default="This is a partial image-based reconstruction from selected NORA panorama views, not a survey-grade or dimensionally accurate model. Gaps and uneven surfaces reflect limited overlap, occlusion and image matching. Source data attribution is in ATTRIBUTION.md.")
    args = parser.parse_args()
    xyz, faces = load_mesh(args.mesh)
    center = (xyz.min(axis=0) + xyz.max(axis=0)) / 2
    radius = float(np.linalg.norm(xyz - center, axis=1).max())
    if radius <= 0:
        raise ValueError("Mesh has no spatial extent")
    points = ((xyz - center) / radius).astype("<f4")

    normals = np.zeros_like(points, dtype=np.float64)
    tri = points[faces]
    face_normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    for corner in range(3):
        np.add.at(normals, faces[:, corner], face_normals)
    lengths = np.linalg.norm(normals, axis=1)
    normals /= np.maximum(lengths[:, None], 1e-12)
    normals = normals.astype("<f4")
    indices = faces.astype("<u4" if len(points) > 65535 else "<u2")
    binary = points.tobytes() + normals.tobytes() + indices.tobytes()
    encoded = base64.b64encode(binary).decode("ascii")
    html = (HTML.replace("{{N_VERT}}", str(len(points))).replace("{{N_FACE}}", str(len(faces)))
            .replace("{{DATA}}", encoded).replace("{{TITLE}}", args.title)
            .replace("{{DESCRIPTION}}", args.description))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"Wrote {args.output} ({len(points):,} vertices, {len(faces):,} faces)")


if __name__ == "__main__":
    main()
