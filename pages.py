"""Pages web de l'application, pour la démo sur téléphone (sans compiler Flutter) :
/app/{id} pour le patient, /aidant pour l'aidant.

Direction visuelle : douce et arrondie comme les applis de suivi grand public, mais propre à Shifa AI.
Palette bleu de Sidi Bou Saïd sur blanc jasmin ; une seule police arrondie qui couvre le français et l'arabe
(Baloo Bhaijaan 2, licence OFL, servie depuis /static : la démo marche sans Internet). L'élément fort est l'anneau
« ma journée » : un segment par rappel (prise ou mesure), plein quand c'est fait.
Lisibilité pour les personnes âgées : texte de base 19 px, zones tactiles de 56 px au moins, contrastes forts.
Sécurité : tout texte venant des données passe par textContent, jamais par innerHTML."""

_LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,"
          "U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")
_ARABE = ("U+0600-06FF,U+0750-077F,U+0870-088E,U+0890-0891,U+0897-08E1,U+08E3-08FF,U+200C-200E,U+2010-2011,U+204F,"
          "U+2E41,U+FB50-FDFF,U+FE70-FE74,U+FE76-FEFC")
POLICES = "".join(
    f"@font-face{{font-family:'Baloo Bhaijaan 2';font-style:normal;font-display:swap;font-weight:{w};"
    f"src:url(/static/fonts/baloo-bhaijaan-2-{s}-{w}-normal.woff2) format('woff2');unicode-range:{r}}}"
    for s, r in (("latin", _LATIN), ("arabic", _ARABE)) for w in (500, 700, 800))

STYLE = "<style>" + POLICES + r"""
:root{--jasmin:#F5F8FC;--ciel:#DCEAF8;--bleu:#1F5FA8;--bleu-fonce:#164A85;--encre:#182A44;--brume:#56667D;
--menthe:#2C9A78;--menthe-doux:#DDF3EA;--lavande:#EEEAFB;--violet:#5F4FB8;--sable:#FBF0DC;--ambre:#A8661A;
--ambre-vif:#E3A440;--grenade:#C2334A;--grenade-doux:#FBE7EA;--blanc:#fff}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--jasmin);color:var(--encre);font-family:'Baloo Bhaijaan 2',system-ui,sans-serif;
font-weight:500;font-size:19px;line-height:1.38}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none}
button:focus-visible,input:focus-visible{outline:3px solid var(--bleu);outline-offset:2px}
.app{max-width:480px;margin:0 auto;min-height:100vh;padding-bottom:104px}
.haut{background:linear-gradient(180deg,var(--ciel) 0%,var(--jasmin) 100%);padding:22px 20px 8px;border-radius:0 0 36px 36px}
.salut{font-size:30px;font-weight:800;margin:0;letter-spacing:-.2px}
.date{color:var(--brume);margin:2px 0 14px;font-size:18px}
.semaine{display:grid;grid-template-columns:repeat(7,1fr);gap:4px;margin:0 -6px}
.jour{display:flex;flex-direction:column;align-items:center;gap:2px;padding:4px 0;min-height:76px;border-radius:18px}
.jour .l{font-size:15px;color:var(--brume)}
.jour .n{width:42px;height:42px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:19px}
.jour.auj .n{box-shadow:inset 0 0 0 2px var(--bleu)}
.jour.sel .n{background:var(--bleu);color:var(--blanc)}
.jour .point{width:8px;height:8px;border-radius:50%}
.p-complet{background:var(--menthe)}.p-partiel{background:var(--ambre-vif)}.p-avenir{background:#B9CCE3}
.jour svg.cal{width:14px;height:14px;color:var(--bleu)}
.centre{display:flex;flex-direction:column;align-items:center;padding:10px 20px 0}
.anneau{width:260px;height:260px;display:block}
.anneau .grand{font-size:64px;font-weight:800;fill:var(--encre)}
.anneau .petit{font-size:18px;fill:var(--brume)}
.anneau .bas{font-size:18px;font-weight:700;fill:var(--bleu)}
.legende{display:flex;gap:16px;justify-content:center;font-size:15px;color:var(--brume);margin:2px 0 14px;flex-wrap:wrap}
.legende i{display:inline-block;width:12px;height:12px;border-radius:6px;margin-right:6px;vertical-align:-1px}
.mal{width:calc(100% - 40px);margin:0 20px;min-height:60px;border-radius:30px;background:var(--grenade);color:var(--blanc);
font-weight:700;font-size:21px;display:flex;align-items:center;justify-content:center;gap:10px}
.mal svg{width:24px;height:24px}
.bulle{margin:18px 20px 0;background:var(--blanc);border-radius:24px 24px 24px 6px;padding:14px 18px;
box-shadow:0 1px 0 rgba(24,42,68,.06),0 6px 18px rgba(31,95,168,.08)}
.bulle .tn{font-size:19px;color:var(--bleu-fonce);margin-top:4px}
h2.titre{font-size:23px;font-weight:800;margin:26px 20px 10px}
.vide{margin:0 20px;color:var(--brume)}
.ligne{display:grid;grid-template-columns:62px 1fr;gap:10px;padding:0 20px 0 14px}
.rail{display:flex;flex-direction:column;align-items:center}
.rail .h{font-weight:800;font-size:18px;color:var(--encre);padding-top:14px}
.rail .t{flex:1;width:2px;background:#C9D8EA;margin-top:4px;border-radius:1px}
.ligne:last-child .rail .t{background:transparent}
.carte{border-radius:22px;padding:14px 16px;margin-bottom:12px;display:grid;grid-template-columns:44px 1fr;gap:12px;align-items:start}
.carte .pastille{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;background:var(--blanc)}
.carte .pastille svg{width:24px;height:24px}
.carte .nom{font-weight:700;font-size:20px;line-height:1.25}
.carte .txt{font-size:16px;color:var(--brume);margin-top:2px}
.t-mesure{background:var(--ciel)}.t-mesure .pastille{color:var(--bleu)}
.t-prise{background:var(--lavande)}.t-prise .pastille{color:var(--violet)}
.t-controle,.t-info{background:var(--sable)}.t-controle .pastille,.t-info .pastille{color:var(--ambre)}
.carte.fait{background:var(--menthe-doux)}.carte.fait .pastille{color:var(--menthe)}
.carte.retard{box-shadow:inset 0 0 0 2px var(--ambre-vif)}
.etat{font-size:16px;font-weight:700;color:var(--menthe);margin-top:4px}
.etat.r{color:var(--ambre)}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.b{min-height:56px;padding:8px 20px;border-radius:28px;font-weight:700;font-size:19px}
.b-plein{background:var(--bleu);color:var(--blanc)}
.b-doux{background:var(--blanc);color:var(--bleu-fonce)}
.b-large{width:100%}
.questions{margin:0 20px}
.q{background:var(--blanc);border-radius:22px;padding:14px 16px;margin-bottom:10px}
.choix{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.puce{min-height:48px;padding:6px 18px;border-radius:24px;background:var(--jasmin);box-shadow:inset 0 0 0 2px var(--ciel);font-weight:700}
.puce[aria-pressed=true]{background:var(--bleu);color:var(--blanc);box-shadow:none}
.note{margin:22px 20px 0;font-size:16px;color:var(--brume)}
.onglets{position:fixed;left:0;right:0;bottom:0;background:var(--blanc);box-shadow:0 -6px 24px rgba(24,42,68,.08);
border-radius:28px 28px 0 0;padding:8px 8px max(8px,env(safe-area-inset-bottom))}
.onglets .in{max-width:480px;margin:0 auto;display:grid;grid-template-columns:repeat(4,1fr)}
.onglet{display:flex;flex-direction:column;align-items:center;gap:2px;min-height:64px;justify-content:center;border-radius:20px;
font-size:15px;color:var(--brume)}
.onglet svg{width:26px;height:26px}
.onglet[aria-current=page]{color:var(--bleu);background:var(--ciel)}
.section{margin:0 20px}
.panneau{background:var(--blanc);border-radius:24px;padding:16px 18px;margin-bottom:12px}
.panneau h3{margin:0 0 6px;font-size:20px;font-weight:800}
.heures{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}
.heures span{background:var(--lavande);color:var(--violet);border-radius:14px;padding:2px 12px;font-weight:700}
.grille{width:100%;border-collapse:separate;border-spacing:4px;font-size:16px}
.grille th{font-weight:700;color:var(--brume);font-size:14px;text-align:center}
.grille td{background:var(--ciel);border-radius:12px;text-align:center;padding:8px 2px;font-weight:700;font-size:17px}
.grille td.bas{background:var(--grenade-doux);color:var(--grenade)}
.grille td.manque{background:var(--jasmin);color:#9AAAC0;box-shadow:inset 0 0 0 2px var(--ciel)}
.jourcarnet{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:2px solid var(--jasmin)}
.jourcarnet:last-child{border:0}
.jourcarnet .d{width:58px;font-weight:800}
.valeurs{display:flex;gap:6px;flex-wrap:wrap}
.valeurs span{background:var(--ciel);border-radius:12px;padding:2px 10px;font-weight:700;font-size:16px}
.valeurs span.bas{background:var(--grenade-doux);color:var(--grenade)}
.code{font-size:34px;font-weight:800;letter-spacing:3px;text-align:center;background:var(--ciel);border-radius:18px;padding:12px;margin:10px 0;color:var(--bleu-fonce)}
.champ{font:inherit;font-size:22px;width:100%;min-height:58px;border-radius:18px;border:2px solid var(--ciel);padding:8px 16px;background:var(--jasmin);color:var(--encre)}
.alerte{background:var(--grenade-doux);border-radius:22px;padding:14px 16px;margin-bottom:10px}
.alerte.forte{box-shadow:inset 0 0 0 2px var(--grenade)}
.alerte p,.avis p{margin:0 0 6px}
.avis{background:var(--sable);border-radius:22px;padding:14px 16px;margin-bottom:10px}
.voile{position:fixed;inset:0;background:rgba(24,42,68,.38);display:flex;align-items:flex-end;justify-content:center;z-index:10}
.voile[hidden]{display:none}
.feuille{width:100%;max-width:480px;background:var(--blanc);border-radius:32px 32px 0 0;padding:12px 22px 28px;
animation:monte .22s ease-out}
.feuille .poignee{width:48px;height:5px;border-radius:3px;background:#C9D8EA;margin:0 auto 14px}
.feuille .valeur{font-size:64px;font-weight:800;text-align:center;line-height:1.1;color:var(--encre)}
.feuille .unite{text-align:center;color:var(--brume);margin-bottom:14px}
.feuille .b-doux{background:var(--ciel)}
.feuille h3{margin:0 0 8px;font-size:22px;font-weight:800;text-align:center}
@keyframes monte{from{transform:translateY(40px);opacity:.4}to{transform:none;opacity:1}}
@media (prefers-reduced-motion:reduce){.feuille{animation:none}}
body.grand{font-size:21px}.grand .b{min-height:64px;font-size:21px}.grand .anneau{width:290px;height:290px}
.grand .duo{grid-template-columns:1fr}.grand .b-carte{flex-direction:row;gap:12px;min-height:72px;font-size:22px}
body.standard{font-size:18px}.standard .anneau{width:236px;height:236px}
.duo{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:12px 20px 0}
.b-carte{background:var(--blanc);border-radius:22px;min-height:76px;display:flex;flex-direction:column;align-items:center;justify-content:center;
gap:2px;font-weight:700;color:var(--bleu-fonce);box-shadow:0 1px 0 rgba(24,42,68,.06),0 6px 18px rgba(31,95,168,.08)}
.b-carte svg{width:28px;height:28px;color:var(--bleu)}
.b-papier{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;min-height:60px;border-radius:30px;
background:var(--blanc);color:var(--bleu-fonce);font-weight:700;box-shadow:inset 0 0 0 2px var(--ciel);margin-bottom:12px}
.b-papier svg{width:24px;height:24px;color:var(--bleu)}
.micro{width:112px;height:112px;border-radius:50%;background:var(--bleu);color:var(--blanc);display:grid;place-items:center;margin:8px auto 12px}
.micro svg{width:48px;height:48px}.micro.rec{background:var(--grenade);box-shadow:0 0 0 10px var(--grenade-doux)}
.entendu{background:var(--ciel);border-radius:20px;padding:12px 14px;font-size:20px;margin:6px 0}
.fiche{background:var(--menthe-doux);border-radius:20px;padding:12px 14px;margin:6px 0}
.prop{display:grid;grid-template-columns:32px 1fr;gap:10px;width:100%;text-align:left;padding:10px 12px;border-radius:18px;
background:var(--jasmin);margin-bottom:8px;align-items:center}
.prop .coche{width:28px;height:28px;border-radius:50%;box-shadow:inset 0 0 0 2px var(--bleu);display:grid;place-items:center;color:var(--blanc)}
.prop .coche svg{width:18px;height:18px;visibility:hidden}
.prop[aria-pressed=true] .coche{background:var(--bleu)}.prop[aria-pressed=true] .coche svg{visibility:visible}
.prop[disabled]{opacity:.55;cursor:default}
.prop .sous{font-size:15px;color:var(--brume)}.prop .sous.att{color:var(--ambre)}
.apercu{display:block;width:100%;max-height:26vh;object-fit:contain;border-radius:16px;background:var(--jasmin);margin:4px 0 8px}
.liste{max-height:40vh;overflow:auto;margin:6px 0 10px}
textarea.champ{min-height:96px;resize:vertical}
[dir=rtl]{font-family:'Baloo Bhaijaan 2',system-ui,sans-serif}
</style>"""

