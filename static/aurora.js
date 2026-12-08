Object.assign(themes100,{aurora:'#dedafa',ocean:'#cbe3fa',midnight:'#cbd0eb'});
const oldTheme110=applyTheme100;applyTheme100=function(u){document.documentElement.style.setProperty('--flag-bubble',themes100[u?.pref?.theme]||themes100.aurora)};
let auroraSeen=new Set();new MutationObserver(()=>{for(const b of $('messages').querySelectorAll('.bubble[data-mid]')){let id=b.dataset.mid;if(!auroraSeen.has(id)){b.classList.add('aurora-new');auroraSeen.add(id)}}if(auroraSeen.size>1000)auroraSeen.clear()}).observe($('messages'),{childList:true});
function auroraJump(){let b=$('messages');b.scrollTop=b.scrollHeight}
function auroraSearch(){ $('findmsg').focus() }
function auroraStars(){starOnly=!starOnly; $('auroraStar').setAttribute('aria-pressed',String(starOnly));lastRender='';refresh().catch(()=>{})}
const open110=openChat;openChat=async function(u){starOnly=false;$('auroraStar').setAttribute('aria-pressed','false');await open110(u);$('auroraTools').hidden=!peer};
function auroraNotes(){if(!me)return; $('auroraNoteText').value=sessionStorage.getItem('owl-note-'+me.id)||'';$('auroraNotes').showModal()}
function auroraSaveNote(){if(!me)return;sessionStorage.setItem('owl-note-'+me.id,$('auroraNoteText').value);$('auroraNotes').close()}
