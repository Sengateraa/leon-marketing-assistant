/* Add Leon to any website you build:
   <script src="https://YOUR-LEON-SERVER/embed.js"
           data-server="https://YOUR-LEON-SERVER" data-key="YOUR_LEON_SITE_KEY" data-title="Ask me"></script> */
(function(){
  var s=document.currentScript,srv=s.dataset.server,key=s.dataset.key,title=s.dataset.title||'Ask Leon';
  var msgs=[];
  var css=document.createElement('style');
  css.textContent='#leon-b{position:fixed;right:20px;bottom:20px;z-index:99999;background:#E9A23B;color:#2A1B05;border:0;border-radius:999px;padding:12px 18px;font:600 15px system-ui;cursor:pointer;box-shadow:0 4px 18px #0004}'+
  '#leon-p{position:fixed;right:20px;bottom:76px;width:min(360px,calc(100vw - 40px));height:min(480px,70vh);z-index:99999;background:#16212D;color:#E6ECF2;border:1px solid #253444;border-radius:14px;display:none;flex-direction:column;font:15px/1.45 system-ui;overflow:hidden}'+
  '#leon-p header{padding:10px 14px;border-bottom:1px solid #253444;font-weight:600;color:#E9A23B}'+
  '#leon-l{flex:1;overflow:auto;padding:12px;display:flex;flex-direction:column;gap:8px}'+
  '#leon-l div{padding:8px 11px;border-radius:12px;max-width:85%;white-space:pre-wrap}'+
  '#leon-l .u{align-self:flex-end;background:#E9A23B;color:#2A1B05}#leon-l .a{background:#0E1620;border:1px solid #253444}'+
  '#leon-p form{display:flex;gap:6px;padding:10px;border-top:1px solid #253444}'+
  '#leon-p input{flex:1;padding:9px;border-radius:9px;border:1px solid #253444;background:#0E1620;color:#E6ECF2;font:inherit}'+
  '#leon-p button{border:0;border-radius:9px;background:#E9A23B;color:#2A1B05;padding:0 12px;font-weight:600;cursor:pointer}';
  document.head.appendChild(css);
  var b=document.createElement('button');b.id='leon-b';b.textContent=title;
  var p=document.createElement('div');p.id='leon-p';
  var hd=document.createElement('header');hd.textContent=title;
  var list=document.createElement('div');list.id='leon-l';
  var form=document.createElement('form'),input=document.createElement('input'),send=document.createElement('button');
  input.placeholder='Type your question';input.setAttribute('aria-label','Message');send.textContent='Send';
  form.append(input,send);p.append(hd,list,form);
  document.body.append(b,p);
  var L=p.querySelector('#leon-l'),f=p.querySelector('form'),i=p.querySelector('input');
  function add(c,t){var d=document.createElement('div');d.className=c;d.textContent=t;L.append(d);L.scrollTop=L.scrollHeight;return d;}
  b.onclick=function(){p.style.display=p.style.display==='flex'?'none':'flex';if(!L.children.length)add('a','Hi, how can I help?');};
  f.onsubmit=function(e){e.preventDefault();var v=i.value.trim();if(!v)return;i.value='';add('u',v);msgs.push({role:'user',content:v});
    var w=add('a','…');
    fetch(srv+'/api/site-chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:key,messages:msgs})})
      .then(function(r){if(!r.ok)throw 0;return r.json();})
      .then(function(j){w.textContent=j.reply;msgs.push({role:'assistant',content:j.reply});})
      .catch(function(){w.textContent='Sorry, I can\'t answer right now.';});};
})();