COMMUN_JS = r"""
const NS='http://www.w3.org/2000/svg';
function el(tag, cls, texte){const e=document.createElement(tag); if(cls) e.className=cls; if(texte!==undefined&&texte!==null) e.textContent=texte; return e;}
function sv(tag, a){const e=document.createElementNS(NS, tag); for(const k in (a||{})) e.setAttribute(k, a[k]); return e;}
function bouton(texte, cls, f){const b=el('button', cls, texte); b.type='button'; b.onclick=f; return b;}
async function appel(url, opts){const r=await fetch(url, opts); let j=null; try{j=await r.json();}catch(e){} return [r.ok, j, r.status];}
function corpsJson(methode, objet){return {method:methode, headers:{'Content-Type':'application/json'}, body:JSON.stringify(objet)};}
function dateFr(iso, opts){const t=new Date(iso+'T12:00:00').toLocaleDateString('fr-FR', opts); return t.charAt(0).toUpperCase()+t.slice(1);}
function virgule(x){return (Math.round(x*100)/100).toFixed(2).replace('.', ',');}
function icone(nom){
  const s=sv('svg',{viewBox:'0 0 24 24','aria-hidden':'true',fill:'none',stroke:'currentColor','stroke-width':'2','stroke-linecap':'round','stroke-linejoin':'round'});
  const d={
    mesure:[['path',{d:'M12 2.8C8.7 7.2 6.2 10.5 6.2 14a5.8 5.8 0 0 0 11.6 0c0-3.5-2.5-6.8-5.8-11.2z',fill:'currentColor',stroke:'none'}]],
    prise:[['g',{transform:'rotate(-45 12 12)'},[['rect',{x:'3.5',y:'8.3',width:'17',height:'7.4',rx:'3.7'}],['path',{d:'M7.2 8.3h4.8v7.4H7.2a3.7 3.7 0 0 1 0-7.4z',fill:'currentColor',stroke:'none'}]]]],
    controle:[['rect',{x:'3.5',y:'5',width:'17',height:'15.5',rx:'3.5'}],['path',{d:'M3.5 10h17M8 3v4M16 3v4'}]],
    info:[['path',{d:'M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2H4.5z'}],['path',{d:'M10 20.5a2 2 0 0 0 4 0'}]],
    fait:[['path',{d:'M5 12.5l4.3 4.3L19 7.3','stroke-width':'2.6'}]],
    coeur:[['path',{d:'M12 20s-7.5-4.4-7.5-10A4.3 4.3 0 0 1 12 7.5 4.3 4.3 0 0 1 19.5 10c0 5.6-7.5 10-7.5 10z',fill:'currentColor',stroke:'none'}]],
    jour:[['circle',{cx:'12',cy:'12',r:'4.2'}],['path',{d:'M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7'}]],
    carnet:[['rect',{x:'5',y:'3.5',width:'14',height:'17',rx:'2.5'}],['path',{d:'M9 8h6M9 12h6M9 16h3'}]],
    plan:[['rect',{x:'4',y:'5',width:'16',height:'15',rx:'3'}],['path',{d:'M8 3.5v3M16 3.5v3M8 12h3M8 16h6'}]],
    proches:[['circle',{cx:'9',cy:'8.5',r:'3.2'}],['circle',{cx:'17',cy:'10',r:'2.4'}],['path',{d:'M3.5 19.5a5.5 5.5 0 0 1 11 0M14.5 19.5a3.8 3.8 0 0 1 6.5-2.7'}]],
    micro:[['rect',{x:'9',y:'3',width:'6',height:'11',rx:'3'}],['path',{d:'M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7'}]],
    bulle:[['path',{d:'M4.5 6.5a3 3 0 0 1 3-3h9a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H11l-4.5 4v-4h0a2 2 0 0 1-2-2z'}],['path',{d:'M10 8.6a2 2 0 1 1 2.6 1.9c-.5.2-.6.5-.6 1M12 13.6v.1','stroke-width':'2.2'}]],
    appareil:[['path',{d:'M4 8.5a2 2 0 0 1 2-2h2l1.5-2h5l1.5 2h2a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z'}],['circle',{cx:'12',cy:'13',r:'3.5'}]],
    telecharger:[['path',{d:'M12 4v11M7 10.5l5 5 5-5M5 19.5h14'}]],
    cal:[['rect',{x:'3.5',y:'5',width:'17',height:'15.5',rx:'3.5','stroke-width':'2.4'}],['path',{d:'M3.5 10h17','stroke-width':'2.4'}]],
  }[nom]||[];
  const ajoute=(parent, liste)=>{for(const [t,a,enf] of liste){const e=sv(t,a); if(enf) ajoute(e, enf); parent.append(e);}};
  ajoute(s, d);
  if(nom==='cal') s.setAttribute('class','cal');
  return s;
}
// L'anneau « ma journée » : un segment par prise ou mesure prévue.
function anneau(items, grand, petit, bas){
  const c=140, r=110, w=24, s=sv('svg',{viewBox:'0 0 280 280',class:'anneau',role:'img'});
  s.setAttribute('aria-label', grand+' '+petit+'. '+(bas||''));
  const n=items.length, ecart=(n>1? Math.min(16, 360/n*0.45):0);
  const pt=(deg)=>{const a=(deg-90)*Math.PI/180; return [c+r*Math.cos(a), c+r*Math.sin(a)];};
  if(!n) s.append(sv('circle',{cx:c,cy:c,r:r,fill:'none',stroke:'var(--ciel)','stroke-width':w}));
  items.forEach((it,i)=>{
    const coul = it.fait ? 'var(--bleu)' : (it.en_retard ? 'var(--ambre-vif)' : 'var(--ciel)');
    if(n===1){ s.append(sv('circle',{cx:c,cy:c,r:r,fill:'none',stroke:coul,'stroke-width':w})); return; }
    const a0=i*360/n+ecart/2, a1=(i+1)*360/n-ecart/2, [x0,y0]=pt(a0), [x1,y1]=pt(a1);
    s.append(sv('path',{d:`M${x0.toFixed(1)} ${y0.toFixed(1)}A${r} ${r} 0 ${a1-a0>180?1:0} 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`,
                        fill:'none',stroke:coul,'stroke-width':w,'stroke-linecap':'round'}));
  });
  const t=(cls, y, txt)=>{const e=sv('text',{x:c,y:y,'text-anchor':'middle',class:cls}); e.textContent=txt; s.append(e);};
  t('grand', 150, grand); t('petit', 180, petit); if(bas) t('bas', 208, bas);
  return s;
}
// --- Application installable et notifications ---
let invitationInstall=null;
window.addEventListener('beforeinstallprompt', e=>{ e.preventDefault(); invitationInstall=e; });
if('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(()=>{});
function b64(cle){ const p='='.repeat((4-cle.length%4)%4), s=atob((cle+p).replace(/-/g,'+').replace(/_/g,'/')); return Uint8Array.from([...s].map(c=>c.charCodeAt(0))); }
async function etatNotifications(){
  if(!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return 'impossible';
  if(Notification.permission==='denied') return 'refuse';
  const reg=await navigator.serviceWorker.ready; const ab=await reg.pushManager.getSubscription();
  return ab && Notification.permission==='granted' ? 'actif' : 'a_activer';
}
async function activerNotifications(url, extra){
  const perm=await Notification.requestPermission(); if(perm!=='granted') return false;
  const [, c]=await appel('/push/cle'); const reg=await navigator.serviceWorker.ready;
  const ab=await reg.pushManager.subscribe({userVisibleOnly:true, applicationServerKey:b64(c.cle)});
  const [ok]=await appel(url, corpsJson('POST', {...extra, abonnement:ab.toJSON()})); return ok;
}
function carteInstallation(texteNotif, url, extra){
  const z=el('div'); z.style.margin='14px 20px 0';
  etatNotifications().then(etat=>{
    if(etat==='a_activer'){ const a=el('div','avis'); a.append(el('p','',texteNotif));
      const b=bouton('Activer les notifications','b b-plein',async()=>{ b.disabled=true; const ok=await activerNotifications(url, extra);
        a.replaceChildren(el('p','', ok?'Notifications activées sur ce téléphone.':"Les notifications n'ont pas pu être activées.")); });
      a.append(b); z.append(a); }
    if(etat==='refuse'){ const a=el('div','avis'); a.append(el('p','',"Les notifications sont bloquées pour Shifa AI. Pour les recevoir, autorisez-les dans les réglages du site, dans Chrome.")); z.append(a); }
    if(invitationInstall){ const a=el('div','avis'); a.append(el('p','','Installez Shifa AI sur ce téléphone : il s\'ouvrira comme une application, avec son icône.'));
      a.append(bouton('Installer','b b-plein',async()=>{ invitationInstall.prompt(); await invitationInstall.userChoice; invitationInstall=null; a.remove(); })); z.append(a); }
  });
  return z;
}
function actionnables(rappels){return rappels.filter(r=>r.type==='prise'||r.type==='mesure');}
function carteRappel(r, actions){
  const ligne=el('div','ligne'), rail=el('div','rail');
  rail.append(el('span','h',r.heure), el('span','t'));
  const c=el('div','carte t-'+r.type+(r.fait?' fait':'')+(r.en_retard&&!r.fait?' retard':''));
  const p=el('span','pastille'); p.append(icone(r.fait?'fait':r.type)); c.append(p);
  const corps=el('div'); corps.append(el('div','nom',r.titre));
  if(r.fait) corps.append(el('div','etat', r.type==='prise'?'Pris':'Fait'));
  else { corps.append(el('div','txt',r.texte)); if(r.en_retard) corps.append(el('div','etat r','Pas encore confirmé')); }
  if(actions && actions.childElementCount) corps.append(actions);
  c.append(corps); ligne.append(rail, c); return ligne;
}
"""

