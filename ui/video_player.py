"""Animated video-style lesson: boxes appear one by one while the voice explains each step."""
import base64
import json

import streamlit.components.v1 as components

TEMPLATE = """
<style>
 *{box-sizing:border-box} body{margin:0;font-family:'Segoe UI','Nirmala UI','Noto Sans Telugu',sans-serif}
 #box{background:#05070d;color:#fff;border-radius:14px;padding:18px;height:560px;display:flex;flex-direction:column}
 #head{text-align:center;min-height:80px}
 #title{font-family:Georgia,'Nirmala UI','Noto Serif Telugu',serif;font-size:30px;color:#e8955a}
 #sub{font-size:16px;color:#c9ced6;margin-top:4px}
 #stage{flex:1;display:flex;flex-wrap:wrap;align-items:center;align-content:center;justify-content:center;gap:10px}
 .node{border:1.5px solid #5b6270;border-radius:12px;padding:12px 16px;min-width:130px;max-width:200px;
  text-align:center;color:#aab0bb;opacity:0;transform:translateY(14px) scale(.95);transition:all .5s}
 .node.show{opacity:1;transform:none} .node b{display:block;font-size:19px;font-weight:600}
 .node small{display:block;margin-top:4px;font-size:13px;color:#9aa1ad}
 .node.active{border-color:#e8955a;color:#fff;box-shadow:0 0 18px rgba(232,149,90,.5)}
 .arrow{font-size:26px;color:#6b7280;opacity:0;transition:opacity .5s} .arrow.show{opacity:1}
 #cap{min-height:62px;text-align:center;font-size:18px;line-height:1.5;color:#e6e8ec;padding:6px 10px}
 #dots{text-align:center;height:14px}
 .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#374151;margin:0 4px}
 .dot.on{background:#e8955a}
 button{padding:8px 14px;margin:10px 6px 0 0;border:1px solid #ccc;border-radius:8px;background:#fff;cursor:pointer;font-size:14px}
</style>
<div id="box"><div id="head"><div id="title"></div><div id="sub"></div></div>
 <div id="stage"></div><div id="cap"></div><div id="dots"></div></div>
<div><button id="play">Play</button><button id="pause">Pause</button><button id="resume">Resume</button>
 <button id="stop">Stop</button><button id="cc">Captions: ON</button></div>
<script>
const D = __DATA__, a = new Audio(), $ = id => document.getElementById(id);
const flat = [];
D.scenes.forEach((s, si) => s.steps.forEach((st, ti) => flat.push({si, ti, st, clip: flat.length})));
let i = -1, scene = -1, paused = false, pending = false, nodes = [], arrows = [];

function dots(n) {
  $('dots').innerHTML = D.scenes.map((_, k) => '<span class="dot' + (k === n ? ' on' : '') + '"></span>').join('');
}
function intro() {
  scene = -1; nodes = []; arrows = [];
  $('title').textContent = D.topic; $('sub').textContent = '';
  $('stage').innerHTML = ''; $('cap').textContent = ''; dots(-1);
}
function build(si) {
  scene = si; const s = D.scenes[si];
  $('title').textContent = s.title; $('sub').textContent = s.subtitle;
  $('stage').innerHTML = ''; nodes = []; arrows = []; dots(si);
  s.steps.forEach((st, k) => {
    let arrow = null;
    if (k > 0) { arrow = document.createElement('div'); arrow.className = 'arrow'; arrow.textContent = '→'; $('stage').appendChild(arrow); }
    const node = document.createElement('div'); node.className = 'node';
    const b = document.createElement('b'); b.textContent = st.label; node.appendChild(b);
    if (st.note) { const n = document.createElement('small'); n.textContent = st.note; node.appendChild(n); }
    $('stage').appendChild(node); nodes.push(node); arrows.push(arrow);
  });
}
function reveal(ti) {
  nodes.forEach(n => n.classList.remove('active'));
  if (arrows[ti]) arrows[ti].classList.add('show');
  nodes[ti].classList.add('show', 'active');
}
function playAt(n) {
  i = n; const f = flat[n];
  if (f.si !== scene) build(f.si);
  requestAnimationFrame(() => reveal(f.ti));
  $('cap').textContent = f.st.say;
  a.src = 'data:audio/mpeg;base64,' + D.clips[f.clip];
  a.play().catch(() => reset());
}
function reset() { a.pause(); paused = false; pending = false; i = -1; intro(); }
a.onended = () => {
  if (i + 1 < flat.length) {
    pending = true;
    setTimeout(() => { if (!paused && pending) { pending = false; playAt(i + 1); } }, 400);
  } else { nodes.forEach(n => n.classList.remove('active')); }
};
$('play').onclick = () => { paused = false; pending = false; playAt(0); };
$('pause').onclick = () => { paused = true; a.pause(); };
$('resume').onclick = () => {
  if (i < 0) return; paused = false;
  if (pending) { pending = false; playAt(i + 1); } else if (!a.ended) a.play();
};
$('stop').onclick = reset;
let on = true;
$('cc').onclick = (e) => { on = !on; $('cap').style.visibility = on ? 'visible' : 'hidden'; e.target.textContent = 'Captions: ' + (on ? 'ON' : 'OFF'); };
intro();
if (D.auto) playAt(0);
</script>
"""


def show(topic_name: str, scenes: list, clips: list, autoplay: bool):
    data = {"topic": topic_name, "scenes": scenes, "auto": autoplay,
            "clips": [base64.b64encode(clip).decode() for clip in clips]}
    html = TEMPLATE.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    components.html(html, height=690)