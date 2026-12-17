export const ADMIN_HTML = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="no-referrer">
<meta name="theme-color" content="#050505">
<title>FRIDAY PRIVATE · 创始人专属</title>
<style>
:root{color-scheme:dark;--bg:#050505;--card:#0b0c0a;--card2:#101210;--ink:#f4f5f1;--muted:#8e928a;--dim:#5f635c;--lime:#c8ff3d;--lime-ink:#0a1000;--line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.14);--red:#ff8a8a;--amber:#ffd166}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.6 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif;-webkit-font-smoothing:antialiased}
body::before{content:"";position:fixed;inset:0;pointer-events:none;background:radial-gradient(620px 300px at 85% -90px,rgba(200,255,61,.08),transparent 70%);z-index:0}
[hidden]{display:none!important}
button,input,select,textarea{font:inherit}
a{color:inherit}
.wrap{position:relative;z-index:1;width:min(780px,100%);margin:0 auto;padding:20px 16px 60px}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:34px;height:34px;border-radius:11px;background:var(--lime);color:var(--lime-ink);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:16px;flex:0 0 auto}
.brand strong{display:block;font-size:11px;letter-spacing:.16em}
.brand small{display:block;font-size:9.5px;color:var(--muted);letter-spacing:.08em}

/* login */
.login{position:relative;z-index:1;min-height:100dvh;display:flex;flex-direction:column;justify-content:center;width:min(380px,calc(100% - 36px));margin:0 auto;padding:40px 0}
.login .brand{margin-bottom:28px}
.login h1{font-size:clamp(26px,7vw,32px);letter-spacing:-.03em;line-height:1.15;margin:0 0 8px;font-weight:800}
.login .sub{color:var(--muted);font-size:13px;margin:0 0 24px}
.login label{display:block;font-size:10.5px;color:var(--lime);letter-spacing:.1em;font-weight:650;margin-bottom:7px}
.login input{width:100%;background:#0a0a0a;border:1px solid var(--line2);border-radius:14px;padding:14px;color:var(--ink);font-size:15px;letter-spacing:.04em}
.login input:focus{outline:none;border-color:rgba(200,255,61,.45);box-shadow:0 0 0 3px rgba(200,255,61,.07)}
.login button{width:100%;margin-top:10px;border:0;border-radius:14px;background:var(--lime);color:var(--lime-ink);padding:13px 16px;font-weight:750;font-size:14px;cursor:pointer}
.login button:disabled{opacity:.55}
.err{min-height:20px;font-size:11.5px;color:var(--red);margin-top:10px}
.fine{font-size:10.5px;color:var(--dim);line-height:1.75;border-top:1px solid var(--line);padding-top:14px;margin-top:20px}

/* app */
header.top{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:6px 0 16px}
.top-acts{display:flex;gap:8px}
.icon-btn{background:var(--card);border:1px solid var(--line2);color:var(--ink);border-radius:10px;padding:8px 11px;font-size:12px;cursor:pointer}
.icon-btn:active{transform:scale(.98)}
.notice{font-size:11.5px;color:var(--muted);line-height:1.7;background:rgba(255,255,255,.025);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:14px}
.notice b{color:var(--lime);font-weight:650}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:16px;margin-bottom:14px}
.card h2{font-size:15px;margin:0 0 4px;letter-spacing:-.01em}
.card .hint{font-size:11.5px;color:var(--muted);margin:0 0 14px}
.field{margin-bottom:12px}
.field>label{display:block;font-size:10.5px;color:var(--muted);letter-spacing:.06em;margin-bottom:6px;font-weight:600}
.inp{width:100%;background:#0a0a0a;border:1px solid var(--line2);border-radius:12px;padding:11px 12px;color:var(--ink);font-size:14px}
.inp::placeholder{color:var(--dim)}
.inp:focus{outline:none;border-color:rgba(200,255,61,.45)}
.chips{display:flex;flex-wrap:wrap;gap:7px}
.chip{background:#0a0a0a;border:1px solid var(--line2);color:var(--muted);border-radius:999px;padding:7px 12px;font-size:12px;cursor:pointer;transition:all .12s}
.chip.on{background:var(--lime);color:var(--lime-ink);border-color:var(--lime);font-weight:700}
.scope{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.scope button{text-align:left;background:#0a0a0a;border:1px solid var(--line2);border-radius:12px;padding:10px 11px;color:var(--ink);cursor:pointer}
.scope button b{display:block;font-size:12.5px;font-weight:650}
.scope button small{display:block;font-size:10.5px;color:var(--muted);margin-top:3px;line-height:1.45}
.scope button.on{border-color:var(--lime);background:rgba(200,255,61,.07)}
.scope button.on b{color:var(--lime)}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;border:0;border-radius:12px;background:var(--lime);color:var(--lime-ink);padding:11px 15px;font-size:13px;font-weight:750;cursor:pointer}
.btn:disabled{opacity:.55;cursor:default}
.btn.ghost{background:transparent;border:1px solid var(--line2);color:var(--ink);font-weight:600}
.btn.danger{background:transparent;border:1px solid rgba(255,138,138,.35);color:var(--red);font-weight:600}
.btn.sm{padding:7px 11px;font-size:11.5px;border-radius:10px}
.create-acts{display:flex;align-items:center;gap:12px;margin-top:4px}
.create-acts .mini{font-size:10.5px;color:var(--dim);line-height:1.5}

.created{background:rgba(200,255,61,.06);border:1px solid rgba(200,255,61,.28);border-radius:16px;padding:14px;margin-bottom:14px}
.created .lb{font-size:10.5px;color:var(--lime);letter-spacing:.08em;font-weight:700;margin-bottom:8px}
.linkrow{display:flex;gap:8px;align-items:center}
.linkbox{flex:1;min-width:0;background:#060706;border:1px solid var(--line2);border-radius:10px;padding:9px 10px;font:11px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.created .mini{font-size:10.5px;color:var(--muted);margin-top:8px;line-height:1.6}

.list-head{display:flex;align-items:baseline;justify-content:space-between;margin:20px 2px 10px}
.list-head h2{font-size:14px;margin:0;letter-spacing:.01em}
.list-head span{font-size:11px;color:var(--muted)}
.inv{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px;margin-bottom:12px}
.inv.off{opacity:.72}
.inv-top{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;margin-bottom:4px}
.inv-label{font-size:15px;font-weight:700;letter-spacing:-.01em;word-break:break-word}
.inv-note{font-size:11.5px;color:var(--muted);margin:2px 0 0;line-height:1.55;word-break:break-word}
.badges{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}
.badge{display:inline-flex;align-items:center;border-radius:999px;padding:3px 8px;font-size:10px;letter-spacing:.03em;border:1px solid var(--line2);color:var(--muted);white-space:nowrap}
.badge.lime{background:rgba(200,255,61,.1);border-color:rgba(200,255,61,.35);color:var(--lime)}
.badge.red{background:rgba(255,138,138,.08);border-color:rgba(255,138,138,.3);color:var(--red)}
.badge.amber{background:rgba(255,209,102,.08);border-color:rgba(255,209,102,.3);color:var(--amber)}
.badge.dim{color:var(--dim)}
.inv-link{display:flex;align-items:center;gap:8px;margin-top:11px;background:#070806;border:1px solid var(--line);border-radius:11px;padding:7px 9px}
.inv-link code{flex:1;min-width:0;font:10.5px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}
.stat{background:var(--card2);border:1px solid var(--line);border-radius:11px;padding:8px 9px;min-width:0}
.stat small{display:block;font-size:9.5px;color:var(--dim);letter-spacing:.03em;margin-bottom:2px}
.stat b{display:block;font-size:12px;font-weight:650;line-height:1.4;word-break:break-word}
.stat b.lime{color:var(--lime)}
.flags{display:flex;flex-wrap:wrap;gap:6px;margin-top:11px}
.flag{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;border-radius:8px;padding:4px 8px;border:1px solid var(--line);color:var(--dim);background:#080908}
.flag.on{border-color:rgba(200,255,61,.35);background:rgba(200,255,61,.08);color:var(--lime)}
.flag i{font-style:normal;font-size:9px}
.watched{margin-top:11px;display:grid;gap:7px}
.wrow{display:flex;gap:8px;align-items:flex-start}
.wrow .wk{flex:0 0 62px;font-size:10px;color:var(--dim);padding-top:3px;letter-spacing:.04em}
.wvals{display:flex;flex-wrap:wrap;gap:5px;flex:1}
.wval{font-size:10.5px;color:var(--ink);background:#111311;border:1px solid var(--line);border-radius:7px;padding:3px 7px;line-height:1.45}
.none{font-size:11px;color:var(--dim);margin-top:9px}
.inv-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:12px;padding-top:11px;border-top:1px solid var(--line)}
.ident{font-size:10px;color:var(--dim);line-height:1.5}
.inv-acts{display:flex;gap:6px;flex:0 0 auto}
details.tl{margin-top:10px}
details.tl summary{font-size:11px;color:var(--muted);cursor:pointer;list-style:none;display:inline-flex;align-items:center;gap:5px;padding:4px 0}
details.tl summary::-webkit-details-marker{display:none}
details.tl summary::before{content:"+";color:var(--lime);font-weight:700}
details.tl[open] summary::before{content:"−"}
.tl-list{margin-top:6px;border-left:1px solid var(--line);padding-left:10px;display:grid;gap:6px}
.tl-item{font-size:10.5px;color:var(--muted);line-height:1.55}
.tl-item b{color:var(--ink);font-weight:600}
.tl-item time{color:var(--dim);font-variant-numeric:tabular-nums;margin-right:6px}
.intent-wrap{display:block;width:100%}
.intent-item{background:#0a0b09;border:1px solid rgba(200,255,61,.22);border-radius:11px;padding:9px 10px;margin-bottom:7px}
.intent-item:last-child{margin-bottom:0}
.ihead{display:flex;align-items:center;flex-wrap:wrap;gap:6px;font-size:11px}
.ihead time{color:var(--dim);font-variant-numeric:tabular-nums}
.ihead b{color:var(--ink);font-weight:650}
.isrc{font-size:9px;color:var(--dim);border:1px solid var(--line);border-radius:999px;padding:1px 6px}
.ichips{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}
.ichip{font-size:10px;border-radius:6px;padding:2px 6px;line-height:1.45}
.ichip.t{background:rgba(200,255,61,.1);border:1px solid rgba(200,255,61,.3);color:var(--lime)}
.ichip.r{background:#111311;border:1px solid var(--line2);color:var(--ink)}
.inote{font-size:11px;color:var(--muted);line-height:1.55;margin-top:5px;word-break:break-word}
.inote em{font-style:normal;color:var(--dim);margin-right:6px;font-size:10px}

footer.privacy{font-size:10.5px;color:var(--dim);line-height:1.8;border-top:1px solid var(--line);padding-top:14px;margin-top:22px}
footer.privacy b{color:var(--muted);font-weight:600}
#toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);background:var(--lime);color:var(--lime-ink);font-size:12px;font-weight:700;padding:9px 14px;border-radius:999px;opacity:0;pointer-events:none;transition:opacity .2s;z-index:9;box-shadow:0 10px 30px rgba(0,0,0,.4)}
#toast.on{opacity:1}
@media(max-width:520px){
  .stats{grid-template-columns:1fr 1fr}
  .row2{grid-template-columns:1fr}
  .scope{grid-template-columns:1fr}
  .wrow .wk{flex-basis:56px}
  .inv-foot{flex-direction:column;align-items:flex-start}
}
</style>
</head>
<body>
<div class="login" id="login">
  <div class="brand"><span class="logo">F</span><div><strong>FRIDAY PRIVATE</strong><small>SHIMING · FOUNDER ONLY</small></div></div>
  <h1>创始人专属<br>邀请管理</h1>
  <p class="sub">生成独立邀请链接，查看链接访问与页面浏览记录。</p>
  <form id="loginForm" autocomplete="off">
    <label for="pass">管理口令</label>
    <input id="pass" type="password" placeholder="输入管理口令" autocomplete="current-password">
    <button type="submit" id="loginBtn">进入</button>
  </form>
  <div class="err" id="loginErr" role="alert"></div>
  <p class="fine">此页面与接口部署在 Cloudflare Worker 上，访问记录存于私有 D1 数据库。口令只用于换取服务端签名的 HttpOnly 会话，不在浏览器或仓库中保存明文。</p>
</div>

<div id="app" hidden>
<div class="wrap">
  <header class="top">
    <div class="brand"><span class="logo">F</span><div><strong>FRIDAY PRIVATE</strong><small>创始人专属 · 邀请管理</small></div></div>
    <div class="top-acts"><button class="icon-btn" id="refreshBtn" type="button">刷新</button><button class="icon-btn" id="logoutBtn" type="button">退出</button></div>
  </header>

  <div class="notice"><b>记录口径</b> · 这里记录的是「持有链接的访问者」行为，不代表已验证本人身份；链接被转发时，多人会共用同一条记录。访问次数按浏览器会话计，刷新不重复计数。</div>

  <section class="card">
    <h2>生成独立邀请链接</h2>
    <p class="hint">每条链接一个随机凭证，不含姓名；可单独设置有效期、权限与撤销。</p>
    <form id="createForm" autocomplete="off">
      <div class="field">
        <label for="cLabel">邀请对象 / 备注（仅你可见）</label>
        <input class="inp" id="cLabel" maxlength="60" placeholder="例如：王总 · 本地渠道资源">
      </div>
      <div class="field">
        <label>类型</label>
        <div class="chips" id="cKinds">
          <button type="button" class="chip on" data-kind="investor">投资人</button>
          <button type="button" class="chip" data-kind="agent">代理商</button>
          <button type="button" class="chip" data-kind="channel">渠道合伙人</button>
          <button type="button" class="chip" data-kind="partner">商业伙伴</button>
          <button type="button" class="chip" data-kind="other">其他</button>
        </div>
      </div>
      <div class="field">
        <label>授权范围</label>
        <div class="scope" id="cScope">
          <button type="button" class="on" data-scope="0"><b>L1 基础空间</b><small>可浏览产品、合作方式与一般资料</small></button>
          <button type="button" data-scope="1"><b>L1 + L2 深度资料</b><small>进入后自动解锁估值与尽调资料</small></button>
        </div>
      </div>
      <div class="row2">
        <div class="field">
          <label for="cDays">有效期</label>
          <select class="inp" id="cDays">
            <option value="1">1 天</option>
            <option value="3">3 天</option>
            <option value="7" selected>7 天</option>
            <option value="14">14 天</option>
            <option value="30">30 天</option>
          </select>
        </div>
        <div class="field">
          <label for="cNote">补充备注（可选）</label>
          <input class="inp" id="cNote" maxlength="200" placeholder="合作方向、引荐人等">
        </div>
      </div>
      <div class="create-acts">
        <button class="btn" id="createBtn" type="submit">生成邀请链接</button>
        <span class="mini">生成后立即复制发给对方；链接只包含随机凭证。</span>
      </div>
    </form>
  </section>

  <div id="created"></div>

  <div class="list-head"><h2>邀请记录</h2><span id="count"></span></div>
  <div id="list"></div>

  <footer class="privacy">
    <b>隐私与数据范围</b> · 仅记录：打开链接时间、进入页面与浏览路径、可见停留时长（约值）、是否打开测算 / 解锁 L2 / 复制联系方式、访客主动提交的合作意向与资源（自述，可跳过）、设备类型粗分类（手机 / 桌面）。不采集：姓名、邮箱、手机号、IP 地址、User-Agent、精确设备信息或跨站 Cookie，不使用设备指纹。记录仅用于合作沟通与判断对方关注点。<br>
    <b>安全边界</b> · 邀请链接是「持有即访问」的凭证，不能证明屏幕前是谁；请勿转发给无关的人，发现异常可立即撤销。撤销后新打开与已在线会话都会失效；已提前保存的 L1 访问码需通过轮换 L1 才能彻底作废。
  </footer>
</div>
<div id="toast" role="status"></div>
</div>

<script>
(function(){
  var $=function(s){return document.querySelector(s);};
  var $$=function(s){return Array.prototype.slice.call(document.querySelectorAll(s));};
  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  var KIND={investor:'投资人',agent:'代理商',channel:'渠道合伙人',partner:'商业伙伴',other:'其他'};
  var PROD={hunt:'猎虫 HUNT BUG',xhs:'小红书 AI 运营工作台',aiy:'AI营 Pro'};
  var PAGE={home:'首页',coop:'合作总览',invest:'投资入股',agency:'代理与授权',biz:'商业合作',contact:'联系我',why:'为什么值得投',founder:'创始人',rights:'权益说明',roadmap:'路线图',faq:'常见问题',system:'制度与版本',space:'专属空间',match:'方向匹配','p/agent':'官方代理','p/license':'商业授权','p/channel':'渠道合作','p/industry':'产业资源','p/advisory':'一对一商业服务','p/shareholder':'事业入股','prod/hunt':'产品 · 猎虫','prod/xhs':'产品 · 工作台','prod/aiy':'产品 · AI营 Pro'};
  var COPY={wechat:'微信',email:'邮箱',intent:'意向文本',contact:'联系方式'};
  var EVT={open:'打开邀请链接',enter:'进入 FRIDAY ROOM',page:'浏览页面',calc:'打开测算',copy:'复制联系方式',l2:'解锁 L2 资料',intent:'提交合作意向与资源'};
  var state={invites:[],kind:'investor',scope:0,busy:false,now:Date.now()};

  function toast(msg){var t=$('#toast');t.textContent=msg;t.classList.add('on');clearTimeout(toast._t);toast._t=setTimeout(function(){t.classList.remove('on');},1800);}
  function api(path,opts){
    opts=opts||{};
    var init={method:opts.method||'GET',headers:{'Content-Type':'application/json'},credentials:'same-origin'};
    if(opts.body) init.body=JSON.stringify(opts.body);
    return fetch(path,init).then(function(r){
      return r.json().catch(function(){return {};}).then(function(j){
        if(r.status===401 && path!=='/api/admin/login'){ showLogin(); }
        return {status:r.status,data:j||{}};
      });
    });
  }
  function fmt(ts){
    if(!ts) return '—';
    var d=new Date(ts),p=function(n){return (n<10?'0':'')+n;};
    var y=d.getFullYear()===new Date().getFullYear()?'':d.getFullYear()+'-';
    return y+p(d.getMonth()+1)+'-'+p(d.getDate())+' '+p(d.getHours())+':'+p(d.getMinutes());
  }
  function fmtDur(sec){
    sec=Math.max(0,Math.round(sec||0));
    if(!sec) return '—';
    if(sec<60) return '约 '+sec+' 秒';
    var m=Math.floor(sec/60),s=sec%60;
    return '约 '+m+' 分'+(s?' '+s+' 秒':'');
  }
  function statusOf(inv){
    if(inv.status==='revoked') return ['已撤销','red'];
    if(inv.status==='expired') return ['已过期','dim'];
    if(inv.visits>0) return ['已进入','lime'];
    if(inv.opens>0) return ['已打开 · 未进入页面','amber'];
    return ['未打开','dim'];
  }
  function copyText(txt){
    if(navigator.clipboard && navigator.clipboard.writeText){
      return navigator.clipboard.writeText(txt).then(function(){toast('已复制');}).catch(function(){fallbackCopy(txt);});
    }
    fallbackCopy(txt);
  }
  function fallbackCopy(txt){
    var ta=document.createElement('textarea');ta.value=txt;ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);ta.select();
    try{document.execCommand('copy');toast('已复制');}catch(e){toast('复制失败，请长按选择');}
    document.body.removeChild(ta);
  }

  function showLogin(){
    $('#app').hidden=true;$('#login').style.display='';
    setTimeout(function(){try{$('#pass').focus();}catch(e){}},60);
  }
  function showApp(){
    $('#login').style.display='none';$('#app').hidden=false;
    loadInvites();
  }
  $('#loginForm').addEventListener('submit',function(e){
    e.preventDefault();
    var pass=$('#pass').value;
    if(!pass){$('#loginErr').textContent='请输入管理口令。';return;}
    var btn=$('#loginBtn');btn.disabled=true;$('#loginErr').textContent='';
    api('/api/admin/login',{method:'POST',body:{pass:pass}}).then(function(r){
      btn.disabled=false;
      if(r.data && r.data.ok){$('#pass').value='';showApp();return;}
      if(r.status===429){$('#loginErr').textContent='尝试次数过多，请 10 分钟后再试。';return;}
      $('#loginErr').textContent='口令不正确。';
    }).catch(function(){btn.disabled=false;$('#loginErr').textContent='服务暂不可用，请稍后重试。';});
  });
  $('#logoutBtn').addEventListener('click',function(){
    api('/api/admin/logout',{method:'POST'}).then(function(){showLogin();});
  });
  $('#refreshBtn').addEventListener('click',function(){ loadInvites(true); });

  $$('#cKinds .chip').forEach(function(b){
    b.addEventListener('click',function(){
      $$('#cKinds .chip').forEach(function(x){x.classList.remove('on');});
      b.classList.add('on');state.kind=b.getAttribute('data-kind');
    });
  });
  $$('#cScope button').forEach(function(b){
    b.addEventListener('click',function(){
      $$('#cScope button').forEach(function(x){x.classList.remove('on');});
      b.classList.add('on');state.scope=parseInt(b.getAttribute('data-scope'),10)||0;
    });
  });
  $('#createForm').addEventListener('submit',function(e){
    e.preventDefault();
    if(state.busy) return;
    state.busy=true;var btn=$('#createBtn');btn.disabled=true;btn.textContent='生成中…';
    api('/api/admin/invites',{method:'POST',body:{label:$('#cLabel').value,kind:state.kind,scope_l2:state.scope,days:parseInt($('#cDays').value,10),note:$('#cNote').value}}).then(function(r){
      state.busy=false;btn.disabled=false;btn.textContent='生成邀请链接';
      if(!r.data || !r.data.ok){toast('生成失败，请重试');return;}
      $('#cLabel').value='';$('#cNote').value='';
      showCreated(r.data.invite);
      loadInvites();
    }).catch(function(){state.busy=false;btn.disabled=false;btn.textContent='生成邀请链接';toast('服务暂不可用');});
  });
  function showCreated(inv){
    var host=$('#created');
    host.innerHTML='<div class="created"><div class="lb">已生成 · '+esc(inv.label)+' · '+esc(KIND[inv.kind]||'')+(inv.scope_l2?' · 含 L2':'')+'</div>'
      +'<div class="linkrow"><div class="linkbox" id="newLink">'+esc(inv.link)+'</div><button class="btn sm" type="button" data-copy="'+esc(inv.link)+'">复制链接</button></div>'
      +'<div class="mini">有效期至 '+esc(fmt(inv.expires_at))+'。链接只包含随机凭证，不含姓名；转发后多人共用同一条记录，可在下方随时撤销。</div></div>';
  }
  function loadInvites(manual){
    return api('/api/admin/invites').then(function(r){
      if(!r.data || !r.data.ok) return;
      state.invites=r.data.invites||[];state.now=r.data.now||Date.now();
      render();
      if(manual) toast('已刷新');
    }).catch(function(){ if(manual) toast('刷新失败'); });
  }
  function render(){
    var list=state.invites;
    $('#count').textContent='共 '+list.length+' 条 · 每 30 秒自动刷新';
    if(!list.length){$('#list').innerHTML='<div class="card" style="text-align:center;color:var(--muted);font-size:12px;padding:26px 16px">还没有邀请记录。在上方生成第一条独立邀请链接。</div>';return;}
    var html='';
    list.forEach(function(inv){
      var st=statusOf(inv);
      var off=(st[0]==='已撤销'||st[0]==='已过期')?' off':'';
      var wv=[];
      if(inv.products.length) wv.push(['产品',inv.products.map(function(id){return PROD[id]||id;})]);
      if(inv.directions.length) wv.push(['合作方向',inv.directions.map(function(d){return d.label;})]);
      if(inv.calcs.length) wv.push(['测算',inv.calcs]);
      if(inv.copies.length) wv.push(['动作',inv.copies.map(function(c){return '复制'+(COPY[c]||c);})]);
      if(inv.l2.length) wv.push(['L2',['已解锁 L2 深度资料']]);
      var watched=wv.length?wv.map(function(w){
        return '<div class="wrow"><span class="wk">'+esc(w[0])+'</span><div class="wvals">'+w[1].map(function(v){return '<span class="wval">'+esc(v)+'</span>';}).join('')+'</div></div>';
      }).join(''):'<div class="none">尚未进入页面（'+(inv.opens>0?'链接已打开 '+inv.opens+' 次，但未完成页面进入':'链接尚未被打开')+'）</div>';
      var flags=[
        ['投资页',inv.flags.invest],['代理 / 授权',inv.flags.agency],['收益测算',inv.flags.calc],['L2 资料',inv.flags.l2],['复制联系',inv.flags.copy],['主动意向',inv.intents&&inv.intents.length]
      ].map(function(f){return '<span class="flag'+(f[1]?' on':'')+'"><i>'+(f[1]?'✓':'·')+'</i>'+f[0]+'</span>';}).join('');
      var intentsHtml='';
      if(inv.intents && inv.intents.length){
        intentsHtml='<div class="wrow"><span class="wk">主动意向</span><div class="wvals intent-wrap">'+inv.intents.map(function(it){
          var chips='';
          (it.topics||[]).forEach(function(t){chips+='<span class="ichip t">'+esc(t)+'</span>';});
          (it.resources||[]).forEach(function(t){chips+='<span class="ichip r">'+esc(t)+'</span>';});
          return '<div class="intent-item"><div class="ihead"><time>'+esc(fmt(it.ts))+'</time>'+(it.name?'<b>'+esc(it.name)+'</b>':'<b>未留称呼</b>')+'<span class="isrc">访客自述 · 待核实</span></div>'
            +(chips?'<div class="ichips">'+chips+'</div>':'')
            +(it.topic?'<div class="inote"><em>想了解</em>'+esc(it.topic)+'</div>':'')
            +(it.note?'<div class="inote"><em>补充</em>'+esc(it.note)+'</div>':'')+'</div>';
        }).join('')+'</div></div>';
      }
      var dev=(inv.devices.m||inv.devices.d)?('手机 '+(inv.devices.m||0)+' · 桌面 '+(inv.devices.d||0)):'—';
      html+='<article class="inv'+off+'" data-id="'+esc(inv.id)+'">'
        +'<div class="inv-top"><div style="min-width:0"><div class="inv-label">'+esc(inv.label||'未命名邀请')+'</div>'+(inv.note?'<p class="inv-note">'+esc(inv.note)+'</p>':'')+'</div><span class="badge '+st[1]+'">'+esc(st[0])+'</span></div>'
        +'<div class="badges"><span class="badge">'+esc(KIND[inv.kind]||'其他')+'</span><span class="badge'+(inv.scope_l2?' lime':'')+'">'+(inv.scope_l2?'L1 + L2 深度资料':'L1 基础空间')+'</span><span class="badge">'+esc(fmt(inv.created_at))+' 创建</span><span class="badge'+(inv.status==='active'?'':' dim')+'">有效期至 '+esc(fmt(inv.expires_at))+'</span></div>'
        +'<div class="inv-link"><code>friday-room.html#i='+esc(inv.token_hint)+'</code><button class="btn sm ghost" type="button" data-copy="'+esc(inv.link)+'">复制链接</button></div>'
        +'<div class="stats">'
        +'<div class="stat"><small>访问次数</small><b class="'+(inv.visits?'lime':'')+'">'+(inv.visits||0)+' 次</b></div>'
        +'<div class="stat"><small>首次访问</small><b>'+esc(fmt(inv.first_visit))+'</b></div>'
        +'<div class="stat"><small>最近访问</small><b>'+esc(fmt(inv.last_activity))+'</b></div>'
        +'<div class="stat"><small>停留时长</small><b>'+esc(fmtDur(inv.dwell))+'</b></div>'
        +'</div>'
        +'<div class="watched">'+watched+intentsHtml
        +'<div class="wrow"><span class="wk">设备</span><div class="wvals"><span class="wval">'+esc(dev)+'</span><span class="wval">链接打开 '+(inv.opens||0)+' 次</span></div></div></div>'
        +'<div class="flags">'+flags+'</div>'
        +'<div class="inv-foot"><span class="ident">记录对象：链接访问者（身份未验证）</span><div class="inv-acts">'
        +(inv.status==='active'?'<button class="btn sm danger" type="button" data-revoke="'+esc(inv.id)+'">撤销邀请</button>':'')
        +'</div></div>'
        +'<details class="tl" data-tl="'+esc(inv.id)+'"><summary>查看最近动态</summary><div class="tl-list" data-tlbody="'+esc(inv.id)+'"><div class="tl-item">加载中…</div></div></details>'
        +'</article>';
    });
    $('#list').innerHTML=html;
  }

  $('#created').addEventListener('click',function(e){
    var t=e.target;
    if(!t || !t.closest) return;
    var cp=t.closest('[data-copy]');
    if(cp){ e.preventDefault(); copyText(cp.getAttribute('data-copy')); }
  });
  $('#list').addEventListener('click',function(e){
    var t=e.target;
    if(!t || !t.closest) return;
    var cp=t.closest('[data-copy]');
    if(cp){ e.preventDefault(); copyText(cp.getAttribute('data-copy')); return; }
    var rv=t.closest('[data-revoke]');
    if(rv){
      e.preventDefault();
      if(rv.getAttribute('data-armed')!=='1'){
        rv.setAttribute('data-armed','1');rv.textContent='再点一次确认撤销';
        setTimeout(function(){ if(rv && rv.isConnected){ rv.removeAttribute('data-armed'); rv.textContent='撤销邀请'; } },4000);
        return;
      }
      rv.disabled=true;rv.textContent='撤销中…';
      api('/api/admin/invites/'+rv.getAttribute('data-revoke')+'/revoke',{method:'POST'}).then(function(r){
        if(r.data && r.data.ok){ toast('已撤销，该链接立即失效'); loadInvites(); }
        else { toast('撤销失败，请重试'); rv.disabled=false; rv.textContent='撤销邀请'; }
      }).catch(function(){ toast('服务暂不可用'); rv.disabled=false; rv.textContent='撤销邀请'; });
    }
  });
  // 事件委托对 toggle 不冒泡无效，单独挂捕获监听
  document.addEventListener('toggle',function(e){
    var d=e.target;
    if(!d || d.tagName!=='DETAILS' || !d.open || !d.hasAttribute('data-tl')) return;
    var id=d.getAttribute('data-tl'); if(d.getAttribute('data-loaded')==='1') return;
    d.setAttribute('data-loaded','1');
    var box=d.querySelector('[data-tlbody]');
    api('/api/admin/invites/'+id).then(function(r){
      if(!r.data || !r.data.ok){ box.innerHTML='<div class="tl-item">加载失败</div>'; return; }
      var ev=r.data.events||[];
      if(!ev.length){ box.innerHTML='<div class="tl-item">暂无动态</div>'; return; }
      box.innerHTML=ev.map(function(x){
        var label=EVT[x.kind]||x.kind;
        var extra='';
        if(x.kind==='page'&&x.path) extra=' · '+(PAGE[x.path]||x.path);
        if(x.kind==='calc'&&x.meta) extra=' · '+x.meta;
        if(x.kind==='copy'&&x.meta) extra=' · '+(COPY[x.meta]||x.meta);
        if(x.kind==='l2'&&x.meta) extra=' · '+(x.meta==='auto'?'自动授权':'输入授权码');
        return '<div class="tl-item"><time>'+esc(fmt(x.ts))+'</time><b>'+esc(label)+'</b>'+esc(extra)+'</div>';
      }).join('');
    }).catch(function(){ box.innerHTML='<div class="tl-item">加载失败</div>'; });
  },true);

  setInterval(function(){
    if($('#app').hidden || document.hidden) return;
    api('/api/admin/invites').then(function(r){
      if(!r.data || !r.data.ok) return;
      state.invites=r.data.invites||[];state.now=r.data.now||Date.now();
      // 仅在“查看最近动态”未展开时重绘，避免打断展开状态
      var open=document.querySelector('details.tl[open]');
      if(!open) render();
    }).catch(function(){});
  },30000);

  api('/api/admin/me').then(function(r){
    if(r.data && r.data.ok) showApp(); else showLogin();
  }).catch(function(){showLogin();});
})();
</script>
</body>
</html>
`;