PAGE_PATIENT = r"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#DCEAF8">
<title>Shifa AI</title><link rel="manifest" href="/manifest/__PID__"><link rel="icon" href="/static/icone-192.png">
<link rel="apple-touch-icon" href="/static/icone-192.png">""" + STYLE + r"""
<div class="app">
  <main id="vue"></main>
</div>
<nav class="onglets" aria-label="Sections"><div class="in" id="onglets"></div></nav>
<div class="voile" id="voile" hidden><div class="feuille" role="dialog" aria-modal="true" id="feuille"></div></div>
<input type="file" id="photo" accept="image/*" capture="environment" hidden>
<input type="file" id="papier" accept="image/*" capture="environment" hidden>
<script>""" + COMMUN_JS + r"""
const PID = __PID__;
const ONGLETS=[['jour','Aujourd\'hui','jour'],['carnet','Carnet','carnet'],['plan','Mon plan','plan'],['proches','Proches','proches']];
let vueActive='jour', jourSel=null, aujourdhui=null, attente=null;

function dessinerOnglets(){
  const z=document.getElementById('onglets'); z.replaceChildren();
  for(const [code,lib,ic] of ONGLETS){
    const b=bouton('', 'onglet', ()=>{vueActive=code; dessinerOnglets(); afficher();});
    b.append(icone(ic), el('span','',lib)); if(code===vueActive) b.setAttribute('aria-current','page'); z.append(b);
  }
}
function afficher(){ ({jour:vueJour, carnet:vueCarnet, plan:vuePlan, proches:vueProches})[vueActive](); window.scrollTo(0,0); }
function ajouterJours(iso, n){const d=new Date(iso+'T12:00:00'); d.setDate(d.getDate()+n); return d.toISOString().slice(0,10);}

async function vueJour(){
  const v=document.getElementById('vue');
  const [ok, d] = await appel('/aujourdhui/'+PID+(jourSel?('?jour='+jourSel):''));
  if(!ok){ v.replaceChildren(el('p','vide','Ce patient est introuvable.')); return; }
  aujourdhui=d.aujourdhui; jourSel=d.jour;
  const estAuj = d.jour===d.aujourdhui;
  const haut=el('header','haut');
  const prenom=(d.prenom||'').replace(/\s*\((fictif|fictive)\)\s*/,'');
  const ligneHaut=el('div'); ligneHaut.style.cssText='display:flex;justify-content:space-between;align-items:flex-start;gap:10px';
  ligneHaut.append(el('h1','salut','Bonjour'+(prenom?', '+prenom:'')));
  if(!(window.matchMedia('(display-mode: standalone)').matches || navigator.standalone)){
    const bi=bouton('', 'b b-doux', installer); bi.style.cssText='min-height:44px;padding:4px 14px;font-size:16px;display:flex;gap:6px;align-items:center;flex:none';
    const ic=icone('telecharger'); ic.style.cssText='width:20px;height:20px'; bi.append(ic, el('span','','Installer')); ligneHaut.append(bi);
  }
  haut.append(ligneHaut, el('p','date', dateFr(d.jour,{weekday:'long',day:'numeric',month:'long'})));
  const sem=el('div','semaine'); haut.append(sem);
  const centre=el('section','centre');
  const items=actionnables(d.rappels), faits=items.filter(r=>r.fait).length;
  const maintenant=new Date().toTimeString().slice(0,5);
  const prochain=items.find(r=>!r.fait && r.heure>=maintenant), restants=items.filter(r=>!r.fait).length;
  let bas = !items.length ? '' : (faits===items.length ? 'Tout est fait' : (estAuj && prochain ? 'Prochain : '+prochain.heure : (restants+' à confirmer')));
  if(d.controle===d.jour) bas='Jour du contrôle';
  centre.append(anneau(items, items.length? String(faits):'0', items.length? 'sur '+items.length+(estAuj?' aujourd\'hui':' ce jour-là') : 'rien de prévu', bas));
  const leg=el('div','legende');
  for(const [c,t] of [['var(--bleu)','fait'],['var(--ambre-vif)','en retard'],['var(--ciel)','à venir']]){const s=el('span'); const i=el('i'); i.style.background=c; s.append(i, t); leg.append(s);}
  centre.append(leg);
  const mal=bouton('', 'mal', ()=>mesurer('autre', null, ['tremblements_sueurs']));
  mal.append(icone('coeur'), el('span','','Je ne me sens pas bien'));
  const perso=d.personnalisation||{affichage:'standard', conseils:[]};
  document.body.className=perso.affichage;
  const duo=el('div','duo');
  const bp=bouton('', 'b-carte', parler); bp.append(icone('micro'), el('span','', perso.parler_en_premier?'Parler à Shifa AI':'Parler'));
  const bq=bouton('', 'b-carte', demander); bq.append(icone('bulle'), el('span','','Poser une question'));
  duo.append(bp, bq);
  const zone=[haut, centre, mal, duo];
  if(d.encouragement){
    const b=el('div','bulle'); b.append(el('div','',d.encouragement.fr));
    const tn=el('div','tn',d.encouragement.tn); tn.dir='rtl'; tn.lang='ar'; b.append(tn); zone.push(b);
  }
  zone.push(carteInstallation('Recevez vos rappels à l\'heure, même quand l\'application est fermée.', '/push/abonner/'+PID, {}));
  for(const c of perso.conseils){
    const a=el('div','avis'); a.style.margin='14px 20px 0'; a.append(el('p','',c.texte));
    if(c.code==='ajouter_proche') a.append(bouton('Ajouter un proche','b b-plein',()=>{vueActive='proches'; dessinerOnglets(); afficher();}));
    zone.push(a);
  }
  if(d.questions_avant_controle && !Object.keys(d.reponses_deja||{}).length) zone.push(...await blocQuestions());
  zone.push(el('h2','titre', estAuj?'Ma journée':'Ce jour-là'));
  if(!d.rappels.length) zone.push(el('p','vide','Aucun rappel ce jour-là. Votre plan se remplit dans l\'onglet « Mon plan ».'));
  for(const r of d.rappels){
    const a=el('div','actions');
    if(r.type==='prise' && !r.fait && d.jour<=d.aujourdhui){
      a.append(bouton('C\'est pris','b b-plein',()=>prise(r.cle,'pris')), bouton('Pas encore','b b-doux',()=>prise(r.cle,'pas_encore')));
    } else if(r.type==='mesure' && !r.fait && estAuj){
      const [m, rep] = {a_jeun:['a_jeun',null], avant_dejeuner:['avant_repas','dejeuner'], apres_dejeuner:['apres_repas','dejeuner'],
                        avant_diner:['avant_repas','diner'], apres_diner:['apres_repas','diner']}[r.colonne];
      a.append(bouton('Photographier mon lecteur','b b-plein',()=>mesurer(m, rep, [])));
    }
    zone.push(carteRappel(r, a));
  }
  zone.push(el('p','note',d.ramadan), el('p','note',d.avertissement));
  v.replaceChildren(...zone);
  semaine(sem, d);
}
async function semaine(sem, d){
  const lundi=ajouterJours(d.jour, -((new Date(d.jour+'T12:00:00').getDay()+6)%7));
  const jours=[...Array(7)].map((_,k)=>ajouterJours(lundi,k));
  const infos=await Promise.all(jours.map(j=>appel('/aujourdhui/'+PID+'?jour='+j).then(([ok,x])=>ok?x:null)));
  jours.forEach((j,k)=>{
    const b=bouton('', 'jour'+(j===d.aujourdhui?' auj':'')+(j===d.jour?' sel':''), ()=>{jourSel=j; vueJour();});
    b.setAttribute('aria-label', dateFr(j,{weekday:'long',day:'numeric',month:'long'}));
    b.append(el('span','l','LMMJVSD'[k]), el('span','n', String(Number(j.slice(8)))));
    const x=infos[k], it=x?actionnables(x.rappels):[];
    if(x && x.controle===j) b.append(icone('cal'));
    else if(!it.length) b.append(el('span','point'));
    else if(j>d.aujourdhui) b.append(el('span','point p-avenir'));
    else { const f=it.filter(r=>r.fait).length; b.append(el('span','point '+(f===it.length?'p-complet':'p-partiel'))); }
    sem.append(b);
  });
}
async function blocQuestions(){
  const [, q] = await appel('/pre-controle/questions');
  const h=el('h2','titre','Avant votre contrôle'), z=el('div','questions'), rep={};
  for(const x of q.questions){
    const c=el('div','q'); c.append(el('div','',x.texte)); const ch=el('div','choix');
    for(const [val,t] of [['oui','Oui'],['non','Non'],['ne_sait_pas','Je ne sais pas']]){
      const b=bouton(t,'puce',()=>{rep[x.code]=val; for(const bb of ch.children) bb.setAttribute('aria-pressed','false'); b.setAttribute('aria-pressed','true');});
      b.setAttribute('aria-pressed','false'); ch.append(b);
    }
    c.append(ch); z.append(c);
  }
  z.append(el('p','note',q.texte));
  z.append(bouton('Envoyer mes réponses','b b-plein b-large',async()=>{
    await appel('/pre-controle/'+PID, corpsJson('PUT',{reponses:rep}));
    z.replaceChildren(el('div','bulle','Merci, vos réponses seront montrées à votre médecin.'));
  }));
  return [h, z];
}
async function installer(){
  if(invitationInstall){ invitationInstall.prompt(); await invitationInstall.userChoice; invitationInstall=null; return; }
  const ios=/iphone|ipad|ipod/i.test(navigator.userAgent);
  feuille(el('h3','','Installer Shifa AI'), el('p','', ios ? "Dans Safari, touchez le bouton Partager, puis « Sur l'écran d'accueil »."
      : "Dans Chrome, ouvrez le menu ⋮ en haut à droite, puis « Installer l'application » ou « Ajouter à l'écran d'accueil »."),
      el('p','txt','Shifa AI s\'ouvrira ensuite comme une application, avec son icône.'), bouton('Compris','b b-plein b-large',fermer));
}
async function prise(cle, statut){ await appel('/prises/'+PID, corpsJson('POST',{cle,statut,par:'patient'})); vueJour(); }

