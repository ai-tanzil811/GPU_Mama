"""Single-page local UI for GPU Mama (embedded, no external assets)."""

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GPU Mama</title>
<style>
:root{
  --bg:#0b1020; --bg2:#0f1630; --card:rgba(19,26,46,.92); --card2:#111a33; --border:#243056;
  --text:#e8eeff; --muted:#8b97b8; --accent:#6366f1; --accent2:#22d3ee; --radius:16px;
  --ok:#34d399; --err:#f87171; --warn:#fbbf24; --info:#60a5fa;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{
  font-family:"Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif;
  color:var(--text); min-height:100vh;
  background:
    radial-gradient(1100px 600px at 8% -10%, rgba(99,102,241,.22), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(34,211,238,.14), transparent 55%),
    var(--bg);
}
a{color:#7dd3fc}
.topbar{
  display:flex; flex-wrap:wrap; gap:16px; align-items:center; justify-content:space-between;
  padding:22px clamp(16px,3vw,36px) 14px;
}
.brand{display:flex; gap:14px; align-items:center}
.logo{
  width:46px;height:46px;border-radius:13px;display:grid;place-items:center;font-size:24px;
  background:linear-gradient(135deg,var(--accent),var(--accent2)); box-shadow:0 8px 26px rgba(99,102,241,.45);
}
.brand-name{font-size:21px;font-weight:700;letter-spacing:.2px}
.brand-sub{font-size:12.5px;color:var(--muted);margin-top:2px}
.top-actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.ws-box{display:flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--border);border-radius:12px;padding:5px 8px 5px 12px}
.ws-box label{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.ws-box input{background:transparent;border:0;outline:0;color:var(--text);font-family:ui-monospace,Consolas,monospace;font-size:12.5px;width:min(38vw,360px);padding:6px 4px}
main{padding:6px clamp(16px,3vw,36px) 48px;max-width:1380px;margin:0 auto}
.grid{display:grid;grid-template-columns:minmax(280px,.9fr) minmax(340px,1.1fr);gap:18px;align-items:start}
@media (max-width:920px){.grid{grid-template-columns:1fr}}
.card{
  background:var(--card);border:1px solid var(--border);border-radius:var(--radius);
  padding:18px 18px 16px;box-shadow:0 18px 50px rgba(2,6,23,.45);backdrop-filter:blur(8px);
}
.card-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}
.card-head h2{font-size:15px;margin:0;letter-spacing:.02em}
.muted{color:var(--muted);font-size:12px}
.btn{
  border:1px solid var(--border);background:rgba(255,255,255,.03);color:var(--text);
  border-radius:10px;padding:8px 12px;font-size:13px;cursor:pointer;transition:.15s;font-weight:500;
}
.btn:hover{background:rgba(255,255,255,.08);border-color:#39497c}
.btn.small{padding:6px 10px;font-size:12px}
.btn.ghost{background:rgba(255,255,255,.02)}
.btn.primary{
  background:linear-gradient(135deg,var(--accent),#4f46e5 60%,var(--accent2));
  border:0;color:white;font-weight:700;font-size:14.5px;padding:13px 18px;border-radius:12px;
  box-shadow:0 10px 30px rgba(99,102,241,.38);width:100%;
}
.btn.primary:hover{filter:brightness(1.08)}
.btn.primary:disabled{opacity:.55;cursor:not-allowed;filter:none}
.btn.big{margin-top:14px}
.hidden{display:none !important}
.search{
  width:100%;background:#0c1329;border:1px solid var(--border);border-radius:10px;color:var(--text);
  padding:9px 12px;font-size:13px;outline:0;margin-bottom:10px;
}
.search:focus{border-color:#5166c9}
.file-list{max-height:430px;overflow:auto;display:flex;flex-direction:column;gap:6px;padding-right:2px}
.file-item{
  display:flex;align-items:center;gap:10px;padding:9px 11px;border-radius:10px;cursor:pointer;
  border:1px solid transparent;transition:.12s;
}
.file-item:hover{background:rgba(255,255,255,.04)}
.file-item.sel{background:linear-gradient(135deg,rgba(99,102,241,.22),rgba(34,211,238,.10));border-color:#4b5cc4}
.file-ico{font-size:18px;width:24px;text-align:center}
.file-name{font-size:13px;font-weight:600;word-break:break-all}
.file-path{font-size:11px;color:var(--muted);font-family:ui-monospace,Consolas,monospace;word-break:break-all;margin-top:1px}
.file-meta{margin-left:auto;font-size:11px;color:var(--muted);white-space:nowrap}
.empty{padding:22px 10px;text-align:center;color:var(--muted);font-size:13px;line-height:1.6}
.selected-info{
  border:1px dashed var(--border);border-radius:12px;padding:11px 13px;font-size:13px;color:var(--muted);
  margin-bottom:14px;min-height:44px;display:flex;align-items:center;gap:8px;
}
.selected-info.has{color:var(--text);border-style:solid;background:rgba(99,102,241,.08)}
.field{margin-bottom:13px}
.field>label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px;letter-spacing:.03em}
input[type=text],input[type=password],input[type=number],textarea,select{
  width:100%;background:#0c1329;border:1px solid var(--border);border-radius:10px;color:var(--text);
  padding:9px 11px;font-size:13px;outline:0;font-family:inherit;
}
textarea{resize:vertical;min-height:54px;font-family:ui-monospace,Consolas,monospace;font-size:12px}
input:focus,textarea:focus,select:focus{border-color:#5166c9}
.seg{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.seg button{
  background:#0c1329;border:1px solid var(--border);color:var(--muted);border-radius:11px;padding:10px 6px;
  font-size:13px;font-weight:600;cursor:pointer;transition:.15s;
}
.seg button:hover{border-color:#39497c;color:var(--text)}
.seg button.active{background:linear-gradient(135deg,rgba(99,102,241,.32),rgba(34,211,238,.16));border-color:#6778e6;color:#fff}
.hint{font-size:11.5px;color:var(--muted);margin-top:6px;line-height:1.45}
.toggles{display:flex;flex-wrap:wrap;gap:16px;margin:12px 0 4px}
.toggle{display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;user-select:none}
.toggle input{display:none}
.toggle .track{width:34px;height:19px;border-radius:99px;background:#25315a;position:relative;transition:.15s;flex:none}
.toggle .track::after{content:"";position:absolute;top:2px;left:2px;width:15px;height:15px;border-radius:50%;background:#93a0c4;transition:.15s}
.toggle input:checked+.track{background:linear-gradient(135deg,var(--accent),var(--accent2))}
.toggle input:checked+.track::after{left:17px;background:#fff}
details.advanced{margin-top:12px;border:1px solid var(--border);border-radius:12px;padding:10px 12px;background:rgba(255,255,255,.015)}
details.advanced summary{cursor:pointer;font-size:12.5px;color:#b9c4e6;font-weight:600;outline:0}
details.advanced[open] summary{margin-bottom:10px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:10px}
@media (max-width:560px){.two{grid-template-columns:1fr}}
.error-box{margin-top:12px;background:rgba(248,113,113,.12);border:1px solid rgba(248,113,113,.4);color:#fecaca;border-radius:10px;padding:9px 12px;font-size:12.5px;line-height:1.5;word-break:break-word}
.warn-box{background:rgba(251,191,36,.10);border:1px solid rgba(251,191,36,.35);color:#fde68a;border-radius:10px;padding:9px 12px;font-size:12.5px;margin-bottom:12px;line-height:1.5}
.jobs-card{margin-top:18px}
.job-list{display:flex;flex-direction:column;gap:10px}
.job{border:1px solid var(--border);border-radius:13px;padding:12px 14px;background:rgba(12,19,41,.65)}
.job-top{display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center}
.job-file{font-weight:700;font-size:13.5px;word-break:break-all}
.job-id{font-family:ui-monospace,Consolas,monospace;font-size:11px;color:var(--muted)}
.pill{font-size:11px;font-weight:700;padding:3px 9px;border-radius:99px;letter-spacing:.03em;text-transform:uppercase;border:1px solid transparent}
.st-complete{background:rgba(52,211,153,.14);color:#6ee7b7;border-color:rgba(52,211,153,.35)}
.st-error{background:rgba(248,113,113,.14);color:#fca5a5;border-color:rgba(248,113,113,.4)}
.st-cancel{background:rgba(148,163,184,.14);color:#cbd5e1;border-color:rgba(148,163,184,.35)}
.st-active{background:rgba(96,165,250,.14);color:#93c5fd;border-color:rgba(96,165,250,.4)}
.st-queued{background:rgba(148,163,184,.12);color:#cbd5e1;border-color:rgba(148,163,184,.3)}
.st-running{background:rgba(251,191,36,.14);color:#fcd34d;border-color:rgba(251,191,36,.4)}
.st-pushing_github,.st-launching,.st-fetching,.st-packaging{background:rgba(34,211,238,.12);color:#67e8f9;border-color:rgba(34,211,238,.35)}
.chip{font-size:11px;padding:3px 8px;border-radius:8px;background:rgba(255,255,255,.05);border:1px solid var(--border);color:#c7d2f0}
.job-meta{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;margin-top:8px}
.job-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.job-error{margin-top:9px;font-size:12.5px;color:#fca5a5;line-height:1.5;word-break:break-word}
.job-log{
  margin-top:10px;background:#070c1b;border:1px solid #1c2748;border-radius:10px;padding:10px 12px;
  font-family:ui-monospace,Consolas,monospace;font-size:11.5px;line-height:1.55;color:#b9c7ee;
  max-height:260px;overflow:auto;white-space:pre-wrap;word-break:break-word;
}
.overlay{position:fixed;inset:0;background:rgba(4,8,20,.78);backdrop-filter:blur(6px);display:grid;place-items:center;z-index:50;padding:18px}
.modal{
  width:min(680px,100%);max-height:92vh;overflow:auto;background:#101731;border:1px solid #2c3a68;
  border-radius:18px;padding:22px 22px 18px;box-shadow:0 30px 90px rgba(0,0,0,.6);
}
.modal h2{margin:0 0 4px;font-size:19px}
.modal .sub{color:var(--muted);font-size:12.5px;line-height:1.55;margin-bottom:16px}
.modal .section-title{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:#93a3d1;margin:16px 0 8px;font-weight:700}
.modal-footer{display:flex;justify-content:flex-end;gap:8px;margin-top:18px;flex-wrap:wrap}
.banner{border:1px solid rgba(251,191,36,.35);background:rgba(251,191,36,.08);border-radius:11px;padding:10px 12px;font-size:12.5px;color:#fde68a;margin-bottom:12px;line-height:1.5}
.toast{
  position:fixed;right:18px;bottom:18px;z-index:80;background:#162046;border:1px solid #3a4a82;color:#e8eeff;
  padding:11px 15px;border-radius:12px;font-size:13px;box-shadow:0 16px 40px rgba(0,0,0,.5);max-width:min(420px,90vw);
}
.toast.err{border-color:rgba(248,113,113,.5);background:#2a1420;color:#fecaca}
.toast.ok{border-color:rgba(52,211,153,.45);background:#0f2a24;color:#a7f3d0}
.footnote{text-align:center;color:var(--muted);font-size:11.5px;margin-top:20px;line-height:1.6}
.pulse{animation:pulse 1.6s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.55}}
::-webkit-scrollbar{width:9px;height:9px}
::-webkit-scrollbar-thumb{background:#28345c;border-radius:9px}
::-webkit-scrollbar-track{background:transparent}
</style>
</head>
<body>
<header class="topbar">
  <div class="brand">
    <div class="logo">🚀</div>
    <div>
      <div class="brand-name">GPU Mama</div>
      <div class="brand-sub">Write code in any IDE · press Push &amp; Run · outputs saved automatically</div>
    </div>
  </div>
  <div class="top-actions">
    <div class="ws-box">
      <label>Workspace</label>
      <input id="wsInput" spellcheck="false" placeholder="path to your project">
      <button class="btn ghost small" onclick="loadWorkspaceFromInput()">Load</button>
    </div>
    <button class="btn ghost" onclick="openSettings(false)">⚙ Settings</button>
  </div>
</header>

<main>
  <div class="grid">
    <section class="card">
      <div class="card-head">
        <h2>📓 Choose a notebook or script</h2>
        <button class="btn ghost small" onclick="refreshFiles()">↻ Refresh</button>
      </div>
      <input id="fileSearch" class="search" placeholder="Search .ipynb and .py files…" oninput="renderFiles()">
      <div id="fileList" class="file-list"><div class="empty">Loading…</div></div>
    </section>

    <section class="card">
      <div class="card-head"><h2>⚙️ Run configuration</h2></div>
      <div id="selectedInfo" class="selected-info">Select a notebook or script on the left.</div>

      <div class="field">
        <label>Accelerator for this run</label>
        <div class="seg" id="accelSeg">
          <button data-acc="gpu" onclick="setAccel('gpu')">⚡ GPU</button>
          <button data-acc="tpu" onclick="setAccel('tpu')">🧠 TPU</button>
          <button data-acc="none" onclick="setAccel('none')">🖥 CPU only</button>
        </div>
        <div class="hint" id="accelHint"></div>
      </div>

      <div class="toggles">
        <label class="toggle" title="Required to download datasets, pip install or call APIs"><input type="checkbox" id="optInternet"><span class="track"></span> Internet</label>
        <label class="toggle" title="Private kernels are only visible to you"><input type="checkbox" id="optPrivate"><span class="track"></span> Private</label>
        <label class="toggle" id="optGithubWrap" title="Commit the file and push to your configured GitHub repo"><input type="checkbox" id="optGithub"><span class="track"></span> Push to GitHub</label>
      </div>

      <details class="advanced">
        <summary>Advanced options (title, kernel slug, datasets, competitions…)</summary>
        <div class="two">
          <div class="field"><label>Run title (optional)</label><input type="text" id="optTitle" placeholder="defaults to the file name"></div>
          <div class="field"><label>Kernel slug (optional)</label><input type="text" id="optSlug" placeholder="auto from title"></div>
        </div>
        <div class="two">
          <div class="field"><label>Dataset sources (one per line or comma)</label><textarea id="optDatasets" placeholder="owner/dataset-name"></textarea></div>
          <div class="field"><label>Competition sources (one per line or comma)</label><textarea id="optCompetitions" placeholder="titanic"></textarea></div>
        </div>
        <div class="two">
          <div class="field"><label>GPU/TPU machine shape (optional)</label><input type="text" id="optMachine" placeholder="e.g. NvidiaTeslaT4 or TpuV5E8"></div>
          <div class="field"><label>Kernel sources (optional)</label><textarea id="optKernelSources" placeholder="owner/kernel-slug"></textarea></div>
        </div>
        <div class="two">
          <div class="field"><label>Local data folders to upload as Kaggle datasets</label><textarea id="optLocalData" placeholder="data/train&#10;data/val"></textarea></div>
          <div class="field"><label>Model sources (optional)</label><textarea id="optModels" placeholder="owner/model/framework/variation"></textarea></div>
        </div>
        <div class="toggles">
          <label class="toggle" title="If requirements.txt sits next to the file or in the workspace root, install it in the run"><input type="checkbox" id="optReq"><span class="track"></span> Install requirements.txt</label>
          <label class="toggle" title="Save a new kernel version on Kaggle without running it (--no-run)"><input type="checkbox" id="optNoRun"><span class="track"></span> Save without running</label>
        </div>
      </details>

      <button id="pushBtn" class="btn primary big" onclick="pushRun()">🚀 Push &amp; Run on Kaggle</button>
      <div id="pushError" class="error-box hidden"></div>
      <div class="hint" style="margin-top:9px">Your PC can be switched off afterwards — the run continues on Kaggle, and the outputs are downloaded the next time this app is open (or on the next <b>Push &amp; Run</b>).</div>
    </section>
  </div>

  <section class="card jobs-card">
    <div class="card-head">
      <h2>📦 Runs &amp; outputs</h2>
      <span id="jobsMeta" class="muted"></span>
    </div>
    <div id="jobList" class="job-list"><div class="empty">No runs yet. Choose a file and press <b>Push &amp; Run on Kaggle</b>.</div></div>
  </section>

  <div class="footnote">Works from any IDE — edit code in VS Code, PyCharm, Jupyter or anything else, save, then press Push &amp; Run here.<br>State lives in <code>&lt;workspace&gt;/.gpu-mama/</code> · credentials in <code>~/.kaggle/kaggle.json</code> · settings in <code>~/.gpu-mama/</code></div>
</main>

<div id="settingsOverlay" class="overlay hidden">
  <div class="modal">
    <h2 id="settingsTitle">Connect your accounts</h2>
    <div class="sub" id="settingsSub">One-time setup. Kaggle runs your code on its servers with the accelerator you pick; GitHub push is optional.</div>
    <div id="cliBanner" class="banner hidden">
      Kaggle CLI was not found on this computer. Install it once with pip:
      <button class="btn small" style="margin-left:8px" onclick="installKaggle()">Install Kaggle CLI</button>
      <span id="installMsg"></span>
    </div>
    <div id="settingsError" class="error-box hidden"></div>

    <div class="section-title">Kaggle</div>
    <div class="two">
      <div class="field"><label>Kaggle username</label><input type="text" id="fUsername" placeholder="your-kaggle-username" autocomplete="off"></div>
      <div class="field"><label>API key</label><input type="password" id="fKey" placeholder="paste from kaggle.json" autocomplete="off"></div>
    </div>
    <div class="hint">Get it at <a href="https://www.kaggle.com/settings" target="_blank" rel="noopener">kaggle.com/settings → API → Create New Token</a>. The downloaded <code>kaggle.json</code> contains your username and key. Saved to <code>~/.kaggle/kaggle.json</code> (never uploaded anywhere else).</div>

    <div class="section-title">Workspace &amp; outputs</div>
    <div class="two">
      <div class="field"><label>Workspace folder (where your code lives)</label><input type="text" id="fWorkspace" spellcheck="false"></div>
      <div class="field"><label>Outputs folder (relative to workspace or absolute)</label><input type="text" id="fOutputs" placeholder=".kaggle-outputs"></div>
    </div>

    <div class="section-title">GitHub (optional)</div>
    <div class="two">
      <div class="field"><label>Repository</label><input type="text" id="fRepo" spellcheck="false" placeholder="owner/repo or https://github.com/owner/repo"></div>
      <div class="field"><label>Branch</label><input type="text" id="fBranch" placeholder="main"></div>
    </div>
    <div class="field"><label>Personal access token (optional, repo scope)</label><input type="password" id="fToken" placeholder="github_pat_… or leave blank to use Git Credential Manager" autocomplete="off"></div>
    <div class="hint">If you leave the repo empty, GitHub push is skipped. If you add a repo, the pushed file is committed and pushed before every Kaggle launch (you can turn it off per run).</div>

    <div class="section-title">Defaults</div>
    <div class="two">
      <div class="field"><label>Default accelerator</label>
        <select id="fAccel"><option value="gpu">GPU</option><option value="tpu">TPU</option><option value="none">CPU only</option></select>
      </div>
      <div class="field"><label>Per-run defaults</label>
        <div class="toggles" style="margin-top:8px">
          <label class="toggle"><input type="checkbox" id="fInternet"><span class="track"></span> Internet</label>
          <label class="toggle"><input type="checkbox" id="fPrivate"><span class="track"></span> Private</label>
          <label class="toggle"><input type="checkbox" id="fPushGithub"><span class="track"></span> GitHub</label>
          <label class="toggle" title="Desktop notification + terminal bell when a run finishes"><input type="checkbox" id="fNotify"><span class="track"></span> Notifications</label>
          <label class="toggle" title="Install requirements.txt automatically in each run when one is found"><input type="checkbox" id="fReq"><span class="track"></span> requirements.txt</label>
        </div>
      </div>
    </div>

    <div class="modal-footer">
      <button class="btn ghost" id="settingsCloseBtn" onclick="closeSettings()">Close</button>
      <button class="btn primary" style="width:auto;padding:11px 20px" id="saveSettingsBtn" onclick="saveSettings()">Save &amp; verify</button>
    </div>
  </div>
</div>

<div id="toast" class="toast hidden"></div>

<script>
const S = {cfg:null, workspace:"", files:[], jobs:[], selected:null, accel:"gpu", expanded:new Set(), firstRun:false, jobsTimer:null, outputsRoot:""};
const ACCEL_HINT = {
  gpu: "Runs on a Kaggle GPU machine (T4 / P100 class). Great for deep learning training.",
  tpu: "Runs on a Kaggle TPU machine. Pick a TPU shape in Advanced if you need a specific one.",
  none: "CPU-only Kaggle machine. Fastest to start; fine for simple notebooks and scripts."
};

function esc(v){
  return String(v==null?"":v).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
}
async function api(path, opts){
  const res = await fetch(path, Object.assign({headers:{"Content-Type":"application/json"}}, opts||{}));
  let data = {};
  try { data = await res.json(); } catch(e) {}
  if(!res.ok){ throw new Error(data.error || ("Request failed (" + res.status + ")")); }
  return data;
}
function toast(msg, kind){
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = "toast show " + (kind||"");
  clearTimeout(toast._t);
  toast._t = setTimeout(()=>{ el.className = "toast hidden"; }, 4200);
}
function fmtTime(ts){
  if(!ts) return "";
  try { return new Date(ts*1000).toLocaleString(); } catch(e){ return ""; }
}
function fmtSize(n){
  if(n<1024) return n+" B";
  if(n<1024*1024) return (n/1024).toFixed(1)+" KB";
  return (n/1024/1024).toFixed(1)+" MB";
}

/* ---------------- boot ---------------- */
async function init(){
  try{
    S.cfg = await api("/api/config");
    S.workspace = S.cfg.workspace || S.cfg.cwd || "";
    document.getElementById("wsInput").value = S.workspace;
    applyConfigToForm();
    applyDefaultsToRunForm();
    S.accel = S.cfg.default_accelerator || "gpu";
    setAccel(S.accel);
    if(!S.cfg.setup_complete){ openSettings(true); }
    await refreshAll();
    startJobsPolling();
  }catch(e){
    toast("Could not reach the GPU Mama server: " + e.message, "err");
  }
}
function applyDefaultsToRunForm(){
  document.getElementById("optInternet").checked = !!S.cfg.default_internet;
  document.getElementById("optPrivate").checked = !!S.cfg.default_private;
  document.getElementById("optGithub").checked = !!S.cfg.push_github;
  document.getElementById("optReq").checked = S.cfg.install_requirements !== false;
  document.getElementById("optNoRun").checked = false;
  const hasRepo = S.cfg.has_github_repo;
  document.getElementById("optGithubWrap").style.display = hasRepo ? "" : "none";
  document.getElementById("optGithubWrap").title = hasRepo ? ("Push to " + S.cfg.github_repo) : "";
}

/* ---------------- files ---------------- */
async function refreshFiles(){
  try{
    const data = await api("/api/files?workspace=" + encodeURIComponent(S.workspace));
    S.files = data.files || [];
    S.outputsRoot = data.outputs_root || "";
    if(S.selected && !S.files.some(f=>f.path===S.selected)){ S.selected = null; }
    renderFiles();
    renderSelected();
  }catch(e){
    document.getElementById("fileList").innerHTML = '<div class="empty">' + esc(e.message) + '</div>';
  }
}
function renderFiles(){
  const q = (document.getElementById("fileSearch").value || "").toLowerCase().trim();
  const list = S.files.filter(f => !q || f.path.toLowerCase().includes(q));
  const el = document.getElementById("fileList");
  if(!list.length){
    el.innerHTML = '<div class="empty">' + (S.files.length ? "No files match your search." : "No .ipynb or .py files found in this workspace.<br>Pick a different workspace folder above and press Load.") + '</div>';
    return;
  }
  el.innerHTML = list.map(f=>{
    const sel = S.selected === f.path ? " sel" : "";
    const icon = f.ext === ".ipynb" ? "📓" : "🐍";
    return '<div class="file-item' + sel + '" onclick="selectFile(' + esc(JSON.stringify(f.path)) + ')">' +
      '<div class="file-ico">' + icon + '</div>' +
      '<div style="min-width:0"><div class="file-name">' + esc(f.name) + '</div><div class="file-path">' + esc(f.dir || "./") + '</div></div>' +
      '<div class="file-meta">' + fmtSize(f.size) + '<br>' + esc(f.mtime_text||"") + '</div></div>';
  }).join("");
}
function selectFile(path){
  S.selected = path;
  renderFiles();
  renderSelected();
}
function renderSelected(){
  const el = document.getElementById("selectedInfo");
  if(!S.selected){ el.className = "selected-info"; el.textContent = "Select a notebook or script on the left."; return; }
  const ext = S.selected.toLowerCase().endsWith(".ipynb") ? "Jupyter notebook" : "Python script";
  el.className = "selected-info has";
  el.innerHTML = '<span>' + (ext === "Jupyter notebook" ? "📓" : "🐍") + '</span><b>' + esc(S.selected) + '</b>';
}

/* ---------------- run form ---------------- */
function setAccel(acc){
  S.accel = acc;
  document.querySelectorAll("#accelSeg button").forEach(b=>{
    b.classList.toggle("active", b.getAttribute("data-acc") === acc);
  });
  document.getElementById("accelHint").textContent = ACCEL_HINT[acc] || "";
}
function parseLines(id){
  return document.getElementById(id).value.split(/[\n,]/).map(s=>s.trim()).filter(Boolean);
}
async function pushRun(){
  const errEl = document.getElementById("pushError");
  errEl.classList.add("hidden");
  if(!S.selected){
    errEl.textContent = "Choose a notebook or script first.";
    errEl.classList.remove("hidden");
    return;
  }
  const btn = document.getElementById("pushBtn");
  btn.disabled = true;
  const old = btn.innerHTML;
  btn.innerHTML = "⏳ Pushing…";
  try{
    const body = {
      workspace: S.workspace,
      file: S.selected,
      accelerator: S.accel,
      internet: document.getElementById("optInternet").checked,
      private: document.getElementById("optPrivate").checked,
      push_github: document.getElementById("optGithub").checked,
      title: document.getElementById("optTitle").value.trim(),
      slug: document.getElementById("optSlug").value.trim(),
      datasets: parseLines("optDatasets"),
      competitions: parseLines("optCompetitions"),
      kernel_sources: parseLines("optKernelSources"),
      model_sources: parseLines("optModels"),
      local_datasets: parseLines("optLocalData"),
      install_requirements: document.getElementById("optReq").checked ? "auto" : "off",
      no_run: document.getElementById("optNoRun").checked,
      machine_shape: document.getElementById("optMachine").value.trim()
    };
    const data = await api("/api/jobs", {method:"POST", body: JSON.stringify(body)});
    S.expanded.add(data.job.id);
    toast("Queued " + data.job.file + " — watch the Runs list below.", "ok");
    await refreshJobs();
    const jc = document.querySelector(".jobs-card");
    if(jc && jc.scrollIntoView) jc.scrollIntoView({behavior:"smooth", block:"nearest"});
  }catch(e){
    errEl.textContent = e.message;
    errEl.classList.remove("hidden");
  }finally{
    btn.disabled = false;
    btn.innerHTML = old;
  }
}

/* ---------------- jobs ---------------- */
function startJobsPolling(){
  clearInterval(S.jobsTimer);
  S.jobsTimer = setInterval(()=>{ if(!document.hidden) refreshJobs(); }, 2500);
}
async function refreshJobs(){
  if(!S.workspace) return;
  try{
    const data = await api("/api/jobs?workspace=" + encodeURIComponent(S.workspace));
    S.jobs = data.jobs || [];
    renderJobs();
  }catch(e){ /* keep old list */ }
}
function statusClass(st){
  if(st === "complete") return "st-complete";
  if(st === "error") return "st-error";
  if(st === "cancel") return "st-cancel";
  if(st === "running") return "st-running pulse";
  if(st === "queued") return "st-queued";
  return "st-" + st;
}
function statusLabel(st){
  const map = {queued:"Queued", packaging:"Packaging", pushing_github:"Pushing to GitHub", launching:"Launching on Kaggle", running:"Running on Kaggle", fetching:"Downloading outputs", complete:"Complete", error:"Failed", cancel:"Cancelled"};
  return map[st] || st;
}
function renderJobs(){
  const el = document.getElementById("jobList");
  const meta = document.getElementById("jobsMeta");
  if(!S.jobs.length){
    el.innerHTML = '<div class="empty">No runs yet. Choose a file and press <b>Push &amp; Run on Kaggle</b>.</div>';
    meta.textContent = "";
    return;
  }
  const active = S.jobs.filter(j=>["queued","packaging","pushing_github","launching","running","fetching"].includes(j.status)).length;
  meta.textContent = S.jobs.length + " run" + (S.jobs.length===1?"":"s") + (active ? " · " + active + " active" : "");
  el.innerHTML = S.jobs.map(j=>{
    const o = j.options || {};
    const isOpen = S.expanded.has(j.id);
    const log = (j.log || []).slice(-120).join("\n");
    const open = isOpen ? "" : " hidden";
    const activeCls = (j.status==="running"||j.status==="launching"||j.status==="fetching") ? " pulse" : "";
    let chips = '<span class="chip">' + esc((o.accelerator||"gpu").toUpperCase()) + '</span>' +
      '<span class="chip">Internet ' + (o.internet ? "on" : "off") + '</span>' +
      '<span class="chip">' + (o.private ? "Private" : "Public") + '</span>';
    if(j.github) chips += '<span class="chip">GitHub ✓</span>';
    if(j.kernel_version) chips += '<span class="chip">v' + esc(String(j.kernel_version)) + '</span>';
    if(j.requirements_file) chips += '<span class="chip">requirements.txt</span>';
    if(o.no_run || j.remote_status === "saved") chips += '<span class="chip">Saved, not run</span>';
    let kernel = "";
    if(j.url){
      kernel = '<a href="' + esc(j.url) + '" target="_blank" rel="noopener">' + esc(j.kernel_slug || j.url) + '</a>';
    } else if(j.kernel_slug){
      kernel = esc(j.kernel_slug);
    }
    let actions = '<button class="btn ghost small" onclick="toggleLog(' + esc(JSON.stringify(j.id)) + ')">' + (isOpen ? "Hide log" : "Show log") + '</button>';
    if(j.output_dir && j.status !== "running"){
      actions += '<button class="btn ghost small" onclick="openOutputs(' + esc(JSON.stringify(j.id)) + ')">📂 Open outputs</button>';
    }
    if(j.kernel_slug && ["complete","error","cancel"].includes(j.status)){
      actions += '<button class="btn ghost small" onclick="refetchJob(' + esc(JSON.stringify(j.id)) + ')">↻ Re-fetch outputs</button>';
    }
    return '<div class="job">' +
      '<div class="job-top">' +
        '<span class="pill ' + statusClass(j.status) + activeCls + '">' + esc(statusLabel(j.status)) + '</span>' +
        '<span class="job-file">' + esc(j.file) + '</span>' +
        '<span class="job-id">' + esc(j.id) + '</span>' +
      '</div>' +
      '<div class="job-meta">' + chips + (kernel ? '<span class="muted">' + kernel + '</span>' : '') +
        '<span class="muted" style="margin-left:auto">' + esc(fmtTime(j.created_at)) + '</span></div>' +
      (j.error ? '<div class="job-error">' + esc(j.error) + '</div>' : '') +
      (j.output_dir && j.status === "complete" ? '<div class="hint" style="margin-top:8px">Saved in <code>' + esc(j.output_dir) + '</code>' + (j.latest_dir ? ' · latest copy: <code>' + esc(j.latest_dir) + '</code>' : '') + '</div>' : '') +
      '<div class="job-actions">' + actions + '</div>' +
      '<pre class="job-log' + open + '" id="log-' + esc(j.id) + '">' + (log ? esc(log) : "(no log yet)") + '</pre>' +
    '</div>';
  }).join("");
}
function toggleLog(id){
  const pre = document.getElementById("log-" + id);
  if(S.expanded.has(id)){ S.expanded.delete(id); if(pre) pre.classList.add("hidden"); }
  else { S.expanded.add(id); if(pre) pre.classList.remove("hidden"); }
  renderJobs();
}
async function openOutputs(id){
  try{
    const data = await api("/api/open", {method:"POST", body: JSON.stringify({workspace:S.workspace, job_id:id})});
    if(data.note) toast(data.note);
  }catch(e){ toast(e.message, "err"); }
}
async function refetchJob(id){
  try{
    await api("/api/refetch", {method:"POST", body: JSON.stringify({workspace:S.workspace, job_id:id})});
    S.expanded.add(id);
    toast("Re-checking Kaggle and downloading outputs…", "ok");
    refreshJobs();
  }catch(e){ toast(e.message, "err"); }
}

/* ---------------- workspace ---------------- */
async function loadWorkspaceFromInput(){
  const value = document.getElementById("wsInput").value.trim();
  if(!value){ toast("Enter a workspace folder path.", "err"); return; }
  try{
    const data = await api("/api/workspace", {method:"POST", body: JSON.stringify({workspace:value})});
    S.workspace = data.workspace;
    document.getElementById("wsInput").value = S.workspace;
    S.selected = null;
    S.expanded.clear();
    toast("Workspace loaded.", "ok");
    await refreshAll();
  }catch(e){ toast(e.message, "err"); }
}
async function refreshAll(){
  applyDefaultsToRunForm();
  await refreshFiles();
  await refreshJobs();
}

/* ---------------- settings ---------------- */
function applyConfigToForm(){
  const c = S.cfg;
  document.getElementById("fUsername").value = c.kaggle_username || "";
  document.getElementById("fKey").value = "";
  document.getElementById("fKey").placeholder = c.has_kaggle_key ? "•••••••• saved — leave blank to keep" : "paste from kaggle.json";
  document.getElementById("fWorkspace").value = c.workspace || "";
  document.getElementById("fOutputs").value = c.outputs_subdir || ".kaggle-outputs";
  document.getElementById("fRepo").value = c.github_repo || "";
  document.getElementById("fBranch").value = c.github_branch || "main";
  document.getElementById("fToken").value = "";
  document.getElementById("fToken").placeholder = c.has_github_token ? "•••••••• saved — leave blank to keep" : "github_pat_… (optional)";
  document.getElementById("fAccel").value = c.default_accelerator || "gpu";
  document.getElementById("fInternet").checked = !!c.default_internet;
  document.getElementById("fPrivate").checked = !!c.default_private;
  document.getElementById("fPushGithub").checked = !!c.push_github;
  document.getElementById("fNotify").checked = c.notify !== false;
  document.getElementById("fReq").checked = c.install_requirements !== false;
  const banner = document.getElementById("cliBanner");
  if(c.kaggle_cli && c.kaggle_cli.available){ banner.classList.add("hidden"); }
  else { banner.classList.remove("hidden"); }
}
function openSettings(firstRun){
  S.firstRun = !!firstRun || !S.cfg.setup_complete;
  document.getElementById("settingsTitle").textContent = S.firstRun ? "👋 Welcome — connect your accounts" : "Settings";
  document.getElementById("settingsSub").textContent = S.firstRun
    ? "One-time setup. Kaggle runs your code on its servers with the accelerator you pick; GitHub push is optional."
    : "Update credentials, workspace, GitHub repo and per-run defaults.";
  document.getElementById("settingsCloseBtn").style.display = S.firstRun ? "none" : "";
  document.getElementById("settingsError").classList.add("hidden");
  applyConfigToForm();
  document.getElementById("settingsOverlay").classList.remove("hidden");
}
function closeSettings(){
  if(S.firstRun && S.cfg && !S.cfg.setup_complete){ return; }
  document.getElementById("settingsOverlay").classList.add("hidden");
}
async function saveSettings(){
  const errEl = document.getElementById("settingsError");
  errEl.classList.add("hidden");
  const btn = document.getElementById("saveSettingsBtn");
  btn.disabled = true;
  const old = btn.textContent;
  btn.textContent = "Saving…";
  try{
    const body = {
      kaggle_username: document.getElementById("fUsername").value.trim(),
      kaggle_key: document.getElementById("fKey").value.trim(),
      workspace: document.getElementById("fWorkspace").value.trim(),
      outputs_subdir: document.getElementById("fOutputs").value.trim() || ".kaggle-outputs",
      github_repo: document.getElementById("fRepo").value.trim(),
      github_branch: document.getElementById("fBranch").value.trim() || "main",
      github_token: document.getElementById("fToken").value.trim(),
      default_accelerator: document.getElementById("fAccel").value,
      default_internet: document.getElementById("fInternet").checked,
      default_private: document.getElementById("fPrivate").checked,
      push_github: document.getElementById("fPushGithub").checked,
      notify: document.getElementById("fNotify").checked,
      install_requirements: document.getElementById("fReq").checked
    };
    const data = await api("/api/onboard", {method:"POST", body: JSON.stringify(body)});
    S.cfg = data.config;
    S.workspace = S.cfg.workspace || S.workspace;
    document.getElementById("wsInput").value = S.workspace;
    S.accel = S.cfg.default_accelerator || S.accel;
    setAccel(S.accel);
    document.getElementById("settingsOverlay").classList.add("hidden");
    toast(data.message || "Settings saved.", data.warning ? "" : "ok");
    if(data.warning) toast(data.warning, "err");
    applyConfigToForm();
    await refreshAll();
  }catch(e){
    errEl.textContent = e.message;
    errEl.classList.remove("hidden");
  }finally{
    btn.disabled = false;
    btn.textContent = old;
  }
}
async function installKaggle(){
  const msg = document.getElementById("installMsg");
  msg.textContent = " installing…";
  try{
    const data = await api("/api/install-kaggle", {method:"POST", body:"{}"});
    msg.textContent = data.ok ? " installed ✓" : " failed";
    S.cfg = await api("/api/config");
    applyConfigToForm();
    toast(data.ok ? "Kaggle CLI installed." : "Install failed: " + data.output, data.ok ? "ok" : "err");
  }catch(e){ msg.textContent = ""; toast(e.message, "err"); }
}

init();
</script>
</body>
</html>
"""
