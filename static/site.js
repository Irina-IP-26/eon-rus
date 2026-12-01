document.querySelectorAll('.global-nav details').forEach(item=>{
  item.addEventListener('toggle',()=>{if(item.open)document.querySelectorAll('.global-nav details').forEach(other=>{if(other!==item)other.open=false;});});
});
document.addEventListener('click',event=>{if(!event.target.closest('.global-nav'))document.querySelectorAll('.global-nav details').forEach(item=>item.open=false);});
document.addEventListener('keydown',event=>{if(event.key==='Escape')document.querySelectorAll('.global-nav details').forEach(item=>{if(item.open){item.open=false;item.querySelector('summary').focus();}});});