// --- Photo du lecteur : feuille qui monte du bas ---
function feuille(...enfants){
  const f=document.getElementById('feuille'); f.replaceChildren(el('div','poignee'), ...enfants);
  document.getElementById('voile').hidden=false;
}
function fermer(){ document.getElementById('voile').hidden=true; attente=null; }
document.getElementById('voile').onclick=(e)=>{ if(e.target.id==='voile') fermer(); };
function mesurer(moment, repas, contexte){ attente={moment,repas,contexte}; document.getElementById('photo').click(); }
document.getElementById('photo').onchange = async (ev)=>{
  const f=ev.target.files[0]; if(!f||!attente) return;
  feuille(el('h3','','Je lis votre lecteur…'));
  const fd=new FormData(); fd.append('photo', f);
  const [ok, l] = await appel('/lire-photo',{method:'POST',body:fd}); ev.target.value='';
  const alertes=(l&&l.alertes||[]).map(a=>{const x=el('div','alerte forte'); x.append(el('p','',a)); return x;});
  if(ok && (l.hors_plage==='LO'||l.hors_plage==='HI')){
    feuille(el('h3','','Le lecteur affiche '+l.hors_plage), ...alertes,
            bouton('Enregistrer « '+l.hors_plage+' »','b b-plein b-large',()=>envoyer({borne:l.hors_plage, unite:l.unite||'g/L'})));
    return;
  }
  if(!ok || !l.lisible || l.valeur===null){ return saisie(l&&l.unite, "Je n'arrive pas à lire l'écran. Tapez la valeur affichée :"); }
  const a=el('div','actions');
  a.append(bouton("C'est juste",'b b-plein',()=>envoyer({valeur:l.valeur, unite:l.unite, corrigee:false})),
           bouton('Modifier','b b-doux',()=>saisie(l.unite, 'Tapez la valeur affichée par le lecteur :')));
  a.style.justifyContent='center';
  feuille(el('h3','','Le lecteur affiche'), el('div','valeur',String(l.valeur).replace('.',',')), el('div','unite',l.unite||''), ...alertes, a);
};
function saisie(unite, message){
  const i=el('input','champ'); i.type='number'; i.step='0.01'; i.inputMode='decimal'; i.setAttribute('aria-label','Valeur');
  feuille(el('h3','',message), i, el('div','unite',unite||'g/L'),
          bouton('Enregistrer','b b-plein b-large',()=>envoyer({valeur:parseFloat(i.value), unite:unite||'g/L', corrigee:true})));
  i.focus();
}
async function envoyer(extra){
  const corps={patient_id:PID, moment:attente.moment, repas:attente.repas, contexte:attente.contexte, ...extra};
  const [ok, r] = await appel('/mesures', corpsJson('POST', corps));
  if(!ok || r.ok===false){ feuille(el('h3','',(r&&r.message)||'La valeur n\'a pas été enregistrée. Vérifiez-la et recommencez.'), bouton('Fermer','b b-doux b-large',fermer)); return; }
  if(r.alertes && r.alertes.length){
    feuille(el('h3','','Mesure enregistrée'), ...r.alertes.map(t=>{const x=el('div','alerte forte'); x.append(el('p','',t)); return x;}),
            bouton("J'ai compris",'b b-plein b-large',()=>{fermer(); vueJour();}));
  } else { fermer(); vueJour(); }
}

// --- Carnet ---
const NOMS={a_jeun:'À jeun', avant_repas:'Avant repas', apres_repas:'Après repas', coucher:'Coucher', nuit:'Nuit', autre:'Autre'};
async function vueCarnet(){
  const v=document.getElementById('vue');
  const [, c] = await appel('/controle/'+PID); const [, k] = await appel('/carnet/'+PID+'?jours=14');
  const zone=[el('header','haut')]; zone[0].append(el('h1','salut','Mon carnet'), el('p','date','Vos mesures, telles que votre médecin les verra.'));
  const sp=el('div','section'); const bf=bouton('', 'b-papier', ()=>photographierPapier('feuille'));
  bf.append(icone('appareil'), el('span','','Photographier la feuille du médecin')); sp.append(bf); zone.push(sp);
  if(c && c.tableau){
    const t=c.tableau, p=el('div','panneau');
    p.append(el('h3','','Pour le contrôle du '+dateFr(c.controle,{day:'numeric',month:'long'})), el('div','txt',t.remplies+' mesures sur '+t.attendues));
    const g=el('table','grille'), tr=el('tr'); tr.append(el('th',''));
    const court={a_jeun:'À jeun',avant_dejeuner:'Av. déj.',apres_dejeuner:'Ap. déj.',avant_diner:'Av. dîner',apres_diner:'Ap. dîner'};
    for(const [col] of t.colonnes) tr.append(el('th','',court[col])); g.append(tr);
    for(const j of t.jours){
      const r=el('tr'); r.append(el('th','',dateFr(j.date,{day:'numeric',month:'numeric'})));
      for(const [col] of t.colonnes){ const x=j.cases[col]; r.append(x? el('td', x.bas?'bas':'', virgule(x.g_l)) : el('td','manque','·')); }
      g.append(r);
    }
    p.append(g); zone.push(el('div','section'), ); zone[zone.length-1].append(p);
  }
  if(c && c.malaises && c.malaises.length){
    const pm=el('div','panneau'); pm.append(el('h3','','Quand vous ne vous sentiez pas bien'));
    for(const m of c.malaises.slice().reverse()){
      const l=el('div','jourcarnet'); l.append(el('span','d',m.date.slice(0,5)));
      const vs=el('div','valeurs'); vs.append(el('span', m.raisons.includes('valeur basse')?'bas':'', virgule(m.g_l)+' g/L à '+m.date.slice(6)));
      l.append(vs); pm.append(l);
    }
    const sm=el('div','section'); sm.append(pm); zone.push(sm);
  }
  if(c && c.tableau){ zone.push(el('p','note','En rouge : sous 0,70 g/L. Les valeurs sont en g/L.')); v.replaceChildren(...zone); return; }
  const p2=el('div','panneau'); p2.append(el('h3','','Les 14 derniers jours'));
  const jours=Object.entries(k||{}).reverse();
  if(!jours.length) p2.append(el('div','txt','Pas encore de mesure. Votre première photo du lecteur apparaîtra ici.'));
  for(const [jour, vals] of jours){
    const l=el('div','jourcarnet'); l.append(el('span','d',jour)); const vs=el('div','valeurs');
    for(const [m,x] of Object.entries(vals)){ vs.append(el('span', x<0.70?'bas':'', NOMS[m]+' '+virgule(x))); }
    l.append(vs); p2.append(l);
  }
  const s2=el('div','section'); s2.append(p2); zone.push(s2);
  zone.push(el('p','note','En rouge : sous 0,70 g/L. Les valeurs sont en g/L.'));
  v.replaceChildren(...zone);
}

