"use strict";
const $ = (selector) => document.querySelector(selector);
const I18N = {
  pt: {
    eyebrow:"OPEN SOURCE · SEM ANÚNCIOS",hero1:"Seus vídeos.",hero2:"Sem complicações.",description:"Cole um link, escolha a qualidade e baixe. Vídeos, áudio e playlists de centenas de plataformas.",more:"+ centenas",workspace:"ÁREA DE DOWNLOAD",panel_title:"Novo download",link_label:"URL do vídeo, post ou playlist",link_placeholder:"Cole um ou mais links (um por linha)…",link_hint:"Até 10 links por solicitação · Apenas HTTP/HTTPS",quality_label:"Qualidade / formato",qbest:"Melhor disponível",options:"Opções",playlist:"Baixar playlist / coleção",subtitles:"Incluir legendas disponíveis",adult:"Confirmo que tenho 18 anos ou mais para acessar conteúdo adulto.",access_label:"Token de acesso",token_placeholder:"Token configurado no servidor",start:"Iniciar download",activity:"ATIVIDADE",recent:"Downloads recentes",clear:"Limpar histórico",empty:"Nenhum download nesta sessão. Comece colando um link acima.",feature_fast:"Download simplificado",feature_fast_desc:"Extratores atualizáveis do yt-dlp e gallery-dl.",feature_private:"Arquivos temporários",feature_private_desc:"Os arquivos expiram automaticamente após o prazo configurado.",feature_batch:"Múltiplos links",feature_batch_desc:"Arquivos agrupados em ZIP quando necessário.",footer:"Apenas uso pessoal autorizado. Respeite direitos autorais e os termos de cada plataforma. 18+ para conteúdo adulto.",ready:"Concluído",failed:"Falha",running:"Processando",queued:"Na fila",extracting:"Extraindo",downloading:"Baixando",processing:"Convertendo",packaging:"Empacotando",gallery:"Verificando galeria",download:"Baixar arquivo",expired:"Tarefa expirada",unknown_error:"Não foi possível concluir a solicitação.",token_required:"Informe o token de acesso.",invalid_links:"Informe um ou mais links HTTP(S) válidos.",too_many:"Muitos links. Limite: ",files:"arquivos",loading:"Enviando...",speed:"Velocidade",status_error:"Falha na conexão com o servidor."
  },
  en: {
    eyebrow:"OPEN SOURCE · AD-FREE",hero1:"Your videos.",hero2:"No complications.",description:"Paste a link, choose quality, and download. Video, audio, and playlists from hundreds of platforms.",more:"+ hundreds",workspace:"DOWNLOAD WORKSPACE",panel_title:"New download",link_label:"Video, post, or playlist URL",link_placeholder:"Paste one or more links (one per line)…",link_hint:"Up to 10 links per request · HTTP/HTTPS only",quality_label:"Quality / format",qbest:"Best available",options:"Options",playlist:"Download playlist / collection",subtitles:"Include available subtitles",adult:"I confirm I am 18 or older to access adult content.",access_label:"Access token",token_placeholder:"Token configured on the server",start:"Start download",activity:"ACTIVITY",recent:"Recent downloads",clear:"Clear history",empty:"No downloads in this session. Paste a link above to start.",feature_fast:"Simplified downloads",feature_fast_desc:"Updatable yt-dlp and gallery-dl extractors.",feature_private:"Temporary files",feature_private_desc:"Files expire automatically after a configured period.",feature_batch:"Multiple links",feature_batch_desc:"Files are bundled into ZIP archives when needed.",footer:"Authorized personal use only. Respect copyright law and platform terms. Adults 18+ only for adult content.",ready:"Complete",failed:"Failed",running:"Processing",queued:"Queued",extracting:"Extracting",downloading:"Downloading",processing:"Converting",packaging:"Packaging",gallery:"Checking gallery",download:"Download file",expired:"Job expired",unknown_error:"Unable to complete this request.",token_required:"Enter the access token.",invalid_links:"Enter one or more valid HTTP(S) links.",too_many:"Too many links. Limit: ",files:"files",loading:"Submitting...",speed:"Speed",status_error:"Cannot reach the server."
  }
};
const state = {lang:sessionStorage.getItem("omnifetch.lang") || "pt",jobs:[],authRequired:false,maxLinks:10};
const t = (key) => I18N[state.lang][key] || key;
function formatBytes(bytes) {if(bytes == null)return "—"; const units=["B","KB","MB","GB","TB"]; let i=0;while(bytes>=1024&&i<units.length-1){bytes/=1024;i++;}return `${bytes.toFixed(i===0?0:1)} ${units[i]}`;}
function applyTranslations() {
  document.documentElement.lang = state.lang === "pt"?"pt-BR":"en";
  document.querySelectorAll("[data-t]").forEach(el=>el.textContent=t(el.dataset.t));
  document.querySelectorAll("[data-placeholder]").forEach(el=>el.placeholder=t(el.dataset.placeholder));
  $("#language-btn").textContent=state.lang==="pt"?"EN":"PT";
  $("#service-state").textContent="● Online";
  renderJobs();
}
function storeJobs(){sessionStorage.setItem("omnifetch.jobs",JSON.stringify(state.jobs.map(j=>j.id).slice(0,15)));}
function node(tag, className, text) {const el=document.createElement(tag);if(className)el.className=className;if(text!=null)el.textContent=text;return el;}
function renderJobs() {
  const root=$("#jobs-list");root.replaceChildren();
  $("#empty-jobs").hidden=state.jobs.length>0;
  for(const job of state.jobs){
    const item=node("article","job"),head=node("div","job-head");
    head.append(node("div","job-name",job.title||job.filename||`#${job.id.slice(0,9)}`));
    const status=node("div","job-state"+(job.status==="failed"?" fail":job.status==="ready"?" ready":""),t(job.status==="ready"?"ready":job.status==="failed"?"failed":job.status==="expired"?"expired":job.stage||"queued"));
    head.append(status);item.append(head);
    if(job.status==="running"||job.status==="queued"){
      const track=node("div","progress-track"),fill=node("div","progress-fill");fill.style.width=`${job.progress??3}%`;track.append(fill);item.append(track);
    }
    const meta=node("div","job-meta"),left=node("span","",job.status==="failed"?job.message:job.status==="expired"?t("expired"):`${formatBytes(job.downloaded_bytes)} ${job.total_bytes?`/ ${formatBytes(job.total_bytes)}`:""}`);
    const right=node("span","",job.progress!=null?`${job.progress.toFixed(0)}%`:job.speed?`${formatBytes(job.speed)}/s`:"");
    meta.append(left,right);item.append(meta);
    if(job.status==="ready"&&job.download_url){const a=node("a","download-link",`↓ ${t("download")} · ${job.files} ${t("files")}`);a.href=job.download_url;a.rel="noreferrer";item.append(a);}
    root.append(item);
  }
}
function updateJob(data) {const at=state.jobs.findIndex(j=>j.id===data.id);if(at>=0)state.jobs[at]=data;else state.jobs.unshift(data);state.jobs=state.jobs.slice(0,15);storeJobs();renderJobs();}
function headers(){const h={"Content-Type":"application/json"};if(state.authRequired)h["X-Access-Token"]=$("#access-token").value;return h;}
async function parseResponse(response) {const body=await response.json().catch(()=>({}));if(!response.ok){const detail=typeof body.detail==="string"?body.detail:t("unknown_error");throw new Error(detail);}return body;}
async function refresh() {
  for(const j of [...state.jobs]){
    if(["ready","failed","expired"].includes(j.status))continue;
    try {const response=await fetch(`/api/jobs/${encodeURIComponent(j.id)}`,{headers:headers(),cache:"no-store"});if(response.status===404){updateJob({...j,status:"expired"});continue;}if(response.status===401)continue;updateJob(await parseResponse(response));} catch (_) { /* temporary network disconnect: next poll retries */ }
  }
}
async function init() {
  try {const response=await fetch("/api/config");const config=await parseResponse(response);state.authRequired=config.auth_required;state.maxLinks=config.max_links;$("#auth-area").classList.toggle("hidden",!config.auth_required);} catch (_){$("#service-state").textContent="● Offline";}
  const ids=JSON.parse(sessionStorage.getItem("omnifetch.jobs")||"[]");
  state.jobs=ids.map(id=>({id,status:"queued",stage:"queued",downloaded_bytes:0}));
  applyTranslations();await refresh();setInterval(refresh,1100);
}
$("#language-btn").addEventListener("click",()=>{state.lang=state.lang==="pt"?"en":"pt";sessionStorage.setItem("omnifetch.lang",state.lang);applyTranslations();});
$("#clear-history").addEventListener("click",()=>{state.jobs=[];storeJobs();renderJobs();});
$("#download-form").addEventListener("submit",async event=>{
  event.preventDefault();$("#form-error").textContent="";
  const urls=$("#urls").value.split(/\s+/).map(x=>x.trim()).filter(Boolean);
  if(!urls.length||urls.some(url=>!/^https?:\/\//i.test(url))){$("#form-error").textContent=t("invalid_links");return;}
  if(urls.length>state.maxLinks){$("#form-error").textContent=t("too_many")+state.maxLinks;return;}
  if(state.authRequired&&!$("#access-token").value){$("#form-error").textContent=t("token_required");return;}
  const button=$("#submit-btn");button.disabled=true;
  try {
    const response=await fetch("/api/jobs",{method:"POST",headers:headers(),body:JSON.stringify({urls,quality:$("#quality").value,playlist:$("#playlist").checked,subtitles:$("#subtitles").checked,adult_confirmed:$("#adult").checked})});
    const job=await parseResponse(response);job.title=job.platforms.join(", ");updateJob(job);$("#urls").value="";$("#jobs-list").scrollIntoView({behavior:"smooth",block:"nearest"});
  } catch (exc) {$("#form-error").textContent=exc.message||t("unknown_error");}
  finally{button.disabled=false;}
});
init();
