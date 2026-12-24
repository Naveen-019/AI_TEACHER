"""Audio player with Play, Pause, Resume, Stop and synchronized captions."""
import base64
import json

import streamlit.components.v1 as components

TEMPLATE = """
<style>
 body{font-family:sans-serif;margin:0}
 button{padding:8px 14px;margin:0 6px 8px 0;border:1px solid #ccc;border-radius:8px;background:#fff;cursor:pointer;font-size:14px}
 #cap{padding:12px;background:#F4F6F8;border-radius:8px;min-height:60px;font-size:18px;line-height:1.5}
</style>
<audio id="a" src="data:audio/mpeg;base64,__AUDIO__"></audio>
<div>
 <button id="play">Play</button><button id="pause">Pause</button>
 <button id="resume">Resume</button><button id="stop">Stop</button>
 <button id="cc">Captions: ON</button>
</div>
<div id="cap"></div>
<script>
const a = document.getElementById('a'), cap = document.getElementById('cap');
const marks = __MARKS__;
let on = true;
function update() {
  cap.style.display = on ? 'block' : 'none';
  let current = null;
  for (const m of marks) if (a.currentTime >= m.start) current = m;
  cap.textContent = current ? current.text : (marks.length ? '' : 'Captions are not available for this voice.');
}
document.getElementById('play').onclick = () => { a.currentTime = 0; a.play(); };
document.getElementById('pause').onclick = () => a.pause();
document.getElementById('resume').onclick = () => a.play();
document.getElementById('stop').onclick = () => { a.pause(); a.currentTime = 0; update(); };
document.getElementById('cc').onclick = (e) => { on = !on; e.target.textContent = 'Captions: ' + (on ? 'ON' : 'OFF'); update(); };
a.ontimeupdate = update; a.onended = update;
update();
if (__AUTO__) a.play().catch(() => {});
</script>
"""


def show(audio: bytes, marks: list, autoplay: bool):
    html = (TEMPLATE
            .replace("__AUDIO__", base64.b64encode(audio).decode())
            .replace("__MARKS__", json.dumps(marks).replace("</", "<\\/"))
            .replace("__AUTO__", "true" if autoplay else "false"))
    components.html(html, height=190)