// --- Mon plan ---
async function vuePlan(){
  const v=document.getElementById('vue');
  const [ok, p] = await appel('/plan/'+PID);
  const haut=el('header','haut'); haut.append(el('h1','salut','Mon plan'), el('p','date','Ce que votre médecin a prescrit.'));
  const s=el('div','section');
  const bo=bouton('', 'b-papier', ()=>photographierPapier('ordonnance'));
  bo.append(icone('appareil'), el('span','','Photographier mon ordonnance')); s.append(bo);
  if(!ok){ s.append(el('div','panneau','Votre plan n\'est pas encore saisi. Remplissez-le avec votre médecin, votre pharmacien ou un proche, à partir de l\'ordonnance.'), await panneauProfil()); v.replaceChildren(haut, s); return; }
  for(const x of p.prises){
    const c=el('div','panneau'); c.append(el('h3','',x.medicament)); const h=el('div','heures');
    for(const t of x.heures) h.append(el('span','',t)); c.append(h);
    if(x.consigne) c.append(el('div','txt','Ordonnance : '+x.consigne+(x.verifie_par_medecin?' (vérifié par le médecin)':' (recopié, non vérifié par le médecin)')));
    s.append(c);
  }
  const prochains=p.controles.filter(d=>d>=(aujourdhui||'')); const c2=el('div','panneau');
  c2.append(el('h3','','Prochain contrôle'), el('div','', prochains.length? dateFr(prochains[0],{weekday:'long',day:'numeric',month:'long'}) : 'Pas de date notée'));
  c2.append(el('div','txt','Les '+p.jours_cycle+' jours avant, Shifa AI vous rappelle 5 mesures par jour.'));
  s.append(c2);
  const c3=el('div','panneau'); c3.append(el('h3','','Ramadan'), el('div','',p.ramadan_texte)); s.append(c3);
  s.append(await panneauProfil());
  v.replaceChildren(haut, s, el('p','note',p.avertissement));
}

// --- Mon profil : Shifa AI s'adapte à l'âge et à la situation, sans changer les règles médicales ---
async function panneauProfil(){
  const [, pr]=await appel('/profil/'+PID); const c=el('div','panneau'); if(!pr) return c;
  const etat={annee_naissance:pr.annee_naissance, vit_seul:pr.vit_seul, affichage:pr.affichage};
  const an=el('input','champ'); an.type='number'; an.inputMode='numeric'; an.placeholder='Ex. : 1956'; an.setAttribute('aria-label','Année de naissance');
  if(pr.annee_naissance) an.value=pr.annee_naissance;
  const seul=bouton('Je vis seul(e)','puce',()=>{etat.vit_seul=!etat.vit_seul; seul.setAttribute('aria-pressed',String(etat.vit_seul));}); seul.setAttribute('aria-pressed',String(!!pr.vit_seul));
  const aff=el('div','choix');
  for(const [v,t] of [['auto','Automatique'],['grand','Grand affichage'],['standard','Standard']]){
    const b=bouton(t,'puce',()=>{etat.affichage=v; for(const x of aff.children) x.setAttribute('aria-pressed','false'); b.setAttribute('aria-pressed','true');});
    b.setAttribute('aria-pressed', String(pr.affichage===v)); aff.append(b); }
  const ok=el('div','txt','');
  c.append(el('h3','','Mon profil'), el('div','txt','Année de naissance'), an, el('div','choix'), el('div','txt','Affichage (automatique : grand à partir de 65 ans)'), aff,
           bouton('Enregistrer mon profil','b b-plein b-large',async()=>{
             const a=parseInt(an.value,10); const corps={vit_seul:etat.vit_seul, affichage:etat.affichage}; if(a) corps.annee_naissance=a;
             const [r]=await appel('/profil/'+PID, corpsJson('PUT',corps)); ok.textContent=r?'Profil enregistré.':'Vérifiez l\'année de naissance.';
           }), ok, bouton('Se déconnecter','b b-doux b-large',async()=>{ await appel('/api/deconnexion',{method:'POST'}); location.href='/'; }));
  c.lastChild.style.marginTop='10px';
  c.children[3].append(seul);
  return c;
}

// --- Mes proches ---
async function vueProches(){
  const v=document.getElementById('vue');
  const [, liste] = await appel('/aidants/'+PID);
  const haut=el('header','haut'); haut.append(el('h1','salut','Mes proches'), el('p','date','Un proche peut être prévenu si une prise n\'est pas confirmée ou si votre sucre est bas.'));
  const s=el('div','section');
  for(const a of (liste||[])){
    const c=el('div','panneau'); c.append(el('h3','',a.nom), el('div','txt', !a.actif?'Accès retiré':(a.role==='medecin'?'Peut lire votre rapport':'Peut voir vos rappels et vos alertes')));
    if(a.actif) c.append(bouton('Retirer l\'accès','b b-doux',async()=>{await appel('/aidants/'+PID+'/'+a.id+'/revoquer',{method:'POST'}); vueProches();}));
    s.append(c);
  }
  const f=el('div','panneau'); const i=el('input','champ'); i.placeholder='Prénom du proche'; i.setAttribute('aria-label','Prénom du proche');
  f.append(el('h3','','Ajouter un proche'), i, el('div','actions'));
  f.lastChild.append(bouton('Créer son code','b b-plein b-large',async()=>{
    if(!i.value.trim()) return i.focus();
    const [ok, r] = await appel('/aidants/'+PID, corpsJson('POST',{nom:i.value.trim()}));
    if(!ok) return;
    f.replaceChildren(el('h3','','Code pour '+i.value.trim()), el('div','code',r.code), el('div','txt',r.avertissement),
      el('div','txt','Votre proche l\'entre sur la page « Espace aidant ».'), bouton('Terminé','b b-doux b-large',vueProches));
  }));
  s.append(f);
  const m=el('div','panneau'); m.append(el('h3','','Mon médecin'), el('div','txt','Donnez un code à votre médecin : il pourra lire votre rapport pendant 30 jours, sur l\'espace médecin.'));
  for(const a of (liste||[]).filter(x=>x.role==='medecin' && x.actif)) m.append(el('div','txt', a.nom+' : accès jusqu\'au '+dateFr(a.expire.slice(0,10),{day:'numeric',month:'long'})));
  m.append(bouton('Créer un code pour mon médecin','b b-plein b-large',async()=>{
    const [ok, r]=await appel('/medecins/'+PID, corpsJson('POST',{nom:'Mon médecin'})); if(!ok) return;
    m.replaceChildren(el('h3','','Code pour votre médecin'), el('div','code',r.code), el('div','txt',r.avertissement), bouton('Terminé','b b-doux b-large',vueProches)); }));
  s.append(m); v.replaceChildren(haut, s);
}

// --- IA 2 : parler au lieu d'écrire ---
let enreg=null, flux=null, morceaux=[];
function parler(){
  const etat=el('div','txt','Appuyez, parlez en tunisien ou en français, puis appuyez encore.');
  etat.style.textAlign='center';
  const b=bouton('', 'micro', ()=>basculer(b, etat)); b.append(icone('micro')); b.setAttribute('aria-label','Commencer à parler');
  feuille(el('h3','','Dites ce qui se passe'), b, etat);
}
async function basculer(b, etat){
  if(enreg && enreg.state==='recording'){ enreg.stop(); flux.getTracks().forEach(t=>t.stop()); b.classList.remove('rec'); etat.textContent='Je réfléchis…'; return; }
  if(!navigator.mediaDevices || !window.MediaRecorder){ etat.textContent="Le micro n'est pas disponible ici : ouvrez Shifa AI à l'adresse 127.0.0.1 ou en https."; return; }
  try{ flux=await navigator.mediaDevices.getUserMedia({audio:true}); }catch(e){ etat.textContent="Shifa AI n'a pas accès au micro. Autorisez-le dans le navigateur."; return; }
  morceaux=[]; enreg=new MediaRecorder(flux);
  enreg.ondataavailable=e=>{ if(e.data.size) morceaux.push(e.data); }; enreg.onstop=envoyerVoix; enreg.start();
  b.classList.add('rec'); b.setAttribute('aria-label','Arrêter'); etat.textContent='Je vous écoute… Appuyez pour arrêter.';
}
async function envoyerVoix(){
  const type=enreg.mimeType || 'audio/webm', fd=new FormData(); fd.append('audio', new Blob(morceaux,{type}), 'voix.webm');
  const [ok, v]=await appel('/voix/'+PID, {method:'POST', body:fd});
  if(!ok || !v.audible){ feuille(el('h3','', (v&&v.message)||"Je n'ai pas bien entendu."), bouton('Réessayer','b b-plein b-large',parler)); return; }
  const blocs=[el('h3','','Voici ce que j\'ai compris')];
  const tn=el('div','entendu', v.transcription); tn.dir='auto'; blocs.push(tn, el('div','txt','En français : '+v.traduction_fr));
  for(const a of v.alertes){ const x=el('div','alerte forte'); x.append(el('p','',a)); blocs.push(x); }
  const choisis=new Set(v.contexte.map(c=>c.code));
  if(v.contexte.length){
    const ch=el('div','choix');
    for(const c of v.contexte){ const p=bouton(c.libelle,'puce',()=>{ choisis.has(c.code)?choisis.delete(c.code):choisis.add(c.code); p.setAttribute('aria-pressed', String(choisis.has(c.code))); });
      p.setAttribute('aria-pressed','true'); ch.append(p); }
    blocs.push(el('div','txt','Noté avec votre prochaine mesure (touchez pour retirer) :'), ch);
  }
  const a=el('div','actions');
  if(v.question_pour_medecin){
    blocs.push(el('div','txt','Votre question pour le médecin : « '+v.question_pour_medecin+' »'));
    const bq=bouton('Envoyer la question au médecin','b b-doux',async()=>{ await appel('/questions-patient/'+PID, corpsJson('POST',{texte:v.question_pour_medecin, original:v.transcription, origine:'voix'})); bq.textContent='Question envoyée ✓'; bq.disabled=true; });
    a.append(bq);
  }
  a.append(bouton('Mesurer maintenant','b b-plein',()=>{ const c=[...choisis]; fermer(); mesurer('autre', null, c); }), bouton('Terminé','b b-doux',fermer));
  blocs.push(a); feuille(...blocs);
}

// --- IA 3 : une question, une fiche relue ---
function demander(){
  const t=el('textarea','champ'); t.placeholder='Ex. : je peux jeûner pendant le Ramadan ?'; t.setAttribute('aria-label','Votre question');
  feuille(el('h3','','Votre question'), t, el('div','txt','Shifa AI répond seulement avec des fiches relues par un médecin. Il ne donne jamais de dose.'),
    bouton('Demander','b b-plein b-large', async()=>{
      const q=t.value.trim(); if(q.length<2) return t.focus();
      const [, r]=await appel('/fiches/question/'+PID, corpsJson('POST',{texte:q}));
      const blocs=[el('h3','', (r&&r.titre)||'Réponse')], c=el('div', r&&r.fiche?'fiche':'alerte'); c.append(el('p','', r?r.texte:'Réessayez.')); blocs.push(c);
      if(r && r.valide_par) blocs.push(el('div','txt','Fiche relue par : '+r.valide_par));
      if(r && r.methode==='mots_cles') blocs.push(el('div','txt',"Fiche choisie par mots-clés : l'IA n'a pas répondu."));
      if(r && r.proposer_ajout){ const b=bouton('Ajouter ma question au rapport du médecin','b b-plein b-large', async()=>{ await appel('/questions-patient/'+PID, corpsJson('POST',{texte:q, origine:'ecrit'})); b.textContent='Ajoutée au rapport ✓'; b.disabled=true; }); blocs.push(b); }
      const f=bouton('Fermer','b b-doux b-large',fermer); f.style.marginTop='8px'; blocs.push(f); feuille(...blocs);
    }));
  t.focus();
}

// --- IA 1 : lire le papier du médecin ---
let papierCible=null, photoPapier=null;
function apercu(){ if(!photoPapier) return el('div'); const i=el('img','apercu'); i.src=photoPapier; i.alt='Votre photo, pour comparer'; return i; }
function photographierPapier(cible){ papierCible=cible; document.getElementById('papier').click(); }
document.getElementById('papier').onchange=async(ev)=>{
  const f=ev.target.files[0]; if(!f) return;
  if(photoPapier) URL.revokeObjectURL(photoPapier); photoPapier=URL.createObjectURL(f);
  feuille(el('h3','', papierCible==='feuille'?'Je lis votre feuille…':'Je lis votre ordonnance…'));
  const fd=new FormData(); fd.append('photo', f);
  const [ok, r]=await appel((papierCible==='feuille'?'/papier/feuille/':'/papier/ordonnance/')+PID, {method:'POST', body:fd}); ev.target.value='';
  if(!ok || !r.lisible) return feuille(el('h3','', (r&&r.probleme)||"Je n'arrive pas à lire cette photo."), el('div','txt','Reprenez la photo bien à plat, avec de la lumière.'), bouton('Fermer','b b-doux b-large',fermer));
  papierCible==='feuille' ? confirmerFeuille(r) : confirmerOrdonnance(r);
};
function ligneChoix(titre, sous, attention, actif, coche, quand){
  const b=bouton('', 'prop', ()=>{ coche=!coche; b.setAttribute('aria-pressed', String(coche)); quand(coche); });
  const c=el('span','coche'); c.append(icone('fait')); const t=el('span'); t.append(el('div','nom',titre), el('div','sous'+(attention?' att':''), sous));
  b.append(c, t); b.setAttribute('aria-pressed', String(coche)); if(!actif) b.disabled=true; return b;
}
function confirmerFeuille(r){
  const choix=r.propositions.map(p=>({p, on:p.coche, ok:!!(p.jour && p.g_l!==null && p.colonne!=='inconnue')}));
  const liste=el('div','liste');
  for(const x of choix){ const p=x.p;
    const titre=(p.jour?dateFr(p.jour,{day:'numeric',month:'short'}):p.jour_ecrit)+', '+p.libelle.toLowerCase()+' : '+(p.g_l!==null?virgule(p.g_l):p.valeur_ecrite);
    const sous=p.deja_dans_le_carnet?'Déjà dans le carnet':(p.raisons.length?'À vérifier : '+p.raisons.join(', '):'Écrit sur la feuille : '+p.valeur_ecrite);
    liste.append(ligneChoix(titre, sous, p.raisons.length>0, x.ok, x.on, v=>x.on=v)); }
  const blocs=[el('h3','','J\'ai lu '+r.propositions.length+' valeurs'), apercu(), el('div','txt','Cochez celles qui sont justes, en comparant avec votre photo.')];
  if(r.note) blocs.push(el('div','txt',r.note));
  blocs.push(liste, bouton('Ajouter au carnet','b b-plein b-large', async()=>{
    const lignes=choix.filter(x=>x.on && x.ok).map(x=>({jour:x.p.jour, colonne:x.p.colonne, g_l:x.p.g_l})); if(!lignes.length) return;
    const [, r2]=await appel('/papier/feuille/'+PID+'/enregistrer', corpsJson('POST',{lignes}));
    feuille(el('h3','', r2.ajoutees.length+' mesures ajoutées au carnet'), el('div','txt',r2.note), bouton('Voir mon carnet','b b-plein b-large',()=>{fermer(); vueCarnet();}));
  }));
  feuille(...blocs);
}
const HEURES_TYPES=[['Matin','08:00'],['Midi','13:00'],['Soir','20:00'],['Coucher','22:00']];
function confirmerOrdonnance(r){
  const blocs=[el('h3','','Ordonnance lue'), apercu(), el('div','txt',r.avertissement)], liste=el('div','liste');
  const choix=r.prises.map(p=>({p, on:p.heures.length>0 && p.classe!==null}));
  for(const x of choix){ const p=x.p, bloc=el('div');
    const sous=[p.classe||'Nom non reconnu', p.consigne?('Ordonnance : '+p.consigne):'', ...p.a_verifier].filter(Boolean).join(' ; ');
    const titre=()=>p.medicament+(p.heures.length?' à '+p.heures.join(', '):'');
    const ligne=ligneChoix(titre(), sous, p.a_verifier.length>0, p.heures.length>0, x.on, v=>x.on=v); bloc.append(ligne);
    if(!p.heures.length){ const ch=el('div','choix');
      for(const [lib,h] of HEURES_TYPES){ const b=bouton(lib,'puce',()=>{ p.heures=[h]; for(const bb of ch.children) bb.setAttribute('aria-pressed','false'); b.setAttribute('aria-pressed','true');
        ligne.disabled=false; x.on=true; ligne.setAttribute('aria-pressed','true'); ligne.querySelector('.nom').textContent=titre(); }); b.setAttribute('aria-pressed','false'); ch.append(b); }
      bloc.append(ch); }
    liste.append(bloc); }
  let ctrlOn=!!r.controle;
  if(r.controle) liste.append(ligneChoix('Prochain contrôle : '+dateFr(r.controle,{weekday:'long',day:'numeric',month:'long'}), 'Date lue sur l\'ordonnance', true, true, true, v=>ctrlOn=v));
  blocs.push(liste, bouton('Enregistrer dans mon plan','b b-plein b-large', async()=>{
    const [okp, ancien]=await appel('/plan/'+PID); const plan=okp?ancien:{prises:[], controles:[]};
    const nouvelles=choix.filter(x=>x.on && x.p.heures.length).map(x=>({code:x.p.code, medicament:x.p.medicament, heures:x.p.heures, consigne:x.p.consigne, verifie_par_medecin:false}));
    plan.prises=[...plan.prises, ...nouvelles]; if(ctrlOn && !plan.controles.includes(r.controle)) plan.controles=[...plan.controles, r.controle];
    const [ok, r2]=await appel('/plan/'+PID, corpsJson('PUT', plan));
    if(!ok) return feuille(el('h3','','Le plan n\'a pas été enregistré'), el('div','txt', JSON.stringify((r2&&r2.detail)||'')), bouton('Fermer','b b-doux b-large',fermer));
    feuille(el('h3','', nouvelles.length+' médicament(s) ajouté(s) à votre plan'), el('div','txt',r2.avertissement), bouton('Voir mon plan','b b-plein b-large',()=>{fermer(); vuePlan();}));
  }));
  feuille(...blocs);
}
dessinerOnglets(); afficher();
setInterval(()=>{ if(vueActive==='jour' && document.getElementById('voile').hidden && !document.hidden) vueJour(); }, 120000);
</script></html>"""


def page_patient(pid: int) -> str:
    return PAGE_PATIENT.replace("__PID__", str(int(pid)))


PAGE_AIDANT = r"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#DCEAF8">
<title>Shifa AI, espace aidant</title><link rel="manifest" href="/manifest/aidant"><link rel="icon" href="/static/icone-192.png">""" + STYLE + r"""
<div class="app" style="padding-bottom:40px"><main id="vue"></main></div>
<script>""" + COMMUN_JS + r"""
let code='';
function accueil(message){
  const haut=el('header','haut'); haut.append(el('h1','salut','Espace aidant'), el('p','date','Suivez la journée de votre proche, avec le code qu\'il vous a donné.'));
  const p=el('div','panneau'); const i=el('input','champ'); i.autocomplete='off'; i.setAttribute('aria-label','Code'); i.placeholder='Code à 10 caractères';
  p.append(el('h3','','Votre code'), i);
  if(message) p.append(el('div','alerte',message));
  const a=el('div','actions'); a.append(bouton('Voir sa journée','b b-plein b-large',()=>{code=i.value.trim(); voir();})); p.append(a);
  const s=el('div','section'); s.append(p);
  document.getElementById('vue').replaceChildren(haut, s);
}
async function voir(){
  const [ok, d] = await appel('/aidant/alertes', corpsJson('POST',{code}));
  if(!ok){ code=''; return accueil('Ce code est invalide ou a été retiré. Demandez un nouveau code à votre proche.'); }
  const prenom=(d.patient||'').replace(/\s*\((fictif|fictive)\)\s*/,'');
  const haut=el('header','haut'); haut.append(el('h1','salut',prenom), el('p','date','Sa journée, mise à jour à chaque ouverture.'));
  const items=actionnables(d.rappels), faits=items.filter(r=>r.fait).length;
  const centre=el('section','centre'); centre.append(anneau(items, String(faits), items.length?'sur '+items.length+' aujourd\'hui':'rien de prévu', ''));
  const zone=[haut, centre];
  if(d.alertes.length){
    zone.push(el('h2','titre','À vérifier')); const s=el('div','section');
    for(const a of d.alertes){ const x=el('div', a.gravite==='importante'?'alerte forte':'avis'); x.append(el('p','',a.texte)); s.append(x); }
    zone.push(s);
  } else { const b=el('div','bulle','Rien à signaler pour le moment.'); zone.push(b); }
  zone.push(el('h2','titre','Sa journée'));
  for(const r of d.rappels){
    const a=el('div','actions');
    if(r.type==='prise' && !r.fait) a.append(bouton('Je confirme : c\'est pris','b b-plein',async()=>{
      await appel('/aidant/prise', corpsJson('POST',{code, cle:r.cle, statut:'pris'})); voir(); }));
    zone.push(carteRappel(r, a));
  }
  zone.splice(2, 0, carteInstallation('Soyez prévenu sur ce téléphone si '+prenom+' ne confirme pas une prise ou si son sucre est bas.', '/aidant/abonner', {code}));
  zone.push(bouton('Actualiser','b b-doux b-large',voir));
  zone[zone.length-1].style.cssText='width:calc(100% - 40px);margin:16px 20px 0';
  document.getElementById('vue').replaceChildren(...zone);
}
accueil();
setInterval(()=>{ if(code && !document.hidden) voir(); }, 120000);
</script></html>"""





# ====================== v10 : accueil, comptes, espace médecin ======================
STYLE_LARGE = r"""<style>
.ecran{min-height:100vh;background:linear-gradient(180deg,var(--ciel) 0%,var(--jasmin) 55%);padding:28px 20px 48px}
.marque{display:flex;align-items:center;gap:12px;font-weight:800;font-size:22px;color:var(--bleu-fonce)}
.marque img{width:44px;height:44px;border-radius:12px}
.colonne{max-width:460px;margin:0 auto}
.titre-hero{font-size:40px;line-height:1.08;font-weight:800;margin:34px 0 10px;letter-spacing:-.5px}
.sous-hero{color:var(--brume);font-size:19px;margin:0 0 26px}
.entree{display:grid;grid-template-columns:56px 1fr;gap:14px;align-items:center;width:100%;text-align:left;background:var(--blanc);
border-radius:24px;padding:16px 18px;margin-bottom:12px;box-shadow:0 1px 0 rgba(24,42,68,.05),0 8px 22px rgba(31,95,168,.08)}
.entree .rond{width:56px;height:56px;border-radius:50%;display:grid;place-items:center}
.entree .rond svg{width:28px;height:28px}
.entree b{font-size:21px;display:block}.entree span.txt{font-size:16px;color:var(--brume)}
.r-patient{background:var(--ciel);color:var(--bleu)}.r-proche{background:var(--lavande);color:var(--violet)}.r-medecin{background:var(--sable);color:var(--ambre)}
.installer{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;min-height:60px;border-radius:30px;
background:var(--bleu);color:var(--blanc);font-weight:800;font-size:20px;margin:18px 0 8px}
.installer svg{width:24px;height:24px}
.aide-ios{background:var(--blanc);border-radius:20px;padding:12px 16px;font-size:16px;color:var(--brume)}
.formulaire{background:var(--blanc);border-radius:28px;padding:22px 20px;box-shadow:0 8px 26px rgba(31,95,168,.10)}
.formulaire h1{font-size:28px;margin:0 0 4px;font-weight:800}.formulaire p{color:var(--brume);margin:0 0 14px}
.formulaire label{display:block;font-weight:700;margin:14px 0 6px}
.lien{display:block;text-align:center;margin-top:16px;color:var(--bleu-fonce);font-weight:700}
.erreur{color:var(--grenade);font-weight:700;margin-top:10px}
.onglets-role{display:grid;grid-template-columns:1fr 1fr;gap:6px;background:var(--jasmin);border-radius:22px;padding:5px;margin-bottom:16px}
.onglets-role a{min-height:48px;border-radius:18px;display:grid;place-items:center;font-weight:700;color:var(--brume);text-decoration:none}
.onglets-role a[aria-current=page]{background:var(--blanc);color:var(--bleu-fonce);box-shadow:0 2px 8px rgba(31,95,168,.12)}
/* Espace médecin, sur ordinateur */
.bureau{min-height:100vh;background:var(--jasmin)}
.barre{display:flex;justify-content:space-between;align-items:center;padding:16px 32px;background:var(--blanc);box-shadow:0 1px 0 #E3EBF5}
.barre .droite{display:flex;gap:12px;align-items:center;color:var(--brume)}.barre .b-doux{background:var(--ciel)}
.bandeau{background:linear-gradient(120deg,var(--ciel),#EEF4FC 60%,var(--lavande));padding:34px 32px 30px}
.bandeau h1{font-size:36px;margin:0;font-weight:800;letter-spacing:-.4px}.bandeau p{margin:6px 0 0;color:var(--brume);font-size:18px}
.contenu{max-width:1180px;margin:0 auto;padding:26px 32px 60px}
.grille-patients{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.fiche-patient{background:var(--blanc);border-radius:26px;padding:20px;display:grid;grid-template-columns:1fr 96px;gap:8px;text-decoration:none;color:inherit;
box-shadow:0 1px 0 rgba(24,42,68,.05),0 10px 26px rgba(31,95,168,.08);transition:transform .15s}
.fiche-patient:hover{transform:translateY(-2px)}
.fiche-patient h3{margin:0;font-size:22px;font-weight:800}.fiche-patient .meta{color:var(--brume);font-size:16px}
.fiche-patient .mini{width:96px;height:96px}
.pastilles{grid-column:1/3;display:flex;flex-wrap:wrap;gap:6px;margin-top:6px;align-items:flex-start;align-content:flex-start}.fiche-patient{align-content:start}.mini .grand{font-size:104px}.mini .petit{font-size:40px}
.pastilles span{border-radius:14px;padding:3px 12px;font-weight:700;font-size:15px}
.p-bas{background:var(--grenade-doux);color:var(--grenade)}.p-prise{background:var(--sable);color:var(--ambre)}
.p-q{background:var(--lavande);color:var(--violet)}.p-ok{background:var(--menthe-doux);color:var(--menthe)}
.ajout{background:var(--blanc);border-radius:26px;padding:20px;border:2px dashed #C9D8EA}
.ajout h3{margin:0 0 8px;font-size:20px;font-weight:800}
.b-petit{min-height:44px;padding:6px 18px;border-radius:22px;font-weight:700;font-size:16px}
@media (max-width:700px){.contenu,.bandeau,.barre{padding-left:18px;padding-right:18px}.bandeau h1{font-size:28px}}
</style>"""

ICONE_MARQUE = '<img src="/static/icone-192.png" alt="">'


def _entete(titre, manifeste=None, large=True):
    return ("<!doctype html><html lang=\"fr\"><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">"
            "<meta name=\"theme-color\" content=\"#DCEAF8\"><link rel=\"icon\" href=\"/static/icone-192.png\">"
            "<link rel=\"apple-touch-icon\" href=\"/static/icone-192.png\">"
            + (f"<link rel=\"manifest\" href=\"{manifeste}\">" if manifeste else "")
            + f"<title>{titre}</title>" + STYLE + (STYLE_LARGE if large else ""))


PAGE_ACCUEIL = _entete("Shifa AI", "/manifest/accueil") + r"""
<main class="ecran"><div class="colonne">
<div class="marque">""" + ICONE_MARQUE + r"""Shifa AI</div>
<h1 class="titre-hero">Votre carnet de diabète qui vous rappelle, vous écoute et prépare le contrôle.</h1>
<p class="sous-hero">Pour le patient, son proche et son médecin. En français et en tunisien.</p>
<div id="entrees"></div>
<div id="installation"></div>
<p class="note" style="margin:18px 0 0">Données fictives pour le hackathon HackNHeal 2026. Shifa AI ne pose pas de diagnostic et ne donne aucune dose.</p>
</div></main>
<script>""" + COMMUN_JS + r"""
const E=document.getElementById('entrees');
for(const [cls,ic,titre,txt,url] of [['r-patient','mesure','Je suis patient','Me connecter ou créer mon compte','/connexion'],
    ['r-proche','proches','Je suis un proche','Suivre la journée de mon proche avec son code','/aidant'],
    ['r-medecin','plan','Je suis médecin','Espace médecin : mes patients et leurs rapports','/medecin']]){
  const a=el('a','entree'); a.href=url; const r=el('span','rond '+cls); r.append(icone(ic)); const t=el('span'); t.append(el('b','',titre), el('span','txt',txt)); a.append(r,t); a.style.textDecoration='none'; a.style.color='inherit'; E.append(a);
}
function zoneInstallation(){
  const z=document.getElementById('installation'); z.replaceChildren();
  const autonome=window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  if(autonome) return;
  const b=bouton('', 'installer', async()=>{
    if(invitationInstall){ invitationInstall.prompt(); await invitationInstall.userChoice; invitationInstall=null; zoneInstallation(); return; }
    const ios=/iphone|ipad|ipod/i.test(navigator.userAgent);
    aide.textContent= ios ? "Sur iPhone : touchez le bouton Partager de Safari, puis « Sur l'écran d'accueil »."
                          : "Dans Chrome : ouvrez le menu ⋮, puis « Installer l'application » ou « Ajouter à l'écran d'accueil ».";
    aide.hidden=false;
  });
  b.append(icone('telecharger'), el('span','','Installer l\'application'));
  const aide=el('div','aide-ios'); aide.hidden=true;
  z.append(b, aide);
}
window.addEventListener('beforeinstallprompt', ()=>setTimeout(zoneInstallation, 0));
zoneInstallation();
</script></html>"""


def page_auth(sorte: str) -> str:
    """sorte : connexion | inscription | medecin_connexion | medecin_inscription"""
    medecin = sorte.startswith("medecin")
    inscrire = sorte.endswith("inscription")
    champs = {
        "connexion": [("telephone", "Numéro de téléphone", "tel", "tel"), ("pin", "Code secret (6 chiffres)", "password", "numeric")],
        "inscription": [("prenom", "Prénom", "text", "text"), ("annee_naissance", "Année de naissance", "number", "numeric"),
                        ("telephone", "Numéro de téléphone", "tel", "tel"), ("pin", "Choisissez un code secret de 6 chiffres", "password", "numeric"),
                        ("pin2", "Retapez le code secret", "password", "numeric")],
        "medecin_connexion": [("email", "Adresse e-mail", "email", "email"), ("mot_de_passe", "Mot de passe", "password", "text")],
        "medecin_inscription": [("nom", "Nom (ex. : Dr Ben Salah)", "text", "text"), ("specialite", "Spécialité", "text", "text"),
                                ("email", "Adresse e-mail", "email", "email"), ("mot_de_passe", "Mot de passe (10 caractères au moins)", "password", "text")],
    }[sorte]
    titres = {"connexion": ("Bon retour", "Entrez votre numéro et votre code secret."),
              "inscription": ("Créer mon compte", "Quelques informations, et votre carnet est prêt."),
              "medecin_connexion": ("Espace médecin", "Connectez-vous pour retrouver vos patients."),
              "medecin_inscription": ("Compte médecin", "Votre compte ne donne accès à aucun patient : chacun vous donne son code.")}[sorte]
    api = {"connexion": "/api/connexion", "inscription": "/api/inscription",
           "medecin_connexion": "/api/medecin/connexion", "medecin_inscription": "/api/medecin/inscription"}[sorte]
    bascule = ({"connexion": ("/inscription", "Pas encore de compte ? Créer mon compte"),
                "inscription": ("/connexion", "J'ai déjà un compte : me connecter"),
                "medecin_connexion": ("/medecin/inscription", "Pas encore de compte médecin ? En créer un"),
                "medecin_inscription": ("/medecin/connexion", "J'ai déjà un compte : me connecter")})[sorte]
    role_p = "/connexion" if not inscrire else "/inscription"
    role_m = "/medecin/connexion" if not inscrire else "/medecin/inscription"
    import json as _json
    return _entete("Shifa AI", "/manifest/accueil") + f"""
<main class="ecran"><div class="colonne">
<a class="marque" href="/" style="text-decoration:none">{ICONE_MARQUE}Shifa AI</a>
<div style="height:26px"></div>
<form class="formulaire" id="f" novalidate>
<nav class="onglets-role"><a href="{role_p}" {'aria-current="page"' if not medecin else ''}>Patient</a><a href="{role_m}" {'aria-current="page"' if medecin else ''}>Médecin</a></nav>
<h1>{titres[0]}</h1><p>{titres[1]}</p>
<div id="champs"></div>
<div id="err" class="erreur" role="alert"></div>
<button class="b b-plein b-large" type="submit" style="margin-top:18px">{'Créer mon compte' if inscrire else 'Me connecter'}</button>
<a class="lien" href="{bascule[0]}">{bascule[1]}</a>
</form>
<p class="note" style="margin:16px 4px 0">Données fictives (hackathon). Ne saisissez aucune vraie donnée de santé.</p>
</div></main>
<script>{COMMUN_JS}
const CHAMPS={_json.dumps(champs, ensure_ascii=False)};
const Z=document.getElementById('champs');
for(const [nom, lib, type, mode] of CHAMPS){{ const l=el('label','',lib); l.htmlFor=nom; const i=el('input','champ'); i.id=nom; i.name=nom; i.type=type; i.inputMode=mode;
  i.autocomplete={{telephone:'tel', email:'email', mot_de_passe:'current-password', prenom:'given-name'}}[nom]||'off'; if(nom.startsWith('pin')) i.maxLength=6; Z.append(l,i); }}
document.getElementById('f').onsubmit=async(ev)=>{{
  ev.preventDefault(); const d={{}}; for(const [nom] of CHAMPS) d[nom]=document.getElementById(nom).value.trim();
  if(d.annee_naissance) d.annee_naissance=parseInt(d.annee_naissance,10);
  const [ok, r]=await appel('{api}', corpsJson('POST', d));
  if(ok && r.redirection){{ location.href=r.redirection; return; }}
  const det=r && r.detail; document.getElementById('err').textContent= typeof det==='string' ? det : 'Vérifiez les champs et réessayez.';
}};
</script></html>"""


PAGE_MEDECIN = _entete("Shifa AI, espace médecin") + r"""
<div class="bureau">
<header class="barre"><a class="marque" href="/" style="text-decoration:none">""" + ICONE_MARQUE + r"""Shifa AI</a>
<div class="droite"><a class="b b-petit b-doux" href="/medecin/connexion" style="text-decoration:none;display:grid;place-items:center">Se connecter</a>
<a class="b b-petit b-plein" href="/medecin/inscription" style="text-decoration:none;display:grid;place-items:center">Créer un compte</a></div></header>
<section class="bandeau"><h1>Espace médecin</h1><p>Le rapport de contrôle de vos patients, prêt avant la consultation.</p></section>
<div class="contenu" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:20px">
<div class="formulaire"><h1 style="font-size:24px">Ouvrir un rapport avec un code</h1>
<p>Le patient crée ce code dans son application (onglet « Proches », « Mon médecin »). Il est valable 30 jours et le patient peut le retirer.</p>
<!--erreur-->
<form method="post" action="/medecin/rapport"><label for="code">Code du patient</label>
<input class="champ" id="code" name="code" autocomplete="off" required minlength="6" maxlength="20" style="letter-spacing:3px">
<button class="b b-plein b-large" type="submit" style="margin-top:14px">Ouvrir le rapport</button></form></div>
<div class="formulaire"><h1 style="font-size:24px">Avec un compte médecin</h1>
<p>Retrouvez tous vos patients au même endroit : chacun apparaît dès qu'il vous a donné son code.</p>
<ul style="padding-left:20px;color:var(--brume);line-height:1.7;margin:0 0 16px"><li>Les points à vérifier en tête de chaque rapport</li>
<li>Le tableau des 3 jours avant le contrôle, déjà rempli</li><li>Les malaises, les prises et les questions du patient</li></ul>
<a class="b b-plein b-large" href="/medecin/connexion" style="text-decoration:none;display:grid;place-items:center">Se connecter</a></div>
</div>
<p class="note" style="text-align:center">Aucun diagnostic, aucune dose : des mesures, des événements et des comptages, chacun relié à sa source. Données fictives (hackathon).</p>
</div></html>"""


PAGE_TABLEAU_MEDECIN = _entete("Shifa AI, mes patients") + r"""
<div class="bureau">
<header class="barre"><a class="marque" href="/" style="text-decoration:none">""" + ICONE_MARQUE + r"""Shifa AI</a>
<div class="droite"><span id="qui"></span><button class="b b-petit b-doux" id="sortir" type="button">Se déconnecter</button></div></header>
<section class="bandeau"><h1 id="titre">Mes patients</h1><p id="resume"></p></section>
<div class="contenu"><div class="grille-patients" id="grille"></div></div>
</div>
<script>""" + COMMUN_JS + r"""
function mini(remplies, attendues){
  const items=[...Array(attendues||0)].map((_,i)=>({fait:i<remplies}));
  const s=anneau(items, String(remplies), 'sur '+(attendues||0), ''); s.setAttribute('class','mini'); return s;
}
async function charger(){
  const [ok, d]=await appel('/api/medecin/patients'); if(!ok){ location.href='/medecin/connexion'; return; }
  document.getElementById('qui').textContent=d.medecin.nom; document.getElementById('titre').textContent='Bonjour, '+d.medecin.nom;
  const a_voir=d.patients.filter(p=>p.points.bas||p.points.malaises||p.points.non_confirmees||p.points.questions).length;
  document.getElementById('resume').textContent=d.patients.length+' patient(s) suivi(s)'+(d.patients.length?(' ; '+a_voir+' avec des points à vérifier.'):'. Ajoutez votre premier patient avec son code.');
  const g=document.getElementById('grille'); g.replaceChildren();
  for(const p of d.patients){
    const c=el('a','fiche-patient'); c.href='/medecin/patient/'+p.id;
    const t=el('div'); t.append(el('h3','',p.prenom), el('div','meta',[p.age?p.age+' ans':null, p.type, p.controle?'contrôle le '+dateFr(p.controle,{day:'numeric',month:'long'}):'pas de contrôle prévu'].filter(Boolean).join(', ')));
    c.append(t, mini(p.cycle.remplies, p.cycle.attendues));
    const pa=el('div','pastilles');
    if(p.points.bas) pa.append(el('span','p-bas', p.points.bas+' valeur(s) basse(s)'));
    if(p.points.malaises) pa.append(el('span','p-bas', p.points.malaises+' malaise(s)'));
    if(p.points.non_confirmees) pa.append(el('span','p-prise', p.points.non_confirmees+' prise(s) non confirmée(s)'));
    if(p.points.questions) pa.append(el('span','p-q', p.points.questions+' question(s)'));
    if(!pa.childElementCount) pa.append(el('span','p-ok','Rien à signaler'));
    c.append(pa); g.append(c);
  }
  const aj=el('div','ajout'); const i=el('input','champ'); i.placeholder='Code du patient'; i.setAttribute('aria-label','Code du patient'); i.style.letterSpacing='3px';
  const err=el('div','erreur'); aj.append(el('h3','','Ajouter un patient'), el('div','txt','Entrez le code qu\'il a créé dans son application.'), i, err);
  aj.append(bouton('Ajouter','b b-plein b-large', async()=>{ const [ok, r]=await appel('/api/medecin/ajouter-patient', corpsJson('POST',{code:i.value.trim()}));
    if(ok) charger(); else err.textContent=(r&&r.detail)||'Code invalide.'; })); aj.lastChild.style.marginTop='12px';
  g.append(aj);
}
document.getElementById('sortir').onclick=async()=>{ await appel('/api/deconnexion',{method:'POST'}); location.href='/medecin'; };
charger();
</script></html>"""
